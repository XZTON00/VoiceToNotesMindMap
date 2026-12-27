from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.database import (DatabaseManager, FolderRepository, MindMapRepository, NoteRepository,  # noqa: E402
                          SettingsRepository, TagRepository)
from app.logic import NoteService, auto_title  # noqa: E402
from app.mindmap import build_mind_map, extract_keywords, split_paragraphs, to_repository_payload  # noqa: E402

TEXT = ("We discussed the product launch strategy and marketing timeline. The team must finalize the budget.\n\n"
        "Customer feedback shows onboarding is difficult. Support tickets are decreasing steadily.")


class DbCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        DatabaseManager.reset_instance()
        self.db = DatabaseManager(os.path.join(self.dir, "t.db"))
        self.notes, self.folders = NoteRepository(self.db), FolderRepository(self.db)
        self.tags, self.maps = TagRepository(self.db), MindMapRepository(self.db)
        self.settings = SettingsRepository(self.db)

    def tearDown(self):
        DatabaseManager.reset_instance()
        shutil.rmtree(self.dir, ignore_errors=True)


class TestNotes(DbCase):
    def test_trash_restore_delete(self):
        nid = self.notes.create("A")
        self.notes.trash(nid)
        self.assertEqual(self.notes.count_all(), 0)
        self.assertEqual(len(self.notes.list_trashed()), 1)
        self.notes.restore(nid)
        self.assertEqual(self.notes.count_all(), 1)
        self.notes.trash(nid)
        self.notes.empty_trash()
        self.assertIsNone(self.notes.get(nid))

    def test_pinned_sorts_first_and_duplicate(self):
        a, b = self.notes.create("A"), self.notes.create("B")
        self.notes.set_pinned(a, True)
        self.assertEqual(self.notes.list_all()[0]["id"], a)
        self.notes.replace_paragraphs(b, ["p1", "p2"])
        copy_id = self.notes.duplicate(b)
        self.assertEqual(len(self.notes.list_paragraphs(copy_id)), 2)
        self.assertTrue(self.notes.get(copy_id)["title"].endswith("(Copy)"))

    def test_search_by_title_content_keyword_tag_folder_date(self):
        fid = self.folders.create("Projects")
        nid = self.notes.create("Budget review", folder_id=fid)
        self.notes.update_content(nid, "quarterly numbers")
        self.notes.replace_keywords(nid, [("forecast", 1.0)])
        self.tags.attach_to_note(nid, "finance")
        for term in ("Budget", "quarterly", "forecast", "finance", "Projects"):
            self.assertEqual(len(self.notes.search(term)), 1, term)
        self.assertEqual(self.notes.search("nothing-here"), [])
        year = self.notes.get(nid)["created_at"][:4]
        self.assertEqual(len(self.notes.search_by_date_range(year, year + "~")), 1)

    def test_trashed_notes_hidden_from_search(self):
        nid = self.notes.create("Secret plan")
        self.notes.trash(nid)
        self.assertEqual(self.notes.search("Secret"), [])

    def test_folder_delete_keeps_notes(self):
        fid = self.folders.create("F")
        nid = self.notes.create("N", folder_id=fid)
        self.folders.delete_permanently(fid)
        self.assertIsNone(self.notes.get(nid)["folder_id"])

    def test_settings_defaults_and_override(self):
        self.assertEqual(self.settings.get("theme"), "dark")
        self.settings.set("theme", "light")
        self.assertEqual(self.settings.get("theme"), "light")
        self.assertTrue(self.settings.get_bool("auto_save"))


