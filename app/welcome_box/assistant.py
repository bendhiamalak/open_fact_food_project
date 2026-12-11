"""Assistant du panier.

Il comprend quelques demandes simples de l'hôte (« ils arrivent à minuit », « sans gluten »,
« remplace le jus »…) et les traduit en changements de la réservation ou du panier.

Règle d'or : l'assistant ne calcule rien et n'invente aucun chiffre. Les chiffres qu'il cite viennent
toujours du panier recomposé par l'application (voir `describe_changes` et `explain_item`).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import time

from .card import greeting
from .config import LANGUAGES, MOMENTS, SLOTS, moment_for_hour
from .models import Basket, BasketItem, Booking

# Mots-clés (sans accents, en minuscules) → emplacement du panier
SLOT_WORDS: dict[str, tuple[str, ...]] = {
    "pain": ("pain", "baguette", "biscotte"),
    "cereales": ("cereale", "muesli", "flocon", "porridge"),
    "tartinable": ("confiture", "miel", "tartin"),
    "jus": ("jus",),
    "laitier": ("yaourt", "yogourt", "laitage", "dessert soja", "dessert vegetal"),
    "lait": ("le lait", "du lait", "lait"),
    "fruit": ("compote", "fruit"),
    "douceur": ("madeleine", "gateau", "biscuit", "douceur", "brioche"),
    "specialite": ("specialite", "local"),
    "sport": ("skyr", "proteine", "sportif", "sportive"),
}

NUMBER_WORDS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}

# Mots qui désignent le pays d'origine (sans accents, minuscules) → libellé du pays
COUNTRY_WORDS = {
    "France": ("france", "francais"),
    "Allemagne": ("allemagne", "allemand"),
    "Pays-Bas": ("pays-bas", "pays bas", "hollande", "neerlandais", "hollandais"),
    "Royaume-Uni": ("royaume-uni", "royaume uni", "angleterre", "anglais", "britannique"),
    "Belgique": ("belgique", "belge"),
    "États-Unis": ("etats-unis", "etats unis", "usa", "americain"),
    "Espagne": ("espagne", "espagnol"),
    "Suisse": ("suisse",),
    "Italie": ("italie", "italien"),
}
DAYS = ("aujourd'hui", "apres-demain", "demain", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def _count(text: str, noun: str) -> int | None:
    m = re.search(r"\b(\d+|un|une|deux|trois|quatre|cinq|six)\s+" + noun, text)
    if not m:
        return None
    return int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]


def extract_booking(message: str, booking: Booking) -> dict:
    """Mode simple (sans modèle de langage) : lit une description de réservation et en tire les champs connus.

    Ex. : « famille Rossi, 2 adultes et 2 enfants de 4 et 7 ans, d'Italie, vendredi à 15h » .
    """
    text = _normalize(message)
    changes: dict = {}
    m = re.search(r"\bfamille\s+([A-ZÀ-ÖØ-Ý][\w'-]+)", message, flags=re.IGNORECASE)
    if m:
        changes["guests"] = f"Famille {m.group(1)[0].upper()}{m.group(1)[1:]}"
    about_language = "carte" in text or "langue" in text          # « la carte en anglais » : une langue, pas un pays
    for country, words in COUNTRY_WORDS.items():
        if not about_language and any(re.search(r"\b" + re.escape(w), text) for w in words):
            changes["country"] = country
            break
    adults = _count(text, r"adultes?")
    if adults is None and "couple" in text:
        adults = 2
    if adults is not None:
        changes["adults"] = adults
    children = _count(text, r"enfants?")
    if children is None and ("sans enfant" in text or "pas d'enfant" in text):
        children = 0
    if children is not None:
        changes["children"] = children
    ages = re.search(r"\b(\d{1,2})(?:\s*(?:,|et)\s*(\d{1,2}))?\s*ans\b", text)
    if ages:
        changes["children_ages"] = f"{ages.group(1)} et {ages.group(2)} ans" if ages.group(2) else f"{ages.group(1)} ans"
    day = next((d for d in DAYS if re.search(r"\b" + d.replace("'", "'?"), text)), None)
    if day:
        changes["arrival_day"] = {"apres-demain": "Après-demain", "aujourd'hui": "Aujourd'hui"}.get(day, day.capitalize())
    new_time = _find_time(text)
    if new_time is not None:
        changes["arrival_time"], changes["moment_override"] = new_time, None
    city = re.search(r"\b(?:logement|appartement|appart|studio|maison)\s+(?:a|à|de)\s+([A-ZÀ-Ö][\w-]+)", message)
    if city:
        changes["city"] = city.group(1)
    return changes

ALLERGY_WORDS: dict[str, tuple[str, ...]] = {
    "Lait": ("lait", "lactose"),
    "Gluten": ("gluten", "ble"),
    "Œuf": ("oeuf",),
    "Fruits à coque": ("fruits a coque", "noix", "noisette", "amande"),
    "Arachide": ("arachide", "cacahuete"),
    "Soja": ("soja",),
    "Sésame": ("sesame",),
}

LANGUAGE_WORDS = {"fr": ("francais",), "de": ("allemand",), "en": ("anglais",), "es": ("espagnol",),
                  "it": ("italien",), "nl": ("neerlandais", "hollandais")}

ADULT_WORDS = ("adulte", "un des parents", "le pere", "la mere", "papa", "maman", "mon mari", "ma femme", "madame",
               "monsieur", "une personne", "quelqu'un", "quelqu un", "l'un d'eux", "l'une d'elles", "un voyageur")

SWAP = ("remplace", "change", "autre", "propose", "different")
REMOVE = ("retire", "enleve", "supprime", "pas besoin", "pas de ")
RESTORE = ("remets", "rajoute", "ajoute", "remettre")
WHY = ("pourquoi", "explique", "justifie")

HELP = (
    "Je peux ajuster le panier. Par exemple :\n"
    "- « Ils arrivent finalement à minuit » (heure d'arrivée)\n"
    "- « L'enfant est aussi allergique au gluten » ou « tout le monde est allergique aux œufs »\n"
    "- « Ils sont végétariens », « un des adultes est sportif »\n"
    "- « Remplace le jus », « retire la compote », « remets la compote »\n"
    "- « Pourquoi ce muesli ? »\n"
    "- « Fais la carte en anglais »"
)


@dataclass
class Intent:
    """Ce que l'hôte demande, traduit en changements."""

    booking_changes: dict = field(default_factory=dict)
    swap: str | None = None
    remove: str | None = None
    restore: str | None = None
    explain: str | None = None
    note: str = ""            # réponse quand il n'y a rien à recalculer
    understood: bool = True


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("œ", "oe"))
    return "".join(c for c in text if not unicodedata.combining(c))


