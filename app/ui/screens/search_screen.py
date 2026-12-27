from __future__ import annotations

import re
from typing import Any

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import escape_markup

from app.settings import hex_to_rgba
from app.utils.fonts import font_for_language
from app.ui.screens.base_screen import BaseScreen
from app.ui.widgets.common import NoteCard
from app.ui.widgets.helpers import IconButton, make_topbar, paint_background, styled_label

DATE_RE = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")
RESULT_LIMIT = 100


class SearchScreen(BaseScreen):
    def __init__(self, services, **kwargs):
        super().__init__(services, **kwargs)
        self._debounce = None

    def build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical")
        self.add_widget(self._root)

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))
        self._construct()
        self._run_search()

    def _construct(self) -> None:
        theme = self.theme
        tint = hex_to_rgba(theme.text_primary)
        self._root.clear_widgets()
        self._root.add_widget(make_topbar("Search", theme, left=[IconButton("back", tint, 40, on_tap=self.go_back)]))

        self._query = TextInput(
            multiline=False, font_size=dp(16), size_hint_y=None, height=dp(46),
            hint_text="Title, text, keyword, folder, #tag or date (2026-07)",
            background_color=hex_to_rgba(theme.surface), foreground_color=hex_to_rgba(theme.text_primary),
            hint_text_color=hex_to_rgba(theme.text_secondary), cursor_color=hex_to_rgba(theme.accent),
            padding=(dp(14), dp(13)))
        self._query.bind(text=self._on_text)
        wrap = BoxLayout(size_hint_y=None, height=dp(62), padding=(dp(12), dp(8)))
        wrap.add_widget(self._query)
        self._root.add_widget(wrap)

        scroll = ScrollView(bar_width=dp(3))
        self._list = GridLayout(cols=1, size_hint_y=None, spacing=dp(10), padding=(dp(12), dp(4), dp(12), dp(16)))
        self._list.bind(minimum_height=self._list.setter("height"))
        scroll.add_widget(self._list)
        self._root.add_widget(scroll)
        Clock.schedule_once(lambda _dt: setattr(self._query, "focus", True), 0.2)

    def _on_text(self, *_args) -> None:
        if self._debounce is not None:
            self._debounce.cancel()
        self._debounce = Clock.schedule_once(lambda _dt: self._run_search(), 0.25)

    def _search(self, query: str) -> list[dict[str, Any]]:
        notes = self.services.notes
        if not query:
            return notes.list_all(limit=30)
        if DATE_RE.match(query):
            return notes.search_by_date_range(query, query + "~")[:RESULT_LIMIT]
        if query.startswith("#") and len(query) > 1:
            results = []
            for nid in self.services.tags.notes_with_tag(query[1:].lower()):
                note = notes.get(nid)
                if note and not note["is_trashed"]:
                    results.append(note)
            return results[:RESULT_LIMIT]
        return notes.search(query)[:RESULT_LIMIT]

    def _run_search(self) -> None:
        query = self._query.text.strip()
        results = self._search(query)
        self._list.clear_widgets()
        if not results:
            self._list.add_widget(styled_label("No matching notes.", self.theme, 15, secondary=True,
                                               size_hint_y=None, height=dp(80)))
            return
        for note in results:
            preview = " ".join((note.get("content") or "").split())[:140]
            self._list.add_widget(NoteCard(
                on_open=lambda nid: self.go("editor", note_id=nid),
                title=escape_markup(note["title"]), preview=preview or "(empty note)", meta=note["updated_at"][:10],
                note_id=note["id"], text_color=hex_to_rgba(self.theme.text_primary),
                subtext_color=hex_to_rgba(self.theme.text_secondary), bg_color=hex_to_rgba(self.theme.surface),
                font_px=dp(self.services.font_size),
                font_name=font_for_language(note.get("language"))))
