"""Windows helpers. Everything degrades gracefully on other systems so the brain stays testable."""
from __future__ import annotations

import ctypes
from contextlib import contextmanager
import ctypes.wintypes
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

IS_WIN = sys.platform == "win32"
_NOWIN = {"creationflags": 0x08000000} if IS_WIN else {}      # CREATE_NO_WINDOW


def run_ps(script: str, timeout: int = 20) -> tuple[int, str]:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        return 1, ""
    try:
        p = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace", **_NOWIN)
        return p.returncode, (p.stdout or "").strip()
    except Exception:
        return 1, ""


# --------------------------------------------------------------------------- keys / media
VK = {"vol_mute": 0xAD, "vol_down": 0xAE, "vol_up": 0xAF, "next": 0xB0, "prev": 0xB1, "stop": 0xB2, "play_pause": 0xB3}


def tap_vk(vk: int, times: int = 1) -> bool:
    if not IS_WIN:
        return False
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return True


def send_hotkey(*vks: int) -> bool:
    """Hold keys in order (Ctrl first), then release them in reverse. False off Windows."""
    if not IS_WIN or not vks:
        return False
    for vk in vks:
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return True


def media(action: str) -> bool:
    return tap_vk(VK[action])


# --------------------------------------------------------------------------- volume
def _endpoint():
    """pycaw endpoint volume (free, optional). Handles old and new pycaw APIs."""
    from pycaw.pycaw import AudioUtilities
    dev = AudioUtilities.GetSpeakers()
    if hasattr(dev, "EndpointVolume"):
        return dev.EndpointVolume
    from comtypes import CLSCTX_ALL
    from ctypes import POINTER, cast
    from pycaw.pycaw import IAudioEndpointVolume
    return cast(dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))


@contextmanager
def com_apartment():
    """Initialize COM on the command worker, preserving an existing apartment."""
    import pythoncom
    try:
        pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
    except pythoncom.com_error as exc:
        if exc.hresult != -2147417850:  # RPC_E_CHANGED_MODE: already initialized in STA.
            raise
        yield
    else:
        try:
            yield
        finally:
            pythoncom.CoUninitialize()


def get_volume() -> int | None:
    try:
        with com_apartment():
            return round(_endpoint().GetMasterVolumeLevelScalar() * 100)
    except Exception:
        return None


def set_volume(level: int) -> bool:
    level = max(0, min(100, level))
    try:
        with com_apartment():
            endpoint = _endpoint()
            try:
                endpoint.SetMasterVolumeLevelScalar(level / 100, None)
                if level > 0:
                    endpoint.SetMute(0, None)
            finally:
                del endpoint
        return True
    except Exception:
        return False


def set_mute(mute: bool) -> bool:
    try:
        with com_apartment():
            _endpoint().SetMute(int(mute), None)
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- brightness
def get_brightness() -> int | None:
    rc, out = run_ps("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness")
    try:
        return int(out.splitlines()[0]) if rc == 0 and out else None
    except ValueError:
        return None


def set_brightness(level: int) -> bool:
    level = max(0, min(100, level))
    rc, out = run_ps("$ErrorActionPreference='Stop'; "
                     "$monitor=Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods "
                     "| Where-Object Active | Select-Object -First 1; "
                     "Invoke-CimMethod -InputObject $monitor -MethodName WmiSetBrightness "
                     f"-Arguments @{{Timeout=[uint32]0;Brightness=[byte]{level}}} | Out-Null; "
                     "for ($i=0; $i -lt 6; $i++) { "
                     "$current=(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness "
                     "| Where-Object InstanceName -eq $monitor.InstanceName).CurrentBrightness; "
                     f"if ($current -eq {level}) {{ 'verified'; break }}; Start-Sleep -Milliseconds 100 }}")
    return rc == 0 and out.strip() == "verified"


