from __future__ import annotations

import json
import os
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Theme:
    name: str
    background: str
    surface: str
    surface_alt: str
    primary: str
    accent: str
    text_primary: str
    text_secondary: str
    danger: str
    success: str
    divider: str


DARK_THEME = Theme("dark", "#121212", "#1E1E1E", "#2A2A2A", "#6C63FF", "#4ECDC4",
                   "#F5F5F5", "#B0B0B0", "#FF6B6B", "#4CAF7D", "#333333")
LIGHT_THEME = Theme("light", "#FAFAFA", "#FFFFFF", "#F0F0F5", "#6C63FF", "#00A99D",
                    "#1A1A1A", "#5A5A5A", "#E53935", "#2E9E5B", "#E0E0E0")
THEMES: dict[str, Theme] = {"dark": DARK_THEME, "light": LIGHT_THEME}


def _themes_dir() -> str:
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(root, "assets", "themes")


def load_theme_file(name: str) -> "Theme | None":
    """Load assets/themes/<name>.json if present and valid; otherwise None."""
    path = os.path.join(_themes_dir(), f"{name}.json")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return Theme(**{f.name: str(data[f.name]) for f in fields(Theme)})
    except (OSError, ValueError, KeyError, TypeError):
        return None


def get_theme(name: str) -> Theme:
    """Theme by name. JSON files in assets/themes override the built-in palettes,
    so colors can be changed without touching code."""
    if name not in THEMES:
        name = "dark"
    return load_theme_file(name) or THEMES[name]


def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, alpha)
