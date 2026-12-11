from __future__ import annotations

from ..core import macros
from .base import Ctx, fail, ok, skill


@skill("macro.record")
def m_record(ctx: Ctx, name: str, **_):
    rec = ctx.engine.recorder
    if rec.recording:
        return fail("r.fail", why="already recording")
    rec.start(name)
    return ok("r.macro_recording", name=name)


@skill("macro.stop")
def m_stop(ctx: Ctx, **_):
    rec = ctx.engine.recorder
    if not rec.recording and ctx.engine.context.get("recording"):      # "stop recording" while the screen is being recorded
        from .recording import stop_recording
        return stop_recording(ctx)
    if not rec.recording:
        return fail("r.macro_not_recording")
    name, n = rec.stop(ctx.store.macro_dir)
    return ok("r.macro_saved", name=name, n=n)


@skill("macro.run")
def m_run(ctx: Ctx, name: str, **_):
    actions = macros.load_macro(ctx.store.macro_dir, name)
    if actions is None:
        return fail("r.macro_missing", name=name)
    done = macros.replay(actions, ctx.abort)
    return ok() if done else fail("r.fail", why="Workflow cancelled, empty or unsupported; no completion claimed")


@skill("macro.list")
def m_list(ctx: Ctx, **_):
    names = macros.list_macros(ctx.store.macro_dir)
    return ok("r.macro_list", answer=True, names=", ".join(names)) if names else ok("r.macro_none", answer=True)
