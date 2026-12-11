"""Email draft workflow. SMTP is opt-in and requires explicit local approval."""
from email.message import EmailMessage
from email.headerregistry import Address
import os
import re
import smtplib
import ssl
from pathlib import Path
from urllib.parse import quote, urlencode
import webbrowser

from ..core import llm, mailer
from ..i18n import strings as st
from .base import fail, say, skill

GMAIL = {
    'en': ('Send via Gmail', 'Review the draft in Gmail and click Send.', 'Attach the files in Gmail before sending.', 'Could not open Gmail in the browser.'),
    'hi': ('Gmail में खोलें', 'Gmail में ड्राफ्ट जाँचें और भेजें दबाएँ।', 'भेजने से पहले फाइलें Gmail में जोड़ें।', 'ब्राउज़र में Gmail नहीं खुला।'),
    'mr': ('Gmail मध्ये उघडा', 'Gmail मध्ये मसुदा तपासा आणि पाठवा दाबा.', 'पाठवण्यापूर्वी Gmail मध्ये फाइल्स जोडा.', 'ब्राउझरमध्ये Gmail उघडले नाही.'),
}


def _open_gmail(ctx, draft):
    labels = GMAIL[ctx.lang]
    if ctx.abort.is_set():
        return fail('m.aborted')
    if not ctx.online:
        return fail('r.offline_needed')
    params = urlencode({'view': 'cm', 'fs': '1', 'to': draft.to, 'su': draft.subject, 'body': draft.body})
    if not webbrowser.open('https://mail.google.com/mail/?' + params):
        return say(labels[3], ok=False)
    return say(labels[1] + (' ' + labels[2] if draft.attachments else ''))

LABELS = {
    'en': ('Enter the recipient email address.', 'Enter the email body, or cancel.', 'Open draft in mail app', 'Send via SMTP', 'Cancel'),
    'hi': ('प्राप्तकर्ता का ईमेल पता लिखें।', 'संदेश लिखें या रद्द करें।', 'मेल ऐप में ड्राफ्ट खोलें', 'SMTP से भेजें', 'रद्द करें'),
    'mr': ('प्राप्तकर्त्याचा ईमेल पत्ता लिहा.', 'संदेश लिहा किंवा रद्द करा.', 'मेल ॲपमध्ये मसुदा उघडा', 'SMTP ने पाठवा', 'रद्द करा'),
}


def address(text):
    if not isinstance(text, str) or len(text) > 254 or any(ch in text for ch in '\r\n'):
        raise ValueError('Invalid email address')
    addr = Address(addr_spec=text.strip())
    if not addr.username or not addr.domain or '.' not in addr.domain:
        raise ValueError('Invalid email address')
    return addr.addr_spec


@skill('mail.compose')
def compose(ctx, contact: str, topic: str):
    labels = LABELS[ctx.lang]
    if '\r' in topic or '\n' in topic or len(topic) > 180:
        return fail('r.fail', why='Invalid subject')

    def recipient(value):
        try:
            to = address(value)
        except ValueError:
            return fail('r.fail', why=labels[0])

        def edit(body):
            body = body.strip()
            if not 1 <= len(body) <= 4000 or ctx.abort.is_set():
                return fail('m.aborted')
            choices = [(GMAIL[ctx.lang][0], 'gmail'), (labels[2], 'draft'), (labels[4], '__cancel__')]
            smtp_user = ctx.settings.get('smtp_user') or os.environ.get('SUTRADHAR_SMTP_USER')
            if ctx.online and smtp_user:
                choices.insert(1, (labels[3], 'smtp'))
            def commit(value):
                if ctx.abort.is_set():
                    return fail('m.aborted')
                if value == 'gmail':
                    return _open_gmail(ctx, mailer.Draft(to=to, subject=topic, body=body))
                if value == 'draft':
                    uri = 'mailto:' + quote(to, safe='@') + '?' + urlencode({'subject':topic,'body':body}, quote_via=quote)
                    return say(labels[2], ok=webbrowser.open(uri))
                if value != 'smtp' or not ctx.online:
                    return fail('m.aborted')
                try:
                    import keyring
                    sender = address(ctx.settings.get('smtp_user') or os.environ['SUTRADHAR_SMTP_USER'])
                    password = keyring.get_password('Sutradhar SMTP',sender)
                    if not password:
                        return fail('r.fail', why='SMTP app password is not configured')
                    msg = EmailMessage()
                    msg['From'], msg['To'], msg['Subject'] = sender,to,topic
                    msg.set_content(body)
                    with smtplib.SMTP_SSL('smtp.gmail.com',465,context=ssl.create_default_context(),timeout=8) as smtp:
                        smtp.login(sender,password)
                        if ctx.abort.is_set():
                            return fail('m.aborted')
                        smtp.send_message(msg)
                except Exception:
                    return fail('r.fail', why='SMTP did not confirm submission. Check Sent before retrying.')
                return say({'en':'Submitted to SMTP.', 'hi':'SMTP को भेजा गया।', 'mr':'SMTP कडे पाठवले.'}[ctx.lang])
            return ctx.engine.ask(f'{to}\n{topic}\n\n{body}', choices, commit, 'confirm', lang=ctx.lang,
                                  speak_prompt=False)

        return ctx.ask(labels[1], [], edit, free_text=True)

    candidates = ctx.settings.get('mail_contacts', {})
    saved = next((v for k,v in candidates.items() if k.casefold() == contact.casefold()), contact)
    try:
        address(saved)
    except ValueError:
        return ctx.ask(labels[0], [], recipient, free_text=True)
    return recipient(saved)


