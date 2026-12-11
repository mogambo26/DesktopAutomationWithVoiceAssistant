"""Desktop app automation skills: window listing, app shortcuts, in-app find, network status, recycle bin."""
from __future__ import annotations

import ctypes
import socket

from ..platform_win import win
from .base import Ctx, fail, ok, say, skill
from .windowsctl import enum_windows

_SHORTCUTS: dict[str, tuple[str, ...]] = {
    "save": ("ctrl", "s"),
    "new_tab": ("ctrl", "t"),
    "close_tab": ("ctrl", "w"),
    "reopen_tab": ("ctrl", "shift", "t"),
    "refresh": ("f5",),
    "back": ("alt", "left"),
    "forward": ("alt", "right"),
    "zoom_in": ("ctrl", "="),
    "zoom_out": ("ctrl", "-"),
    "zoom_reset": ("ctrl", "0"),
    "new_file": ("ctrl", "n"),
    "vscode_terminal": ("ctrl", "`"),
}


@skill("window.list")
def window_list(ctx: Ctx, **_):
    if not win.IS_WIN:
        return say("Window listing is only available on Windows.")
    import os
    wins = [w for w in enum_windows() if w["pid"] != os.getpid()]
    if not wins:
        return say("No other application windows are open right now.")
    lines = []
    for w in wins[:12]:
        app_name = (w["proc"] or "app").removesuffix(".exe")
        title = (w["title"] or "").strip()
        lines.append(f"• {app_name}: {title[:60]}" if title else f"• {app_name}")
    return say("Open windows:\n" + "\n".join(lines))


@skill("app.shortcut")
def app_shortcut(ctx: Ctx, action: str, **_):
    keys = _SHORTCUTS.get(action)
    if not keys:
        return fail("r.fail", why=f"Unknown shortcut action: {action}")
    if ctx.abort.is_set():
        return fail("m.aborted")
    if win.IS_WIN and ctx.input_target and win.hwnd_foreground() != ctx.input_target:
        return fail("r.fail", why="The target window lost focus")
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.hotkey(*keys)
    return ok("r.pressed", key="+".join(keys))


@skill("input.find")
def input_find(ctx: Ctx, query: str, **_):
    if ctx.abort.is_set():
        return fail("m.aborted")
    if win.IS_WIN and ctx.input_target and win.hwnd_foreground() != ctx.input_target:
        return fail("r.fail", why="The target window lost focus")
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.hotkey("ctrl", "f")
    if not ctx.sleep(0.15):
        return fail("m.aborted")
    if win.IS_WIN:
        win.type_unicode(query)
    else:
        pyautogui.write(query, interval=0.01)
    pyautogui.press("enter")
    return ok()


@skill("system.network")
def system_network(ctx: Ctx, **_):
    online = ctx.online
    ip = "unknown"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            pass
    status = "Connected (Online)" if online else "Offline"
    return say(f"Network: {status} · Local IP: {ip}")


@skill("system.recycle_empty")
def recycle_empty(ctx: Ctx, **_):
    if not win.IS_WIN:
        return fail("r.fail", why="Recycle Bin requires Windows")
    try:
        # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND = 0x7
        res = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x00000007)
        if res in (0, -2147418113):  # S_OK or E_UNEXPECTED (already empty)
            return ok("r.recycle_emptied")
        return fail("r.fail", why=f"Windows returned code {res}")
    except Exception as exc:
        return fail("r.fail", why=str(exc))
