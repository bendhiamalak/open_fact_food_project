"""Composition du panier : un produit par emplacement, sous contraintes, classé par le score."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import pandas as pd

from .config import (
    ATHLETE_SLOT, BASKET_MAX, CHILDREN_SLOT, CORE_SLOTS, LOCAL_SLOT, N_ALTERNATIVES, SLOTS, TREAT_SLOT,
)
from .models import Basket, BasketItem, Booking, SlotGap
from .scoring import allergens_of, allergy_safe, base_constraints, contains_allergen, diet_ok, score, sport_ok
from .tags import product_tags


def plan_slots(booking: Booking) -> list[str]:
    """Les emplacements à remplir pour cette réservation (6 à 8), par ordre de priorité."""
    slots = [*CORE_SLOTS]
    if booking.children > 0:
        slots.append(CHILDREN_SLOT)
    if booking.athletes > 0:
        slots.append(ATHLETE_SLOT)
    slots += [LOCAL_SLOT, TREAT_SLOT]
    return slots[:BASKET_MAX]


def _who(slot_key: str, booking: Booking, not_for: tuple[str, ...], diet_not_for: tuple[str, ...] = ()) -> str:
    """Pour qui est le produit. S'il ne convient pas aux enfants (allergie, régime), il est réservé aux adultes."""
    if SLOTS[slot_key].for_athletes:                  # toujours pour un ou des adultes sportifs
        return "Sportifs" if booking.athletes > 1 else "Sportif"
    kids_diets = {d for d, s in booking.diet_needs if s == "enfants"}
    if any(booking.scope(a) == "enfants" for a in not_for) or kids_diets & set(diet_not_for):
        return "Adultes"
    if SLOTS[slot_key].for_children and booking.children > 0:
        return "Enfants"
    return "Tous"


def _to_item(row: pd.Series, scores: pd.Series, slot_key: str, booking: Booking, aisle: str) -> BasketItem:
    slot = SLOTS[slot_key]
    grade = row["nutriscore_grade"] if isinstance(row["nutriscore_grade"], str) else None
    contained = allergens_of(row, booking.allergies)
    not_for = tuple(a for a in contained if a in booking.partial_allergies)
    unknown = bool(booking.allergies) and row["allergen_status"] == "inconnu" and not slot.single_ingredient
    if unknown:
        not_for = booking.partial_allergies           # allergènes non renseignés : on suppose le pire
    diet_not_for = tuple(d for d, _ in booking.diet_needs
                         if not bool(diet_ok(row.to_frame().T, d, slot.vegetarian_by_nature).iloc[0]))
    return BasketItem(
        slot=slot_key,
        slot_label=slot.label,
        aisle=aisle,
        code=str(row["code"]),
        name=str(row["product_name"]),
        brand=str(row["brands"]),
        quantity=str(row["quantity"]),
        nutriscore=grade,
        familiar=bool(scores["familiarity"] == 1),
        local=slot.local,
        is_artisanal=bool(row["is_artisanal"]),
        n_countries=int(row["n_countries"]) if pd.notna(row["n_countries"]) else 1,
        allergen_status=str(row["allergen_status"]),
        allergens=contained,
        safe_for_allergies=not contained and not unknown,
        who=_who(slot_key, booking, not_for, diet_not_for),
        score=round(float(scores["score"]), 3),
        nutrition=round(float(scores["nutrition"]), 3),
        familiarity=float(scores["familiarity"]),
        popularity=round(float(scores["popularity"]), 3),
        proteins=float(row["proteins_100g"]) if pd.notna(row["proteins_100g"]) else None,
        not_for=not_for,
        diet_not_for=diet_not_for,
        # « Végane » n'apporte rien sur un pain, un jus ou une confiture : on le garde là où c'est utile
        tags=tuple(t for t in product_tags(row) if not (t == "Végane" and slot.vegetarian_by_nature)),
    )


def _rank(df: pd.DataFrame, idx: pd.Index, booking: Booking, local: bool, used_groups: set[str],
          sport: bool = False) -> pd.DataFrame:
    """Candidats classés du meilleur au moins bon, un seul par groupe de formats (R12)."""
    if len(idx) == 0:
        return df.iloc[0:0]
    cand = df.loc[idx]
    cand = cand[~cand["product_group"].isin(used_groups)]
    if cand.empty:
        return cand
    scored = score(cand, booking.country_info.tag, local=local, sport=sport)
    cand = cand.join(scored)
    if local:
        # une spécialité locale ne doit pas déjà être vendue chez les voyageurs
        not_known = cand[cand["familiarity"] == 0]
        cand = not_known if not not_known.empty else cand
    cand = cand.sort_values(["score", "nutrition", "code"], ascending=[False, False, True])
    return cand.drop_duplicates("product_group")


