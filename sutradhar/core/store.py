"""Settings and small persistent stores (JSON on disk, no database needed)."""
from __future__ import annotations

import json
import os
import secrets
import sys
import threading
import time
from pathlib import Path


def data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    d = Path(os.environ.get("SUTRADHAR_HOME", base / "SutradharRebuild"))
    d.mkdir(parents=True, exist_ok=True)
    return d


DEFAULTS = {
    "ui_lang": "auto",                 # auto | en | hi | mr  (language of replies)
    "voice_langs": ["mr", "hi", "en"], # order tried when decoding speech
    "stt_mode": "auto",                # auto | online | offline
    "whisper_model": "small",          # tiny | base | small | medium  (offline STT)
    "tts_enabled": True,
    "tts_mode": "auto",                # auto | online | offline
    "voice_gender": "female",          # female | male
    "natural_voice_defaults": True,
    "voice_style": "natural",             # natural | holo | warm
    "voice_rate": 0,                   # percent, -30..+40
    "voice_pitch": 0,                  # Hz, -20..+20
    "voice_volume": 100,
    "speak_mode": "all",               # all | answers | off  (answers = skip "Done." acknowledgements)
    "earcons": False,                   # soft chimes when the mic is live / a command finishes
    "mic_warm_seconds": 20,            # keep the microphone open this long after use (0 = open only when listening)
    "preload_models": True,
    "end_silence": 0.65,
    "wake_enabled": False,
    "recognition_enabled": True,
    "speaker_mode": "anyone",
    "cloud_ai": False,
    "show_orb_on_start": False,
    "wake_detector": "auto",           # auto: dedicated keyword, then Whisper if unavailable
    "wake_words": ["hey sutradhar", "hey sootradhar", "हे सूत्रधार", "हे सुतरधार"],
    "confirm_threshold": 0.72,         # below this the contract is read back for confirmation
    "ghost_delay": 1.0,                # seconds of abortable countdown before medium-risk steps
    "hotkey_toggle": "<ctrl>+<space>",
    "hotkey_listen": "<ctrl>+<alt>+<space>",
    "home_city": "",
    "allow_shell": False,
    "ollama_enabled": True,
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "qwen2.5:3b",
    "ollama_code_model": "qwen2.5-coder:7b",
    "api_enabled": False,
    "api_port": 8765,
    "api_token": "",
    "accent": "#00E5FF",
    "orb_pos": None,
    "hud_pos": None,
    "autostart": False,
    "contacts": {},                    # name -> phone (WhatsApp); names may be in any script
    "default_country_code": "91",
    "translate_engine": "auto",        # auto | online | offline
    "translate_target": "hi",
    "user_name": "",                   # how Sutradhar addresses you
    "persona_style": "friendly",       # friendly | concise
    "learn_enabled": False,            # Habit Memory (see core/learn.py) -- off until you opt in
    "learn_activity": False,           # also notice which apps are in the foreground (process names only)
    "learn_asked": False,
    "workspace": "",                   # current coding folder; new files go here until you change it
    "rec_fps": 15,
    "recorder_app": "",                # remembered screen-recorder choice ("" = ask each time)
    "obs_password": "",
    "obs_port": 4455,
    "games": {},                       # your own game shortcuts: {"name": "path or url"}
    "reduce_motion": False,
    "classic_ui": False,               # True = the older widget dashboard instead of the 3D one
    "pinned": ["chrome", "vscode", "explorer", "calculator", "spotify", "settings"],
}


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "settings.json"
        self._lock = threading.RLock()
        self.data = dict(DEFAULTS)
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                self.data.update(saved)
                if not saved.get("natural_voice_defaults"):
                    for key, previous in (("voice_style", "holo"), ("voice_rate", 6), ("earcons", True)):
                        if saved.get(key) == previous:
                            self.data[key] = DEFAULTS[key]
                    self.data["natural_voice_defaults"] = True
                    self.save()
            except Exception:
                pass
        if not self.data.get("api_token"):
            self.data["api_token"] = secrets.token_urlsafe(24)
            self.save()

    def __getitem__(self, k):
        return self.data.get(k, DEFAULTS.get(k))

    def get(self, k, default=None):
        return self.data.get(k, default)

    def __setitem__(self, k, v):
        with self._lock:
            self.data[k] = v
            self.save()

    def save(self):
        with self._lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)


class JsonList:
    """A list persisted as JSON (notes, timers, history)."""
    def __init__(self, name: str, limit: int | None = None, base: Path | None = None):
        self.path = (base or data_dir()) / f"{name}.json"
        self.limit = limit
        self._lock = threading.RLock()
        self.items: list = []
        if self.path.exists():
            try:
                self.items = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                self.items = []

    def add(self, item):
        with self._lock:
            self.items.append(item)
            if self.limit and len(self.items) > self.limit:
                self.items = self.items[-self.limit:]
            self._save()

    def replace(self, items: list):
        with self._lock:
            self.items = items
            self._save()

    def clear(self):
        self.replace([])

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.items, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)


class Store:
    def __init__(self, base: Path | None = None):
        self.base = base or data_dir()
        self.base.mkdir(parents=True, exist_ok=True)
        self.settings = Settings(self.base / "settings.json")
        self.notes = JsonList("notes", base=self.base)
        self.timers = JsonList("timers", base=self.base)
        self.history = JsonList("history", limit=300, base=self.base)
        self.macro_dir = self.base / "macros"
        self.macro_dir.mkdir(exist_ok=True)

    def add_note(self, text: str):
        self.notes.add({"text": text, "ts": time.time()})
