"""Objets métier : la réservation saisie par l'hôte et le panier proposé."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import time

from .config import COUNTRIES, HOME_COUNTRY, MOMENTS, NUTRISCORE_POINTS, Country, Moment, moment_for_hour

# Qui est concerné par une allergie
SCOPES = {"tous": "Tout le monde", "enfants": "Les enfants", "adulte": "Un adulte"}


@dataclass(frozen=True)
class Booking:
    """Ce que l'hôte sait de ses voyageurs."""

    guests: str = "Famille Becker"
    country: str = "Allemagne"
    adults: int = 2
    children: int = 1
    children_ages: str = "6 ans"
    athletes: int = 0                          # adultes sportifs : un produit riche en protéines pour eux
    arrival_day: str = "Demain"
    arrival_time: time = time(21, 30)
    allergies: tuple[str, ...] = ("Lait",)
    allergy_scope: str = "enfants"            # qui est concerné, par défaut : « tous », « enfants » ou « adulte »
    allergy_scopes: tuple[tuple[str, str], ...] = ()   # précision par allergie : (("Gluten", "adulte"),)
    diet: str = "Aucun"                        # régime de tout le groupe
    partial_diets: tuple[tuple[str, str], ...] = ()     # régime d'une partie : (("Végétarien", "adulte"),)
    card_language: str | None = None          # None : langue du pays d'origine
    city: str = "Lyon"
    host: str = "Thomas"
    moment_override: str | None = None        # None : moment déduit de l'heure d'arrivée

    @property
    def country_info(self) -> Country:
        return COUNTRIES[self.country]

    @property
    def is_domestic(self) -> bool:
        """Voyageurs français : tout est familier, la spécialité devient une douceur artisanale."""
        return self.country == HOME_COUNTRY

    @property
    def language(self) -> str:
        return self.card_language or self.country_info.language

    @property
    def recommended_moment(self) -> str:
        return moment_for_hour(self.arrival_time.hour)

    @property
    def moment(self) -> Moment:
        return MOMENTS[self.moment_override or self.recommended_moment]

    @property
    def people(self) -> int:
        return self.adults + self.children

    def scope(self, allergy: str) -> str:
        """Qui est concerné par cette allergie : « tous », « enfants » ou « adulte ».

        Ramené à « tous » quand la précision n'a pas de sens (allergie des enfants sans enfant ni adulte pour
        manger le reste, allergie d'un adulte voyageant seul…).
        """
        return self._normalize(dict(self.allergy_scopes).get(allergy, self.allergy_scope))

    def _normalize(self, scope: str) -> str:
        if scope == "enfants" and (self.children == 0 or self.adults == 0):
            return "tous"
        if scope == "adulte" and (self.adults == 0 or self.adults + self.children == 1):
            return "tous"
        return scope if scope in SCOPES else "tous"

    # ---- régimes ------------------------------------------------------------------------------
    @property
    def shared_diet(self) -> str:
        """Régime que tout le panier doit respecter (le plus strict, si plusieurs s'appliquent à tous)."""
        diets = {self.diet} | {d for d, s in self.partial_diets if self._normalize(s) == "tous"}
        for strictest in ("Végane", "Végétarien"):
            if strictest in diets:
                return strictest
        return "Aucun"

    @property
    def diet_needs(self) -> tuple[tuple[str, str], ...]:
        """Régimes d'une partie du groupe seulement : ((régime, « enfants » ou « adulte »), …)."""
        return tuple((d, self._normalize(s)) for d, s in self.partial_diets
                     if self._normalize(s) != "tous" and d != self.shared_diet and d in ("Végétarien", "Végane"))

    @property
    def has_partial_needs(self) -> bool:
        return bool(self.partial_allergies or self.diet_needs)

    @property
    def shared_allergies(self) -> tuple[str, ...]:
        """Allergies de tout le groupe : aucun produit du panier ne doit contenir l'allergène."""
        return tuple(a for a in self.allergies if self.scope(a) == "tous")

    @property
    def partial_allergies(self) -> tuple[str, ...]:
        """Allergies d'une partie du groupe : un produit peut contenir l'allergène s'il est bien signalé."""
        return tuple(a for a in self.allergies if self.scope(a) != "tous")

    def with_allergy(self, allergy: str, scope: str) -> "Booking":
        allergies = tuple(dict.fromkeys([*self.allergies, allergy]))
        scopes = tuple((a, s) for a, s in self.allergy_scopes if a != allergy) + ((allergy, scope),)
        return replace(self, allergies=allergies, allergy_scopes=scopes)

    def with_changes(self, **changes) -> "Booking":
        return replace(self, **changes)


@dataclass
class BasketItem:
    """Un produit du panier, avec ce qui justifie son choix."""

    slot: str
    slot_label: str
    aisle: str
    code: str
    name: str
    brand: str
    quantity: str
    nutriscore: str | None
    familiar: bool
    local: bool
    is_artisanal: bool
    n_countries: int
    allergen_status: str
    allergens: tuple[str, ...]          # allergies déclarées que le produit contient
    safe_for_allergies: bool            # convient à tout le monde, toutes allergies comprises
    who: str
    score: float
    nutrition: float
    familiarity: float
    popularity: float
    proteins: float | None = None       # g pour 100 g
    diet_not_for: tuple[str, ...] = ()  # régimes (d'une partie du groupe) que le produit ne respecte pas
    not_for: tuple[str, ...] = ()       # allergies (d'une partie du groupe) que le produit contient
    tags: tuple[str, ...] = ()          # « Sans gluten », « Végane », « Peu sucré »…

    @property
    def familiarity_label(self) -> str:
        return "Spécialité française" if self.local else ("Familier" if self.familiar else "Nouveau")


@dataclass
class SlotGap:
    """Un emplacement qu'on n'a pas pu remplir, et pourquoi."""

    slot: str
    label: str
    reason: str


@dataclass
class Basket:
    booking: Booking
    items: list[BasketItem] = field(default_factory=list)
    gaps: list[SlotGap] = field(default_factory=list)
    alternatives: dict[str, list[BasketItem]] = field(default_factory=dict)

    # ---- indicateurs affichés -------------------------------------------------------------
    @property
    def size(self) -> int:
        return len(self.items)

    @property
    def n_familiar(self) -> int:
        return sum(i.familiar for i in self.items)

    @property
    def n_safe(self) -> int:
        return sum(i.safe_for_allergies for i in self.items)

    @property
    def nutriscore_mean(self) -> str | None:
        """Note moyenne, en lettre, des produits qui ont un Nutri-Score."""
        points = [NUTRISCORE_POINTS[i.nutriscore] for i in self.items if i.nutriscore in NUTRISCORE_POINTS]
        if not points:
            return None
        mean = sum(points) / len(points)
        return min(NUTRISCORE_POINTS, key=lambda g: abs(NUTRISCORE_POINTS[g] - mean))

    def item(self, slot: str) -> BasketItem | None:
        return next((i for i in self.items if i.slot == slot), None)
