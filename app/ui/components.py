"""Composants d'affichage (HTML) de l'appli Welcome Box."""

from __future__ import annotations

from html import escape
from pathlib import Path

import streamlit as st

from welcome_box.card import WelcomeCard
from welcome_box.config import NUTRISCORE_COLORS
from welcome_box.models import Basket, BasketItem, Booking

CSS_PATH = Path(__file__).with_name("style.css")

# Illustration quand le produit n'a pas de photo
SLOT_EMOJI = {"pain": "🥖", "cereales": "🥣", "tartinable": "🍯", "jus": "🧃", "laitier": "🥄", "lait": "🥛",
              "fruit": "🍎", "douceur": "🧁", "specialite": "🥐", "sport": "💪"}

NUTRI_WORDS = {"a": "excellente", "b": "bonne", "c": "moyenne", "d": "faible", "e": "très faible"}

CHAT_ICON = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="7" width="16" height="12" '
             'rx="3"></rect><path d="M12 3v4M9 13h.01M15 13h.01"></path></svg>')

HOUSE = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 9l9-6 9 6v11a1 1 0 0 1-1 1H4a1 '
         '1 0 0 1-1-1z"></path><path d="M9 21v-8h6v8"></path></svg>')


def inject_css() -> None:
    st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n > 1 else ''}"


def navbar() -> str:
    return ('<div class="wb-nav"><div class="wb-logo"><span class="mark">' + HOUSE + "</span>Welcome Box</div>"
            '<span class="tag">Le panier d\'accueil des hôtes Airbnb</span></div>')


def guests_label(b: Booking) -> str:
    return b.guests[0].lower() + b.guests[1:] if b.guests.lower().startswith("famille") else b.guests


def hero_text(b: Booking) -> str:
    when = f"{b.arrival_day.lower()} à {b.arrival_time.hour} h {b.arrival_time.minute:02d}"
    pills = [f"Venus {b.country_info.origin}", f"Arrivée {when}",
             _plural(b.adults, "adulte") + (f" · {_plural(b.children, 'enfant')}" if b.children else "")]
    if b.children_ages:
        pills[-1] += f" ({b.children_ages})"
    classes = [""] * len(pills)
    scope_words = {"tous": "tout le monde", "enfants": "les enfants", "adulte": "un adulte"}
    for allergy in b.allergies:
        pills.append(f"Allergie {allergy.lower()} · {scope_words[b.scope(allergy)]}")
        classes.append("alert")
    if b.shared_diet != "Aucun":
        pills.append(f"{b.shared_diet} · tout le monde")
        classes.append("")
    for diet, scope in b.diet_needs:
        pills.append(f"{diet} · {scope_words[scope]}")
        classes.append("")
    if b.athletes:
        pills.append(_plural(b.athletes, "sportif"))
        classes.append("sport")
    pill_html = "".join(f'<span class="wb-pill {c}">{escape(p)}</span>' for p, c in zip(pills, classes))
    return (
        f'<div class="wb-eyebrow">Petit-déjeuner d\'accueil · {escape(b.city)}</div>'
        f'<div class="wb-h1">Le panier de la {escape(guests_label(b))}</div>'
        f'<div class="wb-lead">{escape(b.moment.purpose)}. Des produits qu\'ils connaissent, de bonne qualité '
        "et sûrs pour leurs allergies, à acheter en une fois.</div>"
        f'<div class="wb-pills">{pill_html}</div>'
    )


def nutri_badge(grade: str | None) -> str:
    if not grade:
        return '<span class="ns none">artisanal</span>'
    bg, fg = NUTRISCORE_COLORS[grade]
    return (f'<span class="ns" style="background:{bg};color:{fg}" '
            f'title="Nutri-Score {grade.upper()}">{grade.upper()}</span>')


def stats(basket: Basket) -> str:
    b = basket.booking
    rows = []
    if b.is_domestic:
        good = sum(i.nutriscore in ("a", "b") for i in basket.items)
        rows.append((f"{good}/{basket.size}", "produits notés A ou B au Nutri-Score"))
    else:
        rows.append((f"{basket.n_familiar}/{basket.size}", f"produits qu'ils connaissent déjà {b.country_info.adjective}"))
    grade = basket.nutriscore_mean
    rows.append((nutri_badge(grade) + f"{NUTRI_WORDS[grade].capitalize()}" if grade else "—",
                 "qualité nutritionnelle moyenne du panier"))
    if b.allergies:
        rows.append((f"{basket.n_safe}/{basket.size}",
                     f"conviennent à tout le monde (sans {', '.join(a.lower() for a in b.allergies)})"))
    else:
        rows.append((str(basket.size), "produits à acheter"))
    return '<div class="wb-stats">' + "".join(
        f'<div class="wb-stat"><div class="v">{v}</div><div class="l">{escape(l)}</div></div>' for v, l in rows
    ) + "</div>"