def _eaters(sub: pd.DataFrame, slot_key: str, booking: Booking) -> pd.Series:
    """Nombre de voyageurs qui peuvent manger chaque produit, compte tenu des allergies et régimes partiels."""
    slot = SLOTS[slot_key]
    kids_out = pd.Series(False, index=sub.index)
    adults_out = pd.Series(0, index=sub.index)
    # allergènes non renseignés : on suppose le pire, sauf pour un produit à ingrédient unique (lait, jus)
    unknown = sub["allergen_status"].eq("inconnu") & (not slot.single_ingredient)
    excluded = [(booking.scope(a), contains_allergen(sub, a) | unknown) for a in booking.partial_allergies]
    excluded += [(scope, ~diet_ok(sub, d, slot.vegetarian_by_nature)) for d, scope in booking.diet_needs]
    for scope, out in excluded:
        if scope == "enfants":
            kids_out |= out
        else:                                         # « adulte » : une personne de plus ne peut pas en manger
            adults_out += out.astype(int)
    children = (~kids_out).astype(int) * booking.children
    adults = (booking.adults - adults_out).clip(lower=0)
    if slot.for_athletes:
        return (booking.athletes - adults_out).clip(lower=0)
    if slot.for_children and booking.children > 0:
        return children
    return children + adults


def _contains_any(df: pd.DataFrame, allergies: tuple[str, ...]) -> pd.Series:
    out = pd.Series(False, index=df.index)
    for allergy in allergies:
        out |= contains_allergen(df, allergy)
    return out


def _fill_slot(df: pd.DataFrame, pools: list[pd.Index], slot_key: str, booking: Booking, base_ok: pd.Series,
               safe_ok: pd.Series, used_groups: set[str]) -> tuple[pd.DataFrame, str] | None:
    """Trouve les candidats d'un emplacement : (classement, rayon)."""
    slot = SLOTS[slot_key]
    slot_ok = base_ok & diet_ok(df, booking.shared_diet, slot.vegetarian_by_nature)
    if slot.for_athletes:
        slot_ok &= sport_ok(df)
    if slot.single_ingredient and booking.allergies:  # allergènes déduits de la catégorie, pas supposés
        safe_ok = safe_ok | (df["allergen_status"].eq("inconnu")
                             & ~_contains_any(df, booking.allergies))
    everyone_diets = slot_ok.copy()
    for diet, _ in booking.diet_needs:               # les régimes d'une partie du groupe, respectés si possible
        everyone_diets &= diet_ok(df, diet, slot.vegetarian_by_nature)
    # 1. un produit qui convient à tout le monde, en essayant les viviers dans l'ordre
    for pool, idx in zip(slot.pools, pools):
        ok = idx[(everyone_diets.loc[idx] & safe_ok.loc[idx]).to_numpy()]
        ranked = _rank(df, ok, booking, slot.local, used_groups, slot.for_athletes)
        if not ranked.empty:
            return ranked, pool.label or slot.aisle
    # 2. une allergie ou un régime ne concerne qu'une partie du groupe : un produit qui ne lui convient pas est
    #    accepté s'il reste quelqu'un pour le manger ; il sera clairement signalé.
    if booking.has_partial_needs:
        shared_ok = allergy_safe(df, booking.shared_allergies)   # statut inconnu refusé s'il y a une allergie commune
        if slot.single_ingredient and booking.shared_allergies:
            shared_ok = shared_ok | (df["allergen_status"].eq("inconnu")
                                     & ~_contains_any(df, booking.shared_allergies))
        for pool, idx in zip(slot.pools, pools):
            ok = idx[(slot_ok.loc[idx] & shared_ok.loc[idx]).to_numpy()]
            ok = ok[(_eaters(df.loc[ok], slot_key, booking) > 0).to_numpy()]
            ranked = _rank(df, ok, booking, slot.local, used_groups, slot.for_athletes)
            if not ranked.empty:
                return ranked, pool.label or slot.aisle
    return None


def _gap_reason(slot_key: str, booking: Booking) -> str:
    if slot_key == "lait" and "Lait" in booking.allergies:
        return "rien de sûr sans lait dans notre sélection : pensez à une boisson à l'avoine ou au soja"
    if booking.shared_diet != "Aucun":
        return f"rien de confirmé {booking.shared_diet.lower()} qui convienne aussi aux allergies"
    return "aucun produit ne convient à toutes vos demandes"


def compose_basket(
    df: pd.DataFrame,
    pools: Mapping[str, list[pd.Index]],
    booking: Booking,
    swaps: Mapping[str, int] | None = None,
    removed: Iterable[str] = (),
) -> Basket:
    """Compose le panier.

    swaps   : pour un emplacement, le rang de l'alternative choisie (0 = meilleur produit).
    removed : emplacements que l'hôte a retirés.
    """
    swaps = dict(swaps or {})
    removed = set(removed)
    base_ok = base_constraints(df, booking)
    safe_ok = allergy_safe(df, booking.allergies)

    basket = Basket(booking=booking)
    used_groups: set[str] = set()
    for slot_key in plan_slots(booking):
        if slot_key in removed:
            continue
        found = _fill_slot(df, pools[slot_key], slot_key, booking, base_ok, safe_ok, used_groups)
        if found is None:
            basket.gaps.append(SlotGap(slot_key, SLOTS[slot_key].label, _gap_reason(slot_key, booking)))
            continue
        ranked, aisle = found
        top = ranked.head(N_ALTERNATIVES)
        options = [
            _to_item(row, row[["familiarity", "nutrition", "popularity", "score"]], slot_key, booking, aisle)
            for _, row in top.iterrows()
        ]
        choice = options[min(swaps.get(slot_key, 0), len(options) - 1)]
        basket.items.append(choice)
        basket.alternatives[slot_key] = options
        used_groups.add(str(top.iloc[options.index(choice)]["product_group"]))
    return basket
