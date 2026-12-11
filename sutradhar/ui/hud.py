"""The popup dashboard that opens from the orb."""
from __future__ import annotations

import psutil

from ..platform_win import win
from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget, QScrollArea, QSizePolicy, QSizeGrip)

from ..i18n import lexicon as lx
from ..i18n import strings as st
from .fx import ACCENT, GlowButton
from .logo import paint_logo
from .theme import MUTED, STATE_COLOR
from . import clamp_widget

QUICK = [("📸", "take a screenshot", "ui.q.shot"), ("🔇", "mute", "ui.q.mute"), ("🔒", "lock the computer", "ui.q.lock"),
         ("📝", "show my notes", "ui.q.notes"), ("🌦", "weather", "ui.q.weather"), ("🕒", "what time is it", "ui.q.time"),
         ("⏱", "set a timer for 5 minutes", "ui.q.timer"), ("📂", "open downloads folder", "ui.q.downloads")]
st._s("ui.q.shot", "Screenshot", "स्क्रीनशॉट", "स्क्रीनशॉट")
st._s("ui.q.mute", "Mute", "म्यूट", "म्यूट")
st._s("ui.q.lock", "Lock", "लॉक", "लॉक")
st._s("ui.q.notes", "Notes", "नोट्स", "नोट्स")
st._s("ui.q.weather", "Weather", "मौसम", "हवामान")
st._s("ui.q.time", "Time", "समय", "वेळ")
st._s("ui.q.timer", "5-min timer", "5 मिनट टाइमर", "5 मिनिट टायमर")
st._s("ui.q.downloads", "Downloads", "डाउनलोड्स", "डाउनलोड्स")
st._s("ui.show_shortcuts", "▸ Show shortcuts", "▸ शॉर्टकट दिखाएँ", "▸ शॉर्टकट दाखवा")
st._s("ui.hide_shortcuts", "▾ Hide shortcuts", "▾ शॉर्टकट छिपाएँ", "▾ शॉर्टकट लपवा")


