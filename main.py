"""PDF Unlocker for Android.

Saves an unrestricted copy of a PDF you own or are authorized to modify.
It does not guess or crack passwords.
"""

import os
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from pypdf import PdfReader, PdfWriter


# Dark, high-contrast palette
BG = (0.055, 0.075, 0.11, 1)
PANEL = (0.09, 0.12, 0.17, 1)
PANEL_ALT = (0.12, 0.16, 0.22, 1)
ACCENT = (0.10, 0.78, 0.72, 1)
TEXT = (0.94, 0.97, 1, 1)
MUTED = (0.63, 0.70, 0.79, 1)
DANGER = (1.0, 0.38, 0.38, 1)

REQUEST_OPEN_PDF = 4101
REQUEST_SAVE_PDF = 4102
RESULT_OK = -1
UNLOCK_TEXT = "Remove PDF restrictions"


class WrongPassword(Exception):
    pass


def unlock_pdf(source, target, password=""):
    """Write a decrypted copy of source to target. source is never modified."""
    reader = PdfReader(source, strict=False)
    if reader.is_encrypted and not reader.decrypt(password):
        raise WrongPassword()
    writer = PdfWriter(clone_from=reader)
    with open(target, "wb") as output_file:
        writer.write(output_file)
    if PdfReader(target, strict=False).is_encrypted:
        raise RuntimeError("The output file is still encrypted.")


def copy_stream(source, target):
    while True:
        chunk = source.read(1024 * 1024)
        if not chunk:
            break
        target.write(chunk)


class AndroidFiles:
    """System file picker (Storage Access Framework). Needs no storage permission."""

    def __init__(self, on_opened, on_save_target, on_cancel):
        from android import activity
        from jnius import autoclass

        self.Intent = autoclass("android.content.Intent")
        self.OpenableColumns = autoclass("android.provider.OpenableColumns")
        self.activity = autoclass("org.kivy.android.PythonActivity").mActivity
        self.on_opened = on_opened
        self.on_save_target = on_save_target
        self.on_cancel = on_cancel
        activity.bind(on_activity_result=self._on_result)

    def _start(self, action, request_code, title=None):
        intent = self.Intent(action)
        intent.addCategory(self.Intent.CATEGORY_OPENABLE)
        intent.setType("application/pdf")
        if title:
            intent.putExtra(self.Intent.EXTRA_TITLE, title)
        self.activity.startActivityForResult(intent, request_code)

    def pick(self):
        self._start(self.Intent.ACTION_OPEN_DOCUMENT, REQUEST_OPEN_PDF)

    def save_as(self, name):
        self._start(self.Intent.ACTION_CREATE_DOCUMENT, REQUEST_SAVE_PDF, name)

    def _on_result(self, request_code, result_code, intent):
        if request_code not in (REQUEST_OPEN_PDF, REQUEST_SAVE_PDF):
            return
        uri = intent.getData() if result_code == RESULT_OK and intent else None
        # This runs on the Android UI thread, so hand over to the Kivy thread.
        if uri is None:
            callback = lambda _dt: self.on_cancel()
        elif request_code == REQUEST_OPEN_PDF:
            callback = lambda _dt: self.on_opened(uri)
        else:
            callback = lambda _dt: self.on_save_target(uri)
        Clock.schedule_once(callback, 0)

    def display_name(self, uri):
        try:
            cursor = self.activity.getContentResolver().query(uri, None, None, None, None)
            try:
                if cursor.moveToFirst():
                    index = cursor.getColumnIndex(self.OpenableColumns.DISPLAY_NAME)
                    if index >= 0:
                        return cursor.getString(index)
            finally:
                cursor.close()
        except Exception:
            pass
        return "document.pdf"

    def open_uri(self, uri, mode):
        """Return a normal Python file object for a content URI."""
        descriptor = self.activity.getContentResolver().openFileDescriptor(
            uri, "r" if mode == "rb" else "wt")
        if descriptor is None:
            raise RuntimeError("Android could not open the file.")
        return os.fdopen(descriptor.detachFd(), mode)


class RoundedPanel(BoxLayout):
    """A simple rounded card drawn behind its contents."""
    bg_color = ListProperty(PANEL)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.padding = dp(16)
        self.spacing = dp(10)
        with self.canvas.before:
            self._color = Color(*self.bg_color)
            self._shape = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])
        self.bind(pos=self._update_shape, size=self._update_shape, bg_color=self._update_color)

    def _update_shape(self, *_):
        self._shape.pos = self.pos
        self._shape.size = self.size

    def _update_color(self, *_):
        self._color.rgba = self.bg_color