# ==================== AI drafting, editing and sending ====================

AI_LABELS = {
    "en": dict(
        to_q="Who should I write to? Give me an email address.",
        bad_address="That does not look like a valid email address.",
        review="Here is the draft. Tell me what to change, or pick an option.",
        read="Read it aloud", send="Send it", open="Open in mail app",
        shorter="Make it shorter", formal="More formal", casual="More casual",
        attach="Attach a file", subject="Change the subject", save="Save draft", cancel="Cancel",
        updated="Draft updated.",
        attached="Attached {name}.",
        no_file="I could not find that file. Pick it from the dialog.",
        attach_q="Which file should I attach?",
        subject_q="What should the new subject be?",
        confirm="Send this email to {to}?",
        yes="Yes, send", no="No, go back",
        saved="Draft saved. You can reopen it from your saved drafts.",
        opened="Opened the draft in your mail app.",
        sent="The email was sent.",
        send_failed="The email could not be sent. Check the SMTP settings and try again.",
        no_password="No app password is stored for this account. Set up email first.",
        no_smtp="Email sending is not configured, so I can only open it in your mail app.",
        offline="I am offline, so I cannot send it. I can open it in your mail app instead.",
        address_q="What is your email address?",
        password_q="App password for {address}? It is stored in Windows Credential Manager. Type it, do not speak it.",
        configured="Email is configured for {address}.",
        no_secure="Windows secure storage is unavailable, so I did not save the password.",
        password_short="That password looks too short.",
        address_saved="Address saved. Now give me the app password, or press Cancel.",
    ),
    "hi": dict(
        to_q="किसे ईमेल लिखना है? ईमेल पता बताइए।",
        bad_address="यह ईमेल पता सही नहीं लगता।",
        review="यह ड्राफ्ट तैयार है। क्या बदलना है बताइए, या विकल्प चुनिए।",
        read="ज़ोर से पढ़ो", send="भेज दो", open="मेल ऐप में खोलो",
        shorter="छोटा करो", formal="औपचारिक करो", casual="दोस्ताना करो",
        attach="फाइल अटैच करो", subject="विषय बदलो", save="ड्राफ्ट सेव करो", cancel="रद्द करो",
        updated="ड्राफ्ट अपडेट हो गया।",
        attached="{name} अटैच हो गई।",
        no_file="वह फाइल नहीं मिली। डायलॉग से चुनिए।",
        attach_q="कौन सी फाइल अटैच करूँ?",
        subject_q="नया विषय क्या रखूँ?",
        confirm="यह ईमेल {to} को भेज दूँ?",
        yes="हाँ, भेजो", no="नहीं, वापस जाओ",
        saved="ड्राफ्ट सेव हो गया।",
        opened="ड्राफ्ट मेल ऐप में खोल दिया।",
        sent="ईमेल भेज दिया गया।",
        send_failed="ईमेल नहीं भेजा जा सका। SMTP सेटिंग जाँचकर फिर कोशिश करें।",
        no_password="इस खाते के लिए ऐप पासवर्ड सेव नहीं है। पहले ईमेल सेटअप करें।",
        no_smtp="ईमेल भेजना सेट नहीं है, इसलिए मैं इसे मेल ऐप में खोल सकता हूँ।",
        offline="मैं ऑफलाइन हूँ, इसलिए भेज नहीं सकता। मेल ऐप में खोल दूँ?",
        address_q="आपका ईमेल पता?",
        password_q="{address} का ऐप पासवर्ड? यह Windows Credential Manager में सेव होगा। टाइप कीजिए, बोलिए मत।",
        configured="{address} के लिए ईमेल सेट हो गया।",
        no_secure="Windows का सुरक्षित स्टोरेज उपलब्ध नहीं है, इसलिए पासवर्ड सेव नहीं किया।",
        password_short="पासवर्ड बहुत छोटा लगता है।",
        address_saved="पता सेव हो गया। अब ऐप पासवर्ड दीजिए, या रद्द करें।",
    ),
    "mr": dict(
        to_q="कोणाला ईमेल लिहायचा आहे? ईमेल पत्ता सांगा.",
        bad_address="हा ईमेल पत्ता बरोबर वाटत नाही.",
        review="हा मसुदा तयार आहे. काय बदलायचे ते सांगा, किंवा पर्याय निवडा.",
        read="मोठ्याने वाच", send="पाठव", open="मेल ॲपमध्ये उघड",
        shorter="लहान कर", formal="औपचारिक कर", casual="मैत्रीपूर्ण कर",
        attach="फाइल जोड", subject="विषय बदल", save="मसुदा सेव्ह कर", cancel="रद्द कर",
        updated="मसुदा अपडेट झाला.",
        attached="{name} जोडली.",
        no_file="ती फाइल सापडली नाही. डायलॉगमधून निवडा.",
        attach_q="कोणती फाइल जोडू?",
        subject_q="नवीन विषय काय ठेवू?",
        confirm="हा ईमेल {to} ला पाठवू?",
        yes="हो, पाठव", no="नाही, परत जा",
        saved="मसुदा सेव्ह झाला.",
        opened="मसुदा मेल ॲपमध्ये उघडला.",
        sent="ईमेल पाठवला.",
        send_failed="ईमेल पाठवता आला नाही. SMTP सेटिंग तपासून पुन्हा प्रयत्न करा.",
        no_password="या खात्यासाठी ॲप पासवर्ड सेव्ह नाही. आधी ईमेल सेटअप करा.",
        no_smtp="ईमेल पाठवणे सेट नाही, म्हणून मी तो मेल ॲपमध्ये उघडू शकतो.",
        offline="मी ऑफलाइन आहे, म्हणून पाठवू शकत नाही. मेल ॲपमध्ये उघडू?",
        address_q="तुमचा ईमेल पत्ता?",
        password_q="{address} साठी ॲप पासवर्ड? तो Windows Credential Manager मध्ये सेव्ह होईल. टाइप करा, बोलू नका.",
        configured="{address} साठी ईमेल सेट झाले.",
        no_secure="Windows चे सुरक्षित स्टोरेज उपलब्ध नाही, म्हणून पासवर्ड सेव्ह केला नाही.",
        password_short="पासवर्ड खूप छोटा वाटतो.",
        address_saved="पत्ता सेव्ह झाला. आता ॲप पासवर्ड द्या, किंवा रद्द करा.",
    ),
}


