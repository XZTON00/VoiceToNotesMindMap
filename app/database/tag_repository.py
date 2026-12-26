from __future__ import annotations

from typing import Any

from .db_manager import BaseRepository


class TagRepository(BaseRepository):
    def get_or_create(self, name: str) -> int:
        row = self.db.query_one("SELECT id FROM tags WHERE name = ?", (name,))
        if row is not None:
            return row["id"]
        return self.db.execute("INSERT INTO tags (name) VALUES (?)", (name,)).lastrowid

    def attach_to_note(self, note_id: int, tag_name: str) -> None:
        tag_id = self.get_or_create(tag_name)
        self.db.execute("INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)", (note_id, tag_id))

    def detach_from_note(self, note_id: int, tag_name: str) -> None:
        self.db.execute(
            "DELETE FROM note_tags WHERE note_id = ? AND tag_id = (SELECT id FROM tags WHERE name = ?)",
            (note_id, tag_name))

    def list_for_note(self, note_id: int) -> list[str]:
        rows = self.db.query(
            "SELECT t.name FROM tags t JOIN note_tags nt ON nt.tag_id = t.id "
            "WHERE nt.note_id = ? ORDER BY t.name", (note_id,))
        return [row["name"] for row in rows]

    def list_all(self) -> list[dict[str, Any]]:
        return self._rows_to_dicts(self.db.query("SELECT * FROM tags ORDER BY name"))

    def notes_with_tag(self, tag_name: str) -> list[int]:
        rows = self.db.query(
            "SELECT nt.note_id FROM note_tags nt JOIN tags t ON t.id = nt.tag_id WHERE t.name = ?", (tag_name,))
        return [row["note_id"] for row in rows]
