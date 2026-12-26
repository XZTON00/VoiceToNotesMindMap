from __future__ import annotations

from typing import Any, Optional

from kivy.core.window import Window
from kivy.uix.screenmanager import Screen

from app.settings import Theme, hex_to_rgba
from app.ui.app_services import AppServices
from app.ui.widgets.helpers import paint_background, show_toast


class BaseScreen(Screen):
    """Common behavior: services access, theming on entry, navigation helpers.

    Subclasses implement `build_ui()` (called once, lazily on first entry so
    startup stays fast on low-end devices) and optionally `refresh()` which
    runs on every entry to reload data.
    """

    def __init__(self, services: AppServices, **kwargs):
        super().__init__(**kwargs)
        self.services = services
        self._built = False

    @property
    def theme(self) -> Theme:
        return self.services.theme

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))
        self.apply_theme()
        self.refresh()

    def build_ui(self) -> None:  # pragma: no cover - implemented by subclasses
        raise NotImplementedError

    def apply_theme(self) -> None:
        """Re-tint widgets after a theme change. Subclasses extend as needed."""
        paint_background(self, hex_to_rgba(self.theme.background))

    def refresh(self) -> None:
        """Reload data from the repositories. Called on every entry."""

    def toast(self, message: str) -> None:
        show_toast(Window, message, self.theme)

    def go(self, screen_name: str, direction: str = "left", **context: Any) -> None:
        manager = self.manager
        if manager is None:
            return
        target = manager.get_screen(screen_name)
        for key, value in context.items():
            setattr(target, key, value)
        if direction == "left" and self.name != screen_name:
            history = getattr(manager, "nav_history", None)
            if history is not None:
                history.append(self.name)
        manager.transition.direction = direction
        manager.current = screen_name

    def go_back(self, fallback: str = "home") -> None:
        manager = self.manager
        if manager is None:
            return
        history = getattr(manager, "nav_history", [])
        target = history.pop() if history else fallback
        manager.transition.direction = "right"
        manager.current = target

    def on_back_pressed(self) -> bool:
        """Return True if the screen consumed the Android back button."""
        if self.name != "home":
            self.go_back()
            return True
        return False
