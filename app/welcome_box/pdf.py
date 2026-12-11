"""Outils communs aux PDF (carte d'accueil, liste de courses)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

ACCENT = (15, 95, 88)
TEXT = (38, 39, 48)
MUTED = (86, 90, 102)
ATTRIBUTION = "Contains data from Open Food Facts, available under the Open Database License"

_FONT_CANDIDATES = [
    (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
    (Path("/Library/Fonts/Arial Unicode.ttf"), Path("/Library/Fonts/Arial Unicode.ttf")),
]


def new_pdf(orientation: str, size: tuple[float, float]):
    """Un PDF prêt à écrire, avec une police qui gère les accents si elle existe sur la machine.

    Renvoie (pdf, nom de police, fonction qui rend un texte imprimable).
    """
    from fpdf import FPDF  # import local : le reste de l'appli fonctionne même sans fpdf2

    pdf = FPDF(orientation=orientation, unit="mm", format=size)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    for regular, bold in _FONT_CANDIDATES:
        if regular.exists() and bold.exists():
            pdf.add_font("Body", "", str(regular))
            pdf.add_font("Body", "B", str(bold))
            return pdf, "Body", (lambda text: text)
    safe: Callable[[str], str] = lambda text: text.encode("latin-1", "replace").decode("latin-1")
    return pdf, "Helvetica", safe
