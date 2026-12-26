from __future__ import annotations

import os
import sys

os.environ.setdefault("KIVY_NO_ARGS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kivy.app import App
from kivy.config import Config

Config.set("graphics", "multisamples", "0")  # cheaper rendering on low-end GPUs
Config.set("kivy", "exit_on_escape", "0")

from kivy.core.window import Window
from kivy.uix.screenmanager import ScreenManager, SlideTransition

from app.settings import hex_to_rgba
from app.ui.app_services import AppServices
from app.ui.screens import (EditorScreen, HomeScreen, MindMapScreen, RecordingScreen, SearchScreen,
                            SettingsScreen, TrashScreen)
from app.utils.sample_data import seed_sample_data

ANDROID_BACK_KEY = 27


class VoiceNotesApp(App):
    title = "Voice Notes MindMap"

    def build(self):
        self.services = AppServices.create()
        seed_sample_data(self.services)

        Window.clearcolor = hex_to_rgba(self.services.theme.background)
        Window.softinput_mode = "below_target"  # keep text fields visible above the keyboard
        Window.bind(on_keyboard=self._on_keyboard)

        self.manager = ScreenManager(transition=SlideTransition(duration=0.18))
        self.manager.nav_history = []
        for name, screen_cls in (
            ("home", HomeScreen), ("recording", RecordingScreen), ("editor", EditorScreen),
            ("mindmap", MindMapScreen), ("search", SearchScreen), ("trash", TrashScreen),
            ("settings", SettingsScreen),
        ):
            self.manager.add_widget(screen_cls(self.services, name=name))
        self.manager.current = "home"
        return self.manager

    def _on_keyboard(self, _window, key, *_args) -> bool:
        if key != ANDROID_BACK_KEY:
            return False
        current = self.manager.current_screen
        if hasattr(current, "on_back_pressed") and current.on_back_pressed():
            return True
        return False  # home screen: let Android minimize the app

    def on_pause(self) -> bool:
        return True  # keep state when the app is backgrounded

    def on_stop(self) -> None:
        try:
            current = self.manager.current_screen
            if hasattr(current, "on_leave"):
                current.on_leave()
            self.services.db.close()
        except Exception:
            pass


if __name__ == "__main__":
    VoiceNotesApp().run()
