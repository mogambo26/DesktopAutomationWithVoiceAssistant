"""Deterministic command dispatch with an approval and cancellation boundary."""
from __future__ import annotations

import math
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.i18n import strings
from app.i18n.normalize import detect_language
from app.nlu import parser
from app.nlu.intents import CATALOG
from .model import Action, Execution, Origin, Outcome, Risk, Slot, Spec
from .storage import Storage

WAKE_VARIANTS = ['hey sutradhar', 'hey sootradhar', 'हे सूत्रधार', 'हे सुतरधार']


class Registry:
    def __init__(self):
        self.actions = {name: Spec(name, Risk(risk), {}) for name, (risk, _) in CATALOG.items()}

    def register(self, spec: Spec) -> None:
        old = self.actions.get(spec.intent)
        if old and (old.handler is not None or list(Risk).index(spec.risk) < list(Risk).index(old.risk)):
            raise ValueError('duplicate handler or risk downgrade')
        self.actions[spec.intent] = spec

    def validate(self, action: Action, origin: Origin) -> Spec:
        spec = self.actions.get(action.intent)
        if not spec or not spec.handler:
            raise ValueError('unavailable')
        if origin not in spec.origins or (origin != Origin.TEXT and spec.risk == Risk.HIGH and origin not in (Origin.VOICE, Origin.WAKE)):
            raise ValueError('denied')
        if set(action.slots) - spec.slots.keys() or any(rule.required and key not in action.slots for key, rule in spec.slots.items()):
            raise ValueError('invalid')
        for key, value in action.slots.items():
            rule = spec.slots[key]
            if type(value) is not rule.kind or (isinstance(value, str) and (not value.strip() or len(value) > 4000)):
                raise ValueError('invalid')
            if type(value) in (int, float) and ((type(value) is float and not math.isfinite(value)) or
                (rule.minimum is not None and value < rule.minimum) or (rule.maximum is not None and value > rule.maximum)):
                raise ValueError('invalid')
        return spec


@dataclass(frozen=True)
class Pending:
    token: str
    actions: tuple[Action, ...]
    origin: Origin
    language: str
    deadline: float
    cancelled: threading.Event


class Engine:
    def __init__(self, storage: Storage, registry: Registry, *, emit: Callable = lambda *_a, **_k: None,
                 providers: tuple = (), local_provider=None, delay: float = 1.0):
        self.storage, self.registry, self.emit = storage, registry, emit
        self.providers, self.local_provider = providers, local_provider
        self.delay = max(0.0, min(delay, 10.0))
        self._state = threading.RLock()
        self._run = threading.Lock()
        self._generation = threading.Event()
        self._pending: Pending | None = None
        self._last: tuple[Action, ...] = ()

    def stop(self) -> Outcome:
        with self._state:
            self._generation.set()
            self._pending = None
            self._generation = threading.Event()
        return Outcome('cancelled')

    def submit(self, text: str, origin: Origin = Origin.TEXT, *, dry_run: bool = False) -> Outcome:
        if not text.strip() or len(text) > 4000:
            return Outcome('invalid')
        with self._state:
            generation = self._generation
        contracts = parser.parse_compound(text, wake_words=WAKE_VARIANTS)
        if len(contracts) == 1 and contracts[0].intent == 'assistant.stop':
            return self.stop()
        language = detect_language(text)
        if len(contracts) == 1 and contracts[0].intent == 'assistant.repeat':
            with self._state:
                plan = self._last
        else:
            plan = tuple(Action(c.intent, c.slots, c.confidence) for c in contracts)
        if not plan and not dry_run:
            catalog = {n: list(s.slots) for n,s in self.registry.actions.items() if s.handler and Origin.AI in s.origins and s.risk == Risk.LOW}
            cloud = self.storage.enabled('cloud_ai') and not self.storage.enabled('force_offline')
            providers = [(p, True) for p in self.providers] if cloud else []
            if self.local_provider is not None:
                providers.append((self.local_provider, False))
            if origin not in (Origin.TEXT, Origin.VOICE, Origin.WAKE):
                providers.clear()
            for provider, remote in providers:
                if generation.is_set():
                    return Outcome('cancelled')
                proposed = (provider.propose(text, catalog, self.storage.cloud_context())
                            if remote else provider.propose(text, catalog))
                try:
                    if not isinstance(proposed, list) or not 1 <= len(proposed) <= 6:
                        continue
                    candidate = tuple(Action(s['intent'], s['slots']) for s in proposed)
                    if all(a.intent in catalog and self.registry.validate(a, Origin.AI) for a in candidate):
                        plan, origin = candidate, Origin.AI
                        break
                except (KeyError, ValueError, TypeError):
                    continue
        if not plan:
            return Outcome('unknown')
        return self.dispatch(plan, origin, language, dry_run=dry_run, _generation=generation)

    def dispatch(self, actions: tuple[Action, ...], origin: Origin, language: str, *, dry_run: bool = False,
                 _generation: threading.Event | None = None) -> Outcome:
        if not 1 <= len(actions) <= 12:
            return Outcome('invalid')
        with self._state:
            generation = _generation if _generation is not None else self._generation
        if generation.is_set():
            return Outcome('cancelled')
        try:
            specs = [self.registry.validate(a, origin) for a in actions]
        except ValueError as exc:
            return Outcome(str(exc))
        self.emit('contract', echoes=[{lang: strings.echo(a.intent, dict(a.slots), lang) for lang in ('en','hi','mr')} for a in actions])
        if dry_run or any(s.preview_only for s in specs):
            return Outcome('preview')
        if origin in (Origin.AI, Origin.WAKE, Origin.MACRO, Origin.SCHEDULE) or any(s.risk == Risk.HIGH or a.confidence < .72 for a,s in zip(actions,specs)):
            with self._state:
                if generation.is_set():
                    return Outcome('cancelled')
                pending = Pending(secrets.token_urlsafe(24), tuple(actions), origin, language, time.monotonic()+30, generation)
                self._pending = pending
            return Outcome('confirmation', token=pending.token)
        return self._execute(actions, origin, language, generation)

    def confirm(self, token: str, *, trusted_local: bool = False) -> Outcome:
        if not trusted_local:
            return Outcome('denied')
        with self._state:
            p = self._pending
            if not p or not secrets.compare_digest(token, p.token) or p.deadline < time.monotonic():
                return Outcome('expired')
            self._pending = None
        return self._execute(p.actions, p.origin, p.language, p.cancelled)

    def _execute(self, actions, origin, language, generation) -> Outcome:
        if not self._run.acquire(blocking=False):
            return Outcome('busy')
        try:
            if generation.is_set():
                return Outcome('cancelled')
            for action in actions:
                spec = self.registry.validate(action, origin)
                if spec.risk == Risk.MEDIUM and origin in (Origin.API, Origin.WAKE, Origin.VOICE):
                    self.emit('countdown', seconds=self.delay)
                    if generation.wait(self.delay):
                        return Outcome('cancelled')
                if generation.is_set():
                    return Outcome('cancelled')
                result = spec.handler(Execution(language, origin, generation), action.slots)
                if result.status != 'done':
                    return result
            with self._state:
                if not generation.is_set():
                    self._last = tuple(actions)
            return result
        except Exception:
            return Outcome('error')
        finally:
            self._run.release()
