"""L'appli de l'hôte : il décrit la réservation, l'appli prépare le panier petit-déjeuner."""

from __future__ import annotations

import logging

import streamlit as st

from ui import state
from ui.components import (
    CHAT_ICON, footer, gap_notice, guests_label, hero_text, html, inject_css, navbar, postcard, product_card, section, splash,
    stats,
)
from welcome_box import llm
from welcome_box.assistant import Intent, describe_changes, explain_item, parse
from welcome_box.basket import plan_slots
from welcome_box.card import build_card, card_pdf
from welcome_box.config import ALLERGENS, COUNTRIES, LANGUAGES, MOMENTS, SLOTS
from welcome_box.data import DataError
from welcome_box.models import Booking
from welcome_box.shopping import shopping_pdf, shopping_text

inject_css()
state.init_state()

loading = st.empty()
if not st.session_state.get("catalog_ready"):   # premier affichage de la session : écran de chargement
    loading.markdown(splash(), unsafe_allow_html=True)
try:
    state.catalog()
    st.session_state["catalog_ready"] = True
    loading.empty()
except DataError as err:
    loading.empty()
    logging.getLogger("welcome_box").error(err)
    st.error("La sélection de produits est momentanément indisponible. Réessayez dans quelques instants.")
    st.stop()


# ------------------------------------------------------------------------------------------------
# Fenêtre de réservation
# ------------------------------------------------------------------------------------------------
@st.dialog("Votre réservation", width="large")
def booking_dialog() -> None:
    # Pas de st.form ici : la fenêtre se met à jour en direct (ex. une ligne « qui ? » par allergie choisie).
    b = state.booking()
    html('<p class="wb-dialog-h">En une phrase</p>'
         '<p class="wb-fill-hint">Collez le message des voyageurs ou décrivez-les : l\'assistant remplit le formulaire, '
         "vous n'avez plus qu'à vérifier.</p>")
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    description = c1.text_area(
        "Description de la réservation", height=68, label_visibility="collapsed",
        placeholder="Ex. : Famille Rossi, 2 adultes et 2 enfants de 4 et 7 ans, d'Italie, arrivée vendredi vers 15 h. "
                    "Le petit est allergique aux noix, la maman est végétarienne.",
    )
    if c2.button("Remplir", icon=":material/auto_awesome:", use_container_width=True, disabled=not description.strip()):
        changes = _fill_from_text(description, b)
        if changes:
            state.set_booking(b.with_changes(**changes), reset_adjustments=True)
            for key in [k for k in st.session_state if str(k).startswith(("scope_", "diet_scope_"))]:
                del st.session_state[key]                      # les « qui ? » reprennent les nouvelles valeurs
            st.rerun(scope="fragment")
        st.warning("Je n'ai reconnu aucune information de réservation dans ce texte.")
    html('<p class="wb-dialog-h">Les voyageurs</p>')
    c1, c2 = st.columns(2)
    guests = c1.text_input("Nom", b.guests)
    country = c2.selectbox("Ils viennent de", list(COUNTRIES), index=list(COUNTRIES).index(b.country))
    c1, c2, c3, c4 = st.columns(4)
    adults = c1.number_input("Adultes", min_value=0, max_value=10, value=b.adults)
    children = c2.number_input("Enfants", min_value=0, max_value=10, value=b.children)
    ages = c3.text_input("Âge des enfants", b.children_ages, placeholder="ex. 6 ans")
    athletes = c4.number_input("Dont sportifs", min_value=0, max_value=10, value=b.athletes,
                               help="J'ajoute pour eux un produit riche en protéines et peu sucré.")

    html('<p class="wb-dialog-h">Leur arrivée</p>')
    c1, c2, c3, c4 = st.columns(4)
    day = c1.text_input("Jour", b.arrival_day)
    arrival = c2.time_input("Heure", b.arrival_time, step=900)
    city = c3.text_input("Ville du logement", b.city)
    host = c4.text_input("Votre prénom", b.host)

    html('<p class="wb-dialog-h">Allergies</p>')
    allergies = st.multiselect("Allergies", list(ALLERGENS), default=list(b.allergies), placeholder="Aucune allergie",
                               label_visibility="collapsed")
    options = ["tous", *(["enfants"] if children else []), *(["adulte"] if adults else [])]
    scopes = []
    for allergy in allergies:
        current = b.scope(allergy) if allergy in b.allergies else "tous"
        c1, c2 = st.columns([1, 3], vertical_alignment="center")
        c1.markdown(f"**{allergy}** : qui ?")
        choice = c2.segmented_control(
            f"Qui est allergique : {allergy}", options, default=current if current in options else "tous",
            key=f"scope_{allergy}", label_visibility="collapsed",
            format_func=lambda s: {"tous": "Tout le monde", "enfants": "Les enfants", "adulte": "Un adulte"}[s],
        )
        scopes.append((allergy, choice or "tous"))
    if allergies:
        st.caption("Tout le monde : aucun produit n'en contiendra. Les enfants ou un adulte : un produit peut en "
                   "contenir s'il est clairement signalé, et seulement si d'autres voyageurs peuvent le manger.")

    html('<p class="wb-dialog-h">Régimes</p>')
    current_diets = {**({b.shared_diet: "tous"} if b.shared_diet != "Aucun" else {}), **dict(b.diet_needs)}
    diets = st.multiselect("Régimes", ["Végétarien", "Végane"], default=list(current_diets),
                           placeholder="Aucun régime particulier", label_visibility="collapsed")
    diet_scopes = []
    for diet_name in diets:
        current = current_diets.get(diet_name, "tous")
        c1, c2 = st.columns([1, 3], vertical_alignment="center")
        c1.markdown(f"**{diet_name}** : qui ?")
        choice = c2.segmented_control(
            f"Qui suit le régime : {diet_name}", options, default=current if current in options else "tous",
            key=f"diet_scope_{diet_name}", label_visibility="collapsed",
            format_func=lambda s: {"tous": "Tout le monde", "enfants": "Les enfants", "adulte": "Un adulte"}[s],
        )
        diet_scopes.append((diet_name, choice or "tous"))

    html('<p class="wb-dialog-h">Carte de bienvenue</p>')
    languages = ["auto", *LANGUAGES]
    language = st.selectbox(
        "Langue de la carte", languages, index=languages.index(b.card_language or "auto"),
        format_func=lambda l: "Leur langue" if l == "auto" else LANGUAGES[l],
    )

    if st.button("Préparer le panier", type="primary", icon=":material/shopping_basket:", use_container_width=True):
        if adults + children == 0:
            st.error("Indiquez au moins un voyageur.")
            return
        if athletes > adults:
            st.error("Il ne peut pas y avoir plus d'adultes sportifs que d'adultes.")
            return
        group_diets = [d for d, sc in diet_scopes if sc == "tous"]
        group_diet = "Végane" if "Végane" in group_diets else ("Végétarien" if group_diets else "Aucun")
        state.set_booking(
            Booking(guests=guests.strip() or "Vos voyageurs", country=country, adults=int(adults),
                    children=int(children), children_ages=ages.strip(), athletes=int(athletes),
                    arrival_day=day.strip() or "Demain", arrival_time=arrival, allergies=tuple(allergies),
                    allergy_scope="tous", allergy_scopes=tuple(scopes), diet=group_diet,
                    partial_diets=tuple((d, sc) for d, sc in diet_scopes if sc != "tous"),
                    card_language=None if language == "auto" else language,
                    city=city.strip() or "Lyon", host=host.strip() or "Votre hôte"),
            reset_adjustments=True,
        )
        st.session_state["chat"] = []
        st.rerun()


