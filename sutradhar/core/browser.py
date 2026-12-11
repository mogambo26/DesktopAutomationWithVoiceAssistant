"""Real browser automation.

Launches URLs in a chosen installed browser (Chrome, Edge, Firefox, Brave, Opera,
Vivaldi) and drives the focused browser with its own keyboard shortcuts instead
of blind coordinate clicks. Reading page links stays in ``browser.links`` (UI
Automation) in ``skills/integrations.py``.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

from ..i18n.normalize import normalize
from ..platform_win import win

BROWSERS = ("chrome", "edge", "firefox", "brave", "opera", "vivaldi")

_NAMES = {
    "chrome": ("chrome", "google chrome", "क्रोम", "क्रॉम"),
    "edge": ("edge", "microsoft edge", "एज", "एज ब्राउझर"),
    "firefox": ("firefox", "mozilla", "फायरफॉक्स", "फायरफॉक्स"),
    "brave": ("brave", "ब्रेव"),
    "opera": ("opera", "ओपेरा"),
    "vivaldi": ("vivaldi", "विवाल्डी"),
}

_RELATIVE = {
    "chrome": (r"Google\Chrome\Application\chrome.exe",),
    "edge": (r"Microsoft\Edge\Application\msedge.exe",),
    "firefox": (r"Mozilla Firefox\firefox.exe",),
    "brave": (r"BraveSoftware\Brave-Browser\Application\brave.exe",),
    "opera": (r"Programs\Opera\opera.exe", r"Opera\opera.exe"),
    "vivaldi": (r"Vivaldi\Application\vivaldi.exe",),
}


def _candidates(key: str):
    if key not in _RELATIVE:
        return
    roots = [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
             os.environ.get("LocalAppData"), os.environ.get("ProgramW6432")]
    for root in roots:
        if not root:
            continue
        for relative in _RELATIVE[key]:
            yield Path(root) / relative


def find(key: str | None) -> Path | None:
    """Installed executable for a browser key, if any."""
    if not key:
        return None
    return next((p for p in _candidates(key) if p.is_file()), None)


def installed() -> list[str]:
    return [key for key in BROWSERS if find(key)]


def key_for(text: str) -> str | None:
    """Map 'Chrome' / 'क्रोम' / 'msedge' to a canonical browser key."""
    value = normalize(text or "")
    if not value:
        return None
    for key in BROWSERS:
        if any(normalize(alias) in value for alias in _NAMES[key]):
            return key
    return None


def to_url(text: str) -> str:
    """Accept a URL, a bare domain or a search phrase."""
    target = (text or "").strip().strip('"')
    if re.match(r"^[a-z]+://", target, re.I):
        return target
    if re.fullmatch(r"(?:www\.)?[\w-]+(?:\.[\w-]+)+(?:/\S*)?", target):
        return "https://" + target
    return "https://www.google.com/search?q=" + quote_plus(target)


def launch_url(url: str, key: str | None = None) -> bool:
    """Open a URL in the chosen browser (falls back to the system default)."""
    exe = find(key)
    if exe is not None:
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            subprocess.Popen([str(exe), url], creationflags=flags, close_fds=True)
            return True
        except OSError:
            pass
    return webbrowser.open(url)


def open_target(text: str, key: str | None = None) -> bool:
    return launch_url(to_url(text), key)


def foreground_browser() -> str | None:
    """Which browser owns the active window, if any."""
    name = (win.foreground_process() or "").casefold()
    return next((key for key in BROWSERS if key in name), None)


# Virtual-key codes: modifiers first, the shortcut key last.
CTRL, SHIFT, ALT, ENTER = 0x11, 0x10, 0x12, 0x0D
_SHORTCUTS: dict[str, tuple[tuple[int, ...], bool]] = {
    "new_tab": ((CTRL, 0x54), False),
    "close_tab": ((CTRL, 0x57), False),
    "reopen_tab": ((CTRL, SHIFT, 0x54), False),
    "next_tab": ((CTRL, 0x09), False),
    "prev_tab": ((CTRL, SHIFT, 0x09), False),
    "back": ((ALT, 0x25), False),
    "forward": ((ALT, 0x27), False),
    "refresh": ((0x74,), False),
    "find": ((CTRL, 0x46), True),
    "history": ((CTRL, 0x48), False),
    "downloads": ((CTRL, 0x4A), False),
    "bookmark": ((CTRL, 0x44), False),
    "bookmarks": ((CTRL, SHIFT, 0x4F), False),
    "new_window": ((CTRL, 0x4E), False),
    "zoom_in": ((CTRL, 0xBB), False),
    "zoom_out": ((CTRL, 0xBD), False),
    "zoom_reset": ((CTRL, 0x30), False),
}

SCROLL_ACTIONS = {"scroll_up": 3, "scroll_down": -3}


def press(action: str, query: str = "") -> bool:
    """Drive the focused browser through its own shortcut for an action."""
    if action in SCROLL_ACTIONS:
        return win.mouse_scroll(SCROLL_ACTIONS[action])
    spec = _SHORTCUTS.get(action)
    if spec is None:
        return False
    keys, needs_text = spec
    if not win.send_hotkey(*keys):
        return False
    if needs_text and query:
        time.sleep(0.2)                 # let the browser's find box appear
        win.type_unicode(query)
        win.send_hotkey(ENTER)
    return True
