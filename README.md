# Voice Notes + Mind Map (Offline)

An Android app (Python + Kivy) that records your voice, transcribes it **entirely on the device**,
saves structured notes in SQLite, generates an editable mind map, and exports PDF / TXT / PNG / JPEG.
No cloud, no API, no analytics, and **no INTERNET permission**.

## Status — please read

| Area | State |
|---|---|
| Database, repositories, search, trash, backup/restore | Implemented, unit-tested |
| Mind-map engine (text → paragraphs → keywords → graph) | Implemented, unit-tested |
| Export (PDF, TXT, PNG, JPEG) | Implemented, unit-tested |
| Recorder (pause/resume/timer/resampling), transcriber pipeline | Implemented, unit-tested with fakes |
| ctypes binding for Vosk's C API | Implemented, tested against a stand-in C library |
| Kivy UI (7 screens) | Implemented, **not yet run on a device or desktop** (Kivy was unavailable where this was written). Syntax- and name-checked only |
| Android microphone capture (`AudioRecord` via pyjnius) | Implemented, **untested on a device** |
| APK build | **Not yet built.** Expect to fix some buildozer/p4a issues on the first run |

Run the tests with `python -m unittest tests.test_core` (19 tests, no Kivy needed).

## Known limitations

- **Urdu:** Vosk has no reliable offline Urdu model. Urdu is listed but disabled in the UI. English and Hindi work.
- **Mind-map quality:** it is frequency-based keyword extraction, not a language model. Good for clear, topical notes; topic names can be generic.
- **Hindi/Urdu text** needs the Noto fonts in `assets/fonts`. `tools/fetch_assets.py` downloads them (best effort; if it warns, copy `NotoSans-Regular.ttf`, `NotoSansDevanagari-Regular.ttf` and `NotoNastaliqUrdu-Regular.ttf` there yourself). Without them, Hindi shows as empty boxes in the app and in PDFs.
- **Complex-script shaping:** ReportLab (PDF) does no text shaping, so Hindi conjuncts and Urdu letter joining can look wrong in PDF exports. TXT export is always correct. Verify on a device.
- **APK size:** each small Vosk model is ~40–50 MB and is bundled inside the APK.
- **"Documents folder" storage** may need extra storage permission handling on Android 11+. App-private storage always works.
- The `users` table exists for future multi-profile support but is not used yet.

## Project layout

```
main.py                     App entry point
buildozer.spec              Android build config
app/
  database/                 SQLite schema + repositories (folders, notes, tags, mind map, settings)
  logic/                    NoteService: save text, keywords, regenerate mind map
  speech/                   Recorder, Vosk wrapper, ctypes binding, Android audio, model manager
  mindmap/                  Text processing, keywords, graph builder
  export/                   PDF, TXT, PNG/JPEG exporters + ExportManager
  settings/                 Themes, backup/restore
  ui/                       AppServices container, screens/, widgets/
  utils/                    Paths, permissions, sample data
assets/                     icons/ (generated), fonts/ (downloaded), themes/ (dark.json, light.json: edit colors here)
models/                     Vosk model zips (bundled in the APK)
libs/                       libvosk.so per ABI (bundled in the APK)
tools/                      generate_icons.py, fetch_assets.py, check_names.py
tests/                      Unit tests
```

## Run on desktop (development)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tools/fetch_assets.py --models      # needs internet, once
python main.py
```

## Build the APK

Use Linux (or WSL2 on Windows). Requires Python 3.10+, Java 17, and the packages buildozer lists for your distro.

```bash
pip install buildozer cython
python tools/generate_icons.py              # only if assets/icons is missing
python tools/fetch_assets.py                # models + native libvosk.so (needs internet, once)
# (the line above also downloads the Noto fonts into assets/fonts)
buildozer -v android debug                  # first build downloads the SDK/NDK; takes a long time
adb install -r bin/*.apk
adb logcat | grep -i python                 # watch for runtime errors
```

### Build with GitHub Actions (no local setup)
1. Create an empty GitHub repository, then from inside this folder run:
   ```bash
   git init -b main && git add -A && git commit -m "Initial commit"
   git remote add origin https://github.com/<you>/<repo>.git && git push -u origin main
   ```
   (Uploading a `.zip` through the GitHub website does NOT unpack it. Push the unzipped folder, and make sure the hidden `.github/workflows/build-apk.yml` file is included.)
2. Open the repo's **Actions** tab. The build starts on every push, or run it by hand with **Run workflow**.
3. When it finishes (the first run takes 30-60+ minutes), download `voice-notes-mindmap-apk` from the run's **Artifacts**, unzip it and install the `.apk`.

The workflow downloads the models and `libvosk.so` itself (they are git-ignored), and repairs the
"Aidl not found, please install it." error automatically by installing the Android build-tools and retrying.
If a build fails, open the failed step's log and look at the **first** `ERROR` line, not the last one.

### Native Vosk library
`tools/fetch_assets.py` extracts `libvosk.so` from the official `vosk-android` AAR into `libs/<abi>/`.
buildozer bundles it (`android.add_libs_*`), and `app/speech/vosk_binding.py` loads it with `ctypes`.
If the AAR layout differs, the script says so; in that case build `libvosk.so` from
https://github.com/alphacep/vosk-api and place it in `libs/arm64-v8a/` (and `libs/armeabi-v7a/`).
You may also need `libc++_shared.so` next to it.

## Privacy

Everything is stored in app-private storage. The Android manifest requests only `RECORD_AUDIO` and
storage permissions, never `INTERNET`. Backups are zip files you move yourself.

## Extending

Add a repository in `app/database`, expose it on `AppServices` (`app/ui/app_services.py`), and add a
screen in `app/ui/screens` registered in `main.py`. Flashcards, tasks, calendar, reminders, drawing,
audio playback (recordings are already saved as WAV and linked in `notes.audio_path`) and presentation
mode all fit this pattern.
