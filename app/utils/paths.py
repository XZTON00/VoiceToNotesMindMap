from __future__ import annotations

import os
import sys


def is_android() -> bool:
    return "ANDROID_ARGUMENT" in os.environ


def project_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def app_private_dir() -> str:
    """Root writable directory for private data.

    On Android this is app-private storage: no permission needed and wiped on
    uninstall, which suits a privacy-first offline app. On desktop (dev/testing)
    it is a hidden folder in the user's home.
    """
    if is_android():
        from android.storage import app_storage_path  # type: ignore
        return app_storage_path()
    base = os.path.join(os.path.expanduser("~"), ".voice_notes_mindmap")
    os.makedirs(base, exist_ok=True)
    return base


def _ensure(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def database_path() -> str:
    return os.path.join(app_private_dir(), "notes.db")


def audio_recordings_dir() -> str:
    return _ensure(os.path.join(app_private_dir(), "recordings"))


def exports_dir(location: str = "internal") -> str:
    """`internal` = app-private folder; `documents` = shared Documents folder
    (visible in file managers). Falls back to internal if it cannot be created."""
    internal = os.path.join(app_private_dir(), "exports")
    path = internal
    if location == "documents":
        if is_android():
            try:
                from android.storage import primary_external_storage_path  # type: ignore
                path = os.path.join(primary_external_storage_path(), "Documents", "VoiceNotesMindMap")
            except Exception:
                path = internal
        else:
            path = os.path.join(os.path.expanduser("~"), "Documents", "VoiceNotesMindMap")
    try:
        return _ensure(path)
    except OSError:
        return _ensure(internal)


def bundled_models_dir() -> str:
    """Folder holding the zipped Vosk models shipped inside the app package."""
    if is_android():
        return os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "models")
    return os.path.join(project_root(), "models")


def installed_models_dir() -> str:
    return _ensure(os.path.join(app_private_dir(), "models"))


def backups_dir() -> str:
    return _ensure(os.path.join(app_private_dir(), "backups"))


def assets_dir() -> str:
    return os.path.join(project_root(), "assets")
