from __future__ import annotations

import os
import shutil
import zipfile
from datetime import datetime, timezone


class BackupManager:
    """Local zip backups of the notes database (never leaves the device unless the user moves it)."""

    def __init__(self, db_path: str, backups_dir: str):
        self.db_path = db_path
        self.backups_dir = backups_dir
        os.makedirs(backups_dir, exist_ok=True)

    def create_backup(self) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = os.path.join(self.backups_dir, f"voicenotes_backup_{stamp}.zip")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(self.db_path, arcname="notes.db")
        return path

    def list_backups(self) -> list[dict]:
        out = []
        for name in sorted(os.listdir(self.backups_dir), reverse=True):
            if name.endswith(".zip"):
                full = os.path.join(self.backups_dir, name)
                out.append({"name": name, "path": full, "size_bytes": os.path.getsize(full)})
        return out

    def restore_backup(self, backup_path: str) -> None:
        """Caller must close DB connections first and reopen afterwards."""
        if not os.path.isfile(backup_path):
            raise FileNotFoundError(backup_path)
        if os.path.isfile(self.db_path):
            shutil.copy2(self.db_path, f"{self.db_path}.before_restore")
        with zipfile.ZipFile(backup_path, "r") as zf, zf.open("notes.db") as src, open(self.db_path, "wb") as dst:
            shutil.copyfileobj(src, dst)

    def delete_backup(self, backup_path: str) -> None:
        if os.path.isfile(backup_path):
            os.remove(backup_path)
