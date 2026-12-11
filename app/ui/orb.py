"""The floating orb: always-on-top, draggable, reacts to the microphone and to what Sutradhar is doing."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .logo import paint_logo
from .theme import STATE_COLOR


class OrbWidget(QWidget):
    clicked = Signal()
    double_clicked = Signal()
    context_requested = Signal(QPoint)
    moved = Signal(QPoint)
    file_dropped = Signal(str)

    SIZE = 124

    def __init__(self, accent: str = "#00E5FF"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setToolTip("Sutradhar  ·  click: panel   double-click: listen   right-click: menu")
        self.accent = accent
        self.state = "idle"
        self.level = 0.0
        self.online = True
        self.recording = False
        self._dropping = False
        self.setAcceptDrops(True)
        self._phase = 0.0
        self._last_tick = time.monotonic()
        self._wake_status = "off"
        self._drag = None
        self._moved = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._reduce_motion = False
        self._timer.setInterval(33)
        self._single_click = QTimer(self)
        self._single_click.setSingleShot(True)
        self._single_click.timeout.connect(self.clicked.emit)

    # -- public
    def _sync_animation(self):
        if self.isVisible() and not self._reduce_motion:
            if not self._timer.isActive():
                self._last_tick = time.monotonic()
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_animation()

    def hideEvent(self, event):
        self._timer.stop()
        self._single_click.stop()
        super().hideEvent(event)

    def set_reduce_motion(self, on: bool):
        self._reduce_motion = on
        self._sync_animation()

    def set_state(self, s: str):
        target = s if s in STATE_COLOR else "idle"
        if target == self.state:
            return
        self.state = target
        self._sync_animation()

    def set_level(self, v: float):
        self.level = max(self.level * 0.6, min(1.0, v))   # fast attack, smooth release

    def set_online(self, online: bool):
        if self.online != online:
            self.online = online
            self.update()

    def set_recording(self, on: bool):
        self.recording = on
        self._sync_animation()

    def set_wake_status(self, status: str):
        self._wake_status = status
        label = {"off": "off", "starting": "loading offline model", "armed": "ready — say Hey Jarvis", "paused": "paused during activity", "error": "unavailable — check voice setup"}.get(status, status)
        self.setToolTip(f"Sutradhar · click: panel · double-click: listen · right-click: menu\nWake word: {label}")
        self.update()

    def _color(self) -> QColor:
        return QColor(self.accent if self.state == "idle" else STATE_COLOR[self.state])

    def _tick(self):
        speed = {"idle": 0.6, "listening": 1.2, "processing": 3.0, "executing": 2.0, "speaking": 1.4, "error": 0.4}[self.state]
        now = time.monotonic()
        dt = min(0.25, max(0.0, now - self._last_tick))
        self._last_tick = now
        self._phase += dt * speed
        self.level *= 0.92
        if self.isVisible():
            self.update()

    # -- painting
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        col = self._color()
        t = self._phase
        breathe = 1.0 + 0.04 * math.sin(t * 2.2)
        R = 31 * breathe

        glow = QRadialGradient(c, R * 1.9)
        g0 = QColor(col); g0.setAlpha(110 + int(60 * self.level))
        g1 = QColor(col); g1.setAlpha(0)
        glow.setColorAt(0.35, g0); glow.setColorAt(1.0, g1)
        p.setPen(Qt.NoPen); p.setBrush(QBrush(glow)); p.drawEllipse(c, R * 1.9, R * 1.9)

        core = QRadialGradient(c - QPointF(6, 8), R * 1.2)
        core.setColorAt(0.0, QColor(30, 60, 110, 245)); core.setColorAt(1.0, QColor(6, 12, 28, 250))
        p.setBrush(QBrush(core)); p.setPen(QPen(col, 2)); p.drawEllipse(c, R, R)

        for k, (rad, width, span) in enumerate(((R + 7, 2.2, 110), (R + 13, 1.6, 70), (R + 19, 1.2, 40))):
            pen = QPen(col, width, Qt.SolidLine, Qt.RoundCap)
            ca = QColor(col); ca.setAlpha(230 - k * 55); pen.setColor(ca); p.setPen(pen); p.setBrush(Qt.NoBrush)
            rect = QRectF(c.x() - rad, c.y() - rad, rad * 2, rad * 2)
            direction = -1 if k % 2 else 1
            start = (t * 60 * (k + 1) * direction) % 360
            for seg in range(3 if k == 0 else 2):
                p.drawArc(rect, int((start + seg * 360 / (3 if k == 0 else 2)) * 16), int(span * 16))

        if self.state == "listening":
            n = 44
            for i in range(n):
                a = i / n * 2 * math.pi
                amp = 3 + self.level * 22 * (0.45 + 0.55 * abs(math.sin(i * 0.9 + t * 7)))
                r1, r2 = R + 20, min(self.width() / 2 - 2, R + 20 + amp)
                pen = QPen(col, 2, Qt.SolidLine, Qt.RoundCap); p.setPen(pen)
                p.drawLine(QPointF(c.x() + math.cos(a) * r1, c.y() + math.sin(a) * r1),
                           QPointF(c.x() + math.cos(a) * r2, c.y() + math.sin(a) * r2))
        elif self.state == "processing":
            for i in range(10):
                a = t * 4 - i * 0.32
                cc = QColor(col); cc.setAlpha(255 - i * 24); p.setBrush(cc); p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(c.x() + math.cos(a) * (R + 26), c.y() + math.sin(a) * (R + 26)), 3.2 - i * 0.2, 3.2 - i * 0.2)
        elif self.state in ("executing", "speaking"):
            for i in range(3):
                ph = (t * 0.8 + i / 3) % 1.0
                cc = QColor(col); cc.setAlpha(int(200 * (1 - ph))); p.setPen(QPen(cc, 2)); p.setBrush(Qt.NoBrush)
                rr = R + 6 + ph * 26
                p.drawEllipse(c, rr, rr)

        paint_logo(p, c, R * 0.86, col, t * 1.6, min(1.0, self.level + (0.25 if self.state in ("executing", "speaking") else 0.0)))

        if self.recording:                                   # red record beacon
            pulse = 0.5 + 0.5 * math.sin(t * 9)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 60, 80, int(90 + 120 * pulse)))
            p.drawEllipse(QPointF(c.x() - R * 0.78, c.y() - R * 0.78), 8 + 2 * pulse, 8 + 2 * pulse)
            p.setBrush(QColor(255, 70, 90))
            p.drawEllipse(QPointF(c.x() - R * 0.78, c.y() - R * 0.78), 5, 5)

        if self._dropping:                                   # "drop your file here"
            p.setBrush(Qt.NoBrush)
            for k in range(2):
                p.setPen(QPen(QColor(255, 255, 255, 230 - k * 90), 2, Qt.DashLine))
                p.drawEllipse(c, R + 14 + k * 7 + 3 * math.sin(t * 8), R + 14 + k * 7 + 3 * math.sin(t * 8))
            p.setPen(QColor(255, 255, 255))
            p.drawText(QRectF(c.x() - 20, c.y() - 14, 40, 28), Qt.AlignCenter, "⬇")

        dot = QColor("#00FF9C" if self.online else "#FFB300")
        p.setBrush(dot); p.setPen(QPen(QColor(6, 12, 28), 2))
        p.drawEllipse(QPointF(c.x() + R * 0.78, c.y() + R * 0.78), 5, 5)

        if self._wake_status == "armed":
            p.setPen(QPen(QColor("#00FF9C"), 1.6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(c.x()-3, c.y()+R+12, 6, 9), 3, 3)
            p.drawArc(QRectF(c.x()-6, c.y()+R+13, 12, 11), 180*16, 180*16)
            p.drawLine(QPointF(c.x(), c.y()+R+24), QPointF(c.x(), c.y()+R+27))

    # -- interaction
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved = False
        elif e.button() == Qt.RightButton:
            self.context_requested.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            new = e.globalPosition().toPoint() - self._drag
            if (new - self.pos()).manhattanLength() > 3:
                self._moved = True
            from . import clamp_widget
            self.move(clamp_widget(self, new))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._drag is not None:
            self._drag = None
            if self._moved:
                self._snap()
                self.moved.emit(self.pos())
            else:
                self._single_click.start(QApplication.doubleClickInterval())

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._single_click.stop()
            self._drag = None
            self.double_clicked.emit()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            self._dropping = True
            self.update()
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self._dropping = False
        self.update()

    def dropEvent(self, e):
        self._dropping = False
        self.update()
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.file_dropped.emit(u.toLocalFile())
                break

    def _snap(self):
        scr = self.screen().availableGeometry()
        x, y = self.x(), self.y()
        margin = 4
        if x < scr.left() + 40:
            x = scr.left() + margin
        elif x + self.width() > scr.right() - 40:
            x = scr.right() - self.width() - margin
        y = max(scr.top() + margin, min(y, scr.bottom() - self.height() - margin))
        self.move(x, y)
