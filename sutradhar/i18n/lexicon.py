"""Spoken-name aliases for apps, websites, folders, keys and languages.

Add your own at runtime with :func:`add_app_alias`, or via ``user_lexicon.json``
in the Sutradhar data folder (see README).  Every alias is normalised, so you can
write names the way people actually say them in any of the three languages.
"""
from __future__ import annotations

from .normalize import normalize

# key -> dict(en=..., hi=..., mr=..., alias=[...], proc=[process names], start=[Start-menu search names])
APPS: dict[str, dict] = {
    "chrome": dict(en="Chrome", hi="क्रोम", mr="क्रोम", alias=["chrome", "google chrome", "क्रोम", "गूगल क्रोम", "क्रोम ब्राउज़र", "क्रोम ब्राउजर", "chrome browser", "ब्राउझर", "ब्राउज़र", "browser"], proc=["chrome.exe"], start=["Google Chrome", "Chrome"]),
    "edge": dict(en="Edge", hi="एज", mr="एज", alias=["edge", "microsoft edge", "एज", "मायक्रोसॉफ्ट एज", "माइक्रोसॉफ्ट एज"], proc=["msedge.exe"], start=["Microsoft Edge"]),
    "firefox": dict(en="Firefox", hi="फायरफॉक्स", mr="फायरफॉक्स", alias=["firefox", "फायरफॉक्स", "फायरफाॅक्स"], proc=["firefox.exe"], start=["Firefox"]),
    "brave": dict(en="Brave", hi="ब्रेव", mr="ब्रेव्ह", alias=["brave", "ब्रेव", "ब्रेव्ह"], proc=["brave.exe"], start=["Brave"]),
    "notepad": dict(en="Notepad", hi="नोटपैड", mr="नोटपॅड", alias=["notepad", "note pad", "नोटपैड", "नोटपॅड", "नोट पैड", "नोट पॅड"], proc=["notepad.exe"], start=["Notepad"]),
    "calculator": dict(en="Calculator", hi="कैलकुलेटर", mr="कॅल्क्युलेटर", alias=["calculator", "calc", "कैलकुलेटर", "कैल्कुलेटर", "कॅल्क्युलेटर", "कॅलक्युलेटर", "केलकुलेटर", "कैलक्युलेटर"], proc=["calc.exe", "calculatorapp.exe"], start=["Calculator"]),
    "paint": dict(en="Paint", hi="पेंट", mr="पेंट", alias=["paint", "ms paint", "पेंट", "पेन्ट"], proc=["mspaint.exe"], start=["Paint"]),
    "word": dict(en="Word", hi="वर्ड", mr="वर्ड", alias=["word", "ms word", "microsoft word", "वर्ड", "एमएस वर्ड"], proc=["winword.exe"], start=["Word"]),
    "excel": dict(en="Excel", hi="एक्सेल", mr="एक्सेल", alias=["excel", "ms excel", "microsoft excel", "एक्सेल", "एक्सल"], proc=["excel.exe"], start=["Excel"]),
    "powerpoint": dict(en="PowerPoint", hi="पावरपॉइंट", mr="पॉवरपॉइंट", alias=["powerpoint", "power point", "ppt", "पावरपॉइंट", "पावर पॉइंट", "पॉवरपॉइंट", "पॉवर पॉईंट", "पीपीटी"], proc=["powerpnt.exe"], start=["PowerPoint"]),
    "outlook": dict(en="Outlook", hi="आउटलुक", mr="आउटलुक", alias=["outlook", "आउटलुक"], proc=["outlook.exe"], start=["Outlook"]),
    "teams": dict(en="Teams", hi="टीम्स", mr="टीम्स", alias=["teams", "microsoft teams", "टीम्स", "टीम"], proc=["ms-teams.exe", "teams.exe"], start=["Teams"]),
    "vscode": dict(en="VS Code", hi="वीएस कोड", mr="व्हीएस कोड", alias=["vs code", "vscode", "visual studio code", "code", "वीएस कोड", "व्हीएस कोड", "विज़ुअल स्टूडियो कोड", "व्हिज्युअल स्टुडिओ कोड"], proc=["code.exe"], start=["Visual Studio Code"]),
    "pycharm": dict(en="PyCharm", hi="पायचार्म", mr="पायचार्म", alias=["pycharm", "py charm", "पायचार्म"], proc=["pycharm64.exe"], start=["PyCharm"]),
    "spotify": dict(en="Spotify", hi="स्पॉटिफाई", mr="स्पॉटिफाय", alias=["spotify", "स्पॉटिफाई", "स्पॉटिफाय", "स्पोटिफाई"], proc=["spotify.exe"], start=["Spotify"]),
    "whatsapp": dict(en="WhatsApp", hi="व्हाट्सऐप", mr="व्हॉट्सॲप", alias=["whatsapp", "whats app", "व्हाट्सएप", "व्हाट्सऐप", "व्हॉट्सॲप", "व्हॉट्सअॅप", "वॉट्सऐप", "वॉट्सएप", "व्हाट्स ऐप", "व्हॉट्स ॲप"], proc=["whatsapp.exe"], start=["WhatsApp"]),
    "telegram": dict(en="Telegram", hi="टेलीग्राम", mr="टेलिग्राम", alias=["telegram", "टेलीग्राम", "टेलिग्राम"], proc=["telegram.exe"], start=["Telegram"]),
    "discord": dict(en="Discord", hi="डिस्कॉर्ड", mr="डिस्कॉर्ड", alias=["discord", "डिस्कॉर्ड", "डिस्कोर्ड"], proc=["discord.exe"], start=["Discord"]),
    "zoom": dict(en="Zoom", hi="ज़ूम", mr="झूम", alias=["zoom", "ज़ूम", "जूम", "झूम"], proc=["zoom.exe"], start=["Zoom"]),
    "vlc": dict(en="VLC", hi="वीएलसी", mr="व्हीएलसी", alias=["vlc", "vlc player", "वीएलसी", "व्हीएलसी"], proc=["vlc.exe"], start=["VLC media player", "VLC"]),
    "obs": dict(en="OBS Studio", hi="ओबीएस", mr="ओबीएस", alias=["obs", "obs studio", "ओबीएस"], proc=["obs64.exe"], start=["OBS Studio"]),
    "steam": dict(en="Steam", hi="स्टीम", mr="स्टीम", alias=["steam", "स्टीम"], proc=["steam.exe"], start=["Steam"]),
    "settings": dict(en="Settings", hi="सेटिंग्स", mr="सेटिंग्ज", alias=["settings", "windows settings", "सेटिंग्स", "सेटिंग", "सेटिंग्ज", "सेटिंग्स"], proc=[], start=["Settings"], uri="ms-settings:"),
    "explorer": dict(en="File Explorer", hi="फाइल एक्सप्लोरर", mr="फाइल एक्सप्लोरर", alias=["file explorer", "explorer", "files", "my computer", "this pc", "फाइल एक्सप्लोरर", "फाइल्स", "एक्सप्लोरर", "माय कंप्यूटर", "फाईल एक्सप्लोरर"], proc=["explorer.exe"], start=["File Explorer"], exe="explorer.exe"),
    "taskmanager": dict(en="Task Manager", hi="टास्क मैनेजर", mr="टास्क मॅनेजर", alias=["task manager", "taskmgr", "टास्क मैनेजर", "टास्क मॅनेजर"], proc=["taskmgr.exe"], start=["Task Manager"], exe="taskmgr.exe"),
    "cmd": dict(en="Command Prompt", hi="कमांड प्रॉम्प्ट", mr="कमांड प्रॉम्प्ट", alias=["command prompt", "cmd", "कमांड प्रॉम्प्ट", "कमांड प्रोम्प्ट", "सीएमडी"], proc=["cmd.exe"], start=["Command Prompt"], exe="cmd.exe"),
    "powershell": dict(en="PowerShell", hi="पावरशेल", mr="पॉवरशेल", alias=["powershell", "power shell", "पावरशेल", "पॉवरशेल"], proc=["powershell.exe"], start=["Windows PowerShell", "PowerShell"], exe="powershell.exe"),
    "terminal": dict(en="Terminal", hi="टर्मिनल", mr="टर्मिनल", alias=["terminal", "windows terminal", "टर्मिनल"], proc=["windowsterminal.exe"], start=["Terminal", "Windows Terminal"]),
    "camera": dict(en="Camera", hi="कैमरा", mr="कॅमेरा", alias=["camera", "कैमरा", "कॅमेरा", "केमरा"], proc=[], start=["Camera"], uri="microsoft.windows.camera:"),
    "store": dict(en="Microsoft Store", hi="माइक्रोसॉफ्ट स्टोर", mr="मायक्रोसॉफ्ट स्टोअर", alias=["store", "microsoft store", "स्टोर", "स्टोअर", "माइक्रोसॉफ्ट स्टोर"], proc=[], start=["Microsoft Store"], uri="ms-windows-store:"),
    "clock": dict(en="Clock", hi="घड़ी", mr="घड्याळ", alias=["clock", "alarms", "घड़ी", "घडी", "घड्याळ"], proc=[], start=["Clock", "Alarms & Clock"], uri="ms-clock:"),
    "snipping": dict(en="Snipping Tool", hi="स्निपिंग टूल", mr="स्निपिंग टूल", alias=["snipping tool", "snip", "स्निपिंग टूल"], proc=["snippingtool.exe"], start=["Snipping Tool"]),
    "mail": dict(en="Mail", hi="मेल", mr="मेल", alias=["mail", "मेल"], proc=[], start=["Mail"], uri="outlookmail:"),
    "photos": dict(en="Photos", hi="फोटोज", mr="फोटोज", alias=["photos", "फोटोज", "फोटो", "फोटो ऐप"], proc=[], start=["Photos"], uri="ms-photos:"),
}

