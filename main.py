from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import os
import ssl
import threading

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex as hexc

URL = "https://openrouter.ai/api/v1/chat/completions"
BG, CARD, FIELD = "#130B2B", "#231748", "#1D123D"
LILAC, PURPLE = "#C4A5FF", "#8B5CF6"
TEXT, MUTED = "#F5F0FF", "#A99BCB"
MODELS = ("openrouter/free",)  # default model
GREETING = "Hi! How can I help you today?"


def paint(widget, color, radius=18, border=None, alpha=1):
    """Rounded background that follows the widget."""
    with widget.canvas.before:
        Color(*hexc(color)[:3], alpha)
        rect = RoundedRectangle(radius=[dp(radius)])
        if border:
            Color(*hexc(border)[:3], 0.35)
        line = Line(width=1) if border else None

    def update(*_):
        rect.pos, rect.size = widget.pos, widget.size
        if line:
            line.rounded_rectangle = (*widget.pos, *widget.size, dp(radius))

    widget.bind(pos=update, size=update)


class GlassButton(ButtonBehavior, Widget):
    """Round glass button with a hand-drawn icon (no icon font needed)."""

    def __init__(self, icon, fill=None, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kwargs)
        self.icon, self.fill = icon, fill
        self.bind(pos=self.draw, size=self.draw, state=self.draw, disabled=self.draw)

    def draw(self, *_):
        self.canvas.clear()
        cx, cy, u = self.center_x, self.center_y, dp(1)
        down = self.state == "down"
        with self.canvas:
            if self.fill:
                Color(*hexc(self.fill)[:3], 0.45 if self.disabled else 1)
            else:
                Color(1, 1, 1, 0.2 if down else 0.09)
            Ellipse(pos=self.pos, size=self.size)
            Color(1, 1, 1, 0.18)
            Line(circle=(cx, cy, self.width / 2), width=1)
            Color(1, 1, 1, 1)
            if self.icon == "send":
                Line(points=[cx, cy - 8 * u, cx, cy + 8 * u], width=1.4 * u)
                Line(points=[cx - 7 * u, cy + u, cx, cy + 8 * u,
                             cx + 7 * u, cy + u], width=1.4 * u)
            elif self.icon == "new":
                Line(points=[cx - 8 * u, cy, cx + 8 * u, cy], width=1.3 * u)
                Line(points=[cx, cy - 8 * u, cx, cy + 8 * u], width=1.3 * u)
            else:  # three dots
                for dy in (-7, 0, 7):
                    Ellipse(pos=(cx - 2 * u, cy + (dy - 2) * u), size=(4 * u, 4 * u))


def glass_button(text, action, color=CARD, **kwargs):
    button = Button(text=text, size_hint_y=None, height=dp(48), font_size=sp(15),
                    color=hexc(TEXT), background_normal="", background_down="",
                    background_color=(0, 0, 0, 0), shorten=True,
                    halign="center", valign="middle", **kwargs)
    button.bind(size=button.setter("text_size"))
    paint(button, color, 22, LILAC)
    button.bind(on_release=lambda *_: action())
    return button


class Bubble(BoxLayout):
    def __init__(self, role, content, **kwargs):
        super().__init__(size_hint_y=None, **kwargs)
        mine = role == "user"
        max_w = Window.width * 0.78 - dp(28)
        measure = CoreLabel(text=content, font_size=sp(15))
        measure.refresh()
        width = min(measure.texture.width + dp(2), max_w)
        body = Label(text=content, font_size=sp(15), color=hexc(TEXT),
                     size_hint=(None, None), width=width + dp(28),
                     text_size=(width + dp(28), None), halign="left",
                     padding=(dp(14), dp(11)))
        body.bind(texture_size=lambda w, s: (setattr(w, "height", s[1]),
                                             setattr(self, "height", s[1])))
        paint(body, PURPLE if mine else CARD, 20)
        if mine:
            self.add_widget(Widget())
        self.add_widget(body)
        if not mine:
            self.add_widget(Widget())
        self.opacity = 0
        Animation(opacity=1, duration=0.25).start(self)


class LoadingArt(Widget):
    """The loading picture with a moving progress bar."""
    progress = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.source = os.path.join(os.path.dirname(__file__), "presplash.png")
        self.bind(pos=self.draw, size=self.draw, progress=self.draw)

    def draw(self, *_):
        scale = min(self.width / 1080, self.height / 2340)
        x = self.center_x - 540 * scale
        y = self.center_y - 1170 * scale
        self.canvas.clear()
        with self.canvas:
            Color(1, 1, 1, 1)
            Rectangle(source=self.source, pos=(x, y),
                      size=(1080 * scale, 2340 * scale))
            Color(*hexc(LILAC))
            RoundedRectangle(pos=(x + 190 * scale, y + (2340 - 1577) * scale),
                             size=(max(1, 700 * scale * self.progress), 14 * scale),
                             radius=[7 * scale])


