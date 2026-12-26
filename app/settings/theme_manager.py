from __future__ import annotations

from dataclasses import dataclass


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


def get_theme(name: str) -> Theme:
    return THEMES.get(name, DARK_THEME)


def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, alpha)
