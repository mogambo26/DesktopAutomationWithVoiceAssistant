"""Tests for Phase 1 browser automation: discovery, URL building, shortcuts and routing."""
from __future__ import annotations

import threading

import pytest

from sutradhar.core import browser
from sutradhar.core.engine import Engine
from sutradhar.core.store import Store
from sutradhar.nlu import parser
from sutradhar.platform_win import win
from sutradhar.skills.base import Ctx, REGISTRY


def desktop(tmp_path) -> tuple[Engine, Ctx]:
    engine = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    return engine, Ctx(engine, "en", threading.Event())


def test_key_for_three_languages():
    assert browser.key_for("Chrome") == "chrome"
    assert browser.key_for("क्रोम") == "chrome"
    assert browser.key_for("microsoft edge") == "edge"
    assert browser.key_for("फायरफॉक्स") == "firefox"
    assert browser.key_for("काहीतरी") is None


def test_to_url_forms():
    assert browser.to_url("example.com") == "https://example.com"
    assert browser.to_url("https://a.test/page") == "https://a.test/page"
    assert browser.to_url("hello world") == "https://www.google.com/search?q=hello+world"


def test_launch_url_uses_chosen_browser(monkeypatch, tmp_path):
    exe = tmp_path / "chrome.exe"
    exe.write_text("")
    monkeypatch.setattr(browser, "find", lambda key: exe if key == "chrome" else None)
    seen = []
    monkeypatch.setattr(browser.subprocess, "Popen", lambda args, **kw: seen.append(args))
    assert browser.launch_url("https://example.com", "chrome")
    assert seen == [[str(exe), "https://example.com"]]


def test_launch_url_falls_back_to_system_default(monkeypatch):
    monkeypatch.setattr(browser, "find", lambda key: None)
    seen = []
    monkeypatch.setattr(browser.webbrowser, "open", lambda url: seen.append(url) or True)
    assert browser.launch_url("https://example.com")
    assert seen == ["https://example.com"]


def test_press_find_types_query_then_enter(monkeypatch):
    keys, typed = [], []
    monkeypatch.setattr(win, "send_hotkey", lambda *vks: keys.append(vks) or True)
    monkeypatch.setattr(win, "type_unicode", lambda text: typed.append(text))
    assert browser.press("find", "hello")
    assert typed == ["hello"]
    assert keys == [(browser.CTRL, 0x46), (browser.ENTER,)]


def test_press_scroll_uses_mouse(monkeypatch):
    seen = []
    monkeypatch.setattr(win, "mouse_scroll", lambda delta: seen.append(delta) or True)
    assert browser.press("scroll_up") and seen == [3]
    assert browser.press("scroll_down") and seen == [3, -3]


def test_skill_opens_site_in_chosen_browser(tmp_path, monkeypatch):
    engine, ctx = desktop(tmp_path)
    opened = []
    monkeypatch.setattr(browser, "launch_url", lambda url, key=None: opened.append((url, key)) or True)
    result = REGISTRY["browser.control"].fn(ctx, action="open", query="example.com", browser="chrome")
    assert result.ok and opened == [("https://example.com", "chrome")]


def test_skill_refuses_shortcut_without_browser(tmp_path, monkeypatch):
    engine, ctx = desktop(tmp_path)
    monkeypatch.setattr(browser, "foreground_browser", lambda: None)
    result = REGISTRY["browser.control"].fn(ctx, action="new_tab")
    assert result.ok and "No browser" in result.render("en")


def test_skill_drives_focused_browser(tmp_path, monkeypatch):
    engine, ctx = desktop(tmp_path)
    pressed = []
    monkeypatch.setattr(browser, "foreground_browser", lambda: "chrome")
    monkeypatch.setattr(browser, "press", lambda action, query="": pressed.append((action, query)) or True)
    result = REGISTRY["browser.control"].fn(ctx, action="find", query="invoice")
    assert result.ok and pressed == [("find", "invoice")]


def test_skill_sets_default_browser(tmp_path):
    engine, ctx = desktop(tmp_path)
    assert REGISTRY["browser.control"].fn(ctx, action="default", query="edge").ok
    assert engine.settings["browser_default"] == "edge"


@pytest.mark.parametrize("text,action,slots", [
    ("next tab", "next_tab", {}),
    ("scroll the page down", "scroll_down", {}),
    ("browser history", "history", {}),
    ("find hello on page", "find", {"query": "hello"}),
    ("open example.com in chrome", "open", {"query": "example.com", "browser": "chrome"}),
    ("मागचा टॅब", "prev_tab", {}),
])
def test_browser_phrases_parse(text, action, slots):
    contracts = parser.parse_compound(text, wake_words=[], last_app=None)
    assert contracts and contracts[0].intent == "browser.control"
    assert contracts[0].slots.get("action") == action
    for key, value in slots.items():
        assert contracts[0].slots.get(key) == value