def _find_slot(text: str) -> str | None:
    for slot, words in SLOT_WORDS.items():
        if any(w in text for w in words):
            return slot
    return None


def _find_time(text: str) -> time | None:
    if "minuit" in text:
        return time(0, 0)
    if re.search(r"\bmidi\b", text):
        return time(12, 0)
    m = re.search(r"\b(\d{1,2})\s*(?:h|:)\s*(\d{2})?\b", text)
    if m and int(m.group(1)) < 24:
        return time(int(m.group(1)), int(m.group(2) or 0))
    return None


def parse(message: str, booking: Booking) -> Intent:
    text = _normalize(message)

    # 0. description d'une réservation (plusieurs informations d'un coup) : on remplit le formulaire
    described = extract_booking(message, booking)
    if len(described) >= 2 or {"guests", "adults", "children", "country"} & described.keys():
        base = booking
        if described.get("guests", booking.guests) != booking.guests:   # nouvelle famille : on repart de zéro
            fresh = {"allergies": (), "allergy_scopes": (), "diet": "Aucun", "partial_diets": (), "athletes": 0,
                     "children_ages": "", "card_language": None}
            described = {**fresh, **described}
            base = booking.with_changes(**fresh)
        for allergy, words in ALLERGY_WORDS.items():          # allergies citées dans la même phrase
            if ("allerg" in text or "sans " in text) and any(w in text for w in words):
                scope = "enfants" if any(w in text for w in ("enfant", "petit", "fils", "fille")) else "tous"
                updated = base.with_changes(**{k: v for k, v in described.items() if k in ("adults", "children")})
                updated = updated.with_allergy(allergy, scope)
                base = updated
                described["allergies"], described["allergy_scopes"] = updated.allergies, updated.allergy_scopes
        return Intent(booking_changes=described)

    # 1. heure d'arrivée
    new_time = _find_time(text)
    if new_time is not None:
        return Intent(booking_changes={"arrival_time": new_time, "moment_override": None})

    # 2. langue de la carte
    if "carte" in text or "langue" in text:
        for lang, words in LANGUAGE_WORDS.items():
            if any(w in text for w in words):
                return Intent(booking_changes={"card_language": lang})

    # 3. régime (« ils sont végétariens », « un des adultes est végane », « l'enfant est végétarien »)
    if "aucun regime" in text or "pas de regime" in text:
        return Intent(booking_changes={"diet": "Aucun", "partial_diets": ()})
    diet = "Végane" if ("vegan" in text or "vegetalien" in text) else "Végétarien" if "vegetarien" in text else None
    if diet:
        if "enfant" in text or "fils" in text or "fille" in text:
            scope = "enfants"
        elif any(w in text for w in ADULT_WORDS):
            scope = "adulte"
        else:
            scope = "tous"
        if scope == "tous":
            return Intent(booking_changes={"diet": diet})
        partial = tuple((d, s) for d, s in booking.partial_diets if d != diet) + ((diet, scope),)
        return Intent(booking_changes={"partial_diets": partial})

    # 4. explication
    if any(w in text for w in WHY):
        slot = _find_slot(text)
        return Intent(explain=slot) if slot else Intent(note="De quel produit parlez-vous ? (pain, muesli, jus…)")

    # 5. remplacer, retirer, remettre un produit
    slot = _find_slot(text)
    if slot and any(w in text for w in SWAP):
        return Intent(swap=slot)
    if slot and any(w in text for w in RESTORE):
        return Intent(restore=slot)
    if slot and any(w in text for w in REMOVE) and "allerg" not in text:
        return Intent(remove=slot)

    # 6. adultes sportifs (« un des adultes est sportif », « ils sont deux sportifs », « plus de sportif »)
    if "sport" in text or "musculation" in text or "proteine" in text:
        if any(w in text for w in ("plus de sportif", "pas sportif", "aucun sportif", "personne n'est sportif")):
            return Intent(booking_changes={"athletes": 0})
        m = re.search(r"\b(\d+|un|une|deux|trois|quatre)\s+(?:adultes?\s+)?sporti", text)
        wanted = (int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]) if m else 1
        if "tous" in text and "sporti" in text:
            wanted = booking.adults
        return Intent(booking_changes={"athletes": max(1, min(wanted, booking.adults))})

    # 7. allergies (« allergique au gluten », « sans œuf »)
    if "allerg" in text or "sans " in text:
        found = [a for a, words in ALLERGY_WORDS.items() if any(w in text for w in words)]
        if found:
            if "tout le monde" in text or re.search(r"\btous\b", text):
                scope = "tous"
            elif "enfant" in text or "fils" in text or "fille" in text or "bebe" in text:
                scope = "enfants"
            elif any(w in text for w in ADULT_WORDS):
                scope = "adulte"
            else:
                scope = "tous"                         # sans précision, on protège tout le monde
            updated = booking
            for allergy in found:
                updated = updated.with_allergy(allergy, scope)
            return Intent(booking_changes={"allergies": updated.allergies, "allergy_scopes": updated.allergy_scopes})

    return Intent(note=HELP, understood=False)


