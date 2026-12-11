"""Skill registry. A skill is a function ``fn(ctx, **slots) -> Result`` bound to a canonical intent."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Callable

from ..i18n.strings import t


@dataclass
class Result:
    ok: bool = True
    key: str = "r.done"
    args: dict = field(default_factory=dict)
    text: str = ""                     # pre-rendered text (plugins) overrides key
    data: dict = field(default_factory=dict)
    spoken_key: str = ""               # shorter sentence to SPEAK (e.g. never read a file path aloud)
    answer: bool = False               # True = information the user asked for (always spoken); False = mere acknowledgement
    asking: bool = False               # the skill asked a follow-up question and is waiting for the user

    def render(self, lang: str) -> str:
        return self.text if self.text else t(self.key, lang, **self.args)

    def render_spoken(self, lang: str) -> str:
        return t(self.spoken_key, lang, **self.args) if self.spoken_key else self.render(lang)


def ok(key: str = "r.done", *, spoken: str = "", answer: bool = False, **args) -> Result:
    return Result(True, key, args, spoken_key=spoken, answer=answer)


def fail(key: str = "r.fail", **args) -> Result:
    return Result(False, key, args)


def say(text: str, ok: bool = True, **data) -> Result:
    """Plain-text result for plugins that don't need translations."""
    return Result(ok, text=text, data=data, answer=True)


@dataclass
class SkillSpec:
    intent: str
    fn: Callable
    online: bool = False               # needs internet -> engine answers "I'm offline" instead of failing oddly


REGISTRY: dict[str, SkillSpec] = {}


def skill(intent: str, online: bool = False):
    def deco(fn):
        REGISTRY[intent] = SkillSpec(intent, fn, online)
        return fn
    return deco


class Ctx:
    """What a skill can touch. Built by the engine for every step."""
    def __init__(self, engine, lang: str, abort: threading.Event, *, input_target=None, input_cursor=None):
        self.engine = engine
        self.store = engine.store
        self.settings = engine.store.settings
        self.bus = engine.bus
        self.lang = lang
        self.abort = abort
        self.input_target = input_target
        self.input_cursor = input_cursor

    @property
    def last_app(self):
        return self.engine.context.get("last_app")

    def set_last_app(self, key: str | None):
        self.engine.context["last_app"] = key
        mem = getattr(self.engine, "memory", None)
        if mem and key:
            mem.set_context(last_app=key)

    @property
    def online(self) -> bool:
        return self.engine.is_online()

    def ask(self, prompt_key: str, choices=None, handler=None, kind: str = "choice", browse: str | None = None,
            free_text: bool = False, **args) -> "Result":
        """Ask the user a follow-up (spoken + buttons). ``choices`` = [(label, value)]. The user can answer by
        voice, typing or clicking; ``handler(value) -> Result`` then continues the task."""
        return self.engine.ask(prompt_key, choices or [], handler, kind, browse, free_text, self.lang, **args)

    def sleep(self, seconds: float) -> bool:
        """Abort-aware sleep. Returns False if the user said stop."""
        return not self.abort.wait(seconds)
