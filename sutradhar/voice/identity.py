"""Opt-in local speaker matching; not a substitute for confirmation."""
from pathlib import Path
from threading import RLock

import numpy as np


class SpeakerIdentity:
    def __init__(self, path: Path, encoder=None):
        self.path = path
        self._encoder = encoder
        self._lock = RLock()

    def _embed(self, audio):
        if self._encoder is None:
            from resemblyzer import VoiceEncoder, preprocess_wav
            model = VoiceEncoder(device='cpu', verbose=False)
            self._encoder = lambda sample: model.embed_utterance(preprocess_wav(sample, source_sr=16000))
        vector = np.asarray(self._encoder(np.asarray(audio, dtype=np.float32) / 32768.0), dtype=np.float32)
        length = np.linalg.norm(vector)
        if vector.ndim != 1 or not 8 <= vector.size <= 1024 or not np.isfinite(length) or length < 1e-6:
            raise ValueError('No usable speaker embedding')
        return vector / length

    def enroll(self, samples):
        if len(samples) != 3 or any(len(s) < 16000 for s in samples):
            raise ValueError('Record three samples of at least one second each')
        with self._lock:
            vectors = np.stack([self._embed(s) for s in samples])
            if min(float(vectors[i] @ vectors[j]) for i in range(3) for j in range(i)) < .65:
                raise ValueError('Enrollment samples do not match closely enough')
            vector = vectors.mean(0)
            temp = self.path.with_suffix('.tmp')
            with temp.open('wb') as handle:
                np.save(handle, vector / np.linalg.norm(vector), allow_pickle=False)
            temp.replace(self.path)

    def accepts(self, audio, threshold=.78):
        if len(audio) < 12000:
            return False
        with self._lock:
            try:
                if self.path.stat().st_size > 8192:
                    return False
                saved = np.load(self.path, allow_pickle=False)
                current = self._embed(audio)
                return saved.shape == current.shape and float(saved @ current) >= threshold
            except (OSError, ImportError, ValueError, RuntimeError, TypeError):
                return False

    def delete(self):
        with self._lock:
            self.path.unlink(missing_ok=True)
