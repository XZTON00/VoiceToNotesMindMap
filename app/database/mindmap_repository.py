from __future__ import annotations

from typing import Any, Optional

from .db_manager import BaseRepository


class MindMapRepository(BaseRepository):
    def add_node(self, note_id: int, label: str, node_type: str = "subtopic",
                 parent_id: Optional[int] = None, pos_x: float = 0.0, pos_y: float = 0.0,
                 color: str = "#6C63FF") -> int:
        cur = self.db.execute(
            "INSERT INTO mindmap_nodes (note_id, label, node_type, parent_id, pos_x, pos_y, color) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (note_id, label, node_type, parent_id, pos_x, pos_y, color))
        return cur.lastrowid

    def update_position(self, node_id: int, pos_x: float, pos_y: float) -> None:
        self.db.execute("UPDATE mindmap_nodes SET pos_x = ?, pos_y = ? WHERE id = ?", (pos_x, pos_y, node_id))

    def set_collapsed(self, node_id: int, collapsed: bool) -> None:
        self.db.execute("UPDATE mindmap_nodes SET collapsed = ? WHERE id = ?", (1 if collapsed else 0, node_id))

    def rename_node(self, node_id: int, label: str) -> None:
        self.db.execute("UPDATE mindmap_nodes SET label = ? WHERE id = ?", (label, node_id))

    def set_color(self, node_id: int, color: str) -> None:
        self.db.execute("UPDATE mindmap_nodes SET color = ? WHERE id = ?", (color, node_id))

    def delete_node(self, node_id: int) -> None:
        self.db.execute("DELETE FROM mindmap_nodes WHERE id = ?", (node_id,))

    def list_nodes(self, note_id: int) -> list[dict[str, Any]]:
        return self._rows_to_dicts(self.db.query("SELECT * FROM mindmap_nodes WHERE note_id = ?", (note_id,)))

    def clear_nodes(self, note_id: int) -> None:
        self.db.execute("DELETE FROM mindmap_nodes WHERE note_id = ?", (note_id,))

    def add_connection(self, note_id: int, source_node_id: int, target_node_id: int,
                       relationship_label: str = "") -> int:
        cur = self.db.execute(
            "INSERT INTO mindmap_connections (note_id, source_node_id, target_node_id, relationship_label) "
            "VALUES (?, ?, ?, ?)", (note_id, source_node_id, target_node_id, relationship_label))
        return cur.lastrowid

    def list_connections(self, note_id: int) -> list[dict[str, Any]]:
        return self._rows_to_dicts(self.db.query("SELECT * FROM mindmap_connections WHERE note_id = ?", (note_id,)))

    def clear_connections(self, note_id: int) -> None:
        self.db.execute("DELETE FROM mindmap_connections WHERE note_id = ?", (note_id,))

    def replace_full_map(self, note_id: int, nodes: list[dict[str, Any]],
                         connections: list[tuple[int, int, str]]) -> dict[int, int]:
        """Replace the whole map. Returns temp_id -> real database id."""
        self.clear_connections(note_id)
        self.clear_nodes(note_id)

        temp_to_real: dict[int, int] = {}
        for node in nodes:
            real_id = self.add_node(
                note_id=note_id, label=node["label"], node_type=node.get("node_type", "subtopic"),
                parent_id=temp_to_real.get(node.get("parent_temp_id")),
                pos_x=node.get("pos_x", 0.0), pos_y=node.get("pos_y", 0.0),
                color=node.get("color", "#6C63FF"))
            temp_to_real[node["temp_id"]] = real_id

        for source_temp, target_temp, label in connections:
            if source_temp in temp_to_real and target_temp in temp_to_real:
                self.add_connection(note_id, temp_to_real[source_temp], temp_to_real[target_temp], label)
        return temp_to_real
