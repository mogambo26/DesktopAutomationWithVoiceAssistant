"""Glue: microphone -> speech-to-text -> engine.  Push-to-talk, wake word, and the voice kill-switch."""
from __future__ import annotations

import logging
import re
import threading
import time

from ..i18n import strings as st
from ..i18n.normalize import normalize
from .identity import SpeakerIdentity
from .mic import HUB
from .recorder import Recorder
from .stt import SpeechToText

log = logging.getLogger("sutradhar.voice")


def wake_command(text: str, words: list[str]) -> str | None:
    """Match a whole leading wake phrase; preserve the original command payload."""
    names = {normalize(w) for w in words if normalize(w)}
    if "jarvis" in names:
        names.add("jarwis")
    tokens = list(re.finditer(r"[^\s,!?;:।.]+", text or ""))
    if not tokens:
        return None
    starts = [0]
    if normalize(tokens[0].group()) in {"hey", "hi", "ok", "okay", "हे", "ए", "अरे", "ओके"}:
        starts.insert(0, 1)
    for start in starts:
        for end in range(min(len(tokens), start + max((len(n.split()) for n in names), default=0)), start, -1):
            if normalize(" ".join(t.group() for t in tokens[start:end])) in names:
                return text[tokens[end-1].end():].lstrip(" \t\r\n,!?;:।.")
    return None


def _center_wake_audio(audio):
    """Remove microphone DC bias before the background speech decode."""
    samples = audio.astype("float32")
    samples -= samples.mean()
    return samples.clip(-32768, 32767).astype(audio.dtype)


