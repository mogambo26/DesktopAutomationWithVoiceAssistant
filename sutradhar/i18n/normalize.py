"""Text normalisation shared by the lexicon, the parser and the speech layer.

Everything the NLU compares goes through :func:`normalize`, on *both* sides
(user text and the phrase templates), so spelling variants such as
``ज़रा`` / ``जरा`` or ``पाँच`` / ``पांच`` can never cause a miss.
"""
from __future__ import annotations

import re
import unicodedata

_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)
_PUNCT = re.compile(r"[\"'“”‘’।|!?,;:()\[\]{}<>«»…]+")
_DRIVE = re.compile(r"(?<![0-9a-z])[a-z]:(?=[\\/])")     # C:\Users — the colon is part of the path

# Polite filler that carries no meaning for command matching.
_PREFIX_FILLERS = [
    "hey", "ok", "okay", "please", "kindly", "can you", "could you", "would you", "will you",
    "i want you to", "i want to", "i would like to", "just", "now", "so",
    "कृपया", "प्लीज", "जरा", "अरे", "सुनो", "चलो", "अब", "मुझे", "मेरे लिए", "हमें", "mujhe", "क्या तुम", "क्या आप", "तुम", "आप",
    "कृपया", "प्लीज", "जरा", "अरे", "ऐ", "ए", "आता", "मला", "kripya", "zara", "jara", "suno",
]
_SUFFIX_FILLERS = [
    "please", "plz", "pls", "now", "for me", "right now", "quickly",
    "कृपया", "प्लीज", "जरा", "ना", "यार", "भाई", "जल्दी", "लवकर", "आत्ता", "अभी", "ना रे",
    "na", "yaar", "bhai", "zara", "jara", "kripya", "jaldi", "lavkar",
]


def normalize(text: str) -> str:
    """Lower-case, fold Devanagari variants, convert digits, drop punctuation."""
    t = unicodedata.normalize("NFC", text or "")
    t = t.translate(_ZERO_WIDTH).translate(_DEV_DIGITS).casefold()
    t = t.replace("\u093c", "")            # nukta: ज़ -> ज, फ़ -> फ
    t = t.replace("\u0901", "\u0902")      # chandrabindu -> anusvara
    t = _DRIVE.sub(lambda m: m.group(0).replace(":", "\x00"), t)
    t = _PUNCT.sub(" ", t)
    t = t.replace("\x00", ":")
    t = re.sub(r"\.(?=\s|$)|(?<=\s)\.", " ", t)   # drop sentence dots, keep 3.14 / app.py / github.com
    return re.sub(r"\s+", " ", t).strip()


_PREFIX_RE = None
_SUFFIX_RE = None


def _compile_fillers():
    global _PREFIX_RE, _SUFFIX_RE
    pre = sorted({normalize(x) for x in _PREFIX_FILLERS}, key=len, reverse=True)
    suf = sorted({normalize(x) for x in _SUFFIX_FILLERS}, key=len, reverse=True)
    _PREFIX_RE = re.compile(r"^(?:%s)\s+" % "|".join(re.escape(p) for p in pre))
    _SUFFIX_RE = re.compile(r"\s+(?:%s)$" % "|".join(re.escape(s) for s in suf))


def strip_fillers(norm: str, extra_prefixes: list[str] | None = None) -> str:
    """Remove polite fillers and wake words from both ends of a normalised phrase."""
    if _PREFIX_RE is None:
        _compile_fillers()
    t = norm
    extra = None
    if extra_prefixes:
        words = sorted({normalize(p) for p in extra_prefixes if p.strip()}, key=len, reverse=True)
        extra = re.compile(r"^(?:%s)(?=\s|$)\s*" % "|".join(re.escape(w) for w in words))   # whole words only
    for _ in range(4):
        before = t
        if extra:
            t = extra.sub("", t, count=1).strip()
        t = _PREFIX_RE.sub("", t, count=1)
        t = _SUFFIX_RE.sub("", t, count=1)
        if t == before:
            break
    return t.strip()


# --------------------------------------------------------------------------- numbers
_EN_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
            "seventy": 70, "eighty": 80, "ninety": 90}

_HI = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
       "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस").split()
_HI_EXTRA = {"पैंतीस": 35, "चालीस": 40, "पैंतालीस": 45, "पचास": 50, "पचपन": 55, "साठ": 60, "पैंसठ": 65,
             "सत्तर": 70, "पचहत्तर": 75, "अस्सी": 80, "पचासी": 85, "नब्बे": 90, "पंचानवे": 95, "सौ": 100,
             "छः": 6, "छे": 6, "पांच": 5, "डेढ": 1}
