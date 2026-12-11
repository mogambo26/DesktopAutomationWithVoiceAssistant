"""Animation toolkit: one shared clock drives every effect, so a dozen glowing cards cost almost nothing at rest.

Widgets register with ANIM; each ``tick`` only repaints if something actually moved.
Set Settings -> Performance -> "Reduce motion" for low-end PCs (the clock stops and everything is static).
"""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QCursor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QPushButton, QStackedWidget, QWidget

ACCENT = QColor("#00E5FF")
VIOLET = QColor("#8C6CFF")
TEXT = QColor("#E6F0FF")
MUTED = QColor("#8FA3C7")
HOUR_LABEL_EVERY = 3        # the 24-hour histogram prints a tick label every third bar


def rgba(c: QColor, a: int) -> QColor:
    x = QColor(c)
    x.setAlpha(max(0, min(255, int(a))))
    return x


def lerp(a, b, t):
    return a + (b - a) * t


class Animator:
    """Shared 40 fps clock."""
    def __init__(self):
        self.items: list = []
        self.timer = QTimer()
        self.timer.setInterval(25)
        self.timer.timeout.connect(self._tick)
        self.enabled = True
        self.t0 = time.monotonic()

    @property
    def t(self) -> float:
        return time.monotonic() - self.t0

    def register(self, w):
        self.items.append(w)
        if self.enabled and not self.timer.isActive():
            self.timer.start()

    def set_enabled(self, on: bool):
        self.enabled = on
        if on:
            self.timer.start()
        else:
            self.timer.stop()

    def _tick(self):
        alive = []
        for w in self.items:
            try:
                if w.isVisible():
                    changed = w.tick()
                    if changed:
                        alive.append(w)
                else:
                    # widget hidden — still track but don't repaint
                    alive.append(w)
            except RuntimeError:                   # underlying C++ widget deleted
                pass
        self.items = alive


ANIM = Animator()


class _Hoverable:
    """Mixin: smooth 0..1 hover value that also follows through child widgets."""
    def _init_hover(self):
        self._h = 0.0
        self._mouse = QPointF(0, 0)
        self._sheen = 1.0
        self._was_hover = False
        ANIM.register(self)

    def _tick_hover(self) -> bool:
        over = self.underMouse()
        target = 1.0 if over else 0.0
        if over and not self._was_hover:
            self._sheen = 0.0
        self._was_hover = over
        changed = False
        if abs(self._h - target) > 0.004:
            self._h = lerp(self._h, target, 0.22)
            changed = True
        if self._sheen < 1.0:
            self._sheen = min(1.0, self._sheen + 0.045)
            changed = True
        if over:
            p = self.mapFromGlobal(QCursor.pos())
            if (QPointF(p) - self._mouse).manhattanLength() > 0.5:
                self._mouse = QPointF(p)
                changed = True
        return changed


