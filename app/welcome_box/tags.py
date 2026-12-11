"""Étiquettes affichées sur les produits, calculées à partir des colonnes déjà chargées (aucune colonne en plus).

Chaque étiquette repose sur une donnée vérifiable ; dans le doute, on n'affiche rien.
"""

from __future__ import annotations

import re

import pandas as pd

GLUTEN_FREE = re.compile(r",en:(?:gluten-free|products-without-gluten|no-gluten)[a-z-]*,")
LOW_SUGAR_MAX = 5.0          # g de sucres pour 100 g (repère « pauvre en sucres » de l'étiquetage européen)

# Ordre d'affichage : les plus utiles à l'hôte d'abord
TAG_ORDER = ("Sans gluten", "Végane", "Peu sucré", "Peu transformé", "Artisanal")


def product_tags(row: pd.Series) -> tuple[str, ...]:
    tags = set()
    if GLUTEN_FREE.search(row["_categories"]):
        tags.add("Sans gluten")
    if row["vegan_status"] == "oui":
        tags.add("Végane")
    if pd.notna(row["sugars_100g"]) and row["sugars_100g"] <= LOW_SUGAR_MAX:
        tags.add("Peu sucré")
    if row["nova_group"] in (1, 2):                # aliments bruts ou très peu transformés
        tags.add("Peu transformé")
    if row["is_artisanal"]:
        tags.add("Artisanal")
    return tuple(t for t in TAG_ORDER if t in tags)
