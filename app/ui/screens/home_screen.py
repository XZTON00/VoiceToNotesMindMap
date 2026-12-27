from __future__ import annotations

from typing import Any, Optional

from kivy.graphics import Color, Ellipse
from kivy.metrics import dp
from kivy.utils import escape_markup
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.scrollview import ScrollView

from app.settings import hex_to_rgba
from app.utils.fonts import font_for_language
from app.ui.screens.base_screen import BaseScreen
from app.ui.screens.editor_screen import NEW_NOTE
from app.ui.widgets.common import NoteCard, RoundedButton
from app.ui.widgets.helpers import (IconButton, choice_popup, icon_path, make_topbar, paint_background,
                                    prompt_text, styled_label)

FILTER_ALL = ("all", None)
FILTER_FAVORITES = ("favorites", None)


class _Fab(ButtonBehavior, FloatLayout):
    """Circular floating action button."""

    def __init__(self, icon: str, color, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(64), dp(64)), **kwargs)
        with self.canvas.before:
            self._color = Color(*color)
            self._circle = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)
        self.add_widget(Image(source=icon_path(icon), size_hint=(None, None), size=(dp(30), dp(30)),
                              pos_hint={"center_x": 0.5, "center_y": 0.5}))

    def _sync(self, *_a):
        self._circle.pos, self._circle.size = self.pos, self.size

    def set_color(self, color) -> None:
        self._color.rgba = color


