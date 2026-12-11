import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from basket import generate_basket
from llm import chat_response

st.set_page_config(
    page_title="Welcome Box – Assistant",
    page_icon="🧺",
    layout="wide",
)

NUTRISCORE_BADGE = {"a": "🟢 A", "b": "🟡 B", "c": "🟠 C", "d": "🔴 D", "e": "🔴 E"}
ARRIVAL_LABELS = {
    "matin": "Matin (6h – 11h)",
    "midi": "Midi (11h – 16h)",
    "soir": "Soir (16h – 23h)",
    "nuit": "Nuit (23h – 6h)",
}
DIET_LABELS = {"none": "Aucun", "vegetarian": "Végétarien", "vegan": "Végétalien"}
ALLERGENS_OPTIONS = ["gluten", "lait", "oeufs", "noix", "arachides", "soja", "poisson", "crustacés", "sésame"]


def _default_reservation() -> dict:
    return {
        "country": "Germany",
        "adults": 2,
        "children": 0,
        "allergies": [],
        "diet": "none",
        "arrival_time": "soir",
    }


for key, default in [
    ("reservation", _default_reservation()),
    ("basket", []),
    ("messages", []),
]:
    if key not in st.session_state:
        st.session_state[key] = default


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🏠 Réservation")

    country = st.text_input(
        "Pays d'origine des voyageurs",
        value=st.session_state.reservation["country"],
        placeholder="ex : Germany, Italy, USA…",
    )

    col_a, col_b = st.columns(2)
    adults = col_a.number_input("Adultes", min_value=1, max_value=10,
                                value=st.session_state.reservation["adults"])
    children = col_b.number_input("Enfants", min_value=0, max_value=10,
                                  value=st.session_state.reservation["children"])

    arrival_time = st.selectbox(
        "Heure d'arrivée",
        options=list(ARRIVAL_LABELS.keys()),
        format_func=lambda x: ARRIVAL_LABELS[x],
        index=list(ARRIVAL_LABELS.keys()).index(st.session_state.reservation["arrival_time"]),
    )

    allergies = st.multiselect(
        "Allergies",
        options=ALLERGENS_OPTIONS,
        default=st.session_state.reservation["allergies"],
    )

    diet = st.selectbox(
        "Régime alimentaire",
        options=list(DIET_LABELS.keys()),
        format_func=lambda x: DIET_LABELS[x],
        index=list(DIET_LABELS.keys()).index(st.session_state.reservation["diet"]),
    )

    st.divider()

    if st.button("🛒 Générer le panier", type="primary", use_container_width=True):
        reservation = {
            "country": country.strip(),
            "adults": int(adults),
            "children": int(children),
            "allergies": list(allergies),
            "diet": diet,
            "arrival_time": arrival_time,
        }
        with st.spinner("Recherche des produits…"):
            basket = generate_basket(**{k: v for k, v in reservation.items()})

        st.session_state.reservation = reservation
        st.session_state.basket = basket
        st.session_state.messages = []
        st.rerun()

    from llm import get_provider
    if os.getenv("GROQ_API_KEY") or os.getenv("MISTRAL_API_KEY") or os.getenv("OPENAI_API_KEY"):
        st.success(f"✅ {get_provider()}", icon=None)
    else:
        st.warning("Aucune clé API trouvée. Crée `chatbot/.env` avec :\n`GROQ_API_KEY=gsk_...`")


# ── Main ──────────────────────────────────────────────────────────────────────
st.title("🧺 Welcome Box — Assistant IA")

col_basket, col_chat = st.columns([1, 1], gap="large")

# ── Panier ───────────────────────────────────────────────────────────────────
with col_basket:
    st.subheader("Panier suggéré")

    res = st.session_state.reservation
    allergy_str = "Allergies : " + ", ".join(res["allergies"]) if res["allergies"] else "Pas d'allergie"
    st.caption(
        f"**{res['country']}** · {res['adults']}A {res['children']}E · "
        f"{allergy_str} · {ARRIVAL_LABELS[res['arrival_time']]}"
    )

    basket = st.session_state.basket
    if not basket:
        st.info("Remplis la réservation à gauche et clique sur **Générer le panier**.")
    elif len(basket) < 3:
        st.warning("Peu de produits trouvés avec ces critères. Essaie d'élargir les filtres.")

    for p in basket:
        ns = p.get("nutriscore_grade", "?").lower()
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"**{p['product_name']}**  \n*{p.get('brands', '')}*")
            c2.markdown(NUTRISCORE_BADGE.get(ns, f"⚪ {ns.upper()}"))
            details = []
            if p.get("energy-kcal_100g"):
                details.append(f"{p['energy-kcal_100g']} kcal/100g")
            if p.get("allergens_tags") and p["allergens_tags"] not in ("nan", ""):
                details.append(f"⚠️ {p['allergens_tags']}")
            if details:
                st.caption(" · ".join(details))


# ── Chat ──────────────────────────────────────────────────────────────────────
with col_chat:
    st.subheader("💬 Assistant")

    chat_container = st.container(height=460)
    with chat_container:
        if not st.session_state.messages:
            st.markdown("*Pose une question ou demande un ajustement du panier.*")
            st.markdown("**Exemples :**")
            st.markdown("- *« Ils arrivent finalement à minuit »*")
            st.markdown("- *« Un enfant est allergique aux oeufs »*")
            st.markdown("- *« Quel est le Nutri-Score du pain ? »*")
            st.markdown("- *« Passe en végétarien »*")
        else:
            for msg in st.session_state.messages:
                with st.chat_message(msg["role"]):
                    st.write(msg["content"])

    prompt = st.chat_input(
        "Votre message…",
        disabled=not st.session_state.basket,
    )

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.spinner("Réflexion en cours…"):
            message, updates = chat_response(
                user_message=prompt,
                messages_history=st.session_state.messages[:-1],
                basket=st.session_state.basket,
                reservation=st.session_state.reservation,
            )

        if updates:
            new_res = {**st.session_state.reservation, **updates}
            # normalize allergies type
            if "allergies" in updates and not isinstance(updates["allergies"], list):
                new_res["allergies"] = [updates["allergies"]]
            st.session_state.reservation = new_res
            new_basket = generate_basket(**{k: v for k, v in new_res.items()})
            st.session_state.basket = new_basket

        st.session_state.messages.append({"role": "assistant", "content": message})
        st.rerun()
