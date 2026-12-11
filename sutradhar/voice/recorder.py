"""Utterance capture on top of the warm microphone, with an adaptive voice-activity detector."""
from __future__ import annotations

import queue
import threading

import numpy as np

from .mic import BLOCK, HUB, RATE


class EndpointDetector:
    """Pure state machine (unit-testable): feed it block loudness, it says when speech ended."""

    def __init__(self, end_silence=0.65, no_speech_timeout=6.0, max_seconds=15.0, block_s=BLOCK / RATE, noise=None):
        self.end_silence, self.no_speech_timeout, self.max_seconds, self.dt = end_silence, no_speech_timeout, max_seconds, block_s
        self.noise = noise                             # known from a previous utterance -> no calibration delay
        self.t = self.silence = 0.0
        self.speech = 0
        self.started = False
        self._calib: list[float] = []

    @property
    def threshold(self) -> float:
        return max(220.0, (self.noise or 0) * 3.2)

    def feed(self, rms: float) -> str:
        """-> 'wait' | 'speech' | 'end' | 'timeout'"""
        self.t += self.dt
        if self.noise is None:                         # measure the room for ~130 ms
            self._calib.append(rms)
            if len(self._calib) >= 4:
                self.noise = float(np.median(self._calib))
            return "wait"
        if rms >= self.threshold:
            self.speech += 1
            self.silence = 0.0
            if self.speech >= 3:
                self.started = True
        elif self.started:
            self.silence += self.dt
            if self.silence >= self.end_silence:
                return "end"
        else:
            self.speech = max(0, self.speech - 1)
            if self.t >= self.no_speech_timeout:
                return "timeout"
        if self.t >= self.max_seconds:
            return "end" if self.started else "timeout"
        return "speech" if self.started else "wait"


class Recorder:
    def __init__(self, on_level=None, hub=HUB):
        self.on_level = on_level
        self.hub = hub
        self.stop_event = threading.Event()

    def stop(self):
        self.stop_event.set()

    def record(self, end_silence=0.65, no_speech_timeout=6.0, max_seconds=15.0, on_ready=None, with_preroll=True, cancelled=None) -> np.ndarray | None:
        """Block until one utterance is captured. Returns int16 mono @16 kHz, or None for silence.
        ``on_ready`` fires the moment the microphone is really live."""
        self.stop_event.clear()
        self.hub.open()
        q = self.hub.subscribe(with_preroll=with_preroll)
        if on_ready:
            on_ready()
        det = EndpointDetector(end_silence, no_speech_timeout, max_seconds, noise=self.hub.noise)
        chunks: list[np.ndarray] = []
        pre: list[np.ndarray] = []
        try:
            while not self.stop_event.is_set() and not (cancelled and cancelled()):
                try:
                    block = q.get(timeout=1.0)
                except queue.Empty:
                    break
                rms = float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))
                if self.on_level:
                    self.on_level(min(1.0, rms / 4000.0))
                state = det.feed(rms)
                if not det.started and det.noise is not None and state == "wait":
                    self.hub.noise = det.noise if self.hub.noise is None else 0.8 * self.hub.noise + 0.2 * min(rms, det.noise * 2)
                if det.started:
                    if pre:
                        chunks.extend(pre)
                        pre.clear()
                    chunks.append(block)
                else:
                    pre.append(block)
                    pre[:] = pre[-12:]
                if state in ("end", "timeout"):
                    break
        finally:
            self.hub.unsubscribe(q)
            if self.on_level:
                self.on_level(0.0)
        if self.stop_event.is_set() or (cancelled and cancelled()) or not det.started or not chunks:
            return None
        return np.concatenate(chunks)
