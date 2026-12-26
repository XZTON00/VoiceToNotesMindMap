from __future__ import annotations

import os
from typing import Any


def export_note_txt(note: dict[str, Any], paragraphs: list[dict[str, Any]],
                    tags: list[str], output_path: str) -> str:
    title = note.get("title", "Untitled Note")
    lines = [title, "=" * len(title), ""]
    if note.get("created_at"):
        lines.append(f"Created: {note['created_at']}")
    if note.get("updated_at"):
        lines.append(f"Last edited: {note['updated_at']}")
    if tags:
        lines.append(f"Tags: {', '.join(tags)}")
    lines.append("")
    if paragraphs:
        for p in paragraphs:
            lines += [p["text"], ""]
    else:
        lines.append(note.get("content", ""))
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines).strip() + "\n")
    return output_path