class GlowCard(QFrame, _Hoverable):
    """Glass card: border ignites, a spotlight follows the cursor and a sheen sweeps across on hover."""
    def __init__(self, parent=None, radius=16, accent: QColor | None = None, pad=14):
        super().__init__(parent)
        self.radius, self.accent = radius, accent or ACCENT
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setContentsMargins(pad, pad, pad, pad)
        self._init_hover()
        self._appear = 1.0
        self._appear_delay = 0
        self._born = time.monotonic()

    def entrance(self, delay_ms: int = 0):
        self._appear, self._born, self._appear_delay = 0.0, time.monotonic(), delay_ms / 1000.0

    def tick(self):
        ch = self._tick_hover()
        if self._appear < 1.0:
            self._appear = min(1.0, max(0.0, (time.monotonic() - self._born - self._appear_delay) / 0.45))
            ch = True
        if ch:
            self.update()

    def paintEvent(self, _):
        if self._appear <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ease = 1 - (1 - self._appear) ** 3
        p.setOpacity(ease)
        p.translate(0, (1 - ease) * 14)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(r, self.radius, self.radius)
        h = self._h
        base = QLinearGradient(r.topLeft(), r.bottomRight())
        base.setColorAt(0, QColor(24, 40, 78, int(150 + 40 * h)))
        base.setColorAt(1, QColor(10, 18, 40, int(170 + 30 * h)))
        p.fillPath(path, base)
        if h > 0.01:                                               # cursor spotlight
            sp = QRadialGradient(self._mouse, max(self.width(), 180) * 0.7)
            sp.setColorAt(0, rgba(self.accent, 70 * h))
            sp.setColorAt(1, rgba(self.accent, 0))
            p.setClipPath(path)
            p.fillRect(r, QBrush(sp))
            if self._sheen < 1.0:                                  # diagonal light sweep
                x = lerp(-0.3, 1.3, self._sheen) * self.width()
                band = QLinearGradient(x - 60, 0, x + 60, self.height() * 0.6)
                band.setColorAt(0, rgba(QColor("white"), 0))
                band.setColorAt(0.5, rgba(QColor("white"), 34 * h))
                band.setColorAt(1, rgba(QColor("white"), 0))
                p.fillRect(r, QBrush(band))
            p.setClipping(False)
            for i, (w, a) in enumerate(((7, 14), (4, 26), (2, 44))):      # outer glow
                p.setPen(QPen(rgba(self.accent, a * h), w))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
        p.setPen(QPen(rgba(self.accent, lerp(55, 230, h)), 1.2 + 0.5 * h))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)


class GlowButton(QPushButton, _Hoverable):
    """Button with hover glow and a click ripple. kind: 'normal' | 'primary' | 'danger'."""
    def __init__(self, text="", kind="normal", parent=None):
        super().__init__(text, parent)
        self.kind = kind
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(34)
        self._ripple = None                    # (x, y, progress)
        self._init_hover()
        self.setFlat(True)

    def tick(self):
        ch = self._tick_hover()
        if self._ripple:
            x, y, pr = self._ripple
            pr += 0.06
            self._ripple = None if pr >= 1 else (x, y, pr)
            ch = True
        if ch:
            self.update()

    def mousePressEvent(self, e):
        self._ripple = (e.position().x(), e.position().y(), 0.0)
        super().mousePressEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        path = QPainterPath()
        path.addRoundedRect(r, 11, 11)
        h = self._h
        col = {"normal": ACCENT, "primary": ACCENT, "danger": QColor("#FF5470")}[self.kind]
        if self.isChecked():
            h = max(h, 0.9)
        if self.kind == "normal":
            p.fillPath(path, QColor(26, 44, 84, int(150 + 60 * h)))
            tcol = TEXT
        else:
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, rgba(col, 235))
            g.setColorAt(1, rgba(col.darker(130 if self.kind == "primary" else 110), 235))
            p.fillPath(path, g)
            tcol = QColor("#04101F") if self.kind == "primary" else QColor("white")
        if h > 0.01:
            for w, a in ((6, 16), (3, 30)):
                p.setPen(QPen(rgba(col, a * h), w))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
        p.setPen(QPen(rgba(col, lerp(70, 255, h)), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        if self._ripple:
            x, y, pr = self._ripple
            p.setClipPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(QColor("white"), 70 * (1 - pr)))
            p.drawEllipse(QPointF(x, y), pr * self.width() * 0.9, pr * self.width() * 0.9)
            p.setClipping(False)
        p.setPen(tcol)
        f = self.font()
        f.setBold(self.kind != "normal")
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, self.text())


