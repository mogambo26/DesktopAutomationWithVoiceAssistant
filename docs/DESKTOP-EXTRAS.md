# Desktop extras: audit and additions

This note records what was checked in this workspace, what was added, and what
still needs work. Existing files were left untouched; everything below was
added as new files.

## Verified in this pass

- Full source tree read: `app/`, `sutradhar/`, `plugins/`, `scripts/`, `tests/`,
  `web/`, `docs/`, `build/`, `README.md`, `PROGRESS.md`, `requirements*.txt`.
- Test suite: **103 passed** in the full serial run
  (`.\.venv\Scripts\python.exe -B -m pytest -q tests`).
- `.\dev.ps1 check` compiles every source tree without errors.

## Feature inventory

| Area from the specification | Where it lives | Status |
|---|---|---|
| Language-neutral Intent Contract, EN/HI/MR read-back | `nlu/parser.py`, `i18n/strings*.py` | Present |
| Cross-script matching, Hinglish, number/time/phone parsing | `i18n/{normalize,match,lexicon}.py` | Present |
| ~60 command families (138 registered IDs) | `nlu/intents*.py`, `skills/*` | Present |
| Context follow-ups ("close it", repeat) | `core/conversation.py`, `core/engine.py` | Present |
| Teachable phrases and habits (opt-in) | `core/learn.py`, `skills/{teaching,habits}.py` | Present |
| Ghost Run countdown + voice kill switch | `core/engine.py`, `voice/service.py` | Present |
| Risk levels and confirmation | `core/engine.py`, `skills/base.py` | Present |
| Free OpenRouter router -> Ollama -> rules | `core/llm.py`, `core/free_agent.py` | Present (cloud defaults off) |
| Skills: apps, automation, coding, convert, docs, files, games, info, integrations, macros, memory, messaging, notes, recording, screen, system, translate, web, windowsctl | `skills/*` | Present |
| Email compose / draft / SMTP / mailto | `skills/mail.py` | Present; AI drafting and voice edits missing |
| Timers and reminders (SQLite, recurrence, catch-up) | `skills/notes.py`, `core/scheduler.py` | Present |
| System stats and battery | `skills/system.py` | Present |
| Threshold monitoring with notifications | `plugins/desktop_extras.py` | **Added now** (session only) |
| Live network speed | `plugins/desktop_extras.py` | **Added now** |
| Memory export | `plugins/desktop_extras.py` | **Added now** (JSON snapshot) |
| Hey Deku wake variants | `plugins/desktop_extras.py` | **Added now** (`use hey deku`) |
| Wake sensitivity slider | would need `ui/dashboard.py`, `voice/service.py`, `core/store.py` | Missing |
| Dedicated Hey Deku keyword spotter | `voice/keyword.py` is an openwakeword hey-jarvis model | Missing (text wake works through the Whisper loop) |
| Speaker verification, enrollment | `voice/identity.py`, `voice/service.py` | Present (needs optional `resemblyzer`) |
| STT (Google / faster-whisper), TTS (edge-tts / Piper / SAPI) | `voice/{stt,tts,fx}.py` | Present; live audio needs manual QA |
| Orb, HUD, dashboard, 3D web dashboard, classic fallback, overlay | `ui/*`, `web/*` | Present |
| Flicker fixes | `sutradhar/memory/ui_flicker_fixes.md` | Documented; frame-time measurement is manual QA |
| Hidden launch, tray, single instance, hotkeys, autostart | `start_sutradhar.pyw`, `ui/*`, `platform_win/win.py` | Present |
| Packaging (PyInstaller, NSIS, icon) | `build/*` | Present |
| OCR and click-by-text | `core/screenocr.py`, `skills/screen.py` | Present (Tesseract + language data needed) |
| OpenCV template matching | - | Missing (`cv2` is not a dependency) |
| Calendar (ICS) and news | - | Missing |
| WhatsApp native / assisted / web | `skills/messaging.py`, `core/whatsapp_*.py` | Present; real app needs manual QA |
| Plugin system | `plugin_api.py`, `plugins/example_plugin.py` | Present; added `plugins/desktop_extras.py` |
| Local API console | `api/*` | Present |

## What was added

1. `plugins/desktop_extras.py` - drop-in plugin, auto-discovered like
   `example_plugin.py`, registering five new multilingual command families:

   | Command (EN / HI / MR) | Intent |
   |---|---|
   | monitor cpu / सीपीयू पर नज़र रखो / सीपीयू वर लक्ष ठेवा | `monitor.start` |
   | stop monitoring / निगरानी बंद करो / लक्ष ठेवणे बंद करा | `monitor.stop` |
   | what are you monitoring / किस पर नज़र है / कशावर लक्ष आहे | `monitor.status` |
   | export memory / मेमोरी निर्यात करो / मेमरी निर्यात करा | `memory.export` |
   | network speed / नेटवर्क की गति / नेटवर्क गती | `system.network_speed` |
   | use hey deku / हे डेकू वेक वर्ड इस्तेमाल करो / हे डेकू वेक वर्ड वापरा | `wake.deku` |

   The monitor runs in a daemon thread, polls every 5 s, uses a 5-point
   hysteresis and a 5-minute cooldown, and emits the existing `notify` and
   `timer_alert` events so the tray and orb react with no UI code. Thresholds
   are saved in settings (`monitor_thresholds`). Watching does not restart by
   itself after the app restarts, because a plugin cannot hook startup without
   editing the core.

2. `tests/test_desktop_extras.py` - 22 tests: EN/HI/MR parsing, start/status/
   stop lifecycle, threshold alert emission, unknown-metric reply, memory
   export contents, network rate formatting, and idempotent Hey Deku variants.

3. `dev.ps1`, `requirements-dev.txt`, `docs/DEV-WORKFLOW.md` - faster
   development loop (see below).

Nothing was deleted. No existing file was modified.

## Development speed

| Command | Wall time |
|---|---|
| Full suite, serial | 47.3 s |
| `.\dev.ps1 test-fast` (parallel, WebEngine file excluded) | 5.5 s |
| Qt WebEngine file alone | ~45 s |

See `docs/DEV-WORKFLOW.md` for the measured comparison and the known
order-dependence of `tests/test_webui.py`.

## Manual QA checklist

1. `Hey Deku` (after `use hey deku`) with the wake toggle on, in all four
   spellings; check the orb wake status.
2. Monitor: say "monitor cpu" with a low threshold, wait for the notification,
   then "stop monitoring".
3. "network speed" while downloading a file.
4. "export memory" and open the JSON in `Documents`.
5. Voice enrollment, My-voice-only mode, and impostor rejection.
6. Email draft -> approve -> mailto, then SMTP with a keyring app password.
7. WhatsApp send, Office font edits, OBS recording and screen translation on a
   real desktop.
8. Orb drag/snap/multi-monitor reset; dashboard resize and "Quit completely".