def _labels(ctx) -> dict:
    return AI_LABELS.get(ctx.lang, AI_LABELS["en"])


def _summary(draft: mailer.Draft) -> str:
    lines = [f"To: {draft.to}", f"Subject: {draft.subject}", "", draft.body]
    if draft.attachments:
        lines += ["", "Attachments: " + ", ".join(Path(p).name for p in draft.attachments)]
    return "\n".join(lines)


def _roots(ctx) -> list:
    roots = []
    current = ctx.engine.context.get("current_file")
    if current:
        roots.append(Path(current["path"]).parent)
    home = Path.home()
    roots += [home / "Downloads", home / "Documents", home / "Desktop", ctx.settings.get("workspace") or ""]
    return roots


def _can_send(ctx) -> bool:
    return bool(ctx.online and (ctx.settings.get("smtp_user") or os.environ.get("SUTRADHAR_SMTP_USER")))


def _classify(text: str) -> str:
    value = (text or "").casefold()
    checks = (
        ("gmail", ("gmail", "जीमेल")),
        ("send", ("send", "भेज", "पाठव", "bhej")),
        ("read", ("read", "पढ़", "पढ", "वाच", "सुनाओ", "सांग", "bolo")),
        ("attach", ("attach", "अटैच", "संलग्न", "जोड")),
        ("subject", ("subject", "विषय")),
        ("shorter", ("short", "छोट", "लहान", "संक्षिप्त")),
        ("formal", ("formal", "औपचारिक")),
        ("casual", ("casual", "friendly", "informal", "दोस्ताना", "अनौपचारिक", "मैत्री")),
        ("save", ("save", "सेव", "साठव", "जतन")),
        ("open", ("open in", "mail app", "मेल ऐप", "मेल ॲप", "खोल", "उघड")),
        ("cancel", ("cancel", "रद्द", "कैंसिल")),
    )
    for action, words in checks:
        if any(word in value for word in words):
            return action
    return "edit"


