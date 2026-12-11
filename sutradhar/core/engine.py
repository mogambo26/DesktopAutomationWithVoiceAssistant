"""The brain: text -> Intent Contract -> safety -> Ghost Run -> skills -> localized reply."""
from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import sys
import threading
import time
from pathlib import Path

from ..i18n import lexicon as lx
from ..i18n import strings as st
from ..i18n.normalize import normalize as normalize_text
from ..i18n.normalize import detect_language
from ..nlu import parser
from ..nlu.intents import CATALOG
from ..nlu.parser import Contract
from ..platform_win import win
from ..skills import base as skills_base
from ..skills.base import Ctx, Result
from . import llm, net
from .learn import HABIT_SLOT, Learner, signature
from .memory import MemoryManager
from .persona import Persona
from .conversation import DONE_WORDS, Conversation
from .events import EventBus
from .macros import MacroRecorder
from .scheduler import Scheduler
from .store import Store, data_dir

log = logging.getLogger("sutradhar.engine")

_SKILL_MODULES = ("apps", "web", "system", "info", "notes", "screen", "macros_skill", "ai", "coding", "recording",
                  "games", "docs", "convert", "habits", "windowsctl", "messaging", "files", "translate", "teaching",
                  "memory_skill", "automation", "integrations", "mail", "whatsapp_voice")
FOREGROUND_ACTIONS = {
    "desktop.describe", "browser.links", "desktop.inspect", "desktop.invoke", "desktop.visual_click", "screen.click_text", "app.shortcut", "input.find",
    "window.minimize", "window.maximize", "window.close", "window.snap_left", "window.snap_right", "window.switch",
}
WAKE_WITHOUT_CONFIRMATION = {"assistant.help", "web.wikipedia", "desktop.inspect", "browser.links", "window.list"}
CONFIRM_TTL = 25.0
QUESTION_TTL = 90.0


class Question:
    """A follow-up the engine is waiting on (answerable by voice, typing or a button)."""
    def __init__(self, prompt, choices, handler, kind, browse, free_text, lang):
        self.prompt, self.choices, self.handler, self.kind = prompt, choices, handler, kind
        self.browse, self.free_text, self.lang, self.ts = browse, free_text, lang, time.time()


