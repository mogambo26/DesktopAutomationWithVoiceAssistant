"""One similarity measure for names (apps, games, folders) that works across scripts."""
from __future__ import annotations

from rapidfuzz import fuzz

from .normalize import normalize, skeleton


def similarity(query: str, name: str) -> float:
    q, n = normalize(query), normalize(name)
    qs, ns = skeleton(query), skeleton(name)
    s = float(fuzz.WRatio(q, n))
    if len(qs) >= 3:
        s = max(s, float(fuzz.ratio(qs, ns)))
    if len(qs) >= 4 and len(ns) >= len(qs):
        s = max(s, fuzz.partial_ratio(qs, ns) * 0.95)       # 'माइनक्राफ्ट' inside 'Minecraft Launcher'
    if q and q in n:
        s = max(s, 92.0)
    return s