# key -> (url, aliases).  If a name is both an app and a site (e.g. whatsapp) the installed app wins.
SITES: dict[str, dict] = {
    "youtube": dict(url="https://www.youtube.com", en="YouTube", hi="यूट्यूब", mr="यूट्यूब", alias=["youtube", "you tube", "यूट्यूब", "यूट्युब", "युट्यूब", "युट्युब"]),
    "google": dict(url="https://www.google.com", en="Google", hi="गूगल", mr="गूगल", alias=["google", "गूगल", "गुगल"]),
    "gmail": dict(url="https://mail.google.com", en="Gmail", hi="जीमेल", mr="जीमेल", alias=["gmail", "जीमेल", "ईमेल", "email"]),
    "github": dict(url="https://github.com", en="GitHub", hi="गिटहब", mr="गिटहब", alias=["github", "git hub", "गिटहब", "गिथब", "गिटहब"]),
    "drive": dict(url="https://drive.google.com", en="Google Drive", hi="गूगल ड्राइव", mr="गूगल ड्राइव्ह", alias=["google drive", "drive", "गूगल ड्राइव", "ड्राइव", "गूगल ड्राइव्ह"]),
    "maps": dict(url="https://maps.google.com", en="Maps", hi="मैप्स", mr="मॅप्स", alias=["maps", "google maps", "मैप्स", "गूगल मैप", "गूगल मैप्स", "मॅप्स", "गूगल मॅप"]),
    "instagram": dict(url="https://www.instagram.com", en="Instagram", hi="इंस्टाग्राम", mr="इन्स्टाग्राम", alias=["instagram", "insta", "इंस्टाग्राम", "इन्स्टाग्राम", "इंस्टा"]),
    "facebook": dict(url="https://www.facebook.com", en="Facebook", hi="फेसबुक", mr="फेसबुक", alias=["facebook", "फेसबुक", "फेसबूक"]),
    "twitter": dict(url="https://x.com", en="X", hi="एक्स", mr="एक्स", alias=["twitter", "x", "ट्विटर", "ट्विटर"]),
    "linkedin": dict(url="https://www.linkedin.com", en="LinkedIn", hi="लिंक्डइन", mr="लिंक्डइन", alias=["linkedin", "linked in", "लिंक्डइन", "लिंकडइन"]),
    "amazon": dict(url="https://www.amazon.in", en="Amazon", hi="अमेज़न", mr="ॲमेझॉन", alias=["amazon", "अमेज़न", "अमेजन", "ॲमेझॉन", "अमेझॉन"]),
    "flipkart": dict(url="https://www.flipkart.com", en="Flipkart", hi="फ्लिपकार्ट", mr="फ्लिपकार्ट", alias=["flipkart", "फ्लिपकार्ट"]),
    "netflix": dict(url="https://www.netflix.com", en="Netflix", hi="नेटफ्लिक्स", mr="नेटफ्लिक्स", alias=["netflix", "नेटफ्लिक्स"]),
    "wikipedia": dict(url="https://www.wikipedia.org", en="Wikipedia", hi="विकिपीडिया", mr="विकिपीडिया", alias=["wikipedia", "wiki", "विकिपीडिया", "विकी"]),
    "stackoverflow": dict(url="https://stackoverflow.com", en="Stack Overflow", hi="स्टैक ओवरफ्लो", mr="स्टॅक ओव्हरफ्लो", alias=["stack overflow", "stackoverflow", "स्टैक ओवरफ्लो", "स्टॅक ओव्हरफ्लो"]),
    "chatgpt": dict(url="https://chatgpt.com", en="ChatGPT", hi="चैटजीपीटी", mr="चॅटजीपीटी", alias=["chatgpt", "chat gpt", "चैटजीपीटी", "चॅटजीपीटी"]),
    "claude": dict(url="https://claude.ai", en="Claude", hi="क्लॉड", mr="क्लॉड", alias=["claude", "क्लॉड", "क्लोड"]),
    "whatsapp": dict(url="https://web.whatsapp.com", en="WhatsApp Web", hi="व्हाट्सऐप वेब", mr="व्हॉट्सॲप वेब", alias=[]),
}

