from contextlib import nullcontext
from types import SimpleNamespace

from sutradhar.platform_win import win
from sutradhar.skills import system


def test_system_brightness_clicks_report_failure_without_speech(tmp_path, monkeypatch):
    from sutradhar.core.engine import Engine
    from sutradhar.core.store import Store
    engine = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    utterances = []
    engine.speaker = lambda text, lang: utterances.append(text)
    monkeypatch.setattr(win, "get_brightness", lambda: None)
    for _ in range(3):
        result = engine.handle_text("brightness up", "system_button")
        assert not result["ok"] and result["message"]
    assert not utterances


def test_brightness_write_needs_verified_readback(monkeypatch):
    monkeypatch.setattr(win, "run_ps", lambda script: (0, ""))
    assert not win.set_brightness(80)
    monkeypatch.setattr(win, "run_ps", lambda script: (0, "verified") if "Invoke-CimMethod" in script else (1, ""))
    assert win.set_brightness(80)


def test_mute_is_idempotent_and_uses_the_default_endpoint(monkeypatch):
    muted = []
    endpoint = SimpleNamespace(SetMute=lambda flag, _: muted.append(flag))
    monkeypatch.setattr(win, "com_apartment", nullcontext)
    monkeypatch.setattr(win, "_endpoint", lambda: endpoint)
    assert all(win.set_mute(flag) for flag in (True, True, False, False))
    assert muted == [1, 1, 0, 0]


def test_audio_failure_does_not_toggle_mute_or_claim_exact_volume(monkeypatch):
    def missing():
        raise OSError("no default speaker")
    monkeypatch.setattr(win, "com_apartment", nullcontext)
    monkeypatch.setattr(win, "_endpoint", missing)
    monkeypatch.setattr(win, "IS_WIN", True)
    keys = []
    monkeypatch.setattr(win, "tap_vk", lambda *args: keys.append(args) or False)
    assert not system.vol_mute(None).ok and not system.vol_set(None, 37).ok
    assert keys == []
    assert not system.vol_up(None).ok
    assert keys == [(win.VK["vol_up"], 5)]


def test_relative_volume_reports_failed_write(monkeypatch):
    monkeypatch.setattr(win, "get_volume", lambda: 41)
    monkeypatch.setattr(win, "set_volume", lambda level: False)
    assert not system.vol_down(None).ok


def test_screen_ocr_preserves_marathi_for_hindi_translation(monkeypatch, tmp_path):
    import threading
    from PIL import Image
    from sutradhar.core.engine import Engine
    from sutradhar.core.store import Store
    from sutradhar.core import screenocr
    from sutradhar.skills import translate
    from sutradhar.skills.base import Ctx
    eng = Engine(Store(tmp_path), load_plugins=False)
    ctx = Ctx(eng, "en", threading.Event())
    words = "हे माझे काम आहे".split()
    data = dict(text=words, conf=[90]*4, block_num=[1]*4, par_num=[1]*4,
                line_num=[1]*4, left=[0, 22, 44, 66], top=[0]*4, width=[21]*4, height=[15]*4)
    pt = SimpleNamespace(image_to_data=lambda *args, **kw: data, Output=SimpleNamespace(DICT="dict"))
    monkeypatch.setattr(screenocr, "tesseract", lambda: (pt, "eng+hin+mar"))
    provider = translate._translator(ctx)
    calls = []
    monkeypatch.setattr(provider, "_google", lambda text, target: calls.append((text, target)) or "यह मेरा काम है")
    assert translate.translate_screen_once(ctx, "hi", Image.new("RGB", (100, 40))) == (1, "google")
    assert calls == [("हे माझे काम आहे", "hi")]
