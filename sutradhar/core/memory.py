"""Persistent desktop AI memory: working context, recent tasks, fast command cache, and user facts.

Everything lives locally in %APPDATA%/Sutradhar/memory.json (free, zero cloud dependency).
"""
from __future__ import annotations

import json
import threading

from app.core.storage import Storage
import time
from pathlib import Path

from ..i18n.normalize import normalize, strip_fillers

_NO_CACHE_INTENTS = {
    "assistant.stop",
    "assistant.repeat",
    "assistant.quit",
    "system.shutdown",
    "system.restart",
    "window.close_all",
    "window.close_except",
    "shell.run",
    "macro.record",
    "macro.stop",
    "learn.teach",
    "learn.start",
    "learn.forget",
    "memory.last",
    "memory.show",
    "memory.remember",
    "memory.forget",
}


class MemoryManager:
    """Thread-safe persistent memory for Sutradhar."""

    def __init__(self, base: Path, wake_words: list[str] | None = None):
        self.path = base / "memory.json"
        self.db = Storage(base / "memory.sqlite3")
        self.wake_words = list(wake_words or [])
        self._lock = threading.RLock()
        self.data: dict = {
            "working": {
                "last_app": None,
                "last_folder": None,
                "last_code_file": None,
                "last_language": None,
                "last_contact": None,
                "last_task": None,
            },
            "recent_tasks": [],
            "fast_cache": {},
            "facts": {},
            "aliases": {},
        }
        self._load()

    def _load(self):
        with self.db.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS desktop_memory(key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            stored = dict(db.execute('SELECT key,value FROM desktop_memory'))
        if stored:
            saved = {key: json.loads(value) for key, value in stored.items()}
        elif self.path.is_file():
            try:
                saved = json.loads(self.path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                return
        else:
            return
        if isinstance(saved, dict):
            for key, default in self.data.items():
                value = saved.get(key)
                if isinstance(value, type(default)):
                    if key == 'working':
                        default.update(value)
                    else:
                        self.data[key] = value
            if not stored:
                self.save()

    def save(self):
        with self._lock, self.db.transaction() as db:
            db.executemany('INSERT OR REPLACE INTO desktop_memory VALUES (?,?)',
                           [(k, json.dumps(v, ensure_ascii=False)) for k,v in self.data.items()])

    def _cache_key(self, raw: str, wake_words: list[str] | None = None) -> str:
        ww = wake_words if wake_words is not None else self.wake_words
        return strip_fillers(normalize(raw), ww)

    # ------------------------------------------------------------------ working context
    @property
    def working(self) -> dict:
        return self.data["working"]

    def set_context(self, **kwargs):
        with self._lock:
            changed = False
            for k, v in kwargs.items():
                if v is not None and self.data["working"].get(k) != v:
                    self.data["working"][k] = v
                    changed = True
            if changed:
                self.save()

    def hydrate_engine_context(self, ctx: dict):
        """Restore lightweight working pointers into Engine.context on startup."""
        with self._lock:
            w = self.data["working"]
            if w.get("last_app") and not ctx.get("last_app"):
                ctx["last_app"] = w["last_app"]
            if w.get("last_code_file") and not ctx.get("last_code_file"):
                p = Path(str(w["last_code_file"]))
                if p.exists():
                    ctx["last_code_file"] = str(p)
            if w.get("last_folder") and not ctx.get("last_folder"):
                p = Path(str(w["last_folder"]))
                if p.is_dir():
                    ctx["last_folder"] = str(p)
            if w.get("last_language") and not ctx.get("last_language"):
                ctx["last_language"] = w["last_language"]
            if w.get("last_contact") and not ctx.get("last_contact"):
                ctx["last_contact"] = w["last_contact"]

    # ------------------------------------------------------------------ task recording & fast recall
    def record_task(self, raw: str, contracts: list, ok: bool, summary: str, *, wake_words: list[str] | None = None):
        if not contracts:
            return
        with self._lock:
            ts = round(time.time(), 2)
            steps = [{"intent": c.intent, "slots": dict(c.slots)} for c in contracts]
            entry = {
                "raw": raw,
                "steps": steps,
                "intent": contracts[-1].intent,
                "slots": dict(contracts[-1].slots),
                "ok": bool(ok),
                "summary": (summary or "")[:240],
                "ts": ts,
            }
            self.data["recent_tasks"].append(entry)
            self.data["recent_tasks"] = self.data["recent_tasks"][-30:]
            if ok:
                self.data["working"]["last_task"] = entry
                for c in contracts:
                    if c.intent == "app.open" and c.slots.get("app"):
                        self.data["working"]["last_app"] = c.slots["app"]
                    elif c.intent == "code.open_vscode":
                        self.data["working"]["last_app"] = "vscode"
                    elif c.intent == "code.generate":
                        self.data["working"]["last_app"] = "vscode"
                        if c.slots.get("language"):
                            self.data["working"]["last_language"] = c.slots["language"]
                    elif c.intent in ("files.open_folder", "files.navigate", "workspace.set") and (
                        c.slots.get("folder") or c.slots.get("location") or c.slots.get("place")
                    ):
                        self.data["working"]["last_folder"] = c.slots.get("folder") or c.slots.get("location") or c.slots.get("place")
                    elif c.intent.startswith("whatsapp.") and c.slots.get("contact"):
                        self.data["working"]["last_contact"] = c.slots["contact"]

                # Fast execution cache: exact normalized command -> verified steps
                key = self._cache_key(raw, wake_words)
                if len(key) >= 3 and not any(s["intent"] in _NO_CACHE_INTENTS for s in steps):
                    # Don't overwrite if there is an ambiguity or dynamic pronoun that already resolved
                    resolved_steps = [{"intent": s["intent"], "slots": dict(s["slots"])} for s in steps]
                    prev = self.data["fast_cache"].get(key, {})
                    self.data["fast_cache"][key] = {
                        "steps": resolved_steps,
                        "hits": int(prev.get("hits", 0)) + 1,
                        "ts": ts,
                    }
                    if len(self.data["fast_cache"]) > 400:
                        oldest = sorted(self.data["fast_cache"].items(), key=lambda kv: kv[1].get("ts", 0))[:-320]
                        for old_k, _ in oldest:
                            self.data["fast_cache"].pop(old_k, None)
            self.save()

    def recall_fast(self, raw: str, wake_words: list[str] | None = None) -> list[dict] | None:
        key = self._cache_key(raw, wake_words)
        if not key:
            return None
        with self._lock:
            row = self.data["fast_cache"].get(key)
            if not row or not row.get("steps"):
                return None
            return [{"intent": s["intent"], "slots": dict(s.get("slots", {}))} for s in row["steps"]]

    # ------------------------------------------------------------------ facts & aliases
    def remember(self, text: str) -> tuple[str, str]:
        """Store a free-form fact or 'X is Y' mapping."""
        clean = text.strip()
        with self._lock:
            import re
            m = re.match(r"^(?:my\s+)?(.+?)\s+(?:is|=|:|number is|phone is)\s+(.+)$", clean, re.I)
            if m:
                k, v = m.group(1).strip(), m.group(2).strip()
            else:
                k, v = f"note_{len(self.data['facts']) + 1}", clean
            self.data["facts"][k] = v
            self.save()
            return k, v

    def set_alias(self, alias: str, target: str):
        with self._lock:
            n = normalize(alias)
            if n and target.strip():
                self.data["aliases"][n] = target.strip()
                self.save()

    def resolve_alias(self, name: str) -> str | None:
        with self._lock:
            return self.data["aliases"].get(normalize(name))

    def last_task_info(self) -> dict | None:
        with self._lock:
            return self.data["working"].get("last_task")

    def recent(self, limit: int = 5) -> list[dict]:
        with self._lock:
            return list(self.data["recent_tasks"][-limit:])

    def summary_text(self) -> str:
        with self._lock:
            w = self.data["working"]
            parts = []
            if w.get("last_app"):
                parts.append(f"last_app={w['last_app']}")
            if w.get("last_folder"):
                parts.append(f"last_folder={w['last_folder']}")
            if w.get("last_code_file"):
                parts.append(f"last_code_file={Path(str(w['last_code_file'])).name}")
            if w.get("last_language"):
                parts.append(f"last_language={w['last_language']}")
            if w.get("last_contact"):
                parts.append(f"last_contact={w['last_contact']}")
            lt = w.get("last_task")
            if lt:
                parts.append(f"last_task=\"{lt.get('raw', '')}\" ({lt.get('intent', '')})")
            if self.data["recent_tasks"]:
                hist = " -> ".join(t.get("raw", "")[:40] for t in self.data["recent_tasks"][-4:])
                parts.append(f"recent=[{hist}]")
            if self.data["facts"]:
                facts_str = "; ".join(f"{k}: {v}" for k, v in list(self.data["facts"].items())[-8:])
                parts.append(f"facts=[{facts_str}]")
            return " | ".join(parts)

    def clear(self):
        with self._lock:
            self.data = {
                "working": {
                    "last_app": None,
                    "last_folder": None,
                    "last_code_file": None,
                    "last_language": None,
                    "last_contact": None,
                    "last_task": None,
                },
                "recent_tasks": [],
                "fast_cache": {},
                "facts": {},
                "aliases": {},
            }
            self.save()
