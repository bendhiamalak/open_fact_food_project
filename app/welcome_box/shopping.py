"""Liste de courses à emporter au magasin : les produits regroupés par rayon, avec une case à cocher."""

from __future__ import annotations

from collections import defaultdict

from .models import Basket
from .pdf import ACCENT, ATTRIBUTION, MUTED, TEXT, new_pdf


def by_aisle(basket: Basket) -> dict[str, list]:
    groups: dict[str, list] = defaultdict(list)
    for item in basket.items:
        groups[item.aisle].append(item)
    return dict(groups)


def _line(item) -> str:
    details = " · ".join(x for x in (item.brand[:35], item.quantity) if x)
    who = f" (pour : {item.who.lower()})" if item.who != "Tous" else ""
    avoid = f" — à éviter si allergie : {', '.join(a.lower() for a in item.not_for)}" if item.not_for else ""
    if item.diet_not_for:
        avoid += f" — pas pour : {', '.join(d.lower() for d in item.diet_not_for)}"
    return f"{item.name}{f' — {details}' if details else ''}{who}{avoid}"


def shopping_text(basket: Basket) -> str:
    b = basket.booking
    lines = [f"Liste de courses — {b.guests}", b.moment.purpose, ""]
    for aisle, items in by_aisle(basket).items():
        lines.append(aisle.upper())
        lines += [f"  [ ] {_line(i)}" for i in items]
        lines.append("")
    for gap in basket.gaps:
        lines.append(f"À prévoir : {gap.label.lower()} — {gap.reason}.")
    return "\n".join(lines).strip() + "\n"


def shopping_pdf(basket: Basket) -> bytes:
    """Liste au format A6 portrait (une main, dans le rayon)."""
    b = basket.booking
    pdf, family, safe = new_pdf("P", (148, 105))        # A6 : 105 × 148 mm
    pdf.set_margins(10, 10, 10)
    pdf.set_xy(10, 10)

    pdf.set_font(family, "B", 15)
    pdf.set_text_color(*ACCENT)
    pdf.multi_cell(0, 7, safe(f"Courses · {b.guests}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, "", 9)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(0, 5, safe(b.moment.purpose), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    for aisle, items in by_aisle(basket).items():
        pdf.set_font(family, "B", 9)
        pdf.set_text_color(*ACCENT)
        pdf.cell(0, 6, safe(aisle.upper()), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(family, "", 9.5)
        pdf.set_text_color(*TEXT)
        for item in items:
            y = pdf.get_y()
            pdf.rect(10, y + 1, 3.2, 3.2)
            pdf.set_x(15)
            pdf.multi_cell(0, 5, safe(_line(item)), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    if basket.gaps:
        pdf.ln(1)
        pdf.set_font(family, "", 8.5)
        pdf.set_text_color(*MUTED)
        for gap in basket.gaps:
            pdf.multi_cell(0, 4.5, safe(f"À prévoir : {gap.label.lower()} — {gap.reason}."), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font(family, "", 6.5)
    pdf.set_text_color(*MUTED)
    pdf.set_y(-12)
    pdf.cell(0, 4, safe(ATTRIBUTION))
    return bytes(pdf.output())