class HomeScreen(BaseScreen):
    MAX_ROWS = 200  # keeps the widget tree small on low-end phones

    def __init__(self, services, **kwargs):
        super().__init__(services, **kwargs)
        self._filter: tuple[str, Optional[int]] = FILTER_ALL
        self._root: Optional[FloatLayout] = None
        self._chips_row: Optional[BoxLayout] = None
        self._list: Optional[GridLayout] = None
        self._topbar: Optional[BoxLayout] = None
        self._content: Optional[BoxLayout] = None
        self._fab: Optional[_Fab] = None

    # ------------------------------------------------------------------ build

    def build_ui(self) -> None:
        self._root = FloatLayout()
        self._content = BoxLayout(orientation="vertical", size_hint=(1, 1))
        self._root.add_widget(self._content)
        self.add_widget(self._root)

        self._chips_scroll = ScrollView(size_hint_y=None, height=dp(52), do_scroll_y=False, bar_width=0)
        self._chips_row = BoxLayout(size_hint=(None, 1), spacing=dp(8), padding=(dp(12), dp(8)))
        self._chips_row.bind(minimum_width=self._chips_row.setter("width"))
        self._chips_scroll.add_widget(self._chips_row)

        self._notes_scroll = ScrollView(bar_width=dp(3))
        self._list = GridLayout(cols=1, size_hint_y=None, spacing=dp(10), padding=(dp(12), dp(6), dp(12), dp(96)))
        self._list.bind(minimum_height=self._list.setter("height"))
        self._notes_scroll.add_widget(self._list)

        self._fab = _Fab("mic", hex_to_rgba(self.theme.primary))
        self._fab.pos_hint = {"right": 0.95, "y": 0.03}
        self._fab.bind(on_release=lambda *_: self.go("recording", note_id=None))
        self._root.add_widget(self._fab)

    def _rebuild_topbar(self) -> None:
        if self._topbar is not None:
            self._content.remove_widget(self._topbar)
        tint = hex_to_rgba(self.theme.text_primary)
        self._topbar = make_topbar(
            "Voice Notes", self.theme,
            right=[
                IconButton("note", tint, 40, on_tap=lambda: self.go("editor", note_id=NEW_NOTE)),
                IconButton("search", tint, 40, on_tap=lambda: self.go("search")),
                IconButton("trash", tint, 40, on_tap=lambda: self.go("trash")),
                IconButton("settings", tint, 40, on_tap=lambda: self.go("settings")),
            ],
        )
        self._content.clear_widgets()
        self._content.add_widget(self._topbar)
        self._content.add_widget(self._chips_scroll)
        self._content.add_widget(self._notes_scroll)

    # ---------------------------------------------------------------- refresh

    def apply_theme(self) -> None:
        super().apply_theme()
        self._rebuild_topbar()
        if self._fab is not None:
            self._fab.set_color(hex_to_rgba(self.theme.primary))

    def refresh(self) -> None:
        self._refresh_chips()
        self._refresh_notes()

    def _refresh_chips(self) -> None:
        self._chips_row.clear_widgets()
        chips: list[tuple[str, tuple[str, Optional[int]]]] = [
            ("All", FILTER_ALL), ("Favorites", FILTER_FAVORITES)]
        for folder in self.services.folders.list_all():
            chips.append((folder["name"], ("folder", folder["id"])))

        for label, flt in chips:
            selected = flt == self._filter
            bg = self.theme.primary if selected else self.theme.surface_alt
            chip = RoundedButton(text=label, bg_color=hex_to_rgba(bg), height=dp(36), size_hint_x=None,
                                 width=dp(24 + 9 * len(label)), font_px=dp(14), corner_radius=dp(18))
            chip.bind(on_release=lambda _w, f=flt: self._set_filter(f))
            self._chips_row.add_widget(chip)

        add = RoundedButton(text="+ Folder", bg_color=hex_to_rgba(self.theme.surface), height=dp(36),
                            size_hint_x=None, width=dp(96), font_px=dp(14), corner_radius=dp(18))
        add.bind(on_release=lambda *_: prompt_text("New folder", self.theme, self._create_folder,
                                                    hint="Folder name"))
        self._chips_row.add_widget(add)

    def _set_filter(self, flt: tuple[str, Optional[int]]) -> None:
        self._filter = flt
        self.refresh()

    def _create_folder(self, name: str) -> None:
        self.services.folders.create(name)
        self.refresh()

    def _load_notes(self) -> list[dict[str, Any]]:
        kind, folder_id = self._filter
        if kind == "favorites":
            return self.services.notes.list_favorites()[: self.MAX_ROWS]
        if kind == "folder":
            return self.services.notes.list_by_folder(folder_id)[: self.MAX_ROWS]
        return self.services.notes.list_all(limit=self.MAX_ROWS)

    def _refresh_notes(self) -> None:
        self._list.clear_widgets()
        notes = self._load_notes()
        if not notes:
            self._list.add_widget(styled_label(
                "No notes yet.\nTap the microphone to record your first voice note.",
                self.theme, 15, secondary=True, halign="center", size_hint_y=None, height=dp(120)))
            return

        folder_names = {f["id"]: f["name"] for f in self.services.folders.list_all()}
        for note in notes:
            self._list.add_widget(self._make_card(note, folder_names))

    def _make_card(self, note: dict[str, Any], folder_names: dict[int, str]) -> NoteCard:
        preview = " ".join((note.get("content") or "").split())[:140]
        meta_parts = [note["updated_at"][:10]]
        if note["is_pinned"]:
            meta_parts.append("Pinned")
        if note["is_favorite"]:
            meta_parts.append("Favorite")
        if note.get("folder_id") in folder_names:
            meta_parts.append(folder_names[note["folder_id"]])
        tag_names = self.services.tags.list_for_note(note["id"])
        if tag_names:
            meta_parts.append("#" + " #".join(tag_names[:3]))

        card = NoteCard(
            on_open=lambda nid: self.go("editor", note_id=nid),
            on_long_press=self._show_note_menu,
            title=escape_markup(note["title"]), preview=preview or "(empty note)", meta="  •  ".join(meta_parts),
            note_id=note["id"], pinned=bool(note["is_pinned"]), favorite=bool(note["is_favorite"]),
            text_color=hex_to_rgba(self.theme.text_primary),
            subtext_color=hex_to_rgba(self.theme.text_secondary),
            bg_color=hex_to_rgba(self.theme.surface), font_px=dp(self.services.font_size),
            font_name=font_for_language(note.get("language")),
        )
        return card

    # ----------------------------------------------------------- context menu

    def _show_note_menu(self, note_id: int) -> None:
        note = self.services.notes.get(note_id)
        if note is None:
            return
        choice_popup(note["title"], self.theme, [
            ("Unpin" if note["is_pinned"] else "Pin", lambda: self._toggle_pin(note)),
            ("Remove favorite" if note["is_favorite"] else "Add to favorites", lambda: self._toggle_fav(note)),
            ("Move to folder", lambda: self._pick_folder(note_id)),
            ("Duplicate", lambda: self._duplicate(note_id)),
            ("Move to trash", lambda: self._trash(note_id)),
        ])

    def _toggle_pin(self, note: dict[str, Any]) -> None:
        self.services.notes.set_pinned(note["id"], not note["is_pinned"])
        self.refresh()

    def _toggle_fav(self, note: dict[str, Any]) -> None:
        self.services.notes.set_favorite(note["id"], not note["is_favorite"])
        self.refresh()

    def _duplicate(self, note_id: int) -> None:
        self.services.notes.duplicate(note_id)
        self.toast("Note duplicated")
        self.refresh()

    def _trash(self, note_id: int) -> None:
        self.services.notes.trash(note_id)
        self.toast("Moved to trash")
        self.refresh()

    def _pick_folder(self, note_id: int) -> None:
        options = [("No folder", lambda: self._move(note_id, None))]
        for folder in self.services.folders.list_all():
            options.append((folder["name"], lambda fid=folder["id"]: self._move(note_id, fid)))
        choice_popup("Move to folder", self.theme, options)

    def _move(self, note_id: int, folder_id: Optional[int]) -> None:
        self.services.notes.move_to_folder(note_id, folder_id)
        self.refresh()
