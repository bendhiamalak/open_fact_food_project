"""Tests de bout en bout de l'interface, avec le testeur intégré de Streamlit (sans navigateur)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from welcome_box.config import PRODUCTS_FRANCE  # noqa: E402

PAGE = Path(__file__).resolve().parents[1] / "views" / "composer.py"
pytestmark = pytest.mark.skipif(not PRODUCTS_FRANCE.exists(), reason="données nettoyées absentes")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Pas d'appel réseau pendant les tests : aucune photo, l'interface affiche les illustrations."""
    monkeypatch.setattr("welcome_box.images.fetch_front_image", lambda code, timeout=4.0: None)


def run() -> AppTest:
    at = AppTest.from_file(str(PAGE), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    return at


def html(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_page_renders_basket_as_cards():
    at = run()
    page = html(at)
    assert "Le panier de la famille Becker" in page
    assert "Votre liste de courses" in page
    assert page.count('class="wb-product"') == 8
    assert "allergens_tags" not in page and "score" not in page.lower().replace("nutri-score", "")


def test_swap_button_changes_a_product():
    at = run()
    before = html(at)
    at.button(key="swap_jus").click().run()
    assert not at.exception
    assert html(at) != before
    assert any("nouveau choix" in t.value for t in at.toast)      # message de confirmation


def test_remove_and_restore():
    at = run()
    at.button(key="rm_jus").click().run()
    assert html(at).count('class="wb-product"') == 7
    at.button(key="restore_jus").click().run()
    assert html(at).count('class="wb-product"') == 8


def test_assistant_round_trip():
    at = run()
    at.chat_input[0].set_value("Leur vol a du retard, ils arrivent vers minuit").run()
    assert not at.exception
    assert "00 h 00" in html(at)