# --------------------------------------------------------------------------- power
def lock() -> bool:
    if not IS_WIN:
        return False
    ctypes.windll.user32.LockWorkStation()
    return True


def sleep_pc() -> bool:
    if not IS_WIN:
        return False
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], **_NOWIN)
    return True


def shutdown(restart: bool = False, delay: int = 30) -> bool:
    if not IS_WIN:
        return False
    subprocess.Popen(["shutdown", "/r" if restart else "/s", "/t", str(delay)], **_NOWIN)
    return True


def cancel_shutdown() -> bool:
    if not IS_WIN:
        return False
    return subprocess.run(["shutdown", "/a"], capture_output=True, **_NOWIN).returncode == 0


# --------------------------------------------------------------------------- apps
_start_cache: tuple[float, list] = (0.0, [])


def start_apps(max_age: float = 600) -> list[tuple[str, str]]:
    """[(display name, launch target)]. Uses Get-StartApps (includes Store apps), falls back to .lnk files."""
    global _start_cache
    if time.time() - _start_cache[0] < max_age and _start_cache[1]:
        return _start_cache[1]
    apps: list[tuple[str, str]] = []
    if IS_WIN:
        rc, out = run_ps("Get-StartApps | ConvertTo-Json -Compress", timeout=30)
        if rc == 0 and out:
            try:
                data = json.loads(out)
                data = data if isinstance(data, list) else [data]
                apps = [(d["Name"], "appid:" + d["AppID"]) for d in data if d.get("Name") and d.get("AppID")]
            except Exception:
                apps = []
        roots = [Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
                 Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs"]
        known = {n.casefold() for n, _ in apps}
        for root in roots:
            try:
                if root.exists():
                    for lnk in root.rglob("*.lnk"):
                        n = lnk.stem.strip()
                        if n and not n.lower().startswith("uninstall") and n.casefold() not in known:
                            apps.append((n, str(lnk)))
                            known.add(n.casefold())
            except OSError:
                continue
    apps.sort(key=lambda a: a[0].casefold())
    _start_cache = (time.time(), apps)
    return apps


def launch(target: str) -> bool:
    try:
        if target.startswith("appid:"):
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + target[6:]], **_NOWIN)
        elif IS_WIN:
            os.startfile(target)                      # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", target])
        return True
    except Exception:
        return False


def known_folder(key: str) -> Path:
    home = Path.home()
    fallback = {"downloads": "Downloads", "documents": "Documents", "desktop": "Desktop", "pictures": "Pictures",
                "music": "Music", "videos": "Videos"}[key]
    if IS_WIN:
        try:
            import winreg
            names = {"downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "documents": "Personal",
                     "desktop": "Desktop", "pictures": "My Pictures", "music": "My Music", "videos": "My Video"}
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
            p = Path(os.path.expandvars(winreg.QueryValueEx(k, names[key])[0]))
            if p.exists():
                return p
        except Exception:
            pass
    return home / fallback


def autostart(enable: bool, command: str, *, name: str = 'SutradharRebuild') -> bool:
    if not IS_WIN:
        return False
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        if enable:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(k, name)
            except FileNotFoundError:
                pass
        return True
    except Exception:
        return False


def battery_status():
    import psutil

    try:
        return psutil.sensors_battery()
    except (AttributeError, OSError, NotImplementedError):
        return None


def hwnd_foreground() -> int:
    return ctypes.windll.user32.GetForegroundWindow() if IS_WIN else 0


def foreground_process() -> str | None:
    """Process name of the focused window (e.g. 'Code.exe'); used by Habit Memory, never the window title."""
    if not IS_WIN:
        return None
    try:
        import psutil
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.GetForegroundWindow(), ctypes.byref(pid))
        return psutil.Process(pid.value).name()
    except Exception:
        return None


