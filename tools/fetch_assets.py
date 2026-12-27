"""Developer tool: download the offline speech models and the native Vosk library.

Run ONCE on a machine with internet, before building the APK:
    python tools/fetch_assets.py            # models + libvosk
    python tools/fetch_assets.py --models   # only models
    python tools/fetch_assets.py --lib      # only libvosk.so

The finished app never touches the network; this script is build-time only.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(ROOT, "models")
LIBS_DIR = os.path.join(ROOT, "libs")
FONTS_DIR = os.path.join(ROOT, "assets", "fonts")

# Pinned commit of github.com/googlefonts/noto-fonts (flat "hinted/" layout). Noto fonts are SIL OFL licensed.
NOTO_COMMIT = "f1c541f68eb1de8f3c14fb8eefc8adf2c2a7a1fd"
FONT_FILES = ["NotoSans-Regular.ttf", "NotoSansDevanagari-Regular.ttf", "NotoNastaliqUrdu-Regular.ttf"]
FONT_URL_TEMPLATES = [
    "https://raw.githubusercontent.com/googlefonts/noto-fonts/" + NOTO_COMMIT + "/hinted/{name}",
    "https://raw.githubusercontent.com/googlefonts/noto-fonts/" + NOTO_COMMIT + "/unhinted/{name}",
    "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/{stem}/{name}",
]

MODEL_URLS = {
    "vosk-model-small-en-us-0.15.zip": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
    "vosk-model-small-hi-0.22.zip": "https://alphacephei.com/vosk/models/vosk-model-small-hi-0.22.zip",
}
VOSK_ANDROID_VERSION = "0.3.47"
AAR_URL = (f"https://repo1.maven.org/maven2/com/alphacephei/vosk-android/{VOSK_ANDROID_VERSION}/"
           f"vosk-android-{VOSK_ANDROID_VERSION}.aar")
ABIS = ("arm64-v8a", "armeabi-v7a")


def download(url: str, destination: str) -> None:
    print(f"Downloading {url}")

    def progress(blocks: int, block_size: int, total: int) -> None:
        if total > 0:
            done = min(100, blocks * block_size * 100 // total)
            print(f"\r  {done:3d}%", end="", flush=True)

    urllib.request.urlretrieve(url, destination, progress)
    print()


def fetch_models() -> None:
    os.makedirs(MODELS_DIR, exist_ok=True)
    for name, url in MODEL_URLS.items():
        target = os.path.join(MODELS_DIR, name)
        if os.path.isfile(target):
            print(f"Already present: {name}")
            continue
        download(url, target)
        if not zipfile.is_zipfile(target):
            os.remove(target)
            raise SystemExit(f"{name} is not a valid zip (bad download). Try again.")


def fetch_native_library() -> None:
    aar = os.path.join(LIBS_DIR, f"vosk-android-{VOSK_ANDROID_VERSION}.aar")
    os.makedirs(LIBS_DIR, exist_ok=True)
    if not os.path.isfile(aar):
        download(AAR_URL, aar)

    found = 0
    with zipfile.ZipFile(aar) as zf:
        for member in zf.namelist():
            parts = member.split("/")
            if len(parts) == 3 and parts[0] == "jni" and parts[1] in ABIS and parts[2] in (
                    "libvosk.so", "libc++_shared.so"):
                out_dir = os.path.join(LIBS_DIR, parts[1])
                os.makedirs(out_dir, exist_ok=True)
                with zf.open(member) as src, open(os.path.join(out_dir, parts[2]), "wb") as dst:
                    shutil.copyfileobj(src, dst)
                print(f"Extracted {member}")
                found += 1
    if not any(os.path.isfile(os.path.join(LIBS_DIR, abi, "libvosk.so")) for abi in ABIS):
        raise SystemExit("libvosk.so was not found inside the AAR. See README, 'Native Vosk library'.")
    print(f"Done ({found} native file(s)).")


def _looks_like_font(path: str) -> bool:
    with open(path, "rb") as handle:
        return handle.read(4) in (b"\x00\x01\x00\x00", b"true", b"OTTO")


def fetch_fonts() -> None:
    """Best-effort: a missing font only disables non-Latin text rendering, so never fail the build."""
    os.makedirs(FONTS_DIR, exist_ok=True)
    for name in FONT_FILES:
        target = os.path.join(FONTS_DIR, name)
        if os.path.isfile(target) and _looks_like_font(target):
            print(f"Already present: {name}")
            continue
        for template in FONT_URL_TEMPLATES:
            url = template.format(name=name, stem=name.split("-")[0])
            try:
                download(url, target)
                if _looks_like_font(target):
                    break
            except Exception as exc:  # network error, 404, ...
                print(f"  failed: {exc}")
            if os.path.isfile(target):
                os.remove(target)
        else:
            print(f"WARNING: could not download {name}. Copy it into assets/fonts manually "
                  f"(fonts.google.com/noto); Hindi/Urdu text will not display without it.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", action="store_true")
    parser.add_argument("--lib", action="store_true")
    parser.add_argument("--fonts", action="store_true")
    args = parser.parse_args()
    do_all = not (args.models or args.lib or args.fonts)
    if do_all or args.fonts:
        fetch_fonts()
    if do_all or args.models:
        fetch_models()
    if do_all or args.lib:
        fetch_native_library()
    return 0


if __name__ == "__main__":
    sys.exit(main())
