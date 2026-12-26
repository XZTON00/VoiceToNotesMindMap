from __future__ import annotations

from typing import Optional

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.logic import NoteService
from app.settings import hex_to_rgba
from app.ui.screens.base_screen import BaseScreen
from app.ui.widgets.helpers import IconButton, choice_popup, make_topbar, paint_background, prompt_text
from app.ui.widgets.mindmap_canvas import MindMapCanvas

# Color categories a user can assign to nodes.
CATEGORY_COLORS = [
    ("Violet", "#6C63FF"), ("Teal", "#4ECDC4"), ("Coral", "#FF6B6B"), ("Amber", "#F5A623"),
    ("Green", "#4CAF7D"), ("Blue", "#3D8BFD"), ("Pink", "#E56BB1"), ("Slate", "#6B7A8F"),
]


class MindMapScreen(BaseScreen):
    note_id: Optional[int] = None

    def __init__(self, services, **kwargs):
        super().__init__(services, **kwargs)
        self.note_service = NoteService(services.notes, services.mindmaps)
        self._current_id: Optional[int] = None
        self.canvas_widget: Optional[MindMapCanvas] = None

    def build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical")
        self.add_widget(self._root)

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))
        if self.note_id is not None:
            self._current_id = self.note_id
            self.note_id = None
        self._construct()
        # Fit after the first layout pass so width/height are real.
        Clock.schedule_once(lambda _dt: self._load(fit=True), 0.05)

    def _construct(self) -> None:
        theme = self.theme
        tint = hex_to_rgba(theme.text_primary)
        self._root.clear_widgets()
        note = self.services.notes.get(self._current_id) if self._current_id else None
        title = (note["title"] if note else "Mind map")[:26]

        self._root.add_widget(make_topbar(
            title, theme,
            left=[IconButton("back", tint, 40, on_tap=self.go_back)],
            right=[IconButton("restore", tint, 38, on_tap=self._regenerate),
                   IconButton("export", tint, 38, on_tap=self._pick_export)]))

        self.canvas_widget = MindMapCanvas(
            background_color=list(hex_to_rgba(theme.background)),
            edge_color=list(hex_to_rgba("#666666" if theme.name == "dark" else "#B0B0B0")))
        self.canvas_widget.on_node_moved = lambda nid, x, y: self.services.mindmaps.update_position(nid, x, y)
        self.canvas_widget.on_node_toggled = lambda nid, c: self.services.mindmaps.set_collapsed(nid, c)
        self._root.add_widget(self.canvas_widget)

        bar = BoxLayout(size_hint_y=None, height=dp(60), padding=(dp(10), dp(8)), spacing=dp(6))
        paint_background(bar, hex_to_rgba(theme.surface))
        for icon, action in (("plus", self.canvas_widget.zoom_in), ("minus", self.canvas_widget.zoom_out),
                             ("layout", self._auto_layout), ("expand", self.canvas_widget.expand_all),
                             ("collapse", self.canvas_widget.collapse_all), ("menu", self._node_menu)):
            bar.add_widget(IconButton(icon, tint, 40, on_tap=action))
        self._root.add_widget(bar)

    def _load(self, fit: bool = False) -> None:
        if self._current_id is None or self.canvas_widget is None:
            return
        self.canvas_widget.load_map(self.services.mindmaps.list_nodes(self._current_id),
                                    self.services.mindmaps.list_connections(self._current_id), fit=fit)
        if not self.canvas_widget.nodes:
            self.toast("No mind map yet. Add text to the note first.")

    # ---------------------------------------------------------------- actions

    def _regenerate(self) -> None:
        count = self.note_service.regenerate_mind_map(self._current_id)
        self._load(fit=True)
        self.toast(f"Regenerated ({count} nodes)")

    def _auto_layout(self) -> None:
        self.canvas_widget.auto_layout()
        self.toast("Auto layout applied")

    def _selected(self) -> Optional[dict]:
        node_id = self.canvas_widget.selected_id
        return self.canvas_widget.nodes.get(node_id) if node_id is not None else None

    def _node_menu(self) -> None:
        node = self._selected()
        if node is None:
            self.toast("Tap a node first")
            return
        choices = [("Rename", self._rename), ("Change color", self._pick_color), ("Add child node", self._add_child)]
        if node.get("node_type") != "root":
            choices.append(("Delete node", self._delete))
        choice_popup(node["label"][:30], self.theme, choices)

    def _rename(self) -> None:
        node = self._selected()
        if node is None:
            return

        def apply(text: str) -> None:
            self.services.mindmaps.rename_node(node["id"], text)
            self._load(fit=False)

        prompt_text("Rename node", self.theme, apply, initial=node["label"])

    def _pick_color(self) -> None:
        node = self._selected()
        if node is None:
            return

        def apply(color: str) -> None:
            self.services.mindmaps.set_color(node["id"], color)
            self.canvas_widget.set_node_color(node["id"], color)

        choice_popup("Node color", self.theme, [(name, lambda c=hexc: apply(c)) for name, hexc in CATEGORY_COLORS])

    def _add_child(self) -> None:
        parent = self._selected()
        if parent is None:
            return

        def apply(text: str) -> None:
            repo = self.services.mindmaps
            new_id = repo.add_node(self._current_id, text, node_type="subtopic", parent_id=parent["id"],
                                   pos_x=parent["pos_x"] + 170, pos_y=parent["pos_y"] + 90, color=parent["color"])
            repo.add_connection(self._current_id, parent["id"], new_id, "relates to")
            self._load(fit=False)

        prompt_text("New child node", self.theme, apply, hint="Label")

    def _delete(self) -> None:
        node = self._selected()
        if node is None:
            return
        self.services.mindmaps.delete_node(node["id"])  # children/connections cascade
        self._load(fit=False)

    # ----------------------------------------------------------------- export

    def _pick_export(self) -> None:
        choice_popup("Export mind map", self.theme,
                     [("PNG image", lambda: self._export("png")), ("JPEG image", lambda: self._export("jpeg")),
                      ("PDF with note", lambda: self._export("pdf"))])

    def _export(self, fmt: str) -> None:
        note = self.services.notes.get(self._current_id)
        try:
            path = self.services.exporter.export_note(
                fmt, note, self.services.notes.list_paragraphs(self._current_id),
                self.services.tags.list_for_note(self._current_id),
                self.services.mindmaps.list_nodes(self._current_id),
                self.services.mindmaps.list_connections(self._current_id),
                dark_map=self.theme.name == "dark")
            self.toast(f"Exported: {path}")
        except Exception as exc:
            self.toast(f"Export failed: {exc}"[:100])
