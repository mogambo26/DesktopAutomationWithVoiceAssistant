"""The Sutradhar mark: "Trinity Core".

Three orbiting nodes (the three languages) are held by fine threads around one bright core (the director).
Drawn entirely with QPainter, so it scales from a 16 px tray icon to a hero graphic and can animate.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF, QRadialGradient


def _rgba(c: QColor, a: int) -> QColor:
    x = QColor(c)
    x.setAlpha(max(0, min(255, a)))
    return x


def paint_logo(p: QPainter, c: QPointF, r: float, color: QColor, t: float = 0.0, energy: float = 0.0):
    """r = outer radius in px. t = animation phase (seconds). energy 0..1 pulses the core (e.g. mic level)."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    # soft aura
    aura = QRadialGradient(c, r * 1.15)
    aura.setColorAt(0.0, _rgba(color, int(70 + 90 * energy)))
    aura.setColorAt(1.0, _rgba(color, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(aura))
    p.drawEllipse(c, r * 1.15, r * 1.15)

    # broken outer ring (three arcs, slowly turning)
    ring = QRectF(c.x() - r * 0.92, c.y() - r * 0.92, r * 1.84, r * 1.84)
    p.setBrush(Qt.NoBrush)
    for k in range(3):
        a0 = (t * 18 + k * 120) % 360
        p.setPen(QPen(_rgba(color, 190), max(1.0, r * 0.045), Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ring, int(a0 * 16), int(78 * 16))

    # three nodes + threads
    nodes = []
    orbit = r * 0.62
    for k in range(3):
        a = math.radians(-90 + k * 120 + math.sin(t * 0.6) * 10 + t * 8)
        nodes.append(QPointF(c.x() + math.cos(a) * orbit, c.y() + math.sin(a) * orbit))
    p.setPen(QPen(_rgba(color, 120), max(0.8, r * 0.02)))
    for i in range(3):
        p.drawLine(nodes[i], nodes[(i + 1) % 3])
        p.drawLine(nodes[i], c)
    for k, n in enumerate(nodes):
        pulse = 0.5 + 0.5 * math.sin(t * 2.4 + k * 2.1)
        glow = QRadialGradient(n, r * 0.22)
        glow.setColorAt(0, _rgba(color, int(200 + 40 * pulse)))
        glow.setColorAt(1, _rgba(color, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(n, r * 0.22, r * 0.22)
        p.setBrush(QColor(235, 252, 255))
        p.drawEllipse(n, r * 0.065, r * 0.065)

    # core: a rotated diamond with a bright centre
    s = r * (0.30 + 0.05 * energy)
    spin = math.radians(45 + math.sin(t * 0.9) * 8)
    pts = QPolygonF([QPointF(c.x() + math.cos(spin + i * math.pi / 2) * s * 1.3, c.y() + math.sin(spin + i * math.pi / 2) * s * 1.3) for i in range(4)])
    core = QRadialGradient(c, s * 1.4)
    core.setColorAt(0, QColor(255, 255, 255, 255))
    core.setColorAt(0.35, _rgba(color, 255))
    core.setColorAt(1, _rgba(color, 60))
    p.setPen(QPen(_rgba(color, 255), max(1.0, r * 0.03)))
    p.setBrush(QBrush(core))
    p.drawPolygon(pts)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 240))
    p.drawEllipse(c, s * 0.28, s * 0.28)
    p.restore()
