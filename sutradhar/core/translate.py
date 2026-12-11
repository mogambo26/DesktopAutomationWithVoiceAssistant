"""Translate text blocks seen on screen (or any text) without touching the system language.

Engines, tried in this order (``translate_engine`` setting = auto):
  online  : Google's public web endpoint (free, no key, unofficial)
  offline : Argos Translate (open source) if the language pair's model is installed
  ai      : your local Ollama model (works offline; slower, quality depends on the model)
Results are cached, so scrolling through a page you've already seen costs nothing.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from ..i18n.normalize import detect_language

from . import llm

LANG_NAME = {"en": "English", "hi": "Hindi", "mr": "Marathi"}


def script_lang(text: str) -> str:
    """Rough source language from the script (OCR output is mostly Latin or Devanagari)."""
    dev = len(re.findall(r"[\u0900-\u097f]", text))
    lat = len(re.findall(r"[A-Za-z]", text))
    return detect_language(text) if dev > lat else "en"


class Translator:
    def __init__(self, settings, is_online):
        self.settings, self.is_online = settings, is_online
        self.cache: OrderedDict[tuple, tuple[str, str]] = OrderedDict()
        self._cache_lock = Lock()
        self.last_engine = ""

    # ------------------------------------------------------------------ engines
    def _google(self, text: str, target: str) -> str | None:
        url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=%s&dt=t&q=%s"
               % (target, urllib.parse.quote(text)))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Sutradhar"})
            with urllib.request.urlopen(req, timeout=6) as r:
                data = json.loads(r.read().decode("utf-8"))
            out = "".join(seg[0] for seg in data[0] if seg and seg[0])
            return out.strip() or None
        except Exception:
            return None

    def _argos(self, text: str, source: str, target: str) -> str | None:
        try:
            import argostranslate.translate as at
            langs = {l.code: l for l in at.get_installed_languages()}
            if source in langs and target in langs:
                tr = langs[source].get_translation(langs[target])
                if tr:
                    return tr.translate(text)
        except Exception:
            pass
        return None

    def _ollama(self, text: str, target: str) -> str | None:
        s = self.settings
        if not (s["ollama_enabled"] and llm.available(s["ollama_url"])):
            return None
        try:
            out = llm.generate(s["ollama_url"], s["ollama_model"], text,
                               f"Translate the user's text into {LANG_NAME[target]}. Output only the translation, nothing else.", timeout=40)
            return out.strip() or None
        except Exception:
            return None

    def available(self) -> bool:
        return bool((self.settings["translate_engine"] != "offline" and self.is_online()) or self._argos_ready() or (self.settings["ollama_enabled"] and llm.available(self.settings["ollama_url"])))

    def _argos_ready(self) -> bool:
        try:
            import argostranslate.translate as at
            return len(at.get_installed_languages()) > 1
        except Exception:
            return False

    # ------------------------------------------------------------------ public
    def one(self, text: str, target: str) -> str | None:
        key = (text, target)
        with self._cache_lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                cached, self.last_engine = self.cache[key]
                return cached
        source = script_lang(text)
        if source == target:
            return None
        mode = self.settings["translate_engine"]
        order = {"online": ["google", "argos", "ai"], "offline": ["argos", "ai"], "auto": ["google", "argos", "ai"]}[mode]
        out = None
        for eng in order:
            if eng == "google" and self.is_online():
                out = self._google(text, target)
            elif eng == "argos":
                out = self._argos(text, source, target)
            elif eng == "ai":
                out = self._ollama(text, target)
            if out:
                with self._cache_lock:
                    self.last_engine = eng
                    self.cache[key] = out, eng
                    if len(self.cache) > 800:
                        self.cache.popitem(last=False)
                break
        return out

    def many(self, texts: list[str], target: str) -> list[str | None]:
        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(lambda t: self.one(t, target), texts))