class Splash(ModalView):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(1, 1), auto_dismiss=False, background="",
                         background_color=hexc(BG), **kwargs)
        art = LoadingArt()
        self.add_widget(art)
        animation = Animation(progress=1, duration=1.4)
        animation.bind(on_complete=lambda *_: self.dismiss())
        animation.start(art)


class Pages:
    """Menu screens, mixed into the app."""

    def close_popup(self):
        if self.popup:
            self.popup.dismiss()
            self.popup = None

    def page(self, title, widgets):
        self.close_popup()
        panel = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        for widget in widgets:
            panel.add_widget(widget)
        panel.add_widget(Widget())
        panel.add_widget(glass_button("Close", self.close_popup))
        self.popup = Popup(title=title, content=panel, size_hint=(.94, .84),
                           background="", background_color=hexc(BG),
                           separator_color=hexc(PURPLE),
                           title_size=sp(18), title_color=hexc(TEXT))
        self.popup.open()

    def note(self, value):
        label = Label(text=value, color=hexc(MUTED), font_size=sp(13),
                      size_hint_y=None, height=dp(26),
                      halign="left", valign="bottom", padding=(dp(6), 0))
        label.bind(size=label.setter("text_size"))
        return label

    def field(self, value, secret=False):
        box = TextInput(text=value, multiline=False, password=secret,
                        password_mask="\u2022", font_size=sp(14),
                        size_hint_y=None, height=dp(52), padding=(dp(16), dp(17)),
                        background_normal="", background_active="",
                        background_color=(0, 0, 0, 0),
                        foreground_color=hexc(TEXT), cursor_color=hexc(LILAC))
        paint(box, FIELD, 18, LILAC)
        with box.canvas.before:
            Color(*hexc(TEXT))  # TextInput draws its text in the last color set
        Clock.schedule_once(lambda dt: setattr(box, "cursor", (0, 0)))
        return box

    def open_menu(self):
        self.page("Menu", [glass_button(name, action) for name, action in (
            ("My profile", self.show_profile), ("Chat history", self.show_history),
            ("Settings", self.show_settings), ("About", self.show_about))])

    def show_profile(self):
        name = self.field(self.settings["name"])

        def save():
            self.settings["name"] = name.text.strip() or "Guest user"
            save_json(self.config_path, self.settings)
            self.close_popup()

        self.page("My profile", [self.note("Your name"), name, glass_button("Save", save)])

    def show_history(self):
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        box.bind(minimum_height=box.setter("height"))
        for chat in self.chats:
            title = chat[0]["content"].replace("\n", " ")[:32]
            box.add_widget(glass_button(title, lambda c=chat: self.open_chat(c)))
        if not self.chats:
            box.add_widget(self.note("No chats yet."))
        scroll = ScrollView(size_hint_y=8)
        scroll.add_widget(box)

        def clear():
            self.chats = []
            save_json(self.history_path, self.chats)
            self.open_chat([])

        self.page("Chat history", [scroll, glass_button("Clear history", clear)])

    def show_settings(self):
        url = self.field(self.settings["base_url"])
        model = self.field(self.settings["model"])
        key = self.field(self.settings["api_key"], secret=True)

        def save():
            self.settings.update(base_url=url.text.strip() or URL,
                                 model=model.text.strip() or MODELS[0],
                                 api_key=key.text.strip())
            save_json(self.config_path, self.settings)
            self.status.text = "Saved"
            self.close_popup()

        self.page("Settings", [self.note("API URL"), url, self.note("Model ID"), model,
                               self.note("API key"), key, Widget(size_hint_y=None, height=dp(10)),
                               glass_button("Save", save, PURPLE)])

    def show_about(self):
        self.page("About", [self.note("ZWS Ai, your personal AI assistant.")])


