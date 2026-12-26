from __future__ import annotations

from dataclasses import dataclass

from app.database import (
    DatabaseManager,
    FolderRepository,
    MindMapRepository,
    NoteRepository,
    SettingsRepository,
    TagRepository,
)
from app.export import ExportManager
from app.settings import BackupManager, Theme, get_theme
from app.speech import ModelManager
from app.utils import paths


@dataclass
class AppServices:
    """Single dependency container passed to every screen.

    Screens depend on this object rather than constructing repositories
    themselves, which keeps UI code decoupled from storage details and makes
    future features (flashcards, tasks, calendar...) a matter of adding a
    repository here and a screen elsewhere.
    """

    db: DatabaseManager
    folders: FolderRepository
    notes: NoteRepository
    tags: TagRepository
    mindmaps: MindMapRepository
    settings: SettingsRepository
    models: ModelManager
    exporter: ExportManager
    backups: BackupManager

    @classmethod
    def create(cls) -> "AppServices":
        db = DatabaseManager(paths.database_path())
        settings = SettingsRepository(db)
        settings.ensure_defaults()
        return cls(
            db=db,
            folders=FolderRepository(db),
            notes=NoteRepository(db),
            tags=TagRepository(db),
            mindmaps=MindMapRepository(db),
            settings=settings,
            models=ModelManager(paths.bundled_models_dir(), paths.installed_models_dir()),
            exporter=ExportManager(paths.exports_dir(settings.get("storage_location", "internal"))),
            backups=BackupManager(paths.database_path(), paths.backups_dir()),
        )

    @property
    def theme(self) -> Theme:
        return get_theme(self.settings.get("theme", "dark"))

    @property
    def font_size(self) -> int:
        try:
            return int(self.settings.get("font_size", 16))
        except (TypeError, ValueError):
            return 16
