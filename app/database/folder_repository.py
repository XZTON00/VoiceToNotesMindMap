from __future__ import annotations

from typing import Any, Optional

from .db_manager import BaseRepository, utc_now


class FolderRepository(BaseRepository):
    def create(self, name: str, parent_id: Optional[int] = None, color: str = "#6C63FF") -> int:
        now = utc_now()
        cur = self.db.execute(
            "INSERT INTO folders (name, parent_id, color, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (name, parent_id, color, now, now),
        )
        self.db.log_history("create", "folder", cur.lastrowid, name)
        return cur.lastrowid

    def rename(self, folder_id: int, new_name: str) -> None:
        self.db.execute("UPDATE folders SET name = ?, updated_at = ? WHERE id = ?", (new_name, utc_now(), folder_id))
        self.db.log_history("rename", "folder", folder_id, new_name)

    def move(self, folder_id: int, new_parent_id: Optional[int]) -> None:
        self.db.execute("UPDATE folders SET parent_id = ?, updated_at = ? WHERE id = ?",
                        (new_parent_id, utc_now(), folder_id))

    def trash(self, folder_id: int) -> None:
        self.db.execute("UPDATE folders SET is_trashed = 1, updated_at = ? WHERE id = ?", (utc_now(), folder_id))
        self.db.log_history("trash", "folder", folder_id)

    def restore(self, folder_id: int) -> None:
        self.db.execute("UPDATE folders SET is_trashed = 0, updated_at = ? WHERE id = ?", (utc_now(), folder_id))
        self.db.log_history("restore", "folder", folder_id)

    def delete_permanently(self, folder_id: int) -> None:
        self.db.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        self.db.log_history("delete", "folder", folder_id)

    def get(self, folder_id: int) -> Optional[dict[str, Any]]:
        return self._row_to_dict(self.db.query_one("SELECT * FROM folders WHERE id = ?", (folder_id,)))

    def list_children(self, parent_id: Optional[int] = None, include_trashed: bool = False) -> list[dict[str, Any]]:
        clauses = ["parent_id IS ?"]
        if not include_trashed:
            clauses.append("is_trashed = 0")
        query = f"SELECT * FROM folders WHERE {' AND '.join(clauses)} ORDER BY name ASC"
        return self._rows_to_dicts(self.db.query(query, (parent_id,)))

    def list_all(self, include_trashed: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM folders"
        if not include_trashed:
            query += " WHERE is_trashed = 0"
        query += " ORDER BY name ASC"
        return self._rows_to_dicts(self.db.query(query))
