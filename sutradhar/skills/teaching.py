"""Teach Sutradhar a new command in words: "when I say good night, close all windows and lock the computer"."""
from __future__ import annotations

from ..nlu import parser
from .base import Ctx, fail, ok, skill


@skill("learn.teach")
def learn_teach(ctx: Ctx, phrase: str, actions: str, **_):
    e = ctx.engine
    contracts = parser.parse_compound(actions, wake_words=e.settings["wake_words"], last_app=e.context.get("last_app"))
    if not contracts:
        return fail("r.teach_unparsed", actions=actions)
    e.learn.teach(phrase, steps=[{"intent": c.intent, "slots": c.slots} for c in contracts], explicit=True)
    return ok("m.taught", answer=True, phrase=phrase)


@skill("learn.list_phrases")
def list_phrases(ctx, **_):
    from ..i18n.strings import echo
    from .base import say
    records = ctx.engine.learn.phrases
    latest = sorted(records.data.items(), key=lambda item: item[1].get("ts", 0), reverse=True)
    lines = []
    for phrase, row in latest[:10]:
        steps = row.get("steps") or [row]
        actions = " → ".join(echo(s["intent"], s.get("slots", {}), ctx.lang) for s in steps)
        lines.append(f"{phrase} → {actions}")
    if not lines:
        return say("No saved phrases yet. Try: when I say writing time, open Notepad.")
    return say("\n".join(lines))


@skill("learn.start")
def start_teaching(ctx, **_):
    return ctx.ask("q.learn_phrase", [], lambda phrase: ctx.engine.conv.teach_menu(phrase, ctx.lang),
                   "phrase", free_text=True)
