"""The full window: animated, scrollable, sized to your screen.  Exit button lives here."""
from __future__ import annotations

import datetime as dt
import threading
import time
from pathlib import Path

import psutil
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QScrollArea,
                               QSizeGrip, QSlider, QSpinBox, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

from ..i18n import lexicon as lx
from ..i18n import strings as st
from ..i18n.ui_labels import tr
from ..nlu.parser import example_phrases
from ..platform_win import win
from .fx import (ACCENT, ANIM, MUTED, AuroraBackground, BarChart, FadeStack, GlowButton, GlowCard, HoloLabel, NavButton,
                 RingGauge, Switch, Visualizer, rgba)
from .logo import paint_logo

NAV = [("home", "◈", "Home"), ("studio", "✦", "Studio"), ("commands", "💬", "Commands"), ("apps", "▦", "Apps"),
       ("macros", "⏺", "Macros"), ("notes", "✎", "Notes & timers"), ("insights", "◔", "Insights"),
       ("history", "↺", "History"), ("settings", "⚙", "Settings")]
SAMPLES = [("open Chrome", "क्रोम खोलो", "क्रोम उघड"), ("volume 40", "आवाज 40 करो", "आवाज 40 कर"),
           ("record my screen for 2 minutes", "2 मिनट के लिए स्क्रीन रिकॉर्ड करो", "2 मिनिटांसाठी स्क्रीन रेकॉर्ड कर"),
           ("make a pdf of my screen", "मेरी स्क्रीन का पीडीएफ बनाओ", "माझ्या स्क्रीनची पीडीएफ बनव"),
           ("write code for a calculator in VS Code", "वीएस कोड में कैलकुलेटर का कोड लिखो", "वीएस कोड मध्ये कॅल्क्युलेटरचा कोड लिही"),
           ("launch game Minecraft", "गेम माइनक्राफ्ट चालू करो", "गेम माइनक्राफ्ट सुरू कर"),
           ("set font size to 28", "फॉन्ट साइज 28 करो", "फॉन्ट साइज 28 कर"),
           ("convert this to PDF", "इसे पीडीएफ में बदलो", "हे पीडीएफ मध्ये बदल")]


class ClickCard(GlowCard):
    clicked = Signal()

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()


class TitleBar(QWidget):
    def __init__(self, win_: "Dashboard"):
        super().__init__(win_)
        self.w = win_
        self.setFixedHeight(46)
        self._drag = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(52, 0, 10, 0)
        self.title = HoloLabel("SUTRADHAR", 15)
        self.title.setFixedWidth(150)
        lay.addWidget(self.title)
        lay.addStretch()
        self.chips = {}
        for key in ("net", "learn", "rec"):
            lb = QLabel("")
            lb.setObjectName("pill")
            lay.addWidget(lb)
            self.chips[key] = lb
        self.chips["rec"].hide()
        for text, fn, tip in (("–", win_.showMinimized, "Minimise"), ("▢", win_.toggle_max, "Maximise"),
                              ("✕", win_.hide, "Hide the dashboard (Sutradhar keeps running)")):
            b = GlowButton(text)
            b.setFixedSize(34, 30)
            b.setMinimumHeight(30)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            lay.addWidget(b)
        ANIM.register(self)

    def tick(self):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.w.isMaximized():
            self._drag = e.globalPosition().toPoint() - self.w.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.w.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        self.w.toggle_max()

    def paintEvent(self, _):
        p = QPainter(self)
        paint_logo(p, QPointF(30, 23), 17, ACCENT, ANIM.t * 1.4, self.w.level)


