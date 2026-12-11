"""Paramètres de l'application : chemins, pays, allergènes, régimes, poids du score et emplacements du panier.

Tout ce qui est un choix métier est ici, pour pouvoir l'ajuster sans toucher à la logique.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------------------------
# Chemins
# --------------------------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = APP_DIR.parent
DATA_DIR = REPO_DIR / "data" / "clean"
PRODUCTS_FRANCE = DATA_DIR / "products_france.csv.gz"
CLEANING_LOG = DATA_DIR / "journal_nettoyage.csv"


# --------------------------------------------------------------------------------------------
# Pays des voyageurs
# La France (voyageurs résidents, la majorité des locations), puis les 8 premiers pays d'origine des touristes
# étrangers en France (Insee, nuitées 2024, hôtels + campings).
# Pour des voyageurs français, tous les produits sont « connus » : le classement se fait alors sur la nutrition
# et la popularité, et la spécialité devient une « douceur artisanale ».
# --------------------------------------------------------------------------------------------
HOME_COUNTRY = "France"
@dataclass(frozen=True)
class Country:
    label: str          # libellé affiché (« Allemagne »)
    tag: str            # tag Open Food Facts (« en:germany »)
    code: str           # code court affiché dans la liste (« DE »)
    language: str       # langue par défaut de la carte d'accueil
    adjective: str      # « Connus en Allemagne »
    origin: str         # « venus d'Allemagne »


COUNTRIES: dict[str, Country] = {
    c.label: c
    for c in [
        Country("France", "en:france", "FR", "fr", "en France", "de France"),
        Country("Allemagne", "en:germany", "DE", "de", "en Allemagne", "d'Allemagne"),
        Country("Pays-Bas", "en:netherlands", "NL", "nl", "aux Pays-Bas", "des Pays-Bas"),
        Country("Royaume-Uni", "en:united-kingdom", "UK", "en", "au Royaume-Uni", "du Royaume-Uni"),
        Country("Belgique", "en:belgium", "BE", "fr", "en Belgique", "de Belgique"),
        Country("États-Unis", "en:united-states", "US", "en", "aux États-Unis", "des États-Unis"),
        Country("Espagne", "en:spain", "ES", "es", "en Espagne", "d'Espagne"),
        Country("Suisse", "en:switzerland", "CH", "de", "en Suisse", "de Suisse"),
        Country("Italie", "en:italy", "IT", "it", "en Italie", "d'Italie"),
    ]
}

LANGUAGES: dict[str, str] = {
    "fr": "Français",
    "de": "Deutsch",
    "en": "English",
    "es": "Español",
    "it": "Italiano",
    "nl": "Nederlands",
}

# --------------------------------------------------------------------------------------------
# Allergènes proposés à l'hôte → tags Open Food Facts qui les signalent
# --------------------------------------------------------------------------------------------
ALLERGENS: dict[str, tuple[str, ...]] = {
    "Lait": ("en:milk",),
    "Gluten": ("en:gluten", "fr:avoine"),   # l'avoine est parfois taguée à part
    "Œuf": ("en:eggs",),
    "Fruits à coque": ("en:nuts",),
    "Arachide": ("en:peanuts",),
    "Soja": ("en:soybeans",),
    "Sésame": ("en:sesame-seeds",),
}

# Deuxième barrière de sécurité : un produit dont la catégorie contient évidemment l'allergène est exclu,
# même si sa fiche ne le déclare pas (erreurs de saisie dans Open Food Facts), sauf si une catégorie dit
# explicitement le contraire (substitut végétal, sans gluten).
# Format : allergie → (motif qui exclut, motif qui lève l'exclusion)
ALLERGEN_CATEGORY_GUARDS: dict[str, tuple[str, str]] = {
    "Lait": (
        r"en:(?:dairies|milks|yogurts|cheeses|butters|milk-chocolates|dairy-desserts)",
        r"en:(?:dairy-substitutes|plant-based-milks|non-dairy-desserts|soy-desserts|plant-based-desserts|plant-based-yogurts)",
    ),
    "Gluten": (
        r"en:(?:breads|biscuits|cakes|breakfast-cereals|pastries|viennoiseries|rusks)",
        r"en:(?:gluten-free|products-without-gluten)",
    ),
}

# Les noms affichés sur la liste de courses doivent être lisibles par un hôte français (alphabet latin).
LATIN_NAME = r"^[\s0-9A-Za-zÀ-ɏ'’\"«»%&()+,\-./:;!?°]+$"

DIETS = ("Aucun", "Végétarien", "Végane")

# Statuts de régime acceptés (colonnes vegetarian_status / vegan_status du nettoyage, règle R10).
# « inconnu » n'est jamais accepté : on ne promet pas un régime qu'on ne peut pas vérifier.
DIET_RULES: dict[str, tuple[str, tuple[str, ...]]] = {
    "Végétarien": ("vegetarian_status", ("oui", "peut-être")),
    "Végane": ("vegan_status", ("oui",)),
}

# --------------------------------------------------------------------------------------------
# Score
# --------------------------------------------------------------------------------------------
NUTRISCORE_POINTS = {"a": 1.0, "b": 0.8, "c": 0.5, "d": 0.2, "e": 0.0}
ARTISANAL_NUTRITION = 0.6     # produit artisanal sans Nutri-Score : note neutre-positive
NOVA4_PENALTY = 0.10          # ultra-transformé

WEIGHTS = {"familiarity": 0.45, "nutrition": 0.40, "popularity": 0.15}
LOCAL_WEIGHTS = {"local": 0.45, "nutrition": 0.35, "artisanal": 0.20}

BASKET_MIN, BASKET_MAX = 6, 8
N_ALTERNATIVES = 5            # produits gardés en réserve par emplacement (pour « remplacer »)


# --------------------------------------------------------------------------------------------
# Emplacements du panier petit-déjeuner
# Chaque emplacement est rempli par le meilleur produit de son « vivier ». Un vivier est décrit par
# les fichiers d'origine (categories_files) et des motifs sur categories_tags. Plusieurs viviers
# peuvent être essayés dans l'ordre : par exemple, un dessert végétal si aucun yaourt ne convient.
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Pool:
    files: tuple[str, ...]
    include: str
    exclude: str = ""
    label: str = ""                 # libellé du rayon si différent de l'emplacement


@dataclass(frozen=True)
class Slot:
    key: str
    label: str                      # nom de l'emplacement (« Pain »)
    aisle: str                      # rayon affiché dans la liste de courses
    pools: tuple[Pool, ...]
    card_words: dict[str, str] = field(default_factory=dict)   # mot pour la carte, par langue
    local: bool = False             # True : on cherche une spécialité locale, pas un produit familier
    for_children: bool = False      # True : pensé pour les enfants
    for_athletes: bool = False      # True : produit riche en protéines pour les adultes sportifs
    # True : produits végétariens par nature (pain, jus, lait…). Open Food Facts analyse rarement leurs
    # ingrédients, donc un statut végétarien « inconnu » y est accepté. Jamais pour le régime végane.
    vegetarian_by_nature: bool = False
    # True : produit à ingrédient unique (lait nature, jus 100 %). Quand l'emballage n'indique pas les allergènes,
    # on les déduit de la catégorie (le lait contient du lait, et rien d'autre) au lieu de les supposer tous.
    single_ingredient: bool = False


SLOTS: dict[str, Slot] = {
    s.key: s
    for s in [
        Slot(
            "pain", "Pain", "Pains",
            (Pool(("breads",),
                  r"en:(?:sliced-breads|wholemeal-breads|bread-loaves|baguettes|pains-de-campagne|multigrain-breads|"
                  r"rye-breads|white-breads|wheat-breads|special-breads|rusks|toasts|traditional-french-baguette)",
                  r"croutons|breadsticks|hamburger-buns|crackers|appetizers|bread-crumbs|salty-snacks|flatbreads|frozen-foods"),),
            {"fr": "du pain", "de": "Brot", "en": "bread", "es": "pan", "it": "pane", "nl": "brood"},
            vegetarian_by_nature=True,
        ),
        Slot(
            "cereales", "Céréales", "Céréales",
            (Pool(("breakfast_cereals",), r"en:(?:mueslis|flakes|cereal-flakes|rolled-oats|porridge|cereals-with-fruits)",
                  r"frozen-foods|snacks"),),
            {"fr": "du muesli", "de": "Müsli", "en": "muesli", "es": "muesli", "it": "muesli", "nl": "muesli"},
            vegetarian_by_nature=True,
        ),
        Slot(
            "tartinable", "Confiture ou miel", "Confitures & miel",
            (Pool(("sweet_spreads",), r"en:(?:jams|fruit-jams|honeys|marmalades)", r"caramel-spreads|chocolate-spreads"),),
            {"fr": "de la confiture", "de": "Konfitüre", "en": "jam", "es": "mermelada", "it": "marmellata", "nl": "jam"},
            vegetarian_by_nature=True,
        ),
        Slot(
            "jus", "Jus de fruits", "Jus de fruits",
            (Pool(("fruit_juices",), r"en:(?:orange-juices|apple-juices|multifruit-juices|squeezed-fruit-juices)",
                  r"carbonated|sweetened-beverages|lemon-juice|en:fruit-nectars"),),
            {"fr": "du jus de fruits", "de": "Fruchtsaft", "en": "fruit juice", "es": "zumo", "it": "succo di frutta",
             "nl": "vruchtensap"},
            vegetarian_by_nature=True,
            single_ingredient=True,
        ),
        Slot(
            "laitier", "Yaourt", "Yaourts",
            (Pool(("yogurts", "dairy_desserts"), r"en:(?:yogurts|plain-yogurts|fruit-yogurts|fromages-blancs-petit-suisses-and-skyr|skyrs)",
                  r"drinks|cheeses|mousses|creamy-puddings|frozen-foods|ice-creams|compotes"),
             Pool(("desserts", "dairy_desserts", "yogurts"),
                  r"en:(?:dairy-substitutes|non-dairy-desserts|soy-desserts|plant-based-desserts|plant-based-yogurts)",
                  r"frozen-foods|ice-creams|sorbets|compotes", label="Desserts végétaux")),
            {"fr": "des yaourts", "de": "Joghurt", "en": "yoghurt", "es": "yogur", "it": "yogurt", "nl": "yoghurt"},
        ),
        Slot(
            "lait", "Lait", "Lait",
            (Pool(("milks",), r"en:(?:semi-skimmed-milks|whole-milks|uht-milks|homogenized-milks|fresh-milks|lactose-free-milk)",
                  r"baby|growth|flavoured|evaporated|fermented|powder|condensed|chocolate"),),
            {"fr": "du lait", "de": "Milch", "en": "milk", "es": "leche", "it": "latte", "nl": "melk"},
            vegetarian_by_nature=True,
            single_ingredient=True,
        ),
        Slot(
            "fruit", "Compote", "Compotes",
            (Pool(("desserts", "baby_foods"), r"en:(?:compotes|apple-compotes)", r"frozen-foods"),),
            {"fr": "des compotes", "de": "Apfelmus", "en": "fruit compote", "es": "compota", "it": "composta di frutta",
             "nl": "appelmoes"},
            for_children=True,
            vegetarian_by_nature=True,
        ),
        Slot(
            "douceur", "Douceur", "Biscuits & gâteaux",
            (Pool(("cakes", "biscuits"), r"en:(?:madeleines|brioches|pound-cake|viennoiseries|petit-beurre|dry-biscuits|breakfasts)",
                  r"frozen-foods|chocolate-covered|filled-chocolates"),),
            {"fr": "des madeleines", "de": "Gebäck", "en": "pastries", "es": "bollería", "it": "dolcetti", "nl": "gebak"},
        ),
        Slot(
            "sport", "Protéines", "Pour le sportif",
            (Pool(("yogurts", "dairy_desserts"),
                  r"en:(?:skyrs|greek-style-yogurts|yogurts-high-in-protein|fromages-blancs-petit-suisses-and-skyr)",
                  r"drinks|frozen-foods|ice-creams|mousses|creamy-puddings|compotes"),
             Pool(("breakfast_cereals",), r"en:(?:rolled-oats|porridge)", r"frozen-foods|snacks", label="Flocons d'avoine")),
            {"fr": "un en-cas riche en protéines pour le sport", "de": "einen proteinreichen Snack für den Sport",
             "en": "a high-protein snack for sport", "es": "un tentempié rico en proteínas para el deporte",
             "it": "uno spuntino proteico per lo sport", "nl": "een eiwitrijke snack voor het sporten"},
            for_athletes=True,
        ),
        Slot(
            "specialite", "Spécialité française", "Spécialités",
            (Pool(("cakes", "biscuits", "sweet_spreads"),
                  r"en:(?:gingerbreads|honeys-from-france|breton-cakes|kouign-amann|caneles|madeleines|brittany-style-galette-biscuits|"
                  r"brittany-style-palet-biscuits|calissons|nonnettes)",
                  r"salty|meals|meat-analogues|plant-based-burgers|vegetables|frozen-foods"),),
            {"fr": "une spécialité française", "de": "eine französische Spezialität", "en": "a French speciality",
             "es": "una especialidad francesa", "it": "una specialità francese", "nl": "een Franse specialiteit"},
            local=True,
        ),
    ]
}

# Ordre de priorité des emplacements ; on garde les 8 premiers.
# - « fruit » (compote) seulement s'il y a des enfants ;
# - « sport » seulement s'il y a au moins un adulte sportif ;
# - « douceur » en dernier : c'est elle qui laisse sa place quand le panier est plein.
CORE_SLOTS = ("pain", "cereales", "tartinable", "jus", "laitier", "lait")
CHILDREN_SLOT = "fruit"
ATHLETE_SLOT = "sport"
LOCAL_SLOT = "specialite"
TREAT_SLOT = "douceur"

# Sportif : au moins 7 g de protéines et au plus 10 g de sucres pour 100 g
SPORT_MIN_PROTEINS = 7.0
SPORT_MAX_SUGARS = 10.0
SPORT_WEIGHTS = {"familiarity": 0.30, "nutrition": 0.30, "proteins": 0.40}


# --------------------------------------------------------------------------------------------
# Moments d'arrivée
# Nos données couvrent le petit-déjeuner : le moment change la carte et l'objectif du panier,
# pas la liste des emplacements.
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Moment:
    key: str
    title: str
    subtitle: str
    purpose: str


MOMENTS: dict[str, Moment] = {
    m.key: m
    for m in [
        Moment("matin", "Matin", "Arrivée 5 h – 11 h · petit-déjeuner",
               "Un petit-déjeuner à prendre en arrivant"),
        Moment("journee", "Journée", "Arrivée 11 h – 19 h · magasins ouverts",
               "Le petit-déjeuner de demain matin"),
        Moment("soir", "Soir", "Arrivée après 19 h · magasins fermés",
               "Le petit-déjeuner de demain, prêt dans la cuisine"),
    ]
}


def moment_for_hour(hour: int) -> str:
    """Moment conseillé d'après l'heure d'arrivée (0–23)."""
    if 5 <= hour < 11:
        return "matin"
    if 11 <= hour < 19:
        return "journee"
    return "soir"


# --------------------------------------------------------------------------------------------
# Couleurs du Nutri-Score (fond, texte), identiques à la maquette
# --------------------------------------------------------------------------------------------
NUTRISCORE_COLORS = {
    "a": ("#038141", "#FFFFFF"),
    "b": ("#85BB2F", "#1B2A06"),
    "c": ("#FECB02", "#3A2E00"),
    "d": ("#EE8100", "#2B1700"),
    "e": ("#C2370F", "#FFFFFF"),
}
