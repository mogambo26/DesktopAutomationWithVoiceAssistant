"""Desktop extras: threshold monitor, memory export and live network speed.

Drop-in plugin -- discovered and loaded by the engine like ``example_plugin.py``.
No core file is modified: it only registers new intents through the plugin API.

New commands (EN / HI / MR)::

    monitor cpu                     watch CPU, RAM, battery or disk
    alert me when ram goes above 90 threshold alerts (persisted in settings)
    stop monitoring                 stop the background watcher
    what are you monitoring         status + current readings
    export memory                   write a JSON snapshot to Documents
    network speed                   live download / upload rate
    use hey deku                    add Hey Deku wake-word variants

The watcher runs in a daemon thread and emits the same ``notify`` and
``timer_alert`` events as reminders, so the tray, HUD and orb react without any
UI code here. Thresholds are saved, but watching starts only when you ask for
it (there is no startup hook a plugin may use without touching the core).
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

try:                                    # psutil is a core dependency, stay importable without it
    import psutil
except ImportError:                     # pragma: no cover - exercised only on a broken install
    psutil = None                       # type: ignore[assignment]

from sutradhar.i18n.normalize import normalize
from sutradhar.plugin_api import phrases, say, skill

# --------------------------------------------------------------------------- monitor state
_MONITOR_LOCK = threading.Lock()
_MONITOR: dict = {"stop": None, "thread": None, "thresholds": {}}
POLL_SECONDS = 5.0
COOLDOWN_SECONDS = 300.0
RECOVER_MARGIN = 5.0

_METRICS = ("cpu", "ram", "battery", "disk")
_ALIASES = {
    "cpu": ("cpu", "processor", "सीपीयू", "प्रोसेसर"),
    "ram": ("ram", "memory", "रैम", "रॅम", "मेमरी", "मेमोरी", "स्मृति"),
    "battery": ("battery", "charge", "बैटरी", "बॅटरी", "चार्ज"),
    "disk": ("disk", "storage", "drive", "डिस्क", "स्टोरेज", "जगह", "जागा"),
}
_LABELS = {
    "en": {"cpu": "CPU", "ram": "RAM", "battery": "Battery", "disk": "Disk"},
    "hi": {"cpu": "सीपीयू", "ram": "रैम", "battery": "बैटरी", "disk": "डिस्क"},
    "mr": {"cpu": "सीपीयू", "ram": "रॅम", "battery": "बॅटरी", "disk": "डिस्क"},
}


def _lang(lang: str | None) -> str:
    return lang if lang in ("en", "hi", "mr") else "en"


def _t(lang: str | None, en: str, hi: str, mr: str) -> str:
    return {"en": en, "hi": hi, "mr": mr}[_lang(lang)]


def _hit(name: str, text: str) -> bool:
    key = normalize(name)
    if not key:
        return False
    if key.isascii():
        return re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", text) is not None
    return key in text


def _metrics(query: str | None) -> list[str]:
    text = normalize(query or "")
    return [m for m in _METRICS if any(_hit(alias, text) for alias in _ALIASES[m])]


def _reading(metric: str) -> float | None:
    """Current percentage for a metric, or None when the machine can't report it."""
    if psutil is None:
        return None
    try:
        if metric == "cpu":
            return float(psutil.cpu_percent(interval=None))
        if metric == "ram":
            return float(psutil.virtual_memory().percent)
        if metric == "disk":
            return float(psutil.disk_usage(Path.home().anchor or "/").percent)
        battery = psutil.sensors_battery()
        return None if battery is None else float(battery.percent)
    except (OSError, AttributeError, ValueError):
        return None


def _is_low(metric: str) -> bool:
    return metric == "battery"          # battery alerts when it drops, the rest when they rise


def _crossed(metric: str, value: float, level: float) -> bool:
    return value <= level if _is_low(metric) else value >= level


def _recovered(metric: str, value: float, level: float) -> bool:
    return value >= level + RECOVER_MARGIN if _is_low(metric) else value <= level - RECOVER_MARGIN


def _alert_text(metric: str, value: float, level: float, lang: str) -> str:
    label = _LABELS[_lang(lang)][metric]
    return _t(lang,
              f"{label} is at {value:.0f}% (threshold {level:.0f}%).",
              f"{label} {value:.0f}% पर है (सीमा {level:.0f}%)।",
              f"{label} {value:.0f}% वर आहे (मर्यादा {level:.0f}%).")


