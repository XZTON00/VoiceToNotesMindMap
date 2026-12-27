from __future__ import annotations

from typing import Callable, Optional

from kivy.lang import Builder
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

Builder.load_string("""
<RoundedButton>:
    size_hint_y: None
    height: dp(48)
    padding: dp(16), 0
    canvas.before:
        Color:
            rgba: self.bg_color if not self.disabled else (0.4, 0.4, 0.4, 0.5)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [self.corner_radius]
    Label:
        text: root.text
        color: root.text_color
        bold: True
        font_size: root.font_px
        halign: 'center'
        valign: 'middle'
        text_size: self.size

<Card>:
    padding: dp(14)
    spacing: dp(6)
    canvas.before:
        Color:
            rgba: self.bg_color
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(16)]

<NoteCard>:
    orientation: 'vertical'
    size_hint_y: None
    height: dp(96)
    Label:
        text: ('[b]' + root.title + '[/b]')
        markup: True
        font_name: root.font_name
        color: root.text_color
        font_size: root.font_px + dp(2)
        halign: 'left'
        valign: 'middle'
        text_size: self.width, None
        shorten: True
        shorten_from: 'right'
        size_hint_y: None
        height: dp(26)
    Label:
        text: root.preview
        font_name: root.font_name
        color: root.subtext_color
        font_size: root.font_px - dp(2)
        halign: 'left'
        valign: 'top'
        text_size: self.size
        shorten: True
        max_lines: 2
    Label:
        text: root.meta
        color: root.subtext_color
        font_size: root.font_px - dp(4)
        halign: 'left'
        valign: 'middle'
        text_size: self.width, None
        size_hint_y: None
        height: dp(18)
""")


class RoundedButton(ButtonBehavior, BoxLayout):
    text = StringProperty("")
    bg_color = ListProperty([0.42, 0.39, 1.0, 1])
    text_color = ListProperty([1, 1, 1, 1])
    corner_radius = NumericProperty(24)
    font_px = NumericProperty(16)


class Card(BoxLayout):
    bg_color = ListProperty([0.12, 0.12, 0.12, 1])


class NoteCard(ButtonBehavior, Card):
    title = StringProperty("")
    preview = StringProperty("")
    meta = StringProperty("")
    text_color = ListProperty([0.96, 0.96, 0.96, 1])
    subtext_color = ListProperty([0.69, 0.69, 0.69, 1])
    font_px = NumericProperty(16)
    font_name = StringProperty("Roboto")
    note_id = NumericProperty(0)
    pinned = BooleanProperty(False)
    favorite = BooleanProperty(False)

    def __init__(self, on_open: Optional[Callable[[int], None]] = None,
                 on_long_press: Optional[Callable[[int], None]] = None, **kwargs):
        super().__init__(**kwargs)
        self._on_open = on_open
        self._on_long_press = on_long_press
        self._long_press_event = None
        self._long_pressed = False

    def on_press(self):
        from kivy.clock import Clock
        self._long_pressed = False
        if self._on_long_press is not None:
            self._long_press_event = Clock.schedule_once(self._fire_long_press, 0.6)

    def on_release(self):
        from kivy.clock import Clock
        if self._long_press_event is not None:
            Clock.unschedule(self._long_press_event)
            self._long_press_event = None
        if self._long_pressed:
            self._long_pressed = False
            return
        if self._on_open is not None:
            self._on_open(self.note_id)

    def _fire_long_press(self, _dt):
        self._long_press_event = None
        self._long_pressed = True
        if self._on_long_press is not None:
            self._on_long_press(self.note_id)