class Engine:
    def __init__(self, store: Store | None = None, bus: EventBus | None = None, load_plugins: bool = True, *, restore_reminders: bool = True):
        self.store = store or Store()
        self.bus = bus or EventBus()
        self.context: dict = {}
        self.abort_event = threading.Event()
        self._run_lock = threading.Lock()
        self._answer_lock = threading.Lock()
        self._stop_lock = threading.Lock()
        self._stop_generation = 0
        self.pending: dict | None = None
        self.last_plan: list[Contract] | None = None
        self.recorder = MacroRecorder()
        self.scheduler = Scheduler(self.store, self.bus)
        self.learn = Learner(self.store)
        self.memory = MemoryManager(self.store.base, self.store.settings["wake_words"])
        self.memory.hydrate_engine_context(self.context)
        self.persona = Persona(self.store.settings)
        self.conv = Conversation(self)
        self.question: Question | None = None
        self.speaker = None                      # set by the app: callable(text, lang)
        self._reply_lang = self.store.settings["ui_lang"]
        self.state = "idle"
        for m in _SKILL_MODULES:
            importlib.import_module(f"sutradhar.skills.{m}")
        if load_plugins:
            self.load_plugins()
        self.bus.on("timer_fired", self._on_timer)
        if restore_reminders:
            self.scheduler.restore()

    # ------------------------------------------------------------------ plumbing
    @property
    def settings(self):
        return self.store.settings

    def is_online(self) -> bool:
        return (not self.settings.get("force_offline")) and net.is_online()

    def set_reply_lang(self, lang: str):
        self._reply_lang = lang

    def reply_lang(self, detected: str = "en") -> str:
        lang = self._reply_lang if self._reply_lang in ("en", "hi", "mr") else detected
        return lang if lang in ("en", "hi", "mr") else "en"

    def set_state(self, state: str):
        self.state = state
        self.bus.emit("state", state=state)

    def load_plugins(self):
        dirs = [Path(__file__).resolve().parents[2] / "plugins"]
        for d in dirs:
            if not d.is_dir():
                continue
            for f in sorted(d.glob("*.py")):
                if f.name.startswith("_"):
                    continue
                try:
                    spec = importlib.util.spec_from_file_location(f"sutradhar_plugin_{f.stem}", f)
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    log.info("plugin loaded: %s", f.name)
                except Exception:
                    log.exception("plugin %s failed to load", f.name)

    def speak(self, text: str, lang: str, answer: bool = True, ok: bool = True):
        mode = self.settings["speak_mode"]
        if mode == "off" or (mode == "answers" and not answer):
            return
        if self.speaker and self.settings["tts_enabled"] and text:
            try:
                self.speaker(self.persona.speak_ack(text, lang, ok, answer), lang)
            except Exception:
                log.exception("speak failed")

    def _on_timer(self, label=""):
        lang = self.reply_lang("en")
        msg = st.t("r.timer_fired", lang, label=label)
        self.bus.emit("notify", title="Sutradhar", message=msg)
        self.bus.emit("result", ok=True, message=msg, lang=lang)
        self.speak(msg, lang)
        self.bus.emit("timer_alert")

    # ------------------------------------------------------------------ public API
    @property
    def stop_generation(self):
        return self._stop_generation

    def _begin_run(self, generation):
        with self._stop_lock:
            if generation != self._stop_generation:
                return False
            self.abort_event.clear()
            return True

    def abort(self):
        with self._stop_lock:
            self._stop_generation += 1
            self.abort_event.set()
            self.pending = None
            self.question = None
        self.bus.emit("countdown", remaining=0.0, total=0.0)
        self.bus.emit("cancelled")
        voice = getattr(self, "voice_service", None)
        if voice:
            voice.cancel()
        speaker = getattr(self, "speaker_obj", None)
        if speaker:
            speaker.stop()

    def confirm(self, yes: bool, lang: str | None = None):
        """Called by UI buttons ('Run now' / 'Cancel')."""
        with self._stop_lock:
            generation = self._stop_generation
            pend, self.pending = self.pending, None
        if not pend:
            return {"ok": False}
        lang = lang or pend["lang"]
        if time.time() - pend["ts"] > CONFIRM_TTL:
            self._reply(st.t("m.confirm_expired", lang), False, lang)
            return {"ok": False, "expired": True}
        if yes:
            with self._run_lock:
                if not self._begin_run(generation):
                    return {"ok": False, "cancelled": True}
                if any(c.intent in {"desktop.invoke", "desktop.visual_click", "desktop.describe"} for c in pend["plan"]) and win.IS_WIN:
                    target = pend.get("target")
                    actual = win.foreground_info(os.getpid()) or self.context.get("last_fg")
                    if not target or not actual or (target.get("hwnd"), target.get("pid")) != (actual.get("hwnd"), actual.get("pid")):
                        self._reply("The application changed after the click was requested. Nothing clicked.", False, lang)
                        return {"ok": False}
                result = self._execute(pend["plan"], lang, pend["source"], pend["raw"])
                is_taught = any(c.source == "taught" for c in pend["plan"])
                if result.get("ok") and (not self.question or is_taught) and any(c.source in ("concept", "llm", "example", "fuzzy", "taught") for c in pend["plan"]):
                    self.learn.teach(pend["raw"], steps=[{"intent": c.intent, "slots": c.slots} for c in pend["plan"]], explicit=True)
                return result
        else:
            self._reply(st.t("m.cancelled", lang), True, lang)
            self.set_state("idle")
            return {"ok": True, "cancelled": True}

    def handle_hypotheses(self, hyps: list[tuple[str, str]], source: str = "voice", stt_ms: int = 0,
                          *, generation: int | None = None) -> dict:
        """Speech engines return several (language, text) guesses. The NLU is the referee:
        the guess that parses with the highest confidence wins -- mishearings in the wrong
        language lose automatically."""
        generation = self.stop_generation if generation is None else generation
        wake = [*self.settings["wake_words"], "jarwis"]
        best, best_text = None, hyps[0][1] if hyps else ""
        from .conversation import smalltalk
        for _, text in hyps:
            if smalltalk(text, self.reply_lang("en")):
                self.context["stt_ms"] = stt_ms
                return self.handle_text(text, source, generation=generation)
            cs = parser.parse_compound(text, wake_words=wake, last_app=self.context.get("last_app"))
            if cs and (best is None or min(x.confidence for x in cs) > min(x.confidence for x in best)):
                best, best_text = cs, text
        self.context["stt_ms"] = stt_ms
        return self.handle_text(best_text, source, generation=generation)

    def clear_confident(self, text: str) -> bool:
        """True if `text` is already an unambiguous command (lets the STT stop waiting for other locales)."""
        from .conversation import smalltalk
        if smalltalk(text, self.reply_lang("en")):
            return True
        cs = parser.parse_compound(text, wake_words=[*self.settings["wake_words"], "jarwis"], last_app=self.context.get("last_app"))
        return bool(cs) and min(c.confidence for c in cs) >= 0.95

    # ------------------------------------------------------------------ follow-up questions
    def ask(self, prompt_key: str, choices, handler, kind="choice", browse=None, free_text=False, lang="en", *, speak_prompt=True, **args) -> Result:
        prompt = st.t(prompt_key, lang, **args) if prompt_key in st.S else prompt_key
        q = Question(prompt, list(choices), handler, kind, browse, free_text, lang)
        self.question = q
        if speak_prompt:
            self.speak(prompt, lang, answer=True)
        self.bus.emit("question", prompt=prompt, choices=[{"label": l, "value": v} for l, v in q.choices],
                      kind=kind, browse=browse, lang=lang)
        return Result(True, text=prompt, answer=True, asking=True)

    def answer(self, value: str, lang: str | None = None) -> dict:
        """Called by UI chips / folder dialogs / the text pipeline with the user's answer."""
        with self._answer_lock:
            q = self.question
            if not q:
                return {"ok": False}
            if time.time() - q.ts > QUESTION_TTL or self.abort_event.is_set():
                self.question = None
                return {"ok": False, "expired": True}
            if value == "__browse__":
                self.bus.emit("browse", kind=q.browse or "folder", title=q.prompt)
                return {"ok": True, "browsing": True}
            self.question = None
        lang = lang or q.lang
        if value == "__cancel__":
            self._reply(st.t("m.cancelled", lang), True, lang)
            return {"ok": True}
        self.set_state("executing")
        try:
            res = q.handler(value)
        except Exception as exc:
            log.exception("question handler crashed")
            res = Result(False, "m.error", {"why": str(exc)})
        if res is not None and not res.asking:
            self._finish_result(res, lang)
        self.set_state("idle")
        return {"ok": bool(res and res.ok), "message": res.render(lang) if res else ""}

    def _match_choice(self, q: Question, text: str):
        from ..i18n.normalize import normalize, skeleton
        from rapidfuzz import fuzz
        n = normalize(text)
        if q.kind == "confirm":
            yn = st.yes_no(text)
            if yn is not None:
                value = "yes" if yn else "no"
                if any(v == value for _,v in q.choices):
                    return value
            return next((v for label,v in q.choices if normalize(label)==n), None)
        if n in {"browse", "ब्राउज", "ब्राउज करो", "ब्राउझ", "निवडा", "चुनो", "select"} and q.browse:
            return "__browse__"
        ordinals = {"1": 0, "first": 0, "one": 0, "पहला": 0, "पहिला": 0, "एक": 0, "2": 1, "second": 1, "two": 1, "दूसरा": 1,
                    "दुसरा": 1, "दो": 1, "दोन": 1, "3": 2, "third": 2, "three": 2, "तीसरा": 2, "तिसरा": 2, "तीन": 2, "4": 3, "fourth": 3, "चार": 3}
        idx = ordinals.get(n)
        if idx is not None and idx < len(q.choices):
            return q.choices[idx][1]
        best, score = None, 0
        for label, value in q.choices:
            sc = max(fuzz.WRatio(n, normalize(label)), fuzz.ratio(skeleton(text), skeleton(label)) if len(skeleton(label)) > 2 else 0)
            if sc > score:
                best, score = value, sc
        return best if score >= 78 else None

    def _finish_result(self, res: Result, lang: str):
        msg = res.render(lang)
        self._reply(msg, res.ok, lang, speak="" if res.data.get("silent") else res.render_spoken(lang), answer=res.answer or not res.ok)

    def handle_text(self, text: str, source: str = "text", *, generation: int | None = None) -> dict:
        generation = self._stop_generation if generation is None else generation
        if generation != self._stop_generation:
            return {"ok": False, "cancelled": True}
        text = (text or "").strip()
        if not text:
            return {"ok": False}
        wake = [*self.settings["wake_words"], "jarwis"]
        self.bus.emit("transcript", text=text, source=source)
        detected = detect_language(text)
        lang = self.reply_lang(detected)

        t0 = time.perf_counter()
        self.context["last_source"] = source

        if source != "api" and self.context.get("teach_demo") and normalize_text(text) in DONE_WORDS:         # "done" ends a demonstration
            return self.conv.finish_demo()

        # Explicit emergency/stop controls must never be swallowed as an answer to a question.
        early = parser.parse(text, wake_words=wake, allow_fuzzy=False)
        if early and early.intent in ("assistant.stop", "record.stop", "stream.stop", "translate.stop"):
            if early.intent == "assistant.stop":
                busy = self._run_lock.locked() or bool(self.question or self.pending)
                self.abort()
                self._reply(st.t("r.stopped" if busy else "r.nothing_running", lang), True, lang)
                return {"ok": True, "stopped": True}
            if source != "api":
                self.question = None
                self.pending = None

        if source == "api":
            # The loopback console cannot answer local approval or question prompts.
            # Dispatch only an explicit side-effect-limited command with no follow-up.
            if not early or early.intent not in {"info.time", "info.date", "info.calc", "assistant.about", "system.battery", "system.stats"}:
                return {"ok": False, "message": "Use the local Sutradhar window for this command."}
            with self._run_lock:
                if not self._begin_run(generation):
                    return {"ok": False, "cancelled": True}
                result = self._run_step(early, lang)
                return {"ok": result.ok, "message": result.render(lang)}

        # 0. a follow-up question (which folder? which recorder?) gets the next utterance
        q = self.question
        if q and q.kind == "teach":
            from .conversation import smalltalk
            if smalltalk(text, lang) or (early and early.intent in ("assistant.help", "translate.live", "translate.screen")):
                self.question = q = None
                self.bus.emit("cancelled")
        if q:
            if time.time() - q.ts > QUESTION_TTL:
                self.question = None
            else:
                if st.yes_no(text) is False and not any(v in ("no", "__no__") for _, v in q.choices):
                    self.answer("__cancel__", lang)
                    return {"ok": True, "cancelled": True}
                val = self._match_choice(q, text) if q.choices else None
                if val is None and q.free_text:
                    val = text
                if val is not None:
                    if q.kind == "confirm" and source in {"voice", "wake"} and st.yes_no(text) is not False:
                        return {"ok": False, "message": "Approve this action on screen or type your choice."}
                    return self.answer(val, lang)
                if q.choices:                                     # not an answer -> treat as a new command
                    self.question = None

        # 1. a pending question gets first claim on yes / no
        pending = self.pending
        if pending:
            if time.time() - pending["ts"] > CONFIRM_TTL:
                self.pending = None
                self._reply(st.t("m.confirm_expired", lang), False, lang)
            else:
                yn = st.yes_no(text)
                if yn is not None:
                    if yn and source in {"voice", "wake"} and (pending["source"] == "wake" or any(c.risk == "high" or c.source == "llm" for c in pending["plan"])):
                        message = "Approve this wake-triggered command on screen or type yes."
                        self._reply(message, False, lang)
                        return {"ok": False, "pending": True, "message": message}
                    result = self.confirm(yn, lang) or {"ok": False}
                    return {**result, "confirmed": yn}
                self.pending = None

        from .conversation import smalltalk
        small = smalltalk(text, lang)
        if small:
            self._reply(small, True, lang, answer=True)
            if not self._run_lock.locked():
                self.set_state("idle")
            return {"ok": True, "message": small}

        contracts = []
        # Explicit task mode bypasses broad keyword and fuzzy matches.
        import re
        task = re.match(r"^(?:do task|automate|execute task)\s*:\s*(.+)$", text, re.I | re.S)
        hit = None if task else self.learn.lookup(text)                             # things you taught me ("when I say X, do Y") come first
        if hit:
            steps = hit.get("steps") or [{"intent": hit["intent"], "slots": hit.get("slots", {})}]
            contracts = [Contract(x["intent"], dict(x.get("slots", {})), 0.95, detect_language(text), text,
                                  parser._risk(x["intent"]), "learned") for x in steps]
        if not contracts and not task:
            contracts = parser.parse_compound(text, wake_words=wake, last_app=self.context.get("last_app"))
        if not contracts and not task:
            cached = self.memory.recall_fast(text, wake_words=wake)
            if cached:
                contracts = [Contract(x["intent"], dict(x.get("slots", {})), 0.95, detected, text,
                                      parser._risk(x["intent"]), "memory") for x in cached]

        # 2. stop is special: it must work *while* something is running
        if contracts and contracts[0].intent == "assistant.stop":
            busy = self._run_lock.locked()
            self.abort()
            self._reply(st.t("r.stopped" if busy else "r.nothing_running", lang), True, lang)
            return {"ok": True, "stopped": True}

        with self._run_lock:
            if not self._begin_run(generation):
                return {"ok": False, "cancelled": True}
            self.set_state("processing")
            if task:
                contracts = self._llm_plan(task.group(1))
                if not contracts:
                    msg = ("No validated plan was produced. Check Ollama and its installed model in Settings; "
                           "use a specific supported command or split the goal into smaller steps. Nothing was executed.")
                    self._reply(msg, False, lang)
                    self.set_state("idle")
                    return {"ok": False, "message": msg}
            if not contracts or any(c.source == "fuzzy" for c in contracts):
                from .conversation import smalltalk
                small = smalltalk(text, lang)
                if small:
                    self._reply(small, True, lang, answer=True)
                    self.set_state("idle")
                    return {"ok": True, "message": small}
            if not contracts:
                contracts = self.conv.infer_action(text, lang)
            if not contracts:
                example = self.learn.suggest(text)
                if example:
                    contracts = [Contract(s["intent"], dict(s.get("slots", {})), 0.65, detected, text,
                                          parser._risk(s["intent"]), "example") for s in example.get("steps") or [example]]
            if not contracts:
                contracts = self._llm_plan(text)
            if self.abort_event.is_set():
                self.set_state("idle")
                return {"ok": False, "cancelled": True}
            if not contracts:
                r = self.conv.handle_unknown(text, lang)
                if r and "contracts" in r:
                    contracts = r["contracts"]
                elif r:
                    return r
            if not contracts:
                return self._not_understood(text, lang)
            for c in contracts:
                if c.intent == "assistant.repeat":
                    if not self.last_plan:
                        self._reply(st.t("r.repeat_none", lang), False, lang)
                        self.set_state("idle")
                        return {"ok": False}
                    contracts = self.last_plan
                    break
            for contract in contracts:
                if contract.intent == "translate.live":
                    contract.slots.setdefault("lang", self.settings["translate_target"])
            lang = self.reply_lang(contracts[0].lang)
            echoes = [{l: st.echo(c.intent, c.slots, l) for l in st.LANG_CODES} for c in contracts]
            conf = min(c.confidence for c in contracts)
            high = any(c.risk == "high" for c in contracts)
            # A direct message gets its approval after the actual chat is identified.
            wake_approval = source == "wake" and any(c.intent not in WAKE_WITHOUT_CONFIRMATION for c in contracts)
            need = wake_approval or high or conf < self.settings["confirm_threshold"] or any(c.source in ("llm", "example", "concept", "fuzzy") for c in contracts)
            self.bus.emit("contract", contracts=[c.to_dict() for c in contracts], echoes=echoes,
                          confidence=conf, needs_confirm=need, lang=lang)
            if need:
                echo_text = " → ".join(e[lang] for e in echoes)
                with self._stop_lock:
                    cancelled = generation != self._stop_generation
                    if not cancelled:
                        self.pending = {"plan": contracts, "lang": lang, "ts": time.time(), "source": source, "raw": text,
                                        "target": (win.foreground_info(os.getpid()) or self.context.get("last_fg")) if win.IS_WIN else None}
                if cancelled:
                    self.set_state("idle")
                    return {"ok": False, "cancelled": True}
                msg = st.t("m.confirm_high" if high else "m.confirm", lang, echo=echo_text)
                if wake_approval:
                    msg += " Approve on screen or type yes."
                self.bus.emit("confirm", message=msg, risk="high" if high else "low", lang=lang)
                self.speak(msg, lang)
                self.set_state("idle")
                return {"ok": True, "pending": True}
            res = self._execute(contracts, lang, source, text, t0)
            self._after_run(contracts, res)
            return res

    # ------------------------------------------------------------------ internals
    def _llm_plan(self, text: str) -> list[Contract]:
        s = self.settings
        if not s["ollama_enabled"]:
            return []
        ollama_up = llm.available(s["ollama_url"])
        allow_online = bool(s.get("cloud_ai")) and self.is_online() and not os.environ.get("PYTEST_CURRENT_TEST")
        if not ollama_up and not allow_online:
            return []
        catalog = {n: sorted({k for k in parser._slot_names(n)}) for n in CATALOG if n not in ("assistant.stop", "shell.run", "system.shutdown", "system.restart", "window.close_all", "window.close_except", "macro.run", "learn.teach", "desktop.invoke", "system.recycle_empty") and not n.startswith("assistant.")}
        mem_summary = ""
        steps = llm.plan(s["ollama_url"], s["ollama_model"], text, catalog,
                         memory_summary=mem_summary, online=allow_online, try_ollama=ollama_up)
        out = []
        if not isinstance(steps, list) or not 1 <= len(steps) <= 6:
            return []
        import inspect
        for step in steps:
            if not isinstance(step, dict):
                return []
            name, slots = step.get("intent"), step.get("slots", {})
            if not isinstance(name, str) or name not in catalog or name not in skills_base.REGISTRY:
                return []
            if not isinstance(slots, dict) or not slots.keys() <= set(catalog[name]) or any(type(v) not in (str, int, float) or (isinstance(v,str) and len(v)>4000) for v in slots.values()):
                return []
            try:
                inspect.signature(skills_base.REGISTRY[name].fn).bind(None, **slots)
            except TypeError:
                return []
            out.append(Contract(name, slots, 0.6, detect_language(text), text, parser._risk(name), "llm"))
        return out

    def _not_understood(self, text: str, lang: str) -> dict:
        message = st.t("m.command_hint", lang)
        self._log(text, None, False, message)
        self._reply(message, False, lang, answer=True)
        self.set_state("idle")
        return {"ok": False, "message": message}

    def _execute_quiet(self, plan, lang, reply: bool = True):
        """Run steps without plan/countdown UI (habit offers, teach-by-correction). Stops at the first failure."""
        res = None
        for c in plan:
            if self.abort_event.is_set():
                return Result(False, "m.aborted")
            if parser.risk_of(c.intent) == "high" or c.risk == "high":
                return Result(False, text="Run this action as a separate command and approve it locally.")
            if c.risk == "medium" and not self._countdown(lang):
                return Result(False, "m.aborted")
            res = self._run_step(c, lang)
            self.learn.record(c.intent, c.slots, res.ok)
            if reply or not res.ok:
                self._reply(res.render(lang), res.ok, lang, speak="" if res.data.get("silent") else res.render_spoken(lang), answer=res.answer or not res.ok)
            if not res.ok or res.asking or self.abort_event.is_set():
                break
        return res

    def _execute(self, plan: list[Contract], lang: str, source: str, raw: str, t0: float | None = None) -> dict:
        self.set_state("executing")
        n = len(plan)
        self.bus.emit("plan", steps=[{"echo": st.echo(c.intent, c.slots, lang), "risk": c.risk} for c in plan])
        all_ok, last_msg = True, ""
        opened_app = None
        for i, c in enumerate(plan):
            if self.abort_event.is_set():
                all_ok = False
                break
            self.bus.emit("step", i=i, n=n, status="running")
            target = None
            if win.IS_WIN and (c.intent.startswith("input.") or c.intent in FOREGROUND_ACTIONS):
                if opened_app:
                    target = self._wait_for_app(opened_app)
                    if target is None:
                        last_msg = st.t("m.aborted", lang) if self.abort_event.is_set() else st.t(
                            "r.fail", lang, why=f"{opened_app['en']} did not become the foreground window")
                        status = "aborted" if self.abort_event.is_set() else "failed"
                        self.bus.emit("step", i=i, n=n, status=status)
                        self._reply(last_msg, False, lang)
                        self._log(raw, c, False, last_msg)
                        all_ok = False
                        break
                else:
                    target = win.foreground_info(os.getpid()) or self.context.get("last_fg")
            # Ghost Run only guards *voice* commands: if you typed or clicked it, you meant it.
            if c.risk == "medium" and source in ("voice", "wake", "api") and not self._countdown(lang):
                self.bus.emit("step", i=i, n=n, status="aborted")
                self._reply(st.t("m.aborted", lang), False, lang)
                all_ok = False
                break
            if self.abort_event.is_set():
                self.bus.emit("step", i=i, n=n, status="aborted")
                all_ok = False
                break
            res = self._run_step(c, lang, target=target)
            opened_app = lx.APPS.get(c.slots.get("app")) if c.intent == "app.open" else None
            last_msg = res.render(lang)
            self.bus.emit("step", i=i, n=n, status="waiting" if res.asking else ("done" if res.ok else "failed"))
            ms = int(((time.perf_counter() - t0) * 1000) if t0 else 0) + int(self.context.get("stt_ms", 0))
            if not res.asking:
                self._reply(last_msg, res.ok, lang,
                            speak="" if source == "system_button" or res.data.get("silent") else res.render_spoken(lang),
                            answer=res.answer or not res.ok)
            self._log(raw, c, res.ok, last_msg, ms)
            self.learn.record(c.intent, c.slots, res.ok and not res.asking)
            if not res.ok or res.asking or self.abort_event.is_set():
                all_ok = all_ok and res.ok and not self.abort_event.is_set()
                if res.asking and i < n - 1:
                    self.bus.emit("result", ok=False, message=f"Paused at step {i+1}. The remaining {n-i-1} step(s) have not run. Complete this prompt and request the remaining steps separately.", lang=lang)
                break
        if all_ok and not self.question and plan and plan[0].intent != "assistant.repeat":
            self.last_plan = plan
        if not self.question and plan and plan[0].intent != "assistant.repeat":
            self.memory.record_task(raw, plan, all_ok, last_msg, wake_words=self.settings["wake_words"])
        self.context["stt_ms"] = 0
        self.bus.emit("done", ok=all_ok and not self.question)
        self.set_state("idle")
        return {"ok": all_ok, "message": last_msg, **({"asking": True} if self.question else {})}

    def _wait_for_app(self, app: dict) -> dict | None:
        processes = {name.casefold() for name in app["proc"]}
        deadline = time.monotonic() + 4
        while not self.abort_event.is_set():
            current = win.foreground_info(os.getpid())
            if current and current["proc"].casefold() in processes:
                return current
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            self.abort_event.wait(min(0.075, remaining))
        return None

    def _after_run(self, plan: list[Contract], res: dict):
        """Habit Memory: after a successful action, maybe offer the thing you usually do next."""
        if not (res.get("ok") and self.learn.enabled and self.learn.may_suggest() and not self.question):
            return
        sig = signature(plan[-1].intent, plan[-1].slots)
        nxt = self.learn.predict_next(sig) if sig else None
        if nxt:
            self.offer_habit(nxt[0], f"{sig}>{nxt[0]}", reason="next")

    def offer_habit(self, sig: str, snooze_key: str, reason: str = "time") -> bool:
        intent, _, key = sig.partition("|")
        slots = {HABIT_SLOT[intent]: key} if HABIT_SLOT.get(intent) else {}
        lang = self.reply_lang("en")
        self.learn.mark_suggested()
        echo = st.echo(intent, slots, lang)
        choices = [(st.t("ui.yes", lang), "yes"), (st.t("ui.not_now", lang), "no"), (st.t("ui.never_suggest", lang), "never")]

        def handle(value):
            if value == "yes":
                return self._execute_quiet([Contract(intent, slots, 1.0, lang, "", parser._risk(intent), "habit")], lang)
            self.learn.snooze_for(snooze_key, 7 if value == "no" else 90)
            return Result(True, "r.done")
        self.ask("m.habit_offer", choices, handle, "habit", lang=lang, echo=echo, why=st.t(f"m.habit_{reason}", lang))
        self._reply(self.question.prompt, True, lang, speak="", answer=False)
        return True

    def habit_tick(self):
        """Called every minute by the app: offers a time-of-day habit if one is due."""
        if self.state != "idle" or self.question or self.pending or not self.learn.may_suggest():
            return
        h = self.learn.habit_now()
        if h:
            self.offer_habit(h[0], h[0], "time")

    def _countdown(self, lang: str) -> bool:
        """Ghost Run: a short, announced, abortable pause before anything that moves the mouse,
        types or closes things.  Returns False if the user said stop."""
        delay = float(self.settings["ghost_delay"])
        end = time.monotonic() + delay
        while delay > 0 and time.monotonic() < end:
            self.bus.emit("countdown", remaining=max(0.0, end - time.monotonic()), total=delay)
            if self.abort_event.wait(0.1):
                return False
        self.bus.emit("countdown", remaining=0.0, total=delay)
        return not self.abort_event.is_set()

    def _run_step(self, c: Contract, lang: str, *, target: dict | None = None) -> Result:
        spec = skills_base.REGISTRY.get(c.intent)
        if spec is None:
            return Result(False, "m.skill_missing")
        if spec.online and not self.is_online():
            return Result(False, "r.offline_needed")
        try:
            hwnd, xy = None, None
            targeted = c.intent.startswith("input.") or c.intent in FOREGROUND_ACTIONS
            if win.IS_WIN and targeted:
                external = win.foreground_info(os.getpid())
                target = target or external or self.context.get("last_fg")
                if target and external and (external["hwnd"], external["pid"]) != (target["hwnd"], target["pid"]):
                    return Result(False, "r.fail", {"why": "The target window lost focus"})
                if not win.restore_external_focus(target, os.getpid()):
                    return Result(False, "r.fail", {"why": "Select the target application first; Windows denied focus"})
                if external is None and c.intent in ("input.click", "input.scroll"):
                    xy = self.context.get("last_cursor")
                    last = self.context.get("last_fg") or {}
                    if xy is None or not target or last.get("hwnd") != target.get("hwnd") or last.get("pid") != target.get("pid"):
                        return Result(False, "r.fail", {"why": "Move your pointer over the target application first"})
                hwnd = (target or {}).get("hwnd")
                if not hwnd or win.hwnd_foreground() != hwnd:
                    return Result(False, "r.fail", {"why": "The target window lost focus"})
            ctx = Ctx(self, lang, self.abort_event, input_target=hwnd, input_cursor=xy)
            return spec.fn(ctx, **c.slots)
        except TypeError as exc:                      # missing / unexpected slots from an LLM plan
            log.warning("bad slots for %s: %s", c.intent, exc)
            return Result(False, "m.error", {"why": "bad arguments"})
        except Exception as exc:
            log.exception("skill %s crashed", c.intent)
            return Result(False, "m.error", {"why": f"{type(exc).__name__}: {exc}"})

    def _reply(self, message: str, ok: bool, lang: str, speak: str | None = None, answer: bool = True):
        self.bus.emit("result", ok=ok, message=message, lang=lang)
        self.speak(message if speak is None else speak, lang, answer, ok)

    def _log(self, raw: str, c: Contract | None, ok: bool, message: str, ms: int = 0):
        entry = {"ts": time.time(), "raw": raw, "intent": c.intent if c else None,
                 "conf": round(c.confidence, 2) if c else 0, "ok": ok, "msg": message, "ms": ms}
        self.store.history.add(entry)
        self.bus.emit("history", entry=entry)
