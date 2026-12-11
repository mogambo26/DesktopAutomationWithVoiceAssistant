"""The 3D dashboard: a WebGL/HTML front-end hosted in QtWebEngine and bridged to the Python engine with QWebChannel.

Why a web front-end?  Qt Widgets cannot run shaders; Chromium runs them on your GPU at 60 fps, which is what gives the
liquid 3D core, scroll-driven motion and kinetic typography.  If QtWebEngine isn't installed, app.py falls back to the
classic widget dashboard automatically.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from collections import deque
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Qt, QUrl, Signal, Slot
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

from ..platform_win import win

WEB_DIR = Path(__file__).resolve().parents[1] / "web"


def webengine_available() -> bool:
    try:
        from PySide6.QtWebChannel import QWebChannel  # noqa: F401
        from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
        return True
    except Exception:
        return False


def _make_page_class():
    from PySide6.QtWebEngineCore import QWebEnginePage

    class Page(QWebEnginePage):
        """Collects JavaScript errors so problems in the front-end are visible in the log (and in tests)."""
        errors: list = []

        def javaScriptConsoleMessage(self, level, message, line, source):
            if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
                self.errors.append(f"{source.split('/')[-1]}:{line}: {message}")
                import logging
                logging.getLogger("sutradhar.web").error("JS %s:%s %s", source, line, message)
    return Page


class Backend(QObject):
    """Everything the page may call (slots) and everything it may hear (the `event` signal, JSON)."""
    event = Signal(str, str)                      # name, json payload

    def __init__(self, dash: "WebDashboard"):
        super().__init__()
        self.d = dash

    @Slot(str)
    def submit(self, text: str):
        self.d.submit.emit(text)

    @Slot(str)
    def answer(self, value: str):
        self.d.answer.emit(value)

    @Slot(str, str)
    def navigate(self, page: str, _x: str = ""):
        pass

    @Slot(str, str)
    def setting(self, key: str, value_json: str):
        self.d.set_setting(key, json.loads(value_json))

    @Slot()
    def pageReady(self):
        self.d.page_ready()

    @Slot(result=str)
    def snapshot(self) -> str:
        return json.dumps(self.d.snapshot())

    @Slot(str)
    def action(self, name: str):
        self.d.action(name)

    @Slot(str, str)
    def call(self, name: str, arg_json: str):
        self.d.call(name, json.loads(arg_json or "null"))


class WebDashboard(QWidget):
    engine_event = Signal(str, dict)
    ocr_checked = Signal(dict)
    submit = Signal(str)
    answer = Signal(str)
    settings_changed = Signal()
    exit_requested = Signal()
    orb_visibility = Signal(bool)
    pins_changed = Signal()
    attach_requested = Signal(str)
    listen_requested = Signal()
    stop_requested = Signal()
    open_path = Signal(str, bool)
    test_voice = Signal()
    test_microphone = Signal()
    set_gemini_key = Signal()

    def __init__(self, engine):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.engine, self.settings = engine, engine.settings
        self.lang, self.level = "en", 0.0
        self._online = not self.settings["force_offline"]
        self._ready = False
        self._pending = deque(maxlen=256)
        self._checking_ocr = False
        self.ocr_checked.connect(self._show_ocr_result, Qt.QueuedConnection)
        self.engine_event.connect(self.on_event, Qt.QueuedConnection)
        scr = QApplication.primaryScreen().availableGeometry()
        w, h = min(1120, int(scr.width() * 0.74)), min(720, int(scr.height() * 0.80))
        self.setMinimumSize(720, 520)
        self.resize(w, h)
        self.move(scr.center().x() - w // 2, scr.center().y() - h // 2)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self.view = None
        self._drag = None
        self._commands = None
        self._sys = QTimer(self)
        self._sys.timeout.connect(self._push_system)
        self._sys.start(2000)

    def showEvent(self, event):
        super().showEvent(event)
        if self.view is None:
            self._start_webview()

    def _start_webview(self):
        from PySide6.QtWebChannel import QWebChannel
        from PySide6.QtWebEngineCore import QWebEngineSettings
        from PySide6.QtWebEngineWidgets import QWebEngineView

        self.view = QWebEngineView(self)
        Page = _make_page_class()
        self.page_obj = Page(self.view)
        self.page_obj.errors = []
        self.view.setPage(self.page_obj)
        s = self.view.settings()
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        s.setAttribute(QWebEngineSettings.WebGLEnabled, True)
        s.setAttribute(QWebEngineSettings.Accelerated2dCanvasEnabled, True)
        self.view.page().setBackgroundColor(Qt.black)
        self._layout.addWidget(self.view)
        self.backend = Backend(self)
        self.channel = QWebChannel(self.view.page())
        self.channel.registerObject("backend", self.backend)
        self.view.page().setWebChannel(self.channel)
        self.load_error = QLabel("The dashboard could not load. Restart using start_sutradhar.bat --classic.")
        self.load_error.setWordWrap(True)
        self.load_error.setAlignment(Qt.AlignCenter)
        self.close_error = QPushButton("Close dashboard")
        self.close_error.clicked.connect(self.hide)
        self._layout.addWidget(self.load_error)
        self._layout.addWidget(self.close_error)
        self.load_error.hide()
        self.close_error.hide()
        self.view.loadStarted.connect(lambda: setattr(self, "_ready", False))
        self.view.loadFinished.connect(self._loaded)
        self.view.load(QUrl.fromLocalFile(str(WEB_DIR / "index.html")))

    # ------------------------------------------------------------------ python -> page
    def push(self, event: str, /, **data):
        if not self._ready:
            self._pending.append((event, data))
            return
        self.backend.event.emit(event, json.dumps(data, ensure_ascii=False, default=str))

    def _loaded(self, ok: bool):
        self.view.setVisible(ok)
        self.load_error.setVisible(not ok)
        self.close_error.setVisible(not ok)
        if not ok:
            self._ready = False
            self._pending.clear()
            logging.getLogger(__name__).error("Dashboard failed to load %s", WEB_DIR / "index.html")

    def page_ready(self):
        # Chromium can finish navigation before JavaScript has connected QWebChannel.
        self._ready = True
        while self._pending:
            event, data = self._pending.popleft()
            self.push(event, **data)

    # the same API surface as the classic dashboard, so app.py can wire either
    def set_reply_lang(self, lang: str):
        self.lang = lang if lang in ("en", "hi", "mr") else "en"
        self.push("lang", lang=self.lang)

    def push_level(self, v: float):
        self.level = max(self.level * 0.8, v)
        if self._ready and self.isVisible():
            self.push("level", v=round(v, 3))

    def set_recording(self, on: bool):
        self.push("recording", on=on)

    def add_history(self, e: dict):
        self.push("history", entry=e)

    def show_page(self, key: str):
        self.push("page", page=key)
        self.show()
        self.raise_()
        self.activateWindow()

    FORWARD = {"state", "transcript", "contract", "confirm", "question", "result", "plan", "step", "done", "countdown", "cancelled",
               "streaming", "translation", "translation_clear", "teaching", "file_attached", "file_ready"}

    @Slot(str, dict)
    def on_event(self, event: str, data: dict | None = None, **kw):
        """Forward a queued engine event on the GUI thread."""
        if event in self.FORWARD:
            self.push(event, **(data or kw))

    def set_online(self, online: bool):
        self._online = online

    def _push_system(self):
        if not self.isVisible():
            return
        import psutil
        try:
            disk = psutil.disk_usage("C:\\" if os.name == "nt" else "/").percent
        except Exception:
            disk = 0
        b = win.battery_status()
        self.push("system", cpu=psutil.cpu_percent(), ram=psutil.virtual_memory().percent, disk=disk,
                  bat=b.percent if b else -1, online=self._online, learn=bool(self.settings["learn_enabled"]))

    # ------------------------------------------------------------------ page -> python
    def snapshot(self) -> dict:
        s = self.settings
        keys = ["ui_lang", "voice_gender", "voice_style", "voice_rate", "voice_pitch", "voice_volume", "speak_mode", "tts_mode", "earcons",
                "tts_enabled", "stt_mode", "whisper_model", "wake_enabled", "recognition_enabled", "wake_detector", "cloud_ai", "learn_enabled", "learn_activity", "user_name",
                "persona_style", "reduce_motion", "translate_target", "translate_engine", "recorder_app", "workspace",
                "ollama_enabled", "allow_shell", "home_city", "autostart", "api_enabled", "mic_warm_seconds", "end_silence", "ghost_delay"]
        ins = self.engine.learn.insights()
        return {"commands": self._command_table(), "settings": {k: s[k] for k in keys}, "history": self.engine.store.history.items[-40:], "insights": ins,
                "notes": self.engine.store.notes.items[-20:], "online": self._online,
                "current_file": self.engine.context.get("current_file"), "lang": self.lang}

    def _command_table(self) -> dict:
        if self._commands is None:
            from ..i18n import strings as st
            from ..nlu.parser import example_phrases
            self._commands = {lang: {i: {"title": st.echo_template(i, lang), "phrases": ph} for i, ph in example_phrases(lang).items()}
                              for lang in ("en", "hi", "mr")}
        return self._commands

    def set_setting(self, key: str, value):
        from ..core.store import DEFAULTS
        editable = {'ui_lang','voice_gender','voice_style','voice_rate','voice_pitch','voice_volume','speak_mode',
                    'tts_mode','earcons','stt_mode','wake_enabled','recognition_enabled','wake_detector','cloud_ai',
                    'learn_enabled','learn_activity','user_name','persona_style','reduce_motion','translate_target',
                    'translate_engine','home_city','autostart','api_enabled'}
        if key not in editable or type(value) is not type(DEFAULTS[key]):
            return
        self.settings[key] = value
        self.settings_changed.emit()

    def _check_ocr(self):
        if self._checking_ocr:
            return
        self._checking_ocr = True

        def run():
            from ..core.screenocr import check_ocr
            try:
                result = {"ok": True, "detail": check_ocr()}
            except Exception as exc:
                result = {"ok": False, "detail": str(exc)}
            self.ocr_checked.emit(result)

        threading.Thread(target=run, name="check-ocr", daemon=True).start()

    @Slot(dict)
    def _show_ocr_result(self, result):
        self._checking_ocr = False
        self.push("ocr_check", **result)

    def action(self, name: str):
        {"check_ocr": self._check_ocr, "exit": self.exit_requested.emit, "hide": self.hide, "listen": self.listen_requested.emit, "stop": self.stop_requested.emit,
         "minimize": self.showMinimized, "maximize": lambda: self.showNormal() if self.isMaximized() else self.showMaximized(),
         "hide_orb": lambda: self.orb_visibility.emit(False), "show_orb": lambda: self.orb_visibility.emit(True),
         "wipe_learning": lambda: (self.engine.learn.forget_all(), self.push("insights", insights=self.engine.learn.insights())),
         "pick_file": self._pick_file, "pick_folder": self._pick_folder}.get(name, lambda: None)()

    def call(self, name: str, arg):
        if name == "drag_start":
            self._drag = self.cursor().pos() - self.frameGeometry().topLeft()
        elif name == "drag_move" and self._drag is not None and not self.isMaximized():
            from . import clamp_widget
            self.move(clamp_widget(self, self.cursor().pos() - self._drag))
        elif name == "drag_end":
            self._drag = None
        elif name == "forget_phrase":
            self.engine.learn.forget_phrase(arg)
            self.push("insights", insights=self.engine.learn.insights())
        elif name == "attach":
            self.attach_requested.emit(arg)
        elif name == "attach_blob":                    # a file dropped onto the page: keep a copy in Documents/Sutradhar/Uploads
            import base64
            from ..platform_win import win
            up = win.known_folder("documents") / "Sutradhar" / "Uploads"
            up.mkdir(parents=True, exist_ok=True)
            dest = up / Path(arg["name"]).name
            i = 1
            while dest.exists():
                dest = up / f"{Path(arg['name']).stem}_{i}{Path(arg['name']).suffix}"
                i += 1
            dest.write_bytes(base64.b64decode(arg["data"]))
            self.attach_requested.emit(str(dest))
        elif name == "open_path":
            self.open_path.emit(arg["path"], bool(arg["folder"]))
        elif name == "test_microphone":
            self.test_microphone.emit()
        elif name == "set_gemini_key":
            self.set_gemini_key.emit()
        elif name == "test_voice":
            self.test_voice.emit()
        elif name == "copy_console_token":
            QApplication.clipboard().setText(self.settings["api_token"])
            self.push("result", ok=True, message="Local API token copied.", lang=self.lang)
        elif name == "open_browser_console":
            if not self.settings["api_enabled"]:
                self.push("result", ok=False, message="Enable the browser console first.", lang=self.lang)
                return
            import webbrowser
            webbrowser.open(f'http://127.0.0.1:{int(self.settings["api_port"])}/')

    def _pick_file(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Choose a file")
        if f:
            self.attach_requested.emit(f)

    def _pick_folder(self):
        from PySide6.QtWidgets import QFileDialog
        d = QFileDialog.getExistingDirectory(self, "Project folder", self.settings["workspace"] or str(Path.home()))
        if d:
            self.settings["workspace"] = d
            self.push("workspace", path=d)

    def dragEnterEvent(self, e):
        e.acceptProposedAction()