_MR = ("शून्य एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस "
       "एकवीस बावीस तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस").split()
_MR_EXTRA = {"पस्तीस": 35, "चाळीस": 40, "पंचेचाळीस": 45, "पन्नास": 50, "पंचावन्न": 55, "साठ": 60,
             "पासष्ट": 65, "सत्तर": 70, "पंचाहत्तर": 75, "ऐंशी": 80, "पंच्याऐंशी": 85, "नव्वद": 90,
             "पंच्याण्णव": 95, "शंभर": 100, "सहा": 6}


def _build_number_words() -> dict[str, int]:
    words: dict[str, int] = {}
    for table in (_EN_UNITS, _EN_TENS, _HI_EXTRA, _MR_EXTRA):
        for k, v in table.items():
            words[normalize(k)] = v
    for seq in (_HI, _MR):
        for i, w in enumerate(seq):
            words[normalize(w)] = i
    words["hundred"] = 100
    return words


NUMBER_WORDS = _build_number_words()


def parse_number(text: str) -> int | None:
    """Digits first (``50``), then number words in English / Hindi / Marathi."""
    t = normalize(text)
    m = re.search(r"\d+", t)
    if m:
        return int(m.group())
    total, seen = 0, False
    for tok in t.split():
        if tok in NUMBER_WORDS:
            val = NUMBER_WORDS[tok]
            if val == 100 and seen:
                total = (total or 1) * 100 if total < 100 else total + 100
            else:
                total += val
            seen = True
        elif seen:
            break
    return total if seen else None


_UNIT_STEMS = [
    (3600, ("hour", "hr", "घंट", "घण्ट", "तास", "ghant", "taas", "tas")),
    (60, ("minute", "min", "मिनट", "मिनिट", "mint", "minit")),
    (1, ("second", "sec", "सेकंड", "सेकण्ड", "सेकंद", "sekand", "second")),
]


def _unit_seconds(tok: str) -> int | None:
    for secs, stems in _UNIT_STEMS:
        if any(tok.startswith(normalize(s)) for s in stems):
            return secs
    return None


def parse_duration(text: str) -> int | None:
    """'5 minutes', '१० मिनट', 'पाच मिनिटे', 'दो घंटे', '1 hour 30 minutes' -> seconds."""
    t = normalize(text)
    t = re.sub(r"(\d)([^\W\d_])", r"\1 \2", t)   # '5min' -> '5 min'
    t = t.replace("half an hour", "30 minutes").replace("आधा घंटा", "30 मिनट").replace("अर्धा तास", "30 मिनट")
    toks = t.split()
    total, i, found = 0, 0, False
    while i < len(toks):
        n = None
        if toks[i].isdigit():
            n = int(toks[i])
        elif toks[i] in NUMBER_WORDS:
            n = NUMBER_WORDS[toks[i]]
        if n is not None and i + 1 < len(toks):
            secs = _unit_seconds(toks[i + 1])
            if secs:
                total += n * secs
                found = True
                i += 2
                continue
        i += 1
    return total if found else None


def format_duration(seconds: int, lang: str = "en") -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    names = {"en": ("hour", "hours", "minute", "minutes", "second", "seconds"),
             "hi": ("घंटा", "घंटे", "मिनट", "मिनट", "सेकंड", "सेकंड"),
             "mr": ("तास", "तास", "मिनिट", "मिनिटे", "सेकंद", "सेकंद")}[lang if lang in ("en", "hi", "mr") else "en"]
    parts = []
    if h:
        parts.append(f"{h} {names[0] if h == 1 else names[1]}")
    if m:
        parts.append(f"{m} {names[2] if m == 1 else names[3]}")
    if s or not parts:
        parts.append(f"{s} {names[4] if s == 1 else names[5]}")
    return " ".join(parts)


# --------------------------------------------------------------------- transliteration
_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh",
    "ञ": "n", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d",
    "ध": "dh", "न": "n", "प": "p", "फ": "f", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r",
    "ल": "l", "ळ": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
}
_VOWELS = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai",
           "ओ": "o", "औ": "au", "ऑ": "o", "ॲ": "a"}
_MATRAS = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o",
           "ौ": "au", "ॉ": "o", "ॅ": "e", "ॆ": "e", "ॊ": "o"}