def _fill_from_text(text: str, booking: Booking) -> dict:
    """Remplit la réservation à partir d'une phrase : modèle de langage si possible, sinon mode simple."""
    if llm.available():
        try:
            reply = llm.respond(f"Remplis la réservation avec ces informations : {text}", booking,
                                state.current_basket(), [])
            if reply.booking_changes:
                return reply.booking_changes
        except llm.LlmUnavailable:
            pass
    return parse(text, booking).booking_changes


# ------------------------------------------------------------------------------------------------
# Actions sur le panier
# ------------------------------------------------------------------------------------------------
def _swap(slot: str, n_options: int) -> None:
    swaps = st.session_state["swaps"]
    swaps[slot] = (swaps.get(slot, 0) + 1) % n_options
    st.session_state["notice"] = ("swap", slot)


def _remove(slot: str) -> None:
    st.session_state["removed"].add(slot)
    st.session_state["notice"] = ("remove", slot)


def _restore(slot: str) -> None:
    st.session_state["removed"].discard(slot)
    st.session_state["notice"] = ("restore", slot)


def _show_notice(basket) -> None:
    """Petit message de confirmation après une action sur le panier."""
    notice = st.session_state.pop("notice", None)
    if not notice:
        return
    action, slot = notice
    label = SLOTS[slot].label
    if action == "swap" and basket.item(slot):
        st.toast(f"{label} : nouveau choix, « {basket.item(slot).name} »", icon=":material/autorenew:")
    elif action == "remove":
        st.toast(f"{label} retiré du panier. Vous pouvez le remettre plus bas.", icon=":material/delete:")
    elif action == "restore":
        st.toast(f"{label} remis dans le panier.", icon=":material/undo:")


