from __future__ import annotations

import os
import shutil
import zipfile
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class LanguageModel:
    code: str
    display_name: str
    folder_name: str
    supported: bool = True
    note: str = ""


# Urdu has no official offline Vosk model, so it is registered as unsupported;
# the UI shows it disabled with `note` instead of failing silently.
SUPPORTED_LANGUAGES: dict[str, LanguageModel] = {
    "en-us": LanguageModel("en-us", "English (US)", "vosk-model-small-en-us-0.15"),
    "hi": LanguageModel("hi", "Hindi", "vosk-model-small-hi-0.22"),
    "ur": LanguageModel(
        "ur", "Urdu", "vosk-model-ur", supported=False,
        note="No reliable offline Urdu model is currently available."),
}


class ModelManager:
    """Resolves and unpacks bundled offline Vosk models into app storage."""

    def __init__(self, bundled_models_dir: str, app_storage_dir: str):
        self.bundled_models_dir = bundled_models_dir
        self.app_storage_dir = app_storage_dir
        os.makedirs(self.app_storage_dir, exist_ok=True)

    def get_language(self, code: str) -> Optional[LanguageModel]:
        return SUPPORTED_LANGUAGES.get(code)

    def list_languages(self) -> list[LanguageModel]:
        return list(SUPPORTED_LANGUAGES.values())

    def model_install_path(self, code: str) -> Optional[str]:
        lang = self.get_language(code)
        return os.path.join(self.app_storage_dir, lang.folder_name) if lang else None

    def is_installed(self, code: str) -> bool:
        path = self.model_install_path(code)
        return path is not None and os.path.isdir(path) and bool(os.listdir(path))

    def is_available(self, code: str) -> bool:
        """Installed, or bundled and ready to unpack."""
        lang = self.get_language(code)
        if lang is None or not lang.supported:
            return False
        return self.is_installed(code) or os.path.isfile(
            os.path.join(self.bundled_models_dir, f"{lang.folder_name}.zip"))

    def ensure_model(self, code: str) -> str:
        lang = self.get_language(code)
        if lang is None:
            raise ValueError(f"Unknown language code: {code}")
        if not lang.supported:
            raise ValueError(lang.note or f"{lang.display_name} is not supported offline.")

        install_path = self.model_install_path(code)
        if self.is_installed(code):
            return install_path

        archive_path = os.path.join(self.bundled_models_dir, f"{lang.folder_name}.zip")
        if not os.path.isfile(archive_path):
            raise FileNotFoundError(
                f"Model archive not found: {archive_path}. Place the zip in /models before building.")
        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(self.app_storage_dir)
        return install_path

    def remove_model(self, code: str) -> None:
        path = self.model_install_path(code)
        if path and os.path.isdir(path):
            shutil.rmtree(path)
