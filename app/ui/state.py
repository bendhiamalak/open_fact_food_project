"""État de la session Streamlit : la réservation, les ajustements du panier et la conversation."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from welcome_box.basket import compose_basket
from welcome_box.config import PRODUCTS_FRANCE
from welcome_box.data import load_catalog
from welcome_box.images import fetch_front_images
from welcome_box.models import Basket, Booking


@st.cache_resource(show_spinner=False)   # l'écran de chargement est dessiné par la page
def catalog() -> tuple[pd.DataFrame, dict]:
    return load_catalog(str(PRODUCTS_FRANCE))


def init_state() -> None:
    defaults = {
        "booking": Booking(),
        "swaps": {},          # emplacement → rang de l'alternative choisie
        "removed": set(),     # emplacements retirés par l'hôte
        "chat": [],           # messages {"role", "content"}
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def booking() -> Booking:
    return st.session_state["booking"]


def set_booking(new: Booking, reset_adjustments: bool = False) -> None:
    st.session_state["booking"] = new
    if reset_adjustments:
        st.session_state["swaps"] = {}
        st.session_state["removed"] = set()


def current_basket() -> Basket:
    df, pools = catalog()
    return compose_basket(df, pools, booking(), st.session_state["swaps"], st.session_state["removed"])


@st.cache_resource
def _photo_store() -> dict[str, str | None]:
    """Photos déjà récupérées, partagées entre les sessions (un code-barres → une URL)."""
    return {}


def photos(codes: list[str]) -> dict[str, str | None]:
    store = _photo_store()
    missing = [c for c in codes if c not in store]
    if missing:
        store.update(fetch_front_images(missing))
    return {c: store.get(c) for c in codes}
