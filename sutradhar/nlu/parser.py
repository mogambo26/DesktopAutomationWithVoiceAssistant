"""Language-neutral command parser.

Pipeline (all offline, deterministic, < 5 ms):
  1. normalise + strip polite fillers / wake words
  2. exact template match (en / hi / mr / romanised)       -> confidence 0.97
  3. 'verb repair' of mis-heard words, then template match  -> confidence 0.86
  4. fuzzy match against slot-less phrases                  -> confidence 0.70-0.85
Whatever the input language, the result is the same :class:`Contract`.
"""
from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process

from ..i18n import lexicon as lx
from ..i18n.normalize import (detect_language, normalize, parse_duration, parse_number,
                              strip_fillers)
from .intents import CATALOG

RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


@dataclass
class Contract:
    """What Sutradhar believes you asked for, independent of the language you used."""
    intent: str
    slots: dict = field(default_factory=dict)
    confidence: float = 0.0
    lang: str = "en"          # language the user spoke
    raw: str = ""
    risk: str = "low"
    source: str = "rule"      # rule | repair | fuzzy | llm | macro | context

    def to_dict(self) -> dict:
        return dict(intent=self.intent, slots=self.slots, confidence=round(self.confidence, 2),
                    lang=self.lang, raw=self.raw, risk=self.risk, source=self.source)


