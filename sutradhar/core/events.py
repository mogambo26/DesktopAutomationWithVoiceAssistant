"""Tiny thread-safe event bus. The engine knows nothing about Qt; the UI subscribes."""
from __future__ import annotations

import threading
from collections import defaultdict
from typing import Callable


class EventBus:
    def __init__(self):
        self._subs: dict[str, list[Callable]] = defaultdict(list)
        self._wild: list[Callable] = []
        self._lock = threading.Lock()

    def on(self, event: str, fn: Callable) -> None:
        """``on("*", fn)`` receives ``fn(event_name, data_dict)``; others receive ``fn(**data)``."""
        with self._lock:
            (self._wild if event == "*" else self._subs[event]).append(fn)

    def emit(self, event: str, **data) -> None:
        with self._lock:
            subs, wild = list(self._subs.get(event, ())), list(self._wild)
        for fn in subs:
            try:
                fn(**data)
            except Exception:       # a broken listener must never break the engine
                import logging
                logging.getLogger("sutradhar.events").exception("listener for %s failed", event)
        for fn in wild:
            try:
                fn(event, data)
            except Exception:
                import logging
                logging.getLogger("sutradhar.events").exception("wildcard listener failed")
