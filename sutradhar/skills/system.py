"""Volume, brightness, power, windows, media keys, clipboard, battery and stats."""
from __future__ import annotations

import time

import psutil

from ..i18n import lexicon as lx
from ..platform_win import win
from .base import Ctx, fail, ok, skill


def _kb():
    import pyautogui
    pyautogui.FAILSAFE = True
    return pyautogui


# ---- volume / brightness
def _change_volume(ctx, delta):
    current = win.get_volume()
    if current is not None:
        level = max(0, min(100, current + delta))
        return vol_set(ctx, level)
    key = "vol_up" if delta > 0 else "vol_down"
    return ok() if win.tap_vk(win.VK[key], abs(delta) // 2) else fail("r.fail", why="volume")


@skill("volume.up")
def vol_up(ctx, **_):
    return _change_volume(ctx, 10)


@skill("volume.down")
def vol_down(ctx, **_):
    return _change_volume(ctx, -10)


@skill("volume.set")
def vol_set(ctx, level: int, **_):
    return ok("r.volume", level=level) if win.set_volume(level) else fail("r.fail", why="volume")


@skill("volume.mute")
def vol_mute(ctx, **_):
    return ok("r.muted") if win.set_mute(True) else fail("r.fail", why="mute")


@skill("volume.unmute")
def vol_unmute(ctx, **_):
    return ok("r.unmuted") if win.set_mute(False) else fail("r.fail", why="unmute")


def _bright(delta=None, level=None):
    cur = win.get_brightness()
    if cur is None and level is None:
        return fail("r.brightness_unsupported")
    target = level if level is not None else max(0, min(100, cur + delta))
    return ok("r.brightness", level=target) if win.set_brightness(target) else fail("r.brightness_unsupported")


@skill("brightness.up")
def br_up(ctx, **_):
    return _bright(delta=+15)


@skill("brightness.down")
def br_down(ctx, **_):
    return _bright(delta=-15)


@skill("brightness.set")
def br_set(ctx, level: int, **_):
    return _bright(level=level)


# ---- media
@skill("media.play_pause")
def m_pp(ctx, **_):
    return ok() if win.media("play_pause") else fail("r.fail", why="media")


@skill("media.next")
def m_next(ctx, **_):
    return ok() if win.media("next") else fail("r.fail", why="media")


@skill("media.prev")
def m_prev(ctx, **_):
    return ok() if win.media("prev") else fail("r.fail", why="media")


# ---- windows
def _hot(ctx, *keys):
    kb = _kb()
    if ctx.abort.is_set():
        return fail("m.aborted")
    if ctx.input_target and win.hwnd_foreground() != ctx.input_target:
        return fail("r.fail", why="The target window lost focus")
    kb.hotkey(*keys)
    return ok()


def _show_target(ctx, mode):
    import win32gui

    hwnd = ctx.input_target
    if ctx.abort.is_set():
        return fail("m.aborted")
    if not hwnd or win.hwnd_foreground() != hwnd:
        return fail("r.fail", why="The target window lost focus")
    win32gui.ShowWindow(hwnd, mode)
    return ok()


@skill("window.minimize")
def w_min(ctx, **_):
    if win.IS_WIN:
        from win32con import SW_MINIMIZE
        return _show_target(ctx, SW_MINIMIZE)
    return _hot(ctx, "win", "down")


@skill("window.maximize")
def w_max(ctx, **_):
    if win.IS_WIN:
        from win32con import SW_MAXIMIZE
        return _show_target(ctx, SW_MAXIMIZE)
    return _hot(ctx, "win", "up")


@skill("window.close")
def w_close(ctx, **_):
    if not win.IS_WIN:
        return _hot(ctx, "alt", "f4")
    from .windowsctl import post_close

    hwnd = ctx.input_target
    if ctx.abort.is_set():
        return fail("m.aborted")
    if not hwnd or win.hwnd_foreground() != hwnd:
        return fail("r.fail", why="The target window lost focus")
    return ok() if post_close(hwnd) else fail("r.fail", why="Windows refused the close request")


@skill("window.show_desktop")
def w_desk(ctx, **_):
    return _hot(ctx, "win", "d")


@skill("window.switch")
def w_switch(ctx, **_):
    return _hot(ctx, "alt", "tab")


@skill("window.snap_left")
def w_left(ctx, **_):
    return _hot(ctx, "win", "left")


@skill("window.snap_right")
def w_right(ctx, **_):
    return _hot(ctx, "win", "right")


@skill("window.focus")
def w_focus(ctx, app: str, **_):
    try:
        import pygetwindow as gw
    except Exception:
        return fail("r.fail", why="pygetwindow")
    names = set()
    spec = lx.APPS.get(app) or lx.SITES.get(app)
    names.update([app, spec["en"]] if spec else [app])
    for w in gw.getAllWindows():
        title = (w.title or "").casefold()
        if title and any(n.casefold() in title for n in names):
            try:
                if w.isMinimized:
                    w.restore()
                w.activate()
                ctx.set_last_app(app)
                return ok()
            except Exception:
                continue
    return fail("r.app_not_running", name=lx.display_name("app", app, ctx.lang) if app in lx.APPS else app)


# ---- input
@skill("input.type")
def i_type(ctx, text: str, **_):
    if win.IS_WIN:
        # Windows Unicode injection preserves capitals, punctuation and Devanagari.
        # Keep the original fail-safe and recheck target before every short chunk.
        kb = _kb()
        target = ctx.input_target or win.hwnd_foreground()
        for start in range(0, len(text), 16):
            if ctx.abort.is_set(): return fail("r.fail", why="typing cancelled")
            kb.failSafeCheck()
            if win.hwnd_foreground() != target:
                return fail("r.fail", why="Target window is no longer focused")
            win.type_unicode(text[start:start+16])
    else:
        _kb().write(text, interval=0.01)
    return ok("r.typed")


@skill("input.press")
def i_press(ctx, key: str, **_):
    kb = _kb()
    if ctx.abort.is_set():
        return fail("m.aborted")
    if win.IS_WIN and win.hwnd_foreground() != ctx.input_target:
        return fail("r.fail", why="The target window lost focus")
    parts = key.split("+")
    if len(parts) > 1:
        kb.hotkey(*parts)
    else:
        kb.press(parts[0])
    return ok("r.pressed", key=key)


def _pointer_target(ctx, kb):
    if not win.IS_WIN:
        return True
    target = ctx.input_target
    xy = ctx.input_cursor or kb.position()
    if not target or win.hwnd_foreground() != target or not win.window_owns_point(target, *xy):
        return False
    if ctx.input_cursor is not None:
        kb.moveTo(*xy, _pause=False)
    return not ctx.abort.is_set() and win.hwnd_foreground() == target and win.window_owns_point(target, *kb.position())


@skill("input.scroll")
def i_scroll(ctx, dir: str, **_):
    kb = _kb()
    if not _pointer_target(ctx, kb):
        return fail("r.fail", why="Move the pointer over the focused target window first")
    kb.scroll(-5 if dir == "down" else 5)
    return ok()


@skill("input.click")
def i_click(ctx, button="left", **_):
    kb = _kb()
    if not _pointer_target(ctx, kb):
        return fail("r.fail", why="Move the pointer over the focused target window first")
    if button == "double": kb.doubleClick(interval=0.12)
    elif button == "right": kb.rightClick()
    else: kb.click()
    return ok()


@skill("clipboard.read")
def clip_read(ctx, **_):
    if win.IS_WIN:
        import win32clipboard as cb
        cb.OpenClipboard()
        try:
            text = cb.GetClipboardData(cb.CF_UNICODETEXT).strip() if cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT) else ""
        finally:
            cb.CloseClipboard()
    else:
        from PySide6.QtGui import QGuiApplication
        text = (QGuiApplication.clipboard().text() or "").strip()
    return ok("r.clipboard", answer=True, text=text[:300]) if text else ok("r.clipboard_empty", answer=True)


