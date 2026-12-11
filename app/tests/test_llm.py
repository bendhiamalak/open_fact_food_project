"""Le modèle de langage propose, l'appli valide : tests avec un faux client (aucun appel réseau)."""

import json
from datetime import time
from types import SimpleNamespace

import pytest

from welcome_box import llm
from welcome_box.basket import compose_basket
from welcome_box.models import Booking


class FakeClient:
    """Imite client.chat.completions.create et renvoie une réponse JSON fixée."""

    def __init__(self, payload):
        self.payload = payload
        self.sent = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.sent = kwargs
        content = self.payload if isinstance(self.payload, str) else json.dumps(self.payload)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_fills_the_booking_from_one_sentence(mini_catalog):
    df, pools = mini_catalog
    b = Booking()
    client = FakeClient({"message": "Réservation mise à jour.", "updates": {
        "guests": "Famille Rossi", "country": "Italie", "adults": 2, "children": 2, "children_ages": "4 et 7 ans",
        "arrival_day": "Vendredi", "arrival_time": "15:00",
        "allergies": [{"name": "Fruits à coque", "who": "enfants"}],
        "diets": [{"name": "Végétarien", "who": "adulte"}]}})
    reply = llm.respond("C'est la famille Rossi…", b, compose_basket(df, pools, b), [], client=client)
    new = b.with_changes(**reply.booking_changes)
    assert (new.guests, new.country, new.adults, new.children) == ("Famille Rossi", "Italie", 2, 2)
    assert new.arrival_time == time(15, 0) and new.scope("Fruits à coque") == "enfants"
    assert new.diet_needs == (("Végétarien", "adulte"),)
    system = client.sent["messages"][0]["content"]                  # le modèle voit la réservation et le panier
    assert "Famille Becker" in system and "Allemagne" in system


def test_invalid_values_are_ignored():
    changes = llm.validate_updates({"country": "Atlantide", "adults": 99, "allergies": [{"name": "Plutonium"}],
                                    "arrival_time": "25:00", "card_language": "klingon", "children": -2}, Booking())
    assert changes == {"allergies": (), "allergy_scopes": ()}      # seule la liste d'allergies (vide) est valide


def test_basket_actions_and_unknown_slots(mini_catalog):
    df, pools = mini_catalog
    b = Booking()
    reply = llm.respond("remplace le jus", b, compose_basket(df, pools, b), [],
                        client=FakeClient({"message": "ok", "basket": {"swap": "jus", "remove": "caviar"}}))
    assert reply.swap == "jus" and reply.remove is None


def test_unreadable_answer_falls_back(mini_catalog):
    df, pools = mini_catalog
    with pytest.raises(llm.LlmUnavailable):
        llm.respond("bonjour", Booking(), compose_basket(df, pools, Booking()), [], client=FakeClient("pas du JSON"))


def test_rule_based_form_filling_without_llm():
    from welcome_box.assistant import parse

    intent = parse("C'est la famille Rossi, 2 adultes et 2 enfants de 4 et 7 ans, d'Italie, vendredi vers 15h. "
                   "Le petit est allergique aux noix.", Booking())
    new = Booking().with_changes(**intent.booking_changes)
    assert (new.guests, new.country, new.adults, new.children, new.children_ages) == \
        ("Famille Rossi", "Italie", 2, 2, "4 et 7 ans")
    assert new.allergies == ("Fruits à coque",) and new.scope("Fruits à coque") == "enfants"   # Lait de l'ancienne famille oublié
