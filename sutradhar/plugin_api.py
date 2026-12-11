"""Compatibility API for explicitly trusted in-process legacy plugins."""
from contextvars import ContextVar

from app.core.model import Outcome

_loading: ContextVar[tuple | None] = ContextVar('plugin_registration', default=None)


def _batch():
    batch = _loading.get()
    if batch is None:
        raise RuntimeError('Plugins must be loaded via the trusted registration adapter')
    return batch


def phrases(intent, text, risk='low', echo=None):
    if _loading.get() is not None:
        _batch()[0][intent] = (text, risk, echo)
        return
    from .nlu import parser
    from .i18n import strings
    if intent not in parser.example_phrases('en'):
        parser.register_phrases(intent, text)
        parser.set_risk(intent, risk)
        if echo:
            strings.S[f'echo.{intent}'] = dict(echo)


def skill(intent, online=False):
    if _loading.get() is None:
        from .skills.base import skill as register
        return register(intent, online=online)
    def record(fn):
        _batch()[1][intent] = (fn, online)
        return fn
    return record


def say(text, ok=True, **_):
    from .skills.base import say as legacy_say
    return legacy_say(text, ok=ok, **_)


def ok(key='r.done', **args):
    from .skills.base import ok as legacy_ok
    return legacy_ok(key, **args)
