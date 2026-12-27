from __future__ import annotations

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.utils import escape_markup

from app.settings import hex_to_rgba
from app.utils.fonts import font_for_language
from app.ui.screens.base_screen import BaseScreen
from app.ui.widgets.common import NoteCard
from app.ui.widgets.helpers import IconButton, choice_popup, make_topbar, paint_background, styled_label


class TrashScreen(BaseScreen):
    def build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical")
        self.add_widget(self._root)

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))
        self._construct()
        self.refresh()

    def _construct(self) -> None:
        theme = self.theme
        tint = hex_to_rgba(theme.text_primary)
        self._root.clear_widgets()
        self._root.add_widget(make_topbar(
            "Trash", theme, left=[IconButton("back", tint, 40, on_tap=self.go_back)],
            right=[IconButton("trash", hex_to_rgba(theme.danger), 40, on_tap=self._confirm_empty)]))
        scroll = ScrollView(bar_width=dp(3))
        self._list = GridLayout(cols=1, size_hint_y=None, spacing=dp(10), padding=(dp(12), dp(8), dp(12), dp(16)))
        self._list.bind(minimum_height=self._list.setter("height"))
        scroll.add_widget(self._list)
        self._root.add_widget(scroll)

    def refresh(self) -> None:
        self._list.clear_widgets()
        notes = self.services.notes.list_trashed()
        if not notes:
            self._list.add_widget(styled_label("Trash is empty.", self.theme, 15, secondary=True,
                                               size_hint_y=None, height=dp(100)))
            return
        for note in notes:
            preview = " ".join((note.get("content") or "").split())[:120]
            self._list.add_widget(NoteCard(
                on_open=self._show_actions, title=escape_markup(note["title"]),
                preview=preview or "(empty note)", meta=f"Deleted {(note.get('deleted_at') or '')[:10]}",
                note_id=note["id"], text_color=hex_to_rgba(self.theme.text_primary),
                subtext_color=hex_to_rgba(self.theme.text_secondary), bg_color=hex_to_rgba(self.theme.surface),
                font_px=dp(self.services.font_size),
                font_name=font_for_language(note.get("language"))))

    def _show_actions(self, note_id: int) -> None:
        choice_popup("Trashed note", self.theme, [
            ("Restore", lambda: self._restore(note_id)),
            ("Delete forever", lambda: self._delete(note_id)),
        ])

    def _restore(self, note_id: int) -> None:
        self.services.notes.restore(note_id)
        self.toast("Restored")
        self.refresh()

    def _delete(self, note_id: int) -> None:
        self.services.notes.delete_permanently(note_id)
        self.refresh()

    def _confirm_empty(self) -> None:
        if not self.services.notes.list_trashed():
            return
        choice_popup("Empty trash? This cannot be undone.", self.theme, [
            ("Delete everything permanently", self._empty),
            ("Cancel", lambda: None),
        ])

    def _empty(self) -> None:
        self.services.notes.empty_trash()
        self.refresh()
