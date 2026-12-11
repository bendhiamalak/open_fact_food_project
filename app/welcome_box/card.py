"""Carte d'accueil imprimable, dans la langue des voyageurs.

Le texte est construit à partir du panier : il ne cite que des produits réellement choisis
et n'invente aucune information.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import SLOTS
from .models import Basket
from .pdf import ACCENT, ATTRIBUTION, MUTED, TEXT, new_pdf

GREETINGS = {
    "matin": {"fr": "Bonjour !", "de": "Guten Morgen!", "en": "Good morning!", "es": "¡Buenos días!",
              "it": "Buongiorno!", "nl": "Goedemorgen!"},
    "journee": {"fr": "Bienvenue !", "de": "Willkommen!", "en": "Welcome!", "es": "¡Bienvenidos!",
                "it": "Benvenuti!", "nl": "Welkom!"},
    "soir": {"fr": "Bonsoir !", "de": "Guten Abend!", "en": "Good evening!", "es": "¡Buenas noches!",
             "it": "Buonasera!", "nl": "Goedenavond!"},
}

WELCOME = {"fr": "Bienvenue à {city} !", "de": "Willkommen in {city}!", "en": "Welcome to {city}!",
           "es": "¡Bienvenidos a {city}!", "it": "Benvenuti a {city}!", "nl": "Welkom in {city}!"}

INTRO = {
    "matin": {"fr": "Votre petit-déjeuner vous attend :", "de": "Ihr Frühstück steht bereit:",
              "en": "Your breakfast is ready:", "es": "Su desayuno les espera:",
              "it": "La vostra colazione vi aspetta:", "nl": "Uw ontbijt staat klaar:"},
    "journee": {"fr": "Pour demain matin, nous avons préparé", "de": "Für morgen früh haben wir vorbereitet:",
                "en": "For tomorrow morning, we have prepared", "es": "Para mañana por la mañana hemos preparado",
                "it": "Per domani mattina abbiamo preparato", "nl": "Voor morgenochtend hebben we klaargezet:"},
    "soir": {"fr": "Il est tard et les magasins sont fermés : pour demain matin, vous trouverez",
             "de": "Es ist spät und die Geschäfte sind zu: Für morgen früh finden Sie",
             "en": "It is late and the shops are closed: for tomorrow morning, you will find",
             "es": "Es tarde y las tiendas están cerradas: para mañana encontrarán",
             "it": "È tardi e i negozi sono chiusi: per domani mattina troverete",
             "nl": "Het is laat en de winkels zijn dicht: voor morgenochtend vindt u"},
}

AND = {"fr": "et", "de": "und", "en": "and", "es": "y", "it": "e", "nl": "en"}

ARTISAN_TREAT = {"fr": "une douceur artisanale", "de": "eine handwerkliche Leckerei", "en": "an artisan treat",
                 "es": "un dulce artesanal", "it": "un dolce artigianale", "nl": "een ambachtelijke lekkernij"}

PLANT_DESSERT = {"fr": "des desserts végétaux", "de": "pflanzliche Desserts", "en": "plant-based desserts",
                 "es": "postres vegetales", "it": "dessert vegetali", "nl": "plantaardige desserts"}

ALLERGEN_WORDS = {
    "Lait": {"fr": "lait", "de": "Milch", "en": "milk", "es": "leche", "it": "latte", "nl": "melk"},
    "Gluten": {"fr": "gluten", "de": "Gluten", "en": "gluten", "es": "gluten", "it": "glutine", "nl": "gluten"},
    "Œuf": {"fr": "œuf", "de": "Ei", "en": "egg", "es": "huevo", "it": "uova", "nl": "ei"},
    "Fruits à coque": {"fr": "fruits à coque", "de": "Nüsse", "en": "nuts", "es": "frutos secos",
                       "it": "frutta a guscio", "nl": "noten"},
    "Arachide": {"fr": "arachide", "de": "Erdnüsse", "en": "peanuts", "es": "cacahuetes", "it": "arachidi",
                 "nl": "pinda's"},
    "Soja": {"fr": "soja", "de": "Soja", "en": "soy", "es": "soja", "it": "soia", "nl": "soja"},
    "Sésame": {"fr": "sésame", "de": "Sesam", "en": "sesame", "es": "sésamo", "it": "sesamo", "nl": "sesam"},
}

ALLERGY_ALL = {"fr": "Tout le panier est sans {x}.", "de": "Kein Produkt enthält {x}.",
               "en": "Nothing in the basket contains {x}.", "es": "Ningún producto contiene {x}.",
               "it": "Nessun prodotto contiene {x}.", "nl": "Geen enkel product bevat {x}."}
# Régime d'une partie du groupe : produits qui ne le respectent pas
DIET_WORDS = {"Végétarien": {"fr": "végétarien", "de": "vegetarisch", "en": "vegetarian", "es": "vegetariano",
                             "it": "vegetariano", "nl": "vegetarisch"},
              "Végane": {"fr": "végane", "de": "vegan", "en": "vegan", "es": "vegano", "it": "vegano", "nl": "veganistisch"}}
NOT_DIET = {"fr": "Pas {x} : {items}.", "de": "Nicht {x}: {items}.", "en": "Not {x}: {items}.",
            "es": "No {x}: {items}.", "it": "Non {x}: {items}.", "nl": "Niet {x}: {items}."}

# Produits dont l'emballage n'indique pas les allergènes
VERIFY = {"fr": "{items} : allergènes non indiqués, vérifiez l'étiquette.",
          "de": "{items}: Allergene nicht angegeben, bitte Etikett prüfen.",
          "en": "{items}: allergens not listed, please check the label.",
          "es": "{items}: alérgenos no indicados, revisen la etiqueta.",
          "it": "{items}: allergeni non indicati, controllate l'etichetta.",
          "nl": "{items}: allergenen niet vermeld, controleer het etiket."}

# Allergie d'une partie du groupe : on dit quoi éviter, et pour qui
AVOID = {
    "enfants": {"fr": "Pour les enfants ({x}), évitez : {items}.", "de": "Für die Kinder ({x}) bitte meiden: {items}.",
                "en": "For the children ({x}), please avoid: {items}.", "es": "Para los niños ({x}), eviten: {items}.",
                "it": "Per i bambini ({x}), evitate: {items}.", "nl": "Voor de kinderen ({x}) graag vermijden: {items}."},
    "adulte": {"fr": "En cas d'allergie ({x}), évitez : {items}.", "de": "Bei Allergie ({x}) bitte meiden: {items}.",
               "en": "If you are allergic ({x}), please avoid: {items}.", "es": "En caso de alergia ({x}), eviten: {items}.",
               "it": "In caso di allergia ({x}), evitate: {items}.", "nl": "Bij allergie ({x}) graag vermijden: {items}."},
}

CLOSING = {"fr": "Bon séjour !", "de": "Schönen Aufenthalt!", "en": "Enjoy your stay!", "es": "¡Feliz estancia!",
           "it": "Buon soggiorno!", "nl": "Fijn verblijf!"}


@dataclass
class WelcomeCard:
    language: str
    greeting: str
    body: str
    signature: str

    @property
    def text(self) -> str:
        return f"{self.greeting}\n\n{self.body}\n\n{self.signature}"


def _join(words: list[str], lang: str) -> str:
    if len(words) <= 1:
        return "".join(words)
    return ", ".join(words[:-1]) + f" {AND[lang]} " + words[-1]


def greeting(moment_key: str, lang: str) -> str:
    return GREETINGS[moment_key][lang]


def build_card(basket: Basket) -> WelcomeCard:
    booking = basket.booking
    lang = booking.language
    moment = booking.moment.key

    def word(item) -> str:
        if item.slot == "laitier" and item.aisle == "Desserts végétaux":
            return PLANT_DESSERT[lang]
        if item.local and booking.is_domestic:
            return ARTISAN_TREAT[lang]
        return SLOTS[item.slot].card_words[lang]

    sentences = [WELCOME[lang].format(city=booking.city),
                 f"{INTRO[moment][lang]} {_join([word(i) for i in basket.items], lang)}."]

    if booking.allergies:
        # allergène connu (étiquette ou catégorie évidente) : on dit à qui l'éviter ;
        # allergènes non indiqués sur l'emballage : on invite à vérifier l'étiquette
        to_avoid = {a: [i for i in basket.items if a in i.not_for and a in i.allergens] for a in booking.allergies}
        unknown = [i for i in basket.items
                   if i.allergen_status == "inconnu" and any(a not in i.allergens for a in i.not_for)]
        free = [a for a in booking.allergies if not any(a in i.not_for for i in basket.items)]
        if free:                                      # aucun produit du panier ne contient ces allergènes
            sentences.append(ALLERGY_ALL[lang].format(x=_join([ALLERGEN_WORDS[a][lang] for a in free], lang)))
        for allergy, items in to_avoid.items():
            if items:                                 # allergie d'une partie du groupe : quoi éviter, et pour qui
                template = AVOID[booking.scope(allergy)][lang]
                sentences.append(template.format(x=ALLERGEN_WORDS[allergy][lang],
                                                 items=_join([word(i) for i in items], lang)))
        if unknown:
            text = VERIFY[lang].format(items=_join([word(i) for i in unknown], lang))
            sentences.append(text[0].upper() + text[1:])

    for diet, _ in booking.diet_needs:
        items = [i for i in basket.items if diet in i.diet_not_for]
        if items:
            sentences.append(NOT_DIET[lang].format(x=DIET_WORDS[diet][lang], items=_join([word(i) for i in items], lang)))

    return WelcomeCard(
        language=lang,
        greeting=greeting(moment, lang),
        body=" ".join(sentences),
        signature=f"{CLOSING[lang]} {booking.host}",
    )


# ------------------------------------------------------------------------------------------------
# PDF
# ------------------------------------------------------------------------------------------------
def card_pdf(card: WelcomeCard) -> bytes:
    """Carte au format A5 paysage, prête à imprimer."""
    pdf, family, safe = new_pdf("L", (148, 210))   # A5

    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.8)
    pdf.rect(8, 8, pdf.w - 16, pdf.h - 16)

    pdf.set_xy(18, 20)
    pdf.set_font(family, "B", 26)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 14, safe(card.greeting), new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(18)
    pdf.set_font(family, "", 13)
    pdf.set_text_color(*TEXT)
    pdf.multi_cell(pdf.w - 36, 7, safe(card.body), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_x(18)
    pdf.set_font(family, "B", 13)
    pdf.cell(0, 8, safe(card.signature))

    pdf.set_xy(18, pdf.h - 20)
    pdf.set_font(family, "", 8)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, safe(f"Welcome Box · {ATTRIBUTION}"))
    return bytes(pdf.output())