# ------------------------------------------------------------------------------------------------
# Réponses : uniquement des faits tirés des paniers calculés par l'application
# ------------------------------------------------------------------------------------------------
def _fmt_time(t: time) -> str:
    return f"{t.hour:02d} h {t.minute:02d}"


NUTRI_WORDS = {"a": "excellente", "b": "bonne", "c": "moyenne", "d": "faible", "e": "très faible"}


def explain_item(item: BasketItem, booking: Booking) -> str:
    """Pourquoi ce produit, en mots simples pour l'hôte."""
    country = booking.country_info
    brand = item.brand.split(" - ")[0][:40]
    lines = [f"J'ai choisi **{item.name}**" + (f" ({brand})" if brand else "") + " :"]
    if item.nutriscore:
        lines.append(f"- qualité nutritionnelle {NUTRI_WORDS[item.nutriscore]} (Nutri-Score {item.nutriscore.upper()})")
    else:
        lines.append("- produit artisanal, sans Nutri-Score")
    if item.local and booking.is_domestic:
        lines.append("- une douceur artisanale, pour une touche maison")
    elif item.local:
        lines.append(f"- une spécialité française qu'on ne trouve pas {country.adjective} : de quoi leur faire découvrir")
    elif booking.is_domestic:
        lines.append(f"- un produit courant, vendu dans {item.n_countries} pays" if item.n_countries > 1
                     else "- un produit qu'on trouve en France")
    elif item.familiar:
        lines.append(f"- ils le connaissent : il est aussi vendu {country.adjective}"
                     + (f" et dans {item.n_countries - 1} autres pays" if item.n_countries > 2 else ""))
    else:
        lines.append(f"- pas vendu {country.adjective}, mais c'est le meilleur choix qui respecte vos demandes")
    if booking.allergies:
        if item.safe_for_allergies:
            lines.append(f"- sans {', '.join(a.lower() for a in booking.allergies)} : il convient à tout le monde")
        elif item.allergen_status == "inconnu":
            lines.append("- ses allergènes ne sont pas renseignés : à éviter pour les personnes allergiques "
                         f"({', '.join(a.lower() for a in item.not_for)})")
        else:
            lines.append(f"- contient : {', '.join(a.lower() for a in item.not_for)} — à éviter pour la personne "
                         "allergique ; aucun produit de ce rayon ne convenait à tout le monde")
    if item.slot == "sport" and item.proteins is not None:
        lines.append(f"- riche en protéines : {item.proteins:.0f} g pour 100 g, et peu sucré")
    if booking.shared_diet != "Aucun":
        lines.append(f"- convient au régime {booking.shared_diet.lower()}")
    for diet in item.diet_not_for:
        lines.append(f"- n'est pas confirmé {diet.lower()} : à éviter pour la personne concernée ; "
                     "aucun produit de ce rayon ne convenait à tout le monde")
    return "\n".join(lines)


