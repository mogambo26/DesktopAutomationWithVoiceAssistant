from unittest.mock import Mock

from sutradhar.core import llm


def test_running_server_with_no_models_is_reused(monkeypatch):
    monkeypatch.setattr(llm, "_cache", {})
    monkeypatch.setitem(llm._cache, "url", None)
    monkeypatch.setattr(llm, "request", lambda *args, **kw: {"models": []})
    spawn = Mock()
    monkeypatch.setattr(llm.subprocess, "Popen", spawn)
    assert llm.maybe_start_ollama("http://localhost:11434")
    spawn.assert_not_called()


def test_launches_once_on_configured_loopback(monkeypatch):
    endpoint = "http://127.0.0.1:11435"
    spawn = Mock()
    def tags(*args, **kw):
        if not spawn.called:
            raise ConnectionRefusedError()
        return {"models": [{"name": "local-test"}]}
    monkeypatch.setattr(llm, "_cache", {"url": None})
    monkeypatch.setattr(llm, "request", tags)
    monkeypatch.setattr(llm.shutil, "which", lambda _: "ollama.exe")
    monkeypatch.setattr(llm.subprocess, "Popen", spawn)
    assert not llm.maybe_start_ollama("http://example.test")
    assert llm.maybe_start_ollama(endpoint)
    assert llm.maybe_start_ollama(endpoint)
    assert spawn.call_count == 1
    assert spawn.call_args.args[0] == ["ollama.exe", "serve"]
    assert spawn.call_args.kwargs["env"]["OLLAMA_HOST"] == endpoint
