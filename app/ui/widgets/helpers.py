from __future__ import annotations

import os
from typing import Callable, Optional, Sequence

from kivy.animation import Animation
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput

from app.settings import Theme, hex_to_rgba

ICON_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "assets", "icons",
)


def icon_path(name: str) -> str:
    return os.path.join(ICON_DIR, f"{name}.png")


class IconButton(ButtonBehavior, Image):
    """Tintable PNG icon that acts as a button, with a quick press animation."""

    def __init__(self, icon: str, tint: Sequence[float] = (1, 1, 1, 1),
                 size_px: float = 44, on_tap: Optional[Callable[[], None]] = None, **kwargs):
        super().__init__(source=icon_path(icon), color=tint, size_hint=(None, None),
                         size=(dp(size_px), dp(size_px)), allow_stretch=True, **kwargs)
        self.icon_name = icon
        self._on_tap = on_tap

    def set_icon(self, icon: str) -> None:
        self.icon_name = icon
        self.source = icon_path(icon)

    def on_press(self):
        Animation.cancel_all(self, "opacity")
        Animation(opacity=0.55, duration=0.06).start(self)

    def on_release(self):
        Animation(opacity=1.0, duration=0.12).start(self)
        if self._on_tap is not None:
            self._on_tap()


def paint_background(widget, rgba: Sequence[float], radius: Optional[float] = None) -> None:
    """Attach (or replace) a background fill behind `widget`, kept in sync with its geometry."""
    existing = getattr(widget, "_bg_instructions", None)
    if existing is not None:
        color_instr, shape = existing
        color_instr.rgba = rgba
        return

    with widget.canvas.before:
        color_instr = Color(*rgba)
        shape = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius]) \
            if radius else Rectangle(pos=widget.pos, size=widget.size)
    widget._bg_instructions = (color_instr, shape)

    def _sync(*_a):
        shape.pos = widget.pos
        shape.size = widget.size

    widget.bind(pos=_sync, size=_sync)


def styled_label(text: str, theme: Theme, font_px: float = 16, secondary: bool = False,
                 bold: bool = False, **kwargs) -> Label:
    color = theme.text_secondary if secondary else theme.text_primary
    return Label(text=text, color=hex_to_rgba(color), font_size=dp(font_px), bold=bold, **kwargs)


def make_topbar(title: str, theme: Theme, left: Optional[Sequence[IconButton]] = None,
                right: Optional[Sequence[IconButton]] = None) -> BoxLayout:
    bar = BoxLayout(size_hint_y=None, height=dp(56), padding=(dp(8), dp(6)), spacing=dp(4))
    paint_background(bar, hex_to_rgba(theme.surface))
    for button in left or []:
        bar.add_widget(button)
    bar.add_widget(styled_label(title, theme, 20, bold=True, halign="left", valign="middle",
                                 text_size=(None, None)))
    for button in right or []:
        bar.add_widget(button)
    return bar


def show_toast(parent_window, message: str, theme: Theme, seconds: float = 1.8) -> None:
    """Small transient message at the bottom of the window (no external dependency)."""
    from kivy.clock import Clock

    label = Label(text=message, color=hex_to_rgba(theme.text_primary), font_size=dp(14),
                  size_hint=(None, None), padding=(dp(16), dp(10)))
    label.texture_update()
    label.size = (label.texture_size[0] + dp(32), label.texture_size[1] + dp(20))
    label.pos = ((parent_window.width - label.width) / 2, dp(90))
    with label.canvas.before:
        Color(*hex_to_rgba(theme.surface_alt, 0.97))
        RoundedRectangle(pos=label.pos, size=label.size, radius=[dp(18)])
    parent_window.add_widget(label)
    label.opacity = 0
    Animation(opacity=1, duration=0.15).start(label)

    def _dismiss(_dt):
        anim = Animation(opacity=0, duration=0.25)
        anim.bind(on_complete=lambda *_: parent_window.remove_widget(label))
        anim.start(label)

    Clock.schedule_once(_dismiss, seconds)


def prompt_text(title: str, theme: Theme, on_submit: Callable[[str], None],
                initial: str = "", hint: str = "") -> Popup:
    content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(14))
    field = TextInput(text=initial, hint_text=hint, multiline=False, size_hint_y=None,
                      height=dp(44), font_size=dp(16))
    buttons = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
    popup = Popup(title=title, content=content, size_hint=(0.88, None), height=dp(200),
                  auto_dismiss=True)

    def _submit(*_a):
        value = field.text.strip()
        popup.dismiss()
        if value:
            on_submit(value)

    from .common import RoundedButton
    cancel = RoundedButton(text="Cancel", bg_color=hex_to_rgba(theme.surface_alt))
    cancel.bind(on_release=lambda *_: popup.dismiss())
    ok = RoundedButton(text="OK", bg_color=hex_to_rgba(theme.primary))
    ok.bind(on_release=_submit)
    field.bind(on_text_validate=_submit)
    buttons.add_widget(cancel)
    buttons.add_widget(ok)
    content.add_widget(field)
    content.add_widget(buttons)
    popup.open()
    return popup


def choice_popup(title: str, theme: Theme, choices: Sequence[tuple[str, Callable[[], None]]]) -> Popup:
    """Vertical list of action buttons — used for note context menus and pickers."""
    from .common import RoundedButton

    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
    popup = Popup(title=title, content=content, size_hint=(0.85, None),
                  height=dp(70 + 56 * len(choices)), auto_dismiss=True)
    for label, action in choices:
        btn = RoundedButton(text=label, bg_color=hex_to_rgba(theme.surface_alt))

        def _run(_btn, act=action):
            popup.dismiss()
            act()

        btn.bind(on_release=_run)
        content.add_widget(btn)
    popup.open()
    return popup
