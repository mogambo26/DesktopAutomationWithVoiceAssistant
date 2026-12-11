"""Voice character and earcons, generated with plain numpy (no assets, no extra licences).

"holo"  : a barely-there room (two early reflections), a slow chorus and a touch of air, so speech sounds
          *produced* rather than read.  It never pitch-shifts, so Marathi and Hindi stay intelligible.
"warm"  : gentle low-shelf lift and soft compression.
"""
from __future__ import annotations

import numpy as np

STYLES = ("natural", "holo", "warm")


def _delay(x: np.ndarray, samples: int, gain: float) -> np.ndarray:
    out = np.zeros_like(x)
    if samples < len(x):
        out[samples:] = x[:-samples] * gain
    return out


def _one_pole_lp(x: np.ndarray, alpha: float) -> np.ndarray:
    """Exponential smoothing as a truncated convolution (vectorised; no python loop)."""
    k = max(8, int(np.log(1e-3) / np.log(1 - alpha)))
    h = alpha * (1 - alpha) ** np.arange(k, dtype=np.float32)
    return np.convolve(x, h.astype(np.float32))[: len(x)].astype(np.float32)


def _chorus(x: np.ndarray, sr: int, depth_ms=1.8, rate_hz=0.7, base_ms=14.0, mix=0.22) -> np.ndarray:
    n = np.arange(len(x))
    delay = (base_ms + depth_ms * np.sin(2 * np.pi * rate_hz * n / sr)) * sr / 1000.0
    idx = np.clip(n - delay, 0, len(x) - 1)
    lo = np.floor(idx).astype(int)
    hi = np.minimum(lo + 1, len(x) - 1)
    frac = idx - lo
    wet = x[lo] * (1 - frac) + x[hi] * frac
    return x * (1 - mix * 0.5) + wet * mix


def _soft_limit(x: np.ndarray, ceiling=0.92) -> np.ndarray:
    return np.tanh(x / ceiling) * ceiling


def apply_style(x: np.ndarray, sr: int, style: str) -> np.ndarray:
    """x: float32 mono in [-1, 1]. Returns float32 of the same length + short tail."""
    x = x.astype(np.float32)
    if style not in ("holo", "warm") or len(x) == 0:
        return x
    tail = int(sr * 0.18)
    x = np.concatenate([x, np.zeros(tail, np.float32)])
    if style == "holo":
        wet = x + _delay(x, int(sr * 0.045), 0.20) + _delay(x, int(sr * 0.093), 0.10)
        wet = _chorus(wet, sr)
        air = x - _one_pole_lp(x, 0.30)            # high-passed copy -> brightness
        wet = wet + 0.16 * air
        return _soft_limit(wet * 0.9).astype(np.float32)
    low = _one_pole_lp(x, 0.03)                    # warm
    return _soft_limit((x + 0.35 * low) * 0.85).astype(np.float32)


def chime(kind: str = "ready", sr: int = 24000) -> np.ndarray:
    """Soft rising 'ready' chime, falling 'done' chime, low 'error' blip."""
    spec = {"ready": [(660, 0.07), (990, 0.10)], "done": [(880, 0.06), (660, 0.10)], "error": [(220, 0.14)]}[kind]
    parts = []
    for f, d in spec:
        t = np.linspace(0, d, int(sr * d), endpoint=False)
        env = np.minimum(1, t / 0.008) * np.exp(-t * 14)
        parts.append((np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * env)
    y = np.concatenate(parts) * 0.22
    return y.astype(np.float32)
