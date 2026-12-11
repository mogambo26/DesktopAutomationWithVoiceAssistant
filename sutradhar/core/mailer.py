"""Email helpers shared by the mail skills: contacts, drafts, rewriting and SMTP.

No secret is stored here. Passwords live in the Windows Credential Manager via
``keyring``; drafts and contacts are plain local JSON.
"""
from __future__ import annotations

import json
import re
import smtplib
import ssl
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import quote, urlencode

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_email(text: str | None) -> bool:
    text = (text or "").strip()
    return len(text) <= 254 and "\n" not in text and "\r" not in text and bool(_EMAIL.match(text))


def contacts(settings, memory=None) -> dict[str, str]:
    """Name -> address from settings and from string facts in memory."""
    out: dict[str, str] = {}
    saved = settings.get("mail_contacts") or {}
    if isinstance(saved, dict):
        out.update({str(k): str(v) for k, v in saved.items() if is_email(str(v))})
    facts = getattr(getattr(memory, "data", {}), "get", lambda *_: {})("facts", {})
    if isinstance(facts, dict):
        for key, value in facts.items():
            if is_email(value):
                out.setdefault(str(key), value)
    return out


def resolve_recipient(text: str, known: dict[str, str]) -> str | None:
    """Accept an address or a contact name in any script; prefer exact names."""
    value = (text or "").strip().strip("<>")
    if is_email(value):
        return value
    key = value.casefold()
    for name, address in known.items():
        if name.casefold() == key:
            return address
    matches = [a for n, a in known.items() if key and key in n.casefold()]
    return matches[0] if len(matches) == 1 else None


@dataclass
class Draft:
    to: str = ""
    subject: str = ""
    body: str = ""
    attachments: list[str] = field(default_factory=list)
    id: str = ""
    updated: float = 0.0


