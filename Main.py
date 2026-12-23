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
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from pypdf import PdfReader, PdfWriter


# Dark, high-contrast palette
BG = (0.055, 0.075, 0.11, 1)
PANEL = (0.09, 0.12, 0.17, 1)
PANEL_ALT = (0.12, 0.16, 0.22, 1)
ACCENT = (0.10, 0.78, 0.72, 1)
TEXT = (0.94, 0.97, 1, 1)
MUTED = (0.63, 0.70, 0.79, 1)
DANGER = (1.0, 0.38, 0.38, 1)

COMMON_PASSWORDS = [
    "", "password", "123456", "1234", "admin", "12345",
    "12345678", "qwerty", "1234567890", "abc123"
]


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
        self.unlock_button = PillButton(text="Remove PDF restrictions", size_hint_y=None,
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

    def pick_file(self, *_):
        start = "/storage/emulated/0/Download"
        if not os.path.isdir(start):
            start = "/storage/emulated/0"
        chooser = FileChooserListView(path=start, filters=["*.pdf"], dirselect=False)
        body = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        body.add_widget(chooser)
        buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        cancel = Button(text="Cancel")
        choose = Button(text="Choose PDF", bold=True)
        buttons.add_widget(cancel)
        buttons.add_widget(choose)
        body.add_widget(buttons)
        popup = Popup(title="Choose a PDF", content=body, size_hint=(0.94, 0.9),
                      separator_color=ACCENT)
        cancel.bind(on_release=popup.dismiss)
        choose.bind(on_release=lambda *_: self._accept_file(chooser.selection, popup))
        popup.open()

    def _accept_file(self, selection, popup):
        if selection and os.path.isfile(selection[0]):
            path = selection[0]
            if not path.lower().endswith(".pdf"):
                self._set_status("Please select a PDF file.", error=True)
                return
            self.selected_path = path
            self.file_name.text = os.path.basename(path)
            self.file_path.text = path
            self.file_state.text = "PDF READY"
            self.file_state.color = ACCENT
            self._set_status("PDF selected. Enter its opening password if it has one, then tap Remove PDF restrictions.")
            popup.dismiss()

    def unlock(self, *_):
        if not self.selected_path:
            self._set_status("Select a PDF file first.", error=True)
            return
        self.unlock_button.disabled = True
        self.unlock_button.text = "Processing..."
        self._set_status("Working on your PDF. Please wait...")
        password = self.password_input.text
        path = self.selected_path
        threading.Thread(target=self._process_pdf, args=(path, password), daemon=True).start()

    def _process_pdf(self, src, supplied_password):
        try:
            reader = PdfReader(src)
            if reader.is_encrypted:
                passwords = [supplied_password] + [p for p in COMMON_PASSWORDS if p != supplied_password]
                opened = False
                for password in passwords:
                    try:
                        if reader.decrypt(password):
                            opened = True
                            break
                    except Exception:
                        continue
                if not opened:
                    self._finish("Could not open this PDF. Check the password. This app does not crack unknown passwords.", True)
                    return

            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)

            # Copy document metadata where possible.
            try:
                if reader.metadata:
                    metadata = {str(k): str(v) for k, v in reader.metadata.items() if v is not None}
                    if metadata:
                        writer.add_metadata(metadata)
            except Exception:
                pass

            root, ext = os.path.splitext(src)
            out = root + "_unlocked" + ext
            counter = 1
            while os.path.exists(out):
                out = f"{root}_unlocked_{counter}{ext}"
                counter += 1
            with open(out, "wb") as output_file:
                writer.write(output_file)
            self._finish("Success!\nA new unrestricted copy was saved as:\n" + out, False)
        except Exception as exc:
            self._finish("Could not process this PDF:\n" + str(exc), True)

    def _finish(self, message, error):
        def update(_dt):
            self.status.text = message
            self.status.color = DANGER if error else ACCENT
            self.unlock_button.disabled = False
            self.unlock_button.text = "Remove PDF restrictions"
        Clock.schedule_once(update, 0)

    def _set_status(self, message, error=False):
        self.status.text = message
        self.status.color = DANGER if error else TEXT


class PDFUnlockerApp(App):
    def build(self):
        self.title = "PDF Unlocker"
        return PDFUnlockerScreen()


if __name__ == "__main__":
    PDFUnlockerApp().run()