def _on_moment_change() -> None:
    current = state.booking()
    choice = st.session_state["moment_choice"] or current.recommended_moment
    state.set_booking(current.with_changes(moment_override=None if choice == current.recommended_moment else choice))


FACTS_MARKER = "\n\n<!--faits-->\n\n"            # sépare la réponse du modèle du détail calculé par l'appli
RESET_KEYS = {"guests", "allergies", "allergy_scopes", "diet", "partial_diets", "country"}


def _apply(intent: Intent, before) -> str | None:
    """Applique une demande (réservation, produit). Renvoie un message si la demande ne peut pas être appliquée."""
    current = state.booking()
    if intent.booking_changes:
        state.set_booking(current.with_changes(**intent.booking_changes),
                          reset_adjustments=bool(RESET_KEYS & intent.booking_changes.keys()))
    if intent.swap:
        options = before.alternatives.get(intent.swap)
        if not options:
            return f"Il n'y a pas de {SLOTS[intent.swap].label.lower()} dans le panier."
        if len(options) == 1:
            return f"C'est le seul choix qui respecte toutes vos demandes pour : {SLOTS[intent.swap].label.lower()}."
        _swap(intent.swap, len(options))
    if intent.remove:
        _remove(intent.remove)
    if intent.restore:
        _restore(intent.restore)
    return None


def _answer(message: str) -> str:
    before = state.current_basket()
    current = state.booking()
    # 1. le modèle de langage, s'il est configuré (clé dans app/.env)
    if llm.available():
        try:
            reply = llm.respond(message, current, before, st.session_state["chat"][:-1])
        except llm.LlmUnavailable:
            reply = None
        if reply is not None:
            intent = Intent(booking_changes=reply.booking_changes, swap=reply.swap, remove=reply.remove,
                            restore=reply.restore)
            problem = _apply(intent, before)
            if problem:
                return f"{reply.message}\n\n{problem}"
            if intent.booking_changes or intent.swap or intent.remove or intent.restore:
                facts = describe_changes(before, state.current_basket(), intent)
                return f"{reply.message}{FACTS_MARKER}{facts}"
            return reply.message
    # 2. sinon, l'assistant par mots-clés
    intent = parse(message, current)
    if intent.note:
        return intent.note
    if intent.explain:
        item = before.item(intent.explain)
        return explain_item(item, current) if item else f"Il n'y a pas de {SLOTS[intent.explain].label.lower()} dans le panier."
    problem = _apply(intent, before)
    return problem or describe_changes(before, state.current_basket(), intent)


# ------------------------------------------------------------------------------------------------
# Page
# ------------------------------------------------------------------------------------------------
b = state.booking()
basket = state.current_basket()
slug = b.guests.lower().replace(" ", "-")
_show_notice(basket)

html(navbar())

with st.container(key="hero"):
    left, right = st.columns([1.75, 1], gap="large", vertical_alignment="center")
    with left:
        html(hero_text(b))
        c1, c2, _ = st.columns([1.25, 1.1, 0.6])
        if c1.button("Modifier la réservation", type="primary", icon=":material/edit:", use_container_width=True):
            booking_dialog()
        c2.download_button("Liste de courses", shopping_pdf(basket), file_name=f"courses-{slug}.pdf",
                           mime="application/pdf", icon=":material/download:", use_container_width=True)
    with right:
        html(stats(basket))

