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

# جلوگیری از آپدیت خودکار SDK به نسخه‌های پیش‌نمایش
android.skip_update = True
android.build_tools_version = 35.0.0

# شاخه پایدار python-for-android
p4a.branch = v2024.01.21

android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
