"""La preuve : sur des réservations fictives, combien de paniers respectent toutes les contraintes,
et combien de produits sont réellement vendus dans les deux pays ?

Chaque contrôle est refait à partir des données brutes du produit, indépendamment de la logique
qui a composé le panier : c'est un audit, pas une auto-évaluation.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from datetime import time

import pandas as pd

from .basket import compose_basket
from .scoring import contains_allergen
from .config import (
    ALLERGENS, BASKET_MAX, BASKET_MIN, COUNTRIES, DIET_RULES, SLOTS, SPORT_MAX_SUGARS, SPORT_MIN_PROTEINS,
)
from .models import Basket, Booking

FAMILY_NAMES = ["Becker", "Janssen", "Smith", "Dubois", "Miller", "García", "Keller", "Rossi", "Schmidt", "de Vries",
                "Brown", "Peeters", "Johnson", "López", "Meier", "Bianchi", "Weber", "Bakker", "Taylor", "Martin"]


def make_bookings(n: int = 20, seed: int = 42) -> list[Booking]:
    """Réservations fictives variées et reproductibles (même graine → mêmes réservations)."""
    rng = random.Random(seed)
    countries = list(COUNTRIES)
    bookings = []
    for i in range(n):
        children = rng.choice([0, 0, 1, 1, 2])
        adults = rng.choice([1, 2, 2, 2, 3, 4])
        allergies = tuple(a for a in ["Lait", "Gluten", "Fruits à coque", "Œuf"] if rng.random() < 0.2)
        athletes = rng.choice([0, 0, 0, 1, 2])
        bookings.append(Booking(
            guests=f"Famille {FAMILY_NAMES[i % len(FAMILY_NAMES)]}",
            country=countries[i % len(countries)],
            adults=adults,
            children=children,
            children_ages="",
            athletes=min(athletes, adults),
            arrival_time=time(rng.choice([7, 9, 10, 13, 16, 18, 20, 21, 22, 23, 0]), rng.choice([0, 15, 30, 45])),
            allergies=allergies,
            allergy_scope="tous",
            allergy_scopes=tuple((a, rng.choice(["tous", "enfants", "adulte"] if children else ["tous", "adulte"]))
                                 for a in allergies),
            diet=rng.choices(["Aucun", "Végétarien", "Végane"], weights=[75, 15, 10])[0],
            partial_diets=((rng.choice(["Végétarien", "Végane"]), rng.choice(["adulte", "enfants"])),)
            if rng.random() < 0.25 else (),
        ))
    return bookings


def audit_basket(basket: Basket, df: pd.DataFrame) -> dict:
    """Contrôle un panier produit par produit, à partir des colonnes du fichier nettoyé."""
    b = basket.booking
    rows = df.set_index("code", drop=False).loc[[i.code for i in basket.items]] if basket.items else df.iloc[0:0]
    country_tag = f",{b.country_info.tag},"

    # Allergies : aucune allergie commune dans le panier ; une allergie partielle n'est permise que si le produit
    # le signale (not_for) et, pour celle des enfants, s'il n'est pas destiné aux enfants.
    allergy_ok = True
    for item, (_, row) in zip(basket.items, rows.iterrows()):
        # statut inconnu : on suppose tous les allergènes, sauf pour un produit à ingrédient unique (lait, jus),
        # dont les allergènes se lisent dans la catégorie
        unknown = bool(b.allergies) and row["allergen_status"] == "inconnu" and not SLOTS[item.slot].single_ingredient
        for allergy in b.allergies:
            present = (unknown or any(f",{t}," in row["_allergens"] for t in ALLERGENS[allergy])
                       or bool(contains_allergen(row.to_frame().T, allergy).iloc[0]))
            if not present:
                continue
            scope = b.scope(allergy)
            if scope == "tous" or allergy not in item.not_for:
                allergy_ok = False
            if scope == "enfants" and item.who in ("Tous", "Enfants"):
                allergy_ok = False

    def respects(diet, item, row) -> bool:
        column, accepted = DIET_RULES[diet]
        extra = ("inconnu",) if diet == "Végétarien" and SLOTS[item.slot].vegetarian_by_nature else ()
        return row[column] in (*accepted, *extra)

    # Régime de tout le groupe : toujours respecté. Régime d'une partie : sinon, le produit doit le signaler
    # (diet_not_for) et, pour celui des enfants, ne pas leur être destiné.
    diet_ok = True
    for item, (_, row) in zip(basket.items, rows.iterrows()):
        if b.shared_diet in DIET_RULES and not respects(b.shared_diet, item, row):
            diet_ok = False
        for diet, scope in b.diet_needs:
            if not respects(diet, item, row):
                if diet not in item.diet_not_for or (scope == "enfants" and item.who in ("Tous", "Enfants")):
                    diet_ok = False

    alcohol_ok = not rows["alcohol_level"].eq("oui").any() and not (b.children and rows["alcohol_level"].ne("non").any())
    format_ok = not rows["format_vrac"].any() and not rows["nutrition_suspect"].any()
    distinct_ok = rows["product_group"].is_unique
    size_ok = BASKET_MIN <= basket.size <= BASKET_MAX

    sport_ok = True
    for item, (_, row) in zip(basket.items, rows.iterrows()):
        if item.slot == "sport" and not (row["proteins_100g"] >= SPORT_MIN_PROTEINS
                                         and row["sugars_100g"] <= SPORT_MAX_SUGARS):
            sport_ok = False
    if b.athletes and basket.item("sport") is None and all(g.slot != "sport" for g in basket.gaps):
        sport_ok = False                              # un sportif déclaré doit avoir son produit (ou un manque signalé)

    # Voyageurs français : la familiarité est automatique (tout est vendu en France), on ne la compte pas
    # dans l'indicateur, pour ne pas le gonfler artificiellement.
    familiar_items = [] if b.is_domestic else [i for i in basket.items if not i.local]
    familiar_rows = rows[[not i.local for i in basket.items]] if basket.items else rows
    familiar_checked = 0 if b.is_domestic else familiar_rows["_countries"].str.contains(country_tag, regex=False).sum()

    checks = {
        "Taille 6–8": size_ok,
        "Contrôle allergies": allergy_ok,
        "Contrôle régime": diet_ok,
        "Sans alcool": alcohol_ok,
        "Format et données": format_ok,
        "Sans doublon": distinct_ok,
        "Sportif": sport_ok,
    }
    return {
        "Réservation": b.guests,
        "Pays": b.country,
        "Personnes": f"{b.adults} ad. + {b.children} enf." + (f" ({b.athletes} sportif)" if b.athletes else ""),
        "Allergies": ", ".join(b.allergies) or "—",
        "Régime": ", ".join([b.shared_diet] * (b.shared_diet != "Aucun") + [f"{d} ({s})" for d, s in b.diet_needs]) or "—",
        "Produits": basket.size,
        "Familiers": "— (France)" if b.is_domestic else f"{familiar_checked} / {len(familiar_items)}",
        "_familiar": int(familiar_checked),
        "_familiar_total": len(familiar_items),
        "Nutri-Score moyen": (basket.nutriscore_mean or "—").upper(),
        "Manquants": ", ".join(g.label for g in basket.gaps) or "—",
        **checks,
        "Tout respecté": all(checks.values()),
    }


def evaluate(df: pd.DataFrame, pools: Mapping, bookings: list[Booking]) -> pd.DataFrame:
    return pd.DataFrame([audit_basket(compose_basket(df, pools, b), df) for b in bookings])
