"""Speaker-independent, local Hey Jarvis detection."""
from __future__ import annotations

import queue
import time
from importlib.util import find_spec

import numpy as np


FRAME = 1280
THRESHOLD = 0.55


def available() -> bool:
    return find_spec("openwakeword") is not None


def load():
    from openwakeword import MODELS
    from openwakeword.model import Model

    path = MODELS["hey_jarvis"]["model_path"].replace(".tflite", ".onnx")
    return Model(wakeword_models=[path], inference_framework="onnx")


def wait_for_keyword(model, hub, *, cancelled, on_ready):
    """Consume live 16 kHz audio in 80 ms frames, leaving command capture to Sutradhar."""
    model.reset()
    frame = np.empty(0, dtype=np.int16)
    consecutive = 0
    hub.open()
    subscriber = hub.subscribe(with_preroll=False)
    try:
        on_ready()
        last_audio = time.monotonic()
        while not cancelled():
            try:
                block = subscriber.get(timeout=0.2)
            except queue.Empty:
                if time.monotonic() - last_audio > 3:
                    raise OSError("The microphone produced no audio")
                continue
            last_audio = time.monotonic()
            frame = np.concatenate((frame, block))
            while len(frame) >= FRAME and not cancelled():
                current, frame = frame[:FRAME], frame[FRAME:]
                score = next(iter(model.predict(current).values()), 0)
                consecutive = consecutive + 1 if score >= THRESHOLD else 0
                if score >= 0.8 or consecutive >= 2:
                    return not cancelled()
        return False
    finally:
        hub.unsubscribe(subscriber)
