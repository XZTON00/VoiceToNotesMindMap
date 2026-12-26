from __future__ import annotations

from typing import Any, Optional

from .db_manager import BaseRepository, utc_now


class NoteRepository(BaseRepository):
    # ---------- Core note CRUD ----------

    def create(self, title: str = "Untitled Note", folder_id: Optional[int] = None,
               language: str = "en-us", content: str = "") -> int:
        now = utc_now()
        cur = self.db.execute(
            "INSERT INTO notes (folder_id, title, content, language, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (folder_id, title, content, language, now, now),
        )
        self.db.log_history("create", "note", cur.lastrowid, title)
        return cur.lastrowid

    def update_content(self, note_id: int, content: str, title: Optional[str] = None) -> None:
        if title is not None:
            self.db.execute("UPDATE notes SET content = ?, title = ?, updated_at = ? WHERE id = ?",
                            (content, title, utc_now(), note_id))
        else:
            self.db.execute("UPDATE notes SET content = ?, updated_at = ? WHERE id = ?",
                            (content, utc_now(), note_id))
        self.db.log_history("update", "note", note_id)

    def set_audio_path(self, note_id: int, audio_path: Optional[str]) -> None:
        self.db.execute("UPDATE notes SET audio_path = ? WHERE id = ?", (audio_path, note_id))

    def set_pinned(self, note_id: int, pinned: bool) -> None:
        self.db.execute("UPDATE notes SET is_pinned = ?, updated_at = ? WHERE id = ?",
                        (1 if pinned else 0, utc_now(), note_id))

    def set_favorite(self, note_id: int, favorite: bool) -> None:
        self.db.execute("UPDATE notes SET is_favorite = ?, updated_at = ? WHERE id = ?",
                        (1 if favorite else 0, utc_now(), note_id))

    def move_to_folder(self, note_id: int, folder_id: Optional[int]) -> None:
        self.db.execute("UPDATE notes SET folder_id = ?, updated_at = ? WHERE id = ?",
                        (folder_id, utc_now(), note_id))

    def trash(self, note_id: int) -> None:
        now = utc_now()
        self.db.execute("UPDATE notes SET is_trashed = 1, deleted_at = ?, updated_at = ? WHERE id = ?",
                        (now, now, note_id))
        self.db.log_history("trash", "note", note_id)

    def restore(self, note_id: int) -> None:
        self.db.execute("UPDATE notes SET is_trashed = 0, deleted_at = NULL, updated_at = ? WHERE id = ?",
                        (utc_now(), note_id))
        self.db.log_history("restore", "note", note_id)

    def delete_permanently(self, note_id: int) -> None:
        self.db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self.db.log_history("delete", "note", note_id)

    def empty_trash(self) -> None:
        self.db.execute("DELETE FROM notes WHERE is_trashed = 1")
        self.db.log_history("empty_trash", "note", None)

    def duplicate(self, note_id: int) -> Optional[int]:
        original = self.get(note_id)
        if original is None:
            return None
        new_id = self.create(title=f"{original['title']} (Copy)", folder_id=original["folder_id"],
                             language=original["language"], content=original["content"])
        for paragraph in self.list_paragraphs(note_id):
            self.add_paragraph(new_id, paragraph["order_index"], paragraph["text"])
        return new_id

    def get(self, note_id: int) -> Optional[dict[str, Any]]:
        return self._row_to_dict(self.db.query_one("SELECT * FROM notes WHERE id = ?", (note_id,)))

    def list_all(self, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM notes WHERE is_trashed = 0 "
            "ORDER BY is_pinned DESC, updated_at DESC LIMIT ? OFFSET ?", (limit, offset))
        return self._rows_to_dicts(rows)

    def count_all(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS c FROM notes WHERE is_trashed = 0")
        return int(row["c"]) if row else 0

    def list_by_folder(self, folder_id: Optional[int], include_trashed: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM notes WHERE folder_id IS ?"
        if not include_trashed:
            query += " AND is_trashed = 0"
        query += " ORDER BY is_pinned DESC, updated_at DESC"
        return self._rows_to_dicts(self.db.query(query, (folder_id,)))

    def list_favorites(self) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM notes WHERE is_favorite = 1 AND is_trashed = 0 ORDER BY updated_at DESC")
        return self._rows_to_dicts(rows)

    def list_trashed(self) -> list[dict[str, Any]]:
        return self._rows_to_dicts(self.db.query("SELECT * FROM notes WHERE is_trashed = 1 ORDER BY deleted_at DESC"))

    # ---------- Search ----------

    def search(self, keyword: str, folder_id: Optional[int] = None) -> list[dict[str, Any]]:
        like = f"%{keyword}%"
        query = (
            "SELECT DISTINCT n.* FROM notes n "
            "LEFT JOIN keywords k ON k.note_id = n.id "
            "LEFT JOIN note_tags nt ON nt.note_id = n.id "
            "LEFT JOIN tags t ON t.id = nt.tag_id "
            "LEFT JOIN folders f ON f.id = n.folder_id "
            "WHERE n.is_trashed = 0 AND ("
            "n.title LIKE ? OR n.content LIKE ? OR k.word LIKE ? OR t.name LIKE ? OR f.name LIKE ?)"
        )
        params: list[Any] = [like, like, like, like, like]
        if folder_id is not None:
            query += " AND n.folder_id = ?"
            params.append(folder_id)
        query += " ORDER BY n.updated_at DESC"
        return self._rows_to_dicts(self.db.query(query, tuple(params)))

    def search_by_date_range(self, start_iso: str, end_iso: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM notes WHERE is_trashed = 0 AND created_at BETWEEN ? AND ? ORDER BY created_at DESC",
            (start_iso, end_iso))
        return self._rows_to_dicts(rows)

    # ---------- Paragraphs ----------

    def add_paragraph(self, note_id: int, order_index: int, text: str) -> int:
        cur = self.db.execute(
            "INSERT INTO paragraphs (note_id, order_index, text, created_at) VALUES (?, ?, ?, ?)",
            (note_id, order_index, text, utc_now()))
        return cur.lastrowid

    def list_paragraphs(self, note_id: int) -> list[dict[str, Any]]:
        return self._rows_to_dicts(self.db.query(
            "SELECT * FROM paragraphs WHERE note_id = ? ORDER BY order_index ASC", (note_id,)))

    def replace_paragraphs(self, note_id: int, paragraph_texts: list[str]) -> None:
        self.db.execute("DELETE FROM paragraphs WHERE note_id = ?", (note_id,))
        for index, text in enumerate(paragraph_texts):
            self.add_paragraph(note_id, index, text)

    # ---------- Keywords ----------

    def replace_keywords(self, note_id: int, keywords: list[tuple[str, float]]) -> None:
        self.db.execute("DELETE FROM keywords WHERE note_id = ?", (note_id,))
        for word, weight in keywords:
            self.db.execute("INSERT INTO keywords (note_id, word, weight) VALUES (?, ?, ?)",
                            (note_id, word, weight))

    def list_keywords(self, note_id: int) -> list[dict[str, Any]]:
        return self._rows_to_dicts(self.db.query(
            "SELECT * FROM keywords WHERE note_id = ? ORDER BY weight DESC", (note_id,)))
