"""Notes, timers, reminders and file search."""
from __future__ import annotations

import os
import time
from pathlib import Path

from rapidfuzz import fuzz

from ..i18n import lexicon as lx
from ..i18n.normalize import format_duration, normalize, skeleton
from ..platform_win import win
from .base import Ctx, fail, ok, skill


@skill("notes.add")
def note_add(ctx: Ctx, text: str, **_):
    ctx.store.add_note(text)
    return ok("r.note_saved")


@skill("notes.list")
def note_list(ctx: Ctx, **_):
    items = ctx.store.notes.items
    if not items:
        return ok("r.notes_none", answer=True)
    last = items[-5:]
    return ok("r.notes_list", answer=True, n=len(items), notes="; ".join(i["text"] for i in last))


@skill("notes.clear")
def note_clear(ctx: Ctx, **_):
    ctx.store.notes.clear()
    return ok("r.notes_cleared")


@skill("timer.set")
def timer_set(ctx: Ctx, duration: int, **_):
    ctx.engine.scheduler.add(duration, "")
    return ok("r.timer_set", duration=format_duration(duration, ctx.lang))


@skill("reminder.set")
def reminder_set(ctx: Ctx, duration: int, text: str, **_):
    ctx.engine.scheduler.add(duration, text)
    return ok("r.timer_set", duration=format_duration(duration, ctx.lang))


@skill("timer.cancel")
def timer_cancel(ctx: Ctx, **_):
    return ok("r.timer_cancelled", n=ctx.engine.scheduler.cancel_all())


@skill("files.search")
def file_search(ctx: Ctx, query: str, **_):
    q, qs = normalize(query), skeleton(query)
    roots = [win.known_folder(k) for k in ("desktop", "documents", "downloads", "pictures")]
    hits, deadline, scanned = [], time.time() + 6, 0
    for root in roots:
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ("node_modules", "__pycache__", "appdata")]
            for f in files:
                scanned += 1
                stem = Path(f).stem
                s = max(fuzz.partial_ratio(q, normalize(stem)), fuzz.ratio(qs, skeleton(stem)) if len(qs) >= 3 else 0)
                if s >= 85:
                    hits.append((s, str(Path(dirpath) / f)))
            if ctx.abort.is_set() or time.time() > deadline:
                break
    hits.sort(reverse=True)
    if not hits:
        return ok("r.files_none", answer=True, query=query)
    win.launch(str(Path(hits[0][1]).parent))
    return ok("r.files_found", answer=True, n=len(hits), names=", ".join(Path(p).name for _, p in hits[:3]))
