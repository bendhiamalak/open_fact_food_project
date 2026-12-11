"""Photos des produits, récupérées sur l'API publique d'Open Food Facts à partir du code-barres.

Seul le code-barres est envoyé (aucune donnée sur l'hôte ou les voyageurs). Sans réseau, ou si le produit
n'a pas de photo, la fonction renvoie None et l'interface affiche une illustration du rayon.
"""

from __future__ import annotations

import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://world.openfoodfacts.org/api/v2/product/{code}?fields=image_front_small_url,image_front_url"
USER_AGENT = "WelcomeBox/0.1 (prototype etudiant)"


def fetch_front_image(code: str, timeout: float = 4.0) -> str | None:
    """URL de la photo de face du produit (400 px), ou None."""
    request = urllib.request.Request(API.format(code=code), headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            product = json.load(response).get("product") or {}
    except Exception:
        return None
    url = product.get("image_front_small_url") or product.get("image_front_url")
    if not url:
        return None
    return url.replace(".200.jpg", ".400.jpg")


def fetch_front_images(codes: list[str], timeout: float = 4.0) -> dict[str, str | None]:
    """Plusieurs photos en parallèle (un panier = 8 requêtes au plus)."""
    if not codes:
        return {}
    with ThreadPoolExecutor(max_workers=min(8, len(codes))) as pool:
        return dict(zip(codes, pool.map(lambda c: fetch_front_image(c, timeout), codes)))