def foreground_title() -> str:
    if not IS_WIN:
        return ""
    try:
        h = ctypes.windll.user32.GetForegroundWindow()
        n = ctypes.windll.user32.GetWindowTextLengthW(h)
        buf = ctypes.create_unicode_buffer(n + 1)
        ctypes.windll.user32.GetWindowTextW(h, buf, n + 1)
        return buf.value
    except Exception:
        return ""


def window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) of a window in screen pixels."""
    if not IS_WIN or not hwnd:
        return None
    try:
        r = ctypes.wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
        return r.left, r.top, r.right, r.bottom
    except Exception:
        return None


def foreground_info(own_pid: int) -> dict | None:
    """Focused window that is NOT Sutradhar itself: {'hwnd','title','proc'}. Tracked continuously so
    "convert this" still knows what 'this' is after you click Sutradhar's panel."""
    if not IS_WIN:
        return None
    try:
        import psutil
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not hwnd or pid.value == own_pid:
            return None
        n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, n + 1)
        return {"hwnd": hwnd, "pid": pid.value, "title": buf.value, "proc": psutil.Process(pid.value).name().lower()}
    except Exception:
        return None



def restore_external_focus(last: dict | None, own_pid: int) -> bool:
    """Don't send input to the assistant; restore the previously focused app only if still valid."""
    if not IS_WIN:
        return True
    import win32gui, win32process, win32con
    try:
        current = win32gui.GetForegroundWindow()
        if current and win32process.GetWindowThreadProcessId(current)[1] != own_pid:
            return True
        hwnd = (last or {}).get("hwnd")
        if not hwnd or not win32gui.IsWindow(hwnd) or not win32gui.IsWindowVisible(hwnd):
            return False
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        if pid == own_pid or pid != (last or {}).get("pid"):
            return False
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass
        return win32gui.GetForegroundWindow() == hwnd
    except Exception:
        return False


def window_owns_point(hwnd: int, x: int, y: int) -> bool:
    from win32gui import GetAncestor, WindowFromPoint

    window = WindowFromPoint((x, y))
    return bool(window and GetAncestor(window, 2) == hwnd)  # GA_ROOT


def type_unicode(text: str) -> None:
    """Send exact Unicode to the foreground app without modifying its clipboard."""
    if not IS_WIN:
        raise RuntimeError("Unicode desktop input requires Windows")
    from ctypes import wintypes as wt
    ULONG_PTR = ctypes.c_size_t
    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]
    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]
    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]
    class UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]
    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", wt.DWORD), ("u", UNION)]
    send = ctypes.windll.user32.SendInput
    send.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    send.restype = wt.UINT
    units = text.encode("utf-16-le")
    for i in range(0, len(units), 2):
        unit = int.from_bytes(units[i:i+2], "little")
        vk, scan, flag = (0x0D, 0, 0) if unit == 10 else (0x09, 0, 0) if unit == 9 else (0, unit, 4)
        if unit == 13: continue
        events = (INPUT * 2)()
        for n, flags in enumerate((flag, flag | 2)):
            events[n].type = 1
            events[n].ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        if send(2, events, ctypes.sizeof(INPUT)) != 2:
            raise OSError("Windows blocked keyboard input (possibly an elevated target window)")


def mouse_click(button: str = "left", count: int = 1) -> bool:
    if not IS_WIN: return False
    flags = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}[button]
    for _ in range(count):
        ctypes.windll.user32.mouse_event(flags[0], 0, 0, 0, 0)
        ctypes.windll.user32.mouse_event(flags[1], 0, 0, 0, 0)
        if count > 1: time.sleep(0.05)
    return True


def mouse_scroll(delta: int) -> bool:
    if not IS_WIN: return False
    ctypes.windll.user32.mouse_event(0x0800, 0, 0, delta * 120, 0)
    return True


def get_uptime() -> float:
    import psutil
    return time.time() - psutil.boot_time()


# --------------------------------------------------------------------------- Bluetooth / WiFi (Windows 10/11)
def bluetooth_status() -> str | None:
    return _radio_state("BLUETOOTH")