class DraftStore:
    """Small JSON-backed store for saved email drafts."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _save(self, rows: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def save(self, draft: Draft) -> Draft:
        with self._lock:
            rows = self._load()
            draft.id = draft.id or uuid.uuid4().hex[:8]
            draft.updated = time.time()
            payload = asdict(draft)
            rows = [r for r in rows if r.get("id") != draft.id] + [payload]
            self._save(rows[-50:])
            return draft

    def all(self) -> list[Draft]:
        with self._lock:
            return [Draft(**row) for row in self._load() if isinstance(row, dict)]

    def get(self, draft_id: str) -> Draft | None:
        return next((d for d in self.all() if d.id == draft_id), None)

    def delete(self, draft_id: str) -> bool:
        with self._lock:
            rows = self._load()
            kept = [r for r in rows if r.get("id") != draft_id]
            self._save(kept)
            return len(kept) != len(rows)


# --------------------------------------------------------------------------- writing
_CLOSINGS = ("Thanks", "Thank you", "Regards", "Best", "Sincerely", "धन्यवाद", "आभारी", "आभार", "नमस्कार")


def local_draft(topic: str, name: str, lang: str = "en") -> tuple[str, str]:
    """Deterministic offline draft: (subject, body) in the requested language."""
    topic = (topic or "our conversation").strip()
    who = (name or "").strip()
    subject = topic[:1].upper() + topic[1:]
    if lang == "hi":
        body = (f"नमस्ते {who or 'महोदय'},\n\n"
                f"आशा है आप ठीक हैं। मुझे {topic} के बारे में बात करनी है।\n\n"
                "कृपया अपने विचार बताइए। मैं अधिक जानकारी साझा करने या सुविधाजनक समय पर चर्चा करने के लिए तैयार हूँ।\n\n"
                "धन्यवाद,")
    elif lang == "mr":
        body = (f"नमस्कार {who or 'महोदय'},\n\n"
                f"आशा आहे तुम्ही ठीक आहात. मला {topic} बद्दल बोलायचे आहे.\n\n"
                "कृपया तुमचे विचार कळवा. मी अधिक माहिती देऊ शकतो किंवा सोयीच्या वेळी चर्चा करू शकतो.\n\n"
                "धन्यवाद,")
    else:
        body = (f"Hi {who or 'there'},\n\n"
                f"I hope this message finds you well. I wanted to reach out about {topic}.\n\n"
                "Could you please let me know your thoughts? I am happy to share more details or discuss this at a convenient time.\n\n"
                "Thanks,")
    return subject, body


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?।])\s+", text.strip())
    return [p for p in parts if p]


def rewrite(body: str, instruction: str, lang: str = "en") -> str:
    """Apply a spoken edit like 'make it shorter' or 'more formal' without any cloud call."""
    text = body.strip()
    low = (instruction or "").casefold()

    def has(*words: str) -> bool:
        return any(w in low for w in words)

    if has("shorter", "short", "brief", "chhota", "छोटा", "छोटे", "लहान", "संक्षिप्त"):
        paragraphs = [p for p in text.split("\n\n") if p.strip()]
        if len(paragraphs) > 2:
            text = "\n\n".join([paragraphs[0], paragraphs[1], paragraphs[-1]])
        else:
            lines = text.splitlines()
            head = [ln for ln in lines if ln and not _sentences(ln)]
            kept = []
            for ln in lines:
                if _sentences(ln) and len(kept) >= 2:
                    continue
                kept.append(ln)
            text = "\n".join(kept)
    elif has("formal", "professional", "औपचारिक", "औपचारिक"):
        text = re.sub(r"^(Hi|Hey|Hello)\b", "Dear", text, flags=re.I | re.M)
        for a, b in ((r"\bI'm\b", "I am"), (r"\bcan't\b", "cannot"), (r"\bwon't\b", "will not"),
                     (r"\bdon't\b", "do not"), (r"\bdoesn't\b", "does not"), (r"\bit's\b", "it is"),
                     (r"\bThanks\b", "Sincerely"), (r"\bThanks and regards\b", "Sincerely")):
            text = re.sub(a, b, text)
    elif has("casual", "friendly", "informal", "दोस्ताना", "अनौपचारिक", "मैत्रीपूर्ण"):
        text = re.sub(r"^Dear\b", "Hi", text, flags=re.I | re.M)
        text = re.sub(r"\bSincerely\b", "Thanks", text)
    elif has("longer", "detail", "elaborate", "विस्तार", "बड़ा", "मोठा"):
        lines = text.splitlines()
        extra = {"hi": "अधिक जानकारी चाहिए तो बताइए।",
                 "mr": "अधिक माहिती हवी असल्यास सांगा.",
                 "en": "Please let me know if you need any further information."}[lang if lang in ("en", "hi", "mr") else "en"]
        index = next((i for i, ln in enumerate(lines) if _sentences(ln) and ln.startswith(_CLOSINGS)), len(lines))
        lines.insert(max(1, index), extra)
        text = "\n".join(lines)
    if has("date", "तारीख", "दिनांक"):
        text = time.strftime("%d %b %Y") + "\n\n" + text
    return text.strip()


# --------------------------------------------------------------------------- sending
def mailto_uri(draft: Draft) -> str:
    params = {"subject": draft.subject, "body": draft.body}
    return "mailto:" + quote(draft.to, safe="@") + "?" + urlencode(params, quote_via=quote)


def resolve_attachment(name: str, roots: list[str | Path]) -> Path | None:
    """Find an attachment by name in the given folders (first match, bounded)."""
    candidate = Path(name).expanduser()
    if candidate.is_file():
        return candidate
    wanted = candidate.name
    for root in roots:
        if not root:
            continue
        base = Path(root)
        if not base.is_dir():
            continue
        direct = base / wanted
        if direct.is_file():
            return direct
        try:
            hit = next((p for p in base.rglob(wanted) if p.is_file()), None)
        except OSError:
            hit = None
        if hit:
            return hit
    return None


def send_smtp(sender: str, password: str, draft: Draft, host: str = "smtp.gmail.com", port: int = 465) -> None:
    """Send through SMTP SSL. Raises on failure so the skill never claims success."""
    if not is_email(sender) or not is_email(draft.to):
        raise ValueError("Invalid sender or recipient address")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = draft.to
    message["Subject"] = draft.subject
    message.set_content(draft.body)
    for path in draft.attachments:
        file = Path(path)
        if not file.is_file():
            raise FileNotFoundError(file.name)
        message.add_attachment(file.read_bytes(), maintype="application", subtype="octet-stream", filename=file.name)
    with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=15) as smtp:
        smtp.login(sender, password)
        smtp.send_message(message)
