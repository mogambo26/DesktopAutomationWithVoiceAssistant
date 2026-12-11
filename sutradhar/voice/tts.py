"""Text-to-speech that sounds like a voice, not a robot.

Engines, best first:
  1. edge-tts neural voices (online, free): female/male, Marathi/Hindi/English, with rate and pitch control
  2. Piper neural voices (offline, free): drop ``en_female.onnx`` / ``hi_male.onnx`` / ``mr_female.onnx`` ... in <data>/voices
  3. Windows SAPI voices (offline): the old robotic fallback, now gender-aware

Latency tricks: the reply is split into sentences, the next sentence is synthesised while the current one plays,
short phrases ("Done.") are cached on disk, and nothing blocks the command that is running.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os

from ..platform_win import win
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np

from . import fx

log = logging.getLogger("sutradhar.tts")

EDGE_VOICE = {
    "female": {"en": "en-IN-NeerjaNeural", "hi": "hi-IN-SwaraNeural", "mr": "mr-IN-AarohiNeural"},
    "male": {"en": "en-IN-PrabhatNeural", "hi": "hi-IN-MadhurNeural", "mr": "mr-IN-ManoharNeural"},
}
_SAPI_HINTS = {
    "female": {"en": ("zira", "heera", "neerja", "female"), "hi": ("kalpana", "swara", "hindi"), "mr": ("aarohi", "marathi")},
    "male": {"en": ("david", "ravi", "prabhat", "male"), "hi": ("hemant", "madhur", "hindi"), "mr": ("manohar", "marathi")},
}
SPLIT = re.compile(r"(?<=[.!?।])\s+")


def _clean(text: str) -> str:
    text = re.sub(r"[“”\"*_#`]", "", text)
    text = re.sub(r"[A-Za-z]:\\[^\s]+", "", text)             # never read file paths aloud
    return re.sub(r"\s+", " ", text).strip()[:700]


_AUDIO_LOCK = threading.Lock()


def _play(samples: np.ndarray, sr: int, stop: threading.Event):
    """Dedicated output stream; sd.play's global stream lets chimes interrupt speech."""
    if stop.is_set():
        return
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if not samples.size or not np.isfinite(samples).all() or not np.any(np.abs(samples) > 0.00001):
        raise RuntimeError("Speech engine returned no audible samples")
    with _AUDIO_LOCK:
        if stop.is_set():
            return
        try:
            import sounddevice as sd
            device = sd.query_devices(kind="output")
            rate = int(device["default_samplerate"])
            if rate != sr:
                samples = np.interp(np.arange(max(1, round(len(samples)*rate/sr))) * sr/rate,
                                    np.arange(len(samples)), samples).astype(np.float32)
            channels = 2 if device["max_output_channels"] >= 2 else 1
            with sd.OutputStream(samplerate=rate, channels=channels, dtype="float32", latency="high") as stream:
                for start in range(0, len(samples), max(1, rate//20)):
                    if stop.is_set():
                        stream.abort()
                        return
                    block = samples[start:start+max(1,rate//20)]
                    stream.write(np.repeat(block[:, None], channels, axis=1))
            return
        except Exception:
            if sys.platform != "win32" or stop.is_set():
                raise
            log.exception("PortAudio output failed; using Windows wave playback")
        import winsound
        fd, path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate if 'rate' in locals() else sr)
                w.writeframes((np.clip(samples, -1, 1)*32767).astype('<i2').tobytes())
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            stop.wait(len(samples)/(rate if 'rate' in locals() else sr)+0.15)
        finally:
            winsound.PlaySound(None, 0)
            Path(path).unlink(missing_ok=True)


def decode_mp3(data: bytes) -> tuple[np.ndarray, int]:
    import miniaudio
    d = miniaudio.decode(data, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=24000)
    return np.frombuffer(d.samples, dtype=np.int16).astype(np.float32) / 32768.0, 24000


def read_wav(path: str) -> tuple[np.ndarray, int]:
    with wave.open(path, "rb") as w:
        sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    return (x.reshape(-1, ch).mean(axis=1) if ch > 1 else x), sr


class Speaker:
    def __init__(self, settings, is_online, data_dir: Path | None = None):
        from ..core.store import data_dir as _dd
        self.settings, self.is_online = settings, is_online
        self.base = data_dir or _dd()
        self._local_model = None
        self._local_lock = threading.Lock()
        self.cache_dir = self.base / "tts_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._queue_lock = threading.RLock()
        self._speaking = threading.Event()
        self.last_engine = ""
        self.on_error = None
        self.on_state = None
        self._active = None
        threading.Thread(target=self._loop, name="Sutradhar-TTS", daemon=True).start()

    # -- public
    def speak(self, text: str, lang: str = "en"):
        text = _clean(text)
        if not text:
            return
        with self._queue_lock:
            if self._stop.is_set():
                self._stop = threading.Event()
            self._speaking.set()  # includes queued synthesis, not only playback
            self._q.put((text, lang if lang in ("en", "hi", "mr") else "en", self._stop))

    def earcon(self, kind: str):
        if not self.settings["earcons"] or self.speaking:
            return
        def chime():
            if self.speaking:
                return
            try:
                _play(fx.chime(kind), 24000, threading.Event())
            except Exception:
                log.debug("earcon playback failed", exc_info=True)
        threading.Thread(target=chime, daemon=True).start()

    @property
    def speaking(self) -> bool:
        return self._speaking.is_set()

    def stop(self):
        with self._queue_lock:
            self._stop.set()
            while True:
                try:
                    self._q.get_nowait()
                except queue.Empty:
                    break
            if self._active is None:
                self._speaking.clear()

    # -- worker
    def _loop(self):
        while True:
            text, lang, cancel = self._q.get()
            with self._queue_lock:
                if cancel.is_set():
                    if self._q.empty(): self._speaking.clear()
                    continue
                self._active = cancel
                self._speaking.set()
            try:
                if self.on_state: self.on_state(True)
                self._say(text, lang, cancel)
            except Exception as exc:
                log.exception("tts failed")
                if not cancel.is_set() and self.on_error:
                    self.on_error(str(exc))
            finally:
                with self._queue_lock:
                    self._active = None
                    if self._q.empty():
                        self._speaking.clear()
                if self.on_state: self.on_state(False)

    def _say(self, text: str, lang: str, cancel=None):
        cancel = cancel if cancel is not None else self._stop
        sentences = [s for s in SPLIT.split(text) if s.strip()] or [text]
        pipe = queue.Queue(maxsize=2)
        finished = threading.Event()
        def producer():
            try:
                for sentence in sentences:
                    if cancel.is_set():
                        return
                    try:
                        samples, sr = self._synth(sentence, lang)
                    except Exception:
                        log.exception("Speech synthesis failed; trying system voice")
                        samples, sr = None, 0
                    while not cancel.is_set():
                        try:
                            pipe.put((sentence, samples, sr), timeout=0.15)
                            break
                        except queue.Full:
                            continue
            finally:
                finished.set()
        threading.Thread(target=producer, daemon=True, name="Sutradhar-TTS-Prefetch").start()
        while not cancel.is_set():
            try:
                sentence, samples, sr = pipe.get(timeout=0.15)
            except queue.Empty:
                if finished.is_set():
                    return
                continue
            if cancel.is_set():
                return
            if samples is None:
                self._sapi(sentence, lang, cancel)
                continue
            try:
                _play(fx.apply_style(samples, sr, self.settings["voice_style"]) * (self.settings["voice_volume"] / 100.0), sr, cancel)
            except Exception:
                log.exception("Audio output failed; trying system speech")
                if not cancel.is_set():
                    self._sapi(sentence, lang, cancel)

    # -- synthesis
    def _synth(self, text: str, lang: str):
        mode = self.settings["tts_mode"]
        if mode != "online" and lang == "en" and self.settings["voice_gender"] == "female":
            result = self._local_english(text)
            if result is not None:
                self.last_engine = "piper"
                return result
        if mode != "offline" and self.is_online():
            r = self._edge(text, lang)
            if r:
                self.last_engine = "edge"
                return r
        r = self._piper(text, lang)
        if r:
            self.last_engine = "piper"
            return r
        self.last_engine = "sapi"
        return None, 0

    def _local_english(self, text):
        """Keep one local voice loaded across utterances, including after cancellation."""
        try:
            from piper import PiperVoice, SynthesisConfig
            model = Path(__file__).resolve().parents[2] / "assets" / "voice" / "en_US-ljspeech-medium.onnx"
            with self._local_lock:
                if self._local_model is None:
                    self._local_model = PiperVoice.load(model)
                speed = 1 + int(self.settings["voice_rate"]) / 100
                config = SynthesisConfig(length_scale=1 / speed)
                chunks = [chunk.audio_float_array for chunk in self._local_model.synthesize(text, syn_config=config)]
                if chunks:
                    return np.concatenate(chunks), self._local_model.config.sample_rate
        except Exception:
            log.exception("Local English voice unavailable")
        return None

    def _edge(self, text: str, lang: str):
        gender = self.settings["voice_gender"]
        voice = EDGE_VOICE[gender][lang]
        rate, pitch = int(self.settings["voice_rate"]), int(self.settings["voice_pitch"])
        key = hashlib.sha1(f"{voice}|{rate}|{pitch}|{text}".encode()).hexdigest()
        f = self.cache_dir / f"{key}.mp3"
        try:
            if not f.exists():
                import edge_tts
                fd, name = tempfile.mkstemp(dir=self.cache_dir, suffix=".part")
                os.close(fd)
                tmp = Path(name)
                try:
                    async def save():
                        await asyncio.wait_for(edge_tts.Communicate(text, voice, rate=f"{rate:+d}%", pitch=f"{pitch:+d}Hz").save(str(tmp)), timeout=8)
                    asyncio.run(save())
                    decoded = decode_mp3(tmp.read_bytes())
                    tmp.replace(f)
                    self._trim_cache()
                    return decoded
                finally:
                    tmp.unlink(missing_ok=True)
            return decode_mp3(f.read_bytes())
        except Exception as exc:
            log.info("edge-tts unavailable (%s)", exc)
            f.unlink(missing_ok=True)
            return None

    def _trim_cache(self, keep: int = 300):
        files = sorted(self.cache_dir.glob("*.mp3"), key=lambda p: p.stat().st_mtime)
        for p in files[:-keep]:
            p.unlink(missing_ok=True)

    def _piper(self, text: str, lang: str):
        exe = shutil.which("piper") or next((str(p) for p in (self.base / "piper").glob("piper*") if p.is_file()), None)
        model = self.base / "voices" / f"{lang}_{self.settings['voice_gender']}.onnx"
        if not model.exists():
            model = next((m for m in (self.base / "voices").glob(f"{lang}_*.onnx")), None) or (
                next((m for m in (self.base / "voices").glob("hi_*.onnx")), None) if lang == "mr" else None)
        if not exe or not model:
            return None
        fd, out = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            subprocess.run([exe, "--model", str(model), "--output_file", out], input=text.encode("utf-8"),
                           capture_output=True, timeout=30, check=True, **win._NOWIN)
            return read_wav(out)
        except Exception as exc:
            log.info("piper failed: %s", exc)
            return None
        finally:
            Path(out).unlink(missing_ok=True)

    def _sapi(self, text: str, lang: str, cancel=None):
        cancel = cancel or self._stop
        if cancel.is_set(): return
        self.last_engine = "sapi"
        gender = self.settings["voice_gender"]
        volume = max(0, min(100, int(self.settings["voice_volume"])))
        rate = max(-10, min(10, round(int(self.settings["voice_rate"])/10)))
        if sys.platform == "win32":
            try:
                import pythoncom
                import win32com.client
                pythoncom.CoInitialize()
                try:
                    voice = win32com.client.Dispatch("SAPI.SpVoice")
                    collection = voice.GetVoices()
                    tokens = [collection.Item(i) for i in range(collection.Count)]
                    hints = _SAPI_HINTS[gender][lang]
                    match = next((v for v in tokens if any(h in v.GetDescription().lower() for h in hints)), None)
                    if match is not None: voice.Voice = match
                    voice.Volume, voice.Rate = volume, rate
                    voice.Speak(text, 1)  # asynchronous so stop remains responsive
                    deadline = __import__('time').monotonic() + 45
                    while not voice.WaitUntilDone(100):
                        if cancel.is_set():
                            voice.Speak("", 3)  # purge queued audio
                            return
                        if __import__('time').monotonic() > deadline:
                            voice.Speak("", 3)
                            raise RuntimeError("Windows speech timed out")
                    return
                finally:
                    pythoncom.CoUninitialize()
            except Exception:
                log.exception("Native SAPI failed; trying pyttsx3")
        if cancel.is_set(): return
        import pyttsx3
        eng = pyttsx3.init()
        try:
            voices = eng.getProperty("voices")
            def find(l, g):
                return next((v for v in voices if any(h in f"{v.name} {v.id}".lower() for h in _SAPI_HINTS[g][l])), None)
            v = find(lang, gender) or (find("hi", gender) if lang == "mr" else None) or find("en", gender)
            if v: eng.setProperty("voice", v.id)
            eng.setProperty("rate", max(80, int(185 * (1 + self.settings["voice_rate"] / 100))))
            eng.setProperty("volume", volume / 100)
            eng.say(text)
            eng.runAndWait()
        finally:
            eng.stop()