class VoiceService:
    def __init__(self, engine):
        self.engine = engine
        self.bus = engine.bus
        self.identity = SpeakerIdentity(engine.store.base / "speaker.npy")
        self.stt = SpeechToText(engine.settings, engine.is_online)
        self.recorder = Recorder(on_level=lambda v: self.bus.emit("level", value=v))
        self._busy = threading.Lock()
        self._mic_test_cancel = threading.Event()
        self._wake_thread: threading.Thread | None = None
        self._wake_stop = threading.Event()
        self._wake_lock = threading.Lock()
        self._wake_requested = False
        self._wake_epoch = 0
        self._wake_mode = None
        self._wake_status = "off"
        self._wake_recorder = Recorder(hub=HUB)
        self.bus.on("countdown", self._on_countdown)
        self.bus.on("question", self._on_question)
        self.bus.on("confirm", self._on_question)
        self._stop_listener_active = False
        self._listen_generation = 0

    # ---------------------------------------------------------------- push to talk
    def listen_once(self, source: str = "voice"):
        threading.Thread(target=self._listen_worker, args=(source,), daemon=True, name="Sutradhar-Listen").start()

    def cancel(self):
        self._listen_generation += 1
        self.recorder.stop()
        self._mic_test_cancel.set()
        self._wake_recorder.stop()

    def test_microphone(self):
        if not self.engine.settings.get("recognition_enabled", True):
            return
        self._mic_test_cancel.clear()
        def work():
            if not self._busy.acquire(blocking=False):
                self.bus.emit("result", ok=False, message="Microphone is busy. Try again.", lang="en")
                return
            q = None
            sp = getattr(self.engine, "speaker_obj", None)
            try:
                import queue
                import numpy as np
                from .mic import RATE
                from .tts import _play
                if sp: sp.stop()
                HUB.open()
                q = HUB.subscribe(with_preroll=False)
                self.engine.set_state("listening")
                blocks = []
                end = time.monotonic() + 3.0
                while time.monotonic() < end and not self._mic_test_cancel.is_set():
                    try:
                        block = q.get(timeout=0.15)
                        blocks.append(block)
                        level = float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))
                        self.bus.emit("level", value=min(1.0, level / 4000))
                    except queue.Empty:
                        pass
                HUB.unsubscribe(q); q = None
                if blocks and not self._mic_test_cancel.is_set():
                    self.engine.set_state("speaking")
                    audio = np.concatenate(blocks).astype(np.float32) / 32768
                    peak = float(np.max(np.abs(audio)))
                    if peak < 0.003:
                        raise RuntimeError("No audible microphone signal. Check Windows input device and permissions.")
                    _play(audio * min(4.0, 0.7 / peak), RATE, self._mic_test_cancel)
                    self.bus.emit("result", ok=True, message="Microphone playback complete.", lang="en")
                elif not self._mic_test_cancel.is_set():
                    raise RuntimeError("No audio received from microphone")
            except Exception as exc:
                log.exception("microphone test failed")
                self.bus.emit("result", ok=False, message=f"Microphone test failed: {exc}", lang="en")
            finally:
                if q is not None: HUB.unsubscribe(q)
                self.bus.emit("level", value=0.0)
                self.engine.set_state("idle")
                self._busy.release()
        work()

    def enroll_voice(self, prompt):
        """Collect three phrases in a background thread and keep only the embedding."""
        if not self.engine.settings.get('recognition_enabled', True) or not self._busy.acquire(blocking=False):
            return False
        generation = self._listen_generation
        def work():
            try:
                self._wake_recorder.stop()
                if self.engine.speaker_obj:
                    self.engine.speaker_obj.stop()
                samples = []
                for phrase in ('Hey Sutradhar, open Calculator', 'हे सूत्रधार, नमस्कार', 'Hey Sutradhar, what time is it?'):
                    prompt(phrase)
                    self.engine.set_state('listening')
                    audio = self.recorder.record(end_silence=.7, no_speech_timeout=8, max_seconds=6,
                                                 with_preroll=False, cancelled=lambda: generation != self._listen_generation)
                    if audio is None or generation != self._listen_generation:
                        raise ValueError('Enrollment interrupted or no speech detected')
                    samples.append(audio)
                if generation == self._listen_generation:
                    self.identity.enroll(samples)
                    self.engine.settings['speaker_mode'] = 'owner'
                    self.bus.emit('result', ok=True, message='Voice enrolled on this PC.', lang='en')
            except (OSError, ImportError, ValueError, RuntimeError) as exc:
                self.bus.emit('result', ok=False, message=f'Voice enrollment failed: {exc}', lang='en')
            finally:
                self.engine.set_state('idle')
                self._busy.release()
        threading.Thread(target=work, daemon=True, name='Sutradhar-Enrollment').start()
        return True

    def _accept_speaker(self, audio):
        return self.engine.settings.get('speaker_mode') != 'owner' or self.identity.accepts(audio)

    def _apply_settings(self):
        st_ = self.engine.settings
        HUB.warm_seconds = float(st_["mic_warm_seconds"])
        HUB.keep_open = bool(st_["wake_enabled"] and st_.get("recognition_enabled", True))

    def _listen_worker(self, source, *, fresh=False):
        if not self.engine.settings.get("recognition_enabled", True) or not self._busy.acquire(blocking=False):
            return
        command_generation = self.engine.stop_generation
        generation = self._listen_generation
        wake_epoch = self._wake_epoch
        def cancelled():
            return generation != self._listen_generation or (fresh and (self._wake_stop.is_set() or wake_epoch != self._wake_epoch))
        self._wake_recorder.stop()
        lang = self.engine.reply_lang("en")
        sp = getattr(self.engine, "speaker_obj", None)
        try:
            self._apply_settings()
            if sp:
                sp.stop()
                deadline = time.monotonic() + 2
                while sp.speaking and time.monotonic() < deadline:
                    time.sleep(.03)
            if cancelled():
                return

            def ready():                                   # the mic is *really* live now -> show it, chime once
                self.engine.set_state("listening")
                if sp:
                    sp.earcon("ready")
            audio = self.recorder.record(end_silence=float(self.engine.settings["end_silence"]), on_ready=ready, with_preroll=not fresh, cancelled=cancelled)
            if cancelled():
                self.engine.set_state("idle")
                return
            if audio is None:
                self.bus.emit("result", ok=False, message=st.t("m.no_speech", lang), lang=lang)
                self.engine.set_state("idle")
                return
            if not self._accept_speaker(audio):
                self.bus.emit('result', ok=False, message='Voice not verified. Use text or enroll your voice.', lang=lang)
                self.engine.set_state('idle')
                return
            self.engine.set_state("processing")
            t0 = time.perf_counter()
            hyps = self.stt.transcribe(audio, accept=lambda l, t: self.engine.clear_confident(t),
                                       prompt=self.engine.learn.vocab_prompt())
            stt_ms = int((time.perf_counter() - t0) * 1000)
            if cancelled():
                self.engine.set_state("idle")
                return
            if not hyps:
                self.bus.emit("result", ok=False, message=st.t("m.no_speech", lang), lang=lang)
                self.engine.set_state("idle")
                return
        except ImportError:
            self.bus.emit("result", ok=False, message=st.t("m.stt_missing", lang), lang=lang)
            self.engine.set_state("idle")
            return
        except Exception as exc:
            log.exception("listen failed")
            self.bus.emit("result", ok=False, message=st.t("m.error", lang, why=str(exc)[:120]), lang=lang)
            self.engine.set_state("idle")
            return
        finally:
            self._busy.release()
        self.engine.handle_hypotheses(hyps, source, stt_ms, generation=command_generation)

    def _on_question(self, **_):
        """After a spoken question, open the mic by itself so you can just answer (no button press)."""
        source = self.engine.context.get("last_source")
        if source not in {"voice", "wake"}:
            return

        question = self.engine.question or self.engine.pending
        generation = self._listen_generation
        def later():
            sp = getattr(self.engine, "speaker_obj", None)
            # Confirmation is emitted before its speech is enqueued; wait for the engine to finish routing.
            t_end = time.monotonic() + 30
            time.sleep(.12)
            while time.monotonic() < t_end and (self.engine.state in ("processing", "executing") or (sp and sp.speaking) or self._busy.locked()):
                time.sleep(.1)
            if (generation == self._listen_generation and question is not None and
                question is (self.engine.question or self.engine.pending) and
                time.monotonic() < t_end):
                self._listen_worker(source, fresh=source == "wake")
        threading.Thread(target=later, daemon=True).start()

    # ---------------------------------------------------------------- voice kill-switch
    def _on_countdown(self, remaining=0.0, total=0.0):
        """While Ghost Run counts down, listen briefly for 'stop / रुको / थांब'."""
        if self._stop_listener_active or remaining <= 0 or self._busy.locked() or not self.engine.settings.get("recognition_enabled", True):
            return
        self._stop_listener_active = True

        def worker():
            try:
                audio = Recorder(hub=HUB).record(end_silence=0.5, no_speech_timeout=max(1.0, total - 0.3), max_seconds=total)
                if audio is not None and self.engine.settings.get('recognition_enabled', True):
                    hyps = self.stt.offline().transcribe_wake(audio)
                    for _, text in hyps:
                        if st.yes_no(text) is False or any(w in normalize(text) for w in ("stop", "रुको", "थांब", "रोको", "cancel")):
                            self.engine.abort()
                            break
            except Exception:
                pass
            finally:
                self._stop_listener_active = False
        threading.Thread(target=worker, daemon=True, name="Sutradhar-StopListen").start()

    # ---------------------------------------------------------------- wake word (always offline)
    def wake_supported(self) -> bool:
        return self.engine.settings.get('recognition_enabled', True) and self.stt.offline().available()

    def _set_wake_status(self, status):
        if status != self._wake_status:
            self._wake_status = status
            self.bus.emit("wake_status", status=status)

    def start_wake(self):
        with self._wake_lock:
            mode = self.engine.settings["wake_detector"]
            if self._wake_requested and mode == self._wake_mode:
                return
            self._wake_mode = mode
            self._wake_requested = True
            self._wake_epoch += 1
            self._wake_stop.clear()
            self._set_wake_status("starting")
            if not self._wake_thread or not self._wake_thread.is_alive():
                self._launch_wake()

    def _launch_wake(self):
        self._wake_thread = threading.Thread(target=self._wake_loop, daemon=True, name="Sutradhar-Wake")
        self._wake_thread.start()

    def stop_wake(self):
        with self._wake_lock:
            self._wake_requested = False
            self._wake_epoch += 1
            self._wake_stop.set()
            self._wake_recorder.stop()
            self._set_wake_status("off")
        HUB.keep_open = False

    def _is_wake(self, text: str) -> bool:
        return wake_command(text, self.engine.settings["wake_words"]) is not None

    def _wake_blocked(self):
        return (self._busy.locked() or self._stop_listener_active or
                self.engine.state != "idle" or
                getattr(getattr(self.engine, "speaker_obj", None), "speaking", False))

    def _dispatch_wake(self, hyps, generation):
        if self._wake_stop.is_set() or generation != self.engine.stop_generation or self._wake_blocked():
            return
        for lang, text in hyps:
            command = wake_command(text, self.engine.settings["wake_words"])
            if command is None:
                continue
            self._set_wake_status("paused")
            self.bus.emit("wake")
            if not command or normalize(command) in ("listen", "are you there", "सुनो", "ऐक"):
                self._listen_worker("wake", fresh=True)
            else:
                self.engine.handle_hypotheses([(lang, command)], "wake", generation=generation)
            return

    def _wake_loop(self):
        """Only local, unbiased speech decoding is used for background listening."""
        error_reported = False
        worker_epoch = self._wake_epoch
        try:
            while not self._wake_stop.is_set() and worker_epoch == self._wake_epoch:
                try:
                    if self._wake_blocked():
                        self._set_wake_status("paused")
                        self._wake_stop.wait(0.15)
                        continue
                    epoch = self._wake_epoch
                    generation = self.engine.stop_generation
                    def cancelled():
                        return (self._wake_stop.is_set() or epoch != self._wake_epoch
                                or generation != self.engine.stop_generation or self._wake_blocked())

                    def armed():
                        if not cancelled():
                            self._set_wake_status("armed")

                    off = self.stt.offline()
                    off.warm()  # fail visibly before claiming that wake detection is armed
                    if self._wake_stop.is_set() or epoch != self._wake_epoch or self._wake_blocked():
                        continue
                    audio = self._wake_recorder.record(end_silence=0.5, no_speech_timeout=3, max_seconds=6,
                                                      on_ready=armed, cancelled=cancelled)
                    if audio is None or self._wake_stop.is_set() or epoch != self._wake_epoch or self._wake_blocked():
                        continue
                    if not self._accept_speaker(audio):
                        continue
                    hyps = off.transcribe_wake(_center_wake_audio(audio))
                    error_reported = False
                    if epoch == self._wake_epoch:
                        self._dispatch_wake(hyps, generation)
                except Exception as exc:
                    if self._wake_stop.is_set():
                        break
                    self._set_wake_status("error")
                    if not error_reported:
                        log.exception("wake loop error")
                        self.bus.emit("result", ok=False, message="Wake word unavailable. Install the offline Whisper model or check the Windows microphone. " + str(exc)[:130], lang="en")
                        # Missing models and disconnected microphones can be corrected while the app is running.
                        error_reported = True
                    self._wake_stop.wait(5.0)
        finally:
            with self._wake_lock:
                self._wake_thread = None
                if self._wake_requested:
                    self._launch_wake()
