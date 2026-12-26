from __future__ import annotations

import os
from typing import Any

from PIL import Image, ImageDraw, ImageFont

FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", "fonts")
FONT_CANDIDATES = ["NotoSans-Regular.ttf", "DejaVuSans.ttf"]
SYSTEM_FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/system/fonts"]
NODE_WIDTH, NODE_HEIGHT, PADDING = 190, 64, 130


def _load_font(size: int):
    for directory in [FONTS_DIR] + SYSTEM_FONT_DIRS:
        for name in FONT_CANDIDATES + ["Roboto-Regular.ttf"]:
            path = os.path.join(directory, name)
            if os.path.isfile(path):
                return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)  # Pillow >= 10.1 scalable default
    except TypeError:
        return ImageFont.load_default()


def render_mind_map_image(nodes: list[dict[str, Any]], connections: list[dict[str, Any]],
                          output_path: str, image_format: str = "PNG",
                          canvas_size: tuple[int, int] = (1600, 1200),
                          background_color: str = "#FFFFFF", edge_color: str = "#B0B0B0") -> str:
    """Render stored nodes/connections to PNG or JPEG, fitted and centered on the canvas."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    canvas = Image.new("RGB", canvas_size, background_color)
    if not nodes:
        canvas.save(output_path, image_format)
        return output_path

    xs = [n["pos_x"] for n in nodes]
    ys = [n["pos_y"] for n in nodes]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    span_x, span_y = max(max_x - min_x, 1.0), max(max_y - min_y, 1.0)
    width, height = canvas_size
    scale = min((width - 2 * PADDING) / span_x, (height - 2 * PADDING) / span_y)
    off_x = (width - span_x * scale) / 2
    off_y = (height - span_y * scale) / 2

    def to_canvas(x: float, y: float) -> tuple[float, float]:
        return off_x + (x - min_x) * scale, off_y + (y - min_y) * scale

    draw = ImageDraw.Draw(canvas)
    pos = {n["id"]: to_canvas(n["pos_x"], n["pos_y"]) for n in nodes}
    for c in connections:
        a, b = pos.get(c["source_node_id"]), pos.get(c["target_node_id"])
        if a and b:
            draw.line([a, b], fill=edge_color, width=3)

    font = _load_font(22)
    for node in nodes:
        cx, cy = pos[node["id"]]
        w, h = (NODE_WIDTH * 1.25, NODE_HEIGHT * 1.2) if node.get("node_type") == "root" else (NODE_WIDTH, NODE_HEIGHT)
        draw.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=18,
                               fill=node.get("color", "#6C63FF"))
        label = node.get("label", "")
        box = draw.textbbox((0, 0), label, font=font)
        draw.text((cx - (box[2] - box[0]) / 2 - box[0], cy - (box[3] - box[1]) / 2 - box[1]),
                  label, font=font, fill="#FFFFFF")
    canvas.save(output_path, image_format)
    return output_path
