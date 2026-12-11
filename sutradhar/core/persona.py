"""Sutradhar's voice: friendly, varied, human.  Pure rules (works offline); an optional local LLM adds free chat.

Principles: never repeat the same acknowledgement twice in a row, greet by time of day and name, apologise
properly when something fails, keep answers short enough to listen to.
"""
from __future__ import annotations

import datetime as dt
import random

LEADS = {
    "en": ["Sure.", "On it.", "Okay.", "Got it.", "Right away.", "Alright.", "You got it.", "Absolutely.", "Happy to help.", "All set."],
    "hi": ["ज़रूर।", "बिल्कुल।", "ठीक है।", "अभी करता हूँ।", "जी।", "हो जाएगा।", "समझ गया।"],
    "mr": ["नक्की.", "ठीक आहे.", "लगेच करतो.", "हो, नक्कीच.", "समजले.", "करतो."],
}
SORRY = {
    "en": ["Sorry, ", "Hmm, ", "Oops — "],
    "hi": ["माफ़ कीजिए, ", "अरे, ", "हम्म, "],
    "mr": ["माफ करा, ", "अरे, ", "हम्म, "],
}
GREET = {
    "en": {"morning": "Good morning", "afternoon": "Good afternoon", "evening": "Good evening", "night": "Hello"},
    "hi": {"morning": "सुप्रभात", "afternoon": "नमस्कार", "evening": "शुभ संध्या", "night": "नमस्ते"},
    "mr": {"morning": "शुभ प्रभात", "afternoon": "नमस्कार", "evening": "शुभ संध्या", "night": "नमस्कार"},
}
HELP_TAIL = {"en": "What can I do for you?", "hi": "मैं आपकी क्या मदद करूँ?", "mr": "मी तुमची काय मदत करू?"}


def part_of_day(now: dt.datetime | None = None) -> str:
    h = (now or dt.datetime.now()).hour
    return "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 17 else "evening" if 17 <= h < 22 else "night"


class Persona:
    def __init__(self, settings):
        self.settings = settings
        self._last: dict[str, str] = {}

    def _pick(self, pool: list[str], key: str) -> str:
        choices = [x for x in pool if x != self._last.get(key)] or pool
        pick = random.choice(choices)
        self._last[key] = pick
        return pick

    @property
    def name(self) -> str:
        return (self.settings["user_name"] or "").strip()

    def greeting(self, lang: str, now: dt.datetime | None = None) -> str:
        lang = lang if lang in GREET else "en"
        g = GREET[lang][part_of_day(now)]
        who = f", {self.name}" if self.name else ""
        return f"{g}{who}! {HELP_TAIL[lang]}"

    def speak_ack(self, text: str, lang: str, ok: bool, answer: bool) -> str:
        """Wrap a plain result for *speech*.  The on-screen text is never changed."""
        if not text or self.settings["persona_style"] == "concise":
            return text
        lang = lang if lang in LEADS else "en"
        if not ok:
            return self._pick(SORRY[lang], "sorry") + text[0].lower() + text[1:] if lang == "en" else self._pick(SORRY[lang], "sorry") + text
        if answer or "?" in text:
            return text
        if random.random() < 0.55:
            return f"{self._pick(LEADS[lang], 'lead')} {text}"
        return text