# Moment d'arrivée
html(section("Votre liste de courses", f"{basket.size} produits pour le petit-déjeuner, à trouver en une seule fois"))
st.session_state["moment_choice"] = b.moment.key
st.segmented_control(
    "Moment d'arrivée", list(MOMENTS), key="moment_choice", on_change=_on_moment_change, label_visibility="collapsed",
    format_func=lambda k: f"{MOMENTS[k].title} · {MOMENTS[k].subtitle.split(' · ')[0].replace('Arrivée ', '')}",
)
recommended = MOMENTS[b.recommended_moment]
html(f'<div class="wb-hint">Conseillé pour une arrivée à {b.arrival_time.hour} h {b.arrival_time.minute:02d} : '
     f"<b>{recommended.title}</b> ({recommended.subtitle.split(' · ')[-1]}).</div>")
for gap in basket.gaps:
    html(gap_notice(gap.label, gap.reason))

# Produits
st.write("")
pictures = state.photos([i.code for i in basket.items])
per_row = 4
for start in range(0, len(basket.items), per_row):
    cols = st.columns(per_row, gap="medium")
    for col, item in zip(cols, basket.items[start:start + per_row]):
        n_options = len(basket.alternatives[item.slot])
        with col.container(key=f"pcard-{item.slot}"):
            html(product_card(item, pictures.get(item.code), b))
            s0, s1, s2 = st.columns([0.55, 1, 1])
            with s0.popover(":material/info:", help="Pourquoi ce produit ?"):
                st.markdown(explain_item(item, b))
                if item.tags:
                    st.caption("Étiquettes : " + " · ".join(item.tags))
            s1.button("Autre", key=f"swap_{item.slot}", icon=":material/autorenew:", type="tertiary",
                      on_click=_swap, args=(item.slot, n_options), disabled=n_options < 2,
                      help="Proposer un autre produit qui respecte les mêmes critères")
            s2.button("Retirer", key=f"rm_{item.slot}", icon=":material/close:", type="tertiary",
                      on_click=_remove, args=(item.slot,), help="Retirer ce produit du panier")

if not basket.items:
    html(gap_notice("Panier vide", "tous les produits ont été retirés : remettez-en un ci-dessous, "
                    "ou modifiez la réservation"))
removed = [s for s in plan_slots(b) if s in st.session_state["removed"]]
if removed:
    st.write("")
    cols = st.columns([1.1, *[1] * len(removed), max(1, 5 - len(removed))], vertical_alignment="center")
    cols[0].caption("Retirés du panier")
    for col, slot in zip(cols[1:], removed):
        col.button(SLOTS[slot].label, key=f"restore_{slot}", icon=":material/undo:", on_click=_restore,
                   args=(slot,), use_container_width=True, help="Remettre ce produit dans le panier")

# Carte de bienvenue + assistant
html(section("Avant leur arrivée", "Une carte à poser sur la table, et un assistant pour tout ajuster"))
st.write("")
left, right = st.columns([1.1, 1], gap="large")

with left:
    with st.container(key="panel-card"):
        card = build_card(basket)
        html('<p class="wb-panel-title">Carte de bienvenue</p>'
             f'<p class="wb-panel-sub">En {LANGUAGES[b.language].lower()} · format A5, à poser sur la table</p>')
        html(postcard(card))

with right:
    with st.container(key="panel-print"):
        html('<p class="wb-panel-title">À imprimer</p>'
             '<p class="wb-panel-sub">Tout ce qu\'il faut, prêt pour le magasin et pour la table.</p>')
        st.download_button("Carte de bienvenue (PDF)", card_pdf(card), file_name=f"carte-{slug}.pdf",
                           mime="application/pdf", icon=":material/mail:", use_container_width=True)
        st.download_button("Liste de courses (PDF)", shopping_pdf(basket), file_name=f"courses-{slug}.pdf",
                           mime="application/pdf", icon=":material/shopping_cart:", use_container_width=True)
        st.download_button("Liste de courses (texte)", shopping_text(basket), file_name=f"courses-{slug}.txt",
                           mime="text/plain", icon=":material/checklist:", use_container_width=True)
        html('<p class="wb-panel-sub" style="margin-top:12px !important">Une question ou un changement de dernière '
             "minute ? Le bouton de discussion, en bas à droite, ajuste le panier pour vous.</p>")