class NavButton(QPushButton, _Hoverable):
    def __init__(self, icon: str, text: str, parent=None):
        super().__init__(parent)
        self.icon_text, self.label = icon, text
        self.compact = False
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(42)
        self._active = 0.0
        self._init_hover()

    def set_label(self, text: str):
        self.label = text
        self.update()

    def tick(self):
        ch = self._tick_hover()
        target = 1.0 if self.isChecked() else 0.0
        if abs(self._active - target) > 0.004:
            self._active = lerp(self._active, target, 0.2)
            ch = True
        if ch:
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 2, -3, -2)
        a, h = self._active, self._h
        path = QPainterPath()
        path.addRoundedRect(r, 11, 11)
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, rgba(ACCENT, 70 * a + 30 * h))
        g.setColorAt(1, rgba(ACCENT, 0))
        p.fillPath(path, g)
        bar_h = (r.height() - 12) * max(a, 0.25 * h)
        p.setPen(Qt.NoPen)
        p.setBrush(rgba(ACCENT, 255 * max(a, 0.6 * h)))
        p.drawRoundedRect(QRectF(r.left(), r.center().y() - bar_h / 2, 3.5, bar_h), 2, 2)
        p.setPen(rgba(TEXT, lerp(165, 255, max(a, h))))
        f = QFont(self.font())
        f.setPixelSize(17)
        p.setFont(f)
        icon_rect = QRectF(r.left() + 10 + 3 * h, r.top(), 28, r.height())
        p.drawText(icon_rect, Qt.AlignCenter, self.icon_text)
        if not self.compact:
            f.setPixelSize(13)
            f.setBold(a > 0.5)
            p.setFont(f)
            p.drawText(QRectF(r.left() + 46 + 3 * h, r.top(), r.width() - 50, r.height()), Qt.AlignVCenter | Qt.AlignLeft, self.label)


class AuroraBackground(QWidget):
    """Deep-space gradient, drifting aurora, a living particle network that leans away from the cursor."""
    N = 46

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        rnd = random.Random(7)
        self.pts = [[rnd.random(), rnd.random(), rnd.uniform(-0.012, 0.012), rnd.uniform(-0.012, 0.012)] for _ in range(self.N)]
        self.static = False
        ANIM.register(self)

    def tick(self):
        if self.static:
            return
        changed = False
        for pt in self.pts:
            old = (pt[0], pt[1])
            pt[0] = (pt[0] + pt[2] * 0.05) % 1.0
            pt[1] = (pt[1] + pt[3] * 0.05) % 1.0
            if pt[0] != old[0] or pt[1] != old[1]:
                changed = True
        if changed:
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor("#070C1E"))
        g.setColorAt(0.55, QColor("#0A1230"))
        g.setColorAt(1, QColor("#050816"))
        p.fillRect(self.rect(), g)
        t = ANIM.t
        for i, (col, ox, oy, s) in enumerate(((ACCENT, 0.15, 0.2, 0.55), (VIOLET, 0.85, 0.35, 0.6), (QColor("#00FFA3"), 0.5, 1.0, 0.5))):
            cx = w * (ox + 0.08 * math.sin(t * 0.21 + i * 2))
            cy = h * (oy + 0.08 * math.cos(t * 0.17 + i))
            rg = QRadialGradient(QPointF(cx, cy), max(w, h) * s)
            rg.setColorAt(0, rgba(col, 34))
            rg.setColorAt(1, rgba(col, 0))
            p.fillRect(self.rect(), QBrush(rg))
        if self.static:
            return
        mouse = self.mapFromGlobal(QCursor.pos())
        pos = []
        for x, y, _, _ in self.pts:
            px, py = x * w, y * h
            dx, dy = px - mouse.x(), py - mouse.y()
            d = math.hypot(dx, dy)
            if d < 140 and d > 0:
                push = (140 - d) / 140 * 26
                px, py = px + dx / d * push, py + dy / d * push
            pos.append((px, py))
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                d = math.hypot(pos[i][0] - pos[j][0], pos[i][1] - pos[j][1])
                if d < 120:
                    p.setPen(QPen(rgba(ACCENT, (1 - d / 120) * 46), 0.8))
                    p.drawLine(QPointF(*pos[i]), QPointF(*pos[j]))
        p.setPen(Qt.NoPen)
        for i, (px, py) in enumerate(pos):
            p.setBrush(rgba(ACCENT, 90 + 50 * math.sin(t * 1.5 + i)))
            p.drawEllipse(QPointF(px, py), 1.7, 1.7)