FOLDERS: dict[str, dict] = {
    "downloads": dict(en="Downloads", hi="डाउनलोड्स", mr="डाउनलोड्स", alias=["downloads", "download", "डाउनलोड", "डाउनलोड्स", "डाउनलोडस"]),
    "documents": dict(en="Documents", hi="डॉक्यूमेंट्स", mr="डॉक्युमेंट्स", alias=["documents", "docs", "डॉक्यूमेंट्स", "डॉक्युमेंट्स", "डॉक्युमेंट", "दस्तावेज", "दस्तऐवज", "डॉक्यूमेंट"]),
    "desktop": dict(en="Desktop", hi="डेस्कटॉप", mr="डेस्कटॉप", alias=["desktop", "डेस्कटॉप", "डेस्कटाॅप"]),
    "pictures": dict(en="Pictures", hi="पिक्चर्स", mr="पिक्चर्स", alias=["pictures", "photos folder", "images", "पिक्चर्स", "तस्वीरें", "फोटोज", "छायाचित्रे"]),
    "music": dict(en="Music", hi="म्यूजिक", mr="म्युझिक", alias=["music", "songs", "म्यूजिक", "म्युझिक", "संगीत", "गाने", "गाणी"]),
    "videos": dict(en="Videos", hi="वीडियोज", mr="व्हिडिओज", alias=["videos", "movies", "वीडियो", "वीडियोज", "व्हिडिओ", "व्हिडिओज", "चित्रपट"]),
}