def _review(ctx, draft: mailer.Draft, note: str = ""):
    labels = _labels(ctx)
    ctx.engine.context["mail_draft"] = {"to": draft.to, "subject": draft.subject, "body": draft.body,
                                        "attachments": list(draft.attachments), "id": draft.id}
    choices = [(labels["read"], "read"), (labels["shorter"], "shorter"), (labels["formal"], "formal"),
               (labels["casual"], "casual"), (labels["attach"], "attach"), (labels["subject"], "subject"),
               (labels["save"], "save")]
    choices.append((GMAIL[ctx.lang][0], "gmail"))
    choices.append((labels["open"], "open"))
    if _can_send(ctx):
        choices.append((LABELS[ctx.lang][3], "smtp"))
    choices.append((labels["cancel"], "__cancel__"))
    prompt = (note + "\n\n" if note else "") + _summary(draft)
    return ctx.ask(prompt, choices, lambda value: _review_answer(ctx, draft, value), "choice", free_text=True)


def _review_answer(ctx, draft: mailer.Draft, value: str):
    labels = _labels(ctx)
    action = value if value in {"read", "send", "gmail", "smtp", "open", "shorter", "formal", "casual", "attach",
                                "subject", "save", "__cancel__"} else _classify(value)
    if action == "__cancel__":
        return fail("m.aborted")
    if action == "read":
        ctx.engine.speak(_summary(draft), ctx.lang, answer=True)
        return _review(ctx, draft)
    if action in ("shorter", "formal", "casual"):
        draft.body = mailer.rewrite(draft.body, action, ctx.lang)
        return _review(ctx, draft, labels["updated"])
    if action == "edit":
        draft.body = value if (len(value) > 40 or "\n" in value) else mailer.rewrite(draft.body, value, ctx.lang)
        return _review(ctx, draft, labels["updated"])
    if action == "subject":
        def set_subject(new):
            draft.subject = (new or "").strip()[:180] or draft.subject
            return _review(ctx, draft, labels["updated"])
        return ctx.ask(labels["subject_q"], [], set_subject, free_text=True)
    if action == "attach":
        name = re.sub(r"^(?:attach|अटैच|संलग्न|जोडा|जोड)\s*", "", value or "", flags=re.I).strip().strip('"')
        found = mailer.resolve_attachment(name, _roots(ctx)) if name else None
        if found:
            draft.attachments.append(str(found))
            return _review(ctx, draft, labels["attached"].format(name=found.name))

        def add(path):
            chosen = Path(path)
            if not chosen.is_file():
                return _review(ctx, draft, labels["no_file"])
            draft.attachments.append(str(chosen))
            return _review(ctx, draft, labels["attached"].format(name=chosen.name))
        return ctx.ask(labels["attach_q"], [], add, "file", browse="file")
    if action == "save":
        saved = mailer.DraftStore(ctx.store.base / "mail_drafts.json").save(draft)
        return say(labels["saved"], data={"draft_id": saved.id})
    if action == "open":
        return say(labels["opened"], ok=webbrowser.open(mailer.mailto_uri(draft)))
    if action in ("send", "gmail"):
        return _open_gmail(ctx, draft)
    if action == "smtp":
        return _confirm_send(ctx, draft)
    return _review(ctx, draft)