class RingGauge(QWidget):
    """Animated arc gauge with glow; ``set_value`` eases to the new value."""
    def __init__(self, title: str, color: QColor = ACCENT, parent=None):
        super().__init__(parent)
        self.title, self.color = title, color
        self.value = self.shown = 0.0
        self.text = "—"
        self.setMinimumSize(96, 112)
        ANIM.register(self)

    def set_value(self, v: float, text: str | None = None):
        self.value = max(0.0, min(100.0, v))
        self.text = text if text is not None else f"{int(v)}%"

    def tick(self):
        if abs(self.shown - self.value) > 0.15:
            self.shown = lerp(self.shown, self.value, 0.12)
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height() - 22) - 10
        c = QPointF(self.width() / 2, 6 + side / 2 + 4)
        rect = QRectF(c.x() - side / 2, c.y() - side / 2, side, side)
        p.setPen(QPen(QColor(255, 255, 255, 24), 7, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 225 * 16, -270 * 16)
        span = -270 * self.shown / 100
        hot = self.color if self.shown < 80 else QColor("#FF5470")
        for w, a in ((13, 26), (9, 50), (6, 255)):
            p.setPen(QPen(rgba(hot, a), w, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 225 * 16, int(span * 16))
        p.setPen(TEXT)
        f = QFont(self.font())
        f.setPixelSize(int(side * 0.26))
        f.setBold(True)
        p.setFont(f)
        p.drawText(rect, Qt.AlignCenter, self.text)
        f.setPixelSize(11)
        f.setBold(False)
        p.setFont(f)
        p.setPen(MUTED)
        p.drawText(QRectF(0, self.height() - 20, self.width(), 18), Qt.AlignCenter, self.title)


class BarChart(QWidget):
    """24 bars with an animated grow-in and a hover read-out."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = [0] * 24
        self.shown = [0.0] * 24
        self.setMouseTracking(True)
        self.setMinimumHeight(110)
        self._hover = -1
        ANIM.register(self)

    def set_values(self, v):
        self.values = list(v)[:24] + [0] * (24 - len(v))

    def tick(self):
        mx = max(self.values + [1])
        ch = False
        for i, v in enumerate(self.values):
            tgt = v / mx
            if abs(self.shown[i] - tgt) > 0.004:
                self.shown[i] = lerp(self.shown[i], tgt, 0.14)
                ch = True
        if ch:
            self.update()

    def mouseMoveEvent(self, e):
        i = int(e.position().x() / max(1, self.width()) * 24)
        if i != self._hover:
            self._hover = i
            self.update()

    def leaveEvent(self, _):
        self._hover = -1
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height() - 18
        bw = w / 24
        for i in range(24):
            bh = max(3, self.shown[i] * (h - 16))
            r = QRectF(i * bw + 2, h - bh, bw - 4, bh)
            hot = i == self._hover
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, rgba(ACCENT if not hot else QColor("white"), 230))
            g.setColorAt(1, rgba(VIOLET, 140))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, 3, 3)
            if i % HOUR_LABEL_EVERY == 0:
                p.setPen(MUTED)
                p.drawText(QRectF(i * bw, h + 2, bw * HOUR_LABEL_EVERY, 14), Qt.AlignLeft, f"{i:02d}")
        if self._hover >= 0:
            p.setPen(TEXT)
            p.drawText(QRectF(0, 0, w, 14), Qt.AlignRight, f"{self._hover:02d}:00 — {self.values[self._hover]}")


class Visualizer(QWidget):
    """Mirrored voice bars. Idle = gentle shimmer; listening = follows the microphone."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.level = 0.0
        self.bars = [0.0] * 40
        self.active = False
        self.setMinimumHeight(64)
        ANIM.register(self)

    def push(self, v: float):
        self.level = max(self.level, v)

    def tick(self):
        t = ANIM.t
        changed = False
        for i in range(len(self.bars)):
            idle = 0.06 + 0.05 * math.sin(t * 2 + i * 0.5)
            live = self.level * (0.35 + 0.65 * abs(math.sin(t * 7 + i * 0.8)))
            target = max(idle, live)
            if self.bars[i] != target:
                self.bars[i] = lerp(self.bars[i], target, 0.35)
                changed = True
        self.level *= 0.88
        if changed:
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n, w, h = len(self.bars), self.width(), self.height()
        bw = w / n
        for i, b in enumerate(self.bars):
            bh = max(3, b * h)
            frac = i / (n - 1)
            col = QColor.fromHsvF(lerp(0.5, 0.72, frac), 0.75, 1.0)
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(col, 220))
            p.drawRoundedRect(QRectF(i * bw + 1.5, (h - bh) / 2, bw - 3, bh), 2, 2)


class FadeStack(QStackedWidget):
    """Page transition: the incoming page fades and slides up."""
    def setCurrentIndexAnimated(self, i: int):
        if i == self.currentIndex() or not ANIM.enabled:
            self.setCurrentIndex(i)
            return
        self.setCurrentIndex(i)
        page = self.currentWidget()
        eff = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(eff)
        a = QPropertyAnimation(eff, b"opacity", page)
        a.setDuration(320)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.finished.connect(lambda: page.setGraphicsEffect(None))
        a.start()
        self._anim = a
        for card in page.findChildren(GlowCard):
            card.entrance(min(450, 40 * (page.findChildren(GlowCard).index(card))))


class HoloLabel(QWidget):
    """Title with a moving light across the glyphs."""
    def __init__(self, text="", size=24, parent=None):
        super().__init__(parent)
        self.text, self.size = text, size
        self.setFixedHeight(size + 14)
        ANIM.register(self)

    def setText(self, t):
        self.text = t
        self.update()

    def tick(self):
        # Moving light shifts each tick; only repaint if text changed or enough time elapsed
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        f = QFont(self.font())
        f.setPixelSize(self.size)
        f.setBold(True)
        p.setFont(f)
        x = (ANIM.t * 0.35) % 1.6 - 0.3
        g = QLinearGradient(0, 0, max(1, self.width()), 0)
        g.setColorAt(max(0, min(1, x - 0.25)), QColor("#9FEFFF"))
        g.setColorAt(max(0, min(1, x)), QColor("#FFFFFF"))
        g.setColorAt(max(0, min(1, x + 0.25)), QColor("#9FEFFF"))
        g.setColorAt(0, QColor("#7FE9FF"))
        g.setColorAt(1, QColor("#B9A8FF"))
        p.setPen(QPen(QBrush(g), 1))
        p.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignLeft, self.text)