def _watch(bus, thresholds: dict[str, float], stop: threading.Event, lang: str) -> None:
    last: dict[str, float] = {}
    while not stop.wait(POLL_SECONDS):
        for metric, level in list(thresholds.items()):
            value = _reading(metric)
            if value is None:
                continue
            now = time.monotonic()
            if _crossed(metric, value, level):
                if now - last.get(metric, -COOLDOWN_SECONDS) >= COOLDOWN_SECONDS:
                    last[metric] = now
                    bus.emit("notify", title="Sutradhar", message=_alert_text(metric, value, level, lang))
                    bus.emit("timer_alert")
            elif _recovered(metric, value, level):
                last.pop(metric, None)   # re-arm after a real recovery (hysteresis)


def _stop_watching() -> None:
    stop = _MONITOR.get("stop")
    if stop is not None:
        stop.set()
    _MONITOR.update(stop=None, thread=None, thresholds={})


# --------------------------------------------------------------------------- commands
phrases("monitor.start",
        "en: monitor {query} | watch {query} | keep an eye on {query} | alert me when {query} goes above {level}\n"
        "hi: {query} पर नज़र रखो | {query} की निगरानी रखो | जब {query} {level} से ऊपर जाए तो बताओ\n"
        "mr: {query} वर लक्ष ठेवा | {query} ची देखरेख ठेवा | जेव्हा {query} {level} पेक्षा जास्त झाले तर सांगा")

phrases("monitor.stop",
        "en: stop monitoring | stop the monitor | stop watching\n"
        "hi: निगरानी बंद करो | मॉनिटर बंद करो\n"
        "mr: लक्ष ठेवणे बंद करा | मॉनिटर बंद करा")

phrases("monitor.status",
        "en: monitor status | what are you monitoring\n"
        "hi: निगरानी स्थिति | किस पर नज़र है\n"
        "mr: लक्ष स्थिती | कशावर लक्ष आहे")

phrases("memory.export",
        "en: export memory | back up memory | save memory to a file\n"
        "hi: मेमोरी निर्यात करो | मेमरी निर्यात करो | मेमोरी का बैकअप लो\n"
        "mr: मेमरी निर्यात करा | मेमोरी निर्यात करा | मेमरीचा बॅकअप घ्या")

phrases("system.network_speed",
        "en: network speed | internet speed | how fast is my internet | check network speed\n"
        "hi: नेटवर्क की गति | इंटरनेट की गति | नेटवर्क स्पीड\n"
        "mr: नेटवर्क गती | इंटरनेट गती | नेटवर्क स्पीड")

phrases("wake.deku",
        "en: use hey deku | switch wake word to hey deku | wake word hey deku\n"
        "hi: हे डेकू वेक वर्ड इस्तेमाल करो | वेक वर्ड हे डेकू करो\n"
        "mr: हे डेकू वेक वर्ड वापरा | वेक वर्ड हे डेकू करा")

# The wake loop matches what the offline speech model hears against these words,
# so adding variants here takes effect on the next phrase -- no model retraining.
DEKU_VARIANTS = ("hey deku", "hey dekoo", "हे डेकू", "हे देकू")


@skill("monitor.start")
def monitor_start(ctx, query: str | None = None, level: float | None = None):
    metrics = _metrics(query)
    if not metrics:
        return say(_t(ctx.lang,
                      "Tell me what to watch: CPU, RAM, battery or disk.",
                      "किस पर नज़र रखनी है? सीपीयू, रैम, बैटरी या डिस्क।",
                      "कशावर लक्ष ठेवायचे? सीपीयू, रॅम, बॅटरी किंवा डिस्क."))
    if psutil is None:
        return say(_t(ctx.lang, "System monitoring is unavailable (psutil is missing).",
                      "सिस्टम निगरानी उपलब्ध नहीं है (psutil नहीं मिला)।",
                      "सिस्टम देखरेख उपलब्ध नाही (psutil सापडला नाही)."), ok=False)
    thresholds = {m: float(level if level is not None else (20 if m == "battery" else 90)) for m in metrics}
    with _MONITOR_LOCK:
        _stop_watching()
        stop = threading.Event()
        thread = threading.Thread(target=_watch, args=(ctx.bus, thresholds, stop, ctx.lang),
                                  daemon=True, name="Sutradhar-Monitor")
        _MONITOR.update(stop=stop, thread=thread, thresholds=dict(thresholds))
        thread.start()
    saved = dict(ctx.settings.get("monitor_thresholds") or {})
    saved.update(thresholds)
    ctx.settings["monitor_thresholds"] = saved
    parts = [f"{_LABELS[_lang(ctx.lang)][m]} {thresholds[m]:.0f}%" for m in metrics]
    return say(_t(ctx.lang,
                  "Watching " + ", ".join(parts) + ". I will alert you when a limit is crossed.",
                  ", ".join(parts) + " पर नज़र है। सीमा पार होने पर बताऊंगा।",
                  ", ".join(parts) + " वर लक्ष आहे. मर्यादा ओलांडल्यावर सांगेन."))


