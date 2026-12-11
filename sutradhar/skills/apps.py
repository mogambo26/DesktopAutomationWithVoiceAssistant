"""Open / close apps, websites and folders. Matching works across scripts (क्रोम == chrome == Chrome)."""
from __future__ import annotations

import os
import shutil
import subprocess
import webbrowser

from rapidfuzz import fuzz, process

from ..i18n import lexicon as lx
from ..i18n.match import similarity
from ..i18n.normalize import normalize
from ..platform_win import win
from .base import Ctx, Result, fail, ok, skill


def find_installed(query: str, limit: int = 3) -> list[tuple[str, str, float]]:
    """Fuzzy search the Start Menu. Combines text similarity with a consonant-skeleton match so that
    'टेलिग्राम' finds 'Telegram' even though no alias was ever written for it."""
    apps = win.start_apps()
    if not apps:
        return []
    scored = [(name, target, similarity(query, name)) for name, target in apps]
    scored.sort(key=lambda x: (-x[2], len(x[0])))
    return [s for s in scored[:limit] if s[2] >= 78]


def _try_launch_app(key: str, raw: str) -> tuple[bool, str]:
    spec = lx.APPS.get(key)
    candidates = (spec["start"] + [spec["en"]]) if spec else [raw]
    for cand in candidates:
        hits = find_installed(cand, 1)
        if hits and hits[0][2] >= 88 and win.launch(hits[0][1]):
            return True, hits[0][0]
    if spec and spec.get("uri") and win.IS_WIN and win.launch(spec["uri"]):
        return True, spec["en"]
    if spec and win.IS_WIN:
        exe = spec.get("exe") or (spec["proc"][0] if spec["proc"] else None)
        if exe and (shutil.which(exe) or os.path.exists(exe)) and win.launch(exe):
            return True, spec["en"]
    if not spec:
        hits = find_installed(raw, 1)
        if hits and win.launch(hits[0][1]):
            return True, hits[0][0]
    return False, ""


@skill("app.open")
def app_open(ctx: Ctx, app: str):
    folder = lx.lookup("folder", app) if app not in lx.APPS else None
    if folder:
        return files_open_folder(ctx, folder)
    if app == "whatsapp":
        from ..core.whatsapp_desktop import WhatsAppDesktop
        from ..core.whatsapp_web import WhatsAppError
        try:
            backend = WhatsAppDesktop()
            backend.call(lambda abort: backend._window(abort, launch=True).set_focus(), ctx.abort)
            ctx.set_last_app(app)
            return ok("r.opened", name="WhatsApp")
        except WhatsAppError as exc:
            return Result(False, text=str(exc))
    if app in lx.APPS or app not in lx.SITES:
        done, name = _try_launch_app(app, app)
        if done:
            ctx.set_last_app(app if app in lx.APPS else name)
            return ok("r.opened", name=name)
    if app in lx.SITES:                                    # site-only name, or app missing -> web version
        if not ctx.online:
            return fail("r.offline_needed")
        webbrowser.open(lx.SITES[app]["url"])
        ctx.set_last_app(app)
        return ok("r.opened", name=lx.display_name("site", app, ctx.lang))
    if "." in app and " " not in app:                      # "open github.com"
        if not ctx.online:
            return fail("r.offline_needed")
        webbrowser.open(app if app.startswith("http") else "https://" + app)
        return ok("r.opened", name=app)
    return fail("r.app_missing", name=app)


def _procs_for(key: str, raw: str) -> list[str]:
    spec = lx.APPS.get(key)
    if spec and spec["proc"]:
        return spec["proc"]
    import psutil
    names = {p.info["name"] for p in psutil.process_iter(["name"]) if p.info["name"]}
    hit = process.extractOne(normalize(raw), [normalize(n.removesuffix(".exe")) for n in names], scorer=fuzz.WRatio, score_cutoff=85)
    if hit:
        return [n for n in names if normalize(n.removesuffix(".exe")) == hit[0]]
    return []


@skill("app.close")
def app_close(ctx: Ctx, app: str):
    import psutil
    procs = _procs_for(app, app)
    wanted = {p.casefold() for p in procs}
    victims = [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").casefold() in wanted]
    if not victims:
        return fail("r.app_not_running", name=lx.display_name("app", app, ctx.lang) if app in lx.APPS else app)
    requested = False
    if win.IS_WIN:
        from .windowsctl import enum_windows, plan_close, post_close
        targets = [w for w in plan_close(enum_windows(), os.getpid()) if w["proc"].casefold() in wanted]
        for w in targets:
            requested = post_close(w["hwnd"]) or requested
        if not targets:
            return fail("r.fail", why="No closable application window found")
    else:
        for p in victims:
            try:
                p.terminate()
                requested = True
            except Exception:
                pass
    if not requested:
        return fail("r.fail", why="Windows refused the close request")
    if ctx.last_app == app:
        ctx.set_last_app(None)
    return ok("r.closed", name=lx.display_name("app", app, ctx.lang) if app in lx.APPS else app)


@skill("files.open_folder")
def files_open_folder(ctx: Ctx, folder: str):
    path = win.known_folder(folder)
    if not win.launch(str(path)):
        return fail("r.fail", why=str(path))
    return ok("r.folder", name=lx.display_name("folder", folder, ctx.lang))
