# Phase 1 — guarded baseline report

Windows 11, isolated Python 3.12 environment at `.venv/`. Test dependencies installed there, not in global Python. The test copy is `.baseline/original/`; 154 copied text sources matched the original SHA-256 hashes after testing. No original source, bundled executable, model or launcher was executed in place. The copy omits binaries, bytecode, runtime logs and credential-bearing launcher. The manifest covers copied files, not omitted files.

From the sibling rebuild folder in Git Bash:

```bash
.venv/Scripts/python.exe -I -B .baseline/run_baseline.py
```

Exact dependencies are in `.baseline/requirements-final.txt`; output is `.baseline/pytest-final.log`. The external runner points pytest at the copied test tree, sets temporary home/user data, strips provider credentials, denies non-loopback Python sockets, restricts subprocess launches to FFmpeg and Tesseract, and substitutes desktop/mic/COM/clipboard/messaging entry points. Local fixture servers and local Qt offscreen rendering are permitted. This is a guard for known tests, not a security sandbox for arbitrary archives or native subprocesses. Three portability adaptations: Arial for a Linux-only fixture font path, simulated non-Windows dispatch for tests that intentionally have no native target, and Windows parsing of the subprocess audit event for FFmpeg/Tesseract. Neither app nor test source was patched.

| Run | Passed | Failed | Skipped | Deselected | Notes |
|---|---:|---:|---:|---:|---|
| Initial guarded run | 216 | 10 | 1 | 1 | Linux-only font paths, guarded native focus expectations, Windows subprocess guard bug and WhatsApp fixture drift |
| Portability pass | 221 | 5 | 1 | 1 | Three cross-script OCR tests still entered real-Windows focus gate; no desktop interaction allowed |
| Final guarded baseline | **224** | **2** | **1** | **1** | 61.35 seconds; one Starlette/httpx deprecation warning |

**Remaining failures (kept visible):** `tests/test_round3.py:441` (`test_voice_message_composer_previews_before_sending`) and `tests/test_true_automation.py:40` (`test_nickname_contact_resolution_and_taught_compose_persists`). Both use a fake backend with no `draft` method. Current compose calls `backend.draft` and appears to intentionally no longer present the old send-preview on compose. The separate native draft-only fixture passes. Port these as draft-only expectations plus independent explicit-send and nickname/persistence checks; never restore automatic send to get a green suite. These failures are not proof of the user's live WhatsApp failure.

**Not run:** LibreOffice integration skipped by test because executable unavailable on PATH. Playwright WhatsApp DOM test deselected because it spawns an uncontained native browser; run in a disposable egress-blocked VM/browser profile with local fixture only. Real Chrome/WhatsApp, external providers, SMTP/Google OAuth, microphone, speaker identity, Win32 UIA, brightness/radios, Office, real OBS/Game Bar, installed launches, and mixed-DPI compositor need separate validation. Test fixture claims should not be extended to these paths.

## Focused baseline reproductions

`.baseline/probe.py`: synthetic expired timer was deleted at restore (`[]` pending; `[]` events). Qt offscreen HUD began at 440×384. Short result 440×382 (4 paints, 1 resize), seven-step plan 440×468 (2 paints, 1 resize), long result 440×776 (3 paints, 1 resize). Counts are from a single synthetic offscreen probe, **not** frame times or evidence that native flicker has one cause. Native rendering timing and live hardware/account failures are explicitly unverified. See diagnostic table in the [audit](PHASE-1-AUDIT.md) and the safe same-machine measurement procedure in [architecture](ARCHITECTURE.md).