def describe_changes(before: Basket, after: Basket, intent: Intent) -> str:
    """Résume ce qui a changé entre deux paniers, avec les chiffres du nouveau panier."""
    b = after.booking
    parts: list[str] = []

    if {"guests", "country", "adults", "children", "children_ages", "arrival_day", "city"} & intent.booking_changes.keys():
        kids = f", {b.children} enfant{'s' * (b.children > 1)}" + (f" ({b.children_ages})" if b.children_ages else "")
        parts.append(f"Réservation : {b.guests} · venus {b.country_info.origin} · {b.adults} adulte{'s' * (b.adults > 1)}"
                     f"{kids if b.children else ''} · arrivée {b.arrival_day.lower()} à {_fmt_time(b.arrival_time)}"
                     f" · {b.city}.")
    if "arrival_time" in intent.booking_changes:
        moment = MOMENTS[moment_for_hour(b.arrival_time.hour)]
        parts.append(f"Arrivée à {_fmt_time(b.arrival_time)} : moment « {moment.title} » "
                     f"({moment.subtitle.split('· ')[-1]}). {moment.purpose}. "
                     f"La carte commence maintenant par « {greeting(moment.key, b.language)} ».")
    if "allergies" in intent.booking_changes:
        scopes = {"tous": "tout le monde", "enfants": "les enfants", "adulte": "un adulte"}
        parts.append("Allergies prises en compte : "
                     + ", ".join(f"{a.lower()} ({scopes[b.scope(a)]})" for a in b.allergies) + ".")
    if "diet" in intent.booking_changes or "partial_diets" in intent.booking_changes:
        scopes = {"enfants": "les enfants", "adulte": "un adulte"}
        diets = ([f"{b.shared_diet.lower()} (tout le monde)"] if b.shared_diet != "Aucun" else []) + \
                [f"{d.lower()} ({scopes[s]})" for d, s in b.diet_needs]
        parts.append(f"Régimes : {', '.join(diets) or 'aucun'}.")
    if "athletes" in intent.booking_changes:
        parts.append(f"Adultes sportifs : {b.athletes}." + (" J'ajoute un produit riche en protéines et peu sucré pour eux."
                                                             if b.athletes else ""))
    if "card_language" in intent.booking_changes:
        parts.append(f"La carte est maintenant en {LANGUAGES[b.language].lower()}.")

    old = {i.slot: i for i in before.items}
    new = {i.slot: i for i in after.items}
    new_family = before.booking.guests != b.guests     # nouvelle famille : le détail produit par produit est du bruit
    for slot, item in ({} if new_family else new).items():
        if slot in old and old[slot].code != item.code:
            grade = item.nutriscore.upper() if item.nutriscore else "—"
            parts.append(f"{SLOTS[slot].label} : « {old[slot].name} » remplacé par « {item.name} » "
                         f"(Nutri-Score {grade}).")
        elif slot not in old:
            parts.append(f"{SLOTS[slot].label} ajouté : « {item.name} ».")
    for slot in (set() if new_family else old.keys() - new.keys()):
        parts.append(f"{SLOTS[slot].label} retiré du panier.")
    for gap in after.gaps:
        if gap.slot not in {g.slot for g in before.gaps}:
            parts.append(f"{gap.label} : {gap.reason}.")

    if not parts:
        parts.append("Rien ne change dans le panier.")
    known = "" if b.is_domestic else f", {after.n_familiar} connus {b.country_info.adjective}"
    parts.append(f"Panier : {after.size} produits{known}"
                 + (f", {after.n_safe} qui conviennent à tout le monde." if b.allergies else "."))
    return "\n\n".join(parts)
