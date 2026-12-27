from __future__ import annotations

import os

from app.utils.paths import assets_dir

# Kivy's default font (Roboto) has no Devanagari or Arabic-script glyphs, so notes in
# those languages need an explicit font. Files are fetched by tools/fetch_assets.py.
LANGUAGE_UI_FONTS = {
    "hi": "NotoSansDevanagari-Regular.ttf",
    "ur": "NotoNastaliqUrdu-Regular.ttf",
}


def font_for_language(language: str | None, default: str = "Roboto") -> str:
    """Path of a font able to draw `language`, or `default` if none is installed."""
    filename = LANGUAGE_UI_FONTS.get(language or "")
    if filename:
        path = os.path.join(assets_dir(), "fonts", filename)
        if os.path.isfile(path):
            return path
    return default
