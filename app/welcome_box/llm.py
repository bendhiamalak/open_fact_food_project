"""Assistant « intelligent » : un modèle de langage (repris de la branche chatbot) qui comprend des phrases libres.

- Fournisseurs, par ordre de priorité : Groq, puis Mistral, puis OpenAI (clé dans app/.env ou chatbot/.env).
- Le modèle ne décide de rien seul : il propose des changements en JSON, que l'appli **valide** (valeurs permises,
  bornes) avant de recomposer le panier. Les chiffres du panier viennent toujours du calcul de l'appli.
- Sans clé, sans réseau ou en cas d'erreur, l'appli revient à l'assistant par mots-clés (welcome_box.assistant).
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path

from .config import ALLERGENS, COUNTRIES, LANGUAGES, SLOTS
from .models import SCOPES, Basket, Booking

APP_DIR = Path(__file__).resolve().parents[1]
ENV_FILES = (APP_DIR / ".env", APP_DIR.parent / "chatbot" / ".env")

PROVIDERS = (  # (variable d'environnement, base_url, modèle, libellé)
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b", "Groq"),
    ("MISTRAL_API_KEY", "https://api.mistral.ai/v1", "mistral-small-latest", "Mistral"),
    ("OPENAI_API_KEY", None, "gpt-4o-mini", "OpenAI"),
)
DIET_NAMES = ("Végétarien", "Végane")


class LlmUnavailable(RuntimeError):
    """Pas de clé, pas de bibliothèque, pas de réseau ou réponse illisible : on passe au mode simple."""


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for path in ENV_FILES:
        if path.exists():
            load_dotenv(path, override=False)


def _secret(name: str) -> str | None:
    """Clé lue dans les variables d'environnement (app/.env en local), sinon dans les « Secrets » de Streamlit
    (Streamlit Community Cloud)."""
    if os.getenv(name):
        return os.environ[name]
    try:
        import streamlit as st

        value = st.secrets.get(name)
    except Exception:                                 # pas de fichier de secrets : cas normal en local
        return None
    return str(value) if value else None


def provider() -> tuple[str, str | None, str, str] | None:
    """(clé, base_url, modèle, libellé) du premier fournisseur configuré, ou None."""
    _load_env()
    for env, base_url, model, label in PROVIDERS:
        key = _secret(env)
        if key:
            return key, base_url, model, label
    return None


def available() -> bool:
    try:
        import openai  # noqa: F401
    except ImportError:
        return False
    return provider() is not None


def provider_label() -> str:
    found = provider()
    return found[3] if found else ""


# ------------------------------------------------------------------------------------------------
# Ce que le modèle voit
# ------------------------------------------------------------------------------------------------
SYSTEM = """Tu es l'assistant de Welcome Box. Tu aides un hôte Airbnb à décrire ses voyageurs et à ajuster le panier
petit-déjeuner que l'application compose pour eux.

Tu peux :
1. Remplir ou modifier la réservation à partir de ce que dit l'hôte (même plusieurs informations dans une phrase).
2. Remplacer, retirer ou remettre un produit du panier.
3. Répondre à une question sur le panier, UNIQUEMENT avec les informations ci-dessous.

Règles strictes :
- N'invente jamais de chiffre ni de produit : cite seulement ce qui figure dans la réservation ou le panier ci-dessous.
- Le panier est recalculé par l'application après tes changements : ne décris pas les nouveaux produits, dis
  seulement ce que tu as compris et changé.
- Valeurs permises :
  * country : {countries}
  * allergies[].name : {allergens} ; allergies[].who : "tous", "enfants" ou "adulte"
  * diets[].name : "Végétarien" ou "Végane" ; diets[].who : "tous", "enfants" ou "adulte"
  * arrival_time : "HH:MM" (24 h) ; card_language : {languages}
  * slot (produit) : {slots}
- "allergies" et "diets" remplacent la liste complète : recopie celles qui restent. Liste vide = aucune.
- « who » : une personne adulte nommée (la maman, le papa, madame, monsieur, un parent, l'un d'eux) = "adulte" ;
  un enfant (le petit, la petite, leur fils, leur fille) = "enfants" ; sans précision = "tous".