class Dashboard(QWidget):
    apps_ready = Signal(list)
    submit = Signal(str)
    settings_changed = Signal()
    pins_changed = Signal()
    exit_requested = Signal()
    orb_visibility = Signal(bool)

    def __init__(self, engine):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.engine, self.settings = engine, engine.settings
        self._online = not self.settings["force_offline"]
        self._apps_loading = False
        self.apps_ready.connect(self._show_apps, Qt.QueuedConnection)
        self.lang, self.level, self._tr = "en", 0.0, []
        self._exit_armed = 0.0
        scr = QApplication.primaryScreen().availableGeometry()
        w, h = min(1020, int(scr.width() * 0.72)), min(660, int(scr.height() * 0.78))   # sized to *your* screen
        self.setMinimumSize(640, 460)
        self.bg = AuroraBackground(self)
        self.bg.lower()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.titlebar = TitleBar(self)
        root.addWidget(self.titlebar)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        root.addLayout(body, 1)

        self.side = QWidget()
        self.side.setFixedWidth(208)
        sl = QVBoxLayout(self.side)
        sl.setContentsMargins(10, 6, 6, 12)
        sl.setSpacing(2)
        self.nav = []
        for i, (key, icon, label) in enumerate(NAV):
            b = NavButton(icon, label)
            b.clicked.connect(lambda _=False, i=i: self.go(i))
            sl.addWidget(b)
            self.nav.append((b, key, label))
        sl.addStretch()
        self.orb_btn = GlowButton("Hide orb")
        self.orb_btn.setCheckable(True)
        self.orb_btn.toggled.connect(self._orb_toggled)
        self.exit_btn = GlowButton("Exit Sutradhar", "danger")
        self.exit_btn.clicked.connect(self._exit_clicked)
        sl.addWidget(self.orb_btn)
        sl.addWidget(self.exit_btn)
        body.addWidget(self.side)

        self.stack = FadeStack()
        body.addWidget(self.stack, 1)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(18, 18)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(lambda: (self.settings_changed.emit(), self._update_chips()))
        self._build_home()
        self._build_studio()
        self._build_commands()
        self._build_apps()
        self._build_macros()
        self._build_notes()
        self._build_insights()
        self._build_history()
        self._build_settings()
        self.resize(w, h)
        self.move(scr.center().x() - w // 2, scr.center().y() - h // 2)
        self.go(0, animate=False)
        self.retranslate()

        self.clock = QTimer(self)
        self.clock.timeout.connect(self._refresh_live)
        self.clock.start(1500)
        ANIM.set_enabled(not self.settings["reduce_motion"])
        self.bg.static = bool(self.settings["reduce_motion"])

    # ------------------------------------------------------------------ chrome
    def _compact(self) -> bool:
        return self.width() < 860

    def _sync_side(self):
        c = self._compact()
        self.side.setFixedWidth(64 if c else 208)
        for b, _, _ in self.nav:
            b.compact = c
            b.update()
        self.exit_btn.setText("⏻" if c else self._tx("Exit Sutradhar"))
        self.orb_btn.setText("◐" if c else self._tx("Show orb" if self.orb_btn.isChecked() else "Hide orb"))

    def _relayout(self):
        cols = 2 if self.width() >= 900 else 1
        for grid, items in ((getattr(self, "studio_grid", None), getattr(self, "studio_cards", [])),
                            (getattr(self, "samples_grid", None), getattr(self, "sample_widgets", []))):
            if grid is not None:
                for i, w in enumerate(items):
                    grid.addWidget(w, i // cols, i % cols)

    def showEvent(self, e):
        super().showEvent(e)
        self._refresh_live()

    def resizeEvent(self, e):
        self._relayout()
        self.bg.setGeometry(self.rect())
        self.grip.move(self.width() - 20, self.height() - 20)
        self._sync_side()
        super().resizeEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 20, 20)
        p.setPen(QPen(rgba(ACCENT, 140), 1.4))
        p.drawPath(path)

    def toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _tx(self, english: str) -> str:
        return tr(english, self.lang)

    def T(self, widget, english: str, attr: str = "setText"):
        getattr(widget, attr)(self._tx(english))
        self._tr.append((widget, english, attr))
        return widget

    def retranslate(self):
        for w, eng, attr in self._tr:
            try:
                getattr(w, attr)(self._tx(eng))
            except RuntimeError:
                pass
        for b, _, label in self.nav:
            b.set_label(self._tx(label))
        self._sync_side()
        self.greet.setText(self._tx("Namaste"))
        self.sub.setText(self._tx("Your desktop, directed by voice."))
        for k, g in self.g.items():
            g.title = self._tx(k)
        self._refresh_samples()
        self._update_chips()

    def set_reply_lang(self, lang: str):
        lang = lang if lang in ("en", "hi", "mr") else "en"
        if lang != self.lang:
            self.lang = lang
            self.retranslate()

    def set_online(self, online: bool):
        self._online = online
        self._update_chips()

    def _update_chips(self):
        online = self._online
        learn = self.settings["learn_enabled"]
        n, l = self.titlebar.chips["net"], self.titlebar.chips["learn"]
        n.setText(st.t("ui.online" if online else "ui.offline", self.lang))
        n.setStyleSheet(f"color:{'#00FF9C' if online else '#FFB300'}; border-color:{'#00FF9C' if online else '#FFB300'};")
        l.setText("🧠 " + ("ON" if learn else "OFF"))
        l.setStyleSheet(f"color:{'#B9A8FF' if learn else '#8FA3C7'}; border-color:{'#B9A8FF' if learn else '#44557a'};")

    def set_recording(self, on: bool):
        c = self.titlebar.chips["rec"]
        c.setText("● REC")
        c.setStyleSheet("color:#FF5470; border-color:#FF5470;")
        c.setVisible(on)

    def push_level(self, v: float):
        self.level = max(self.level * 0.85, v)
        self.viz.push(v)

    def go(self, i: int, animate: bool = True):
        for j, (b, _, _) in enumerate(self.nav):
            b.setChecked(j == i)
        (self.stack.setCurrentIndexAnimated if animate else self.stack.setCurrentIndex)(i)
        key = NAV[i][0]
        {"macros": self._refresh_macros, "notes": self._refresh_notes, "insights": self._refresh_insights,
         "commands": self._refresh_commands, "studio": self._refresh_studio}.get(key, lambda: None)()
        if key == "apps" and self.apps_list.count() == 0:
            self._refresh_apps()

    def show_page(self, key: str):
        self.go([k for k, _, _ in NAV].index(key))
        self.show()
        self.raise_()
        self.activateWindow()

    def _orb_toggled(self, hidden: bool):
        self._sync_side()
        self.orb_visibility.emit(not hidden)

    def _exit_clicked(self):
        now = time.monotonic()
        if now - self._exit_armed < 3.0:
            self.exit_requested.emit()
            return
        self._exit_armed = now
        self.exit_btn.setText("⏻" if self._compact() else self._tx("Click again to exit"))
        QTimer.singleShot(3000, self._sync_side)

    # ------------------------------------------------------------------ page scaffolding
    def _page(self, title_en: str):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;} QScrollArea>QWidget>QWidget{background:transparent;}")
        inner = QWidget()
        inner.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(20, 6, 22, 20)
        lay.setSpacing(12)
        t = HoloLabel("", 24)
        self.T(t, title_en)
        lay.addWidget(t)
        scroll.setWidget(inner)
        self.stack.addWidget(scroll)
        return lay

    def _card(self, lay, title_en: str | None = None, accent=None) -> QVBoxLayout:
        card = GlowCard(accent=accent)
        v = QVBoxLayout(card)
        v.setContentsMargins(6, 4, 6, 4)
        v.setSpacing(8)
        if title_en:
            v.addWidget(self._section(title_en))
        if lay is not None:
            lay.addWidget(card)
        return v

    def _section(self, english: str) -> QLabel:
        lb = QLabel()
        lb.setObjectName("section")
        lb.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.T(lb, english)
        return lb

    def _lab(self, english: str, wrap=True, muted=False) -> QLabel:
        lb = QLabel()
        lb.setWordWrap(wrap)
        lb.setAttribute(Qt.WA_TransparentForMouseEvents)
        if muted:
            lb.setStyleSheet(f"color:{MUTED.name()};")
        self.T(lb, english)
        return lb

    # ------------------------------------------------------------------ Home
    def _build_home(self):
        lay = self._page("Home")
        hero = GlowCard(radius=20)
        h = QHBoxLayout(hero)
        h.setContentsMargins(10, 6, 10, 6)
        h.addWidget(_LogoHero(self))
        col = QVBoxLayout()
        self.greet = HoloLabel("", 30)
        self.sub = QLabel()
        self.sub.setWordWrap(True)
        self.sub.setStyleSheet(f"color:{MUTED.name()}; font-size:14px;")
        self.viz = Visualizer()
        col.addWidget(self.greet)
        col.addWidget(self.sub)
        col.addWidget(self.viz)
        h.addLayout(col, 1)
        lay.addWidget(hero)

        card = self._card(lay, "Live system")
        row = QHBoxLayout()
        self.g = {k: RingGauge(k) for k in ("CPU", "RAM", "Disk", "Battery")}
        for g in self.g.values():
            row.addWidget(g)
        card.addLayout(row)

        lay.addWidget(self._section("TRY SAYING"))
        grid = QGridLayout()
        grid.setSpacing(10)
        lay.addLayout(grid)
        self.samples_grid, self.sample_widgets = grid, []
        self.sample_cards = []
        for i in range(len(SAMPLES)):
            c = ClickCard()
            v = QVBoxLayout(c)
            main, other = QLabel(), QLabel()
            for lb in (main, other):
                lb.setWordWrap(True)
                lb.setAttribute(Qt.WA_TransparentForMouseEvents)
            main.setStyleSheet("font-size:14px; font-weight:600;")
            other.setStyleSheet(f"color:{MUTED.name()}; font-size:11px;")
            v.addWidget(main)
            v.addWidget(other)
            c.clicked.connect(lambda i=i: self.submit.emit(SAMPLES[i][("en", "hi", "mr").index(self.lang)]))
            self.sample_widgets.append(c)
            grid.addWidget(c, i // 2, i % 2)
            self.sample_cards.append((main, other))
        lay.addStretch()

    def _refresh_samples(self):
        idx = ("en", "hi", "mr").index(self.lang)
        for (main, other), s in zip(self.sample_cards, SAMPLES):
            main.setText("“" + s[idx] + "”")
            other.setText("  ·  ".join(x for j, x in enumerate(s) if j != idx))

    def _refresh_live(self):
        if not self.isVisible():
            return
        self.g["CPU"].set_value(psutil.cpu_percent())
        self.g["RAM"].set_value(psutil.virtual_memory().percent)
        try:
            self.g["Disk"].set_value(psutil.disk_usage("C:\\" if win.IS_WIN else "/").percent)
        except Exception:
            pass
        b = win.battery_status()
        self.g["Battery"].set_value(b.percent if b else 0, f"{int(b.percent)}%" if b else "AC")
        self._update_chips()

    # ------------------------------------------------------------------ Studio
    def _build_studio(self):
        lay = self._page("Studio")
        grid = QGridLayout()
        grid.setSpacing(12)
        lay.addLayout(grid)
        self.studio_grid, self.studio_cards = grid, []
        s = self.settings

        v = self._card(None)                                            # code
        self.studio_cards.append(v.parentWidget())
        v.addWidget(self._section("Code studio"))
        self.ws_label = QLabel()
        self.ws_label.setWordWrap(True)
        self.ws_label.setAttribute(Qt.WA_TransparentForMouseEvents)
        v.addWidget(self.ws_label)
        v.addWidget(self._lab("New code and files are created here until you change it.", muted=True))
        r = QHBoxLayout()
        b1 = self.T(GlowButton(), "Browse…")
        b1.clicked.connect(self._browse_workspace)
        b2 = self.T(GlowButton(kind="primary"), "Open in VS Code")
        b2.clicked.connect(lambda: self.submit.emit("open the project in vs code"))
        r.addWidget(b1)
        r.addWidget(b2)
        v.addLayout(r)

        v = self._card(None)                                            # recording
        self.studio_cards.append(v.parentWidget())
        v.addWidget(self._section("Screen recording"))
        r = QHBoxLayout()
        r.addWidget(self._lab("Recorder app", wrap=False))
        self.rec_app = QComboBox()
        vals = ["", "obs", "gamebar"]
        for label, val in (("Ask every time", ""), ("OBS Studio", "obs"), ("Xbox Game Bar", "gamebar")):
            self.rec_app.addItem(self._tx(label), val)
        self.rec_app.setCurrentIndex(vals.index(s["recorder_app"]) if s["recorder_app"] in vals else 0)
        self.rec_app.currentIndexChanged.connect(lambda: self._save("recorder_app", self.rec_app.currentData()))
        r.addWidget(self.rec_app, 1)
        v.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(self._lab("Minutes", wrap=False))
        self.rec_min = QSpinBox()
        self.rec_min.setRange(0, 600)
        self.rec_min.setValue(1)
        self.rec_min.setSpecialValueText("∞")
        r.addWidget(self.rec_min, 1)
        v.addLayout(r)
        r = QHBoxLayout()
        start = self.T(GlowButton(kind="primary"), "Start recording")
        start.clicked.connect(lambda: self.submit.emit("record my screen" + (f" for {self.rec_min.value()} minutes" if self.rec_min.value() else "")))
        stop = self.T(GlowButton(kind="danger"), "Stop recording")
        stop.clicked.connect(lambda: self.submit.emit("stop screen recording"))
        r.addWidget(start, 1)
        r.addWidget(stop, 1)
        v.addLayout(r)
        self.obs_pw = QLineEdit(s["obs_password"])
        self.obs_pw.setEchoMode(QLineEdit.Password)
        self.T(self.obs_pw, "OBS password (blank = auto-detect)", "setPlaceholderText")
        self.obs_pw.textChanged.connect(lambda t: self._save("obs_password", t))
        v.addWidget(self.obs_pw)

        v = self._card(None)                                            # games
        self.studio_cards.append(v.parentWidget())
        v.addWidget(self._section("Games"))
        self.games_flow = QGridLayout()
        self.games_flow.setSpacing(6)
        v.addLayout(self.games_flow)
        r = QHBoxLayout()
        rs = self.T(GlowButton(), "Rescan")
        rs.clicked.connect(self._refresh_studio)
        ad = self.T(GlowButton(), "Add game…")
        ad.clicked.connect(self._add_game)
        r.addWidget(rs)
        r.addWidget(ad)
        v.addLayout(r)

        v = self._card(None)                                            # convert
        self.studio_cards.append(v.parentWidget())
        v.addWidget(self._section("Convert files"))
        self.drop = _DropZone(self)
        self.drop.dropped.connect(self._convert_path)
        v.addWidget(self.drop)
        r = QHBoxLayout()
        r.addWidget(self._lab("Convert to", wrap=False))
        self.fmt = QComboBox()
        for f in ("pdf", "png", "jpg", "webp", "txt", "docx", "csv", "xlsx"):
            self.fmt.addItem(f.upper(), f)
        r.addWidget(self.fmt, 1)
        pick = self.T(GlowButton(), "Choose file…")
        pick.clicked.connect(self._choose_convert)
        r.addWidget(pick)
        v.addLayout(r)
        self.conv_result = QLabel("")
        self.conv_result.setWordWrap(True)
        v.addWidget(self.conv_result)

        v = self._card(lay)                                             # document font
        v.addWidget(self._section("Document font"))
        r = QHBoxLayout()
        r.addWidget(self._lab("Size", wrap=False))
        self.font_size = QSpinBox()
        self.font_size.setRange(6, 200)
        self.font_size.setValue(24)
        r.addWidget(self.font_size)
        r.addWidget(self._lab("Applies to", wrap=False))
        self.font_scope = QComboBox()
        for label, val in (("Everything", "all"), ("Titles", "title"), ("Body text", "body")):
            self.font_scope.addItem(self._tx(label), val)
        r.addWidget(self.font_scope, 1)
        v.addLayout(r)
        ap = self.T(GlowButton(kind="primary"), "Apply to the open document")
        ap.clicked.connect(self._apply_font)
        v.addWidget(ap)
        self._relayout()
        lay.addStretch()

    def _refresh_studio(self):
        ws = self.settings["workspace"]
        self.ws_label.setText(f"📁  {ws}" if ws else self._tx("Not set yet — I'll ask on your first coding command."))
        while self.games_flow.count():
            w = self.games_flow.takeAt(0).widget()
            if w:
                w.deleteLater()

        def load():
            from ..skills.games import library
            games = library(self.settings)
            QTimer.singleShot(0, lambda: self._show_games(games))
        threading.Thread(target=load, daemon=True).start()

    def _show_games(self, games):
        if not games:
            self.games_flow.addWidget(self._lab("No games found yet.", muted=True), 0, 0)
            return
        for i, (name, _) in enumerate(games[:12]):
            b = GlowButton(name)
            b.clicked.connect(lambda _=False, n=name: self.submit.emit(f"launch game {n}"))
            self.games_flow.addWidget(b, i // 2, i % 2)

    def _browse_workspace(self):
        d = QFileDialog.getExistingDirectory(self, "Project folder", self.settings["workspace"] or str(Path.home()))
        if d:
            self.settings["workspace"] = d
            self._refresh_studio()

    def _add_game(self):
        f, _ = QFileDialog.getOpenFileName(self, "Add game", str(Path.home()), "Programs (*.exe *.lnk *.url);;All files (*)")
        if f:
            games = dict(self.settings["games"] or {})
            games[Path(f).stem] = f
            self.settings["games"] = games
            self._refresh_studio()

    def _choose_convert(self):
        f, _ = QFileDialog.getOpenFileName(self, "Choose a file", str(win.known_folder("downloads")))
        if f:
            self._convert_path(f)

    def _convert_path(self, path: str):
        fmt = self.fmt.currentData()
        self.conv_result.setText("⏳ …")

        def work():
            from ..skills import convert
            try:
                msg = f"✓  {convert.convert_file(Path(path), fmt).name}"
            except convert.NeedOffice:
                msg = st.t("r.convert_need_office", self.lang)
            except convert.Unsupported:
                msg = st.t("r.convert_unsupported", self.lang, src=Path(path).suffix.lstrip(".").upper(), fmt=fmt.upper())
            except Exception as exc:
                msg = f"{type(exc).__name__}: {exc}"
            QTimer.singleShot(0, lambda: self.conv_result.setText(msg))
        threading.Thread(target=work, daemon=True).start()

    def _apply_font(self):
        prefix = {"all": "set font size to", "title": "set title font size to", "body": "set body font size to"}[self.font_scope.currentData()]
        self.submit.emit(f"{prefix} {self.font_size.value()}")

    # ------------------------------------------------------------------ Commands / Apps / Macros / Notes / History
    def _build_commands(self):
        lay = self._page("Everything you can say")
        bar = QHBoxLayout()
        self.cmd_lang = QComboBox()
        for code, label in (("en", "English"), ("hi", "हिन्दी"), ("mr", "मराठी"), ("rom", "Hinglish")):
            self.cmd_lang.addItem(label, code)
        self.cmd_search = QLineEdit()
        self.T(self.cmd_search, "Search commands…", "setPlaceholderText")
        self.cmd_lang.currentIndexChanged.connect(self._refresh_commands)
        self.cmd_search.textChanged.connect(self._refresh_commands)
        bar.addWidget(self.cmd_lang)
        bar.addWidget(self.cmd_search, 1)
        lay.addLayout(bar)
        v = self._card(lay)
        self.cmd_view = QTextBrowser()
        self.cmd_view.setMinimumHeight(360)
        self.cmd_view.setStyleSheet("background:transparent; border:none;")
        v.addWidget(self.cmd_view)

    def _refresh_commands(self):
        lang = self.cmd_lang.currentData()
        q = self.cmd_search.text().strip().casefold()
        reply = lang if lang in ("en", "hi", "mr") else "hi"
        html = []
        for intent, phrases in sorted(example_phrases(lang).items()):
            title = st.echo_template(intent, reply)
            if q and q not in (intent + " ".join(phrases) + title).casefold():
                continue
            html.append(f"<p><b style='color:#00E5FF'>{intent}</b> &nbsp;<span style='color:#8FA3C7'>{title}</span><br>"
                        + "<br>".join("&nbsp;&nbsp;• " + p.replace("<", "&lt;") for p in phrases[:6]) + "</p>")
        self.cmd_view.setHtml("".join(html) or "<i>—</i>")

    def _build_apps(self):
        lay = self._page("Apps")
        bar = QHBoxLayout()
        self.app_search = QLineEdit()
        self.T(self.app_search, "Search installed apps…", "setPlaceholderText")
        self.app_search.textChanged.connect(self._filter_apps)
        rf = GlowButton("↻")
        rf.setFixedWidth(44)
        rf.clicked.connect(lambda: self._refresh_apps(force=True))
        bar.addWidget(self.app_search, 1)
        bar.addWidget(rf)
        lay.addLayout(bar)
        v = self._card(lay)
        self.apps_list = QListWidget()
        self.apps_list.setMinimumHeight(300)
        self.apps_list.setStyleSheet("background:transparent; border:none;")
        self.apps_list.itemDoubleClicked.connect(lambda it: win.launch(it.data(Qt.UserRole)))
        v.addWidget(self.apps_list)
        r = QHBoxLayout()
        pin = self.T(GlowButton(), "Pin to panel")
        pin.clicked.connect(self._pin_selected)
        la = self.T(GlowButton(kind="primary"), "Launch")
        la.clicked.connect(lambda: self.apps_list.currentItem() and win.launch(self.apps_list.currentItem().data(Qt.UserRole)))
        r.addWidget(pin)
        r.addStretch()
        r.addWidget(la)
        v.addLayout(r)

    def _refresh_apps(self, force=False):
        if self._apps_loading:
            return
        self._apps_loading = True

        def refresh():
            try:
                apps = win.start_apps(max_age=0) if force else win.start_apps()
            except OSError:
                apps = []
            self.apps_ready.emit(apps)

        threading.Thread(target=refresh, daemon=True, name="Sutradhar-AppIndex").start()

    def _show_apps(self, apps):
        self._apps_loading = False
        self.apps_list.clear()
        for name, target in apps:
            it = QListWidgetItem(name)
            it.setData(Qt.UserRole, target)
            self.apps_list.addItem(it)
        self._filter_apps(self.app_search.text())

    def _filter_apps(self, text):
        from ..i18n.match import similarity
        for i in range(self.apps_list.count()):
            it = self.apps_list.item(i)
            it.setHidden(bool(text.strip()) and similarity(text, it.text()) < 70)

    def _pin_selected(self):
        it = self.apps_list.currentItem()
        if not it:
            return
        key = next((k for k, spec in lx.APPS.items() if spec["en"].casefold() == it.text().casefold()
                    or any(s.casefold() == it.text().casefold() for s in spec["start"])), it.text())
        pins = list(self.settings["pinned"])
        if key not in pins:
            pins.append(key)
            self.settings["pinned"] = pins
            self.pins_changed.emit()

    def _build_macros(self):
        lay = self._page("Macros")
        v = self._card(lay)
        hint = QLabel("Say “record macro <name>”, do your steps, then “stop recording”. Replay: “run macro <name>”.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED.name()};")
        v.addWidget(hint)
        self.macro_list = QListWidget()
        self.macro_list.setMinimumHeight(220)
        self.macro_list.setStyleSheet("background:transparent; border:none;")
        v.addWidget(self.macro_list)
        r = QHBoxLayout()
        self.macro_name = QLineEdit()
        self.T(self.macro_name, "macro name", "setPlaceholderText")
        rec = self.T(GlowButton(), "Record")
        rec.clicked.connect(lambda: self.macro_name.text().strip() and self.submit.emit(f"record macro {self.macro_name.text().strip()}"))
        stop = self.T(GlowButton(), "Stop & save")
        stop.clicked.connect(lambda: self.submit.emit("stop recording"))
        run = self.T(GlowButton(kind="primary"), "Run")
        run.clicked.connect(lambda: self.macro_list.currentItem() and self.submit.emit(f"run macro {self.macro_list.currentItem().text()}"))
        for x in (self.macro_name, rec, stop, run):
            r.addWidget(x)
        v.addLayout(r)

    def _refresh_macros(self):
        from ..core import macros
        self.macro_list.clear()
        self.macro_list.addItems(macros.list_macros(self.engine.store.macro_dir))

    def _build_notes(self):
        lay = self._page("Notes & timers")
        v = self._card(lay, "Notes")
        self.notes_list = QListWidget()
        self.notes_list.setMinimumHeight(200)
        self.notes_list.setStyleSheet("background:transparent; border:none;")
        v.addWidget(self.notes_list)
        v = self._card(lay, "Running timers")
        self.timers_list = QListWidget()
        self.timers_list.setMaximumHeight(110)
        self.timers_list.setStyleSheet("background:transparent; border:none;")
        v.addWidget(self.timers_list)

    def _refresh_notes(self):
        self.notes_list.clear()
        for n in reversed(self.engine.store.notes.items):
            self.notes_list.addItem(f"{dt.datetime.fromtimestamp(n['ts']):%d %b %H:%M}   {n['text']}")
        self.timers_list.clear()
        for t in self.engine.scheduler.pending():
            self.timers_list.addItem(f"{int(t['end'] - time.time())}s   {t.get('label', '')}")

    def _build_history(self):
        lay = self._page("History")
        v = self._card(lay)
        self.hist = QTableWidget(0, 6)
        self.hist.setMinimumHeight(360)
        self.hist.setStyleSheet("background:transparent; border:none;")
        self.hist.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.hist.verticalHeader().hide()
        self.hist.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hist.setHorizontalHeaderLabels(["Time", "You said", "Understood as", "Confidence", "Result", "ms"])
        v.addWidget(self.hist)
        for e in self.engine.store.history.items[-100:]:
            self.add_history(e)

    def add_history(self, e: dict):
        self.hist.insertRow(0)
        vals = [dt.datetime.fromtimestamp(e["ts"]).strftime("%H:%M:%S"), e["raw"], e.get("intent") or "—",
                f"{int(e.get('conf', 0) * 100)}%", e["msg"], str(e.get("ms", ""))]
        for i, v in enumerate(vals):
            it = QTableWidgetItem(v)
            if not e.get("ok"):
                it.setForeground(QColor("#FFB3B3"))
            self.hist.setItem(0, i, it)

    # ------------------------------------------------------------------ Insights (Habit Memory)
    def _toggle_row(self, v, key, label_en):
        r = QHBoxLayout()
        sw = Switch(bool(self.settings[key]))
        sw.toggled.connect(lambda on: (self._save(key, on), self._refresh_insights()))
        r.addWidget(sw)
        r.addWidget(self._lab(label_en, wrap=False))
        r.addStretch()
        v.addLayout(r)
        return sw

    def _build_insights(self):
        lay = self._page("Insights")
        v = self._card(lay, accent=QColor("#B9A8FF"))
        self.sw_learn = self._toggle_row(v, "learn_enabled", "Learn from my usage")
        self.sw_obs = self._toggle_row(v, "learn_activity", "Also notice which apps I use")
        self.learn_state = QLabel()
        self.learn_state.setWordWrap(True)
        v.addWidget(self.learn_state)
        v.addWidget(self._lab("Everything stays on this PC. Only app names and actions are stored — never screen content or what you type.", muted=True))
        v = self._card(lay, "When you do things")
        self.hour_chart = BarChart()
        v.addWidget(self.hour_chart)
        v = self._card(lay, "Most used")
        self.top_list = QLabel()
        self.top_list.setWordWrap(True)
        v.addWidget(self.top_list)
        v = self._card(lay, "Phrases I learned from you")
        self.phrase_box = QVBoxLayout()
        v.addLayout(self.phrase_box)
        v = self._card(lay, "Routines")
        self.routine_lbl = QLabel()
        self.routine_lbl.setWordWrap(True)
        v.addWidget(self.routine_lbl)
        wipe = self.T(GlowButton(kind="danger"), "Erase everything I learned")
        wipe.clicked.connect(lambda: (self.engine.learn.forget_all(), self._refresh_insights()))
        lay.addWidget(wipe, 0, Qt.AlignRight)
        lay.addStretch()

    def _clear_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def _refresh_insights(self):
        L, s = self.engine.learn, self.settings
        self.sw_learn.setChecked(bool(s["learn_enabled"]))
        self.sw_obs.setChecked(bool(s["learn_activity"]))
        ins = L.insights()
        self.learn_state.setText("🧠 " + (f"{ins['events']} events" if s["learn_enabled"] else self._tx("Learning is OFF — nothing is recorded.")))
        self.hour_chart.set_values(ins["by_hour"])
        nothing = self._tx("Nothing yet.")
        self.top_list.setText("\n".join(f"{c}×   {sig.split('|')[1] or sig.split('|')[0]}   ·   {sig.split('|')[0]}" for sig, c in ins["top"]) or nothing)
        self._clear_layout(self.phrase_box)
        if not ins["phrases"]:
            self.phrase_box.addWidget(QLabel(nothing))
        for norm, row in list(ins["phrases"].items())[:10]:
            r = QHBoxLayout()
            rm = GlowButton("✕")
            rm.setFixedWidth(40)
            rm.setToolTip(self._tx("Remove"))
            rm.clicked.connect(lambda _=False, n=norm: (L.forget_phrase(n), self._refresh_insights()))
            r.addWidget(QLabel(f"“{norm}”  →  {row['intent']}"), 1)
            r.addWidget(rm)
            self.phrase_box.addLayout(r)
        self.routine_lbl.setText("\n".join(f"▶ {r['name']}: " + " → ".join(x["intent"] for x in r["steps"]) for r in ins["routines"]) or nothing)

    # ------------------------------------------------------------------ Settings (auto-saved)
    def _save(self, key, value):
        self.settings[key] = value
        self._debounce.start(350)

    def _build_settings(self):
        lay = self._page("Settings")
        s = self.settings

        def combo(items, key):
            c = QComboBox()
            for label, val in items:
                c.addItem(label, val)
            vals = [v for _, v in items]
            c.setCurrentIndex(vals.index(s[key]) if s[key] in vals else 0)
            c.currentIndexChanged.connect(lambda: self._save(key, c.currentData()))
            return c

        def slider(key, lo, hi, suffix=""):
            row = QHBoxLayout()
            sl = QSlider(Qt.Horizontal)
            sl.setRange(lo, hi)
            sl.setValue(int(s[key]))
            val = QLabel(f"{int(s[key])}{suffix}")
            val.setFixedWidth(60)
            sl.valueChanged.connect(lambda v: (val.setText(f"{v}{suffix}"), self._save(key, v)))
            row.addWidget(sl, 1)
            row.addWidget(val)
            return row

        def switch(key, label_en):
            row = QHBoxLayout()
            sw = Switch(bool(s[key]))
            if key == "wake_enabled":
                self.wake_switch = sw
            sw.toggled.connect(lambda on: (self._save(key, on), self._apply_motion() if key == "reduce_motion" else None))
            row.addWidget(sw)
            row.addWidget(self._lab(label_en, wrap=False))
            row.addStretch()
            return row

        def labeled(label_en, widget):
            row = QHBoxLayout()
            lb = self._lab(label_en, wrap=False)
            lb.setMinimumWidth(200)
            row.addWidget(lb)
            (row.addLayout if isinstance(widget, QHBoxLayout) else row.addWidget)(widget, 1)
            return row

        def spin(key, lo, hi, step=None, dec=False):
            w = QDoubleSpinBox() if dec else QSpinBox()
            w.setRange(lo, hi)
            if step:
                w.setSingleStep(step)
            w.setValue(float(s[key]) if dec else int(s[key]))
            w.valueChanged.connect(lambda x: self._save(key, x))
            return w

        def line(key, transform=lambda t: t, default=""):
            w = QLineEdit(", ".join(s[key]) if isinstance(s[key], list) else str(s[key]))
            w.editingFinished.connect(lambda: self._save(key, transform(w.text()) or default))
            return w

        v = self._card(lay, "Voice")
        v.addLayout(labeled("Reply language", combo([("Auto", "auto"), ("English", "en"), ("हिन्दी", "hi"), ("मराठी", "mr")], "ui_lang")))
        g = QHBoxLayout()
        self.g_f, self.g_m = self.T(GlowButton(), "Female"), self.T(GlowButton(), "Male")
        for b, val in ((self.g_f, "female"), (self.g_m, "male")):
            b.setCheckable(True)
            b.setChecked(s["voice_gender"] == val)
            b.clicked.connect(lambda _=False, v_=val: self._set_gender(v_))
            g.addWidget(b)
        v.addLayout(labeled("Voice gender", g))
        v.addLayout(labeled("Voice style", combo([("Natural", "natural"), ("Holo (AI glow)", "holo"), ("Warm", "warm")], "voice_style")))
        v.addLayout(labeled("Speed", slider("voice_rate", -30, 40, "%")))
        v.addLayout(labeled("Pitch", slider("voice_pitch", -20, 20, " Hz")))
        v.addLayout(labeled("Volume", slider("voice_volume", 20, 100, "%")))
        v.addLayout(labeled("What to speak", combo([("Everything", "all"), ("Only answers", "answers"), ("Nothing", "off")], "speak_mode")))
        v.addLayout(switch("earcons", "Chimes when listening"))
        v.addLayout(switch("tts_enabled", "Speak replies"))
        test = self.T(GlowButton(kind="primary"), "Test voice")
        test.clicked.connect(self._test_voice)
        v.addWidget(test)

        v = self._card(lay, "Listening")
        v.addLayout(labeled("Speech recognition", combo([("Auto (online when available)", "auto"), ("Online (Google)", "online"), ("Offline (Whisper)", "offline")], "stt_mode")))
        v.addLayout(labeled("Offline model", combo([("tiny — fastest", "tiny"), ("base", "base"), ("small — best for Marathi", "small"), ("medium — most accurate", "medium")], "whisper_model")))
        v.addLayout(switch("wake_enabled", "Wake word"))
        v.addLayout(labeled("Wake words", line("wake_words", lambda t: [x.strip() for x in t.split(",") if x.strip()])))
        v.addLayout(labeled("Keep mic warm (seconds)", spin("mic_warm_seconds", 0, 600)))
        v.addLayout(labeled("Wait after you stop talking (s)", spin("end_silence", 0.3, 1.5, 0.05, True)))
        v.addLayout(switch("preload_models", "Load speech model at start"))

        v = self._card(lay, "Behaviour & safety")
        v.addLayout(labeled("Ask first when confidence is below", spin("confirm_threshold", 0.3, 1.0, 0.05, True)))
        v.addLayout(labeled("Countdown before risky voice actions (s)", spin("ghost_delay", 0, 10, 0.5, True)))
        v.addLayout(labeled("Home city (weather)", line("home_city", str.strip)))
        v.addLayout(switch("allow_shell", "Allow shell commands (advanced)"))

        v = self._card(lay, "Local AI (Ollama)")
        v.addLayout(switch("ollama_enabled", "Use local AI"))
        v.addWidget(line("ollama_model", str.strip, "qwen2.5:3b"))
        v.addLayout(switch("api_enabled", "Local API"))

        v = self._card(lay, "Appearance & performance")
        v.addLayout(switch("reduce_motion", "Reduce motion (faster on slow PCs)"))
        v.addLayout(switch("autostart", "Start with Windows"))
        lay.addStretch()

    def _apply_motion(self):
        on = bool(self.settings["reduce_motion"])
        ANIM.set_enabled(not on)
        self.bg.static = on
        self.bg.update()

    def _set_gender(self, val: str):
        self.g_f.setChecked(val == "female")
        self.g_m.setChecked(val == "male")
        self._save("voice_gender", val)

    def _test_voice(self):
        sample = {"en": "Hello! I'm Sutradhar. How does this voice sound?",
                  "hi": "नमस्ते! मैं सूत्रधार हूँ। यह आवाज़ कैसी लग रही है?",
                  "mr": "नमस्कार! मी सूत्रधार आहे. हा आवाज कसा वाटतो?"}[self.lang]
        if self.engine.speaker:
            self.engine.speaker(sample, self.lang)


class _LogoHero(QWidget):
    def __init__(self, dash: Dashboard):
        super().__init__()
        self.dash = dash
        self.setFixedSize(150, 150)
        ANIM.register(self)

    def tick(self):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        paint_logo(p, QPointF(75, 75), 68, ACCENT, ANIM.t * 1.2, self.dash.level)


class _DropZone(GlowCard):
    dropped = Signal(str)

    def __init__(self, dash: Dashboard):
        super().__init__(radius=14, accent=QColor("#8C6CFF"))
        self.setAcceptDrops(True)
        self.setMinimumHeight(86)
        v = QVBoxLayout(self)
        self.lb = QLabel()
        self.lb.setAlignment(Qt.AlignCenter)
        self.lb.setAttribute(Qt.WA_TransparentForMouseEvents)
        dash.T(self.lb, "Drop a file here")
        v.addWidget(self.lb)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.dropped.emit(u.toLocalFile())
                break
