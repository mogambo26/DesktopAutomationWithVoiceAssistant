"""Usage learning ("Habit Memory"): local, transparent, switchable, deletable.

This is NOT model fine-tuning.  It is three small, explainable mechanisms:

1. Personal phrase memory  – when you correct a misunderstanding ("I meant volume down"), the exact wording you
   used is remembered and understood next time.
2. Habit & sequence statistics – "you open VS Code around 9 am on most days", "after Chrome you usually open
   Spotify".  Sutradhar then *offers* (never silently does) the action, or offers to bundle a sequence into a routine.
3. Personal vocabulary – the names of your most-used apps and phrases are fed to the speech recogniser as a
   hint, which measurably helps Marathi/Hindi pronunciations of *your* apps.

Only intents and app/folder/site names are stored, never screen content or typed text.  All files live in
%APPDATA%\\Sutradhar and can be viewed or wiped from Dashboard -> Insights.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

from rapidfuzz import fuzz, process

from ..i18n.normalize import normalize, strip_fillers

HABIT_SLOT = {              # the slot that names each habit ("app.open|chrome" -> app="chrome")
    "app.open": "app",
    "game.launch": "game",
    "files.open_folder": "folder",
    "web.open": "site",
    "macro.run": "name",
    "routine.run": "name",
    "code.open_vscode": "",
}
HABIT_INTENTS = set(HABIT_SLOT)
SUGGEST_COOLDOWN = 30 * 60


class _Json:
    def __init__(self, path: Path, default):
        self.path, self.default, self._lock = path, default, threading.RLock()
        self.data = default() if callable(default) else default
        if path.exists():
            try:
                self.data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass

    def save(self):
        with self._lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)

    def wipe(self):
        with self._lock:
            self.data = self.default() if callable(self.default) else self.default
            self.path.unlink(missing_ok=True)


def signature(intent: str, slots: dict) -> str | None:
    slot = HABIT_SLOT.get(intent)
    if slot is None:
        return None
    return f"{intent}|{slots.get(slot) or ''}"


class Learner:
    def __init__(self, store):
        self.settings = store.settings
        base = store.base
        self.usage = _Json(base / "usage.json", list)
        self.phrases = _Json(base / "phrases.json", dict)
        self.activity = _Json(base / "activity.json", dict)
        self.routines = _Json(base / "routines.json", list)
        self.snooze = _Json(base / "snooze.json", dict)
        self._last_suggest = 0.0

    # ------------------------------------------------------------------ switches
    @property
    def enabled(self) -> bool:
        return bool(self.settings["learn_enabled"])

    @property
    def observe_apps(self) -> bool:
        return self.enabled and bool(self.settings["learn_activity"])

    # ------------------------------------------------------------------ recording
    def record(self, intent: str, slots: dict, ok: bool, now: float | None = None):
        if not (self.enabled and ok):
            return
        sig = signature(intent, slots)
        if not sig:
            return
        t = now or time.time()
        d = dt.datetime.fromtimestamp(t)
        self.usage.data.append({"t": round(t), "s": sig, "h": d.hour, "day": d.strftime("%Y-%m-%d")})
        self.usage.data[:] = self.usage.data[-4000:]
        self.usage.save()

    def sample_foreground(self, proc: str | None, seconds: int = 30, now: float | None = None):
        if not self.observe_apps or not proc or proc.lower() in ("python.exe", "pythonw.exe", "python", "sutradhar.exe"):
            return
        h = str(dt.datetime.fromtimestamp(now or time.time()).hour)
        row = self.activity.data.setdefault(proc.lower(), {})
        row[h] = row.get(h, 0) + seconds
        self.activity.save()

    # ------------------------------------------------------------------ personal phrases
    def teach(self, raw: str, intent: str | None = None, slots: dict | None = None, steps: list | None = None,
              explicit: bool = False):
        """Remember "when I say <raw> do <steps>".  Explicit teaching (you told me / confirmed it) is always stored;
        passive corrections only while learning is switched on."""
        if not (explicit or self.enabled):
            return
        wake = self.settings["wake_words"] or []
        n = strip_fillers(normalize(raw), wake) or normalize(raw)
        if len(n) < 3:
            return
        steps = steps or [{"intent": intent, "slots": slots or {}}]
        row = self.phrases.data.get(n, {"n": 0})
        self.phrases.data[n] = {"intent": steps[0]["intent"], "slots": steps[0].get("slots", {}), "steps": steps,
                                "n": row["n"] + 1, "ts": round(time.time())}
        self.phrases.save()

    def lookup(self, raw: str):
        if not self.phrases.data:
            return None
        n = normalize(raw)
        hit = self.phrases.data.get(n)
        if hit is not None:
            return hit
        stripped = strip_fillers(n, self.settings["wake_words"] or [])
        return self.phrases.data.get(stripped) if stripped else None

    def suggest(self, raw: str):
        """Retrieve a similar personal example for confirmation before reuse."""
        q = strip_fillers(normalize(raw), self.settings["wake_words"] or []) or normalize(raw)
        matches = process.extract(q, list(self.phrases.data), scorer=fuzz.token_sort_ratio,
                                  score_cutoff=76, limit=2)
        if not matches or (len(matches) > 1 and matches[0][1] - matches[1][1] < 8):
            return None
        return self.phrases.data[matches[0][0]]

    def forget_phrase(self, norm: str):
        self.phrases.data.pop(norm, None)
        self.phrases.save()

    # ------------------------------------------------------------------ habits
    @staticmethod
    def _hour_gap(a: int, b: int) -> int:
        d = abs(a - b)
        return min(d, 24 - d)

    def habit_now(self, now: float | None = None):
        """-> (signature, days) of something you usually do around this hour and haven't done today."""
        if not self.enabled:
            return None
        t = now or time.time()
        cur = dt.datetime.fromtimestamp(t)
        today = cur.strftime("%Y-%m-%d")
        days: dict[str, set] = defaultdict(set)
        done_today = set()
        for e in self.usage.data:
            if e["day"] == today:
                done_today.add(e["s"])
            elif self._hour_gap(e["h"], cur.hour) <= 1:
                days[e["s"]].add(e["day"])
        ranked = sorted(((len(v), s) for s, v in days.items() if len(v) >= 3 and s not in done_today), reverse=True)
        for n, sig in ranked:
            if self.snooze.data.get(sig, 0) < t:
                return sig, n
        return None

    def predict_next(self, sig: str):
        """After `sig`, what do you usually do within 3 minutes?  -> (next_sig, days)"""
        pairs: dict[str, set] = defaultdict(set)
        ev = sorted(self.usage.data, key=lambda e: e["t"])
        for a, b in zip(ev, ev[1:]):
            if a["s"] == sig and b["s"] != sig and b["t"] - a["t"] <= 180:
                pairs[b["s"]].add(b["day"])
        ranked = sorted(((len(v), s) for s, v in pairs.items() if len(v) >= 3), reverse=True)
        for n, nxt in ranked:
            if self.snooze.data.get(sig + ">" + nxt, 0) < time.time():
                return nxt, n
        return None

    def snooze_for(self, key: str, days: int = 7):
        self.snooze.data[key] = time.time() + days * 86400
        self.snooze.save()

    def may_suggest(self) -> bool:
        return time.time() - self._last_suggest > SUGGEST_COOLDOWN

    def mark_suggested(self):
        self._last_suggest = time.time()

    # ------------------------------------------------------------------ routines
    def add_routine(self, steps: list[dict], name: str | None = None) -> str:
        name = name or f"routine {len(self.routines.data) + 1}"
        self.routines.data.append({"name": name, "steps": steps, "ts": round(time.time())})
        self.routines.save()
        return name

    def find_routine(self, name: str):
        names = {r["name"]: normalize(r["name"]) for r in self.routines.data}
        m = process.extractOne(normalize(name), names, scorer=fuzz.WRatio, score_cutoff=80)
        return next((r for r in self.routines.data if r["name"] == m[2]), None) if m else None

    # ------------------------------------------------------------------ vocabulary + insights
    def vocab_prompt(self) -> str:
        top = [s.split("|")[1] for s, _ in Counter(e["s"] for e in self.usage.data).most_common(10) if "|" in s] if self.enabled else []
        phrases = list(self.phrases.data)[:6]
        if not self.enabled:
            return ", ".join(phrases)             # taught phrases still help recognition even with passive learning off
        return ", ".join(x for x in top + phrases if x)

    def insights(self) -> dict:
        c = Counter(e["s"] for e in self.usage.data)
        by_hour = [0] * 24
        for e in self.usage.data:
            by_hour[e["h"]] += 1
        proc = {p: sum(h.values()) for p, h in self.activity.data.items()}
        return {"top": c.most_common(8), "by_hour": by_hour, "phrases": self.phrases.data, "routines": self.routines.data,
                "apps": sorted(proc.items(), key=lambda x: -x[1])[:8], "events": len(self.usage.data)}

    def forget_all(self):
        for j in (self.usage, self.phrases, self.activity, self.routines, self.snooze):
            j.wipe()
