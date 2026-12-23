# -*- coding: utf-8 -*-
"""PDF Unlocker for Android.

Creates a new, unrestricted copy of PDFs the user owns or is authorized to modify.
It does not attempt to guess or crack unknown passwords.
"""

import os
import threading
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from pypdf import PdfReader, PdfWriter

APP_TITLE = "PDF Unlocker"
REQUEST_OPEN_PDF = 4101
REQUEST_SAVE_PDF = 4102


class AndroidDocumentBridge:
    """Android Storage Access Framework integration (no broad storage permission)."""

    def __init__(self, app):
        self.app = app
        self.activity = None
        self.Intent = None

    def initialize(self):
        if platform != "android":
            return
        from android import activity
        from jnius import autoclass

        self.activity = activity
        self.Intent = autoclass("android.content.Intent")
        self.activity.bind(on_activity_result=self.on_activity_result)

    def choose_pdf(self):
        if platform != "android":
            self.app.set_status("برای انتخاب فایل، نسخه اندروید برنامه را اجرا کنید.")
            return
        intent = self.Intent(self.Intent.ACTION_OPEN_DOCUMENT)
        intent.addCategory(self.Intent.CATEGORY_OPENABLE)
        intent.setType("application/pdf")
        self.activity.startActivityForResult(intent, REQUEST_OPEN_PDF)

    def choose_output(self, suggested_name):
        if platform != "android":
            self.app.set_status("ذخیره‌سازی در این نسخه فقط روی اندروید فعال است.")
            return
        intent = self.Intent(self.Intent.ACTION_CREATE_DOCUMENT)
        intent.addCategory(self.Intent.CATEGORY_OPENABLE)
        intent.setType("application/pdf")
        intent.putExtra(self.Intent.EXTRA_TITLE, suggested_name)
        self.activity.startActivityForResult(intent, REQUEST_SAVE_PDF)

    def on_activity_result(self, request_code, result_code, intent):
        if request_code not in (REQUEST_OPEN_PDF, REQUEST_SAVE_PDF):
            return
        if result_code != -1 or intent is None:
            self.app.set_status("عملیات لغو شد.")
            return
        try:
            uri = intent.getData()
            if uri is None:
                raise RuntimeError("اندروید فایل معتبری برنگرداند.")
            if request_code == REQUEST_OPEN_PDF:
                self._copy_uri_to_cache(uri)
            else:
                self._copy_cache_to_uri(uri)
        except Exception as exc:
            self.app.set_status("خطای دسترسی به فایل: " + str(exc))

    def _copy_uri_to_cache(self, uri):
        resolver = self.activity.getContentResolver()
        stream = resolver.openInputStream(uri)
        if stream is None:
            raise RuntimeError("بازکردن فایل انتخاب‌شده ممکن نشد.")

        cache_path = os.path.join(self.app.user_data_dir, "selected_input.pdf")
        try:
            from jnius import jarray
            buffer = jarray("b")(64 * 1024)
            with open(cache_path, "wb") as target:
                while True:
                    count = stream.read(buffer)
                    if count == -1:
                        break
                    if count > 0:
                        # Java byte values are signed; mask to recover original bytes.
                        target.write(bytes((int(buffer[i]) & 255) for i in range(count)))
        finally:
            stream.close()

        if not os.path.isfile(cache_path) or os.path.getsize(cache_path) == 0:
            raise RuntimeError("فایل خالی است یا خوانده نشد.")

        self.app.input_path = cache_path
        self.app.input_label.text = "فایل انتخاب‌شده: " + str(uri.getLastPathSegment() or "PDF")
        self.app.set_status("فایل انتخاب شد. اگر برای بازشدن رمز دارد، رمز را وارد کن.")

    def _copy_cache_to_uri(self, uri):
        source_path = self.app.output_path
        if not source_path or not os.path.isfile(source_path):
            raise RuntimeError("فایل خروجی پیدا نشد.")

        resolver = self.activity.getContentResolver()
        stream = resolver.openOutputStream(uri)
        if stream is None:
            raise RuntimeError("ساخت فایل مقصد ممکن نشد.")
        try:
            with open(source_path, "rb") as source:
                while True:
                    chunk = source.read(64 * 1024)
                    if not chunk:
                        break
                    stream.write(bytearray(chunk))
            stream.flush()
        finally:
            stream.close()

        self.app.set_status("تمام شد؛ نسخه جدید و بدون محدودیت ذخیره شد. فایل اصلی دست‌نخورده ماند.")


