import json
import threading
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import StringProperty, ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex


APP_BG = "#10101A"
PANEL = "#191929"
PANEL_2 = "#22223A"
PURPLE = "#8B5CF6"
BLUE = "#38BDF8"
TEXT = "#F4F2FF"
MUTED = "#A6A3BD"
USER_BUBBLE = "#34305A"
AI_BUBBLE = "#20243A"


class ChatBubble(BoxLayout):
    def __init__(self, role, content, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None,
                         padding=(dp(12), dp(9)), spacing=dp(4), **kwargs)
        self.bind(minimum_height=self.setter("height"))
        is_user = role == "user"
        title = "شما" if is_user else "ZWS AI"
        color = USER_BUBBLE if is_user else AI_BUBBLE

        heading = Label(
            text=f"[b]{title}[/b]", markup=True,
            color=get_color_from_hex(PURPLE if is_user else BLUE),
            font_size="12sp", size_hint_y=None, height=dp(20),
            halign="right", valign="middle", text_size=(Window.width - dp(70), None)
        )
        body = Label(
            text=content, color=get_color_from_hex(TEXT), font_size="15sp",
            size_hint_y=None, halign="right", valign="middle",
            text_size=(Window.width - dp(76), None)
        )
        body.bind(texture_size=lambda widget, size: setattr(widget, "height", size[1] + dp(5)))
        self.add_widget(heading)
        self.add_widget(body)
        self.canvas.before.clear()
        from kivy.graphics import Color, RoundedRectangle
        with self.canvas.before:
            Color(*get_color_from_hex(color))
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size


