"""Verified desktop-first WhatsApp actions and a local contact book."""
from __future__ import annotations

import re
import os
import urllib.parse
from pathlib import Path

from ..i18n.normalize import normalize, skeleton
from ..nlu.parser import parse_phone
from .base import Ctx, Result, fail, ok, skill


# ------------------------------------------------------------------ contacts
NATIONAL_DIGITS = 10        # digits a national number has once the country code is dropped


def normalize_phone(num: str, country: str = "91") -> str:
    d = re.sub(r"\D", "", num)
    if d.startswith("00"):
        d = d[2:]
    if num.lstrip().startswith(("+", "00")):
        return d
    if len(d) == NATIONAL_DIGITS:
        d = country + d
    elif len(d) == 11 and d.startswith("0"):
        d = country + d[1:]
    return d


def find_contact(settings, name: str) -> tuple[str, str] | None:
    book: dict = settings["contacts"] or {}
    exact = [(n, p) for n, p in book.items() if normalize(n) == normalize(name)]
    if len(exact) == 1:
        return exact[0]
    # Unique transliteration only, no fuzzy guessing. Actual chat is confirmed before sending.
    folded = [(n,p) for n,p in book.items() if skeleton(n) == skeleton(name)]
    if len(folded) == 1:
        return folded[0]
    if folded:
        return None
    # An unambiguous first-name match is allowed only with actual-recipient confirmation.
    prefix = [(n,p) for n,p in book.items() if normalize(n).startswith(normalize(name) + " ")]
    return prefix[0] if len(prefix) == 1 else None


def add_contact(settings, name: str, number: str) -> str:
    book = dict(settings["contacts"] or {})
    phone = normalize_phone(number, settings["default_country_code"])
    book[name.strip()] = phone
    settings["contacts"] = book
    return phone


def import_vcf(settings, path: str) -> int:
    """Import names + numbers from a .vcf export (Google Contacts, phone backup)."""
    n, name, tels = 0, None, []
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        u = line.upper()
        if u.startswith("FN"):
            name = line.split(":", 1)[1].strip()
        elif u.startswith("TEL"):
            tels.append(line.split(":", 1)[1].strip())
        elif u.startswith("END:VCARD"):
            if name and tels:
                add_contact(settings, name, tels[0])
                n += 1
            name, tels = None, []
    return n


def wa_url(phone: str, text: str | None, desktop: bool) -> str:
    q = f"phone={phone}" + (f"&text={urllib.parse.quote(text)}" if text else "")
    return f"whatsapp://send?{q}" if desktop else f"https://web.whatsapp.com/send?{q}"


# ------------------------------------------------------------------ verified browser actions
def _browser(ctx):
    from ..core.whatsapp_web import WhatsAppWeb
    browser = ctx.engine.context.get("wa_browser")
    if browser is None:
        if os.getenv("SUTRADHAR_WHATSAPP_BACKEND", "desktop").lower() == "web":
            browser = WhatsAppWeb(ctx.store.base / "whatsapp_profile")
        else:
            from ..core.whatsapp_desktop import WhatsAppDesktop
            browser = WhatsAppDesktop()
        ctx.engine.context["wa_browser"] = browser
    return browser


_NICKNAME_GROUPS = [
    {"mammi", "mummy", "mom", "maa", "ma", "aai", "मम्मी", "ममी", "आई", "माँ"},
    {"papa", "dad", "daddy", "baba", "पापा", "बाबा", "डॅड"},
]


def _resolve_alias_contact(ctx, contact: str) -> str:
    mem = getattr(ctx.engine, "memory", None)
    if mem:
        aliased = mem.resolve_alias(contact)
        if aliased:
            return aliased
    n = normalize(contact)
    book = ctx.settings["contacts"] or {}
    if not book:
        return contact
    for grp in _NICKNAME_GROUPS:
        if n in {normalize(x) for x in grp}:
            matches = [k for k in book if normalize(k) in {normalize(x) for x in grp}]
            if len(matches) == 1:
                return matches[0]
    return contact


def _open_verified(ctx, contact):
    browser = _browser(ctx)
    resolved = _resolve_alias_contact(ctx, contact)
    number = parse_phone(resolved)
    found = find_contact(ctx.settings, resolved) if not number else None
    phone = normalize_phone(number, ctx.settings["default_country_code"]) if number else (found[1] if found else None)
    lookup_name = contact if phone else resolved
    from ..core.whatsapp_desktop import WhatsAppDesktop
    if found and isinstance(browser, WhatsAppDesktop):
        lookup_name = found[0]
    name = browser.call(lambda abort: browser.open_chat(lookup_name, phone, abort), ctx.abort)
    mem = getattr(ctx.engine, "memory", None)
    if mem:
        mem.set_context(last_contact=name)
    return browser, name


