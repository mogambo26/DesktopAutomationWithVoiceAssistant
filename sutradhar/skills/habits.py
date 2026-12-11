"""Habit Memory skills: routines, learning switch, insights."""
from __future__ import annotations

from ..nlu.parser import Contract, _risk
from .base import Ctx, fail, ok, skill


@skill("routine.run")
def routine_run(ctx: Ctx, name: str, **_):
    r = ctx.engine.learn.find_routine(name)
    if not r:
        return fail("r.routine_missing", name=name)
    for step in r["steps"]:
        c = Contract(step["intent"], dict(step.get("slots", {})), 1.0, ctx.lang, name, _risk(step["intent"]), "routine")
        res = ctx.engine._run_step(c, ctx.lang)
        if not res.ok or ctx.abort.is_set():
            return res
        ctx.sleep(0.8)                                   # let each app start before the next
    return ok("r.routine_done")


@skill("routine.list")
def routine_list(ctx: Ctx, **_):
    rs = ctx.engine.learn.routines.data
    return ok("r.routine_list", answer=True, names=", ".join(r["name"] for r in rs)) if rs else ok("r.routine_none", answer=True)


@skill("learn.set")
def learn_set(ctx: Ctx, state: str, **_):
    ctx.settings["learn_enabled"] = state == "on"
    ctx.bus.emit("settings_changed")
    return ok("r.learn_on" if state == "on" else "r.learn_off", answer=True)


@skill("learn.forget")
def learn_forget(ctx: Ctx, **_):
    ctx.engine.learn.forget_all()
    return ok("r.learn_forgotten")


@skill("learn.insights")
def learn_insights(ctx: Ctx, **_):
    ctx.bus.emit("show_page", page="insights")
    return ok("r.learn_insights")
