"""Tests for the Phase 1 email work: drafting, editing, drafts and guarded sending."""
from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from sutradhar.core import mailer
from sutradhar.core.engine import Engine
from sutradhar.core.store import Store
from sutradhar.nlu import parser
from sutradhar.skills.base import Ctx, REGISTRY


def desktop(tmp_path) -> tuple[Engine, Ctx]:
    engine = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    return engine, Ctx(engine, "en", threading.Event())


def test_local_draft_in_three_languages():
    for lang, script in (("en", "Hi"), ("hi", "नमस्ते"), ("mr", "नमस्कार")):
        subject, body = mailer.local_draft("lunch on Tuesday", "Alex", lang)
        assert "lunch on tuesday" in subject.lower()
        assert script in body and "Alex" in body


def test_rewrite_shorter_formal_casual_and_date():
    long = "Hi Alex,\n\nI'm writing about the plan. I can't make it on Monday. It's fine.\n\nThanks,"
    shorter = mailer.rewrite(long, "make it shorter")
    assert len(shorter) <= len(long)
    formal = mailer.rewrite(long, "make it more formal")
    assert "Dear Alex" in formal and "I am" in formal and "cannot" in formal
    casual = mailer.rewrite(formal, "make it casual")
    assert casual.startswith("Hi") and "Thanks" in casual
    dated = mailer.rewrite(long, "add the date")
    assert dated.splitlines()[0][:2].isdigit()


def test_contacts_and_recipient_resolution(tmp_path):
    memory = SimpleNamespace(data={"facts": {"professor": "prof@example.test", "note": "not an address"}})
    settings = {"mail_contacts": {"Alex": "alex@example.test", "bad": "nope"}}
    known = mailer.contacts(settings, memory)
    assert known == {"Alex": "alex@example.test", "professor": "prof@example.test"}
    assert mailer.resolve_recipient("alex", known) == "alex@example.test"
    assert mailer.resolve_recipient("prof@example.test", known) == "prof@example.test"
    assert mailer.resolve_recipient("someone new", known) is None


def test_draft_store_roundtrip(tmp_path):
    store = mailer.DraftStore(tmp_path / "drafts.json")
    draft = store.save(mailer.Draft(to="a@b.test", subject="One", body="Hello"))
    assert draft.id and store.get(draft.id).subject == "One"
    draft.subject = "Two"
    store.save(draft)
    assert len(store.all()) == 1 and store.get(draft.id).subject == "Two"
    assert store.delete(draft.id) and store.get(draft.id) is None


def test_mailto_uri_encodes_fields():
    uri = mailer.mailto_uri(mailer.Draft(to="a@b.test", subject="Hi there", body="One & two"))
    assert uri.startswith("mailto:a@b.test?")
    assert "subject=Hi%20there" in uri and "One%20%26%20two" in uri


def test_resolve_attachment_searches_roots(tmp_path):
    wanted = tmp_path / "deep" / "assignment.pdf"
    wanted.parent.mkdir()
    wanted.write_bytes(b"pdf")
    assert mailer.resolve_attachment("assignment.pdf", [tmp_path / "empty", tmp_path]) == wanted
    assert mailer.resolve_attachment("missing.pdf", [tmp_path]) is None


def test_send_smtp_builds_message_with_attachment(tmp_path, monkeypatch):
    attachment = tmp_path / "note.txt"
    attachment.write_text("hello")
    sent = {}

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            sent["connected"] = True

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def login(self, user, password):
            sent["login"] = (user, password)

        def send_message(self, message):
            sent["message"] = message

    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSMTP)
    draft = mailer.Draft(to="alex@example.test", subject="Lunch", body="See you at noon.", attachments=[str(attachment)])
    mailer.send_smtp("me@example.test", "pw", draft)
    assert sent["login"] == ("me@example.test", "pw")
    assert sent["message"]["To"] == "alex@example.test"
    assert "note.txt" in str(sent["message"])


@pytest.mark.parametrize("text,intent", [
    ("write an email to Alex about lunch", "mail.write_ai"),
    ("set up email", "mail.setup"),
    ("Alex को lunch के बारे में ईमेल लिखो", "mail.write_ai"),
    ("ईमेल सेटअप करा", "mail.setup"),
])
def test_mail_phrases_parse(text, intent):
    contracts = parser.parse_compound(text, wake_words=[], last_app=None)
    assert contracts and contracts[0].intent == intent


def test_write_ai_edit_subject_save_and_offline_send(tmp_path):
    engine, ctx = desktop(tmp_path)
    engine.settings["force_offline"] = True
    result = REGISTRY["mail.write_ai"].fn(ctx, contact="alex@example.test", topic="lunch on Tuesday")
    assert result.asking and engine.question is not None
    assert engine.context["mail_draft"]["to"] == "alex@example.test"

    engine.answer("make it more formal", "en")
    assert "Dear" in engine.context["mail_draft"]["body"]

    engine.answer("change the subject", "en")
    engine.answer("Tuesday lunch", "en")
    assert engine.context["mail_draft"]["subject"] == "Tuesday lunch"

    saved = engine.answer("save draft", "en")
    assert saved["ok"]
    drafts = mailer.DraftStore(tmp_path / "mail_drafts.json").all()
    assert drafts and drafts[0].subject == "Tuesday lunch"

    engine.answer("write an email to alex@example.test about lunch", "en")  # not a pending answer; ignore
    result = REGISTRY["mail.write_ai"].fn(ctx, contact="alex@example.test", topic="lunch")
    assert result.asking
    offline = engine.answer("send", "en")
    assert not offline["ok"]                  # offline: never claims a send