def load_json(path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def ask(settings, history):
    """Return (answer, ok)."""
    ok = False
    try:
        system = {"role": "system", "content": "Always reply in English, in plain text."}
        body = {"model": settings["model"], "messages": [system] + history}
        req = Request(settings["base_url"], json.dumps(body).encode("utf-8"), {
            "Authorization": "Bearer " + settings["api_key"],
            "Content-Type": "application/json", "X-Title": "ZWS Ai"})
        try:
            import certifi  # fixes SSL errors on Android
            context = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            context = ssl.create_default_context()
        with urlopen(req, timeout=60, context=context) as response:
            result = json.loads(response.read().decode("utf-8"))
        answer = (result["choices"][0]["message"]["content"] or "").strip()
        ok = bool(answer)
        answer = answer or "The model sent an empty reply. Try again."
    except HTTPError as e:
        hints = {401: "Check your API key.", 429: "Free limit reached. Try later."}
        answer = f"Service error {e.code}. " + hints.get(e.code, "Try again.")
    except Exception as e:
        answer = f"Could not get a reply: {e}"
    return answer, ok


class ZWSAIApp(Pages, App):
    def build(self):
        self.title = "ZWS Ai"
        Window.clearcolor = hexc(BG)
        Window.softinput_mode = ""
        folder = Path(self.user_data_dir)
        self.config_path = folder / "settings.json"
        self.history_path = folder / "chats.json"
        self.settings = {"base_url": URL, "model": MODELS[0], "api_key": "", "name": "Guest user"}
        self.settings.update(load_json(self.config_path, {}))
        self.chats = load_json(self.history_path, [])
        self.messages = []
        self.busy_id = 0
        self.popup = None

        root = BoxLayout(orientation="vertical", spacing=dp(10),
                         padding=(dp(14), dp(38), dp(14), dp(14)))
        header = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        menu = GlassButton("menu", pos_hint={"center_y": .5})
        menu.bind(on_release=lambda *_: self.open_menu())
        brand = BoxLayout(orientation="vertical")
        brand.add_widget(Label(text="[b]ZWS Ai[/b]", markup=True,
                               font_size=sp(20), color=hexc(TEXT)))
        self.status = Label(text="Ready", font_size=sp(12), color=hexc(LILAC))
        brand.add_widget(self.status)
        new = GlassButton("new", pos_hint={"center_y": .5})
        new.bind(on_release=self.new_chat)
        for widget in (menu, brand, new):
            header.add_widget(widget)
        root.add_widget(header)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=0)
        self.chat = BoxLayout(orientation="vertical", size_hint_y=None,
                              spacing=dp(10), padding=(0, dp(8)))
        self.chat.bind(minimum_height=self.chat.setter("height"))
        self.scroll.add_widget(self.chat)
        root.add_widget(self.scroll)

        composer = BoxLayout(size_hint_y=None, height=dp(62), spacing=dp(6),
                             padding=(dp(6), dp(8)))
        paint(composer, FIELD, 31, LILAC)
        self.input = TextInput(hint_text="Message ZWS Ai", font_size=sp(15),
                               background_normal="", background_active="",
                               background_color=(0, 0, 0, 0),
                               foreground_color=hexc(TEXT),
                               hint_text_color=hexc(MUTED),
                               cursor_color=hexc(LILAC),
                               padding=(dp(14), dp(12)))
        self.send_btn = GlassButton("send", PURPLE, pos_hint={"center_y": .5})
        self.send_btn.bind(on_release=self.send_message)
        composer.add_widget(self.input)
        composer.add_widget(self.send_btn)
        root.add_widget(composer)
        Clock.schedule_once(lambda dt: self.refresh(), 0)
        self.box = root
        Clock.schedule_interval(self.fit_keyboard, 0.1)
        return root

    def on_start(self):
        Splash().open()

    def fit_keyboard(self, dt):
        height = Window.keyboard_height if self.input.focus else 0
        bottom = height + dp(10) if height else dp(14)
        if self.box.padding[3] != bottom:
            self.box.padding = [dp(14), dp(38), dp(14), bottom]
            self.scroll_down()

    def add_bubbles(self, role, content):
        # very tall labels can render black on phones, so split long replies
        while content:
            cut = len(content)
            if cut > 900:
                cut = max(content.rfind("\n", 0, 900), content.rfind(" ", 0, 900))
                cut = cut if cut > 0 else 900
            self.chat.add_widget(Bubble(role, content[:cut].strip()))
            content = content[cut:].strip()

    def refresh(self):
        self.chat.clear_widgets()
        self.add_bubbles("assistant", GREETING)
        for m in self.messages:
            self.add_bubbles(m["role"], m["content"])
        self.scroll_down()

    def scroll_down(self):
        def go(dt):
            self.scroll.scroll_y = 0 if self.chat.height > self.scroll.height else 1
        Clock.schedule_once(go, 0.1)

    def add_message(self, role, content):
        if not self.messages:
            self.chats.insert(0, self.messages)
        self.messages.append({"role": role, "content": content})
        save_json(self.history_path, self.chats)
        self.add_bubbles(role, content)
        self.scroll_down()

    def open_chat(self, messages):
        self.busy_id += 1  # ignore any reply still on the way
        self.messages = messages
        self.done()
        self.refresh()
        self.close_popup()

    def new_chat(self, *_):
        self.open_chat([])

    def send_message(self, *_):
        prompt = self.input.text.strip()
        if not prompt:
            return
        if not self.settings["api_key"]:
            self.status.text = "Add your API key first"
            self.show_settings()
            return
        self.input.text = ""
        self.add_message("user", prompt)
        self.send_btn.disabled = True
        self.status.text = "Thinking..."
        self.busy_id += 1
        threading.Thread(target=self.request_ai,
                         args=(self.busy_id, self.messages[-24:]),
                         daemon=True).start()

    def request_ai(self, request_id, history):
        answer, ok = ask(self.settings, history)
        Clock.schedule_once(lambda dt: self.finish(request_id, answer, ok))

    def finish(self, request_id, answer, ok):
        if request_id != self.busy_id:
            return
        self.done()
        if ok:
            self.add_message("assistant", answer)
        else:  # show errors, but don't save them into the chat history
            self.add_bubbles("assistant", answer)
            self.scroll_down()

    def done(self):
        self.send_btn.disabled = False
        self.status.text = "Ready"


if __name__ == "__main__":
    ZWSAIApp().run()