# ---- power
@skill("system.lock")
def s_lock(ctx, **_):
    return ok() if win.lock() else fail("r.fail", why="lock")


@skill("system.sleep")
def s_sleep(ctx, **_):
    return ok() if win.sleep_pc() else fail("r.fail", why="sleep")


@skill("system.shutdown")
def s_shutdown(ctx, **_):
    return ok("r.shutdown_pending") if win.shutdown(False, 30) else fail("r.fail", why="shutdown")


@skill("system.restart")
def s_restart(ctx, **_):
    return ok("r.restart_pending") if win.shutdown(True, 30) else fail("r.fail", why="restart")


@skill("system.cancel_shutdown")
def s_cancel(ctx, **_):
    return ok("r.shutdown_cancelled") if win.cancel_shutdown() else fail("r.fail", why="no shutdown pending")


@skill("system.battery")
def s_batt(ctx, **_):
    b = win.battery_status()
    if not b:
        return ok("r.battery_none", answer=True)
    from ..i18n.strings import t
    return ok("r.battery", answer=True, pct=round(b.percent), plug=t("r.plugged", ctx.lang) if b.power_plugged else "")


@skill("system.stats")
def s_stats(ctx, **_):
    disk = psutil.disk_usage("C:\\" if win.IS_WIN else "/").percent
    return ok("r.stats", answer=True, cpu=round(psutil.cpu_percent(interval=0.4)), ram=round(psutil.virtual_memory().percent), disk=round(disk))