- guests : « Famille » + le nom complet, particules comprises (« Famille de Vries », « Famille Van Dam »).
- N'inclus dans "updates" que les champs qui changent.
- « Remplace », « change », « un autre » + un produit : mets basket.swap = son slot, sans poser de question
  (l'application choisit elle-même le meilleur produit suivant). « Retire / enlève » : basket.remove.
  « Remets / rajoute » : basket.restore.
- Si l'hôte décrit de nouveaux voyageurs (autre nom de famille), remplace toute la réservation par ce qu'il dit.
- Réponds en français, en une ou deux phrases, et TOUJOURS avec un JSON valide, sans texte autour :
{{"message": "...", "updates": {{...}}, "basket": {{"swap": null, "remove": null, "restore": null}}}}

Réservation actuelle :
{booking}

Panier actuel :
{basket}"""


def _booking_json(b: Booking) -> str:
    return json.dumps({
        "guests": b.guests, "country": b.country, "adults": b.adults, "children": b.children,
        "children_ages": b.children_ages, "athletes": b.athletes, "arrival_day": b.arrival_day,
        "arrival_time": f"{b.arrival_time.hour:02d}:{b.arrival_time.minute:02d}", "city": b.city, "host": b.host,
        "card_language": b.language,
        "allergies": [{"name": a, "who": b.scope(a)} for a in b.allergies],
        "diets": ([{"name": b.shared_diet, "who": "tous"}] if b.shared_diet != "Aucun" else [])
        + [{"name": d, "who": s} for d, s in b.diet_needs],
    }, ensure_ascii=False)


def _basket_json(basket: Basket) -> str:
    return json.dumps([{
        "slot": i.slot, "rayon": i.aisle, "produit": i.name, "marque": i.brand, "nutriscore": (i.nutriscore or "").upper(),
        "connu_chez_eux": i.familiar, "pour": i.who, "a_eviter_si": list(i.not_for) + list(i.diet_not_for),
        "etiquettes": list(i.tags),
    } for i in basket.items] + [{"slot": g.slot, "manquant": g.reason} for g in basket.gaps], ensure_ascii=False)


# ------------------------------------------------------------------------------------------------
# Validation : le modèle propose, l'appli dispose
# ------------------------------------------------------------------------------------------------
def _int(value, low: int, high: int) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if low <= number <= high else None


def _scoped(items, names: tuple[str, ...]) -> list[tuple[str, str]] | None:
    if not isinstance(items, list):
        return None
    out = []
    for entry in items:
        if isinstance(entry, str):
            entry = {"name": entry, "who": "tous"}
        if not isinstance(entry, dict):
            continue
        name = next((n for n in names if n.lower() == str(entry.get("name", "")).strip().lower()), None)
        who = str(entry.get("who", "tous")).strip().lower()
        if name:
            out.append((name, who if who in SCOPES else "tous"))
    return out


def validate_updates(updates: dict, booking: Booking) -> dict:
    """Transforme les changements proposés par le modèle en changements sûrs pour la réservation."""
    if not isinstance(updates, dict):
        return {}
    changes: dict = {}
    for key in ("guests", "children_ages", "arrival_day", "city", "host"):
        if isinstance(updates.get(key), str) and updates[key].strip():
            changes[key] = updates[key].strip()[:60]
    country = str(updates.get("country", "")).strip().lower()
    match = next((c for c in COUNTRIES if c.lower() == country), None)
    if match:
        changes["country"] = match
    for key, high in (("adults", 10), ("children", 10)):
        if key in updates and (number := _int(updates[key], 0, high)) is not None:
            changes[key] = number
    if "athletes" in updates and (number := _int(updates["athletes"], 0, 10)) is not None:
        changes["athletes"] = min(number, changes.get("adults", booking.adults))
    if isinstance(updates.get("arrival_time"), str):
        m = re.fullmatch(r"\s*(\d{1,2})[:h](\d{2})?\s*", updates["arrival_time"])
        if m and int(m.group(1)) < 24 and int(m.group(2) or 0) < 60:
            changes["arrival_time"] = time(int(m.group(1)), int(m.group(2) or 0))
            changes["moment_override"] = None
    if updates.get("card_language") in LANGUAGES:
        changes["card_language"] = updates["card_language"]
    allergies = _scoped(updates.get("allergies"), tuple(ALLERGENS))
    if allergies is not None:
        changes["allergies"] = tuple(a for a, _ in allergies)
        changes["allergy_scopes"] = tuple(allergies)
    diets = _scoped(updates.get("diets"), DIET_NAMES)
    if diets is not None:
        group = [d for d, s in diets if s == "tous"]
        changes["diet"] = "Végane" if "Végane" in group else ("Végétarien" if group else "Aucun")
        changes["partial_diets"] = tuple((d, s) for d, s in diets if s != "tous")
    if changes.get("adults", booking.adults) + changes.get("children", booking.children) == 0:
        changes.pop("adults", None)
        changes.pop("children", None)
    return changes


@dataclass
class LlmReply:
    message: str
    booking_changes: dict = field(default_factory=dict)
    swap: str | None = None
    remove: str | None = None
    restore: str | None = None


def respond(message: str, booking: Booking, basket: Basket, history: list[dict], client=None) -> LlmReply:
    """Demande au modèle ; lève LlmUnavailable si ce n'est pas possible (l'appli passe alors au mode simple)."""
    found = provider()
    if client is None:
        if found is None:
            raise LlmUnavailable("aucune clé API")
        try:
            from openai import OpenAI
        except ImportError as err:
            raise LlmUnavailable("bibliothèque openai absente") from err
        key, base_url, model, _ = found
        client = OpenAI(api_key=key, base_url=base_url, timeout=20) if base_url else OpenAI(api_key=key, timeout=20)
    else:
        model = found[2] if found else "test"

    system = SYSTEM.format(
        countries=", ".join(COUNTRIES), allergens=", ".join(ALLERGENS), languages=", ".join(LANGUAGES),
        slots=", ".join(f"{k} ({s.label})" for k, s in SLOTS.items()),
        booking=_booking_json(booking), basket=_basket_json(basket),
    )
    messages = [{"role": "system", "content": system}]
    messages += [{"role": m["role"], "content": m["content"]} for m in history[-8:]]
    messages.append({"role": "user", "content": message})
    try:
        response = client.chat.completions.create(model=model, messages=messages, temperature=0.2, max_tokens=700,
                                                  response_format={"type": "json_object"})
        raw = response.choices[0].message.content or ""
        start, end = raw.find("{"), raw.rfind("}") + 1
        data = json.loads(raw[start:end])
    except Exception as err:                         # réseau, quota, JSON invalide…
        raise LlmUnavailable(str(err)) from err

    basket_action = data.get("basket") if isinstance(data.get("basket"), dict) else {}
    slot = lambda key: basket_action.get(key) if basket_action.get(key) in SLOTS else None  # noqa: E731
    return LlmReply(
        message=str(data.get("message", "")).strip() or "C'est noté.",
        booking_changes=validate_updates(data.get("updates") or {}, booking),
        swap=slot("swap"), remove=slot("remove"), restore=slot("restore"),
    )
