"""Desktop adapter for the shared free-model router and loopback Ollama."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse

from pathlib import Path
from app.core.providers import FreeProvider, load_key, request
from functools import lru_cache


def _loopback(url):
    try:
        p = urllib.parse.urlsplit(url)
        return (p.scheme == 'http' and p.hostname in {'127.0.0.1', 'localhost', '::1'} and p.port != 0
                and not p.username and not p.password and p.path in {'', '/'} and not p.query and not p.fragment)
    except ValueError:
        return False


@lru_cache(maxsize=2)
def _router(key, models):
    return FreeProvider(key, models)


def router():
    path = os.environ.get('SUTRADHAR_DOTENV')
    try:
        key = load_key(Path(path) if path else None)
    except (OSError, UnicodeError):
        key = ''
    models = tuple(m.strip() for m in os.environ.get('SUTRADHAR_FREE_MODELS','').split(',') if m.strip())
    return _router(key, models)


_cache = {"t": 0.0, "up": False, "url": None, "models": []}


def list_ollama_models(url: str) -> list[str]:
    if not _loopback(url):
        return []
    if _cache["url"] == url and time.time() - _cache["t"] < 8 and _cache["up"]:
        return list(_cache["models"])
    try:
        data = request(url.rstrip("/") + "/api/tags", "", None, local=True)
        models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        _cache.update(t=time.time(), up=True, url=url, models=models)
        return list(models)
    except Exception:
        _cache.update(t=time.time(), up=False, url=url, models=[])
        return []


def maybe_start_ollama(url: str) -> bool:
    """Reuse a healthy local server, otherwise launch it hidden on the configured endpoint."""
    if not _loopback(url):
        return False
    if available(url):
        return True
    exe = shutil.which("ollama")
    if not exe:
        local = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")
        if os.path.exists(local):
            exe = local
    if not exe:
        return False
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        child = subprocess.Popen([exe, "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, creationflags=flags,
                                 env={**os.environ, "OLLAMA_HOST": url.rstrip("/")})
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            time.sleep(0.25)
            list_ollama_models(url)
            if _cache["url"] == url and _cache["up"]:
                return True
            if child.poll() is not None:
                break
    except OSError:
        pass
    return False


def available(url: str) -> bool:
    if _cache["url"] == url and time.time() - _cache["t"] < 5:
        return _cache["up"]
    return bool(list_ollama_models(url)) or (time.time() - _cache["t"] < 5 and _cache["up"])


def pick_ollama_model(url: str, preferred: str, *, code: bool = False) -> str:
    models = list_ollama_models(url)
    if not models:
        return preferred
    if preferred in models or any(m.startswith(preferred + ":") for m in models):
        return preferred
    if code:
        for m in models:
            if any(k in m.lower() for k in ("coder", "deepseek", "codellama", "qwen", "llama")):
                return m
    return models[0]


def generate(url: str, model: str, prompt: str, system: str = "", as_json: bool = False, timeout: int = 60, *, code: bool = False) -> str:
    if not _loopback(url):
        return ""
    chosen = pick_ollama_model(url, model, code=code)
    body = {"model": chosen, "prompt": prompt, "system": system, "stream": False,
            "options": {"temperature": 0.2}}
    if as_json:
        body["format"] = "json"
    return request(url.rstrip('/') + '/api/generate', '', body, local=True, timeout=timeout).get('response','').strip()


def smart_generate(url: str, model: str, prompt: str, system: str = '', *, as_json: bool = False,
                   online: bool = False, timeout: int = 35, code: bool = False, try_ollama: bool = True) -> str:
    if online:
        out = router().chat(prompt, system, as_json=as_json)
        if out:
            return out
    if try_ollama and available(url):
        try:
            return generate(url, model, prompt, system, as_json=as_json, timeout=timeout, code=code)
        except (OSError, ValueError, TypeError):
            pass
    return ''


def _extract_json_object(raw: str) -> dict | None:
    if not raw:
        return None
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I | re.S)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        m = re.search(r"\{.*\}", cleaned, re.S)
        if m:
            try:
                obj = json.loads(m.group(0))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
    return None


def plan(url: str, model: str, text: str, catalog: dict, *, memory_summary: str = "", online: bool = False,
         try_ollama: bool = True) -> list[dict] | None:
    """Translate free-form speech into validated JSON steps over our skill catalog."""
    if online:
        planned = router().propose(text, catalog)
        if planned:
            return planned
    menu = "\n".join(f"- {name}({', '.join(slots)})" for name, slots in catalog.items())
    mem_block = f"\nRecent desktop memory/context: {memory_summary}\n" if memory_summary else "\n"
    system = (
        "You convert a user's Windows desktop automation command (English, Hindi, Marathi or Hinglish) into JSON steps.\n"
        "Use ONLY these intents:\n" + menu + mem_block +
        "Reply strictly as JSON: {\"steps\":[{\"intent\":\"...\",\"slots\":{...}}]}.\n"
        "Slot values must be short strings or numbers (duration in seconds, level 0-100).\n"
        "Use recent desktop memory to resolve follow-ups (e.g., if VS Code was just opened and user asks to write C code, use code.generate with language='c').\n"
        "Never invent a recipient phone number, file path, or claim you executed actions.\n"
        "If the request is purely conversational or unsupported, reply {\"steps\":[]}."
    )
    try:
        raw = smart_generate(url, model, text, system, as_json=True, online=False, timeout=25, try_ollama=try_ollama)
        obj = _extract_json_object(raw)
        steps = obj.get("steps", []) if obj else None
        return steps if isinstance(steps, list) else None
    except Exception:
        return None
