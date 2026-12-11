"""Local-AI skills (Ollama), assistant meta-commands and the opt-in shell."""
from __future__ import annotations

import re
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path

from ..core import llm
from ..i18n.strings import LANG_LABEL
from ..platform_win import win
from .base import Ctx, fail, ok, say, skill

@skill("llm.ask")
def ask(ctx: Ctx, question: str, **_):
    s = ctx.settings
    if s["ollama_enabled"]:
        lang = {"en": "English", "hi": "Hindi", "mr": "Marathi"}[ctx.lang]
        mem = ctx.engine.memory.summary_text() if hasattr(ctx.engine, "memory") else ""
        sys_prompt = f"Answer warmly and briefly (max 3 sentences) in {lang}."
        if mem:
            sys_prompt += f" Recent desktop context: {mem}."
        try:
            ans = llm.smart_generate(s["ollama_url"], s["ollama_model"], question, sys_prompt,
                                     online=bool(s.get("cloud_ai")) and ctx.online, timeout=45)
            if ans:
                return say(ans)
        except Exception:
            pass
    return say("I'm currently offline and no local Ollama model is running. Connect to the internet or start Ollama, or say 'search the web for ...'.", ok=False)


@skill("shell.run")
def shell(ctx: Ctx, cmd: str, **_):
    if not ctx.settings["allow_shell"]:
        return fail("r.shell_off")
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30, **win._NOWIN)
    return ok("r.shell_out", out=((p.stdout or p.stderr) or "").strip()[:300])


@skill("assistant.help")
def a_help(ctx: Ctx, **_):
    ctx.bus.emit("show_commands")
    return ok("r.help", answer=True)


@skill("assistant.language")
def a_lang(ctx: Ctx, lang: str, **_):
    ctx.settings["ui_lang"] = lang
    ctx.engine.set_reply_lang(lang)
    return ok("r.lang_set", lang=LANG_LABEL[lang])


@skill("assistant.greet")
def a_greet(ctx: Ctx, **_):
    return say(ctx.engine.persona.greeting(ctx.lang))


@skill("assistant.thanks")
def a_thanks(ctx: Ctx, **_):
    return ok("r.thanks")


@skill("assistant.about")
def a_about(ctx: Ctx, **_):
    return ok("r.about", answer=True)


@skill("assistant.quit")
def a_quit(ctx: Ctx, **_):
    ctx.bus.emit("quit_request")
    return ok("r.quitting")


@skill("assistant.voice")
def a_voice(ctx: Ctx, gender: str, **_):
    from ..i18n.strings import localized_slots
    ctx.settings["voice_gender"] = gender
    return ok("r.voice_set", gender=localized_slots({"gender": gender}, ctx.lang)["gender"])


@skill("assistant.mic_test")
def mic_test(ctx: Ctx, **_):
    if not hasattr(ctx.engine, "voice_service"):
        return fail("r.fail", why="Microphone service unavailable")
    from ..i18n.strings import t
    ctx.bus.emit("notify", title="Microphone test", message=t("r.mic_test", ctx.lang))
    ctx.engine.voice_service.test_microphone()
    from .base import Result
    return Result(True, text=t("r.mic_test", ctx.lang), data={"silent": True})

@skill("assistant.voice_test")
def voice_test(ctx: Ctx, **_):
    speaker = getattr(ctx.engine, "speaker_obj", None)
    if not speaker:
        return fail("r.fail", why="Voice service unavailable")
    from ..i18n.strings import t
    speaker.speak(t("r.voice_test", ctx.lang), ctx.lang)
    # Avoid the ordinary speech pipeline restarting the explicit voice test.
    from .base import Result
    return Result(True, "r.voice_test", answer=True, data={"silent": True})