class TestMindMap(DbCase):
    def test_paragraph_split_and_keywords(self):
        self.assertEqual(len(split_paragraphs(TEXT)), 2)
        words = [k.word for k in extract_keywords(TEXT)]
        self.assertNotIn("the", words)
        self.assertTrue(words)

    def test_graph_structure(self):
        graph = build_mind_map(TEXT)
        roots = [n for n in graph.nodes if n.node_type == "root"]
        self.assertEqual(len(roots), 1)
        ids = {n.temp_id for n in graph.nodes}
        self.assertTrue(all(c.source_temp_id in ids and c.target_temp_id in ids for c in graph.connections))
        self.assertEqual(len(graph.connections), len(graph.nodes) - 1)  # a tree
        self.assertEqual(build_mind_map("").nodes, [])

    def test_persist_and_cascade_delete(self):
        nid = self.notes.create("N")
        nodes, conns = to_repository_payload(build_mind_map(TEXT))
        self.maps.replace_full_map(nid, nodes, conns)
        stored = self.maps.list_nodes(nid)
        self.assertEqual(len(stored), len(nodes))
        topic = next(n for n in stored if n["node_type"] == "topic")
        self.maps.delete_node(topic["id"])
        self.assertLess(len(self.maps.list_nodes(nid)), len(stored))
        self.assertTrue(all(c["source_node_id"] != topic["id"] and c["target_node_id"] != topic["id"]
                            for c in self.maps.list_connections(nid)))
        self.notes.delete_permanently(nid)
        self.assertEqual(self.maps.list_nodes(nid), [])

    def test_note_service(self):
        nid = self.notes.create("x")
        count = NoteService(self.notes, self.maps).save_and_map(nid, TEXT, auto_title(TEXT))
        self.assertGreater(count, 1)
        self.assertEqual(len(self.notes.list_paragraphs(nid)), 2)
        self.assertTrue(self.notes.list_keywords(nid))
        self.assertTrue(auto_title("").startswith("Voice note"))


class TestExport(DbCase):
    def test_all_formats(self):
        from app.export import ExportManager
        nid = self.notes.create("Launch plan")
        NoteService(self.notes, self.maps).save_and_map(nid, TEXT)
        self.tags.attach_to_note(nid, "work")
        exporter = ExportManager(os.path.join(self.dir, "out"))
        args = (self.notes.get(nid), self.notes.list_paragraphs(nid), self.tags.list_for_note(nid),
                self.maps.list_nodes(nid), self.maps.list_connections(nid))
        signatures = {"pdf": b"%PDF", "png": b"\x89PNG", "jpeg": b"\xff\xd8", "txt": b"Launch plan"}
        for fmt, magic in signatures.items():
            path = exporter.export_note(fmt, *args)
            with open(path, "rb") as handle:
                self.assertTrue(handle.read(16).startswith(magic), fmt)
        with self.assertRaises(ValueError):
            exporter.export_note("docx", *args)
        with self.assertRaises(ValueError):
            exporter.export_note("png", args[0], args[1], args[2], [], [])

    def test_temp_image_not_left_behind(self):
        from app.export import ExportManager
        nid = self.notes.create("T")
        NoteService(self.notes, self.maps).save_and_map(nid, TEXT)
        out = os.path.join(self.dir, "o")
        ExportManager(out).export_note("pdf", self.notes.get(nid), [], [], self.maps.list_nodes(nid),
                                       self.maps.list_connections(nid))
        self.assertEqual([f for f in os.listdir(out) if "tmp" in f], [])


class TestBackup(DbCase):
    def test_backup_and_restore(self):
        from app.settings import BackupManager
        nid = self.notes.create("Keep me")
        manager = BackupManager(self.db.db_path, os.path.join(self.dir, "bk"))
        backup = manager.create_backup()
        self.notes.delete_permanently(nid)
        self.assertEqual(self.notes.count_all(), 0)
        self.db.close()
        manager.restore_backup(backup)
        self.db.reopen()
        self.assertEqual(self.notes.get(nid)["title"], "Keep me")


