[app]
title = PDF Unlocker
package.name = pdfunlocker
package.domain = org.example
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3,kivy,pypdf
orientation = portrait
fullscreen = 0
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.sdk = 24
android.accept_sdk_license = True
android.allow_backup = True
android.build_tools_version = 30.0.3

[buildozer]
log_level = 2
warn_on_root = 1
