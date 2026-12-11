"""Application bootstrap: wires engine, voice, overlay, panel, dashboard, tray and hotkeys together."""
from __future__ import annotations

import logging
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QLockFile, QObject, QPoint, QPointF, QTimer, Signal, Qt, Slot
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLineEdit, QMenu, QSystemTrayIcon

from .core.engine import Engine
from .core.store import data_dir
from .i18n import strings as st
from .platform_win import win
from .ui.bridge import Bridge
from .ui.dashboard import Dashboard
from .ui.webdash import WebDashboard, webengine_available
from .ui.fx import ANIM
from .ui.hud import HudPanel
from .ui import clamp_widget
from .ui.logo import paint_logo
from .ui.orb import OrbWidget
from .ui.overlay import TranslateOverlay, exclude_capture
from .ui.theme import stylesheet
from .voice.service import VoiceService
from .voice.tts import Speaker


class Hotkeys(QObject):
    toggle = Signal()
    listen = Signal()
    emergency_stop = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings, self._listener = settings, None

    def start(self):
        try:
            from pynput import keyboard
            self._listener = keyboard.GlobalHotKeys({self.settings["hotkey_toggle"]: self.toggle.emit,
                                                     self.settings["hotkey_listen"]: self.listen.emit,
                                                     "<ctrl>+<alt>+<esc>": self.emergency_stop.emit})
            self._listener.daemon = True
            self._listener.start()
        except Exception:
            logging.getLogger("sutradhar").warning("global hotkeys unavailable")

    def stop(self):
        if self._listener:
            self._listener.stop()


def _tray_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    paint_logo(p, QPointF(32, 32), 30, QColor("#00E5FF"), 0.0, 0.2)
    p.end()
    return QIcon(pm)


