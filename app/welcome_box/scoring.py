"""Contraintes (ce qui est interdit) et score (ce qui est préféré).

- Les **contraintes** sont dures : un produit qui ne les respecte pas n'entre jamais dans le panier.
- Le **score** classe les produits restants : familiarité × nutrition × popularité.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (
    ALLERGEN_CATEGORY_GUARDS, ALLERGENS, ARTISANAL_NUTRITION, DIET_RULES, LATIN_NAME, LOCAL_WEIGHTS, NOVA4_PENALTY,
    NUTRISCORE_POINTS, SPORT_MAX_SUGARS, SPORT_MIN_PROTEINS, SPORT_WEIGHTS, WEIGHTS,
)
from .models import Booking


# ------------------------------------------------------------------------------------------------
# Contraintes
# ------------------------------------------------------------------------------------------------
def base_constraints(df: pd.DataFrame, booking: Booking) -> pd.Series:
    """Contraintes valables pour tout le panier, hors allergies."""
    graded = df["nutriscore_grade"].isin(list(NUTRISCORE_POINTS))
    ok = (
        (graded | df["is_artisanal"])                          # qualité : un Nutri-Score, sauf artisanal (R4)
        & ~df["format_vrac"]                                   # pas de format trop grand (R11)
        & ~df["nutrition_suspect"]                             # pas de données douteuses (R13)
        & df["alcohol_level"].ne("oui")                        # jamais d'alcool au petit-déjeuner (R9)
        & df["product_name"].str.match(LATIN_NAME, na=False)  # nom lisible sur la liste de courses
    )
    if booking.children > 0:
        ok &= df["alcohol_level"].eq("non")                    # même pas de traces avec des enfants
    return ok


def diet_ok(df: pd.DataFrame, diet: str, vegetarian_by_nature: bool = False) -> pd.Series:
    """Respect du régime (R10).

    Un statut « inconnu » n'est accepté que pour un produit végétarien par nature (pain, jus, lait…)
    et seulement pour le régime végétarien : Open Food Facts n'analyse presque jamais ces produits.
    """
    if diet not in DIET_RULES:
        return pd.Series(True, index=df.index)
    column, accepted = DIET_RULES[diet]
    if diet == "Végétarien" and vegetarian_by_nature:
        accepted = (*accepted, "inconnu")
    return df[column].isin(accepted)


def allergy_safe(df: pd.DataFrame, allergies: tuple[str, ...]) -> pd.Series:
    """Sûr pour toutes les allergies déclarées, avec trois barrières :

    1. le statut allergènes « inconnu » n'est jamais considéré comme sûr (R6) ;
    2. l'allergène ne doit pas être déclaré dans allergens_tags ;
    3. pour le lait et le gluten, une catégorie évidente exclut aussi le produit, sauf mention contraire
       (substitut végétal, sans gluten), car certaines fiches oublient de déclarer l'allergène.
    """
    if not allergies:
        return pd.Series(True, index=df.index)
    safe = df["allergen_status"].ne("inconnu")
    for allergy in allergies:
        safe &= ~contains_allergen(df, allergy)
    return safe


def contains_allergen(df: pd.DataFrame, allergy: str) -> pd.Series:
    """Le produit contient (ou contient sûrement, d'après sa catégorie) l'allergène."""
    has = pd.Series(False, index=df.index)
    for tag in ALLERGENS[allergy]:
        has |= df["_allergens"].str.contains(f",{tag},", regex=False)
    if allergy in ALLERGEN_CATEGORY_GUARDS:
        risky, unless = ALLERGEN_CATEGORY_GUARDS[allergy]
        has |= df["_categories"].str.contains(risky) & ~df["_categories"].str.contains(unless)
    return has


def allergens_of(row: pd.Series, allergies: tuple[str, ...]) -> tuple[str, ...]:
    """Allergies déclarées que ce produit contient (tags, ou catégorie évidente pour le lait et le gluten)."""
    return tuple(a for a in allergies if bool(contains_allergen(row.to_frame().T, a).iloc[0]))


# ------------------------------------------------------------------------------------------------
# Score
# ------------------------------------------------------------------------------------------------
def familiarity(df: pd.DataFrame, country_tag: str) -> pd.Series:
    """1 si le produit est aussi vendu dans le pays des voyageurs, sinon 0."""
    return df["_countries"].str.contains(f",{country_tag},", regex=False).astype(float)


def nutrition(df: pd.DataFrame) -> pd.Series:
    """Nutri-Score ramené entre 0 et 1, moins une pénalité pour les produits ultra-transformés."""
    points = df["nutriscore_grade"].map(NUTRISCORE_POINTS)
    points = points.where(points.notna(), np.where(df["is_artisanal"], ARTISANAL_NUTRITION, 0.3))
    points = points - NOVA4_PENALTY * df["nova_group"].eq(4)
    return points.clip(0, 1).astype(float)


def popularity(df: pd.DataFrame) -> pd.Series:
    """Nombre de pays de vente et nombre de scans, ramenés entre 0 et 1 (échelle logarithmique)."""
    countries = np.log1p(df["n_countries"].fillna(1)) / np.log1p(10)
    scans = np.log1p(df["scans_n"].fillna(0)) / np.log1p(50)
    return (0.5 * countries.clip(0, 1) + 0.5 * scans.clip(0, 1)).astype(float)


def sport_ok(df: pd.DataFrame) -> pd.Series:
    """Produit pour un sportif : riche en protéines et peu sucré."""
    return (df["proteins_100g"] >= SPORT_MIN_PROTEINS) & (df["sugars_100g"] <= SPORT_MAX_SUGARS)


def proteins(df: pd.DataFrame) -> pd.Series:
    """Protéines ramenées entre 0 et 1 (12 g pour 100 g ou plus = 1)."""
    return (df["proteins_100g"].fillna(0) / 12).clip(0, 1).astype(float)


def score(df: pd.DataFrame, country_tag: str, local: bool = False, sport: bool = False) -> pd.DataFrame:
    """Les composantes et le score final, pour chaque produit."""
    out = pd.DataFrame(index=df.index)
    out["familiarity"] = familiarity(df, country_tag)
    out["nutrition"] = nutrition(df)
    out["popularity"] = popularity(df)
    if sport:
        out["score"] = (
            SPORT_WEIGHTS["familiarity"] * out["familiarity"]
            + SPORT_WEIGHTS["nutrition"] * out["nutrition"]
            + SPORT_WEIGHTS["proteins"] * proteins(df)
        )
    elif local:
        out["score"] = (
            LOCAL_WEIGHTS["local"] * (1 - out["familiarity"])
            + LOCAL_WEIGHTS["nutrition"] * out["nutrition"]
            + LOCAL_WEIGHTS["artisanal"] * df["is_artisanal"].astype(float)
        )
    else:
        out["score"] = (
            WEIGHTS["familiarity"] * out["familiarity"]
            + WEIGHTS["nutrition"] * out["nutrition"]
            + WEIGHTS["popularity"] * out["popularity"]
        )
    return out