def devanagari_to_latin(text: str) -> str:
    """Rough phonetic romanisation, good enough for fuzzy app-name matching."""
    out: list[str] = []
    chars = list(normalize(text))
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _CONS:
            out.append(_CONS[ch])
            if nxt not in _MATRAS and nxt != "\u094d" and nxt != "\u0902":
                # inherent 'a' -- dropped at word end (schwa deletion)
                if nxt and nxt != " ":
                    out.append("a")
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
        elif ch in _MATRAS:
            out.append(_MATRAS[ch])
        elif ch == "\u0902":
            out.append("n")
        elif ch in ("\u094d", "\u0903"):
            continue
        else:
            out.append(ch)
    return "".join(out)


def skeleton(text: str) -> str:
    """Consonant skeleton used for script-independent fuzzy matching ('टेलिग्राम' ~ 'telegram')."""
    t = text if re.search(r"[a-z]", text.casefold()) and not re.search(r"[\u0900-\u097f]", text) \
        else devanagari_to_latin(text)
    t = normalize(t)
    t = t.replace("ph", "f").replace("ck", "k").replace("c", "k").replace("q", "k").replace("w", "v").replace("z", "j")
    t = re.sub(r"[^a-z0-9 ]", "", t)
    words = []
    for w in t.split():
        if not w:
            continue
        out = [w[0]]
        for i in range(1, len(w)):
            ch, prev = w[i], w[i - 1]
            if ch in "aeiouy":
                continue
            if ch == "h" and prev not in "aeiouy":       # 'kh', 'bh', 'ch' are digraphs; 'rahul' keeps its h
                continue
            out.append(ch)
        words.append(re.sub(r"(.)\1+", r"\1", "".join(out)))
    return "".join(words)


# --------------------------------------------------------------- language detection
_MR_MARKERS = {normalize(w) for w in (
    "कर करा आहे आहेत नाही मला माझे माझ्या माझी उघड उघडा सुरू सांग दाखव दाखवा लाव लावा वाढव वाढवा कमी काढ घे घ्या "
    "काय किती वाजले थांब थांबा लिही वाच वाचा द्या मध्ये चा ची चे आत्ता आज्ञा बद्दल शोध शोधा हळू नंतर आठवण "
    "मोठा मोठी लहान पुन्हा परत बघ पहा टाक होते होतात").split()}
_HI_MARKERS = {normalize(w) for w in (
    "करो करें करिए है हैं नहीं मुझे मेरे मेरा मेरी खोलो खोलिए बताओ दिखाओ लगाओ बजाओ बढाओ कम निकालो लो पढो "
    "का की के में पर को से अब कितना कितनी क्या कैसा कैसी बाद चलाओ रोको रुको फिर दोबारा हटाओ मिटाओ ढूंढो खोजो "
    "तेज धीमी बंद चालू").split()}
_HI_ROMAN = {"kholo", "karo", "band", "chalu", "gana", "gaana", "dikhao", "bajao", "awaz", "awaaz", "batao", "kya",
             "hai", "nahi", "mujhe", "mera", "lagao", "badhao", "kam", "karna", "kitna", "kitni", "dhundo", "roko",
             "ruko", "mausam", "baje", "yaad", "padho", "likho"}
_MR_ROMAN = {"ughad", "ughada", "suru", "kadh", "dakhav", "lav", "vadhav", "aahe", "kiti", "kay", "mala", "majha",
             "sang", "vajle", "thamb", "shodh", "lihi", "vach", "havaman", "aathvan", "kar"}


def detect_language(text: str) -> str:
    """Return 'en', 'hi' or 'mr' for a raw utterance (script- and word-based, offline)."""
    raw = text or ""
    dev = len(re.findall(r"[\u0900-\u097f]", raw))
    lat = len(re.findall(r"[A-Za-z]", raw))
    toks = set(normalize(raw).split())
    if dev and dev >= lat * 0.3:
        mr, hi = len(toks & _MR_MARKERS), len(toks & _HI_MARKERS)
        return "mr" if mr > hi else "hi"
    if toks & _MR_ROMAN and len(toks & _MR_ROMAN) > len(toks & _HI_ROMAN):
        return "mr"
    if toks & _HI_ROMAN:
        return "hi"
    return "en"


def script_of(text: str) -> str:
    return "dev" if re.search(r"[\u0900-\u097f]", text or "") else "lat"
