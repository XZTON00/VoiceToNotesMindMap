from __future__ import annotations

from datetime import datetime
from typing import Optional

from app.database import MindMapRepository, NoteRepository
from app.mindmap import build_mind_map, extract_keywords, split_paragraphs, to_repository_payload


def auto_title(text: str, max_words: int = 6) -> str:
    words = text.split()
    if not words:
        return f"Voice note {datetime.now().strftime('%b %d, %H:%M')}"
    title = " ".join(words[:max_words]).strip(" .,;:!?")
    return (title[:1].upper() + title[1:]) + ("…" if len(words) > max_words else "")


class NoteService:
    """Business logic tying notes, keyword extraction and mind-map generation together."""

    def __init__(self, notes: NoteRepository, mindmaps: MindMapRepository):
        self.notes = notes
        self.mindmaps = mindmaps

    def save_text(self, note_id: int, text: str, title: Optional[str] = None) -> None:
        """Persist content plus derived paragraphs and keywords (cheap; safe for auto-save)."""
        note = self.notes.get(note_id)
        if note is None:
            return
        language = note.get("language", "en-us")
        self.notes.update_content(note_id, text, title)
        self.notes.replace_paragraphs(note_id, split_paragraphs(text))
        self.notes.replace_keywords(note_id, [(k.word, k.weight) for k in extract_keywords(text, language)])

    def regenerate_mind_map(self, note_id: int) -> int:
        """Rebuild the mind map from the current content. Returns node count."""
        note = self.notes.get(note_id)
        if note is None:
            return 0
        graph = build_mind_map(note["content"], language=note.get("language", "en-us"))
        nodes, connections = to_repository_payload(graph)
        self.mindmaps.replace_full_map(note_id, nodes, connections)
        return len(nodes)

    def save_and_map(self, note_id: int, text: str, title: Optional[str] = None) -> int:
        self.save_text(note_id, text, title)
        return self.regenerate_mind_map(note_id)
