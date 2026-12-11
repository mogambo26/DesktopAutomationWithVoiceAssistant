"""Speech-to-text with two interchangeable engines.

online  : Google Web Speech through SpeechRecognition (free, no key) -- needs internet.
offline : faster-whisper (MIT, runs on CPU) -- needs a one-time model download, then works with no internet.

Both return *hypotheses*: [(lang, text), ...]. The engine's NLU decides which one is right.
"""
from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np

log = logging.getLogger("sutradhar.stt")
LOCALE = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN"}
WHISPER_CODE = {"en": "en", "hi": "hi", "mr": "mr"}

# Biases Whisper toward the command vocabulary in all three languages.
PROMPT = ("Sutradhar desktop commands: open Chrome, क्रोम खोलो, क्रोम उघड, volume up, आवाज वाढव, आवाज बढ़ाओ, "
          "screenshot, स्क्रीनशॉट घे, timer, टायमर लाव, YouTube, यूट्यूब, Notepad, नोटपॅड, close, बंद कर, बंद करो.")


class OnlineSTT:
    name = "online"

    def available(self) -> bool:
        try:
            import speech_recognition  # noqa: F401
            return True
        except ImportError:
            return False

    def transcribe(self, audio: np.ndarray, langs: list[str], accept=None) -> list[tuple[str, str]]:
        """The three locales run in parallel. If ``accept(lang, text)`` says a result is already a clear
        command, we return at once instead of waiting for the slowest locale (this alone saves ~0.5-1 s)."""
        import speech_recognition as sr
        data = sr.AudioData(audio.astype(np.int16).tobytes(), 16000, 2)
        def one(lang):
            rec = sr.Recognizer()
            rec.operation_timeout = 8
            try:
                return lang, rec.recognize_google(data, language=LOCALE[lang]).strip()
            except (sr.UnknownValueError, sr.RequestError, OSError):
                return lang, ""
        pool = ThreadPoolExecutor(max_workers=len(langs))
        futures = [pool.submit(one, l) for l in langs]
        found: list[tuple[str, str]] = []
        try:
            for fut in as_completed(futures, timeout=12):
                lang, text = fut.result()
                if text:
                    found.append((lang, text))
                    if accept and accept(lang, text):
                        return [(lang, text)]
        except Exception:
            pass
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return found


class OfflineSTT:
    name = "offline"

    def __init__(self, model_size: str = "small"):
        self.model_size = model_size
        self._model = None
        self._load_lock = threading.Lock()

    def available(self) -> bool:
        try:
            import faster_whisper  # noqa: F401
            return True
        except ImportError:
            return False

    def _load(self):
        with self._load_lock:
            if self._model is None:
                from faster_whisper import WhisperModel
                try:
                    self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8", local_files_only=True)
                except FileNotFoundError as exc:
                    raise RuntimeError(f"Offline speech model {self.model_size} is missing. Run .venv\\Scripts\\python.exe scripts\\download_models.py {self.model_size}") from exc
                except OSError as exc:
                    raise RuntimeError(f"Could not load offline speech model {self.model_size}. Run scripts/download_models.py with the project Python.") from exc
            return self._model


    def warm(self):
        """Load the model in the background at start-up so the first command isn't slow."""
        if self.available():
            self._load()

    def transcribe_wake(self, audio: np.ndarray) -> list[tuple[str, str]]:
        """Single unprompted pass: do not bias ambient speech toward the assistant's name."""
        model = self._load()
        segments, info = model.transcribe(audio.astype(np.float32) / 32768.0, beam_size=1,
                                          vad_filter=True, condition_on_previous_text=False)
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return [(info.language if info.language in LOCALE else "en", text)] if text else []

    def transcribe(self, audio: np.ndarray, langs: list[str], accept=None, prompt: str = "") -> list[tuple[str, str]]:
        model = self._load()
        pcm = audio.astype(np.float32) / 32768.0

        def run(lang):
            segs, info = model.transcribe(pcm, language=WHISPER_CODE.get(lang), initial_prompt=(PROMPT + " " + prompt).strip(), beam_size=3,
                                          vad_filter=True, condition_on_previous_text=False)
            return info.language, " ".join(s.text.strip() for s in segs).strip(), info.language_probability

        lang, text, prob = run(None)
        out = [(lang if lang in LOCALE else "en", text)] if text else []
        if prob < 0.75:                              # unsure which language -> let the NLU referee between all three
            for l in langs:
                if l != lang:
                    _, t, _ = run(l)
                    if t:
                        out.append((l, t))
        return out


class SpeechToText:
    """Chooses the engine automatically and falls back if the preferred one fails."""

    def __init__(self, settings, is_online):
        self.settings, self.is_online = settings, is_online
        self.online = OnlineSTT()
        self._offline: OfflineSTT | None = None

    def offline(self) -> OfflineSTT:
        size = self.settings["whisper_model"]
        if self._offline is None or self._offline.model_size != size:
            self._offline = OfflineSTT(size)
        return self._offline

    def pick(self) -> list:
        mode = self.settings["stt_mode"]
        on, off = self.online, self.offline()
        if self.settings.get("force_offline"):
            return [off]
        if mode == "online":
            return [on, off]
        if mode == "offline":
            return [off]
        return [on, off] if self.is_online() else [off, on]

    def engine_name(self) -> str:
        for e in self.pick():
            if e.available():
                return e.name
        return "none"

    def transcribe(self, audio: np.ndarray, accept=None, prompt: str = "") -> list[tuple[str, str]]:
        langs = list(self.settings["voice_langs"])
        last_error = None
        engines = [eng for eng in self.pick() if eng.available()]
        if not engines:
            raise RuntimeError("Speech recognition is unavailable. Run install.bat to install voice packages.")
        for eng in engines:
            try:
                hyps = eng.transcribe(audio, langs, accept=accept, **({"prompt": prompt} if eng.name == "offline" else {}))
                if hyps:
                    return hyps
            except Exception as exc:                 # network drop, model missing ... -> try the next engine
                log.warning("%s STT failed: %s", eng.name, exc)
                last_error = exc
        if last_error:
            raise last_error
        return []
