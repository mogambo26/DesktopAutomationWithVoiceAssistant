from __future__ import annotations

FONT = '"Segoe UI", "Nirmala UI", "Noto Sans Devanagari", "Noto Sans", sans-serif'
STATE_COLOR = {"idle": "#00E5FF", "listening": "#00FF9C", "processing": "#FFB300", "executing": "#B388FF",
               "speaking": "#40C4FF", "error": "#FF5252"}
BG = "#0A1020"
PANEL = "#0F1A33"
TEXT = "#DDE8FF"
MUTED = "#7F93B8"


def stylesheet(accent: str = "#00E5FF") -> str:
    return f"""
* {{ font-family: {FONT}; color: {TEXT}; font-size: 13px; }}
QWidget#hud, QMainWindow, QDialog {{ background: transparent; }}
QLabel#title {{ font-size: 15px; font-weight: 700; color: {accent}; }}
QLabel#section {{ font-size: 10px; color: {MUTED}; font-weight: 600; }}
QLabel#pill {{ border: 1px solid {accent}; border-radius: 9px; padding: 1px 9px; font-size: 10px; font-weight: 700; }}
QLabel#transcript {{ color: {MUTED}; font-style: italic; }}
QFrame#card {{ background: rgba(20,36,70,170); border: 1px solid rgba(0,229,255,60); border-radius: 12px; }}
QFrame#cardWarn {{ background: rgba(70,36,20,190); border: 1px solid rgba(255,179,0,170); border-radius: 12px; }}
QPushButton {{ background: rgba(30,52,96,190); border: 1px solid rgba(0,229,255,50); border-radius: 9px; padding: 7px 10px; }}
QPushButton:hover {{ background: rgba(0,229,255,45); border-color: {accent}; }}
QPushButton:pressed {{ background: rgba(0,229,255,90); }}
QPushButton#primary {{ background: {accent}; color: #04101F; font-weight: 700; border: none; }}
QPushButton#danger {{ background: #FF5252; color: white; font-weight: 700; border: none; }}
QPushButton#chip {{ padding: 3px 10px; border-radius: 10px; font-size: 11px; }}
QPushButton#chip:checked {{ background: {accent}; color: #04101F; font-weight: 700; }}
QPushButton#icon {{ padding: 4px 8px; border-radius: 8px; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QListWidget, QTableWidget, QTextBrowser {{
    background: rgba(10,22,48,220); border: 1px solid rgba(0,229,255,60); border-radius: 8px; padding: 6px; selection-background-color: {accent}; selection-color: #04101F; }}
QLineEdit:focus {{ border-color: {accent}; }}
QProgressBar {{ background: rgba(255,255,255,18); border: none; border-radius: 3px; max-height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 3px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: rgba(0,229,255,90); border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QHeaderView::section {{ background: rgba(20,36,70,220); border: none; padding: 5px; color: {MUTED}; }}
QTableWidget {{ gridline-color: rgba(255,255,255,15); }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {accent}; }}
"""
