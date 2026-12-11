"""Meaning without exact words: "it's too loud" -> volume down.  A small hand-made concept table (en/hi/mr/Hinglish).

This is the *analysis* step for unknown commands: it proposes an intent with modest confidence, so the engine
always asks "did you mean ...?" first, and remembers your answer for next time.
"""
from __future__ import annotations

import re

from ..i18n.normalize import normalize

# intent -> list of phrases/keywords (any language). A hit needs a whole-word/phrase match.
CONCEPTS: dict[str, list[str]] = {
    "volume.down": ["too loud", "so loud", "very loud", "noisy", "too noisy", "turn it down", "hurts my ears", "शोर", "बहुत शोर", "आवाज ज्यादा है",
                    "आवाज बहुत तेज", "कान फट", "गोंगाट", "आवाज जास्त आहे", "खूप आवाज", "कान दुखत", "bahut shor", "awaz zyada"],
    "volume.up": ["can't hear", "cannot hear", "too quiet", "too low", "very low volume", "not audible", "आवाज नहीं आ रही", "सुनाई नहीं दे रहा",
                  "आवाज बहुत कम", "ऐकू येत नाही", "आवाज कमी आहे", "आवाज येत नाही", "awaz nahi aa rahi"],
    "brightness.up": ["too dark", "can't see the screen", "screen is dark", "dim", "स्क्रीन अंधेरी", "अंधेरा", "दिख नहीं रहा", "अंधार", "दिसत नाही", "स्क्रीन गडद"],
    "brightness.down": ["too bright", "hurts my eyes", "eyes hurt", "screen is too bright", "आँखें दुख", "आंखें चुभ", "बहुत तेज रोशनी", "डोळे दुखत", "खूप उजेड"],
    "volume.mute": ["be quiet", "shut up", "silence please", "quiet please", "चुप", "शांत", "गप्प", "shant"],
    "system.lock": ["i'm leaving", "stepping away", "going away", "brb", "be right back", "मैं जा रहा हूँ", "थोड़ी देर में आता हूँ", "मी जातोय", "मी येतो"],
    "media.play_pause": ["stop the song", "hold on the music", "pause it", "गाना रोक", "गाणे थांब"],
    "system.battery": ["how long will it last", "is it charged", "low on power", "बैटरी कैसी", "चार्ज कितना", "चार्ज किती"],
    "window.show_desktop": ["clear the screen", "hide everything", "boss is coming", "सब छुपा दो", "सगळे लपव"],
}


def infer(text: str) -> tuple[str, float] | None:
    n = " " + normalize(text) + " "
    best: tuple[str, int] | None = None
    for intent, keys in CONCEPTS.items():
        for k in keys:
            kn = normalize(k)
            if re.search(r"(?<!\S)" + re.escape(kn) + r"(?!\S)", n.strip() and n):
                score = len(kn)
                if best is None or score > best[1]:
                    best = (intent, score)
    return (best[0], 0.66) if best else None