LANGS: dict[str, list[str]] = {
    "en": ["english", "इंग्लिशमध्ये", "इंग्रजीमध्ये", "इंग्लिश", "अंग्रेजी", "अंग्रेज़ी", "इंग्रजी", "इंग्रजीत", "इंग्लिशमध्ये", "अंग्रेजी में", "english me"],
    "hi": ["hindi", "हिंदीमध्ये", "हिन्दीमध्ये", "हिंदी", "हिन्दी", "हिंदीत", "हिंदी में", "hindi me"],
    "mr": ["marathi", "मराठीमध्ये", "मराठी", "मराठीत", "मराठी में", "marathi madhe"],
    "auto": ["auto", "automatic", "ऑटो", "अपने आप", "आपोआप"],
}

PROG_LANGS = {
    "python": "python", "python3": "python", "py": "python", "पायथन": "python", "पाइथन": "python",
    "c++": "cpp", "cpp": "cpp", "c plus plus": "cpp", "सी प्लस प्लस": "cpp",
    "java": "java", "जावा": "java",
    "javascript": "javascript", "js": "javascript", "जावास्क्रिप्ट": "javascript",
    "typescript": "typescript", "ts": "typescript", "टाइपस्क्रिप्ट": "typescript",
    "c": "c", "c language": "c", "c programming": "c", "सी": "c", "सी लैंग्वेज": "c", "सी भाषा": "c",
    "html": "html", "एचटीएमएल": "html",
    "css": "css", "सीएसएस": "css",
    "sql": "sql", "एसक्यूएल": "sql",
    "go": "go", "golang": "go",
    "rust": "rust",
}

KEYS: dict[str, str] = {}   # spoken -> pyautogui key or "a+b" hotkey


def _add_keys(target: str, *names: str):
    for n in names:
        KEYS[normalize(n)] = target


