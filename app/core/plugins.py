"""Trusted plugin loading and compatibility for the two bundled actions."""
from __future__ import annotations

import runpy
import time
from pathlib import Path
from types import SimpleNamespace

from app.i18n import strings
from app.nlu import parser
from sutradhar.plugin_api import _loading
from .model import Outcome, Risk, Slot, Spec


def load_example(path: Path, registry, storage, mute=None) -> None:
    """Load the shipped example; delegate its desktop side effect to an injected port."""
    language, handlers = {}, {}
    token = _loading.set((language, handlers))
    try:
        runpy.run_path(str(path))
    finally:
        _loading.reset(token)
    for name in ('fun.joke','focus.start'):
        text, risk, echo = language[name]
        if name not in parser.example_phrases('en'):
            parser.register_phrases(name, text)
            parser.set_risk(name, risk)
            strings.S[f'echo.{name}'] = echo
        if name == 'fun.joke':
            joke = handlers[name][0]
            registry.register(Spec(name, Risk.LOW, {}, lambda ctx,_: Outcome('done', joke(SimpleNamespace(lang=ctx.language)).render(ctx.language))))
    if mute is not None:
        def focus(ctx, slots):
            if ctx.cancelled.is_set():
                return Outcome('cancelled')
            if not mute():
                return Outcome('error')
            storage.schedule(time.time() + slots['duration'], {'en':'Focus time is over','hi':'फोकस समय खत्म हुआ','mr':'फोकसची वेळ संपली'}[ctx.language])
            return Outcome('done')
        registry.register(Spec('focus.start', Risk.MEDIUM, {'duration':Slot(int,minimum=1,maximum=86400)}, focus))
    else:
        registry.register(Spec('focus.start', Risk.MEDIUM, {'duration':Slot(int,minimum=1,maximum=86400)}))