class Switch(QWidget):
    """Animated toggle."""
    from PySide6.QtCore import Signal as _Signal
    toggled = _Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.on, self.pos_ = checked, 1.0 if checked else 0.0
        self.setFixedSize(52, 28)
        self.setCursor(Qt.PointingHandCursor)
        ANIM.register(self)

    def isChecked(self):
        return self.on

    def setChecked(self, v: bool):
        self.on = v
        self.update()

    def mouseReleaseEvent(self, _):
        self.on = not self.on
        self.toggled.emit(self.on)

    def tick(self):
        tgt = 1.0 if self.on else 0.0
        if abs(self.pos_ - tgt) > 0.01:
            self.pos_ = lerp(self.pos_, tgt, 0.25)
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 3, -1, -3)
        col = QColor.fromRgbF(lerp(0.25, 0.0, self.pos_), lerp(0.30, 0.9, self.pos_), lerp(0.40, 1.0, self.pos_))
        p.setPen(QPen(rgba(col, 255), 1.2))
        p.setBrush(rgba(col, 60 + 80 * self.pos_))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        x = lerp(r.left() + r.height() / 2, r.right() - r.height() / 2, self.pos_)
        if self.pos_ > 0.05:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(ACCENT, 60 * self.pos_))
            p.drawEllipse(QPointF(x, r.center().y()), r.height() * 0.8, r.height() * 0.8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(x, r.center().y()), r.height() / 2 - 3, r.height() / 2 - 3)
