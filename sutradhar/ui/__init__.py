
"""Keep floating windows reachable, including after display changes."""

def clamp_xy(x, y, width, height, left, top, right, bottom, margin=8):
    return (max(left + margin, min(x, right - width - margin + 1)),
            max(top + margin, min(y, bottom - height - margin + 1)))


def clamp_widget(widget, point=None, screen=None):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QGuiApplication
    point = point if point is not None else widget.pos()
    screen = screen or QGuiApplication.screenAt(point) or widget.screen() or QGuiApplication.primaryScreen()
    g = screen.availableGeometry()
    return QPoint(*clamp_xy(point.x(), point.y(), widget.width(), widget.height(), g.left(), g.top(), g.right(), g.bottom()))
