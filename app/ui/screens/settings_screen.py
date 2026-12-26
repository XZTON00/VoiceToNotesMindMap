from __future__ import annotations

import os

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.switch import Switch

from app.settings import hex_to_rgba
from app.ui.screens.base_screen import BaseScreen
from app.ui.widgets.common import Card, RoundedButton
from app.ui.widgets.helpers import IconButton, choice_popup, make_topbar, paint_background, styled_label
from app.utils import paths

THEME_LABELS = {"Dark": "dark", "Light": "light"}
FONT_SIZES = ["14", "16", "18", "20", "24"]
QUALITY_LABELS = {"Low (16 kHz)": "low", "Standard": "standard", "High": "high"}
EXPORT_LABELS = {"PDF": "pdf", "TXT": "txt", "PNG": "png", "JPEG": "jpeg"}
STORAGE_LABELS = {"App private storage": "internal", "Documents folder": "documents"}
AUTOSAVE_LABELS = {"5 seconds": "5", "10 seconds": "10", "30 seconds": "30", "60 seconds": "60"}


def _reverse(mapping: dict[str, str], value: str, default: str) -> str:
    return next((k for k, v in mapping.items() if v == value), default)


class SettingsScreen(BaseScreen):
    def build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical")
        self.add_widget(self._root)

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))
        self._construct()

    # ----------------------------------------------------------------- layout

    def _construct(self) -> None:
        theme, cfg = self.theme, self.services.settings
        tint = hex_to_rgba(theme.text_primary)
        self._root.clear_widgets()
        self._root.add_widget(make_topbar("Settings", theme, left=[IconButton("back", tint, 40, on_tap=self.go_back)]))

        scroll = ScrollView(bar_width=dp(3))
        grid = GridLayout(cols=1, size_hint_y=None, spacing=dp(10), padding=dp(12))
        grid.bind(minimum_height=grid.setter("height"))
        scroll.add_widget(grid)
        self._root.add_widget(scroll)

        self._section(grid, "Appearance")
        self._choice_row(grid, "Theme", THEME_LABELS, cfg.get("theme"), "Dark", self._set_theme)
        self._choice_row(grid, "Font size", {s: s for s in FONT_SIZES}, cfg.get("font_size"), "16",
                         lambda v: cfg.set("font_size", v))

        self._section(grid, "Speech")
        languages = {l.display_name: l.code for l in self.services.models.list_languages() if l.supported}
        self._choice_row(grid, "Recognition language", languages, cfg.get("language"), "English (US)",
                         lambda v: cfg.set("language", v))
        self._choice_row(grid, "Microphone quality", QUALITY_LABELS, cfg.get("microphone_quality"), "Standard",
                         lambda v: cfg.set("microphone_quality", v))
        self._model_status(grid)

        self._section(grid, "Notes")
        self._switch_row(grid, "Auto save", cfg.get_bool("auto_save", True), lambda v: cfg.set("auto_save", "1" if v else "0"))
        self._choice_row(grid, "Auto save interval", AUTOSAVE_LABELS, cfg.get("auto_save_interval_seconds"),
                         "10 seconds", lambda v: cfg.set("auto_save_interval_seconds", v))

        self._section(grid, "Export & storage")
        self._choice_row(grid, "Default export format", EXPORT_LABELS, cfg.get("export_format"), "PDF",
                         lambda v: cfg.set("export_format", v))
        self._choice_row(grid, "Storage location", STORAGE_LABELS, cfg.get("storage_location"),
                         "App private storage", self._set_storage)
        self._info(grid, f"Exports are saved to:\n{self.services.exporter.export_dir}")

        self._section(grid, "Backup")
        self._button_row(grid, "Create backup now", self._backup_now)
        self._button_row(grid, "Restore from backup", self._pick_restore)

        self._section(grid, "Privacy")
        self._info(grid, "Everything stays on this device. This app has no internet permission, "
                         "no analytics, no telemetry and no cloud sync.")

    # ---------------------------------------------------------------- widgets

    def _section(self, grid: GridLayout, title: str) -> None:
        grid.add_widget(styled_label(title.upper(), self.theme, 12, secondary=True, bold=True, halign="left",
                                     size_hint_y=None, height=dp(30), text_size=(None, None)))
        grid.children[0].bind(size=lambda w, s: setattr(w, "text_size", (s[0], s[1])))

    def _row(self, grid: GridLayout, label: str, control, height: float = 58) -> None:
        card = Card(orientation="horizontal", size_hint_y=None, height=dp(height), bg_color=hex_to_rgba(self.theme.surface))
        text = styled_label(label, self.theme, 15, halign="left", valign="middle")
        text.bind(size=lambda w, s: setattr(w, "text_size", s))
        card.add_widget(text)
        card.add_widget(control)
        grid.add_widget(card)

    def _choice_row(self, grid, label, mapping, current_value, default_label, on_change) -> None:
        spinner = Spinner(text=_reverse(mapping, str(current_value), default_label), values=list(mapping),
                          size_hint=(None, None), size=(dp(170), dp(40)), pos_hint={"center_y": 0.5},
                          background_normal="", background_color=hex_to_rgba(self.theme.surface_alt),
                          color=hex_to_rgba(self.theme.text_primary), font_size=dp(14))
        spinner.bind(text=lambda _w, t: on_change(mapping[t]))
        self._row(grid, label, spinner)

    def _switch_row(self, grid, label, active, on_change) -> None:
        switch = Switch(active=active, size_hint=(None, None), size=(dp(90), dp(40)))
        switch.bind(active=lambda _w, v: on_change(v))
        self._row(grid, label, switch)

    def _button_row(self, grid, label, action) -> None:
        button = RoundedButton(text=label, bg_color=hex_to_rgba(self.theme.primary), size_hint_y=None, height=dp(48))
        button.bind(on_release=lambda *_: action())
        grid.add_widget(button)

    def _info(self, grid, text: str) -> None:
        label = styled_label(text, self.theme, 13, secondary=True, halign="left", valign="top", size_hint_y=None)
        label.bind(width=lambda w, v: setattr(w, "text_size", (v - dp(8), None)))
        label.bind(texture_size=lambda w, ts: setattr(w, "height", ts[1] + dp(10)))
        grid.add_widget(label)

    def _model_status(self, grid) -> None:
        lines = []
        for lang in self.services.models.list_languages():
            if not lang.supported:
                lines.append(f"{lang.display_name}: unavailable offline")
            elif self.services.models.is_installed(lang.code):
                lines.append(f"{lang.display_name}: model ready")
            elif self.services.models.is_available(lang.code):
                lines.append(f"{lang.display_name}: bundled, unpacks on first use")
            else:
                lines.append(f"{lang.display_name}: model file missing from /models")
        self._info(grid, "\n".join(lines))

    # ---------------------------------------------------------------- actions

    def _set_theme(self, value: str) -> None:
        self.services.settings.set("theme", value)
        paint_background(self, hex_to_rgba(self.theme.background))
        self._construct()  # other screens re-theme the next time they open

    def _set_storage(self, value: str) -> None:
        self.services.settings.set("storage_location", value)
        self.services.exporter.export_dir = paths.exports_dir(value)
        os.makedirs(self.services.exporter.export_dir, exist_ok=True)
        self._construct()

    def _backup_now(self) -> None:
        try:
            self.toast(f"Backup saved: {self.services.backups.create_backup()}"[:100])
        except Exception as exc:
            self.toast(f"Backup failed: {exc}"[:100])

    def _pick_restore(self) -> None:
        backups = self.services.backups.list_backups()
        if not backups:
            self.toast("No backups found")
            return
        choice_popup("Restore backup (replaces current notes)", self.theme,
                     [(b["name"].replace("voicenotes_backup_", "").replace(".zip", ""),
                       lambda path=b["path"]: self._restore(path)) for b in backups[:6]])

    def _restore(self, path: str) -> None:
        try:
            self.services.db.close()  # release the file before it is replaced
            self.services.backups.restore_backup(path)
            self.services.db.reopen()
            self.toast("Backup restored")
        except Exception as exc:
            self.toast(f"Restore failed: {exc}"[:100])
