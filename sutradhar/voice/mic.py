"""A *warm* microphone.

Opening an audio device costs 150-600 ms on Windows, which is why "mic on" used to feel slow.  MicHub keeps
one input stream alive for a configurable time after the last use (and permanently in wake-word mode) and
keeps a rolling 0.5 s pre-roll, so listening starts instantly *and* the first syllable is never clipped.
The OS microphone indicator is lit only while the stream is open; set warm seconds to 0 to disable warming.
"""
from __future__ import annotations

import collections
import queue
import threading
import time

import numpy as np

RATE = 16000
BLOCK = 512                      # 32 ms
PREROLL_BLOCKS = 14              # ~0.45 s


class MicHub:
    def __init__(self, warm_seconds: float = 20.0):
        self.warm_seconds = warm_seconds
        self.keep_open = False                     # wake-word mode
        self._stream = None
        self._lock = threading.RLock()
        self._subs: list[queue.Queue] = []
        self._preroll: collections.deque = collections.deque(maxlen=PREROLL_BLOCKS)
        self._last_use = 0.0
        self._janitor: threading.Thread | None = None
        self.noise = None                          # room-noise estimate, kept between utterances
        self.on_level = None

    # -- stream management
    def open(self):
        with self._lock:
            self._last_use = time.monotonic()
            if self._stream is not None:
                return
            import sounddevice as sd
            self._stream = sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK,
                                          callback=self._callback)
            try:
                self._stream.start()
            except Exception:
                self._stream.close()
                self._stream = None
                raise
            if self._janitor is None or not self._janitor.is_alive():
                self._janitor = threading.Thread(target=self._watch, daemon=True, name="Sutradhar-MicWarm")
                self._janitor.start()

    def close(self):
        with self._lock:
            s, self._stream = self._stream, None
            self._preroll.clear()
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:
                pass

    def _watch(self):
        while True:
            time.sleep(1.0)
            with self._lock:
                if self._stream is None:
                    return
                idle = time.monotonic() - self._last_use
                busy = bool(self._subs)
            if not self.keep_open and not busy and idle > self.warm_seconds:
                self.close()
                return

    def _callback(self, indata, frames, time_info, status):
        block = indata[:, 0].copy()
        self._preroll.append(block)
        for q in list(self._subs):
            try:
                q.put_nowait(block)
            except queue.Full:
                pass

    # -- consumers
    def subscribe(self, with_preroll: bool = True) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=400)
        with self._lock:
            if with_preroll:
                for b in list(self._preroll):
                    q.put_nowait(b)
            self._subs.append(q)
        return q

    def unsubscribe(self, q: queue.Queue):
        with self._lock:
            if q in self._subs:
                self._subs.remove(q)
            self._last_use = time.monotonic()


HUB = MicHub()