def test_write_ai_attach_and_confirmed_send(tmp_path, monkeypatch):
    engine, ctx = desktop(tmp_path)
    attachment = tmp_path / "assignment.pdf"
    attachment.write_bytes(b"pdf")
    sent = {}
    monkeypatch.setattr(engine, "is_online", lambda: True)
    engine.settings["smtp_user"] = "me@example.test"
    monkeypatch.setitem(__import__("sys").modules, "keyring",
                        SimpleNamespace(get_password=lambda *_: "pw", set_password=lambda *_: None))
    monkeypatch.setattr(mailer, "send_smtp", lambda sender, password, draft: sent.update(sender=sender, draft=draft))

    assert REGISTRY["mail.write_ai"].fn(ctx, contact="alex@example.test", topic="leave").asking
    engine.answer(f"attach {attachment}", "en")
    assert engine.context["mail_draft"]["attachments"] == [str(attachment)]

    engine.answer("smtp", "en")
    assert engine.question is not None        # explicit confirmation first
    assert "alex@example.test" in engine.question.prompt
    assert not sent
    done = engine.answer("yes", "en")
    assert done["ok"] and sent["draft"].to == "alex@example.test"
    assert sent["draft"].attachments == [str(attachment)]
    assert "mail_draft" not in engine.context


def test_send_opens_gmail_even_with_smtp_configured(tmp_path, monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    from sutradhar.skills import mail
    engine, _ = desktop(tmp_path)
    engine.settings["smtp_user"] = "sender@example.test"
    monkeypatch.setattr(engine, "is_online", lambda: True)
    opened = []
    monkeypatch.setattr(mail.webbrowser, "open", lambda url: opened.append(url) or True)
    assert engine.handle_text("write an email to alex@example.test about project")["asking"]
    body = engine.context["mail_draft"]["body"]
    assert engine.handle_hypotheses([("en", "send")], "voice")["ok"]
    url, = opened
    assert urlsplit(url).hostname == "mail.google.com"
    fields = parse_qs(urlsplit(url).query)
    assert (fields["to"], fields["su"], fields["body"]) == (["alex@example.test"], ["Project"], [body])


def test_unknown_contact_asks_then_remembers_the_address(tmp_path):
    engine, ctx = desktop(tmp_path)
    result = REGISTRY["mail.write_ai"].fn(ctx, contact="ruturaj", topic="project")
    assert result.asking and "email address" in engine.question.prompt
    engine.answer("rutu@example.test", "en")
    assert engine.context["mail_draft"]["to"] == "rutu@example.test"
    assert engine.settings["mail_contacts"]["ruturaj"] == "rutu@example.test"
    engine.answer("cancel", "en")


@pytest.mark.parametrize("source", ["voice", "wake"])
@pytest.mark.parametrize("command", ["write an email", "write an email to Ruturaj about",
                                     "write an email to Ruturaj about project"])
def test_spoken_email_stays_in_draft_flow(tmp_path, source, command):
    engine, _ = desktop(tmp_path)
    engine.settings["force_offline"] = True
    engine.settings["ui_lang"] = "en"

    def speak(transcript):
        return engine.handle_hypotheses([("en", transcript)], source)

    result = speak(command)
    if source == "wake":
        assert result["pending"]
        result = engine.confirm(True)
    assert result["asking"]
    if not command.endswith("project"):
        assert "about" in engine.question.prompt
        assert speak("project")["ok"]
    assert "email address" in engine.question.prompt
    assert speak("ruturaj at example dot test")["ok"]
    assert engine.context["mail_draft"]["to"] == "ruturaj@example.test"
    assert engine.context["mail_draft"]["subject"].lower() == "project"


def test_setup_stores_password_in_keyring_not_settings(tmp_path, monkeypatch):
    engine, ctx = desktop(tmp_path)
    saved = []
    monkeypatch.setitem(__import__("sys").modules, "keyring",
                        SimpleNamespace(set_password=lambda service, user, pw: saved.append((service, user, pw)),
                                        get_password=lambda *_: None))
    assert REGISTRY["mail.setup"].fn(ctx).asking
    engine.answer("me@example.test", "en")
    answer = engine.answer("app-password-123", "en")
    assert answer["ok"] and saved == [("Sutradhar SMTP", "me@example.test", "app-password-123")]
    assert engine.settings["smtp_user"] == "me@example.test"
    assert "app-password-123" not in str(engine.store.settings.data)
    assert "app-password-123" not in answer["message"]
