"""What to do when the words match no command: chat, infer, or *learn*.

1. small talk (offline rules)           2. local-AI planner / chat (if Ollama is running)
3. meaning inference (concept table)    4. teach me: reword it, show me once, or pick what you meant
Whatever you teach is remembered in all three languages and works the next time.
"""
from __future__ import annotations

import random
import re
import time

from rapidfuzz import fuzz

from ..i18n import strings as st
from ..i18n.normalize import detect_language, normalize
from ..nlu import concepts, parser
from ..nlu.parser import Contract
from ..skills.base import Result
from . import llm

SMALLTALK = [
    (["how are you", "how are you doing", "how ae you", "how r u", "how are u", "kaise ho", "कैसे हो", "कैसी हो", "तुम कैसे हो", "कसा आहेस", "कसे आहात", "तू कसा आहेस"],
     {"en": ["Doing great, thanks for asking! What shall we do?", "All good here. Ready when you are."],
      "hi": ["मैं बढ़िया हूँ, पूछने के लिए शुक्रिया! अब बताइए, क्या करें?", "सब बढ़िया। आप बताइए।"],
      "mr": ["मी मस्त आहे, विचारल्याबद्दल धन्यवाद! सांगा, काय करायचे?", "सगळे छान. तुम्ही सांगा."]}),
    (["what's up", "whats up", "kya haal hai", "क्या हाल है", "क्या चल रहा है", "काय चाललंय", "काय म्हणतोस"],
     {"en": ["Just keeping your desktop in order. What's on your mind?"], "hi": ["बस आपके डेस्कटॉप की देखभाल। आप बताइए?"], "mr": ["तुमचा डेस्कटॉप सांभाळतोय. तुम्ही सांगा?"]}),
    (["are you an ai", "are you a robot", "are you real", "तुम रोबोट हो", "क्या तुम एआई हो", "तू रोबोट आहेस का", "तू एआय आहेस का"],
     {"en": ["I'm an AI that lives on your desktop — I can't see anything you don't ask me to."], "hi": ["मैं आपके डेस्कटॉप पर रहने वाला AI हूँ — जो आप न कहें, वह मैं नहीं देखता।"], "mr": ["मी तुमच्या डेस्कटॉपवर राहणारा AI आहे — तुम्ही सांगितल्याशिवाय मी काही पाहत नाही."]}),
    (["who made you", "who created you", "who built you", "तुम्हें किसने बनाया", "तुला कुणी बनवलं", "तुला कोणी बनवले"],
     {"en": ["You did — I was built for you, and I keep learning from what you teach me."], "hi": ["आपने — मुझे आपके लिए बनाया गया है, और मैं आपसे सीखता रहता हूँ।"], "mr": ["तुम्ही — मला तुमच्यासाठी बनवले आहे, आणि मी तुमच्याकडून शिकत राहतो."]}),
    (["i'm bored", "im bored", "i am bored", "मैं बोर हो रहा हूँ", "बोर हो रहा", "कंटाळा आला", "मला कंटाळा आलाय"],
     {"en": ["Let's fix that — want some music, a game, or a joke?"], "hi": ["चलिए इसे ठीक करते हैं — गाना, गेम या जोक?"], "mr": ["चला ते ठीक करू — गाणे, गेम की विनोद?"]}),
    (["sorry", "my bad", "माफ़ करना", "सॉरी", "माफ कर"],
     {"en": ["No problem at all."], "hi": ["कोई बात नहीं।"], "mr": ["काही हरकत नाही."]}),
    (["good night", "शुभ रात्रि", "शुभ रात्री", "gn"],
     {"en": ["Good night! I'll keep an eye on things."], "hi": ["शुभ रात्रि! मैं यहीं हूँ।"], "mr": ["शुभ रात्री! मी इथेच आहे."]}),
    (["i love you", "love you", "मैं तुमसे प्यार करता हूँ", "आई लव यू"],
     {"en": ["That's kind of you! I'm glad to help."], "hi": ["आपका बहुत शुक्रिया! मदद करके मुझे ख़ुशी होती है।"], "mr": ["खूप छान वाटले! मदत करायला मला आवडते."]}),
]
DONE_WORDS = {normalize(w) for w in ("done", "finished", "that's it", "stop", "हो गया", "बस", "पूरा हुआ", "खत्म", "झाले", "झालं", "संपले", "बस झाले")}


def smalltalk(text: str, lang: str) -> str | None:
    n = normalize(text)
    # Strip conversational salutations, never a search/action prefix.
    import re
    n = re.sub(r"^(?:(?:hey|hi|hello|jarvis|jarwis|sutra|sutradhar)\s+)+", "", n)
    for keys, replies in SMALLTALK:
        if any(fuzz.ratio(n, normalize(k)) >= 86 for k in keys):
            return random.choice(replies.get(lang) or replies["en"])
    return None