def _radio_state(kind: str, enable: bool | None = None) -> str | None:
    """Use the Windows radio API rather than disabling device drivers."""
    import asyncio

    async def operate():
        from winrt.windows.devices.radios import Radio, RadioAccessStatus, RadioKind, RadioState
        radios = [r for r in await Radio.get_radios_async() if r.kind == RadioKind[kind]]
        if not radios:
            return None
        if enable is not None:
            target = RadioState.ON if enable else RadioState.OFF
            for radio in radios:
                if radio.state != target:
                    if await radio.set_state_async(target) != RadioAccessStatus.ALLOWED:
                        return None
                    for _ in range(10):
                        if radio.state == target:
                            break
                        await asyncio.sleep(.1)
        states = {radio.state for radio in radios}
        if states == {RadioState.ON}:
            return "on"
        if states == {RadioState.OFF}:
            return "off"
        return None

    try:
        return asyncio.run(asyncio.wait_for(operate(), 8))
    except (ImportError, OSError, RuntimeError, TimeoutError):
        return None


def bluetooth_set(enable: bool) -> bool:
    """Enable or disable Bluetooth radio."""
    return _radio_state("BLUETOOTH", enable) == ("on" if enable else "off")


def wifi_status() -> str | None:
    """Returns 'connected', 'disconnected', 'enabled', 'disabled', or None if unavailable."""
    radio = _radio_state("WI_FI")
    if radio == "off":
        return "disabled"
    rc, out = run_ps("Get-NetAdapter | Where-Object {$_.NdisPhysicalMedium -in 1,9} | Select-Object -ExpandProperty Status | Select-Object -Unique")
    if rc != 0 or not out:
        return "enabled" if radio == "on" else None
    statuses = out.strip().splitlines()
    if "Up" in statuses:
        return "connected"
    if "Disconnected" in statuses:
        return "disconnected"
    if "Disabled" in statuses:
        return "disabled"
    return None


def wifi_set(enable: bool) -> bool:
    """Enable or disable WiFi radio."""
    return _radio_state("WI_FI", enable) == ("on" if enable else "off")


def airplane_mode_status() -> bool | None:
    """Check if airplane mode is on."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\RadioManagement\SystemRadioState") as key:
            value, _ = winreg.QueryValueEx(key, "")
        return bool(value) if value in (0, 1) else None
    except (OSError, ImportError):
        return None


def get_network_info() -> dict:
    import psutil
    stats = psutil.net_if_stats()
    io = psutil.net_io_counters()
    active = "None"
    for name, s in stats.items():
        if s.isup and name.lower() not in ("loopback", "veth"):
            active = name
            break
    return {"active": active, "sent": io.bytes_sent, "recv": io.bytes_recv, "stats": stats}


def get_gpu_info() -> list[dict]:
    rc, out = run_ps("Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM | ConvertTo-Json", timeout=10)
    if rc != 0 or not out: return []
    try:
        data = json.loads(out)
        if isinstance(data, dict): data = [data]
        return [{"name": d["Name"], "ram": d.get("AdapterRAM", 0)} for d in data]
    except Exception: return []


def set_power_mode(mode: str) -> bool:
    guid = {"balanced": "381b4222-f694-41f0-9685-ff5bb260df2e",
            "power_saver": "a1841308-3541-4fab-bc81-f71556f20b4a",
            "high_performance": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"}[mode]
    rc, _ = run_ps(f"powercfg /setactive {guid}")
    return rc == 0


def set_night_light(on: bool) -> bool:
    return launch("ms-settings:nightlight")


def get_display_settings() -> dict:
    import ctypes
    user32 = ctypes.windll.user32
    return {"width": user32.GetSystemMetrics(0), "height": user32.GetSystemMetrics(1),
            "refresh": run_ps("(Get-CimInstance Win32_VideoController).CurrentRefreshRate")[1]}
