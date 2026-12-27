[app]

title = Voice Notes MindMap
package.name = voicenotesmindmap
package.domain = org.offline.notes

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,ttf,sql,zip
source.include_patterns = assets/*,assets/**/*,models/*,models/**/*

version = 1.0.0

requirements = python3,kivy==2.3.0,numpy,pillow,reportlab,chardet,charset-normalizer,networkx,pyjnius,android,plyer,sqlite3

orientation = portrait
fullscreen = 0

icon.filename = assets/icons/app_icon.png
presplash.filename = assets/icons/presplash.png

# Offline application
android.permissions = RECORD_AUDIO,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

# Android SDK configuration
android.api = 33
android.minapi = 24
android.ndk = 25b
android.sdk_path = /usr/local/lib/android/sdk
android.skip_update = True

# Supported architecture
android.archs = arm64-v8a
android.allow_backup = True

# Native Vosk libraries
android.add_libs_arm64_v8a = libs/arm64-v8a/*.so

# Automatically accept SDK licences
android.accept_sdk_license = True

[buildozer]

log_level = 2
warn_on_root = 1