class PDFUnlockerRoot(BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(orientation="vertical", padding=dp(18), spacing=dp(10), **kwargs)
        self.app = app

        self.add_widget(Label(
            text="[b]PDF Unlocker[/b]",
            markup=True, font_size="25sp",
            size_hint_y=None, height=dp(48)
        ))
        self.add_widget(Label(
            text="برداشتن محدودیت‌های PDF و ساخت یک نسخه جدید",
            font_size="14sp", size_hint_y=None, height=dp(34)
        ))

        app.input_label = Label(
            text="هنوز فایلی انتخاب نشده",
            halign="left", valign="middle",
            size_hint_y=None, height=dp(54)
        )
        app.input_label.bind(size=lambda obj, value: setattr(obj, "text_size", value))
        self.add_widget(app.input_label)

        pick = Button(text="انتخاب فایل PDF", size_hint_y=None, height=dp(50))
        pick.bind(on_release=lambda *_: app.pick_pdf())
        self.add_widget(pick)

        self.add_widget(Label(
            text="رمز بازشدن فایل (اگر دارد)",
            halign="left", size_hint_y=None, height=dp(28)
        ))
        app.password_input = TextInput(
            hint_text="اگر فایل بدون رمز باز می‌شود، خالی بگذار",
            password=True, multiline=False,
            size_hint_y=None, height=dp(50)
        )
        self.add_widget(app.password_input)

        unlock = Button(
            text="حذف محدودیت‌ها و ساخت PDF جدید",
            size_hint_y=None, height=dp(58)
        )
        unlock.bind(on_release=lambda *_: app.process_pdf())
        self.add_widget(unlock)

        app.status_label = Label(
            text="آماده",
            halign="left", valign="top",
            size_hint_y=1
        )
        app.status_label.bind(
            size=lambda obj, value: setattr(obj, "text_size", (value[0], None))
        )
        self.add_widget(app.status_label)

        self.add_widget(Label(
            text="این برنامه برای فایل‌هایی است که مالک آن‌ها هستی یا اجازه تغییرشان را داری. "
                 "رمز ناشناخته و قوی را نمی‌توان تضمینی بازیابی کرد.",
            font_size="11sp", size_hint_y=None, height=dp(58)
        ))


class PDFUnlockerApp(App):
    def build(self):
        self.title = APP_TITLE
        self.input_path = None
        self.output_path = None
        self.bridge = AndroidDocumentBridge(self)
        return PDFUnlockerRoot(self)

    def on_start(self):
        if platform == "android":
            try:
                self.bridge.initialize()
            except Exception as exc:
                self.set_status("راه‌اندازی دسترسی فایل اندروید ناموفق بود: " + str(exc))

    def set_status(self, message):
        def update(_dt):
            if hasattr(self, "status_label"):
                self.status_label.text = message
        Clock.schedule_once(update, 0)

    def pick_pdf(self):
        self.bridge.choose_pdf()

    def process_pdf(self):
        if not self.input_path or not os.path.isfile(self.input_path):
            self.set_status("اول یک فایل PDF انتخاب کن.")
            return
        password = self.password_input.text if hasattr(self, "password_input") else ""
        self.set_status("در حال بررسی فایل و ساخت نسخه جدید...")
        threading.Thread(
            target=self._process_worker,
            args=(self.input_path, password),
            daemon=True
        ).start()

    def _process_worker(self, source_path, password):
        try:
            reader = PdfReader(source_path, strict=False)

            if reader.is_encrypted:
                try:
                    result = reader.decrypt(password or "")
                except Exception as exc:
                    self.set_status("این نوع رمزگذاری پشتیبانی نشد: " + str(exc))
                    return

                if not result:
                    self.set_status(
                        "رمز پذیرفته نشد. اگر فایل برای بازشدن رمز می‌خواهد، "
                        "رمز صحیح را وارد کن. اگر فقط محدودیت کپی/چاپ دارد، رمز را خالی بگذار."
                    )
                    return

            writer = PdfWriter()
            # Clone the document instead of copying pages one-by-one. This preserves
            # more document structures (for example, outlines and document-level data).
            writer.clone_document_from_reader(reader)

            output_path = os.path.join(self.user_data_dir, "unlocked_output.pdf")
            with open(output_path, "wb") as output_file:
                writer.write(output_file)

            if not os.path.isfile(output_path) or os.path.getsize(output_path) < 10:
                raise RuntimeError("فایل خروجی ساخته نشد یا خالی است.")

            # Verify that the produced file can be reopened and is not encrypted.
            check = PdfReader(output_path, strict=False)
            if check.is_encrypted:
                raise RuntimeError("فایل خروجی هنوز رمزگذاری‌شده است.")

            self.output_path = output_path
            Clock.schedule_once(
                lambda _dt: self.bridge.choose_output("unlocked.pdf"), 0
            )

        except Exception as exc:
            self.set_status("پردازش ناموفق بود: {} — {}".format(type(exc).__name__, exc))


if __name__ == "__main__":
    PDFUnlockerApp().run()
