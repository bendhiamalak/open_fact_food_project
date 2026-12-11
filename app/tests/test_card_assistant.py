"""Carte d'accueil et assistant."""

from datetime import time

import pytest

from welcome_box.assistant import describe_changes, explain_item, parse
from welcome_box.basket import compose_basket
from welcome_box.card import build_card, card_pdf
from welcome_box.config import LANGUAGES
from welcome_box.models import Booking


@pytest.mark.parametrize("lang", list(LANGUAGES))
def test_card_in_every_language(mini_catalog, lang):
    df, pools = mini_catalog
    card = build_card(compose_basket(df, pools, Booking(card_language=lang)))
    assert card.language == lang and card.greeting and "Lyon" in card.body


def test_card_greeting_follows_arrival_time(mini_catalog):
    df, pools = mini_catalog
    evening = build_card(compose_basket(df, pools, Booking(arrival_time=time(21, 30))))
    morning = build_card(compose_basket(df, pools, Booking(arrival_time=time(8, 0))))
    assert evening.greeting == "Guten Abend!" and morning.greeting == "Guten Morgen!"


def test_pdf_is_a_pdf(mini_catalog):
    pytest.importorskip("fpdf")
    df, pools = mini_catalog
    assert card_pdf(build_card(compose_basket(df, pools, Booking()))).startswith(b"%PDF")


@pytest.mark.parametrize("message, expected", [
    ("Leur vol a du retard, ils arrivent vers minuit", {"arrival_time": time(0, 0)}),
    ("Ils arrivent à 8h30", {"arrival_time": time(8, 30)}),
    ("L'enfant est aussi allergique au gluten", {"allergies": ("Lait", "Gluten"),
                                                  "allergy_scopes": (("Gluten", "enfants"),)}),
    ("sans œuf pour tout le monde", {"allergies": ("Lait", "Œuf"), "allergy_scopes": (("Œuf", "tous"),)}),
    ("Un des adultes est allergique au gluten", {"allergies": ("Lait", "Gluten"),
                                                  "allergy_scopes": (("Gluten", "adulte"),)}),
    ("Ils sont végétariens", {"diet": "Végétarien"}),
    ("Fais la carte en anglais", {"card_language": "en"}),
    ("Un des adultes est sportif", {"athletes": 1}),
    ("Ils sont deux sportifs", {"athletes": 2}),
    ("Finalement personne n'est sportif", {"athletes": 0}),
])
def test_parse_booking_changes(message, expected):
    intent = parse(message, Booking())
    for key, value in expected.items():
        assert intent.booking_changes[key] == value


@pytest.mark.parametrize("message, field, slot", [
    ("Remplace le jus", "swap", "jus"),
    ("Retire la compote", "remove", "fruit"),
    ("Remets la compote", "restore", "fruit"),
    ("Pourquoi ce muesli ?", "explain", "cereales"),
])
def test_parse_basket_actions(message, field, slot):
    assert getattr(parse(message, Booking()), field) == slot


def test_unknown_message_gets_help():
    intent = parse("Quelle est la météo ?", Booking())
    assert not intent.understood and intent.note


def test_assistant_only_quotes_basket_numbers(mini_catalog):
    df, pools = mini_catalog
    before = compose_basket(df, pools, Booking())
    intent = parse("ils arrivent à minuit", before.booking)
    after = compose_basket(df, pools, before.booking.with_changes(**intent.booking_changes))
    text = describe_changes(before, after, intent)
    assert f"{after.size} produits" in text and "00 h 00" in text
    item = after.items[0]
    explanation = explain_item(item, after.booking)
    assert item.name in explanation and f"Nutri-Score {item.nutriscore.upper()}" in explanation
    assert "score" not in explanation.lower().replace("nutri-score", "")   # pas de formule pour l'hôte


def test_shopping_list_groups_by_aisle(mini_catalog):
    from welcome_box.shopping import shopping_pdf, shopping_text

    df, pools = mini_catalog
    basket = compose_basket(df, pools, Booking())
    text = shopping_text(basket)
    assert all(i.name in text for i in basket.items)
    assert text.count("[ ]") == basket.size
    assert "À prévoir" not in text or basket.gaps
    pytest.importorskip("fpdf")
    assert shopping_pdf(basket).startswith(b"%PDF")


def test_photo_fetch_never_breaks_the_app(monkeypatch):
    from welcome_box import images

    def offline(*args, **kwargs):
        raise OSError("pas de réseau")

    monkeypatch.setattr(images.urllib.request, "urlopen", offline)
    assert images.fetch_front_images(["123", "456"]) == {"123": None, "456": None}


def test_product_tags():
    import pandas as pd

    from welcome_box.tags import product_tags

    row = pd.Series({"_categories": ",en:breads,en:gluten-free-breads,", "vegan_status": "oui", "sugars_100g": 2.0,
                     "nova_group": 3, "is_artisanal": False})
    assert product_tags(row) == ("Sans gluten", "Végane", "Peu sucré")
    row = pd.Series({"_categories": ",en:cakes,", "vegan_status": "inconnu", "sugars_100g": 30.0,
                     "nova_group": 4, "is_artisanal": True})
    assert product_tags(row) == ("Artisanal",)