def _section(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("section")
    return lb


class HudPanel(QWidget):
    submit = Signal(str)
    system_control = Signal(str)
    mic_clicked = Signal()
    stop_clicked = Signal()
    confirm_clicked = Signal(bool)
    lang_changed = Signal(str)
    open_dashboard = Signal()
    answer_clicked = Signal(str)
    browse_clicked = Signal(str)
    open_path = Signal(str, bool)
    file_dropped = Signal(str)

    WIDTH = 360

    def __init__(self, settings, accent="#00E5FF"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setObjectName("hud")
        if win.IS_WIN:
            self.setAttribute(Qt.WA_OpaquePaintEvent)
        else:
            self.setAttribute(Qt.WA_TranslucentBackground)
        self.settings = settings
        self.accent = QColor(accent)
        self.lang = "en"
        self.state = "idle"
        self._card_warn = None
        self._last_cd_pct = -1
        self.setAcceptDrops(True)
        self.pinned = False
        self._drag = None
        self._expanded = False  # Quick actions expanded state
        from PySide6.QtWidgets import QApplication
        scr = QApplication.primaryScreen().availableGeometry()
        self.setMinimumSize(340, 200)  # Smaller minimum for compact mode
        size = settings.get("hud_size")
        if not isinstance(size, list) or len(size) != 2 or not all(type(n) is int and n > 0 for n in size):
            size = [440, 380]
        self.resize(min(size[0], scr.width()), min(size[1], scr.height()))
        self._run_hide = QTimer(self)
        self._run_hide.setSingleShot(True)
        self._run_hide.timeout.connect(self._fade_run)
        self._build()
        self._gauge_timer = QTimer(self)
        self._gauge_timer.timeout.connect(self._update_gauges)
        self._gauge_timer.start(2000)
        self._update_gauges()
        self.retranslate()
        self.set_state("idle", force=True)

    # ------------------------------------------------------------------ layout
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(9)

        head = QHBoxLayout()
        self.logo = _MiniLogo()
        self.title = QLabel("सूत्रधार")
        self.title.setObjectName("title")
        self.state_pill = QLabel("READY")
        self.state_pill.setObjectName("pill")
        self.net_pill = QLabel("ONLINE")
        self.net_pill.setObjectName("pill")
        self.pin_btn = QPushButton("📌")
        self.pin_btn.setObjectName("icon")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setToolTip("Keep open")
        self.pin_btn.toggled.connect(lambda v: setattr(self, "pinned", v))
        dash = QPushButton("⤢")
        dash.setObjectName("icon")
        dash.setToolTip("Full dashboard")
        dash.clicked.connect(self.open_dashboard)
        close = QPushButton("✕")
        close.setObjectName("icon")
        close.clicked.connect(self.hide)
        head.addWidget(self.logo)
        head.addWidget(self.title)
        head.addStretch()
        for w in (self.state_pill, self.net_pill, self.pin_btn, dash, close):
            head.addWidget(w)
        root.addLayout(head)
        self.header_drag = QLabel("⋮⋮   DRAG TO MOVE")
        self.header_drag.setStyleSheet("font-size:10px; color:#7CA7BF; padding:2px;")
        self.header_drag.setCursor(Qt.SizeAllCursor)
        root.addWidget(self.header_drag)
        self.header_drag.installEventFilter(self)
        self.title.installEventFilter(self)
        self.logo.installEventFilter(self)
        self._outer = root
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea {background:transparent; border:0;} QScrollArea > QWidget > QWidget {background:transparent;}")
        self.content = QWidget()
        self.content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.scroll.setWidget(self.content)
        root.addWidget(self.scroll, 1)
        root = QVBoxLayout(self.content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        self.more = QWidget()                                   # everything secondary lives here, collapsed by default
        more_lay = QVBoxLayout(self.more)
        more_lay.setContentsMargins(0, 0, 0, 0)
        more_lay.setSpacing(8)
        self.more_btn = GlowButton("▾  more")
        self.more_btn.setMinimumHeight(26)
        self.more_btn.clicked.connect(self._toggle_more)

        chips = QHBoxLayout()
        self.chips = {}
        for code, label in (("auto", "AUTO"), ("en", "EN"), ("hi", "हिं"), ("mr", "मर")):
            b = QPushButton(label)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, c=code: self.lang_changed.emit(c))
            self.chips[code] = b
            chips.addWidget(b)
        self.engine_label = QLabel("")
        self.engine_label.setObjectName("section")
        chips.addStretch()
        chips.addWidget(self.engine_label)
        more_lay.addLayout(chips)

        self.transcript = QLabel("")
        self.transcript.setObjectName("transcript")
        self.transcript.setWordWrap(True)
        self.transcript.setTextFormat(Qt.PlainText)
        root.addWidget(self.transcript)

        # --- Intent Contract card
        self.card = QFrame()
        self.card.setObjectName("card")
        cl = QVBoxLayout(self.card)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(5)
        self.card_head = _section("")
        cl.addWidget(self.card_head)
        self.echo_rows = {}
        for code, tag in (("en", "EN"), ("hi", "हि"), ("mr", "मर")):
            row = QHBoxLayout()
            tg = QLabel(tag)
            tg.setObjectName("section")
            tg.setFixedWidth(24)
            tx = QLabel("")
            tx.setWordWrap(True)
            row.addWidget(tg)
            row.addWidget(tx, 1)
            cl.addLayout(row)
            self.echo_rows[code] = tx
        self.conf_bar = QProgressBar()
        self.conf_bar.setRange(0, 100)
        self.conf_bar.setTextVisible(False)
        cl.addWidget(self.conf_bar)
        self.confirm_row = QWidget()
        cr_outer = QVBoxLayout(self.confirm_row)
        cr_outer.setContentsMargins(0, 4, 0, 0)
        self.confirm_msg = QLabel("")
        self.confirm_msg.setWordWrap(True)
        cr_outer.addWidget(self.confirm_msg)
        cr = QHBoxLayout()
        cr_outer.addLayout(cr)
        self.yes_btn = GlowButton(kind="primary")
        self.no_btn = GlowButton()
        self.yes_btn.clicked.connect(lambda: self.confirm_clicked.emit(True))
        self.no_btn.clicked.connect(lambda: self.confirm_clicked.emit(False))
        cr.addStretch()
        cr.addWidget(self.yes_btn)
        cr.addWidget(self.no_btn)
        cl.addWidget(self.confirm_row)
        self.confirm_row.hide()
        root.addWidget(self.card)
        self.card.hide()

        # --- Ghost Run timeline
        self.run_box = QFrame()
        self.run_box.setObjectName("card")
        rl = QVBoxLayout(self.run_box)
        rl.setContentsMargins(12, 8, 12, 8)
        rl.setSpacing(3)
        self.step_labels: list[QLabel] = []
        self.step_holder = QVBoxLayout()
        rl.addLayout(self.step_holder)
        cd = QHBoxLayout()
        self.cd_bar = QProgressBar()
        self.cd_bar.setRange(0, 100)
        self.cd_bar.setTextVisible(False)
        self.stop_btn = GlowButton(kind="danger")
        self.stop_btn.clicked.connect(self.stop_clicked)
        cd.addWidget(self.cd_bar, 1)
        cd.addWidget(self.stop_btn)
        self.cd_row = QWidget()
        self.cd_row.setLayout(cd)
        rl.addWidget(self.cd_row)
        self.cd_row.hide()
        root.addWidget(self.run_box)
        self.run_box.hide()

        self.reply = QLabel("")
        self.reply.setWordWrap(True)
        self.reply.setTextFormat(Qt.PlainText)
        root.addWidget(self.reply)

        self.choice_box = QWidget()
        self.choice_grid = QGridLayout(self.choice_box)
        self.choice_grid.setContentsMargins(0, 0, 0, 0)
        self.choice_grid.setSpacing(6)
        root.addWidget(self.choice_box)
        self.choice_box.hide()
        self.attach_box = QWidget()
        al = QVBoxLayout(self.attach_box)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(4)
        arow = QHBoxLayout()
        self.attach_label = QLabel("")
        self.attach_label.setStyleSheet("font-size:12px; color:#CFE9FF;")
        clr = GlowButton("✕")
        clr.setFixedWidth(34)
        clr.setMinimumHeight(26)
        clr.clicked.connect(lambda: self.submit.emit("clear the file"))
        arow.addWidget(self.attach_label, 1)
        arow.addWidget(clr)
        al.addLayout(arow)
        self.attach_chips = QHBoxLayout()
        al.addLayout(self.attach_chips)
        root.addWidget(self.attach_box)
        self.attach_box.hide()

        self.teach_box = QWidget()
        tl = QHBoxLayout(self.teach_box)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel("👁  watching…"), 1)
        self.teach_done = GlowButton(kind="primary")
        self.teach_done.setMinimumHeight(28)
        self.teach_done.clicked.connect(lambda: self.submit.emit("done"))
        tl.addWidget(self.teach_done)
        root.addWidget(self.teach_box)
        self.teach_box.hide()

        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("border:1px solid rgba(0,229,255,90); border-radius:10px;")
        root.addWidget(self.preview)
        self.preview.hide()
        self.file_box = QWidget()
        fl = QHBoxLayout(self.file_box)
        fl.setContentsMargins(0, 0, 0, 0)
        self.file_label = QLabel("")
        self.file_label.setWordWrap(True)
        self.file_label.setMinimumWidth(0)
        self.file_label.setStyleSheet(f"color:{MUTED}; font-size:11px;")
        self.file_open = GlowButton()
        self.file_folder = GlowButton()
        self.file_open.clicked.connect(lambda: self.open_path.emit(self._file, False))
        self.file_folder.clicked.connect(lambda: self.open_path.emit(self._file, True))
        fl.addWidget(self.file_label, 1)
        fl.addWidget(self.file_open)
        fl.addWidget(self.file_folder)
        root.addWidget(self.file_box)
        self.file_box.hide()
        self._file = ""

        # --- Quick Actions & System Controls (collapsible)
        self.quick_head = _section("")
        more_lay.addWidget(self.quick_head)

        # Expand/Collapse button for quick actions
        self.quick_toggle = GlowButton("▾ Quick Actions")
        self.quick_toggle.setMinimumHeight(28)
        self.quick_toggle.clicked.connect(self._toggle_quick)
        more_lay.addWidget(self.quick_toggle)

        self.quick_container = QWidget()
        quick_lay = QVBoxLayout(self.quick_container)
        quick_lay.setContentsMargins(0, 0, 0, 0)
        quick_lay.setSpacing(8)

        grid = QGridLayout()
        grid.setSpacing(6)
        self.q_buttons = []
        for i, (icon, cmd, key) in enumerate(QUICK):
            b = GlowButton()
            b.clicked.connect(lambda _=False, c=cmd: self.submit.emit(c))
            grid.addWidget(b, i // 4, i % 4)
            self.q_buttons.append((b, icon, key))
        quick_lay.addLayout(grid)

        # System controls (Bluetooth, WiFi, Airplane mode, Brightness)
        self.sys_ctrl_head = _section("")
        quick_lay.addWidget(self.sys_ctrl_head)

        sys_ctrl_grid = QGridLayout()
        sys_ctrl_grid.setSpacing(6)
        sys_controls = [
            ("📶 WiFi", "is wifi on"),
            ("📴 WiFi On", "enable wifi"),
            ("📵 WiFi Off", "disable wifi"),
            ("🔵 BT", "bluetooth status"),
            ("🔵 BT On", "enable bluetooth"),
            ("⚫ BT Off", "disable bluetooth"),
            ("✈ Airplane", "airplane mode status"),
            ("✈ On", "turn on airplane mode"),
            ("✈ Off", "turn off airplane mode"),
            ("☀ Brightness +", "brightness up"),
            ("☀ Brightness -", "brightness down"),
        ]
        for i, (label, cmd) in enumerate(sys_controls):
            b = GlowButton(label)
            b.setMinimumHeight(28)
            b.clicked.connect(lambda _=False, c=cmd: self.system_control.emit(c))
            sys_ctrl_grid.addWidget(b, i // 3, i % 3)
        quick_lay.addLayout(sys_ctrl_grid)

        more_lay.addWidget(self.quick_container)
        self.quick_container.hide()
        self._expanded = False

        self.pin_head = _section("")
        more_lay.addWidget(self.pin_head)
        self.pin_grid = QGridLayout()
        self.pin_grid.setSpacing(6)
        more_lay.addLayout(self.pin_grid)
        self.refresh_pinned()

        self.sys_head = _section("")
        more_lay.addWidget(self.sys_head)
        self.gauges = {}
        for key in ("CPU", "RAM", "BAT"):
            row = QHBoxLayout()
            lb = QLabel(key)
            lb.setObjectName("section")
            lb.setFixedWidth(32)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            val = QLabel("")
            val.setFixedWidth(44)
            val.setAlignment(Qt.AlignRight)
            row.addWidget(lb)
            row.addWidget(bar, 1)
            row.addWidget(val)
            more_lay.addLayout(row)
            self.gauges[key] = (bar, val)

        inp = QHBoxLayout()
        self.input = QLineEdit()
        self.input.returnPressed.connect(self._send)
        self.mic = GlowButton("🎤", kind="primary")
        self.mic.setFixedWidth(46)
        self.mic.clicked.connect(self.mic_clicked)
        inp.addWidget(self.input, 1)
        inp.addWidget(self.mic)

        # Always-visible Memory & Quick Shortcuts drawer (files, folders, screenshot, core apps)
        mem_row = QHBoxLayout()
        mem_row.setSpacing(6)
        self.mem_label = QLabel("🧠 Ready")
        self.mem_label.setStyleSheet(f"color:{MUTED}; font-size:11px;")
        self.mem_label.setMinimumWidth(0)
        self.mem_repeat = GlowButton("↻ Repeat")
        self.mem_repeat.setMinimumHeight(24)
        self.mem_repeat.setFixedWidth(74)
        self.mem_repeat.setToolTip("Repeat last command")
        self.mem_repeat.clicked.connect(lambda: self.submit.emit("repeat that"))
        self.mem_view = GlowButton("🧠")
        self.mem_view.setMinimumHeight(24)
        self.mem_view.setFixedWidth(34)
        self.mem_view.setToolTip("Show memory")
        self.mem_view.clicked.connect(lambda: self.submit.emit("show memory"))
        mem_row.addWidget(self.mem_label, 1)
        mem_row.addWidget(self.mem_repeat)
        mem_row.addWidget(self.mem_view)

        self.shortcut_drawer = QWidget()
        drawer = QVBoxLayout(self.shortcut_drawer)
        drawer.setContentsMargins(0, 0, 0, 0)
        drawer.addLayout(mem_row)
        drawer_grid = QGridLayout()
        self.drawer_grid = drawer_grid
        self.drawer_columns = 4
        drawer_grid.setSpacing(5)
        drawer_shortcuts = [
            ("📁 Explorer", "open explorer"),
            ("⬇ Downloads", "open downloads folder"),
            ("📄 Documents", "open documents folder"),
            ("📸 Shot", "take a screenshot"),
            ("💻 VS Code", "open vscode"),
            ("🌐 Chrome", "open chrome"),
            ("📝 Notepad", "open notepad"),
            ("🖼 Pictures", "open pictures folder"),
        ]
        for i, (label, cmd) in enumerate(drawer_shortcuts):
            btn = GlowButton(label)
            btn.setMinimumHeight(28)
            btn.clicked.connect(lambda _=False, c=cmd: self.submit.emit(c))
            drawer_grid.addWidget(btn, i // 4, i % 4)

        root.addWidget(self.more_btn)
        root.addWidget(self.more)
        self.more.hide()
        drawer.addLayout(drawer_grid)
        root.addWidget(self.shortcut_drawer)
        self._outer.addLayout(inp)
        actions = QGridLayout()
        for i, (label, command) in enumerate((('Stop translation', 'stop translation'), ('Stop recording', 'stop screen recording'), ('Stop stream', 'stop live stream'), ('Mic test', 'test my microphone'))):
            btn = GlowButton(label)
            btn.setMinimumHeight(28)
            btn.clicked.connect(lambda _=False, c=command: self.submit.emit(c))
            actions.addWidget(btn, i // 2, i % 2)
        drawer.addLayout(actions)
        footer = QHBoxLayout()
        self.shortcut_toggle = QPushButton()
        self.shortcut_toggle.setCheckable(True)
        self.shortcut_toggle.setChecked(bool(self.settings.get("hud_shortcuts_visible", False)))
        self.shortcut_drawer.setVisible(self.shortcut_toggle.isChecked())
        self.shortcut_toggle.toggled.connect(self._toggle_shortcuts)
        footer.addWidget(self.shortcut_toggle)
        footer.addStretch()
        grip = QSizeGrip(self)
        grip.setFixedSize(22, 22)
        grip.setToolTip("Drag to resize")
        footer.addWidget(grip, 0, Qt.AlignBottom | Qt.AlignRight)
        self._outer.addLayout(footer)
        self.scroll.viewport().installEventFilter(self)

    def _toggle_shortcuts(self, visible):
        self.settings["hud_shortcuts_visible"] = visible
        self.shortcut_drawer.setVisible(visible)
        self._label_shortcuts()
        if visible:
            QTimer.singleShot(0, lambda: self.scroll.ensureWidgetVisible(self.shortcut_drawer))

    def _label_shortcuts(self):
        key = "ui.hide_shortcuts" if self.shortcut_toggle.isChecked() else "ui.show_shortcuts"
        self.shortcut_toggle.setText(st.t(key, self.lang))


    # ------------------------------------------------------------------ text
    def retranslate(self):
        lang = self.lang
        t = lambda k: st.t(k, lang)
        self._label_shortcuts()
        self.quick_head.setText(t("ui.quick_actions"))
        self.pin_head.setText(t("ui.pinned"))
        self.sys_ctrl_head.setText(t("ui.system"))
        self.sys_head.setText(t("ui.system"))
        self.card_head.setText(t("ui.understood"))
        self.yes_btn.setText(t("ui.run_now"))
        self.no_btn.setText(t("ui.cancel"))
        self.stop_btn.setText(t("ui.stop"))
        self.file_open.setText(t("ui.open_file"))
        self.file_folder.setText(t("ui.show_folder"))
        self.input.setPlaceholderText(t("ui.type_here"))
        for b, icon, key in self.q_buttons:
            b.setText(f"{icon}  {t(key)}")
        self.set_state(self.state)

    def set_reply_lang(self, lang: str):
        lang = lang if lang in ("en", "hi", "mr") else "en"
        if lang != self.lang:
            self.lang = lang
            self.retranslate()

    def set_lang_setting(self, setting: str):
        for code, b in self.chips.items():
            b.setChecked(code == setting)

    def set_state(self, state: str, force: bool = False):
        if not force and state == self.state:
            return
        self.state = state
        col = STATE_COLOR.get(state, STATE_COLOR["idle"])
        self.state_pill.setText(st.t(f"ui.{state}", self.lang))
        self.state_pill.setStyleSheet(f"color:{col}; border-color:{col};")
        self.mic.setText("⏹" if state == "listening" else "🎤")

    def refresh_memory(self, working: dict | None):
        if not hasattr(self, "mem_label"):
            return
        w = working or {}
        bits = []
        if w.get("last_app"):
            bits.append(f"App: {w['last_app']}")
        if w.get("last_task") and w["last_task"].get("raw"):
            bits.append(f"Last: {w['last_task']['raw'][:28]}")
        self.mem_label.setText("🧠 " + (" · ".join(bits) if bits else "Ready"))

    def set_online(self, online: bool, stt_engine: str = ""):
        col = "#00FF9C" if online else "#FFB300"
        self.net_pill.setText(st.t("ui.online" if online else "ui.offline", self.lang))
        self.net_pill.setStyleSheet(f"color:{col}; border-color:{col};")
        self.engine_label.setText(f"🎙 {stt_engine}" if stt_engine and stt_engine != "none" else "")

    # ------------------------------------------------------------------ events from engine
    def on_transcript(self, text: str, source: str):
        self.transcript.setText(("🎙 " if source == "voice" else "⌨ ") + f"“{text}”")

    def on_contract(self, d: dict):
        echoes, conf = d["echoes"], d["confidence"]
        self.card.show()
        reply = d["lang"]
        shown = " → ".join(e["en"] for e in echoes)
        for code, label in self.echo_rows.items():
            label.setText(" → ".join(e[code] for e in echoes))
            on = code == reply
            label.setStyleSheet(f"color:{'#FFFFFF' if on else MUTED}; font-weight:{700 if on else 400};")
        self.card_head.setText(f"{st.t('ui.understood', self.lang)}   ·   {st.t('ui.confidence', self.lang)} {int(conf * 100)}%")
        self.conf_bar.setValue(int(conf * 100))
        low = bool(d["needs_confirm"])
        if self._card_warn != low:
            self._card_warn = low
            border = "rgba(255,179,0,170)" if low else "rgba(0,229,255,110)"
            self.card.setStyleSheet(f"#card {{ border: 1px solid {border}; border-radius: 12px; }}")
        self.confirm_row.setVisible(False)

    def on_confirm(self, message: str, risk: str):
        self.confirm_msg.setText(message)
        self.confirm_row.show()
        self.show_attention()

    def on_plan(self, steps: list):
        self._run_hide.stop()
        for lb in self.step_labels:
            lb.hide()
            lb.deleteLater()
        self.step_labels = []
        for s in steps:
            lb = QLabel(f"○  {s['echo']}")
            lb.setWordWrap(True)
            self.step_holder.addWidget(lb)
            self.step_labels.append(lb)
        self.run_box.show()
        self.confirm_row.hide()

    def on_step(self, i: int, n: int, status: str):
        if i >= len(self.step_labels):
            return
        icon, col = {"running": ("◉", STATE_COLOR["executing"]), "done": ("✓", "#00FF9C"),
                     "failed": ("✕", "#FF5252"), "aborted": ("■", "#FFB300")}.get(status, ("○", MUTED))
        txt = self.step_labels[i].text()[3:]
        self.step_labels[i].setText(f"{icon}  {txt}")
        self.step_labels[i].setStyleSheet(f"color:{col};")

    def on_countdown(self, remaining: float, total: float):
        if remaining <= 0 or total <= 0:
            if self.cd_row.isVisible():
                self.cd_row.hide()
            self._last_cd_pct = -1
            return
        if not self.cd_row.isVisible():
            self.cd_row.show()
        pct = int(remaining / total * 100)
        if pct != self._last_cd_pct:
            self._last_cd_pct = pct
            self.cd_bar.setValue(pct)

    def on_result(self, ok: bool, message: str, lang: str):
        self.set_reply_lang(lang) if self.settings["ui_lang"] == "auto" else None
        self.reply.setText(message)
        self.reply.setStyleSheet(f"color:{'#CFFFE8' if ok else '#FFB3B3'}; font-size:14px;")

    def on_cancelled(self):
        self.choice_box.hide()
        self.confirm_row.hide()
        self.cd_row.hide()
        self._last_cd_pct = -1

    def on_done(self):
        self._run_hide.start(6000)

    def _fade_run(self):
        if self.state == "idle":
            self.run_box.hide()
            self.cd_row.hide()
    
    # ------------------------------------------------------------------ misc
    def refresh_pinned(self):
        while self.pin_grid.count():
            w = self.pin_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, key in enumerate(self.settings["pinned"][:9]):
            name = lx.display_name("app", key, self.lang) if key in lx.APPS else key
            b = GlowButton(name)
            b.clicked.connect(lambda _=False, k=key: self.submit.emit(f"open {k}"))
            self.pin_grid.addWidget(b, i // 3, i % 3)

    def _toggle_more(self):
        show = not self.more.isVisible()
        self.more.setVisible(show)
        self.more_btn.setText("▴  less" if show else "▾  more")

    def _toggle_quick(self):
        show = not self._expanded
        self._expanded = show
        self.quick_container.setVisible(show)
        self.quick_toggle.setText("▴ Quick Actions" if show else "▾ Quick Actions")

    def on_question(self, prompt: str, choices: list, kind: str, browse):
        while self.choice_grid.count():
            w = self.choice_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.reply.setText(prompt)
        self.reply.setStyleSheet("color:#CFE9FF; font-size:14px; font-weight:600;")
        items = [(c["label"], c["value"]) for c in choices]
        for i, (label, value) in enumerate(items):
            b = GlowButton(label if len(label) < 34 else label[:32] + "…", kind="primary" if i == 0 and kind in ("choice", "confirm", "habit") else "normal")
            b.setToolTip(label)
            b.clicked.connect(lambda _=False, v=value: (self.answer_clicked.emit(v), self.choice_box.hide()))
            self.choice_grid.addWidget(b, i // 2, i % 2)
        if browse:
            bb = GlowButton(st.t("ui.browse", self.lang))
            bb.clicked.connect(lambda: self.browse_clicked.emit(browse))
            self.choice_grid.addWidget(bb, len(items) // 2 + 1, 0, 1, 2)
        self.choice_box.setVisible(bool(items) or bool(browse))
        self.show_attention()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.file_dropped.emit(u.toLocalFile())
                break

    def on_file_attached(self, path: str, name: str, kind: str, options: list):
        while self.attach_chips.count():
            w = self.attach_chips.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not path:
            self.attach_box.hide()
            return
        self.attach_label.setText(f"📎 {name}")
        for fmt in options[:4]:
            b = GlowButton("→ " + fmt.upper())
            b.setMinimumHeight(26)
            b.clicked.connect(lambda _=False, f=fmt: self.submit.emit(f"convert this to {f}"))
            self.attach_chips.addWidget(b)
        self.attach_box.show()

    def on_teaching(self, active: bool):
        self.teach_done.setText(st.t("ui.done", self.lang))
        self.teach_box.setVisible(active)

    def on_file_ready(self, path: str, thumb: str = ""):
        from pathlib import Path
        self._file = path
        if thumb:
            import base64
            from PySide6.QtGui import QPixmap
            pm = QPixmap()
            pm.loadFromData(base64.b64decode(thumb.split(",", 1)[1]))
            self.preview.setPixmap(pm.scaledToWidth(min(self.width() - 40, 320), Qt.SmoothTransformation))
            self.preview.show()
        else:
            self.preview.hide()
        self.file_label.setText("📄 " + Path(path).name)
        self.file_box.show()

    def _update_gauges(self):
        if not self.isVisible() or not self.more.isVisible():
            return
        cpu, ram = psutil.cpu_percent(), psutil.virtual_memory().percent
        bat = win.battery_status()
        for key, v in (("CPU", cpu), ("RAM", ram), ("BAT", bat.percent if bat else 0)):
            bar, lab = self.gauges[key]
            bar.setValue(int(v))
            lab.setText("—" if key == "BAT" and not bat else f"{int(v)}%")

    def _send(self):
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self.submit.emit(text)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize and obj is self.scroll.viewport():
            columns = max(1, min(4, (event.size().width() - 10) // 112))
            if columns != self.drawer_columns:
                self.drawer_columns = columns
                widgets = [self.drawer_grid.takeAt(0).widget() for _ in range(self.drawer_grid.count())]
                for index, button in enumerate(widgets):
                    self.drawer_grid.addWidget(button, index // columns, index % columns)
        if obj in (getattr(self, 'header_drag', None), getattr(self, 'title', None), getattr(self, 'logo', None)):
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.MouseMove and self._drag is not None and event.buttons() & Qt.LeftButton:
                self.move(clamp_widget(self, event.globalPosition().toPoint() - self._drag))
                return True
            if event.type() == QEvent.MouseButtonRelease:
                self._drag = None
                return True
        return super().eventFilter(obj, event)

    def hideEvent(self, event):
        size = [self.width(), self.height()]
        if size != self.settings.get("hud_size"):
            self.settings["hud_size"] = size
        super().hideEvent(event)

    def show_attention(self):
        if not self.isVisible():
            self.setAttribute(Qt.WA_ShowWithoutActivating, True)
            self.show()

    def show_near(self, orb_geom):
        screen = (self.screen() or self.window().screen()).availableGeometry()
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        x = orb_geom.left() - self.width() - 8 if orb_geom.center().x() > screen.center().x() else orb_geom.right() + 8
        y = max(screen.top() + 8, min(orb_geom.top() - 20, screen.bottom() - self.height() - 8))
        self.move(clamp_widget(self, QPoint(x, y)))
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if win.IS_WIN:
            p.fillRect(self.rect(), QColor(8, 15, 30))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, 20, 20)
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        grad.setColorAt(0, QColor(10, 20, 44, 238))
        grad.setColorAt(1, QColor(6, 10, 24, 244))
        p.fillPath(path, grad)
        pen = QPen(QColor(self.accent.red(), self.accent.green(), self.accent.blue(), 150), 1.4)
        p.setPen(pen)
        p.drawPath(path)
        p.setPen(QPen(QColor(self.accent.red(), self.accent.green(), self.accent.blue(), 220), 2))
        p.drawLine(QPoint(34, 1), QPoint(110, 1))        # accent tick, HUD-style

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 56:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(clamp_widget(self, e.globalPosition().toPoint() - self._drag))

    def mouseReleaseEvent(self, e):
        self._drag = None



class _MiniLogo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(30, 30)

    def paintEvent(self, _):
        p = QPainter(self)
        paint_logo(p, QPointF(15, 15), 13, ACCENT, 0)