class SutradharApp(QObject):
    network_status = Signal(bool, str)
    timer_alert = Signal()

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.engine = Engine(restore_reminders=False)
        s = self.engine.settings
        self.pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="cmd")
        self._net_probe = threading.Lock()
        self.network_status.connect(self._apply_net_status, Qt.QueuedConnection)
        self.bridge = Bridge(self.engine.bus)
        self.speaker = Speaker(s, self.engine.is_online)
        self.speaker.on_error = lambda error: self.engine.bus.emit("result", ok=False, message="Voice playback failed: " + error[:160] + ". Check Windows output device and volume.", lang=self.engine.reply_lang("en"))
        self.speaker.on_state = lambda active: self.engine.bus.emit("state", state="speaking" if active and self.engine.state == "idle" else self.engine.state)
        self.engine.speaker = self.speaker.speak
        self.engine.speaker_obj = self.speaker          # lets the wake loop know when TTS is playing
        self.voice = VoiceService(self.engine)
        self.engine.voice_service = self.voice

        self.orb = OrbWidget(s["accent"])
        self.orb.setWindowTitle("Sutradhar Assistant")
        self.hud = HudPanel(s, s["accent"])
        self.web_ui = webengine_available() and not s['classic_ui'] and os.environ.get('SUTRADHAR_CLASSIC') != '1'
        self.dash = WebDashboard(self.engine) if self.web_ui else Dashboard(self.engine)
        self.overlay = TranslateOverlay()
        self._connect()
        self._tray()
        self.timer_alert.connect(self._beep, Qt.QueuedConnection)
        self.engine.bus.on("timer_alert", self.timer_alert.emit)
        self.engine.scheduler.restore()
        self.hotkeys = Hotkeys(s)
        self.hotkeys.toggle.connect(self.toggle_hud)
        self.hotkeys.listen.connect(self.listen)
        self.hotkeys.emergency_stop.connect(self.cancel_current)
        self.hotkeys.start()

        self.show_assistant()
        app.screenRemoved.connect(lambda _screen: QTimer.singleShot(0, self._recover_orb_position))
        # Exclude only the click-through translation overlay from capture; excluding translucent/WebGL
        # desktop windows on Windows DWM causes compositor flickering during voice updates.
        self.engine.context["capture_excluded"] = False
        self.apply_settings()
        self.net_timer = QTimer()
        self.net_timer.timeout.connect(self._refresh_net)
        self.net_timer.start(6000)
        self._refresh_net()
        self.fg_timer = QTimer()                                  # remember the last window that wasn't Sutradhar
        self.fg_timer.timeout.connect(self._track_foreground)
        self.fg_timer.start(500)
        self._fg_ticks = 0
        self.habit_timer = QTimer()
        self.habit_timer.timeout.connect(lambda: self.pool.submit(self.engine.habit_tick))
        self.habit_timer.start(60_000)
        threading.Thread(target=self._warm_up, daemon=True, name="Sutradhar-Warmup").start()
        if s["ollama_enabled"]:
            self.pool.submit(self._start_local_ai, s["ollama_url"])


    # -------------------------------------------------------------- wiring
    def _connect(self):
        b, o, h, d = self.bridge, self.orb, self.hud, self.dash
        b.state.connect(o.set_state)
        b.state.connect(h.set_state)
        b.level.connect(o.set_level)
        b.transcript.connect(h.on_transcript)
        b.contract.connect(h.on_contract)
        b.confirm.connect(h.on_confirm)
        b.plan.connect(h.on_plan)
        b.step.connect(h.on_step)
        b.countdown.connect(h.on_countdown)
        b.done.connect(h.on_done)
        b.cancelled.connect(h.on_cancelled)
        b.result.connect(h.on_result)
        b.result.connect(lambda ok, m, l: h.refresh_memory(self.engine.memory.working))
        b.result.connect(lambda ok, m, l: (o.set_state("idle" if ok else "error") if not ok else None))
        b.result.connect(lambda ok, m, lang: d.set_reply_lang(lang) if self.engine.settings["ui_lang"] == "auto" else None)
        b.history.connect(d.add_history)
        b.notify.connect(lambda t, m: self.tray.showMessage(t, m, QSystemTrayIcon.Information, 8000))
        b.notify.connect(lambda *_: h.show_attention())
        b.show_commands.connect(lambda: self.dash.show_page("commands"))
        b.wake.connect(lambda: (o.set_state("listening"), h.show_attention() if not h.isVisible() else None))
        b.wake_status.connect(o.set_wake_status)
        b.wake_status.connect(self._show_wake_status)
        o.clicked.connect(self.toggle_hud)
        o.double_clicked.connect(self.listen)
        o.context_requested.connect(self._orb_menu)
        o.moved.connect(lambda p: self.engine.settings.__setitem__("orb_pos", [p.x(), p.y()]))
        h.submit.connect(self.run_text)
        self._system_jobs = {}
        h.system_control.connect(self.run_system_control)
        h.mic_clicked.connect(self.listen)
        h.stop_clicked.connect(self.cancel_current)
        h.confirm_clicked.connect(lambda yes: self.pool.submit(self.engine.confirm, yes))
        h.lang_changed.connect(self.set_lang)
        h.open_dashboard.connect(lambda: (self.hud.hide(), self.dash.show_page("home")))
        d.submit.connect(self.run_text)
        if self.web_ui:
            d.answer.connect(self._web_answer)
            d.attach_requested.connect(self._attach)
            d.listen_requested.connect(self.listen)
            d.stop_requested.connect(self.cancel_current)
            d.open_path.connect(self._open_path)
            d.test_microphone.connect(self.voice.test_microphone)
            d.set_gemini_key.connect(self._set_gemini_key)
            d.test_voice.connect(lambda: self.engine.speaker and self.engine.speaker(
                {"en": "Hello! I'm Sutradhar. How does this voice sound?", "hi": "नमस्ते! मैं सूत्रधार हूँ। यह आवाज़ कैसी लग रही है?",
                 "mr": "नमस्कार! मी सूत्रधार आहे. हा आवाज कसा वाटतो?"}[self.engine.reply_lang("en")], self.engine.reply_lang("en")))
            self.engine.bus.on("*", lambda name, data: d.engine_event.emit(name, data) if name in d.FORWARD else None)
        d.settings_changed.connect(self.apply_settings)
        d.pins_changed.connect(h.refresh_pinned)
        d.exit_requested.connect(self.quit)
        d.orb_visibility.connect(lambda vis: o.setVisible(vis))
        b.level.connect(d.push_level)
        b.question.connect(h.on_question)
        h.answer_clicked.connect(lambda v: self.pool.submit(self.engine.answer, v))
        h.browse_clicked.connect(self._browse)
        b.browse.connect(lambda kind, title: self._browse(kind, title))
        b.file_ready.connect(h.on_file_ready)
        h.open_path.connect(self._open_path)
        b.translation.connect(self._display_translation)
        b.translation_clear.connect(self.overlay.clear)
        b.file_attached.connect(h.on_file_attached)
        b.teaching.connect(h.on_teaching)
        o.file_dropped.connect(self._attach)
        h.file_dropped.connect(self._attach)
        b.recording.connect(o.set_recording)
        b.recording.connect(d.set_recording)
        b.show_page.connect(lambda page: (self.hud.hide(), d.show_page(page)))
        b.quit_request.connect(lambda: QTimer.singleShot(1800, self.quit))
        b.settings_changed.connect(self.apply_settings)

    @Slot()
    def _beep(self):
        QApplication.beep()

    def _display_translation(self, boxes, lang, size):
        self.overlay.show_boxes(boxes, lang, size)
        self.engine.context["capture_excluded"] = self.overlay.excluded

    def _tray(self):
        self.tray = QSystemTrayIcon(_tray_icon(), self.app)
        m = QMenu()
        m.addAction(QAction("Show panel", m, triggered=self.toggle_hud))
        m.addAction(QAction("Dashboard", m, triggered=lambda: self.dash.show_page("home")))
        m.addAction(QAction("Listen", m, triggered=self.listen))
        self._tray_wake = self._add_wake_action(m)
        m.addAction(QAction('Enroll or re-enroll my voice', m, triggered=self._enroll_voice))
        m.addAction(QAction('Anyone mode', m, triggered=lambda: self._speaker_mode('anyone')))
        m.addAction(QAction('My voice only', m, triggered=lambda: self._speaker_mode('owner')))
        m.addAction(QAction('Delete voice enrollment', m, triggered=self._delete_voice))
        m.addAction(QAction("Test microphone", m, triggered=self.voice.test_microphone))
        speech = QAction("Voice recognition", m, checkable=True)
        speech.setChecked(bool(self.engine.settings["recognition_enabled"]))
        speech.toggled.connect(self._toggle_recognition)
        m.addAction(speech)
        m.addAction(QAction("Show assistant", m, triggered=self.show_assistant))
        m.addAction(QAction("Reset assistant position", m, triggered=self.reset_windows))
        m.addAction(QAction("Stop translation", m, triggered=lambda: self.run_text("stop translation")))
        m.addAction(QAction("Stop recording", m, triggered=lambda: self.run_text("stop screen recording")))
        m.addAction(QAction("Stop livestream", m, triggered=lambda: self.run_text("stop live stream")))
        lm = m.addMenu("Language")
        for code, label in (("auto", "Auto"), ("en", "English"), ("hi", "हिन्दी"), ("mr", "मराठी")):
            lm.addAction(QAction(label, lm, triggered=lambda _=False, c=code: self.set_lang(c)))
        m.addSeparator()
        m.addAction(QAction("Quit", m, triggered=self.quit))
        self._tray_menu = m
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self.toggle_hud() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def _orb_menu(self, pos):
        m = QMenu()
        m.addAction("Show panel", self.toggle_hud)
        m.addAction("Listen", self.listen)
        self._add_wake_action(m)
        m.addAction("Dashboard", lambda: self.dash.show_page("home"))
        m.addSeparator()
        m.addAction("Quit", self.quit)
        m.exec(pos)

    def _add_wake_action(self, menu):
        action = QAction("Hands-free wake word (Hey Jarvis)", menu)
        action.setCheckable(True)
        action.setChecked(bool(self.engine.settings["wake_enabled"]))
        action.toggled.connect(self._toggle_wake)
        menu.addAction(action)
        return action

    def _enroll_voice(self):
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(self.dash, 'Voice enrollment',
                                'Record three short phrases now? Only a local speaker embedding is saved.') != QMessageBox.Yes:
            return
        def prompt(phrase):
            self.engine.bus.emit('notify', title='Say this phrase', message=phrase)
        self.voice.enroll_voice(prompt)

    def _speaker_mode(self, mode):
        self.voice.cancel()
        self.engine.settings['speaker_mode'] = mode
        self.tray.showMessage('Sutradhar', 'My voice only' if mode == 'owner' else 'Anyone mode')

    def _delete_voice(self):
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(self.dash, 'Voice enrollment', 'Delete the saved voice embedding?') == QMessageBox.Yes:
            self.voice.cancel()
            self.voice.identity.delete()
            self.tray.showMessage('Sutradhar', 'Voice enrollment deleted.')

    def _toggle_recognition(self, enabled):
        self.engine.settings["recognition_enabled"] = bool(enabled)
        if not enabled:
            self.voice.cancel()
        self.apply_settings()

    def _set_gemini_key(self):
        self.engine.bus.emit("result", ok=True, lang="en", message="Configure OPENROUTER_API_KEY in the environment or a private .env file.")

    def _toggle_wake_detector(self, enabled):
        self.engine.settings["wake_detector"] = "whisper" if enabled else "auto"
        self.apply_settings()

    def _toggle_wake(self, enabled):
        self.engine.settings["wake_enabled"] = bool(enabled)
        self.apply_settings()
        if self.web_ui:
            self.dash.push("settings", wake_enabled=bool(enabled))
        elif hasattr(self.dash, "wake_switch"):
            self.dash.wake_switch.blockSignals(True)
            self.dash.wake_switch.setChecked(enabled)
            self.dash.wake_switch.blockSignals(False)

    def _show_wake_status(self, status):
        labels = {"off": "off", "starting": "loading", "armed": "ready", "paused": "paused", "error": "setup needed"}
        self.tray.setToolTip("Sutradhar · wake word: " + labels.get(status, status))
        if self.web_ui:
            self.dash.push("wake_status", status=status)

    # -------------------------------------------------------------- actions
    def run_text(self, text: str):
        self.pool.submit(self.engine.handle_text, text, "text", generation=self.engine.stop_generation)

    def run_system_control(self, text: str):
        previous = self._system_jobs.get(text)
        if previous is None or previous.done():
            self._system_jobs[text] = self.pool.submit(
                self.engine.handle_text, text, "system_button", generation=self.engine.stop_generation)

    def cancel_current(self):
        self.engine.handle_text("stop")

    def listen(self):
        if self.engine.state == "listening":
            self.voice.cancel()
        else:
            self.voice.listen_once()

    def _place_orb(self, reset=False):
        screen = self.app.screenAt(QCursor.pos()) or self.app.primaryScreen()
        bounds = screen.availableGeometry()
        saved = self.engine.settings['orb_pos']
        point = None
        if not reset and isinstance(saved, (list, tuple)) and len(saved) == 2:
            if all(type(value) is int and -(2**31) <= value < 2**31 for value in saved):
                candidate = QPoint(*saved)
                if bounds.contains(candidate):
                    point = candidate
        if point is None:
            point = QPoint(bounds.right() - self.orb.width() - 16,
                           bounds.center().y() - self.orb.height() // 2)
        self.orb.move(clamp_widget(self.orb, point, screen))

    def _recover_orb_position(self):
        if self.orb.isVisible():
            self._place_orb()

    def show_assistant(self):
        self._place_orb()
        self.orb.show()
        self.orb.raise_()

    def reset_windows(self):
        self._place_orb(reset=True)
        position = self.orb.pos()
        self.engine.settings['orb_pos'] = [position.x(), position.y()]
        self.orb.show()
        self.orb.raise_()
        if self.hud.isVisible():
            self.hud.show_near(self.orb.frameGeometry())

    def toggle_hud(self):
        if self.hud.isVisible():
            self.hud.hide()
        else:
            self.hud.show_near(self.orb.frameGeometry())

    def set_lang(self, code: str):
        self.engine.settings["ui_lang"] = code
        self.apply_settings()

    def apply_settings(self):
        s = self.engine.settings
        code = s["ui_lang"]
        self.engine.set_reply_lang(code)
        self.hud.set_lang_setting(code)
        if code != "auto":
            self.hud.set_reply_lang(code)
            self.dash.set_reply_lang(code)
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        command = f'"{sys.executable}"' if getattr(sys, 'frozen', False) else f'"{pythonw}" "{root / "start_sutradhar.pyw"}"'
        win.autostart(bool(s["autostart"]), command, name='SutradharRebuild')
        self.orb.set_reduce_motion(bool(s["reduce_motion"]))
        ANIM.set_enabled(not s["reduce_motion"])
        if hasattr(self.dash, "bg"):
            self.dash.bg.static = bool(s["reduce_motion"])
        self.voice._apply_settings()
        if hasattr(self, "_tray_wake"):
            self._tray_wake.blockSignals(True)
            self._tray_wake.setChecked(bool(s["wake_enabled"]))
            self._tray_wake.blockSignals(False)
        if s["wake_enabled"] and s["recognition_enabled"]:
            if self.voice.wake_supported():
                self.voice.start_wake()
            else:
                self.voice.stop_wake()
                self.voice._set_wake_status("error")
                self.engine.bus.emit("result", ok=False, message=st.t("m.stt_missing", self.hud.lang), lang=self.hud.lang)
        else:
            self.voice.stop_wake()
        if s["api_enabled"] and not getattr(self, "_api", None):
            from .api.server import start
            self._api = start(self.engine)
        elif not s["api_enabled"] and getattr(self, "_api", None):
            self._api.should_exit = True
            self._api = None
        self._refresh_net()

    def _refresh_net(self):
        if not self._net_probe.acquire(blocking=False):
            return
        def probe():
            try:
                self.network_status.emit(self.engine.is_online(), self.voice.stt.engine_name())
            finally:
                self._net_probe.release()
        threading.Thread(target=probe, daemon=True, name="Sutradhar-NetProbe").start()

    @Slot(bool, str)
    def _apply_net_status(self, online, stt_engine):
        self.orb.set_online(online)
        self.hud.set_online(online, stt_engine)
        self.dash.set_online(online)

    def _web_answer(self, value: str):
        if value in ("__yes__", "__no__"):
            self.pool.submit(self.engine.confirm, value == "__yes__")
        else:
            self.pool.submit(self.engine.answer, value)

    def _attach(self, path: str):
        from .skills.files import attach
        res = attach(self.engine, path)
        self.engine.bus.emit("result", ok=res.ok, message=res.render(self.engine.reply_lang("en")), lang=self.engine.reply_lang("en"))
        self.engine.speak(res.render(self.engine.reply_lang("en")), self.engine.reply_lang("en"), True, res.ok)

    def _browse(self, kind: str, title: str = ""):
        start = self.engine.settings["workspace"] or str(win.known_folder("documents"))
        if kind == "file":
            path, _ = QFileDialog.getOpenFileName(self.hud, title or "Choose a file", str(win.known_folder("downloads")))
        else:
            path = QFileDialog.getExistingDirectory(self.hud, title or "Choose a folder", start)
        if path:
            self.pool.submit(self.engine.answer, path)

    def _open_path(self, path: str, folder: bool):
        from pathlib import Path
        if folder and win.IS_WIN:
            import subprocess
            subprocess.Popen(["explorer", "/select,", str(Path(path))])
        else:
            win.launch(str(Path(path).parent if folder else path))

    def _track_foreground(self):
        info = win.foreground_info(os.getpid())
        if info:
            previous = self.engine.context.get("last_fg") or {}
            if previous.get("hwnd") != info.get("hwnd"):
                self.engine.context.pop("last_cursor", None)
            self.engine.context["last_fg"] = info
            try:
                import win32gui
                xy = win32gui.GetCursorPos()
                under = win32gui.WindowFromPoint(xy)
                if under and win32gui.GetAncestor(under, 2) == info["hwnd"]:
                    self.engine.context["last_cursor"] = xy
            except Exception:
                pass
        self._fg_ticks += 1
        if self._fg_ticks % 60 == 0:                               # every 30 s, only if you opted in
            self.engine.learn.sample_foreground(win.foreground_process(), 30)

    def _start_local_ai(self, url):
        from .core import llm
        if not llm.maybe_start_ollama(url):
            self.engine.bus.emit("notify", title="Sutradhar", message="Ollama unavailable. Local desktop commands are still ready.")
        elif not llm.list_ollama_models(url):
            self.engine.bus.emit("notify", title="Sutradhar", message="Ollama is running but has no installed models.")

    def _warm_up(self):
        """Do the slow things once, in the background, so the first command is as fast as the tenth."""
        s = self.engine.settings
        win.start_apps()
        if s["preload_models"] and s["stt_mode"] != "online":
            try:
                self.voice.stt.offline().warm()
            except Exception:
                pass

    def quit(self):
        if getattr(self, "_api", None):
            self._api.should_exit = True
        self.engine.scheduler.close()
        self.hotkeys.stop()
        self.voice.stop_wake()
        self.voice.cancel()
        self.engine.abort()
        self.speaker.stop()
        browser = self.engine.context.get("wa_browser")
        if browser: browser.close()
        stop = self.engine.context.get("live_translate_stop")
        if stop: stop.set()
        self.app.quit()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        filename=str(data_dir() / "sutradhar.log"))
    from PySide6.QtCore import QCoreApplication, Qt
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)          # required before QApplication for QtWebEngine
    app = QApplication(sys.argv)
    app.setApplicationName("Sutradhar")
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(str(data_dir() / "sutradhar.lock"))
    if not lock.tryLock(100):
        if lock.error() == QLockFile.LockFailedError:
            print("Sutradhar is already running. Look for its orb or tray icon.")
            return 0
        print(f"Sutradhar could not create its instance lock in {data_dir()}: {lock.error()}")
        return 1
    from .core.store import Store
    app.setStyleSheet(stylesheet(Store().settings["accent"]))
    ui = SutradharApp(app)
    code = app.exec()
    ui.pool.shutdown(wait=False, cancel_futures=True)
    return code
