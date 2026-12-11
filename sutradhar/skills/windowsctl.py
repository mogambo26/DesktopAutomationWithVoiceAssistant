"""Close many windows at once -- all of them, all except one app, or every window of an app."""
from __future__ import annotations

import ctypes
import os

from ..i18n import lexicon as lx
from ..platform_win import win
from .base import Ctx, fail, ok, skill

SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "SysShadow", "Windows.UI.Core.CoreWindow",
                 "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland"}
PROTECTED_PROCS = {"textinputhost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe",
                   "lockapp.exe", "dwm.exe", "csrss.exe", "winlogon.exe", "taskmgr.exe"}


def enum_windows() -> list[dict]:
    """Visible top-level windows: [{'hwnd','title','cls','proc','pid'}]."""
    if not win.IS_WIN:
        return []
    import psutil
    user32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    out: list[dict] = []
    GWL_EXSTYLE, WS_EX_TOOLWINDOW = -20, 0x80

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):            # GW_OWNER -> skip owned dialogs
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0 or user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
            return True
        cloaked = ctypes.c_int(0)
        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)               # DWMWA_CLOAKED (suspended UWP windows)
        if cloaked.value:
            return True
        title, cls, pid = ctypes.create_unicode_buffer(n + 1), ctypes.create_unicode_buffer(256), ctypes.c_ulong()
        user32.GetWindowTextW(hwnd, title, n + 1)
        user32.GetClassNameW(hwnd, cls, 256)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            proc = psutil.Process(pid.value).name().lower()
        except Exception:
            proc = ""
        out.append({"hwnd": hwnd, "title": title.value, "cls": cls.value, "proc": proc, "pid": pid.value})
        return True
    user32.EnumWindows(cb, 0)
    return out


def plan_close(windows: list[dict], own_pid: int, keep_procs: set[str] | None = None) -> list[dict]:
    """Which windows to close. Never: Sutradhar itself, the desktop/taskbar, protected system hosts, or `keep_procs`."""
    keep = {p.lower() for p in (keep_procs or set())}
    return [w for w in windows if w["pid"] != own_pid and w["cls"] not in SHELL_CLASSES
            and w["proc"] not in PROTECTED_PROCS and w["proc"] not in keep]


def post_close(hwnd: int):
    return bool(ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0))                         # WM_CLOSE: the same as clicking X


def _procs_for(app: str) -> set[str]:
    spec = lx.APPS.get(app)
    return {p.lower() for p in spec["proc"]} if spec else {app.lower() + ".exe"}


def _do(ctx: Ctx, keep: set[str]):
    wins = plan_close(enum_windows(), os.getpid(), keep)
    if not wins:
        return fail("r.windows_none")
    requested = [w for w in wins if post_close(w["hwnd"])]
    if len(requested) != len(wins):
        return fail("r.fail", why=f"Windows accepted {len(requested)} of {len(wins)} close requests")
    names = sorted({w["proc"].removesuffix(".exe") for w in wins if w["proc"]})
    return ok("r.windows_closed", n=len(wins), names=", ".join(names[:6]))


@skill("window.close_all")
def close_all(ctx: Ctx, **_):
    return _do(ctx, set())


@skill("window.close_except")
def close_except(ctx: Ctx, app, **_):
    apps = app if isinstance(app, list) else [app]
    keep = set()
    for a in apps:
        keep |= _procs_for(a)
    return _do(ctx, keep)


def _controls(ctx):
    if not win.IS_WIN or not ctx.input_target:
        raise RuntimeError('Select a Windows application first.')
    from pywinauto import Desktop
    root = Desktop(backend='uia').window(handle=ctx.input_target)
    # Only controls exposed by the current application, never the whole desktop.
    return [c for c in root.descendants()[:500] if c.is_visible() and c.is_enabled()
            and c.element_info.name.strip() and c.element_info.control_type in
            ('Button','Hyperlink','MenuItem','TabItem','CheckBox','RadioButton','ListItem','TreeItem','ComboBox')]


@skill('desktop.inspect')
def inspect_controls(ctx, **_):
    from .base import Result
    controls = _controls(ctx)
    labels = list(dict.fromkeys(f'{c.element_info.name} ({c.element_info.control_type})' for c in controls))
    return Result(True, text='\n'.join(labels[:40]) or 'No accessible controls exposed by this window.', data={'silent':True})


@skill('desktop.invoke')
def invoke_control(ctx, label, **_):
    from .base import Result
    from rapidfuzz import fuzz
    controls = _controls(ctx)
    target_norm = label.strip().casefold()
    matches = [c for c in controls if c.element_info.name.strip().casefold() == target_norm]
    if not matches:
        partial = [c for c in controls if target_norm in c.element_info.name.strip().casefold()]
        if len(partial) == 1:
            matches = partial
        elif not partial:
            scored = [(fuzz.WRatio(target_norm, c.element_info.name.strip().casefold()), c) for c in controls]
            scored.sort(key=lambda x: -x[0])
            if scored and scored[0][0] >= 86 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 6):
                matches = [scored[0][1]]
    if len(matches) != 1:
        # Fallback to OCR click_text when accessible control isn't uniquely matched
        from .screen import click_text
        res = click_text(ctx, text=label)
        if res.ok:
            return res
        return Result(False, text='No unique accessible control matches that label. Say list screen controls.')
    if ctx.abort.is_set() or win.hwnd_foreground() != ctx.input_target:
        return fail('r.stopped')
    # Restrict generic invocation to exact user-confirmed labels; do not bypass UAC or password dialogs.
    info = win.foreground_info(os.getpid()) or {}
    if info.get('proc', '').lower() in PROTECTED_PROCS or info.get('proc', '').lower() in {'consent.exe', 'credentialui.exe'}:
        return Result(False, text='Protected system dialog. Use Windows directly.')
    import re
    if re.search(r"\b(delete|erase|format|uninstall|pay|purchase|transfer|send|submit|allow|authorize|administrator|reset|remove|install)\b", label, re.I):
        return Result(False, text="This potentially sensitive control requires manual operation or a dedicated skill.")
    matches[0].click_input()
    return Result(True, text=f'Clicked {label}.')