def _confirm_send(ctx, draft: mailer.Draft):
    labels = _labels(ctx)
    if not ctx.online:
        return say(labels["offline"], ok=False)
    if not _can_send(ctx):
        return say(labels["no_smtp"], ok=False)

    def go(value):
        if not st.yes_no(value):
            return _review(ctx, draft)
        sender = ctx.settings.get("smtp_user") or os.environ.get("SUTRADHAR_SMTP_USER", "")
        try:
            import keyring
            password = keyring.get_password("Sutradhar SMTP", sender)
            if not password:
                return say(labels["no_password"], ok=False)
            mailer.send_smtp(sender, password, draft)
        except Exception:
            return say(labels["send_failed"], ok=False)
        if draft.id:
            mailer.DraftStore(ctx.store.base / "mail_drafts.json").delete(draft.id)
        ctx.engine.context.pop("mail_draft", None)
        return say(labels["sent"])

    return ctx.ask(labels["confirm"].format(to=draft.to), [(labels["yes"], "yes"), (labels["no"], "no")],
                   go, "confirm", free_text=True)


def _start_draft(ctx, to: str, topic: str):
    labels = _labels(ctx)
    try:
        to = address(to)
    except ValueError:
        return fail("r.mail_bad_address")
    subject, body = mailer.local_draft(topic, to.split("@")[0], ctx.lang)
    if ctx.online and ctx.settings.get("cloud_ai"):
        try:
            prompt = (f"Write a short, polite email body to {to.split('@')[0]} about: {topic[:300]}. "
                      "Return only the body, no subject line, no markdown.")
            answer = llm.smart_generate(ctx.settings["ollama_url"], ctx.settings["ollama_model"], prompt,
                                        "You write concise professional emails.", online=True, timeout=30)
            if answer and len(answer) <= 4000:
                body = answer.strip()
        except Exception:
            pass
    return _review(ctx, mailer.Draft(to=to, subject=subject, body=body))


def _ask_recipient(ctx, name: str, topic: str, known: dict):
    """Ask for an address; remember `name -> address` so next time the name is enough."""
    labels = _labels(ctx)

    def got(value):
        value = (value or "").strip()
        if ctx.engine.context.get("last_source") in {"voice", "wake"}:
            value = re.sub(r"\s+(?:at sign|at)\s+", "@", value, flags=re.I)
            value = re.sub(r"\s+dot\s+", ".", value, flags=re.I).rstrip(".,")
        resolved = mailer.resolve_recipient(value, known)
        if resolved is None and mailer.is_email(value):
            resolved = value
        if resolved is None:
            return ctx.ask(labels["to_q"], [], got, free_text=True)   # ask again instead of failing
        label = name.strip()
        if label and not mailer.is_email(label):
            saved = dict(ctx.settings.get("mail_contacts") or {})
            saved[label] = resolved
            ctx.settings["mail_contacts"] = saved
        return _start_draft(ctx, resolved, topic)

    return ctx.ask(labels["to_q"], [], got, free_text=True)


@skill("mail.write_ai")
def write_ai(ctx, contact="", topic="", **_):
    if not topic:
        prompt = {"en": "What should the email be about?", "hi": "ईमेल किस बारे में लिखूँ?",
                  "mr": "ईमेल कशाबद्दल लिहू?"}[ctx.lang]
        return ctx.ask(prompt, [], lambda value: write_ai(ctx, contact, value.strip()), free_text=True)
    known = mailer.contacts(ctx.settings, getattr(ctx.engine, "memory", None))
    to = mailer.resolve_recipient(contact, known)
    if to is None:
        return _ask_recipient(ctx, contact, topic, known)
    return _start_draft(ctx, to, topic)


@skill("mail.setup")
def setup(ctx):
    labels = _labels(ctx)

    def got_address(value):
        try:
            addr = address(value)
        except ValueError:
            return fail("r.mail_bad_address")

        def got_password(password):
            password = (password or "").strip()
            if len(password) < 6:
                return fail("r.mail_password_short")
            try:
                import keyring
                keyring.set_password("Sutradhar SMTP", addr, password)
            except Exception:
                return fail("r.mail_no_secure_store")
            ctx.settings["smtp_user"] = addr
            return say(labels["configured"].format(address=addr))
        return ctx.ask(labels["password_q"].format(address=addr), [], got_password, free_text=True)
    return ctx.ask(labels["address_q"], [], got_address, free_text=True)