@skill("monitor.stop")
def monitor_stop(ctx):
    with _MONITOR_LOCK:
        was_running = _MONITOR.get("thread") is not None
        _stop_watching()
    return say(_t(ctx.lang,
                  "Monitoring stopped." if was_running else "Nothing is being monitored.",
                  "निगरानी बंद कर दी।" if was_running else "अभी कुछ भी निगरानी में नहीं है।",
                  "लक्ष ठेवणे बंद केले." if was_running else "सध्या काहीही देखरेखीत नाही."))


@skill("monitor.status")
def monitor_status(ctx):
    with _MONITOR_LOCK:
        thresholds = dict(_MONITOR.get("thresholds") or {})
    if not thresholds:
        return say(_t(ctx.lang, "Nothing is being monitored.", "अभी कुछ भी निगरानी में नहीं है।",
                      "सध्या काहीही देखरेखीत नाही."), answer=True)
    rows = []
    for metric, level in thresholds.items():
        value = _reading(metric)
        label = _LABELS[_lang(ctx.lang)][metric]
        rows.append(f"{label} {level:.0f}%" + ("" if value is None else f" (now {value:.0f}%)"))
    return say(_t(ctx.lang, "Watching " + ", ".join(rows) + ".",
                  "निगरानी: " + ", ".join(rows) + "।",
                  "देखरेख: " + ", ".join(rows) + "."), answer=True)


@skill("memory.export")
def memory_export(ctx):
    memory = getattr(ctx.engine, "memory", None)
    if memory is None or not hasattr(memory, "data"):
        return say(_t(ctx.lang, "Memory is not available in this session.",
                      "इस सत्र में मेमोरी उपलब्ध नहीं है।",
                      "या सत्रात मेमरी उपलब्ध नाही."), ok=False)
    folder = Path(__import__("os").environ.get("SUTRADHAR_EXPORT_DIR") or (Path.home() / "Documents"))
    try:
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"sutradhar-memory-{time.strftime('%Y%m%d-%H%M%S')}.json"
        payload = {"exported_at": time.strftime("%Y-%m-%d %H:%M:%S"), "memory": memory.data}
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        return say(_t(ctx.lang, "I could not write the memory file.",
                      "मेमोरी फ़ाइल नहीं लिख सका।",
                      "मेमरी फाइल लिहू शकलो नाही."), ok=False)
    return say(_t(ctx.lang, "Memory exported to your Documents folder.",
                  "मेमोरी आपके डॉक्यूमेंट्स फ़ोल्डर में निर्यात हो गई।",
                  "मेमरी तुमच्या डॉक्युमेंट्स फोल्डरमध्ये निर्यात झाली."), data={"path": str(target)})


@skill("wake.deku")
def wake_deku(ctx):
    words = [w for w in (ctx.settings.get("wake_words") or []) if w]
    added = [w for w in DEKU_VARIANTS if w not in words]
    if added:
        ctx.settings["wake_words"] = words + added
    return say(_t(ctx.lang,
                  "Wake word is Hey Deku. Say Hey Deku or one of its variants." if added
                  else "Hey Deku is already a wake word.",
                  "वेक वर्ड अब हे डेकू है। हे डेकू या उसका कोई रूप बोलिए।" if added
                  else "हे डेकू पहले से वेक वर्ड है।",
                  "वेक वर्ड आता हे डेकू आहे. हे डेकू किंवा त्याचे रूप बोला." if added
                  else "हे डेकू आधीच वेक वर्ड आहे."))


def _rate(value: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{value:.0f} B"
        value /= 1024
    return f"{value:.1f} GB"


@skill("system.network_speed")
def network_speed(ctx):
    if psutil is None:
        return say(_t(ctx.lang, "Network counters are unavailable (psutil is missing).",
                      "नेटवर्क काउंटर उपलब्ध नहीं हैं (psutil नहीं मिला)।",
                      "नेटवर्क काउंटर उपलब्ध नाहीत (psutil सापडला नाही)."), ok=False)
    before = psutil.net_io_counters()
    if not ctx.sleep(0.5):
        return say(_t(ctx.lang, "Cancelled.", "रद्द किया।", "रद्द केले."), ok=False)
    after = psutil.net_io_counters()
    down = (after.bytes_recv - before.bytes_recv) / 0.5
    up = (after.bytes_sent - before.bytes_sent) / 0.5
    return say(_t(ctx.lang,
                  f"Download {_rate(down)} per second, upload {_rate(up)} per second.",
                  f"डाउनलोड {_rate(down)} प्रति सेकंड, अपलोड {_rate(up)} प्रति सेकंड।",
                  f"डाउनलोड {_rate(down)} प्रति सेकंद, अपलोड {_rate(up)} प्रति सेकंद."), answer=True)