# ----------------------------------------------------------------------- slot processors
_ARTICLES = re.compile(r"^(?:the|my|a|an|app|application)\s+|\s+(?:app|application|ऐप|ॲप|एप|अॅप)$")
_MATH_WORDS = [
    (r"\b(?:multiplied by|times|into|x)\b|गुणा|गुणिले", "*"), (r"\b(?:divided by|over)\b|भाग|भागिले", "/"),
    (r"\b(?:plus|add)\b|जमा|प्लस|अधिक|बेरीज", "+"), (r"\b(?:minus|subtract)\b|घटा|माइनस|वजा", "-"),
    (r"\bpower\b|\bto the power of\b", "**"), (r"\bmod\b", "%"),
]
_ALLOWED_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
                ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_calc(expr: str):
    """Evaluate arithmetic only (no names, calls or attributes). Returns number or None."""
    def bounded(number):
        if type(number) is int and number.bit_length() <= 4096:
            return number
        if type(number) is float and abs(number) <= 1e308:
            return number
        raise ValueError('number outside calculator limits')

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return bounded(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("exponent too large")
            return bounded(_ALLOWED_OPS[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
            return _ALLOWED_OPS[type(node.op)](ev(node.operand))
        raise ValueError("unsupported")
    try:
        return ev(ast.parse(expr, mode="eval"))
    except Exception:
        return None


def _expr(raw: str):
    t = normalize(raw)
    t = re.sub(r"\bpercent of\b|% of", "*0.01*", t)
    for pat, op in _MATH_WORDS:
        t = re.sub(pat, f" {op} ", t)
    toks = []
    for tok in re.findall(r"\d+(?:\.\d+)?|[+\-*/%()]|\S+", t):
        if re.fullmatch(r"\d+(?:\.\d+)?|[+\-*/%()]|\*\*", tok):
            toks.append(tok)
        else:
            n = parse_number(tok)
            toks.append(str(n)) if n is not None else toks.append("?")
    expr = " ".join(toks)
    if "?" in expr or not re.search(r"\d", expr) or not re.search(r"[+\-*/%]", expr):
        return None
    return expr if safe_calc(expr) is not None else None


def _clean_free(raw: str) -> str | None:
    t = raw.strip().strip("\"'“”‘’").strip()
    return t or None


_CONJ_APPS = re.compile(r"\s+(?:and|और|आणि|तथा|aur|ani)\s+")


def _segment_apps(t: str):
    """'क्रोम नोटपैड' -> ['chrome', 'notepad'] when every piece is a known app/site (no separator was spoken)."""
    toks = t.split()
    if len(toks) < 2 or lx.lookup("app", t) or lx.lookup("site", t):
        return None

    def go(i):
        if i == len(toks):
            return []
        for j in range(len(toks), i, -1):
            key = lx.lookup("app", " ".join(toks[i:j])) or lx.lookup("site", " ".join(toks[i:j]))
            if key:
                rest = go(j)
                if rest is not None:
                    return [key] + rest
        return None
    out = go(0)
    return out if out and len(out) >= 2 else None


def _p_app(raw):
    if _CONJ_APPS.search(raw):                                    # "chrome and notepad and word" -> a list
        flat = []
        for x in _CONJ_APPS.split(raw):
            if not x.strip():
                continue
            r = _p_app(x)
            if r is None or r == "@last":
                return None
            items = r if isinstance(r, list) else [r]
            # a part is an app name if it's in the lexicon, or a single unknown word ("telegram"); a phrase is not
            if any(not (i in lx.APPS or i in lx.SITES or i in lx.FOLDERS or (" " not in i and len(i) >= 3)) for i in items):
                return None
            flat += items
        return flat or None
    t = _ARTICLES.sub("", raw.strip())
    t = _ARTICLES.sub("", t).strip()
    seg = _segment_apps(t)
    if seg:
        return seg
    if not t or lx.is_not_app(t) or lx.resolve_lang(t) or any(lx.is_not_app(w) for w in t.split()):
        return None
    if lx.is_pronoun(t):
        return "@last"
    return lx.lookup("app", t) or lx.lookup("site", t) or lx.lookup("folder", t) or t


def _p_folder(raw):
    return lx.lookup("folder", re.sub(r"^(?:my|the|मेरे|मेरा|माझे|माझा)\s+", "", raw.strip()))


def _p_level(raw):
    n = parse_number(raw)
    return None if n is None else max(0, min(100, n))


def _p_duration(raw):
    d = parse_duration(raw)
    if d is None:
        n = parse_number(raw)
        d = n * 60 if n is not None and len(raw.split()) == 1 else None  # bare number = minutes
    return d if d and 0 < d <= 86400 else None


def _p_site(raw):
    t = raw.strip().replace(" dot ", ".")
    return lx.lookup("site", t) or (t if re.fullmatch(r"[\w\-]+(\.[\w\-]+)+", t) else None)


def _p_city(raw):
    t = raw.strip()
    return None if t in ("today", "आज", "the", "") else t


FORMATS = {
    "pdf": ["pdf", "पीडीएफ", "पीडीएफ़", "पी डी एफ"], "png": ["png", "पीएनजी", "पी एन जी"],
    "jpg": ["jpg", "jpeg", "जेपीजी", "जेपेग", "जे पी जी", "जेपीईजी"], "webp": ["webp", "वेबपी"], "bmp": ["bmp", "बीएमपी"],
    "gif": ["gif", "जीआईएफ", "जिफ"], "ico": ["ico", "icon", "आइकन"], "txt": ["txt", "text", "टेक्स्ट", "टेक्स्ट फाइल", "text file"],
    "docx": ["docx", "word", "word document", "वर्ड", "वर्ड डॉक्युमेंट", "डॉक्स"], "xlsx": ["xlsx", "excel", "एक्सेल"],
    "csv": ["csv", "सीएसवी"], "pptx": ["pptx", "powerpoint", "ppt", "पावरपॉइंट", "पीपीटी"],
}
GENDERS = {"female": ["female", "woman", "girl", "lady", "महिला", "स्त्री", "फीमेल", "मुलगी", "लड़की", "महिला की", "स्त्री"],
           "male": ["male", "man", "boy", "पुरुष", "पुरुषी", "मेल", "मुलगा", "लड़का", "आदमी"]}


def _p_fmt(raw):
    n = normalize(raw).removeprefix("a ").removeprefix("an ").removesuffix(" file").removesuffix(" फाइल").strip()
    for key, names in FORMATS.items():
        if n in {normalize(x) for x in names}:
            return key
    return None


def _p_gender(raw):
    n = normalize(raw)
    for key, names in GENDERS.items():
        if n in {normalize(x) for x in names}:
            return key
    return None


def _p_size(raw):
    n = parse_number(raw)
    return n if n is not None and 4 <= n <= 400 else None


def _p_pos(raw):
    n = parse_number(raw)
    return n if n is not None and n >= 1 else None


def _p_delta(raw):
    n = parse_number(raw)
    return n if n is not None and 1 <= n <= 60 else None


def _p_place(raw):
    t = re.sub(r"^(?:the|my|a|मेरे|मेरा|माझे|माझा)\s+", "", raw.strip())
    t = re.sub(r"\s+(?:folder|फोल्डर|फोल्डरमध्ये)$", "", t)
    return t or None


def _p_wa(raw):
    return "whatsapp" if lx.lookup("app", raw) == "whatsapp" or normalize(raw) in ("whatsapp", "whats app", "व्हाट्सएप") else None


_DIGIT_WORDS = {w: str(i) for i, ws in enumerate((("zero", "oh", "o", "शून्य", "ज़ीरो", "जीरो"), ("one", "एक", "वन"), ("two", "दो", "दोन", "टू"),
                ("three", "तीन", "थ्री"), ("four", "चार", "फोर"), ("five", "पांच", "पाच", "फाइव"), ("six", "छह", "सहा", "सिक्स", "छे"),
                ("seven", "सात", "सेवन"), ("eight", "आठ", "एट"), ("nine", "नौ", "नऊ", "नाइन"))) for w in ws}


def parse_phone(raw: str) -> str | None:
    """'98765 43210', 'nine eight seven six five ...', '९८७६५४३२१०' -> digits (needs 8-13 digits)."""
    toks = normalize(raw).replace("+", " plus ").split()
    digits = ""
    for t in toks:
        if t.isdigit():
            digits += t
        elif normalize(t) in {normalize(k) for k in _DIGIT_WORDS}:
            digits += next(v for k, v in _DIGIT_WORDS.items() if normalize(k) == normalize(t))
        elif t in ("plus", "प्लस"):
            continue
        else:
            return None
    international = digits[2:] if digits.startswith("00") else digits
    if not 8 <= len(international) <= 15:
        return None
    return ("+" if raw.lstrip().startswith("+") else "") + digits


SLOT_PROCESSORS = {
    "wa": _p_wa, "number": parse_phone, "fmt": _p_fmt, "gender": _p_gender, "size": _p_size, "slide": _p_pos, "delta": _p_delta, "place": _p_place,
    "app": _p_app, "folder": _p_folder, "level": _p_level, "duration": _p_duration,
    "key": lambda r: lx.resolve_key(r), "lang": lambda r: lx.resolve_lang(r),
    "language": lambda r: lx.resolve_prog_lang(r), "expr": _expr, "site": _p_site, "city": _p_city,
}


# ----------------------------------------------------------------------- template compile
@dataclass
class _Tpl:
    intent: str
    lang: str
    regex: re.Pattern
    literal: str
    slots: list
    fixed: dict
    order: int
    text: str


_TEMPLATES: list[_Tpl] = []
_VOCAB: set[str] = set()
_SLOTLESS: list[tuple[str, str, _Tpl]] = []


def _compile(intent_name: str, lang: str, phrase: str, order: int) -> _Tpl:
    fixed = {}
    if "=>" in phrase:
        phrase, fx = phrase.split("=>", 1)
        fixed = dict(kv.strip().split("=", 1) for kv in fx.split(","))
    # normalise only the literal parts so {slot} markers survive
    parts = re.split(r"(\{\w+\})", phrase)
    phrase = " ".join(p if p.startswith("{") else normalize(p) for p in parts if p.strip())
    phrase = re.sub(r"\s+", " ", phrase).strip()
    slots = re.findall(r"\{(\w+)\}", phrase)
    literal = re.sub(r"\{\w+\}", "", phrase).replace(" ", "")
    pattern = re.escape(phrase)
    for sl in slots:
        pattern = pattern.replace(re.escape("{%s}" % sl), r"(?P<%s>.+?)" % sl)
    pattern = pattern.replace(r"\ ", r"\s+")
    return _Tpl(intent_name, lang, re.compile("^" + pattern + "$"), literal, slots, fixed, order, phrase)


_LOADED = False


def register_phrases(intent_name: str, text: str):
    """Compile ``lang: a | b`` lines for an intent (used for built-ins and plugins)."""
    _ensure_loaded()
    base = len(_TEMPLATES)
    for line in text.strip().splitlines():
        if ":" not in line:
            continue
        lang, _, rest = line.partition(":")
        for i, phrase in enumerate(p.strip() for p in rest.split("|") if p.strip()):
            tpl = _compile(intent_name, lang.strip(), phrase, base + i)
            _TEMPLATES.append(tpl)
            for tok in re.sub(r"\{\w+\}", " ", tpl.text).split():
                if len(tok) >= 4:
                    _VOCAB.add(tok)
            if not tpl.slots:
                _SLOTLESS.append((tpl.text, intent_name, tpl))
    _TEMPLATES.sort(key=lambda t: (-len(t.literal), t.order))


def _ensure_loaded():
    global _LOADED
    if not _LOADED:
        _LOADED = True
        for name, (_, text) in list(CATALOG.items()):
            register_phrases(name, text)


def risk_of(intent_name: str) -> str:
    from .intents import CATALOG as C
    return C.get(intent_name, ("low", ""))[0]


_RISK_OVERRIDE: dict[str, str] = {}


def set_risk(intent_name: str, risk: str):
    _RISK_OVERRIDE[intent_name] = risk


def _risk(intent_name: str) -> str:
    return _RISK_OVERRIDE.get(intent_name) or risk_of(intent_name)


# ----------------------------------------------------------------------- matching
def _match(norm: str) -> Contract | None:
    for tpl in _TEMPLATES:
        m = tpl.regex.match(norm)
        if not m:
            continue
        slots, ok = dict(tpl.fixed), True
        for name in tpl.slots:
            raw = m.group(name).strip()
            val = SLOT_PROCESSORS[name](raw) if name in SLOT_PROCESSORS else _clean_free(raw)
            if val is None:
                ok = False
                break
            slots[name] = val
        if not ok:
            continue
        return Contract(tpl.intent, slots, 0.97, risk=_risk(tpl.intent))   # pre-sorted by specificity
    return None


def _repair(norm: str) -> str:
    """Replace mis-heard verbs ('opan' -> 'open', 'खोलोो' -> 'खोलो') using the phrase vocabulary."""
    out = []
    for tok in norm.split():
        if tok in _VOCAB or len(tok) < 4 or tok.isdigit() or lx.lookup("app", tok) or lx.lookup("site", tok):
            out.append(tok)
            continue
        cutoff = 74 if len(tok) <= 5 else 82
        hit = process.extractOne(tok, _VOCAB, scorer=fuzz.ratio, score_cutoff=cutoff)
        ok = hit and abs(len(hit[0]) - len(tok)) <= 2 and (len(tok) > 5 or hit[0][0] == tok[0])
        out.append(hit[0] if ok else tok)
    return " ".join(out)


def _fuzzy_slotless(norm: str) -> Contract | None:
    if len(norm) < 4:
        return None
    choices = {t: (n, tpl) for t, n, tpl in _SLOTLESS}
    hit = process.extractOne(norm, list(choices), scorer=fuzz.token_sort_ratio, score_cutoff=86)
    if not hit:
        return None
    name, tpl = choices[hit[0]]
    return Contract(name, dict(tpl.fixed), 0.70 + (hit[1] - 86) / 14 * 0.15, risk=_risk(name), source="fuzzy")


_MR_UNIT_SPLIT = re.compile(r"((?:मिनिट|मिनट|सेकंद|सेकंड|तास|घंट)\S*?)(साठी|पर्यंत)(?=\s|$)")


def parse(text: str, wake_words: list[str] | None = None, last_app: str | None = None,
          allow_fuzzy: bool = True) -> Contract | None:
    """Parse one utterance. Returns ``None`` when nothing sensible matches."""
    _ensure_loaded()
    raw = (text or "").strip()
    if not raw:
        return None
    lang = detect_language(raw)
    # Route explicit WhatsApp / natural messaging requests before generic search/open templates.
    literal = re.sub(r"^(?:(?:hey\s+)?(?:jarvis|jarwis|sutra|sutradhar)[, ]+|please\s+)+", "", raw, flags=re.I)
    wa = r"whats\s*app"
    msg_word = r"(?:msg|msd|mgs|mess?age|messege|massage|text|sms|ping)"
    if re.fullmatch(rf"(?:compose|draft|write)\s+(?:a\s+)?(?:{wa}\s+)?{msg_word}(?:\s+(?:on|in|via)\s+{wa})?", literal, re.I):
        return Contract("whatsapp.draft_prompt", {}, 0.99, lang, raw, _risk("whatsapp.draft_prompt"), "rule")
    patterns = [
        ("whatsapp.draft", rf"(?:compose|draft|write)\s+(?:a\s+)?(?:{wa}\s+)?{msg_word}\s+to\s+(?P<contact>.+?)\s+(?:on|in|via)\s+{wa}\s*(?:saying\s+|:\s*)(?P<text>.+)"),
        ("whatsapp.draft", rf"(?:compose|draft|write)\s+(?:a\s+)?{wa}\s+{msg_word}\s+to\s+(?P<contact>.+?)\s*(?:saying\s+|:\s*)(?P<text>.+)"),
        ("whatsapp.draft_to", rf"(?:compose|draft|write)\s+(?:a\s+)?(?:{wa}\s+)?{msg_word}\s+to\s+(?P<contact>.+?)\s+(?:on|in|via)\s+{wa}"),
        ("whatsapp.draft_to", rf"(?:compose|draft|write)\s+(?:a\s+)?{wa}\s+{msg_word}\s+to\s+(?P<contact>.+)"),
        ("whatsapp.compose_to", rf"(?:send\s+(?:a\s+)?(?:message|text)\s+to|message|text)\s+(?P<contact>.+?)\s+(?:on|via)\s+{wa}"),
        ("whatsapp.compose_to", rf"send\s+(?:a\s+)?{wa}\s+message\s+to\s+(?P<contact>[^:]+)"),
        ("whatsapp.open", rf"open\s+(?:my\s+)?(?:chat|conversation)\s+with\s+(?P<contact>.+?)\s+(?:on|in)\s+{wa}"),
        ("whatsapp.send", rf"(?:send|message|text)\s+(?:a message\s+)?[\"“](?P<text>.+?)[\"”]\s+to\s+(?P<contact>.+?)\s+(?:on|via)\s+{wa}"),
        ("whatsapp.send", rf"(?:send|message|text)\s+(?P<contact>.+?)\s+(?:on|via)\s+{wa}\s*[:,-]?\s*(?:saying\s+)?(?P<text>.+)"),
        ("whatsapp.send", rf"send\s+(?P<text>.+?)\s+to\s+(?P<contact>.+?)\s+(?:on|via)\s+{wa}"),
        ("whatsapp.send", rf"(?:send\s+(?:a\s+)?{wa}\s+message\s+to|{wa})\s+(?P<contact>.+?)\s*(?:saying\s+|:\s*)(?P<text>.+)"),
        ("whatsapp.read", rf"(?:read|show)\s+(?:my\s+)?(?:messages|chat)\s+(?:from|with)\s+(?P<contact>.+?)\s+(?:on|in)\s+{wa}"),
        ("whatsapp.read", rf"(?:read|show)\s+{wa}\s+messages\s+from\s+(?P<contact>.+)"),
        ("whatsapp.open", rf"(?:find|search(?:\s+for)?|open)\s+(?P<contact>.+?)\s+(?:on|in)\s+{wa}"),
        ("whatsapp.open", rf"(?:find|search(?:\s+for)?)\s+(?:on\s+)?{wa}\s+(?:for\s+)?(?P<contact>.+)"),
        # Natural messaging without needing to say "on WhatsApp" (handles STT typos like "msd", "msg")
        ("whatsapp.send", rf"send\s+(?:a\s+)?{msg_word}\s+to\s+(?P<contact>[^:,\n]+?)\s+(?:saying|that|with)\s+(?P<text>.+)"),
        ("whatsapp.send", rf"send\s+(?:a\s+)?{msg_word}\s+to\s+(?P<contact>[^:,\n]+?)\s*[:,-]\s*(?P<text>.+)"),
        ("whatsapp.send", rf"send\s+[\"“](?P<text>.+?)[\"”]\s+to\s+(?P<contact>[A-Za-z\u0900-\u097F][\w\s\u0900-\u097F]{{0,30}})"),
        ("whatsapp.compose_to", rf"send\s+(?:a\s+)?{msg_word}\s+to\s+(?P<contact>.+)"),
        ("whatsapp.compose_to", rf"(?:msg|msd|message|text)\s+(?P<contact>[A-Za-z\u0900-\u097F][\w\s\u0900-\u097F]{{0,24}})"),
        ("whatsapp.send", rf"(?:msg|msd|message|text)\s+(?P<contact>[A-Za-z\u0900-\u097F]\w*(?:\s+[A-Za-z\u0900-\u097F]\w*)?)\s+(?:saying\s+|:\s*)(?P<text>.+)"),
        ("whatsapp.send", rf"tell\s+(?P<contact>(?!me\b|us\b|him\b|her\b|them\b|you\b|a\b|the\b)[A-Za-z\u0900-\u097F]\w*)\s+(?:that\s+|to\s+)(?P<text>.+)"),
        ("whatsapp.compose_to", rf"(?P<contact>.+?)\s+(?:ko|la)\s+{msg_word}\s+(?:bhejo|karo|kar|pathav|pathwa)"),
        ("whatsapp.send", rf"(?P<contact>.+?)\s+(?:ko|la)\s+{msg_word}\s+(?:bhejo|karo|kar|pathav|pathwa)\s+(?:ki\s+|:\s*)?(?P<text>.+)"),
    ]
    for name, pattern in patterns:
        match = re.fullmatch(pattern, literal, re.I | re.S)
        if match and not (name == "whatsapp.compose_to" and re.search(r"\bsaying\s", match.group("contact"), re.I)):
            slots = {k: v.strip() for k, v in match.groupdict().items()}
            if slots.get("text"):
                slots["text"] = slots["text"].strip('"“”')
            contact_clean = normalize(slots.get("contact", ""))
            if contact_clean in ("someone", "anyone", "somebody", "a friend") and name == "whatsapp.compose_to":
                return Contract("whatsapp.compose", {}, 0.96, lang, raw, _risk("whatsapp.compose"), "rule")
            if slots.get("contact") and (name != "whatsapp.send" or slots.get("text")):
                return Contract(name, slots, 0.99, lang, raw, _risk(name), "rule")

    # Flexible natural coding requests: "write code in c language for ...", "write a c program for ..."
    code_lit = re.sub(r"\s+in\s+(?:vs\s*code|vscode)$", "", literal, flags=re.I).strip()
    code_patterns = [
        r"(?:write|create|generate|make)\s+(?:a\s+|some\s+)?(?:code|program|script)\s+in\s+(?P<language>[a-zA-Z+#]+(?:\s+language|\s+programming)?)\s+(?:for|to|about|on)\s+(?P<prompt>.+)",
        r"(?:write|create|generate|make)\s+(?:a\s+)?(?P<language>python|java|javascript|js|c\+\+|cpp|c|html|css|sql|rust|go)\s+(?:language\s+)?(?:code|program|script|file)\s+(?:for|to|about|on)\s+(?P<prompt>.+)",
        r"(?:code|program)\s+in\s+(?P<language>[a-zA-Z+#]+(?:\s+language)?)\s+(?:for|to|about)\s+(?P<prompt>.+)",
        r"(?:in\s+(?:vs\s*code|vscode)\s+)?write\s+(?:a\s+)?(?:code|program|script)\s+(?:for|to|about)\s+(?P<prompt>.+?)(?:\s+in\s+(?P<language>[a-zA-Z+#]+(?:\s+language)?))?",
    ]
    for cpat in code_patterns:
        cm = re.fullmatch(cpat, code_lit, re.I | re.S)
        if cm:
            gd = cm.groupdict()
            raw_lang = (gd.get("language") or "").strip()
            resolved_lang = lx.resolve_prog_lang(raw_lang) if raw_lang else None
            if raw_lang and not resolved_lang:
                continue
            prompt_txt = (gd.get("prompt") or "").strip()
            if prompt_txt:
                slots = {"prompt": prompt_txt}
                if resolved_lang:
                    slots["language"] = resolved_lang
                return Contract("code.generate", slots, 0.97, lang, raw, _risk("code.generate"), "rule")
    norm = strip_fillers(normalize(raw), wake_words)
    if not norm:
        return None

    norm = _MR_UNIT_SPLIT.sub(r"\1 \2", norm)       # "मिनिटांसाठी" -> "मिनिटां साठी"
    contract = _match(norm)
    if contract is None and wake_words:
        # "सूत्रधार बंद कर" means *quit Sutradhar*: the wake word is part of the command, so try the full phrase too
        full = _MR_UNIT_SPLIT.sub(r"\1 \2", strip_fillers(normalize(raw)))
        if full != norm:
            contract = _match(full)
    if contract is None and allow_fuzzy:
        repaired = _repair(norm)
        if repaired != norm:
            contract = _match(repaired)
            if contract:
                edits = sum(1 for a, b in zip(norm.split(), repaired.split()) if a != b)
                contract.confidence = 0.68 if edits > 1 else 0.86
                contract.source = "repair"
        if contract is None:
            contract = _fuzzy_slotless(norm)
    if contract is None:
        return None

    contract.lang, contract.raw = lang, raw
    if contract.intent == "mail.compose":
        for pattern in (r"(?:compose a mail|draft an email) to (.+?) about (.+)$",
                        r"(.+?) को (.+?) पर ईमेल लिखो$", r"(.+?) ला (.+?) बद्दल ईमेल लिहा$"):
            match = re.search(pattern, raw, re.I)
            if match:
                contract.slots.update(contact=match[1].strip(), topic=match[2].strip())
                break
    if contract.intent == "llm.gemini":
        literal = re.search(r"(?:ask gemini|जेमिनी से पूछो|जेमिनीला विचार)\s+(.+)$", raw, re.I | re.S)
        if literal:
            contract.slots["prompt"] = literal.group(1).strip()
    if contract.intent == "workspace.set":
        literal = re.search(r"(?:set project folder to|use|change folder to|work in|switch project folder to)\s+(.+?)(?:\s+for coding|\s+as project folder)?$", raw, re.I)
        if literal:
            contract.slots["place"] = literal.group(1).strip().strip("\"'")
    if contract.intent == "files.navigate":
        literal = re.search(r"(?:go to|navigate to|browse) folder\s+(.+)$", raw, re.I)
        if literal:
            contract.slots["location"] = literal.group(1).strip()
    if contract.intent in ("file.find", "file.find_content"):
        literal = re.search(r"(?:search for a file called|find files (?:named|containing)|search my files for|find the file|search files for|search file contents for)\s+(.+)$", raw, re.I)
        if literal:
            query = literal.group(1)
            if "location" in contract.slots:
                parts = re.split(r"\s+in\s+(?!.*\s+in\s+)", query, maxsplit=1, flags=re.I)
                if len(parts) == 2:
                    query, location = parts
                    contract.slots["location"] = location.strip()
            contract.slots["query"] = query.strip()
    if contract.intent == "whatsapp.send":
        literal = re.search(r"\bsaying\s+(.+)$", raw, re.I | re.S)
        if literal:
            contract.slots["text"] = literal.group(1)
    if contract.intent == "input.click":
        if any(x in norm for x in ("double", "डबल", "दुहेरी")):
            contract.slots["button"] = "double"
        elif any(x in norm for x in ("right", "राइट", "उजवी", "उजव्या")):
            contract.slots["button"] = "right"
    if contract.intent == "input.type":
        # Keep actual dictation intact: normalization is only for command recognition.
        literal = re.search(r"(?i)(?:^|\s)(?:type out|type in|type|write|dictate)\s+(.+)$", raw, re.S)
        if literal:
            contract.slots["text"] = literal.group(1)
    # Context memory: "close it" / "ते बंद कर" -> the app we just opened.
    if contract.slots.get("app") == "@last":
        if last_app:
            contract.slots["app"] = last_app
            contract.source = "context"
        elif contract.intent == "app.close":
            contract.intent, contract.slots, contract.risk = "window.close", {}, _risk("window.close")
        else:
            return None
    return contract


_FREE_TEXT_INTENTS = {"llm.gemini", "desktop.focus_window", "web.wikipedia", "desktop.visual_click", "workflow.codewords", "file.find", "file.find_content", "files.navigate", "notes.add", "reminder.set", "input.type", "code.generate", "llm.ask", "learn.teach", "whatsapp.send", "whatsapp.open", "whatsapp.read", "whatsapp.compose_to", "whatsapp.draft", "whatsapp.draft_to", "whatsapp.draft_prompt", "translate.text"}
_CONJ = ["and then", "and also", "then", "after that", "and", "also", "फिर", "और फिर", "और", "तथा", "नंतर", "आणि", "मग",
         "आणि मग", "आणि नंतर", "और उसके बाद", "उसके बाद", "त्यानंतर", "phir", "aur", "ani", "mag"]
# longest first, otherwise "आणि" would win over "आणि मग" and leave a dangling "मग"
_SPLIT = re.compile(
    r"[,;]?\s+(?:%s)[,;]?\s+"
    % "|".join(r"\s+".join(map(re.escape, c.split())) for c in sorted(_CONJ, key=len, reverse=True)),
    re.IGNORECASE,
)


def parse_compound(text: str, **kw) -> list[Contract]:
    """'open chrome and search for python' -> two contracts. Falls back to one."""
    whole = parse(text, **kw)
    if "," in text and (not whole or whole.intent in ("app.open", "app.close")):      # "close chrome, notepad, word"
        again = parse(re.sub(r"\band\s+and\b|और\s+और|आणि\s+आणि", "and", text.replace(",", " and ")), **kw)
        if again and isinstance(again.slots.get("app"), list):
            whole = again
    if whole and isinstance(whole.slots.get("app"), list):                           # one contract per app
        out = []
        for a in whole.slots["app"]:
            c = Contract(whole.intent, {**whole.slots, "app": a}, whole.confidence, whole.lang, whole.raw, whole.risk, whole.source)
            out.append(c)
        return out
    if not _SPLIT.search(text) or (whole and whole.intent in _FREE_TEXT_INTENTS):
        return [whole] if whole else []
    parsed = []
    remaining = text
    while (separator := _SPLIT.search(remaining)) is not None:
        part = parse(remaining[:separator.start()], allow_fuzzy=False, **kw)
        if not part or part.intent in _FREE_TEXT_INTENTS:
            break
        parsed.append(part)
        remaining = remaining[separator.end():]
    if parsed and (last := parse(remaining, allow_fuzzy=False, **kw)):
        return [*parsed, last]
    return [whole] if whole else []


def suggestions(text: str, n: int = 3) -> list[str]:
    """Closest example phrases for a 'did you mean ...?' hint."""
    _ensure_loaded()
    norm = _repair(strip_fillers(normalize(text)))
    lang = detect_language(text)
    best: dict[str, tuple[float, str]] = {}
    for t in _TEMPLATES:
        if t.lang != lang:
            continue
        shown = re.sub(r"\{(\w+)\}", "…", t.text)
        bare = re.sub(r"\{\w+\}", "", t.text).strip()
        score = fuzz.partial_ratio(bare, norm) * 0.6 + fuzz.token_set_ratio(bare, norm) * 0.4 - len(bare) * 0.15
        if t.intent not in best or score > best[t.intent][0]:
            best[t.intent] = (score, shown)
    ranked = sorted(best.values(), reverse=True)[:n]
    return [p for _, p in ranked]


def example_phrases(lang: str) -> dict[str, list[str]]:
    """intent -> phrases in one language, for the 'Commands' help page."""
    _ensure_loaded()
    out: dict[str, list[str]] = {}
    for t in sorted(_TEMPLATES, key=lambda t: t.order):
        if t.lang == lang:
            out.setdefault(t.intent, []).append(re.sub(r"\{(\w+)\}", r"‹\1›", t.text))
    return out


def _slot_names(intent_name: str) -> set[str]:
    _ensure_loaded()
    return {s for t in _TEMPLATES if t.intent == intent_name for s in (t.slots + list(t.fixed))}


def slotless_candidates(text: str, lang: str, n: int = 5) -> list[tuple[str, str]]:
    """Closest slot-less commands to a misunderstood utterance (for teach-by-correction)."""
    _ensure_loaded()
    norm = strip_fillers(normalize(text))
    best: dict[str, tuple[float, str]] = {}
    for t in _SLOTLESS:
        phrase, name, tpl = t
        if tpl.lang not in (lang, "en"):
            continue
        sc = fuzz.WRatio(norm, phrase)
        if name not in best or sc > best[name][0]:
            best[name] = (sc, phrase)
    ranked = sorted(((sc, name, ph) for name, (sc, ph) in best.items() if sc >= 30), reverse=True)[:n]
    return [(name, ph) for _, name, ph in ranked if name not in ("assistant.stop", "assistant.repeat")]
