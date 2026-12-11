"""Memory skills: recall last task, show remembered context & facts, remember custom notes/aliases, clear memory."""
from __future__ import annotations

from .base import Ctx, ok, say, skill


@skill("memory.last")
def memory_last(ctx: Ctx, **_):
    mem = ctx.engine.memory
    lt = mem.last_task_info()
    if not lt:
        return say("We haven't run any tasks yet in this session — tell me what you'd like to do!")
    recent = mem.recent(5)
    lines = [f"Last task: “{lt.get('raw', '')}” → {lt.get('summary') or lt.get('intent', '')}"]
    if len(recent) > 1:
        prev = " → ".join(f"“{t.get('raw', '')}”" for t in recent[:-1])
        lines.append(f"Earlier: {prev}")
    w = mem.working
    ctx_bits = []
    if w.get("last_app"):
        ctx_bits.append(f"Active app: {w['last_app']}")
    if w.get("last_code_file"):
        from pathlib import Path
        ctx_bits.append(f"Last file: {Path(w['last_code_file']).name}")
    if ctx.settings.get("workspace"):
        ctx_bits.append(f"Workspace: {ctx.settings['workspace']}")
    if ctx_bits:
        lines.append(" · ".join(ctx_bits))
    return say("\n".join(lines))


@skill("memory.show")
def memory_show(ctx: Ctx, **_):
    mem = ctx.engine.memory
    parts = []
    w = mem.working
    if w.get("last_task"):
        parts.append(f"Last task: “{w['last_task'].get('raw', '')}”")
    if w.get("last_app"):
        parts.append(f"Last app: {w['last_app']}")
    if ctx.settings.get("workspace"):
        parts.append(f"Project folder: {ctx.settings['workspace']}")
    if w.get("last_code_file"):
        from pathlib import Path
        parts.append(f"Last code file: {Path(w['last_code_file']).name}")
    if w.get("last_contact"):
        parts.append(f"Last contact: {w['last_contact']}")
    facts = mem.data.get("facts") or {}
    if facts:
        parts.append("Remembered facts: " + "; ".join(f"{k} = {v}" for k, v in list(facts.items())[-8:]))
    cached = len(mem.data.get("fast_cache") or {})
    taught = len(ctx.engine.learn.phrases.data or {})
    parts.append(f"Fast-recall shortcuts: {cached} · Taught phrases: {taught}")
    return say("\n".join(parts) if parts else "Memory is empty right now.")


@skill("memory.remember")
def memory_remember(ctx: Ctx, fact: str, **_):
    import re
    clean = (fact or "").strip()
    if not clean:
        return say("Tell me what you'd like me to remember.", ok=False)
    # Check if user is saving a contact/nickname like "mammi's number is 9876543210" or "mammi is Mom"
    m_num = re.match(r"^(?:my\s+)?(.+?)(?:'s|s)?\s+(?:number|phone(?:\s+number)?)\s+(?:is|=|:)\s+(.+)$", clean, re.I)
    if m_num:
        from ..nlu.parser import parse_phone
        from .messaging import add_contact
        name, num_raw = m_num.group(1).strip(), m_num.group(2).strip()
        phone = parse_phone(num_raw)
        if phone:
            saved_phone = add_contact(ctx.settings, name, phone)
            ctx.engine.memory.remember(f"{name} number is {saved_phone}")
            return say(f"Got it! I saved {name}'s number ({saved_phone}) in your contacts and memory.")
    k, v = ctx.engine.memory.remember(clean)
    return say(f"Remembered: {k} → {v}.")


@skill("memory.forget")
def memory_forget(ctx: Ctx, **_):
    ctx.engine.memory.clear()
    ctx.engine.context.pop("last_app", None)
    ctx.engine.context.pop("last_code_file", None)
    return ok("r.memory_cleared", answer=True)