# Assistant : bouton rond en bas à droite, qui ouvre la discussion
SUGGESTIONS = (
    ("Décrire mes voyageurs", "C'est la famille Rossi : 2 adultes et 2 enfants de 4 et 7 ans, ils viennent d'Italie et "
                              "arrivent vendredi vers 15 h. Le petit est allergique aux noix."),
    ("Ils arrivent à minuit", "Leur vol a du retard, ils arrivent finalement vers minuit."),
    ("Remplacer le jus", "Remplace le jus par un autre."),
    ("Pourquoi ce muesli ?", "Pourquoi as-tu choisi ce muesli ?"),
)


def _send(text: str) -> None:
    """Affiche tout de suite le message de l'hôte ; la réponse est préparée au passage suivant (avec « … »)."""
    st.session_state["chat"].append({"role": "user", "content": text})
    st.session_state["chat_pending"] = text


def _clear_chat() -> None:
    st.session_state["chat"] = []
    st.session_state.pop("chat_pending", None)


@st.fragment
def chat_panel() -> None:
    """La discussion tourne dans un fragment : pendant que l'assistant réfléchit, seule cette fenêtre travaille,
    le reste de la page ne se fige pas."""
    b = state.booking()
    mode = f"IA · {llm.provider_label()}" if llm.available() else "Mode simple"
    head, clear = st.columns([5, 1], vertical_alignment="center")
    head.markdown(
        '<div class="wb-chat-head"><div class="wb-chat-avatar">' + CHAT_ICON + "</div><div>"
        '<div class="wb-chat-name">Assistant Welcome Box</div>'
        f'<div class="wb-chat-status"><span class="dot"></span>En ligne · {mode}</div></div></div>',
        unsafe_allow_html=True,
    )
    clear.button(":material/delete_sweep:", key="chat_clear", type="tertiary", help="Effacer la discussion",
                 on_click=_clear_chat, disabled=not st.session_state["chat"])

    pending = st.session_state.get("chat_pending")
    # Les messages sont écrits du plus récent au plus ancien, et le conteneur les affiche à l'envers
    # (column-reverse) : la discussion reste ainsi collée en bas, sur le dernier message, sans défilement à faire.
    with st.container(height=380, border=False, key="chat-scroll"):
        if pending:
            st.markdown('<div class="wb-typing" aria-label="L\'assistant écrit"><span></span><span></span><span></span></div>',
                        unsafe_allow_html=True)
        for i, msg in reversed(list(enumerate(st.session_state["chat"]))):
            with st.container(key=f"msg-{i}-{msg['role']}"):
                main, _, facts = msg["content"].partition(FACTS_MARKER)
                st.markdown(main)
                if facts:
                    with st.expander("Ce qui change"):
                        st.markdown(facts)
        with st.container(key="chat-suggestions"):    # toujours présent, pour une mise en page stable
            if not st.session_state["chat"]:
                for i, (label, text) in enumerate(SUGGESTIONS):
                    st.button(label, key=f"sugg_{i}", on_click=_send, args=(text,))
        with st.container(key="msg-welcome-assistant"):
            st.markdown(f"Bonjour {b.host} 👋 Je peux **remplir la réservation** à partir du message de vos voyageurs, "
                        "**ajuster le panier** ou répondre à vos questions.")

    prompt = st.chat_input("Écrivez votre message…", key="chat_box")
    if prompt:
        _send(prompt)
        st.rerun(scope="fragment")                    # affiche le message et les « … » tout de suite

    if pending:                                       # la réponse arrive : seule cette fenêtre attend
        snapshot = (state.booking(), dict(st.session_state["swaps"]), frozenset(st.session_state["removed"]))
        st.session_state["chat"].append({"role": "assistant", "content": _answer(pending)})
        st.session_state.pop("chat_pending", None)
        changed = snapshot != (state.booking(), dict(st.session_state["swaps"]), frozenset(st.session_state["removed"]))
        st.rerun(scope="app" if changed else "fragment")   # la page ne se recharge que si le panier a changé


with st.container(key="chat-fab"):
    with st.popover(":material/chat:"), st.container(key="chat-panel"):
        chat_panel()

html(footer())
