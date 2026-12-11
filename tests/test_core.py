"""Tests of the new core only; no real provider or desktop actions."""
from pathlib import Path
from time import time
import json

from app.core.builtin import register_core
from app.core.engine import Engine, Registry
from app.core.model import Action, Origin, Outcome, Risk, Slot, Spec
from app.core.plugins import load_example
from app.core.providers import FreeProvider, LocalProvider, load_key
from app.core.storage import Storage


def make(tmp_path, **kw):
    store = Storage(tmp_path/'data.sqlite3')
    registry = Registry()
    register_core(registry, store)
    return Engine(store, registry, **kw)


def test_legacy_catalog_and_local_command(tmp_path):
    engine = make(tmp_path)
    assert len(engine.registry.actions) == 138
    assert engine.submit('calculate 2 + 3').message == '5'
    assert engine.submit('नमस्ते').message == 'नमस्ते!'
    assert engine.submit('नमस्कार').status == 'done'


def test_stop_and_confirmation(tmp_path):
    engine = make(tmp_path)
    engine.submit('note important')
    p = engine.dispatch((Action('notes.clear'),), Origin.TEXT, 'en')
    assert p.status == 'confirmation'
    assert engine.confirm(p.token).status == 'denied'
    engine.stop()
    assert engine.confirm(p.token, trusted_local=True).status == 'expired'
    assert engine.storage.list('note') == ['important']
    p = engine.dispatch((Action('notes.clear'),), Origin.TEXT, 'en')
    assert engine.confirm(p.token, trusted_local=True).status == 'done'
    assert engine.confirm(p.token, trusted_local=True).status == 'expired'


def test_countdown_cancels_action(tmp_path):
    calls = []
    def emit(name, **kw):
        if name == 'countdown':
            engine.stop()
    engine = make(tmp_path, emit=emit)
    engine.registry.register(Spec('input.click', Risk.MEDIUM, {}, lambda *_: calls.append(1)))
    assert engine.dispatch((Action('input.click'),), Origin.VOICE, 'en').status == 'cancelled'
    assert not calls


def test_reminder_not_discarded_after_restart(tmp_path):
    path = tmp_path/'data.sqlite3'
    store = Storage(path)
    i = store.schedule(time()-60, 'missed reminder')
    restored = Storage(path)
    assert restored.due()[0][::2] == (i, 'missed reminder')
    restored.acknowledge(i)
    assert not Storage(path).due()


def test_privacy_free_route_and_recognized_offline(tmp_path):
    requests = []
    def fake(url, key, body):
        requests.append((url,body))
        if body is None:
            return {'data':[{'id':'first:free'}]}
        if body['model']=='first:free':
            raise OSError('quota')
        return {'choices':[{'message':{'content':json.dumps({'steps':[{'intent':'info.time','slots':{}}]})}}]}
    provider = FreeProvider('test-only', ('paid','first:free'), fake)
    engine = make(tmp_path, providers=(provider,))
    engine.storage.add('fact','NEVER-SHARE')
    engine.storage.set_enabled('cloud_ai', True)
    assert engine.submit('calculate 2 + 3').status == 'done'
    assert not requests
    assert engine.submit('zzzxvvj').status == 'confirmation'
    assert 'NEVER-SHARE' not in repr(requests)
    assert [b['model'] for _,b in requests if b] == ['first:free','openrouter/free']
    engine.storage.set_enabled('share_memory', True)
    engine.submit('zzzxvvj')
    assert 'NEVER-SHARE' in repr(requests[-1])
    engine.storage.set_enabled('force_offline', True)
    count = len(requests)
    engine.submit('zzzxvvj')
    assert len(requests) == count


def test_plugin_compat_and_fake_mute(tmp_path):
    engine = make(tmp_path)
    calls = []
    path = Path(__file__).resolve().parents[1]/'plugins'/'example_plugin.py'
    load_example(path, engine.registry, engine.storage, lambda: calls.append(1) or True)
    assert 'dark mode' in engine.submit('tell me a joke').message
    assert engine.submit('focus mode for 5 minutes').status == 'done'
    assert calls == [1]
    assert engine.storage.due(time()+360)[0][2] == 'Focus time is over'


def test_loopback_fallback_does_not_share_memory(tmp_path):
    class Unavailable:
        def propose(self, *_):
            return []
    requests = []
    def fake(url, key, body):
        requests.append((url, key, body))
        return {'response': json.dumps({'steps':[{'intent':'info.date','slots':{}}]})}
    engine = make(tmp_path, providers=(Unavailable(),), local_provider=LocalProvider('local-test', fake))
    engine.storage.set_enabled('cloud_ai', True)
    engine.storage.set_enabled('share_memory', True)
    engine.storage.add('fact','private-fact')
    proposal = engine.submit('zzzxvvj')
    assert proposal.status == 'confirmation'
    assert requests[0][0] == 'http://127.0.0.1:11434/api/generate'
    assert 'private-fact' not in repr(requests)
    assert engine.confirm(proposal.token, trusted_local=True).status == 'done'


def test_dotenv_not_executed(tmp_path, monkeypatch):
    monkeypatch.delenv('OPENROUTER_API_KEY', raising=False)
    path = tmp_path/'.env'
    path.write_text('OTHER=ignored\nOPENROUTER_API_KEY="test-only"\n')
    assert load_key(path) == 'test-only'
