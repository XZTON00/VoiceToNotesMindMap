from __future__ import annotations

import os
import queue
import threading
import time
from typing import Optional

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

from app.logic import NoteService, auto_title
from app.settings import hex_to_rgba
from app.speech import AudioRecorder, OfflineTranscriber, QUALITY_PRESETS, RecorderState
from app.ui.screens.base_screen import BaseScreen
from app.ui.widgets.helpers import IconButton, make_topbar, paint_background, styled_label
from app.utils import paths
from app.utils.fonts import font_for_language
from app.utils.permissions import ensure_microphone_permission

PARAGRAPH_GAP_SECONDS = 3.0  # a pause this long in speech starts a new paragraph


class RecordingScreen(BaseScreen):
    """Live offline dictation.

    Threads: the audio callback only enqueues PCM; one worker thread feeds
    Vosk; results hop back to the UI thread through Clock.schedule_once.
    """

    note_id: Optional[int] = None

    def __init__(self, services, **kwargs):
        super().__init__(services, **kwargs)
        self.note_service = NoteService(services.notes, services.mindmaps)
        self._recorder: Optional[AudioRecorder] = None
        self._transcribers: dict[str, OfflineTranscriber] = {}
        self._transcriber: Optional[OfflineTranscriber] = None
        self._queue: "queue.Queue[Optional[bytes]]" = queue.Queue()
        self._worker: Optional[threading.Thread] = None
        self._timer_event = None
        self._autosave_event = None
        self._last_final_time = 0.0
        self._starting = False
        self._session_note_id: Optional[int] = None
        self._language_codes: list[str] = []

    # ------------------------------------------------------------------ build

    def build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical")
        self.add_widget(self._root)

    def _construct(self) -> None:
        theme = self.theme
        tint = hex_to_rgba(theme.text_primary)
        self._root.clear_widgets()

        self._root.add_widget(make_topbar(
            "New voice note", theme,
            left=[IconButton("back", tint, 40, on_tap=self._on_back)],
            right=[IconButton("check", hex_to_rgba(theme.accent), 40, on_tap=self._save_and_open)]))

        pickers = BoxLayout(size_hint_y=None, height=dp(48), padding=(dp(12), dp(6)), spacing=dp(8))
        languages = [l for l in self.services.models.list_languages() if l.supported]
        self._language_codes = [l.code for l in languages]
        saved_lang = self.services.settings.get("language", "en-us")
        current = next((l.display_name for l in languages if l.code == saved_lang), languages[0].display_name)
        self._lang_spinner = self._make_spinner(current, [l.display_name for l in languages])
        self._lang_names = {l.display_name: l.code for l in languages}

        quality_labels = {"low": "Low (16 kHz)", "standard": "Standard", "high": "High"}
        self._quality_names = {v: k for k, v in quality_labels.items()}
        saved_quality = self.services.settings.get("microphone_quality", "standard")
        self._quality_spinner = self._make_spinner(quality_labels.get(saved_quality, "Standard"),
                                                   list(quality_labels.values()))
        pickers.add_widget(self._lang_spinner)
        pickers.add_widget(self._quality_spinner)

        devices = AudioRecorder.list_input_devices()
        self._device_map = {f"{d['name'][:22]}": d["index"] for d in devices}
        if len(devices) > 1:
            self._mic_spinner = self._make_spinner("Default mic", ["Default mic"] + list(self._device_map))
            pickers.add_widget(self._mic_spinner)
        else:
            self._mic_spinner = None
        self._root.add_widget(pickers)

        self._timer_label = styled_label("00:00", theme, 44, bold=True, size_hint_y=None, height=dp(72))
        self._status_label = styled_label("Tap the mic to start", theme, 14, secondary=True,
                                          size_hint_y=None, height=dp(24))
        self._root.add_widget(self._timer_label)
        self._root.add_widget(self._status_label)

        self._transcript = TextInput(
            hint_text="Your transcript appears here while you speak. You can edit it at any time.",
            font_size=dp(self.services.font_size), background_color=hex_to_rgba(theme.surface),
            foreground_color=hex_to_rgba(theme.text_primary), cursor_color=hex_to_rgba(theme.accent),
            hint_text_color=hex_to_rgba(theme.text_secondary), padding=(dp(14), dp(12)), multiline=True)
        self._lang_spinner.bind(text=lambda *_: self._apply_language_font())
        self._apply_language_font()
        self._partial_label = styled_label("", theme, 14, secondary=True, size_hint_y=None, height=dp(28),
                                           halign="left", valign="middle", shorten=True, shorten_from="left")
        self._partial_label.bind(size=lambda w, s: setattr(w, "text_size", (s[0] - dp(24), s[1])))
        body = BoxLayout(orientation="vertical", padding=(dp(12), 0), spacing=dp(4))
        body.add_widget(self._transcript)
        body.add_widget(self._partial_label)
        self._root.add_widget(body)

        tools = BoxLayout(size_hint_y=None, height=dp(44), padding=(dp(12), 0), spacing=dp(6))
        for icon, action in (("undo", self._undo), ("redo", self._redo),
                             ("copy", self._copy), ("select_all", self._select_all)):
            tools.add_widget(IconButton(icon, tint, 36, on_tap=action))
        self._root.add_widget(tools)

        controls = BoxLayout(size_hint_y=None, height=dp(96), padding=(dp(12), dp(10)), spacing=dp(28))
        controls.add_widget(BoxLayout())
        self._pause_btn = IconButton("pause", tint, 52, on_tap=self._toggle_pause)
        self._record_btn = IconButton("record", hex_to_rgba(theme.danger), 76, on_tap=self._toggle_record)
        controls.add_widget(self._pause_btn)
        controls.add_widget(self._record_btn)
        controls.add_widget(BoxLayout())
        self._root.add_widget(controls)
        self._pause_btn.opacity = 0.3

    @staticmethod
    def _make_spinner(text: str, values: list[str]) -> Spinner:
        return Spinner(text=text, values=values, font_size=dp(14), background_normal="",
                       background_color=(0.2, 0.2, 0.25, 1), size_hint_x=1)

    # ------------------------------------------------------------- lifecycle

    def on_pre_enter(self, *_args) -> None:
        if not self._built:
            self.build_ui()
            self._built = True
        paint_background(self, hex_to_rgba(self.theme.background))
        self._construct()
        self._session_note_id = self.note_id
        if self._session_note_id is not None:
            note = self.services.notes.get(self._session_note_id)
            if note:
                self._transcript.text = note["content"]

    def on_leave(self, *_args) -> None:
        self._halt_everything()

    def _on_back(self) -> None:
        self._halt_everything()
        self._discard_empty_draft()
        self.go_back()

    def on_back_pressed(self) -> bool:
        self._on_back()
        return True

    # -------------------------------------------------------------- recording

    def _apply_language_font(self) -> None:
        font = font_for_language(self._selected_language())
        self._transcript.font_name = font
        if hasattr(self, "_partial_label"):
            self._partial_label.font_name = font

    def _selected_language(self) -> str:
        return self._lang_names.get(self._lang_spinner.text, "en-us")

    def _selected_quality(self) -> str:
        return self._quality_names.get(self._quality_spinner.text, "standard")

    def _toggle_record(self) -> None:
        if self._recorder is not None and self._recorder.state in (RecorderState.RECORDING, RecorderState.PAUSED):
            self._stop_recording()
        elif not self._starting:
            self._starting = True
            ensure_microphone_permission(self._on_permission)

    def _on_permission(self, granted: bool) -> None:
        # May be called from a non-UI thread on Android; hop to the main thread.
        Clock.schedule_once(lambda _dt: self._after_permission(granted))

    def _after_permission(self, granted: bool) -> None:
        if not granted:
            self._starting = False
            self.toast("Microphone permission is required")
            return
        language = self._selected_language()
        self._set_status("Loading offline speech model…")
        threading.Thread(target=self._prepare_transcriber, args=(language,), daemon=True).start()

    def _prepare_transcriber(self, language: str) -> None:
        try:
            transcriber = self._transcribers.get(language)
            if transcriber is None:
                transcriber = OfflineTranscriber(
                    self.services.models, language=language,
                    on_partial=lambda t: Clock.schedule_once(lambda _dt: self._show_partial(t)),
                    on_final=lambda t: Clock.schedule_once(lambda _dt, text=t: self._append_final(text)))
                transcriber.load()
                self._transcribers[language] = transcriber
            Clock.schedule_once(lambda _dt: self._begin_capture(transcriber, language))
        except Exception as exc:  # model missing, vosk not installed, etc.
            message = str(exc)
            Clock.schedule_once(lambda _dt: self._fail_start(message))

    def _fail_start(self, message: str) -> None:
        self._starting = False
        self._set_status("Could not start")
        self.toast(message[:90])

    def _begin_capture(self, transcriber: OfflineTranscriber, language: str) -> None:
        self._transcriber = transcriber
        device = None
        if self._mic_spinner is not None and self._mic_spinner.text in self._device_map:
            device = self._device_map[self._mic_spinner.text]

        if self._session_note_id is None:
            self._session_note_id = self.services.notes.create(
                title=auto_title(""), language=language)

        self._queue = queue.Queue()
        self._worker = threading.Thread(target=self._worker_loop, args=(transcriber, self._queue), daemon=True)
        self._worker.start()

        try:
            self._recorder = AudioRecorder(quality=self._selected_quality(), device=device,
                                           on_chunk=self._queue.put)
            self._recorder.start()
        except Exception as exc:
            self._queue.put(None)
            self._starting = False
            self._set_status("Microphone unavailable")
            self.toast(str(exc)[:90])
            return

        self._starting = False
        self._last_final_time = time.time()
        self._record_btn.set_icon("stop")
        self._pause_btn.opacity = 1.0
        self._set_status("Listening…")
        self._timer_event = Clock.schedule_interval(self._tick, 0.25)
        if self.services.settings.get_bool("auto_save", True):
            interval = max(5, int(self.services.settings.get("auto_save_interval_seconds", 10)))
            self._autosave_event = Clock.schedule_interval(lambda _dt: self._autosave(), interval)

    @staticmethod
    def _worker_loop(transcriber: OfflineTranscriber, chunks: "queue.Queue[Optional[bytes]]") -> None:
        while True:
            chunk = chunks.get()
            if chunk is None:
                transcriber.finish()
                return
            transcriber.feed(chunk)

    def _toggle_pause(self) -> None:
        if self._recorder is None:
            return
        if self._recorder.state == RecorderState.RECORDING:
            self._recorder.pause()
            self._pause_btn.set_icon("play")
            self._set_status("Paused")
        elif self._recorder.state == RecorderState.PAUSED:
            self._recorder.resume()
            self._pause_btn.set_icon("pause")
            self._set_status("Listening…")
            self._last_final_time = time.time()

    def _stop_recording(self) -> None:
        recorder = self._recorder
        if recorder is None:
            return
        pcm = recorder.stop()
        self._queue.put(None)  # worker flushes the last words via on_final
        self._cancel_timers()
        self._record_btn.set_icon("record")
        self._pause_btn.set_icon("pause")
        self._pause_btn.opacity = 0.3
        self._partial_label.text = ""
        self._set_status("Stopped. Review, edit, then tap the check mark")

        if pcm and self._session_note_id is not None:
            wav = os.path.join(paths.audio_recordings_dir(), f"note_{self._session_note_id}.wav")
            try:
                recorder.save_wav(pcm, wav)
                self.services.notes.set_audio_path(self._session_note_id, wav)
            except OSError:
                self.toast("Could not store the audio file")
        self._recorder = None
        self._autosave()

    def _halt_everything(self) -> None:
        if self._recorder is not None and self._recorder.state in (RecorderState.RECORDING, RecorderState.PAUSED):
            self._stop_recording()
        self._cancel_timers()

    def _cancel_timers(self) -> None:
        for attr in ("_timer_event", "_autosave_event"):
            event = getattr(self, attr, None)
            if event is not None:
                event.cancel()
                setattr(self, attr, None)

    # ------------------------------------------------------------ UI updates

    def _tick(self, _dt) -> None:
        if self._recorder is None:
            return
        seconds = int(self._recorder.elapsed_seconds())
        self._timer_label.text = f"{seconds // 60:02d}:{seconds % 60:02d}"

    def _set_status(self, text: str) -> None:
        if hasattr(self, "_status_label"):
            self._status_label.text = text

    def _show_partial(self, text: str) -> None:
        self._partial_label.text = text

    def _append_final(self, text: str) -> None:
        now = time.time()
        current = self._transcript.text
        if current.strip():
            separator = "\n\n" if (now - self._last_final_time) > PARAGRAPH_GAP_SECONDS else " "
            current = current.rstrip() + separator
        self._last_final_time = now
        self._transcript.text = current + text
        self._partial_label.text = ""
        self._transcript.cursor = self._transcript.get_cursor_from_index(len(self._transcript.text))

    # ----------------------------------------------------------------- tools

    def _undo(self) -> None:
        self._transcript.do_undo()

    def _redo(self) -> None:
        self._transcript.do_redo()

    def _copy(self) -> None:
        self._transcript.select_all()
        self._transcript.copy()
        self._transcript.cancel_selection()
        self.toast("Copied")

    def _select_all(self) -> None:
        self._transcript.focus = True
        self._transcript.select_all()

    # ---------------------------------------------------------------- saving

    def _autosave(self) -> None:
        if self._session_note_id is None:
            return
        text = self._transcript.text.strip()
        if text:
            self.note_service.save_text(self._session_note_id, text)

    def _discard_empty_draft(self) -> None:
        nid = self._session_note_id
        if nid is None or self.note_id is not None:
            return
        note = self.services.notes.get(nid)
        if note and not (note["content"] or "").strip() and not self._transcript.text.strip():
            self.services.notes.delete_permanently(nid)

    def _save_and_open(self) -> None:
        self._halt_everything()
        text = self._transcript.text.strip()
        if not text:
            self.toast("Nothing to save yet")
            return
        if self._session_note_id is None:
            self._session_note_id = self.services.notes.create(
                title=auto_title(text), language=self._selected_language())
        note = self.services.notes.get(self._session_note_id)
        title = auto_title(text) if note and note["title"].startswith("Voice note") else None
        self.note_service.save_and_map(self._session_note_id, text, title)
        nid, self._session_note_id = self._session_note_id, None
        self.go("editor", note_id=nid)
