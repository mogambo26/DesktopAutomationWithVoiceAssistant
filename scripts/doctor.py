"""Health check: tells you exactly which Sutradhar capabilities work on this PC."""
import importlib
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK, NO = "[ OK ]", "[ -- ]"


def check(label, fn):
    try:
        res = fn()
        print(OK, label, f"- {res}" if isinstance(res, str) else "")
    except Exception as exc:
        print(NO, label, f"- {type(exc).__name__}: {exc}")


def mod(name):
    return lambda: importlib.import_module(name) and ""


print(f"Python {sys.version.split()[0]} on {sys.platform}")
for m, label in (("PySide6", "UI (PySide6)"), ("playwright.sync_api", "WhatsApp Web controller"), ("pywinauto", "Windows accessibility automation"), ("pyautogui", "mouse/keyboard"), ("pynput", "hotkeys + macros"),
                 ("psutil", "system stats"), ("rapidfuzz", "fuzzy matching"), ("sounddevice", "microphone"),
                 ("speech_recognition", "online speech (Google)"), ("faster_whisper", "offline speech (Whisper)"),
                 ("edge_tts", "online voices"), ("pyttsx3", "offline voices"), ("pycaw", "exact volume"),
                 ("pytesseract", "OCR bindings"), ("yt_dlp", "YouTube play"), ("fastapi", "local API"),
                 ("miniaudio", "voice decoding"), ("websocket", "OBS control"), ("pptx", "PowerPoint editing"),
                 ("docx", "Word editing"), ("openpyxl", "Excel editing"), ("pypdfium2", "PDF reading"),
                 ("win32com.client", "live Office / Explorer (pywin32)"),
                 ("mss", "built-in screen recorder: capture"), ("imageio_ffmpeg", "built-in screen recorder: encoder"),
                 ("argostranslate", "offline translation (optional)"), ("PySide6.QtWebEngineWidgets", "3D dashboard (WebGL)")):
    check(label, mod(m))
from sutradhar.core.screenocr import check_ocr
check("Screen OCR sample (languages tested)", check_ocr)

if sys.platform == "win32":
    from sutradhar.platform_win.win import get_volume
    def audio_endpoint():
        level = get_volume()
        if level is None:
            raise RuntimeError("Windows could not read the default speaker. Check Sound settings and rerun install.bat.")
        return f"current volume {level}%"
    check("Windows speaker endpoint", audio_endpoint)



def mics():
    import sounddevice as sd
    inputs = [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0]
    if not inputs:
        raise RuntimeError("no input device")
    return f"{len(inputs)} input device(s), default: {sd.query_devices(kind='input')['name']}"


check("microphone devices", mics)


def net():
    from sutradhar.core.net import is_online
    return "online" if is_online(0) else "offline (offline mode will be used)"


check("internet", net)


def ollama():
    from sutradhar.core import llm
    if not llm.available("http://127.0.0.1:11434"):
        raise RuntimeError("not running (optional: https://ollama.com)")
    import json, urllib.request
    with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3) as response:
        models = [m.get("name", "") for m in json.load(response).get("models", [])]
    if not models:
        raise RuntimeError("Ollama running but no models installed: ollama pull qwen2.5:3b")
    return "installed: " + ", ".join(models)


check("local AI (Ollama)", ollama)


def voices():
    import pyttsx3
    names = [v.name for v in pyttsx3.init().getProperty("voices")]
    return ", ".join(names)


check("Windows offline voices", voices)


def program(label, *names, extra=()):
    def f():
        for n in names:
            p = shutil.which(n)
            if p:
                return p
        for p in extra:
            if os.path.exists(p):
                return p
        raise RuntimeError("not found")
    check(label, f)


program("VS Code (coding by voice)", "code", extra=(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\bin\code.cmd"),))
program("OBS Studio (screen recording)", "obs64", extra=(r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",))
program("LibreOffice (free Office -> PDF fallback)", "soffice", extra=(r"C:\Program Files\LibreOffice\program\soffice.exe",))


def obs_cfg():
    from sutradhar.core.obs import read_obs_config
    c = read_obs_config()
    if not c:
        raise RuntimeError("OBS WebSocket config not found (open OBS once: Tools > WebSocket Server Settings)")
    return f"port {c['port']}, password {'found' if c.get('password') else 'none'}"


check("OBS WebSocket settings", obs_cfg)


def voices_cfg():
    from sutradhar.voice.tts import EDGE_VOICE
    return "female + male neural voices for en / hi / mr: " + ", ".join(EDGE_VOICE["female"].values())


check("neural voices (online)", voices_cfg)
