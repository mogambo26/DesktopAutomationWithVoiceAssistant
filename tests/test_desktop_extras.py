"""Tests for the desktop_extras plugin: new intents only, no real desktop actions."""
from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace

import pytest

from sutradhar.core.engine import Engine
from sutradhar.core.store import Store
from sutradhar.nlu import parser
from sutradhar.skills import base as skills_base
from sutradhar.skills.base import REGISTRY


def make(tmp_path) -> Engine:
    return Engine(Store(tmp_path), load_plugins=True, restore_reminders=False)


def _plugin_globals() -> dict:
    return REGISTRY["monitor.start"].fn.__globals__


@pytest.mark.parametrize("text,intent", [
    ("monitor cpu", "monitor.start"),
    ("alert me when ram goes above 90", "monitor.start"),
    ("stop monitoring", "monitor.stop"),
    ("what are you monitoring", "monitor.status"),
    ("export memory", "memory.export"),
    ("network speed", "system.network_speed"),
    ("सीपीयू पर नज़र रखो", "monitor.start"),
    ("किस पर नज़र है", "monitor.status"),
    ("मेमोरी निर्यात करो", "memory.export"),
    ("नेटवर्क की गति", "system.network_speed"),
    ("सीपीयू वर लक्ष ठेवा", "monitor.start"),
    ("कशावर लक्ष आहे", "monitor.status"),
    ("मेमरी निर्यात करा", "memory.export"),
    ("नेटवर्क गती", "system.network_speed"),
    ("use hey deku", "wake.deku"),
    ("हे डेकू वेक वर्ड वापरा", "wake.deku"),
])
def test_new_phrases_parse_in_three_languages(tmp_path, text, intent):
    make(tmp_path)
    contracts = parser.parse_compound(text, wake_words=[], last_app=None)
    assert contracts and contracts[0].intent == intent


def test_monitor_start_status_and_stop(tmp_path):
    engine = make(tmp_path)
    assert engine.handle_text("alert me when cpu goes above 95")["ok"]
    monitor = _plugin_globals()["_MONITOR"]
    assert engine.settings["monitor_thresholds"]["cpu"] == 95
    assert monitor["thread"] is not None and monitor["thread"].daemon
    stop = monitor["stop"]
    status = engine.handle_text("what are you monitoring")
    assert status["ok"] and "CPU" in status["message"]
    assert engine.handle_text("stop monitoring")["ok"]
    assert monitor["thread"] is None and stop.is_set()


def test_monitor_reports_alert_on_crossing(monkeypatch):
    module = _plugin_globals()
    monkeypatch.setitem(module, "POLL_SECONDS", 0.01)
    monkeypatch.setitem(module, "COOLDOWN_SECONDS", 0.0)
    monkeypatch.setitem(module, "_reading", lambda metric: 99.0)
    seen: list[tuple] = []

    class Bus:
        def emit(self, event, **data):
            seen.append((event, data))

    stop = threading.Event()
    worker = threading.Thread(target=module["_watch"], args=(Bus(), {"cpu": 90.0}, stop, "en"), daemon=True)
    worker.start()
    time.sleep(0.1)
    stop.set()
    worker.join(2)
    assert not worker.is_alive()
    notes = [data["message"] for event, data in seen if event == "notify"]
    assert notes and "CPU" in notes[0] and "99%" in notes[0]


def test_monitor_without_known_metric_explains(tmp_path):
    engine = make(tmp_path)
    result = engine.handle_text("monitor flux capacitor")
    assert result["ok"] and "CPU" in result["message"]


def test_memory_export_writes_json(tmp_path, monkeypatch):
    engine = make(tmp_path)
    engine.memory.data["facts"]["city"] = "Pune"
    out = tmp_path / "export"
    monkeypatch.setenv("SUTRADHAR_EXPORT_DIR", str(out))
    assert engine.handle_text("export memory")["ok"]
    files = list(out.glob("sutradhar-memory-*.json"))
    assert len(files) == 1
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    assert payload["memory"]["facts"]["city"] == "Pune"


def test_hey_deku_variants_are_added_once(tmp_path):
    engine = make(tmp_path)
    assert engine.handle_text("use hey deku")["ok"]
    words = engine.settings["wake_words"]
    for variant in ("hey deku", "hey dekoo", "हे डेकू", "हे देकू"):
        assert variant in words
    count = len(words)
    assert engine.handle_text("use hey deku")["ok"]
    assert len(engine.settings["wake_words"]) == count


def test_network_speed_formats_rates(tmp_path, monkeypatch):
    engine = make(tmp_path)
    readings = iter([SimpleNamespace(bytes_recv=0, bytes_sent=0),
                     SimpleNamespace(bytes_recv=1_048_576, bytes_sent=524_288)])
    import psutil
    monkeypatch.setattr(psutil, "net_io_counters", lambda: next(readings))
    monkeypatch.setattr(skills_base.Ctx, "sleep", lambda self, seconds: True)
    result = REGISTRY["system.network_speed"].fn(skills_base.Ctx(engine, "en", threading.Event()))
    assert result.ok
    assert "2.0 MB" in result.text and "1.0 MB" in result.text
