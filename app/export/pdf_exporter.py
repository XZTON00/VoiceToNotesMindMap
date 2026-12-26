from __future__ import annotations

import os
from typing import Any, Optional

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", "fonts")

# Drop these TTFs into assets/fonts for non-Latin scripts; otherwise Helvetica
# is used, which only renders Latin text.
LANGUAGE_FONT_FILES = {
    "en-us": "NotoSans-Regular.ttf",
    "hi": "NotoSansDevanagari-Regular.ttf",
    "ur": "NotoNastaliqUrdu-Regular.ttf",
}
_REGISTERED: set[str] = set()


def _resolve_font(language: str) -> str:
    font_file = LANGUAGE_FONT_FILES.get(language)
    if font_file is None:
        return "Helvetica"
    name = os.path.splitext(font_file)[0]
    if name in _REGISTERED:
        return name
    path = os.path.join(FONTS_DIR, font_file)
    if not os.path.isfile(path):
        return "Helvetica"
    pdfmetrics.registerFont(TTFont(name, path))
    _REGISTERED.add(name)
    return name


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def export_note_pdf(note: dict[str, Any], paragraphs: list[dict[str, Any]], tags: list[str],
                    output_path: str, mind_map_image_path: Optional[str] = None) -> str:
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    font = _resolve_font(note.get("language", "en-us"))
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("T", parent=styles["Title"], fontName=font, alignment=TA_LEFT)
    meta_style = ParagraphStyle("M", parent=styles["Normal"], fontName=font, fontSize=9, textColor="#666666")
    body_style = ParagraphStyle("B", parent=styles["Normal"], fontName=font, fontSize=11, leading=16)

    doc = SimpleDocTemplate(output_path, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    story: list[Any] = [Paragraph(_escape(note.get("title", "Untitled Note")), title_style), Spacer(1, 0.3 * cm)]

    meta = []
    if note.get("created_at"):
        meta.append(f"Created: {note['created_at'][:19].replace('T', ' ')}")
    if note.get("updated_at"):
        meta.append(f"Last edited: {note['updated_at'][:19].replace('T', ' ')}")
    if tags:
        meta.append(f"Tags: {_escape(', '.join(tags))}")
    if meta:
        story.append(Paragraph(" | ".join(meta), meta_style))
    story.append(Spacer(1, 0.5 * cm))

    for p in (paragraphs or [{"text": note.get("content", "")}]):
        text = (p.get("text") or "").strip()
        if text:
            story += [Paragraph(_escape(text), body_style), Spacer(1, 0.3 * cm)]

    if mind_map_image_path and os.path.isfile(mind_map_image_path):
        story += [Spacer(1, 0.5 * cm),
                  Paragraph("Mind Map", ParagraphStyle("H", parent=styles["Heading2"], fontName=font)),
                  Spacer(1, 0.3 * cm),
                  RLImage(mind_map_image_path, width=16 * cm, height=12 * cm, kind="proportional")]
    doc.build(story)
    return output_path
