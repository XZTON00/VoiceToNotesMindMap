from __future__ import annotations

from typing import Optional

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from app.logic import NoteService
from app.settings import hex_to_rgba
from app.utils.fonts import font_for_language
from app.ui.screens.base_screen import BaseScreen
from app.ui.widgets.common import RoundedButton
from app.ui.widgets.helpers import IconButton, choice_popup, paint_background, prompt_text, styled_label

NEW_NOTE = -1  # pass as note_id to create a blank note; None means "resume the current one"

EXPORT_CHOICES = [("PDF document", "pdf"), ("Plain text (TXT)", "txt"),
                  ("Mind map image (PNG)", "png"), ("Mind map image (JPEG)", "jpeg")]


class EditorScreen(BaseScreen):
    note_id: Optional[int] = None

    def __init__(self, services, **kwargs):
        super().__init__(services, **kwargs)
        self.note_service = NoteService(services.notes, services.mindmaps)
        self._current_id: Optional[int] = None
        self._dirty = False
        self._loading = False
        self._autosave_event = None

    def build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical")
        self.add_widget(self._root)

    # ------------------------------------------------------------- lifecycle

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))

        if self.note_id == NEW_NOTE or (self.note_id is None and self._current_id is None):
            self._current_id = self.services.notes.create(
                title="Untitled Note", language=self.services.settings.get("language", "en-us"))
        elif self.note_id is not None:
            self._current_id = self.note_id
        self.note_id = None  # consumed; back-navigation resumes _current_id

        self._construct()
        self._load_note()
        self._start_autosave()

    def on_leave(self, *_args) -> None:
        self._stop_autosave()
        self._save(regenerate_map=False, silent=True)

    def _start_autosave(self) -> None:
        self._stop_autosave()
        if self.services.settings.get_bool("auto_save", True):
            interval = max(5, int(self.services.settings.get("auto_save_interval_seconds", 10)))
            self._autosave_event = Clock.schedule_interval(lambda _dt: self._save(False, True), interval)

    def _stop_autosave(self) -> None:
        if self._autosave_event is not None:
            self._autosave_event.cancel()
            self._autosave_event = None

    # ------------------------------------------------------------------ build

    def _construct(self) -> None:
        theme = self.theme
        tint = hex_to_rgba(theme.text_primary)
        self._root.clear_widgets()

        bar = BoxLayout(size_hint_y=None, height=dp(56), padding=(dp(8), dp(6)), spacing=dp(4))
        paint_background(bar, hex_to_rgba(theme.surface))
        bar.add_widget(IconButton("back", tint, 40, on_tap=self._on_back))
        self._title = TextInput(
            multiline=False, font_size=dp(18), background_color=(0, 0, 0, 0),
            foreground_color=hex_to_rgba(theme.text_primary), cursor_color=hex_to_rgba(theme.accent),
            hint_text="Title", hint_text_color=hex_to_rgba(theme.text_secondary), padding=(dp(8), dp(12)))
        self._title.bind(text=self._mark_dirty)
        bar.add_widget(self._title)
        bar.add_widget(IconButton("save", tint, 38, on_tap=lambda: self._save(True, False)))
        bar.add_widget(IconButton("mindmap", hex_to_rgba(theme.accent), 40, on_tap=self._open_mind_map))
        bar.add_widget(IconButton("menu", tint, 40, on_tap=self._show_menu))
        self._root.add_widget(bar)

        self._tags_scroll = ScrollView(size_hint_y=None, height=dp(48), do_scroll_y=False, bar_width=0)
        self._tags_row = BoxLayout(size_hint=(None, 1), spacing=dp(8), padding=(dp(12), dp(7)))
        self._tags_row.bind(minimum_width=self._tags_row.setter("width"))
        self._tags_scroll.add_widget(self._tags_row)
        self._root.add_widget(self._tags_scroll)

        self._text = TextInput(
            font_size=dp(self.services.font_size), background_color=hex_to_rgba(theme.surface),
            foreground_color=hex_to_rgba(theme.text_primary), cursor_color=hex_to_rgba(theme.accent),
            hint_text="Start typing, or record more with the menu.", hint_text_color=hex_to_rgba(theme.text_secondary),
            padding=(dp(14), dp(12)), multiline=True)
        self._text.bind(text=self._mark_dirty)
        holder = BoxLayout(padding=(dp(10), dp(4)))
        holder.add_widget(self._text)
        self._root.add_widget(holder)

        tools = BoxLayout(size_hint_y=None, height=dp(46), padding=(dp(12), dp(2)), spacing=dp(8))
        for icon, action in (("undo", self._text.do_undo), ("redo", self._text.do_redo),
                             ("copy", self._copy_all), ("select_all", self._select_all)):
            tools.add_widget(IconButton(icon, tint, 36, on_tap=action))
        tools.add_widget(BoxLayout())
        self._status = styled_label("", theme, 12, secondary=True, size_hint_x=None, width=dp(130))
        tools.add_widget(self._status)
        self._root.add_widget(tools)

    def _load_note(self) -> None:
        note = self.services.notes.get(self._current_id)
        if note is None:
            return
        font = font_for_language(note.get("language"))
        self._title.font_name = font
        self._text.font_name = font
        self._loading = True
        self._title.text = note["title"]
        self._text.text = note["content"]
        self._loading = False
        self._dirty = False
        self._refresh_tags()
        self._status.text = f"Edited {note['updated_at'][:16].replace('T', ' ')}"

    def _refresh_tags(self) -> None:
        self._tags_row.clear_widgets()
        for tag in self.services.tags.list_for_note(self._current_id):
            chip = RoundedButton(text=f"#{tag}  ×", bg_color=hex_to_rgba(self.theme.surface_alt), height=dp(34),
                                 size_hint_x=None, width=dp(44 + 9 * len(tag)), font_px=dp(13),
                                 corner_radius=dp(17))
            chip.bind(on_release=lambda _w, t=tag: self._remove_tag(t))
            self._tags_row.add_widget(chip)
        add = RoundedButton(text="+ Tag", bg_color=hex_to_rgba(self.theme.primary), height=dp(34),
                            size_hint_x=None, width=dp(78), font_px=dp(13), corner_radius=dp(17))
        add.bind(on_release=lambda *_: prompt_text("Add tag", self.theme, self._add_tag, hint="Tag name"))
        self._tags_row.add_widget(add)

    # ---------------------------------------------------------------- actions

    def _mark_dirty(self, *_args) -> None:
        if not self._loading:
            self._dirty = True

    def _save(self, regenerate_map: bool = False, silent: bool = False) -> None:
        if self._current_id is None or not hasattr(self, "_text"):
            return
        if not self._dirty and not regenerate_map:
            return
        title = self._title.text.strip() or "Untitled Note"
        if regenerate_map:
            self.note_service.save_and_map(self._current_id, self._text.text, title)
        else:
            self.note_service.save_text(self._current_id, self._text.text, title)
        self._dirty = False
        self._status.text = "Saved"
        if not silent:
            self.toast("Saved")

    def _discard_if_blank_new(self) -> None:
        note = self.services.notes.get(self._current_id) if self._current_id else None
        if note and not note["content"].strip() and note["title"] == "Untitled Note" and not note["audio_path"]:
            self.services.notes.delete_permanently(self._current_id)
            self._current_id = None

    def _on_back(self) -> None:
        self._save(regenerate_map=False, silent=True)
        self._discard_if_blank_new()
        self.go_back()

    def on_back_pressed(self) -> bool:
        self._on_back()
        return True

    def _copy_all(self) -> None:
        self._text.select_all()
        self._text.copy()
        self._text.cancel_selection()
        self.toast("Copied")

    def _select_all(self) -> None:
        self._text.focus = True
        self._text.select_all()

    def _add_tag(self, name: str) -> None:
        self.services.tags.attach_to_note(self._current_id, name.lstrip("#").strip().lower())
        self._refresh_tags()

    def _remove_tag(self, name: str) -> None:
        self.services.tags.detach_from_note(self._current_id, name)
        self._refresh_tags()

    def _open_mind_map(self) -> None:
        self._save(regenerate_map=False, silent=True)
        nodes = self.services.mindmaps.list_nodes(self._current_id)
        if not nodes and self._text.text.strip():
            self.note_service.regenerate_mind_map(self._current_id)
        self.go("mindmap", note_id=self._current_id)

    # ------------------------------------------------------------------- menu

    def _show_menu(self) -> None:
        note = self.services.notes.get(self._current_id)
        if note is None:
            return
        choice_popup("Note options", self.theme, [
            ("Record more", self._record_more),
            ("Regenerate mind map", self._regenerate),
            ("Remove favorite" if note["is_favorite"] else "Add to favorites",
             lambda: self.services.notes.set_favorite(self._current_id, not note["is_favorite"])),
            ("Unpin" if note["is_pinned"] else "Pin note",
             lambda: self.services.notes.set_pinned(self._current_id, not note["is_pinned"])),
            ("Move to folder", self._pick_folder),
            ("Export", self._pick_export),
            ("Duplicate", self._duplicate),
            ("Move to trash", self._trash),
        ])

    def _record_more(self) -> None:
        self._save(regenerate_map=False, silent=True)
        self.go("recording", note_id=self._current_id)

    def _regenerate(self) -> None:
        self._save(regenerate_map=True, silent=True)
        self.toast("Mind map regenerated")

    def _pick_folder(self) -> None:
        options = [("No folder", lambda: self.services.notes.move_to_folder(self._current_id, None))]
        for folder in self.services.folders.list_all():
            options.append((folder["name"], lambda fid=folder["id"]:
                            self.services.notes.move_to_folder(self._current_id, fid)))
        choice_popup("Move to folder", self.theme, options)

    def _duplicate(self) -> None:
        self._save(regenerate_map=False, silent=True)
        self.services.notes.duplicate(self._current_id)
        self.toast("Duplicated")

    def _trash(self) -> None:
        self._stop_autosave()
        self.services.notes.trash(self._current_id)
        self._current_id = None
        self.toast("Moved to trash")
        self.go_back()

    def _pick_export(self) -> None:
        default = self.services.settings.get("export_format", "pdf")
        ordered = sorted(EXPORT_CHOICES, key=lambda c: c[1] != default)
        choice_popup("Export as", self.theme,
                     [(label, lambda f=fmt: self._export(f)) for label, fmt in ordered])

    def _export(self, fmt: str) -> None:
        self._save(regenerate_map=False, silent=True)
        note = self.services.notes.get(self._current_id)
        nodes = self.services.mindmaps.list_nodes(self._current_id)
        if fmt in ("png", "jpeg") and not nodes:
            self.note_service.regenerate_mind_map(self._current_id)
            nodes = self.services.mindmaps.list_nodes(self._current_id)
        try:
            path = self.services.exporter.export_note(
                fmt, note, self.services.notes.list_paragraphs(self._current_id),
                self.services.tags.list_for_note(self._current_id), nodes,
                self.services.mindmaps.list_connections(self._current_id),
                dark_map=self.theme.name == "dark")
            self.toast(f"Exported: {path}")
        except Exception as exc:
            self.toast(f"Export failed: {exc}"[:100])
