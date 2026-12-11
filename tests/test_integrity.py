"""Guards against the classic failure of multilingual apps: a command that exists in one language only."""
import re

from sutradhar.core.engine import Engine
from sutradhar.core.events import EventBus
from sutradhar.core.store import Store
from sutradhar.i18n import strings as st
from sutradhar.nlu.intents import CATALOG
from sutradhar.nlu.parser import example_phrases
from sutradhar.skills.base import REGISTRY
from sutradhar.voice.recorder import EndpointDetector

ENGINE_HANDLED = {"assistant.stop", "assistant.repeat"}
BUILTIN = [i for i in CATALOG]          # snapshot at import time, before any test registers plugin intents


def test_every_intent_has_a_skill(tmp_path):
    Engine(Store(tmp_path), EventBus(), load_plugins=False)
    missing = [i for i in BUILTIN if i not in REGISTRY and i not in ENGINE_HANDLED]
    assert not missing, missing


def test_every_intent_is_speakable_in_all_three_languages():
    for intent in BUILTIN:
        for lang in ("en", "hi", "mr"):
            assert example_phrases(lang).get(intent), f"{intent} has no {lang} phrase"


def test_every_intent_has_echo_in_all_languages():
    for intent in BUILTIN:
        entry = st.S.get(f"echo.{intent}")
        assert entry, intent
        assert entry["hi"] != entry["en"], intent
        assert entry["mr"], intent


def test_placeholders_match_across_languages():
    for key, entry in st.S.items():
        sets = {lang: set(re.findall(r"\{(\w+)\}", txt)) for lang, txt in entry.items()}
        assert sets["en"] == sets["hi"] == sets["mr"], (key, sets)


def test_every_result_key_used_by_skills_exists():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1] / "sutradhar"
    used = set()
    for f in list((root / "skills").glob("*.py")) + [root / "core" / "engine.py"]:
        used |= set(re.findall(r'["\']((?:r|m)\.[a-z_]+)["\']', f.read_text(encoding="utf-8")))
    assert not [k for k in used if k not in st.S], [k for k in used if k not in st.S]


def test_endpoint_detector():
    d = EndpointDetector()
    states = [d.feed(x) for x in [60] * 12 + [1500] * 40 + [60] * 40]
    assert "end" in states and d.started
    quiet = EndpointDetector(no_speech_timeout=1.0)
    assert "timeout" in [quiet.feed(60) for _ in range(60)]