class ZWSAIApp(App):
    status_text = StringProperty("آماده")
    messages = ListProperty([])

    def build(self):
        self.title = "ZWS Ai"
        Window.clearcolor = get_color_from_hex(APP_BG)
        self.config_path = Path(self.user_data_dir) / "settings.json"
        self.history_path = Path(self.user_data_dir) / "history.json"
        self.settings = self.load_settings()
        self.messages = self.load_history()

        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))

        header = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8))
        brand = BoxLayout(orientation="vertical", spacing=0)
        brand.add_widget(Label(text="[b]ZWS Ai[/b]", markup=True, color=get_color_from_hex(TEXT),
                               font_size="22sp", halign="right", valign="middle"))
        brand.add_widget(Label(text="دستیار هوشمند شما", color=get_color_from_hex(MUTED),
                               font_size="11sp", halign="right"))
        header.add_widget(brand)
        self.settings_btn = Button(text="⚙", size_hint_x=None, width=dp(48),
                                   background_normal="", background_color=get_color_from_hex(PANEL_2),
                                   color=get_color_from_hex(TEXT), font_size="20sp")
        self.settings_btn.bind(on_release=self.open_settings)
        header.add_widget(self.settings_btn)
        root.add_widget(header)

        self.status = Label(text=self.status_text, size_hint_y=None, height=dp(22),
                            color=get_color_from_hex(MUTED), font_size="11sp", halign="right")
        root.add_widget(self.status)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.chat_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(9), padding=(0, dp(4)))
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.scroll.add_widget(self.chat_box)
        root.add_widget(self.scroll)

        if not self.messages:
            self.add_message("assistant", "سلام! من ZWS Ai هستم. چه کاری می‌تونم برات انجام بدم؟")
        else:
            for item in self.messages:
                self.chat_box.add_widget(ChatBubble(item["role"], item["content"]))

        composer = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(8))
        self.send_btn = Button(text="ارسال", size_hint_x=None, width=dp(76),
                               background_normal="", background_color=get_color_from_hex(PURPLE),
                               color=(1, 1, 1, 1), bold=True)
        self.send_btn.bind(on_release=self.send_message)
        self.input = TextInput(
            hint_text="پیامت رو بنویس…", multiline=True, font_size="15sp",
            foreground_color=get_color_from_hex(TEXT), hint_text_color=get_color_from_hex(MUTED),
            background_normal="", background_active="", background_color=get_color_from_hex(PANEL),
            cursor_color=get_color_from_hex(BLUE), padding=(dp(12), dp(15)),
            halign="right"
        )
        composer.add_widget(self.send_btn)
        composer.add_widget(self.input)
        root.add_widget(composer)

        self.refresh_chat()
        return root

    def load_settings(self):
        defaults = {
            "base_url": "https://openrouter.ai/api/v1/chat/completions",
            "model": "google/gemma-3-4b-it:free",
            "api_key": ""
        }
        try:
            if self.config_path.exists():
                defaults.update(json.loads(self.config_path.read_text(encoding="utf-8")))
        except Exception:
            pass
        return defaults

    def save_settings(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")

    def load_history(self):
        try:
            if self.history_path.exists():
                return json.loads(self.history_path.read_text(encoding="utf-8"))
        except Exception:
            pass
        return []

    def save_history(self):
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self.history_path.write_text(json.dumps(self.messages, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_message(self, role, content):
        item = {"role": role, "content": content}
        self.messages.append(item)
        self.chat_box.add_widget(ChatBubble(role, content))
        self.save_history()
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.1)

    def refresh_chat(self):
        self.chat_box.clear_widgets()
        for item in self.messages:
            self.chat_box.add_widget(ChatBubble(item["role"], item["content"]))

    def set_status(self, value):
        self.status_text = value
        self.status.text = value

    def send_message(self, *_):
        prompt = self.input.text.strip()
        if not prompt:
            return
        if not self.settings.get("api_key", "").strip():
            self.open_settings()
            self.set_status("برای اتصال، کلید API را در تنظیمات وارد کن.")
            return
        self.input.text = ""
        self.add_message("user", prompt)
        self.send_btn.disabled = True
        self.set_status("در حال دریافت پاسخ…")
        threading.Thread(target=self.request_ai, daemon=True).start()

    def request_ai(self):
        try:
            body = {
                "model": self.settings["model"],
                "messages": self.messages[-24:],
                "temperature": 0.7
            }
            data = json.dumps(body).encode("utf-8")
            req = Request(
                self.settings["base_url"].strip(),
                data=data,
                headers={
                    "Authorization": "Bearer " + self.settings["api_key"].strip(),
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://zws-ai.local",
                    "X-Title": "ZWS Ai"
                },
                method="POST"
            )
            with urlopen(req, timeout=60) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = result["choices"][0]["message"]["content"]
            if isinstance(answer, list):
                answer = "\n".join(x.get("text", "") for x in answer if isinstance(x, dict))
            Clock.schedule_once(lambda dt: self.finish_response(str(answer)))
        except HTTPError as e:
            try:
                detail = e.read().decode("utf-8")[:500]
            except Exception:
                detail = str(e)
            Clock.schedule_once(lambda dt: self.finish_response("خطای سرویس: " + detail))
        except (URLError, TimeoutError) as e:
            Clock.schedule_once(lambda dt: self.finish_response("اتصال برقرار نشد. اینترنت و آدرس API را بررسی کن.\n" + str(e)))
        except Exception as e:
            Clock.schedule_once(lambda dt: self.finish_response("پاسخ قابل پردازش نبود: " + str(e)))

    def finish_response(self, answer):
        self.add_message("assistant", answer)
        self.send_btn.disabled = False
        self.set_status("آماده")

    def open_settings(self, *_):
        panel = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(9))
        panel.add_widget(Label(text="[b]تنظیمات اتصال مدل[/b]", markup=True,
                               color=get_color_from_hex(TEXT), size_hint_y=None, height=dp(32)))
        url_input = TextInput(text=self.settings["base_url"], hint_text="API URL",
                              multiline=False, size_hint_y=None, height=dp(44))
        model_input = TextInput(text=self.settings["model"], hint_text="Model ID",
                                multiline=False, size_hint_y=None, height=dp(44))
        key_input = TextInput(text=self.settings["api_key"], hint_text="API Key",
                              password=True, multiline=False, size_hint_y=None, height=dp(44))
        panel.add_widget(Label(text="آدرس API", color=get_color_from_hex(MUTED), size_hint_y=None, height=dp(18)))
        panel.add_widget(url_input)
        panel.add_widget(Label(text="شناسه مدل", color=get_color_from_hex(MUTED), size_hint_y=None, height=dp(18)))
        panel.add_widget(model_input)
        panel.add_widget(Label(text="کلید API", color=get_color_from_hex(MUTED), size_hint_y=None, height=dp(18)))
        panel.add_widget(key_input)
        panel.add_widget(Label(
            text="کلید را با کسی به اشتراک نگذار. مدل رایگان ممکن است محدودیت مصرف داشته باشد.",
            color=get_color_from_hex(MUTED), font_size="11sp", size_hint_y=None, height=dp(34),
            halign="right"
        ))
        buttons = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        popup = Popup(title="ZWS Ai", content=panel, size_hint=(0.92, 0.78),
                      background_color=get_color_from_hex(PANEL), separator_color=get_color_from_hex(PURPLE))
        save = Button(text="ذخیره", background_normal="", background_color=get_color_from_hex(PURPLE))
        cancel = Button(text="بستن", background_normal="", background_color=get_color_from_hex(PANEL_2))
        def do_save(*_):
            self.settings = {
                "base_url": url_input.text.strip(),
                "model": model_input.text.strip(),
                "api_key": key_input.text.strip()
            }
            self.save_settings()
            popup.dismiss()
            self.set_status("تنظیمات ذخیره شد.")
        save.bind(on_release=do_save)
        cancel.bind(on_release=lambda *_: popup.dismiss())
        buttons.add_widget(save)
        buttons.add_widget(cancel)
        panel.add_widget(buttons)
        popup.open()


if __name__ == "__main__":
    ZWSAIApp().run()