_add_keys("enter", "enter", "return", "एंटर", "एन्टर", "एंटर की")
_add_keys("esc", "escape", "esc", "एस्केप", "एस्केप की")
_add_keys("tab", "tab", "टैब", "टॅब")
_add_keys("space", "space", "spacebar", "स्पेस", "स्पेसबार")
_add_keys("backspace", "backspace", "बैकस्पेस", "बॅकस्पेस")
_add_keys("delete", "delete", "डिलीट")
_add_keys("up", "up", "up arrow", "ऊपर", "वर")
_add_keys("down", "down", "down arrow", "नीचे", "खाली")
_add_keys("left", "left", "left arrow", "बाएं", "डावा", "डावीकडे")
_add_keys("right", "right", "right arrow", "दाएं", "उजवा", "उजवीकडे")
_add_keys("home", "home", "होम")
_add_keys("end", "end", "एंड")
_add_keys("pageup", "page up", "पेज अप")
_add_keys("pagedown", "page down", "पेज डाउन")
_add_keys("ctrl+c", "copy", "कॉपी")
_add_keys("ctrl+v", "paste", "पेस्ट")
_add_keys("ctrl+x", "cut", "कट")
_add_keys("ctrl+z", "undo", "अनडू", "अन डू")
_add_keys("ctrl+y", "redo", "रीडू")
_add_keys("ctrl+a", "select all", "सब सिलेक्ट", "सर्व सिलेक्ट", "सिलेक्ट ऑल")
_add_keys("ctrl+s", "save", "सेव", "सेव्ह")
_add_keys("ctrl+t", "new tab", "नया टैब", "नवीन टॅब")
_add_keys("ctrl+w", "close tab", "टैब बंद", "टॅब बंद")
_add_keys("f5", "refresh", "reload", "रिफ्रेश", "रीफ्रेश")
_add_keys("f11", "full screen", "fullscreen", "फुल स्क्रीन")
for _i in range(1, 13):
    _add_keys(f"f{_i}", f"f{_i}", f"f {_i}")

_NOT_APPS = {normalize(x) for x in (
    "volume", "sound", "audio", "आवाज", "वॉल्यूम", "व्हॉल्यूम", "computer", "pc", "laptop", "कंप्यूटर", "कम्प्यूटर", "कॉम्प्युटर",
    "पीसी", "लैपटॉप", "लॅपटॉप", "screen", "स्क्रीन", "window", "विंडो", "wifi", "वाईफाई", "bluetooth", "recording", "रिकॉर्डिंग", "रेकॉर्डिंग",
    "timer", "टाइमर", "टायमर", "music", "gana", "गाना", "गाणे", "गाणं", "song", "video", "वीडियो", "व्हिडिओ", "everything", "सब", "सर्व", "सगळे")}

PRONOUNS = {normalize(x) for x in (
    "it", "this", "that", "इसे", "इसको", "उसे", "उसको", "यह", "ये", "वह", "वो", "ते", "तो", "ती", "हे", "हा", "ही", "याला", "त्याला",
    "this app", "that app", "this window", "it again", "इस ऐप", "ये ऐप", "हे ॲप", "ते ॲप")}

_user_alias: dict[str, str] = {}      # normalised alias -> app key (runtime additions)
_index: dict[tuple, dict] = {}


def _build_index():
    _index.clear()
    for kind, table in (("app", APPS), ("site", SITES), ("folder", FOLDERS)):
        for key, spec in table.items():
            for a in spec.get("alias", []) + [spec.get("en", ""), spec.get("hi", ""), spec.get("mr", "")]:
                n = normalize(a)
                if n:
                    _index.setdefault((kind, n), {"key": key})
    for n, key in _user_alias.items():
        _index[("app", n)] = {"key": key}


def add_app_alias(alias: str, app_key: str):
    _user_alias[normalize(alias)] = app_key
    _build_index()


def lookup(kind: str, spoken: str) -> str | None:
    """Exact (normalised) alias lookup. kind: app | site | folder."""
    if not _index:
        _build_index()
    hit = _index.get((kind, normalize(spoken)))
    return hit["key"] if hit else None


def all_aliases(kind: str) -> list[tuple[str, str]]:
    if not _index:
        _build_index()
    return [(n, v["key"]) for (k, n), v in _index.items() if k == kind]


def resolve_lang(spoken: str) -> str | None:
    n = normalize(spoken)
    for code, names in LANGS.items():
        if n in {normalize(x) for x in names} or n == code:
            return code
    return None


def resolve_key(spoken: str) -> str | None:
    n = normalize(spoken)
    n = n.removesuffix(" key").removesuffix(" की").strip()
    if n in KEYS:
        return KEYS[n]
    return None


def resolve_prog_lang(spoken: str) -> str | None:
    return PROG_LANGS.get(normalize(spoken))


def display_name(kind: str, key: str, lang: str) -> str:
    table = {"app": APPS, "site": SITES, "folder": FOLDERS}[kind]
    spec = table.get(key)
    if not spec:
        return key
    return spec.get(lang) or spec.get("en") or key


def is_not_app(name: str) -> bool:
    return normalize(name) in _NOT_APPS


def is_pronoun(name: str) -> bool:
    return normalize(name) in PRONOUNS
