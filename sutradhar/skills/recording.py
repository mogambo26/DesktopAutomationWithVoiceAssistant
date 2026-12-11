"""Screen recording by voice: asks which app to use, picks the Screen-Recording scene, records, stops on time.

OBS Studio is driven over its built-in WebSocket (free).  Xbox Game Bar is the zero-install alternative
(it records the active window).
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from rapidfuzz import fuzz

from ..core import obs, screenrec
from ..i18n.normalize import format_duration, normalize, skeleton
from ..platform_win import win
from .apps import find_installed
from .base import Ctx, Result, fail, ok, skill

_OBS_PATHS = [r"C:\Program Files\obs-studio\bin\64bit\obs64.exe", r"C:\Program Files (x86)\obs-studio\bin\64bit\obs64.exe"]


def obs_installed() -> bool:
    if any(os.path.exists(p) for p in _OBS_PATHS):
        return True
    return bool(find_installed("OBS Studio", 1))


def obs_running() -> bool:
    import psutil
    return any((p.info["name"] or "").lower().startswith("obs64") for p in psutil.process_iter(["name"]))


def detect_recorders() -> list[tuple[str, str]]:
    out = []
    if screenrec.available():
        out.append(("Sutradhar Recorder (built-in)", "builtin"))
    if obs_installed() or obs_running():
        out.append(("OBS Studio", "obs"))
    if win.IS_WIN:
        out.append(("Xbox Game Bar", "gamebar"))
    return out


def rank_scenes(scenes: list[str]) -> list[str]:
    """Scenes that look like 'Screen Recording' first (matches across scripts: 'स्क्रीन रेकॉर्डिंग')."""
    target, tskel = normalize("screen recording"), skeleton("screen recording")
    scored = []
    for s in scenes:
        n = normalize(s)
        sc = max(fuzz.WRatio(target, n), fuzz.ratio(tskel, skeleton(s)))
        if any(k in n for k in ("screen", "display", "desktop", "monitor")):
            sc = max(sc, 88)
        scored.append((sc, s))
    scored.sort(key=lambda x: -x[0])
    return [s for sc, s in scored if sc >= 85]


def _connect(ctx: Ctx, launch: bool = True) -> obs.OBSClient:
    pw, port = ctx.settings["obs_password"], int(ctx.settings["obs_port"])
    try:
        return obs.connect(pw, port)
    except obs.OBSError:
        if not launch or obs_running():
            raise
    hits = find_installed("OBS Studio", 1)
    target = hits[0][1] if hits else next((p for p in _OBS_PATHS if os.path.exists(p)), None)
    if not target or not win.launch(target):
        raise obs.OBSError("OBS missing")
    for _ in range(30):                                   # wait for OBS to finish starting (abort-aware)
        if not ctx.sleep(1.0):
            raise obs.OBSError("aborted")
        try:
            return obs.connect(pw, port)
        except obs.OBSError:
            continue
    raise obs.OBSError("OBS did not start")


def _begin(ctx: Ctx, cli: obs.OBSClient, scene: str, duration: int | None) -> Result:
    cli.request("SetCurrentProgramScene", {"sceneName": scene})
    if cli.request("GetRecordStatus").get("outputActive"):
        cli.close()
        return fail("r.rec_already")
    cli.request("StartRecord")
    cli.close()
    _mark(ctx.engine, "obs", duration, ctx.lang)
    return ok("r.rec_started_for", duration=format_duration(duration, ctx.lang)) if duration else ok("r.rec_started")


def _mark(engine, app: str, duration: int | None, lang: str):
    timer = None
    if duration:
        timer = threading.Timer(duration, _auto_stop, args=(engine, lang))
        timer.daemon = True
        timer.start()
    engine.context["recording"] = {"app": app, "t0": time.time(), "timer": timer}
    engine.bus.emit("recording", active=True)


def _auto_stop(engine, lang):
    from ..i18n.strings import t
    from .base import Ctx
    res = stop_recording(Ctx(engine, lang, engine.abort_event))
    engine.bus.emit("notify", title="Sutradhar", message=t("r.rec_done_notice", lang))
    engine._reply(res.render(lang), res.ok, lang, speak=res.render_spoken(lang), answer=True)


def _builtin(ctx: Ctx, duration: int | None) -> Result:
    from ..core.store import data_dir
    try:
        rec = screenrec.ScreenRecorder(win.known_folder("videos") / "Sutradhar", fps=int(ctx.settings["rec_fps"]))
        rec.start()
    except screenrec.RecorderUnavailable:
        return fail("r.rec_need_deps")
    ctx.engine.context["screenrec"] = rec
    _mark(ctx.engine, "builtin", duration, ctx.lang)
    return ok("r.rec_started_for", duration=format_duration(duration, ctx.lang)) if duration else ok("r.rec_started")


def _fallback_ask(ctx: Ctx, duration: int | None, failure: Result) -> Result:
    """OBS not reachable -> offer the built-in recorder instead of just failing."""
    if not screenrec.available():
        return failure
    from ..i18n.strings import t
    return ctx.ask("q.rec_fallback", [(t("ui.yes", ctx.lang), "yes"), (t("ui.no", ctx.lang), "no")],
                   lambda v: _builtin(ctx, duration) if v == "yes" else failure, "confirm")


def _go(ctx: Ctx, app: str, duration: int | None) -> Result:
    if app == "builtin":
        return _builtin(ctx, duration)
    if app == "gamebar":
        import pyautogui
        pyautogui.hotkey("win", "alt", "r")
        _mark(ctx.engine, "gamebar", duration, ctx.lang)
        return ok("r.rec_gamebar")
    try:
        cli = _connect(ctx)
        scenes = [s["sceneName"] for s in cli.request("GetSceneList").get("scenes", [])]
    except obs.OBSError as exc:
        return _fallback_ask(ctx, duration, fail("r.rec_obs_missing") if "missing" in str(exc) else fail("r.rec_obs_unreachable"))
    ranked = rank_scenes(scenes)
    if len(ranked) == 1 or (ranked and normalize(ranked[0]) == normalize("screen recording")):
        return _begin(ctx, cli, ranked[0], duration)
    cli.close()
    options = ranked or scenes
    if not options:
        return fail("r.rec_obs_unreachable")

    def chosen(scene: str) -> Result:
        try:
            return _begin(ctx, _connect(ctx, launch=False), scene, duration)
        except obs.OBSError:
            return fail("r.rec_obs_unreachable")
    return ctx.ask("q.obs_scene", [(s, s) for s in options], chosen, "scene")


@skill("record.start")
def record_start(ctx: Ctx, duration: int | None = None, **_):
    if ctx.engine.context.get("recording"):
        return fail("r.rec_already")
    choices = detect_recorders()
    if not choices:
        return fail("r.rec_obs_missing")
    pref = ctx.settings["recorder_app"]
    if pref and any(v == pref for _, v in choices):
        return _go(ctx, pref, duration)
    return ctx.ask("q.recorder", choices, lambda app: _go(ctx, app, duration), "choice")


def stop_recording(ctx: Ctx) -> Result:
    rec = ctx.engine.context.get("recording")
    if not rec:
        return fail("r.rec_not_running")
    if rec.get("timer"):
        rec["timer"].cancel()
    path = ""
    if rec["app"] == "builtin":
        r = ctx.engine.context.pop("screenrec", None)
        p = r.stop() if r else None
        path = str(p) if p else ""
    elif rec["app"] == "obs":
        try:
            cli = _connect(ctx, launch=False)
            path = cli.request("StopRecord").get("outputPath", "")
            cli.close()
        except obs.OBSError:
            return fail("r.rec_obs_unreachable")
    else:
        import pyautogui
        pyautogui.hotkey("win", "alt", "r")
    ctx.engine.context.pop("recording", None)
    ctx.engine.bus.emit("recording", active=False)
    if path:
        ctx.engine.bus.emit("file_ready", path=path)
        return ok("r.rec_stopped", spoken="r.rec_stopped_short", file=Path(path).name)
    return ok("r.rec_stopped_short")


@skill("record.stop")
def record_stop(ctx: Ctx, **_):
    return stop_recording(ctx)


def _stream(ctx: Ctx, action: str) -> Result:
    cli = None
    try:
        cli = _connect(ctx, launch=action == "start")
        active = bool(cli.request("GetStreamStatus").get("outputActive"))
        desired = action == "start"
        if action != "status" and active != desired:
            cli.request("StartStream" if desired else "StopStream")
            for _ in range(8):
                active = bool(cli.request("GetStreamStatus").get("outputActive"))
                if active == desired:
                    break
                time.sleep(0.25)
            if active != desired:
                ctx.bus.emit("streaming", active=active)
                return ok("r.stream_pending", answer=True)
        ctx.bus.emit("streaming", active=active)
        return ok("r.stream_started" if active else "r.stream_stopped", answer=True)
    except Exception as exc:
        return fail("r.stream_error", why=str(exc)[:180])
    finally:
        if cli is not None:
            cli.close()

@skill("stream.start")
def stream_start(ctx: Ctx, **_):
    return _stream(ctx, "start")

@skill("stream.stop")
def stream_stop(ctx: Ctx, **_):
    return _stream(ctx, "stop")

@skill("stream.status")
def stream_status(ctx: Ctx, **_):
    return _stream(ctx, "status")