def _assisted_offer(ctx, contact, text, error):
    from ..core.whatsapp_desktop import WhatsAppDesktop, WhatsAppAccessibilityError
    from ..core.whatsapp_web import WhatsAppError
    backend = ctx.engine.context.get("wa_browser")
    if not isinstance(error, WhatsAppAccessibilityError) or not isinstance(backend, WhatsAppDesktop) or ctx.abort.is_set():
        return Result(False, text=str(error))
    def approve(choice):
        if choice != "paste":
            return ok("m.cancelled")
        try:
            backend.call(lambda abort: backend.assisted_draft(text, abort), ctx.abort)
            return Result(True, text="Paste shortcut issued in WhatsApp. Verify the draft and recipient yourself. Not sent automatically.")
        except WhatsAppError as exc:
            return Result(False, text=str(exc))
    return ctx.ask(
        f"WhatsApp controls are inaccessible. Assisted draft for {contact}: {text}. "
        "Choose Prepare draft, then within 45 seconds switch to WhatsApp, select the correct chat, "
        "click the EMPTY message box and press Ctrl+Shift+F9, then release. "
        "This replaces your clipboard with the message and attempts to paste only. Verify it yourself; nothing will be sent automatically.",
        [("Prepare draft", "paste"), ("Cancel", "no")], approve, "choice")


@skill("whatsapp.send")
def whatsapp_send(ctx: Ctx, contact: str, text: str, **_):
    from ..core.whatsapp_web import WhatsAppError
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        return Result(False, text="Provide a non-empty message of at most 4000 characters.")
    try:
        browser, name = _open_verified(ctx, contact)
    except WhatsAppError as exc:
        return _assisted_offer(ctx, contact, text, exc)
    def approve(choice):
        if choice != "yes":
            return ok("m.cancelled")
        try:
            browser.call(lambda abort: browser.send(name, text, abort), ctx.abort)
            return Result(True, text=f"Message appeared in the outgoing chat with {name}. Delivery/read receipts not checked.")
        except WhatsAppError as exc:
            return Result(False, text=str(exc))
    # The actual selected chat must be approved, even if the original name was already approved.
    return ctx.ask(f"Send to WhatsApp chat {name} (requested: {contact}): {text}", [("Send", "yes"), ("Cancel", "no")], approve, "confirm")


@skill("whatsapp.open")
def whatsapp_open(ctx: Ctx, contact: str, **_):
    from ..core.whatsapp_web import WhatsAppError
    try:
        _, name = _open_verified(ctx, contact)
        return Result(True, text=f"Opened WhatsApp chat: {name}.")
    except WhatsAppError as exc:
        return Result(False, text=str(exc))


@skill("whatsapp.read")
def whatsapp_read(ctx: Ctx, contact: str, **_):
    from ..core.whatsapp_web import WhatsAppError
    try:
        browser, name = _open_verified(ctx, contact)
        messages = browser.call(lambda abort: browser.messages(name, abort), ctx.abort)
        return Result(True, text="\n".join(messages) if messages else "No visible text messages found in this chat.", data={"silent": True})
    except WhatsAppError as exc:
        return Result(False, text=str(exc))


@skill("contacts.add")
def contacts_add(ctx: Ctx, name: str, number: str, **_):
    add_contact(ctx.settings, name, number)
    return ok("r.contact_saved", name=name)


@skill("whatsapp.compose")
def compose(ctx, **_):
    from ..i18n.strings import t

    def recipient(contact):
        def body(message):
            return whatsapp_draft(ctx, contact, message)

        return ctx.ask("q.wa_body", [], body, "message", free_text=True, contact=contact)

    return ctx.ask("q.wa_recipient", [], recipient, "contact", free_text=True)


@skill("whatsapp.compose_to")
def compose_to(ctx, contact, **_):
    return ctx.ask("q.wa_body", [], lambda message: whatsapp_draft(ctx, contact, message), "message", free_text=True, contact=contact)


@skill("whatsapp.draft")
def whatsapp_draft(ctx, contact: str, text: str, **_):
    from ..core.whatsapp_web import WhatsAppError
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        return Result(False, text="Provide a non-empty draft of at most 4000 characters.")
    try:
        backend, name = _open_verified(ctx, contact)
        backend.call(lambda abort: backend.draft(name, text, abort), ctx.abort)
        return Result(True, text=f"Draft composed in WhatsApp chat {name}. Not sent.")
    except WhatsAppError as exc:
        return _assisted_offer(ctx, contact, text, exc)

@skill("whatsapp.draft_to")
def draft_to(ctx, contact, **_):
    return ctx.ask("q.wa_body", [], lambda message: whatsapp_draft(ctx, contact, message), "message", free_text=True, contact=contact)

@skill("whatsapp.draft_prompt")
def draft_prompt(ctx, **_):
    return ctx.ask("q.wa_recipient", [], lambda contact: draft_to(ctx, contact), "contact", free_text=True)
