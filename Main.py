from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup
from kivy.properties import StringProperty
from kivy.clock import Clock
from kivy.core.window import Window
import os, threading
from pypdf import PdfReader, PdfWriter

COMMON_PASSWORDS = [
    "", "password", "123456", "1234", "admin",
    "12345", "12345678", "qwerty", "1234567890", "abc123"
]

class MainScreen(BoxLayout):
    selected_path = StringProperty("")

    def __init__(self, **kw):
        super().__init__(**kw)
        self.orientation = 'vertical'
        self.padding = 20
        self.spacing = 15
        Window.clearcolor = (0.95, 0.95, 0.95, 1)

        self.add_widget(Label(text="PDF Unlocker", font_size=28,
                              size_hint=(1, 0.12)))

        self.path_label = Label(text="No file selected",
                                size_hint=(1, 0.13), font_size=14)
        self.add_widget(self.path_label)

        btn_pick = Button(text="Select PDF", size_hint=(1, 0.18), font_size=18)
        btn_pick.bind(on_press=self.pick_file)
        self.add_widget(btn_pick)

        btn_run = Button(text="Unlock", size_hint=(1, 0.18), font_size=18)
        btn_run.bind(on_press=self.unlock)
        self.add_widget(btn_run)

        self.status = Label(text="Ready", size_hint=(1, 0.39), font_size=14)
        self.add_widget(self.status)

    def pick_file(self, *args):
        content = BoxLayout(orientation='vertical')
        start = '/storage/emulated/0/Download'
        if not os.path.exists(start):
            start = '/storage/emulated/0'
        fc = FileChooserListView(filters=['*.pdf'], path=start)
        content.add_widget(fc)
        btn = Button(text="Choose", size_hint=(1, 0.15))
        content.add_widget(btn)
        popup = Popup(title="Pick a PDF", content=content, size_hint=(0.95, 0.95))
        btn.bind(on_press=lambda x: self._on_pick(fc.selection, popup))
        popup.open()

    def _on_pick(self, selection, popup):
        if selection:
            self.selected_path = selection[0]
            self.path_label.text = os.path.basename(selection[0])
        popup.dismiss()

    def unlock(self, *args):
        if not self.selected_path:
            self.status.text = "Pick a PDF first"
            return
        self.status.text = "Working..."
        threading.Thread(target=self._do_unlock, daemon=True).start()

    def _do_unlock(self):
        try:
            src = self.selected_path
            out = os.path.splitext(src)[0] + "_unlocked.pdf"
            reader = PdfReader(src)

            if reader.is_encrypted:
                opened = False
                for pw in COMMON_PASSWORDS:
                    try:
                        if reader.decrypt(pw) != 0:
                            opened = True
                            break
                    except Exception:
                        continue
                if not opened:
                    self._set_status("Unknown password. Simple guesses failed.")
                    return

            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            with open(out, "wb") as f:
                writer.write(f)

            self._set_status("Saved:\n" + out)
        except Exception as e:
            self._set_status("Error: " + str(e))

    def _set_status(self, msg):
        Clock.schedule_once(lambda dt: setattr(self.status, 'text', msg), 0)


class PdfUnlockerApp(App):
    def build(self):
        return MainScreen()

if __name__ == "__main__":
    PdfUnlockerApp().run()
