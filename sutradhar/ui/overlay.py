"""Translation overlay: paints translated text exactly over the original text, click-through, always on top.
Excluded from screen capture on Windows 10 2004+, so live translation never reads its own output."""
from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QPainter, QPen, QTextOption
from PySide6.QtWidgets import QWidget

FONT_FAMILY = "Nirmala UI, Segoe UI, Noto Sans Devanagari, Noto Sans, sans-serif"


def exclude_capture(widget) -> bool:
    if sys.platform != "win32" or sys.getwindowsversion().build < 19041:
        return False
    try:
        from ctypes import wintypes
        fn = ctypes.windll.user32.SetWindowDisplayAffinity
        fn.argtypes = [wintypes.HWND, wintypes.DWORD]
        fn.restype = wintypes.BOOL
        return bool(fn(int(widget.winId()), 0x11))
    except Exception:
        return False


def fit_pixel_size(text: str, w: float, h: float, family: str = "Nirmala UI") -> int:
    """Largest font size (px) at which `text` wraps inside w x h."""
    lo, hi = 4, int(max(4, min(h, 44)))
    flags = Qt.TextWrapAnywhere | Qt.AlignLeft
    for px in range(hi, lo - 1, -1):
        f = QFont(family)
        f.setPixelSize(px)
        r = QFontMetricsF(f).boundingRect(QRectF(0, 0, max(1, w), 10000), int(flags), text)
        if r.height() <= h and r.width() <= w + 0.5:
            return px
    return 0


def fit_label(text: str, width: float, height: float) -> tuple[str, int]:
    size = fit_pixel_size(text, width, height)
    if size:
        return text, size
    font = QFont('Nirmala UI')
    font.setPixelSize(7)
    metrics = QFontMetricsF(font)
    if metrics.height() <= height and width > metrics.horizontalAdvance('…'):
        return metrics.elidedText(' '.join(text.split()), Qt.ElideRight, int(width)), 7
    return '', 0


class TranslateOverlay(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput
                         | Qt.NoDropShadowWindowHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.boxes: list[dict] = []
        self.lang, self.scale, self.opacity = "hi", 1.0, 0.0
        self._capture_size = []
        self.excluded = False
        self._fit_cache: dict = {}

    def _exclude_from_capture(self):
        if sys.platform == "win32" and not self.excluded:
            self.excluded = exclude_capture(self)

    def show_boxes(self, boxes: list, lang: str, size: list):
        scr = QGuiApplication.primaryScreen()
        geo = scr.geometry()
        if self.isVisible() and self.geometry() == geo and self.boxes == boxes and self.lang == lang and self._capture_size == size:
            return
        self._capture_size = list(size)
        self.setGeometry(geo)
        self.scale = geo.width() / max(1, size[0])
        self.scale_y = geo.height() / max(1, size[1])              # screenshot pixels -> Qt logical pixels
        self.boxes, self.lang = boxes, lang
        self._fit_cache = {}
        if not self.isVisible() and boxes:
            self.show()
            self._exclude_from_capture()
        self.opacity = 1.0
        self.update()

    def clear(self):
        self.boxes = []
        self.hide()
        self.opacity = 0.0

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setOpacity(self.opacity)
        s = self.scale
        for b in self.boxes:
            sy = getattr(self, "scale_y", s)
            r = QRectF(b["x"] * s, b["y"] * sy, b["w"] * s, b["h"] * sy).intersected(QRectF(self.rect()))
            if r.width() < 2 or r.height() < 2:
                continue
            p.save()
            p.setClipRect(r)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(*b["bg"], 250))
            p.drawRoundedRect(r, 3, 3)
            key = (b["text"], int(r.width()), int(r.height()))
            fitted = self._fit_cache.get(key)
            if fitted is None:
                fitted = self._fit_cache[key] = fit_label(b["text"], r.width() - 2, r.height() - 1)
            text, px = fitted
            if px:
                f = QFont("Nirmala UI")
                f.setPixelSize(px)
                p.setFont(f)
                p.setPen(QPen(QColor(*b["fg"])))
                p.drawText(r.adjusted(1, 0, -1, 0), Qt.TextWrapAnywhere | Qt.AlignVCenter | Qt.AlignLeft, text)
            p.restore()