class PillButton(Button):
    button_color = ListProperty(ACCENT)
    text_color = ListProperty(BG)

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", self.text_color)
        kwargs.setdefault("bold", True)
        super().__init__(**kwargs)
        with self.canvas.before:
            self._color_instruction = Color(*self.button_color)
            self._rounded = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
        self.bind(pos=self._update, size=self._update, button_color=self._update_color)

    def _update(self, *_):
        self._rounded.pos = self.pos
        self._rounded.size = self.size

    def _update_color(self, *_):
        self._color_instruction.rgba = self.button_color


class PDFUnlockerScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.files = None
        self.file_title = ""
        self.padding = [dp(20), dp(22), dp(20), dp(18)]
        self.spacing = dp(14)
        self.selected_path = ""
        Window.clearcolor = BG

        # Header
        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(76), spacing=dp(4))
        title = Label(text="PDF Unlocker", color=TEXT, bold=True, font_size="27sp",
                      halign="left", valign="middle", size_hint_y=None, height=dp(39))
        title.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        subtitle = Label(text="PDF PROTECTION MANAGER", color=ACCENT, font_size="11sp",
                         bold=True, halign="left", valign="middle", size_hint_y=None, height=dp(22))
        subtitle.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        header.add_widget(title)
        header.add_widget(subtitle)
        self.add_widget(header)

        # Selected file card
        file_card = RoundedPanel(orientation="vertical", size_hint_y=None, height=dp(145))
        top = BoxLayout(size_hint_y=None, height=dp(25), spacing=dp(8))
        file_heading = Label(text="SELECTED DOCUMENT", color=MUTED, bold=True, font_size="11sp",
                             halign="left", valign="middle")
        file_heading.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        self.file_state = Label(text="NO FILE", color=ACCENT, bold=True, font_size="10sp",
                                halign="right", valign="middle")
        self.file_state.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        top.add_widget(file_heading)
        top.add_widget(self.file_state)
        file_card.add_widget(top)

        self.file_name = Label(text="No PDF selected", color=TEXT, font_size="17sp", bold=True,
                               halign="left", valign="middle", shorten=True, shorten_from="right")
        self.file_name.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        file_card.add_widget(self.file_name)
        self.file_path = Label(text="Choose a PDF file from your device", color=MUTED,
                               font_size="12sp", halign="left", valign="middle", shorten=True)
        self.file_path.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        file_card.add_widget(self.file_path)
        self.add_widget(file_card)

        self.pick_button = PillButton(text="＋   Select PDF file", size_hint_y=None, height=dp(52),
                                      button_color=PANEL_ALT, text_color=TEXT, font_size="15sp")
        self.pick_button.bind(on_release=self.pick_file)
        self.add_widget(self.pick_button)

        # Password section
        pass_card = RoundedPanel(orientation="vertical", size_hint_y=None, height=dp(112))
        pass_title = Label(text="PDF PASSWORD (IF REQUIRED)", color=MUTED, font_size="11sp",
                           bold=True, halign="left", valign="middle", size_hint_y=None, height=dp(22))
        pass_title.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        pass_card.add_widget(pass_title)
        self.password_input = TextInput(
            hint_text="Enter the password to open the PDF",
            password=True, multiline=False, size_hint_y=None, height=dp(48),
            font_size="14sp", foreground_color=TEXT, hint_text_color=MUTED,
            cursor_color=ACCENT, background_normal="", background_active="",
            background_color=PANEL_ALT, padding=[dp(13), dp(13), dp(13), dp(10)]
        )
        pass_card.add_widget(self.password_input)
        self.add_widget(pass_card)

        # Action
        self.unlock_button = PillButton(text=UNLOCK_TEXT, size_hint_y=None,
                                        height=dp(56), font_size="16sp", button_color=ACCENT,
                                        text_color=BG)
        self.unlock_button.bind(on_release=self.unlock)
        self.add_widget(self.unlock_button)

        # Status panel expands to use remaining space
        status_card = RoundedPanel(orientation="vertical", bg_color=PANEL, size_hint_y=1)
        status_title = Label(text="OPERATION STATUS", color=MUTED, bold=True, font_size="11sp",
                             halign="left", valign="middle", size_hint_y=None, height=dp(22))
        status_title.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        status_card.add_widget(status_title)
        self.status = Label(text="Ready when you are.\nSelect a PDF to get started.",
                            color=TEXT, font_size="14sp", halign="left", valign="top")
        self.status.bind(size=lambda obj, val: setattr(obj, "text_size", (val[0], None)))
        status_card.add_widget(self.status)
        self.add_widget(status_card)

        footer = Label(text="Only process PDF files you own or are authorized to modify.",
                       color=MUTED, font_size="10sp", size_hint_y=None, height=dp(20),
                       halign="center", valign="middle")
        footer.bind(size=lambda obj, val: setattr(obj, "text_size", val))
        self.add_widget(footer)

    def _cache(self, name):
        return os.path.join(App.get_running_app().user_data_dir, name)

    def start_android(self):
        try:
            self.files = AndroidFiles(self._on_opened, self._on_save_target, self._on_cancel)
        except Exception as exc:
            self._set_status("File access could not start:\n" + str(exc), error=True)

    def pick_file(self, *_):
        if not self.files:
            self._set_status("File selection works only in the Android app.", error=True)
            return
        try:
            self.files.pick()
        except Exception as exc:
            self._set_status("Could not open the file picker:\n" + str(exc), error=True)

    def _reset_file(self):
        self.selected_path = ""
        self.password_input.text = ""
        self.file_name.text = "No PDF selected"
        self.file_path.text = "Choose a PDF file from your device"
        self.file_state.text = "NO FILE"

    def _on_cancel(self):
        self._set_status("Cancelled.")

    def _set_busy(self, busy):
        self.unlock_button.disabled = busy
        self.pick_button.disabled = busy
        self.unlock_button.text = "Processing..." if busy else UNLOCK_TEXT

    def _run(self, work, *args):
        self._set_busy(True)
        self._set_status("Working. Please wait...")
        threading.Thread(target=self._guard, args=(work,) + args, daemon=True).start()

    def _guard(self, work, *args):
        try:
            done = work(*args)
        except WrongPassword:
            done = lambda: self._set_status(
                "Wrong or missing password. Enter the correct password and try again.", error=True)
        except Exception as exc:
            message = "Operation failed:\n{}: {}".format(type(exc).__name__, exc)
            done = lambda: self._set_status(message, error=True)
        finally:
            if platform == "android":
                from jnius import detach
                detach()

        def update(_dt):
            self._set_busy(False)
            done()
        Clock.schedule_once(update, 0)

    def _on_opened(self, uri):
        self._reset_file()
        name = self.files.display_name(uri)
        source = self.files.open_uri
        self._run(self._import, source, uri, name)

    def _import(self, open_uri, uri, name):
        path = self._cache("input.pdf")
        with open_uri(uri, "rb") as source, open(path, "wb") as target:
            copy_stream(source, target)

        def done():
            self.selected_path = path
            self.file_title = name
            self.file_name.text = name
            self.file_path.text = "{:.1f} MB".format(os.path.getsize(path) / 1048576)
            self.file_state.text = "PDF READY"
            self._set_status("PDF selected. Enter its password if it has one, then tap " + UNLOCK_TEXT + ".")
        return done

    def unlock(self, *_):
        if not self.selected_path:
            self._set_status("Select a PDF file first.", error=True)
            return
        self._run(self._unlock, self.selected_path, self.password_input.text)

    def _unlock(self, path, password):
        unlock_pdf(path, self._cache("output.pdf"), password)

        def done():
            self._set_status("Unlocked. Choose where to save the new copy.")
            self.files.save_as(os.path.splitext(self.file_title)[0] + "_unlocked.pdf")
        return done

    def _on_save_target(self, uri):
        self._run(self._export, uri)

    def _export(self, uri):
        with open(self._cache("output.pdf"), "rb") as source, self.files.open_uri(uri, "wb") as target:
            copy_stream(source, target)
        # Do not keep decrypted or private copies inside the app.
        for name in ("input.pdf", "output.pdf"):
            try:
                os.remove(self._cache(name))
            except OSError:
                pass

        def done():
            self._reset_file()
            self._set_status("Success!\nThe unrestricted copy was saved. Your original file is unchanged.")
            self.status.color = ACCENT
        return done

    def _set_status(self, message, error=False):
        self.status.text = message
        self.status.color = DANGER if error else TEXT


class PDFUnlockerApp(App):
    def build(self):
        self.title = "PDF Unlocker"
        Window.softinput_mode = "below_target"
        return PDFUnlockerScreen()

    def on_start(self):
        if platform == "android":
            self.root.start_android()


if __name__ == "__main__":
    PDFUnlockerApp().run()
