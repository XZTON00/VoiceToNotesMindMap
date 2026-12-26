from __future__ import annotations

import math
from typing import Any, Callable, Optional

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Line, RoundedRectangle, Rectangle
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.widget import Widget

from app.settings import hex_to_rgba

NODE_W = 160.0
NODE_H = 56.0
ROOT_SCALE = 1.25
MIN_ZOOM = 0.25
MAX_ZOOM = 3.0
DOUBLE_TAP_SECONDS = 0.35
DRAG_THRESHOLD_PX = 6


class MindMapCanvas(Widget):
    """Touch-driven mind map view.

    World coordinates match the stored pos_x/pos_y (y grows downward, same as
    the PNG/JPEG exporter). Gestures:
      - drag on a node: move it
      - drag on empty space: pan
      - two-finger pinch or mouse wheel: zoom
      - double tap on a node: collapse / expand its subtree
    """

    zoom = NumericProperty(1.0)
    offset_x = NumericProperty(0.0)
    offset_y = NumericProperty(0.0)
    background_color = ListProperty([0.07, 0.07, 0.07, 1])
    edge_color = ListProperty([0.45, 0.45, 0.45, 1])
    text_color = ListProperty([1, 1, 1, 1])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.nodes: dict[int, dict[str, Any]] = {}
        self.connections: list[dict[str, Any]] = []
        self.on_node_moved: Optional[Callable[[int, float, float], None]] = None
        self.on_node_toggled: Optional[Callable[[int, bool], None]] = None
        self.on_node_selected: Optional[Callable[[Optional[int]], None]] = None

        self.selected_id: Optional[int] = None
        self._texture_cache: dict[tuple[str, int], Any] = {}
        self._active_touches: dict[Any, tuple[float, float]] = {}
        self._drag_node_id: Optional[int] = None
        self._moved_px = 0.0
        self._last_tap_time = 0.0
        self._last_tap_node: Optional[int] = None
        self._pinch_start_distance: Optional[float] = None
        self._pinch_start_zoom = 1.0
        self._redraw_event = None

        self.bind(
            pos=self._schedule_redraw,
            size=self._schedule_redraw,
            zoom=self._schedule_redraw,
            offset_x=self._schedule_redraw,
            offset_y=self._schedule_redraw,
            background_color=self._schedule_redraw,
        )

    # ------------------------------------------------------------------ data

    def load_map(self, nodes: list[dict[str, Any]], connections: list[dict[str, Any]],
                 fit: bool = True) -> None:
        keep_selection = self.selected_id if not fit else None
        self.nodes = {n["id"]: dict(n) for n in nodes}
        self.connections = list(connections)
        self.selected_id = keep_selection if keep_selection in self.nodes else None
        self._texture_cache.clear()
        if fit:
            self.fit_to_view()
        else:
            self._schedule_redraw()

    def fit_to_view(self) -> None:
        if not self.nodes or self.width <= 1 or self.height <= 1:
            self.zoom, self.offset_x, self.offset_y = 1.0, 0.0, 0.0
            self._schedule_redraw()
            return
        xs = [n["pos_x"] for n in self.nodes.values()]
        ys = [n["pos_y"] for n in self.nodes.values()]
        span_x = (max(xs) - min(xs)) + NODE_W * 2
        span_y = (max(ys) - min(ys)) + NODE_H * 4
        zoom = min(self.width / span_x, self.height / span_y)
        self.zoom = max(MIN_ZOOM, min(MAX_ZOOM, zoom))
        self.offset_x = -(max(xs) + min(xs)) / 2.0
        self.offset_y = -(max(ys) + min(ys)) / 2.0

    def auto_layout(self) -> None:
        """Re-run a deterministic radial layout from the tree structure and persist via callback."""
        children: dict[Optional[int], list[int]] = {}
        for node_id, node in self.nodes.items():
            children.setdefault(node.get("parent_id"), []).append(node_id)

        roots = children.get(None, [])
        if not roots:
            return

        def layout(node_id: int, depth: int, start_angle: float, end_angle: float) -> None:
            node = self.nodes[node_id]
            mid = (start_angle + end_angle) / 2.0
            radius = depth * 260.0
            node["pos_x"] = radius * math.cos(mid)
            node["pos_y"] = radius * math.sin(mid)
            kids = children.get(node_id, [])
            if not kids:
                return
            step = (end_angle - start_angle) / len(kids)
            for i, kid in enumerate(kids):
                layout(kid, depth + 1, start_angle + i * step, start_angle + (i + 1) * step)

        for root_id in roots:
            self.nodes[root_id]["pos_x"] = 0.0
            self.nodes[root_id]["pos_y"] = 0.0
            kids = children.get(root_id, [])
            if kids:
                step = (2 * math.pi) / len(kids)
                for i, kid in enumerate(kids):
                    layout(kid, 1, i * step, (i + 1) * step)

        if self.on_node_moved is not None:
            for node_id, node in self.nodes.items():
                self.on_node_moved(node_id, node["pos_x"], node["pos_y"])
        self.fit_to_view()

    # -------------------------------------------------------------- hierarchy

    def _hidden_ids(self) -> set[int]:
        hidden: set[int] = set()
        children: dict[Optional[int], list[int]] = {}
        for node_id, node in self.nodes.items():
            children.setdefault(node.get("parent_id"), []).append(node_id)

        def hide_subtree(node_id: int) -> None:
            for kid in children.get(node_id, []):
                hidden.add(kid)
                hide_subtree(kid)

        for node_id, node in self.nodes.items():
            if node.get("collapsed"):
                hide_subtree(node_id)
        return hidden

    # ------------------------------------------------------------ coordinates

    def _world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        sx = self.center_x + (wx + self.offset_x) * self.zoom
        sy = self.center_y - (wy + self.offset_y) * self.zoom
        return sx, sy

    def _screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        wx = (sx - self.center_x) / self.zoom - self.offset_x
        wy = -(sy - self.center_y) / self.zoom - self.offset_y
        return wx, wy

    def _node_size(self, node: dict[str, Any]) -> tuple[float, float]:
        factor = ROOT_SCALE if node.get("node_type") == "root" else 1.0
        return NODE_W * factor, NODE_H * factor

    def _hit_test(self, sx: float, sy: float) -> Optional[int]:
        hidden = self._hidden_ids()
        wx, wy = self._screen_to_world(sx, sy)
        for node_id in reversed(list(self.nodes.keys())):
            if node_id in hidden:
                continue
            node = self.nodes[node_id]
            w, h = self._node_size(node)
            if abs(wx - node["pos_x"]) <= w / 2 and abs(wy - node["pos_y"]) <= h / 2:
                return node_id
        return None

    # ---------------------------------------------------------------- drawing

    def _schedule_redraw(self, *_args) -> None:
        if self._redraw_event is None:
            self._redraw_event = Clock.schedule_once(self._redraw, 0)

    def _label_texture(self, text: str, font_px: int):
        key = (text, font_px)
        texture = self._texture_cache.get(key)
        if texture is None:
            label = CoreLabel(text=text, font_size=font_px, halign="center")
            label.refresh()
            texture = label.texture
            self._texture_cache[key] = texture
            if len(self._texture_cache) > 400:
                self._texture_cache.pop(next(iter(self._texture_cache)))
        return texture

    def _redraw(self, *_args) -> None:
        self._redraw_event = None
        self.canvas.clear()
        hidden = self._hidden_ids()

        with self.canvas:
            Color(*self.background_color)
            Rectangle(pos=self.pos, size=self.size)

            Color(*self.edge_color)
            for conn in self.connections:
                src = self.nodes.get(conn["source_node_id"])
                dst = self.nodes.get(conn["target_node_id"])
                if src is None or dst is None:
                    continue
                if src["id"] in hidden or dst["id"] in hidden:
                    continue
                x1, y1 = self._world_to_screen(src["pos_x"], src["pos_y"])
                x2, y2 = self._world_to_screen(dst["pos_x"], dst["pos_y"])
                Line(points=[x1, y1, x2, y2], width=max(1.0, 1.6 * self.zoom))

            font_px = max(8, int(15 * self.zoom))
            for node_id, node in self.nodes.items():
                if node_id in hidden:
                    continue
                w, h = self._node_size(node)
                cx, cy = self._world_to_screen(node["pos_x"], node["pos_y"])
                sw, sh = w * self.zoom, h * self.zoom

                if node_id == self.selected_id:
                    Color(1, 1, 1, 0.9)
                    RoundedRectangle(pos=(cx - sw / 2 - 3, cy - sh / 2 - 3),
                                     size=(sw + 6, sh + 6), radius=[14 * self.zoom])

                Color(*hex_to_rgba(node.get("color", "#6C63FF")))
                RoundedRectangle(pos=(cx - sw / 2, cy - sh / 2), size=(sw, sh),
                                 radius=[12 * self.zoom])

                texture = self._label_texture(self._fit_label(node.get("label", ""), 16), font_px)
                tw, th = texture.size
                Color(*self.text_color)
                Rectangle(texture=texture, pos=(cx - tw / 2, cy - th / 2), size=(tw, th))

                if node.get("collapsed"):
                    Color(1, 1, 1, 0.95)
                    r = 6 * self.zoom
                    RoundedRectangle(pos=(cx + sw / 2 - r * 2, cy - r), size=(r * 2, r * 2),
                                     radius=[r])

    @staticmethod
    def _fit_label(text: str, max_chars: int) -> str:
        return text if len(text) <= max_chars else text[: max_chars - 1] + "…"

    # ---------------------------------------------------------------- gestures

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)

        if getattr(touch, "button", None) == "scrollup":
            self._apply_zoom(1.1, touch.pos)
            return True
        if getattr(touch, "button", None) == "scrolldown":
            self._apply_zoom(1 / 1.1, touch.pos)
            return True

        touch.grab(self)
        self._active_touches[touch] = touch.pos

        if len(self._active_touches) == 2:
            self._drag_node_id = None
            self._pinch_start_distance = self._touch_distance()
            self._pinch_start_zoom = self.zoom
            return True

        self._moved_px = 0.0
        self._drag_node_id = self._hit_test(*touch.pos)
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self or touch not in self._active_touches:
            return super().on_touch_move(touch)

        prev = self._active_touches[touch]
        dx, dy = touch.pos[0] - prev[0], touch.pos[1] - prev[1]
        self._active_touches[touch] = touch.pos

        if len(self._active_touches) >= 2:
            distance = self._touch_distance()
            if self._pinch_start_distance and self._pinch_start_distance > 1:
                new_zoom = self._pinch_start_zoom * (distance / self._pinch_start_distance)
                self.zoom = max(MIN_ZOOM, min(MAX_ZOOM, new_zoom))
            return True

        self._moved_px += abs(dx) + abs(dy)

        if self._drag_node_id is not None:
            node = self.nodes[self._drag_node_id]
            node["pos_x"] += dx / self.zoom
            node["pos_y"] -= dy / self.zoom
            self._schedule_redraw()
        else:
            self.offset_x += dx / self.zoom
            self.offset_y -= dy / self.zoom
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)

        touch.ungrab(self)
        was_pinching = len(self._active_touches) >= 2
        self._active_touches.pop(touch, None)

        if was_pinching:
            self._pinch_start_distance = None
            return True

        if self._moved_px < DRAG_THRESHOLD_PX:
            self._handle_tap(touch)
        elif self._drag_node_id is not None and self.on_node_moved is not None:
            node = self.nodes[self._drag_node_id]
            self.on_node_moved(self._drag_node_id, node["pos_x"], node["pos_y"])

        self._drag_node_id = None
        return True

    def _handle_tap(self, touch) -> None:
        now = Clock.get_time()
        node_id = self._hit_test(*touch.pos)

        if node_id is not None and node_id == self._last_tap_node and \
                (now - self._last_tap_time) <= DOUBLE_TAP_SECONDS:
            node = self.nodes[node_id]
            node["collapsed"] = 0 if node.get("collapsed") else 1
            if self.on_node_toggled is not None:
                self.on_node_toggled(node_id, bool(node["collapsed"]))
            self._last_tap_node = None
        else:
            self._last_tap_node = node_id
            self._last_tap_time = now
            self.selected_id = node_id
            if self.on_node_selected is not None:
                self.on_node_selected(node_id)

        self._schedule_redraw()

    def _touch_distance(self) -> float:
        points = list(self._active_touches.values())
        if len(points) < 2:
            return 0.0
        (x1, y1), (x2, y2) = points[0], points[1]
        return math.hypot(x2 - x1, y2 - y1)

    def _apply_zoom(self, factor: float, anchor: tuple[float, float]) -> None:
        self.zoom = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom * factor))

    # ----------------------------------------------------------- public tools

    def zoom_in(self) -> None:
        self.zoom = min(MAX_ZOOM, self.zoom * 1.2)

    def zoom_out(self) -> None:
        self.zoom = max(MIN_ZOOM, self.zoom / 1.2)

    def expand_all(self) -> None:
        for node_id, node in self.nodes.items():
            if node.get("collapsed"):
                node["collapsed"] = 0
                if self.on_node_toggled is not None:
                    self.on_node_toggled(node_id, False)
        self._schedule_redraw()

    def collapse_all(self) -> None:
        for node_id, node in self.nodes.items():
            if node.get("node_type") != "root" and not node.get("collapsed"):
                has_children = any(n.get("parent_id") == node_id for n in self.nodes.values())
                if has_children:
                    node["collapsed"] = 1
                    if self.on_node_toggled is not None:
                        self.on_node_toggled(node_id, True)
        self._schedule_redraw()

    def set_node_color(self, node_id: int, color_hex: str) -> None:
        if node_id in self.nodes:
            self.nodes[node_id]["color"] = color_hex
            self._schedule_redraw()