# ---- Bluetooth / WiFi / Airplane mode
@skill("bluetooth.status")
def bt_status(ctx, **_):
    status = win.bluetooth_status()
    if status is None:
        return fail("r.fail", why="Bluetooth not available or requires admin")
    from ..i18n.strings import t
    return ok(f"r.bt_{status}", answer=True)


@skill("bluetooth.on")
def bt_on(ctx, **_):
    if win.bluetooth_set(True):
        return ok("r.bt_on", answer=True)
    return fail("r.fail", why="Could not enable Bluetooth (may require admin)")


@skill("bluetooth.off")
def bt_off(ctx, **_):
    if win.bluetooth_set(False):
        return ok("r.bt_off", answer=True)
    return fail("r.fail", why="Could not disable Bluetooth (may require admin)")


@skill("wifi.status")
def wifi_status(ctx, **_):
    status = win.wifi_status()
    if status is None:
        return fail("r.fail", why="WiFi adapter not found or requires admin")
    from ..i18n.strings import t
    return ok(f"r.wifi_{status}", answer=True)


@skill("wifi.on")
def wifi_on(ctx, **_):
    if win.wifi_set(True):
        return ok("r.wifi_on", answer=True)
    return fail("r.fail", why="Could not enable WiFi (may require admin)")


@skill("wifi.off")
def wifi_off(ctx, **_):
    if win.wifi_set(False):
        return ok("r.wifi_off", answer=True)
    return fail("r.fail", why="Could not disable WiFi (may require admin)")


@skill("airplane_mode.status")
def am_status(ctx, **_):
    status = win.airplane_mode_status()
    if status is None:
        return fail("r.fail", why="Airplane mode status unavailable")
    from ..i18n.strings import t
    return ok(f"r.am_{'on' if status else 'off'}", answer=True)


@skill("airplane_mode.on")
def am_on(ctx, **_):
    if win.airplane_mode_status() is True:
        return ok("r.am_on", answer=True)
    return _airplane_settings()


@skill("airplane_mode.off")
def am_off(ctx, **_):
    if win.airplane_mode_status() is False:
        return ok("r.am_off", answer=True)
    return _airplane_settings()


def _airplane_settings():
    if win.launch("ms-settings:network-airplanemode"):
        return ok("r.am_settings", answer=True)
    return fail("r.fail", why="Could not open Windows Airplane mode settings")
