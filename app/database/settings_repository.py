from __future__ import annotations

from typing import Any

from .db_manager import BaseRepository

DEFAULT_SETTINGS: dict[str, str] = {
    "theme": "dark",
    "font_size": "16",
    "language": "en-us",
    "auto_save": "1",
    "auto_save_interval_seconds": "10",
    "export_format": "pdf",
    "microphone_quality": "high",
    "storage_location": "internal",
}


class SettingsRepository(BaseRepository):
    def get(self, key: str, default: Any = None) -> Any:
        row = self.db.query_one("SELECT value FROM settings WHERE key = ?", (key,))
        if row is not None:
            return row["value"]
        return DEFAULT_SETTINGS.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.db.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))

    def get_bool(self, key: str, default: bool = False) -> bool:
        return str(self.get(key, "1" if default else "0")) in ("1", "true", "True")

    def get_all(self) -> dict[str, str]:
        merged = dict(DEFAULT_SETTINGS)
        merged.update({r["key"]: r["value"] for r in self.db.query("SELECT key, value FROM settings")})
        return merged

    def ensure_defaults(self) -> None:
        existing = {r["key"] for r in self.db.query("SELECT key FROM settings")}
        for key, value in DEFAULT_SETTINGS.items():
            if key not in existing:
                self.set(key, value)