class Conversation:
    def __init__(self, engine):
        self.e = engine
        self.history: list[tuple[str, str]] = []                  # (role, text) for the local-AI chat

    # ------------------------------------------------------------------ entry
    def handle_unknown(self, text: str, lang: str) -> dict | None:
        e = self.e
        reply = smalltalk(text, lang)
        if reply:
            e._reply(reply, True, lang, answer=True)
            e.set_state("idle")
            return {"ok": True, "message": reply}
        chat = self.chat(text, lang)
        if chat:
            e._reply(chat, True, lang, answer=True)
            e.set_state("idle")
            return {"ok": True, "message": chat}
        return None

    def infer_action(self, text, lang):
        e = self.e
        clean = text.strip().rstrip("?")
        file_request = re.fullmatch(
            r"(?:please\s+)?(?:track down|locate|look for|dig up)\s+(?:my |the )?(?:file |document )?(.+?)(?:\s+in\s+(.+))?",
            clean, re.IGNORECASE)
        if file_request:
            query, location = file_request.groups()
            slots = {"query": query, "location": location or "my files"}
            return [Contract("file.find", slots, 0.65, lang, text, "low", "concept")]

        # Follow-up awareness: if VS Code was just opened and user asks to write a program/code without repeating "code"
        mem_working = e.memory.working if hasattr(e, "memory") else {}
        last_app = e.context.get("last_app") or mem_working.get("last_app")
        if last_app == "vscode":
            m_prog = re.fullmatch(
                r"(?:now\s+)?(?:write|make|create|generate)\s+(?:a\s+|an\s+)?(?:program|code|script|function)\s+(?:for|to|of|on|about)\s+(.+)",
                clean, re.IGNORECASE)
            if m_prog:
                prog_lang = e.context.get("last_language") or mem_working.get("last_language") or "python"
                return [Contract("code.generate", {"prompt": m_prog.group(1).strip(), "language": prog_lang},
                                 0.90, lang, text, "low", "context")]

        # "open notepad and write ..." or "write a leave application in notepad"
        m_np = re.fullmatch(
            r"(?:open\s+notepad\s+and\s+)?write\s+(?:a\s+|an\s+)?(.+?)\s+in\s+notepad",
            clean, re.IGNORECASE)
        if m_np:
            topic = m_np.group(1).strip()
            return [
                Contract("app.open", {"app": "notepad"}, 0.90, lang, text, "low", "context"),
                Contract("input.type", {"text": topic}, 0.88, lang, text, "medium", "context"),
            ]

        guess = concepts.infer(text)
        if guess:                                                  # meaning inference -> propose, then remember
            return [Contract(guess[0], {}, guess[1], detect_language(text), text, parser._risk(guess[0]), "concept")]
        return []

    def chat(self, text: str, lang: str) -> str | None:
        import os
        s = self.e.settings
        if not s["ollama_enabled"]:
            return None
        ollama_up = llm.available(s["ollama_url"])
        is_test = bool(os.environ.get("PYTEST_CURRENT_TEST"))
        # Only fall back to free online chat for genuine conversational queries (not broken command typos)
        n = normalize(text)
        looks_conversational = bool(re.match(
            r"^(?:who|what|why|when|where|how|can you|could you|will you|do you|are you|tell me|explain|hi|hey|hello)\b",
            n,
        )) or text.strip().endswith("?")
        if not ollama_up and (is_test or not self.e.is_online() or not looks_conversational):
            return None
        who = f" The user's name is {s['user_name']}." if s["user_name"] else ""
        mem = self.e.memory.summary_text() if hasattr(self.e, "memory") else ""
        mem_note = f" Current desktop memory: {mem}." if mem else ""
        language = {"en": "English", "hi": "Hindi", "mr": "Marathi"}[lang]
        system = ("You are Sutradhar, a warm, friendly, helpful desktop AI assistant for a Windows PC. Reply in " + language +
                  " in at most two short natural sentences, like a helpful friend talking. You can open apps, control volume and windows, "
                  "write and run code in VS Code, send WhatsApp messages, take screenshots, and manage files." + who + mem_note)
        convo = "\n".join(f"{r}: {t}" for r, t in self.history[-6:]) + f"\nUser: {text}\nAssistant:"
        try:
            if ollama_up:
                out = llm.generate(s["ollama_url"], s["ollama_model"], convo, system, timeout=40)
            else:
                # Cloud sees only the current prompt; memory/history/name stay local.
                out = llm.smart_generate(s["ollama_url"], s["ollama_model"], text,
                                         f"Reply in {language} in at most two sentences.",
                                         online=bool(s.get("cloud_ai")) and self.e.is_online(), timeout=20, try_ollama=False)
        except Exception:
            return None
        out = re.sub(r"^(Assistant:)\s*", "", (out or "").strip())
        if out:
            self.history += [("User", text), ("Assistant", out)]
        return out or None

    # ------------------------------------------------------------------ teaching
    def teach_menu(self, text: str, lang: str):
        e = self.e
        cands = parser.slotless_candidates(text, lang if lang in ("en", "hi", "mr") else "en", 3)
        choices = [(st.echo(i, {}, lang), i) for i, _ in cands]
        choices += [(st.t("ui.reword", lang), "__reword__"), (st.t("ui.demo", lang), "__demo__"),
                    (st.t("ui.search_web", lang), "__web__"), (st.t("ui.never_mind", lang), "__cancel__")]

        def handle(value: str) -> Result:
            return self._teach_answer(text, value, lang)
        return e.ask("m.teach_menu", choices, handle, "teach", lang=lang, free_text=True, text=text)

    def _teach_answer(self, phrase: str, value: str, lang: str) -> Result:
        e = self.e
        if value == "__web__":
            import urllib.parse
            import webbrowser
            webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(phrase))
            return Result(True, "r.done")
        if value == "__reword__":
            return e.ask("m.reword_prompt", [], lambda v: self._teach_answer(phrase, v, lang), "teach", free_text=True, lang=lang)
        if value == "__demo__":
            return self.start_demo(phrase, lang)
        if value in __import__("sutradhar.nlu.intents", fromlist=["CATALOG"]).CATALOG:        # picked an existing command
            return self._run_taught([Contract(value, {}, 1.0, lang, phrase, parser._risk(value), "taught")], phrase, lang)
        contracts = parser.parse_compound(value, wake_words=e.settings["wake_words"], last_app=e.context.get("last_app"))
        if contracts:                                                # analysed the paraphrase -> learn it
            return self._run_taught(contracts, phrase, lang)
        return e.ask("m.teach_again", [(st.t("ui.demo", lang), "__demo__"), (st.t("ui.never_mind", lang), "__cancel__")],
                     lambda v: self._teach_answer(phrase, v, lang), "teach", free_text=True, lang=lang)

    def _run_taught(self, contracts, phrase, lang) -> Result:
        if any(c.risk == "high" for c in contracts):
            for c in contracts:
                c.source = "taught"
            preview = " → ".join(st.echo(c.intent, c.slots, lang) for c in contracts)
            msg = st.t("m.confirm_high", lang, echo=preview)
            self.e.pending = {"plan": contracts, "source": self.e.context.get("last_source", "text"),
                              "ts": time.time(), "raw": phrase, "lang": lang}
            self.e.bus.emit("confirm", message=msg, risk="high", lang=lang)
            self.e.speak(msg, lang)
            return Result(True, text=msg, asking=True)
        res = self.e._execute_quiet(contracts, lang, reply=False)
        if res is not None and not res.ok:
            return res
        # Save the taught phrase even when the action opens a follow-up question (e.g. contact/message confirmation)
        self.e.learn.teach(phrase, steps=[{"intent": c.intent, "slots": c.slots} for c in contracts], explicit=True)
        if res is not None and res.asking:
            return res
        return Result(True, text=st.t("m.taught", lang, phrase=phrase), answer=True)

    # demonstration: watch what the user does, bind it to the phrase
    def start_demo(self, phrase: str, lang: str) -> Result:
        e = self.e
        if e.recorder.recording:
            return Result(False, "r.fail", {"why": "already recording"})
        name = "learned_" + re.sub(r"\W+", "_", normalize(phrase))[:30] + f"_{int(time.time()) % 10000}"
        e.recorder.start(name)
        e.context["teach_demo"] = {"phrase": phrase, "name": name, "lang": lang}
        e.bus.emit("teaching", active=True)
        return Result(True, "m.demo_start", answer=True)

    def finish_demo(self) -> dict:
        e = self.e
        d = e.context.pop("teach_demo", None)
        if not d:
            return {"ok": False}
        name, n = e.recorder.stop(e.store.macro_dir)
        e.bus.emit("teaching", active=False)
        if not n:
            e.set_state("idle")
            e._reply("No actions recorded. Workflow was not learned.", False, d["lang"])
            return {"ok": False}
        e.learn.teach(d["phrase"], "macro.run", {"name": name}, explicit=True)
        msg = st.t("m.demo_saved", d["lang"], phrase=d["phrase"], n=n)
        e._reply(msg, True, d["lang"], answer=True)
        e.set_state("idle")
        return {"ok": True, "message": msg}