class TestSpeech(unittest.TestCase):
    def test_model_manager(self):
        from app.speech import ModelManager
        d = tempfile.mkdtemp()
        bundled, installed = os.path.join(d, "b"), os.path.join(d, "i")
        os.makedirs(bundled)
        manager = ModelManager(bundled, installed)
        self.assertFalse(manager.is_available("en-us"))
        with self.assertRaises(FileNotFoundError):
            manager.ensure_model("en-us")
        with zipfile.ZipFile(os.path.join(bundled, "vosk-model-small-en-us-0.15.zip"), "w") as zf:
            zf.writestr("vosk-model-small-en-us-0.15/conf/model.conf", "x")
        self.assertTrue(manager.is_available("en-us"))
        path = manager.ensure_model("en-us")
        self.assertTrue(os.path.isfile(os.path.join(path, "conf", "model.conf")))
        self.assertTrue(manager.is_installed("en-us"))
        with self.assertRaises(ValueError):
            manager.ensure_model("ur")
        with self.assertRaises(ValueError):
            manager.ensure_model("xx")
        shutil.rmtree(d)

    def test_transcriber_with_fake_vosk(self):
        from app.speech import ModelManager, OfflineTranscriber
        import app.speech.transcriber as tr

        class FakeModel:
            def __init__(self, path): pass

        class FakeRec:
            def __init__(self, model, rate): self.n = 0
            def SetWords(self, v): pass
            def AcceptWaveform(self, data):
                self.n += 1
                return self.n % 2 == 0
            def Result(self): return '{"text": "hello there"}'
            def PartialResult(self): return '{"partial": "hel"}'
            def FinalResult(self): return '{"text": "bye"}'

        fake = types.SimpleNamespace(Model=FakeModel, KaldiRecognizer=FakeRec, SetLogLevel=lambda l: None)
        original = tr.load_vosk
        tr.load_vosk = lambda: fake
        try:
            d = tempfile.mkdtemp()
            os.makedirs(os.path.join(d, "vosk-model-small-en-us-0.15"))
            open(os.path.join(d, "vosk-model-small-en-us-0.15", "f"), "w").close()
            partials, finals = [], []
            t = OfflineTranscriber(ModelManager(d, d), on_partial=partials.append, on_final=finals.append)
            with self.assertRaises(RuntimeError):
                t.feed(b"")
            t.load()
            for _ in range(4):
                t.feed(b"\0\0")
            self.assertEqual(t.finish(), "hello there hello there bye")
            self.assertEqual(partials, ["hel", "hel"])
            shutil.rmtree(d)
        finally:
            tr.load_vosk = original

    def test_recorder_pause_resume_resample(self):
        class FakeStream:
            def __init__(self, samplerate, blocksize, device, dtype, channels, callback):
                self.block, self.cb, self.run = blocksize, callback, False
            def start(self):
                self.run = True
                def loop():
                    while self.run:
                        self.cb(b"\x10\x00" * self.block, self.block, None, None)
                        time.sleep(0.01)
                self.t = threading.Thread(target=loop, daemon=True)
                self.t.start()
            def stop(self): self.run = False; self.t.join()
            def close(self): pass

        fake = types.ModuleType("sounddevice")
        fake.RawInputStream = FakeStream
        previous = sys.modules.get("sounddevice")
        sys.modules["sounddevice"] = fake
        try:
            from app.speech import AudioRecorder, RecorderState
            chunks = []
            rec = AudioRecorder(quality="high", on_chunk=chunks.append)
            rec.start()
            time.sleep(0.1)
            rec.pause()
            frozen = len(chunks)
            time.sleep(0.1)
            self.assertEqual(len(chunks), frozen)
            rec.resume()
            time.sleep(0.1)
            pcm = rec.stop()
            self.assertEqual(rec.state, RecorderState.STOPPED)
            self.assertEqual(len(chunks[0]), 8000)  # 0.25 s at 16 kHz, 16-bit
            self.assertGreater(len(pcm), 0)
        finally:
            if previous is None:
                sys.modules.pop("sounddevice", None)
            else:
                sys.modules["sounddevice"] = previous


class TestThemesAndFonts(unittest.TestCase):
    def test_theme_loading_and_fallback(self):
        from app.settings import get_theme
        self.assertEqual(get_theme("light").name, "light")
        self.assertEqual(get_theme("does-not-exist").name, "dark")
        self.assertRegex(get_theme("dark").primary, r"^#[0-9A-Fa-f]{6}$")

    def test_font_for_language_falls_back_to_default(self):
        from app.utils.fonts import font_for_language
        self.assertEqual(font_for_language("en-us"), "Roboto")
        self.assertEqual(font_for_language(None), "Roboto")
        fonts_dir = os.path.join(ROOT, "assets", "fonts")
        os.makedirs(fonts_dir, exist_ok=True)
        fake = os.path.join(fonts_dir, "NotoSansDevanagari-Regular.ttf")
        existed = os.path.exists(fake)
        if not existed:
            open(fake, "wb").close()
        try:
            self.assertEqual(font_for_language("hi"), fake)
        finally:
            if not existed:
                os.remove(fake)
        if not existed:
            self.assertEqual(font_for_language("hi"), "Roboto")


class TestStatic(unittest.TestCase):
    def test_no_undefined_names_or_bad_imports(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_names
        self.assertEqual(check_names.main(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
