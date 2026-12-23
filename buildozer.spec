
[app]
title = PDF Unlocker
package.name = pdfunlocker
package.domain = org.pdfunlocker

source.dir = .
source.include_exts = py,kv,png,jpg,atlas,ttf,txt,md
version = 1.2.0

requirements = python3,kivy,pypdf==5.9.0,pycryptodome,pyjnius

orientation = portrait
fullscreen = 0

android.api = 33
android.minapi = 23
android.ndk = 25b
android.build_tools_version = 35.0.0
android.accept_sdk_license = True
android.skip_update = False
android.archs = arm64-v8a,armeabi-v7a
android.allow_backup = False

p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
