"""Chargement des produits nettoyés (notebook 02_nettoyage) et préparation des viviers par emplacement."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .config import PRODUCTS_FRANCE, SLOTS, Pool

# Les 22 colonnes dont l'appli a besoin, sur les 30 du fichier nettoyé (règle R19).
# Les autres nutriments (sel, graisses, calcium…) restent dans le fichier pour l'étude de similarité,
# mais l'appli n'en a pas besoin : le Nutri-Score les résume déjà.
APP_COLUMNS = [
    # afficher le produit et l'identifier (photo, doublons)
    "code", "product_name", "brands", "quantity", "product_group",
    # choisir le rayon (emplacement du panier)
    "categories_tags", "categories_files",
    # familiarité et popularité
    "countries_tags", "n_countries", "scans_n",
    # nutrition
    "nutriscore_grade", "nova_group", "nutrition_suspect", "is_artisanal",
    # profil sportif : riche en protéines, peu sucré
    "proteins_100g", "sugars_100g",
    # sécurité, régime, format
    "allergens_tags", "allergen_status", "alcohol_level", "vegan_status", "vegetarian_status", "format_vrac",
]
REQUIRED_COLUMNS = set(APP_COLUMNS)


class DataError(RuntimeError):
    """Le fichier de données est absent ou n'a pas le format attendu."""


def _wrap(tags: pd.Series) -> pd.Series:
    """Entoure une liste de tags de virgules pour des recherches exactes (« ,en:milk, »)."""
    return "," + tags.fillna("").astype(str) + ","


def load_products(path: Path | str = PRODUCTS_FRANCE) -> pd.DataFrame:
    """Charge les produits vendus en France et prépare les colonnes utilisées par le score."""
    path = Path(path)
    if not path.exists():
        raise DataError(
            f"Fichier introuvable : {path}. Lancez d'abord le notebook notebooks/02_nettoyage.ipynb."
        )
    header = pd.read_csv(path, nrows=0).columns
    missing = REQUIRED_COLUMNS - set(header)
    if missing:
        raise DataError(f"Colonnes manquantes dans {path.name} : {', '.join(sorted(missing))}")
    df = pd.read_csv(path, usecols=APP_COLUMNS, dtype={"code": str}, low_memory=False)

    df["brands"] = df["brands"].fillna("").str.split(",").str[0].str.strip()
    df["quantity"] = df["quantity"].fillna("")
    for col in ("is_artisanal", "format_vrac", "nutrition_suspect"):
        df[col] = df[col].astype(str).str.lower().eq("true")
    for col in ("n_countries", "scans_n", "nova_group", "proteins_100g", "sugars_100g"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Versions entourées de virgules : recherche exacte d'un tag, sans faux positifs
    df["_countries"] = _wrap(df["countries_tags"])
    df["_allergens"] = _wrap(df["allergens_tags"])
    df["_categories"] = _wrap(df["categories_tags"])
    df["_files"] = _wrap(df["categories_files"])
    return df.reset_index(drop=True)


def pool_mask(df: pd.DataFrame, pool: Pool) -> pd.Series:
    """Produits qui appartiennent à un vivier (fichiers d'origine + motifs de catégories)."""
    in_files = np.zeros(len(df), dtype=bool)
    for f in pool.files:
        in_files |= df["_files"].str.contains(f",{f},", regex=False).to_numpy()
    mask = in_files & df["_categories"].str.contains(pool.include, regex=True).to_numpy()
    if pool.exclude:
        mask &= ~df["_categories"].str.contains(pool.exclude, regex=True).to_numpy()
    return pd.Series(mask, index=df.index)


def build_pools(df: pd.DataFrame) -> dict[str, list[pd.Index]]:
    """Pour chaque emplacement, les index des produits de chacun de ses viviers (dans l'ordre d'essai)."""
    return {key: [df.index[pool_mask(df, pool)] for pool in slot.pools] for key, slot in SLOTS.items()}


@lru_cache(maxsize=2)
def load_catalog(path: str = str(PRODUCTS_FRANCE)) -> tuple[pd.DataFrame, dict[str, list[pd.Index]]]:
    """Produits + viviers, calculés une seule fois par fichier."""
    df = load_products(path)
    return df, build_pools(df)
