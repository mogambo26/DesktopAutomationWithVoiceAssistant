"""Voice-driven WhatsApp messaging with chat verification and message confirmation."""
from __future__ import annotations

import threading
from typing import Callable

from ..core.whatsapp_desktop import WhatsAppDesktop
from ..core.whatsapp_web import WhatsAppError
from .base import Ctx, Result, fail, ok, skill


def _get_whatsapp_backend(ctx: Ctx):
    """Get or create the WhatsApp backend instance."""
    backend = ctx.engine.context.get("wa_backend")
    if backend is None:
        if ctx.engine.settings.get("whatsapp_backend", "desktop").lower() == "web":
            from ..core.whatsapp_web import WhatsAppWeb
            backend = WhatsAppWeb(ctx.store.base / "whatsapp_profile")
        else:
            backend = WhatsAppDesktop()
        ctx.engine.context["wa_backend"] = backend
    return backend


def _find_verified_chat(ctx: Ctx, contact: str) -> tuple[str, Callable] | Result:
    """Find and verify a WhatsApp chat by contact name. Returns (chat_name, send_fn) or Result error."""
    backend = _get_whatsapp_backend(ctx)

    # Resolve contact from address book
    from ..skills.messaging import find_contact, parse_phone, normalize_phone
    number = parse_phone(contact)
    found = find_contact(ctx.settings, contact) if not number else None
    phone = normalize_phone(number, ctx.settings["default_country_code"]) if number else (found[1] if found else None)
    lookup_name = contact if phone else (found[0] if found else contact)

    def open_and_verify(abort: threading.Event):
        name = backend.call(lambda a: backend.open_chat(lookup_name, phone, a), abort)
        # Verify the chat is actually open and correct
        if not backend.call(lambda a: backend._verified(a), abort):
            raise WhatsAppError(f"Could not verify WhatsApp chat: {name}")
        return name

    try:
        chat_name = open_and_verify(ctx.abort)
    except WhatsAppError as exc:
        return fail("m.wa_chat_failed", contact=contact, why=str(exc))

    def send_verified_message(message_text: str):
        backend.call(lambda a: backend.send(chat_name, message_text, a), ctx.abort)
        return Result(True, text=f"Message sent to {chat_name}.", answer=True)

    return chat_name, send_verified_message


def _send_result(contact: str) -> Result:
    return Result(True, key="r.wa_sent", args={"contact": contact}, answer=True)


def _voice_compose_flow(ctx: Ctx, contact: str) -> Result:
    """
    Voice-driven WhatsApp message composition and sending:
    1. Find and verify the chat
    2. Ask "What message should I send?"
    3. Read back the composed message
    4. Ask "Send this message to [contact]?"
    5. Send only after explicit confirmation
    """
    # Step 1: Find and verify the chat
    chat_result = _find_verified_chat(ctx, contact)
    if isinstance(chat_result, Result):
        return chat_result  # Error finding chat

    chat_name, send_fn = chat_result

    # Step 2: Ask for message content via voice
    def ask_for_message():
        return ctx.ask(
            "q.wa_voice_body",
            [],
            lambda msg: _confirm_and_send(ctx, chat_name, msg.strip(), send_fn),
            "message",
            free_text=True,
            contact=contact,
            chat_name=chat_name
        )

    return ctx.ask("q.wa_voice_recipient", [], lambda c: ask_for_message(), "contact", free_text=True)


def _confirm_and_send(ctx: Ctx, chat_name: str, message_text: str, send_fn: Callable) -> Result:
    """Read back the message and ask for confirmation before sending."""
    if not message_text or len(message_text) > 4000:
        return fail("m.wa_invalid_message")

    # Step 3: Read back the composed message for verification
    def approve_send(choice: str) -> Result:
        if choice != "yes":
            return ok("m.cancelled")
        try:
            send_fn(message_text)
            return _send_result(chat_name)
        except WhatsAppError as exc:
            return fail("m.wa_send_failed", why=str(exc))

    # Ask for confirmation with the message preview
    return ctx.ask(
        "q.wa_voice_confirm",
        [("Send", "yes"), ("Cancel", "no"), ("Edit", "edit")],
        approve_send,
        "confirm",
        contact=chat_name,
        message=message_text
    )


@skill("whatsapp.voice_send", online=False)
def whatsapp_voice_send(ctx: Ctx, contact: str, **_):
    """
    Voice-driven WhatsApp send: "Send a WhatsApp message to [contact]"
    Initiates a conversational flow:
    1. Opens and verifies the chat
    2. Asks for message content
    3. Reads back for verification
    4. Sends on confirmation
    """
    return _voice_compose_flow(ctx, contact)


@skill("whatsapp.voice_compose", online=False)
def whatsapp_voice_compose(ctx: Ctx, **_):
    """
    Voice-driven compose: "Compose a WhatsApp message"
    Asks for contact, then message, then confirms before sending.
    """
    def ask_contact(contact: str):
        return _voice_compose_flow(ctx, contact)

    return ctx.ask("q.wa_voice_recipient", [], ask_contact, "contact", free_text=True)


# Register the skills so they appear in the intent catalog
# These complement the existing whatsapp.send, whatsapp.draft, whatsapp.compose skills