def section(title: str, subtitle: str = "") -> str:
    return f'<div class="wb-section"><h2>{escape(title)}</h2><p>{escape(subtitle)}</p></div>'


def gap_notice(label: str, reason: str) -> str:
    return f'<div class="wb-gap"><span>💡</span><span><b>{escape(label)}</b> : {escape(reason)}.</span></div>'


WHO_CHIPS = {
    "Adultes": '<span class="chip adults">Adultes</span>',
    "Enfants": '<span class="chip kids">Enfants</span>',
    "Sportif": '<span class="chip sport">Sportif</span>',
    "Sportifs": '<span class="chip sport">Sportifs</span>',
}


def product_card(item: BasketItem, photo: str | None, booking: Booking) -> str:
    """Carte produit à hauteur fixe : photo (Nutri-Score et « pour qui » posés dessus), rayon, nom, marque, étiquettes."""
    picture = (f'<img src="{escape(photo)}" alt="{escape(item.name)}" loading="lazy">' if photo
               else f'<span class="emoji" aria-hidden="true">{SLOT_EMOJI.get(item.slot, "🛒")}</span>')
    chips = []
    if item.local:
        chips.append(f'<span class="chip local">{"Douceur artisanale" if booking.is_domestic else "Spécialité française"}</span>')
    elif not booking.is_domestic:
        chips.append(f'<span class="chip known" title="Aussi vendu {escape(booking.country_info.adjective)}">Ils connaissent</span>'
                     if item.familiar else '<span class="chip new">Nouveau pour eux</span>')
    if item.slot == "sport" and item.proteins is not None:
        chips.append(f'<span class="chip sport">{item.proteins:.0f} g de protéines</span>')
    chips += [f'<span class="chip tag">{escape(t)}</span>' for t in item.tags]
    if item.diet_not_for:
        chips.insert(0, '<span class="chip local">Pas ' + escape(", ".join(d.lower() for d in item.diet_not_for))
                     + "</span>")
    if item.not_for:
        label = ("Allergènes non vérifiés" if item.allergen_status == "inconnu"
                 else "Contient : " + ", ".join(a.lower() for a in item.not_for))
        chips.insert(0, f'<span class="chip alert" title="À éviter en cas d\'allergie : '
                        f'{escape(", ".join(a.lower() for a in item.not_for))}">{escape(label)}</span>')
    meta = " · ".join(x for x in (item.brand, item.quantity) if x)
    return (
        f'<div class="wb-product"><div class="photo">{picture}'
        f'<span class="ns-float">{nutri_badge(item.nutriscore)}</span>'
        f'<span class="who-float">{WHO_CHIPS.get(item.who, "")}</span></div>'
        f'<div class="body"><div class="aisle">{escape(item.aisle)}</div>'
        f'<div class="name" title="{escape(item.name)}">{escape(item.name)}</div>'
        f'<div class="meta" title="{escape(meta)}">{escape(meta) or "&nbsp;"}</div>'
        f'<div class="chips">{"".join(chips) or "&nbsp;"}</div></div></div>'
    )


def postcard(card: WelcomeCard) -> str:
    return (f'<div class="wb-postcard"><div class="g">{escape(card.greeting)}</div>'
            f"<p>{escape(card.body)}</p><p class=\"sig\">{escape(card.signature)}</p></div>")


def splash() -> str:
    """Écran de chargement, le temps de préparer la sélection de produits (premier lancement)."""
    mark = HOUSE.replace('width="18" height="18"', 'width="30" height="30"')
    return (
        '<div class="wb-splash" role="status" aria-live="polite">'
        f'<div class="mark">{mark}</div>'
        '<div class="title">Welcome Box</div>'
        '<div class="sub">Je prépare la sélection de produits pour composer votre panier d\'accueil…</div>'
        '<div class="foods" aria-hidden="true"><span>🥖</span><span>🥣</span><span>🍯</span><span>🧃</span><span>🥐</span></div>'
        '<div class="bar" aria-hidden="true"></div>'
        "</div>"
    )


def footer() -> str:
    return ('<div class="wb-footer">Welcome Box · Photos et informations produits : Open Food Facts, '
            "sous licence Open Database License</div>")
