from __future__ import annotations

import os
from typing import Any, Optional

from .image_exporter import render_mind_map_image
from .pdf_exporter import export_note_pdf
from .txt_exporter import export_note_txt

SUPPORTED_FORMATS = {"pdf", "txt", "png", "jpeg"}


class ExportManager:
    """Single entry point for note and mind-map export."""

    def __init__(self, export_dir: str):
        self.export_dir = export_dir
        os.makedirs(export_dir, exist_ok=True)

    def _target(self, title: str, ext: str) -> str:
        safe = "".join(c for c in title if c.isalnum() or c in " _-").strip() or "note"
        return os.path.join(self.export_dir, f"{safe}.{ext}")

    def export_note(self, fmt: str, note: dict[str, Any], paragraphs: list[dict[str, Any]], tags: list[str],
                    mind_map_nodes: Optional[list[dict[str, Any]]] = None,
                    mind_map_connections: Optional[list[dict[str, Any]]] = None,
                    dark_map: bool = False) -> str:
        fmt = fmt.lower()
        if fmt == "jpg":
            fmt = "jpeg"
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported export format: {fmt}")
        title = note.get("title", "note")
        bg = "#121212" if dark_map else "#FFFFFF"

        if fmt == "txt":
            return export_note_txt(note, paragraphs, tags, self._target(title, "txt"))

        if fmt == "pdf":
            tmp_image = None
            if mind_map_nodes:
                tmp_image = self._target(f"{title}_mindmap_tmp", "png")
                render_mind_map_image(mind_map_nodes, mind_map_connections or [], tmp_image)
            try:
                return export_note_pdf(note, paragraphs, tags, self._target(title, "pdf"), tmp_image)
            finally:
                if tmp_image and os.path.isfile(tmp_image):
                    os.remove(tmp_image)

        if not mind_map_nodes:
            raise ValueError("No mind map data available for this note yet.")
        image_format = "JPEG" if fmt == "jpeg" else "PNG"
        return render_mind_map_image(mind_map_nodes, mind_map_connections or [],
                                     self._target(f"{title}_mindmap", "jpg" if fmt == "jpeg" else "png"),
                                     image_format=image_format, background_color=bg,
                                     edge_color="#666666" if dark_map else "#B0B0B0")
