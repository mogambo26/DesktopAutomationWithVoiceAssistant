"""Teach-by-showing macros: record mouse and keyboard, replay (abort-aware)."""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path


def _safe(name: str) -> str:
    return re.sub(r"[^\w\-]+", "_", name.strip(), flags=re.U)[:60] or "macro"


class MacroRecorder:
    def __init__(self):
        self.name = None
        self.actions: list[dict] = []
        self._last = 0.0
        self._text: list[str] = []
        self._ml = self._kl = None
        self._lock = threading.Lock()
        self._modifiers = set()

    @property
    def recording(self) -> bool:
        return self.name is not None

    def _delay(self) -> float:
        now = time.monotonic()
        d, self._last = (round(now - self._last, 2) if self._last else 0.0), now
        return min(d, 5.0)

    def _flush(self):
        if self._text:
            self.actions.append({"t": "text", "s": "".join(self._text), "d": self._delay()})
            self._text = []

    def start(self, name: str):
        from pynput import keyboard, mouse
        self.name, self.actions, self._last, self._text = name, [], 0.0, []
        self._modifiers.clear()

        def on_click(x, y, button, pressed):
            if pressed:
                with self._lock:
                    self._flush()
                    self.actions.append({"t": "click", "x": int(x), "y": int(y), "b": button.name, "d": self._delay()})

        def key_name(key):
            ch = getattr(key, "char", None)
            k = getattr(key, "name", None) or ch or str(key)
            if ch and len(ch) == 1 and 1 <= ord(ch) <= 26:
                k = chr(ord(ch) + 96)
            return {"ctrl_l":"ctrl", "ctrl_r":"ctrl", "alt_l":"alt", "alt_r":"alt", "shift_l":"shift", "shift_r":"shift", "cmd":"win", "cmd_l":"win", "cmd_r":"win"}.get(k, k)

        def on_press(key):
            with self._lock:
                k = key_name(key)
                if k in {"ctrl", "alt", "shift", "win"}:
                    self._modifiers.add(k)
                    return
                ch = getattr(key, "char", None)
                if self._modifiers & {"ctrl", "alt", "win"} or (self._modifiers and not ch):
                    self._flush()
                    self.actions.append({"t":"hotkey", "keys":sorted(self._modifiers)+[k.lower()], "d":self._delay()})
                elif ch and ch.isprintable():
                    self._text.append(ch)
                else:
                    self._flush()
                    self.actions.append({"t":"key", "k":k, "d":self._delay()})

        def on_release(key):
            with self._lock:
                self._modifiers.discard(key_name(key))

        self._ml = mouse.Listener(on_click=on_click)
        self._kl = keyboard.Listener(on_press=on_press, on_release=on_release)
        self._ml.start()
        self._kl.start()

    def stop(self, folder: Path) -> tuple[str, int]:
        for l in (self._ml, self._kl):
            if l:
                l.stop()
        with self._lock:
            self._flush()
        name, acts = self.name, self.actions
        self.name = None
        (folder / f"{_safe(name)}.json").write_text(
            json.dumps({"name": name, "actions": acts}, indent=1, ensure_ascii=False), encoding="utf-8")
        return name, len(acts)


def list_macros(folder: Path) -> list[str]:
    out = []
    for f in sorted(folder.glob("*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8"))["name"])
        except Exception:
            continue
    return out


def load_macro(folder: Path, name: str) -> list[dict] | None:
    from rapidfuzz import fuzz, process
    names = list_macros(folder)
    if not names:
        return None
    from ..i18n.normalize import normalize, skeleton
    hit = process.extractOne(normalize(name), {n: normalize(n) for n in names}, scorer=fuzz.WRatio, score_cutoff=80)
    if not hit:
        hit = process.extractOne(skeleton(name), {n: skeleton(n) for n in names}, scorer=fuzz.ratio, score_cutoff=80)
    if not hit:
        return None
    return json.loads((folder / f"{_safe(hit[2])}.json").read_text(encoding="utf-8"))["actions"]


def replay(actions: list[dict], abort: threading.Event, on_step=None) -> bool:
    if not actions or len(actions) > 500 or abort.is_set():
        return False
    import pyautogui
    for i, a in enumerate(actions):
        if abort.wait(min(a.get("d", 0), 5.0)):
            return False
        if a["t"] == "click":
            pyautogui.click(a["x"], a["y"], button=a.get("b", "left"))
        elif a["t"] == "text":
            from ..platform_win import win
            if not win.IS_WIN:
                pyautogui.write(a["s"], interval=0.02)
            else:
                win.type_unicode(a["s"])
        elif a["t"] == "hotkey":
            if not a.get("keys") or not all(k in pyautogui.KEYBOARD_KEYS for k in a["keys"]):
                return False
            pyautogui.hotkey(*a["keys"])
        elif a["t"] == "key":
            k = {"cmd": "win", "ctrl_l": "ctrl", "ctrl_r": "ctrl", "shift_r": "shift", "alt_l": "alt", "alt_r": "alt",
                 "alt_gr": "alt"}.get(a["k"], a["k"])
            if k not in pyautogui.KEYBOARD_KEYS:
                return False
            pyautogui.press(k)
        else:
            return False
        if on_step:
            on_step(i + 1, len(actions))
    return True
