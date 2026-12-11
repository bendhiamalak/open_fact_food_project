"""Données de test : un petit catalogue synthétique, et le vrai catalogue quand il est disponible."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from welcome_box.config import PRODUCTS_FRANCE  # noqa: E402
from welcome_box.data import build_pools, load_catalog, load_products  # noqa: E402


def _product(code, name, files, cats, countries="en:france", grade="a", allergens="", status="déclarés",
             vegan="inconnu", vegetarian="inconnu", group=None, **extra):
    row = {
        "code": code, "product_name": name, "brands": "Marque", "quantity": "500 g",
        "categories_tags": cats, "categories_files": files, "countries_tags": countries, "n_countries": 2,
        "scans_n": 10, "nutriscore_grade": grade, "nutriscore_score": 0, "nova_group": 3,
        "energy-kcal_100g": 200, "fat_100g": 5, "saturated-fat_100g": 1, "carbohydrates_100g": 30,
        "sugars_100g": 5, "fiber_100g": 3, "proteins_100g": 5, "salt_100g": 0.5, "calcium_100g": None,
        "allergens_tags": allergens, "allergen_status": status, "alcohol_level": "non", "vegan_status": vegan,
        "vegetarian_status": vegetarian, "is_artisanal": False, "format_vrac": False,
        "product_group": group or name.lower(), "nutrition_suspect": False,
    }
    row.update(extra)
    return row


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Les tests n'appellent jamais un vrai modèle de langage (coût, réseau) : mode simple par défaut."""
    monkeypatch.setattr("welcome_box.llm.available", lambda: False)


@pytest.fixture
def mini_catalog(tmp_path):
    """Un produit (ou deux) par emplacement, avec des pièges : lait non déclaré, alcool, format vrac…"""
    rows = [
        _product("1", "Pain complet", "breads", "en:breads,en:wholemeal-breads", "en:france,en:germany",
                 allergens="en:gluten", vegetarian="inconnu"),
        _product("2", "Muesli fruits", "breakfast_cereals", "en:breakfast-cereals,en:mueslis", "en:france,en:germany",
                 allergens="en:gluten", vegetarian="oui"),
        _product("3", "Confiture fraise", "sweet_spreads", "en:jams,en:fruit-jams", "en:france,en:germany",
                 status="aucun détecté", vegetarian="oui", vegan="oui"),
        _product("4", "Jus d'orange", "fruit_juices", "en:fruit-juices,en:orange-juices", "en:france,en:germany",
                 status="aucun détecté", vegetarian="oui", vegan="oui"),
        _product("5", "Yaourt nature", "yogurts", "en:dairies,en:yogurts", "en:france,en:germany",
                 allergens="en:milk", vegetarian="oui"),
        # piège : laitier, mais la fiche oublie de déclarer le lait
        _product("6", "Yogurt with cream", "yogurts", "en:dairies,en:yogurts", "en:france,en:germany",
                 allergens="", status="aucun détecté", vegetarian="oui"),
        _product("7", "Dessert soja vanille", "desserts", "en:dairy-substitutes,en:soy-desserts", "en:france,en:germany",
                 allergens="en:soybeans", vegetarian="oui", vegan="oui"),
        _product("8", "Lait demi-écrémé", "milks", "en:milks,en:semi-skimmed-milks", "en:france,en:germany",
                 allergens="en:milk", vegetarian="inconnu"),
        _product("9", "Compote pomme", "desserts", "en:compotes,en:apple-compotes", "en:france,en:germany",
                 status="aucun détecté", vegetarian="oui", vegan="oui"),
        _product("10", "Madeleines", "cakes", "en:cakes,en:madeleines", "en:france,en:germany",
                 allergens="en:gluten,en:eggs,en:milk", vegetarian="oui"),
        _product("11", "Pain d'épices", "cakes", "en:cakes,en:gingerbreads", "en:france",
                 allergens="en:gluten", vegetarian="oui", is_artisanal=True),
        # sportif : un skyr riche en protéines, et un yaourt grec trop sucré (piège)
        _product("15", "Skyr nature", "yogurts", "en:dairies,en:yogurts,en:skyrs", "en:france,en:germany", grade="b",
                 allergens="en:milk", vegetarian="oui", proteins_100g=10, sugars_100g=4),
        _product("16", "Yaourt grec miel", "yogurts", "en:dairies,en:yogurts,en:greek-style-yogurts",
                 "en:france,en:germany", allergens="en:milk", vegetarian="oui", proteins_100g=8, sugars_100g=14),
        # pièges : alcool, format vrac, statut allergènes inconnu
        _product("12", "Baba au rhum", "cakes", "en:cakes,en:madeleines", "en:france,en:germany", alcohol_level="oui"),
        _product("13", "Lait 6 x 1 L", "milks", "en:milks,en:semi-skimmed-milks", "en:france,en:germany", format_vrac=True),
        _product("14", "Confiture mystère", "sweet_spreads", "en:jams", "en:france,en:germany", grade="a",
                 status="inconnu", allergens=""),
    ]
    path = tmp_path / "products_france.csv.gz"
    pd.DataFrame(rows).to_csv(path, index=False)
    df = load_products(path)
    return df, build_pools(df)


@pytest.fixture(scope="session")
def real_catalog():
    if not PRODUCTS_FRANCE.exists():
        pytest.skip("données nettoyées absentes : lancez notebooks/02_nettoyage.ipynb")
    return load_catalog(str(PRODUCTS_FRANCE))
