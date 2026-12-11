# Faster development and build loop

All tooling below is free and open source: PowerShell (part of Windows),
pytest (MIT) and pytest-xdist (MIT). No paid service or tool is involved.

## Quick start

```powershell
.\dev.ps1 setup        # once: install pytest + pytest-xdist into .venv
.\dev.ps1 test-fast    # inner loop: parallel tests, ~6 s
.\dev.ps1 test         # before committing: full suite, one process
.\dev.ps1 check        # instant syntax check of all source trees
.\dev.ps1 build        # PyInstaller one-directory build
.\dev.ps1 zip          # source-only ZIP in dist\
```

`dev.ps1` uses `.venv\Scripts\python.exe` when the virtual environment exists and
falls back to `py -3.12` otherwise. It never edits project sources.

## Measured timings on this machine

| Command | What runs | Wall time |
|---|---|---|
| `pytest -q tests` (before) | 103 tests, serial | 47.3 s |
| `.\dev.ps1 test-fast` | 89 tests, `-n auto`, WebEngine file excluded | 5.5 s |
| `pytest -q tests\test_webui.py` | 14 Qt WebEngine tests | ~45 s |
| `pytest -q -n auto tests` | 103 tests, all files in parallel | 20.6 s, **5 WebEngine failures** |
| `pytest -q -n auto --dist loadfile tests` | 103 tests, one file per worker | 47.5 s (no gain) |

The Qt WebEngine tests dominate the suite and share one browser process, so
running them in parallel workers is not reliable and `--dist loadfile` simply
waits for them. Splitting `test-fast` from `test-webui` gives the same coverage
with a ~6 s inner loop.

## Known test-suite caveats

- `tests/test_webui.py` passes inside the full serial run but one test
  (`test_reduced_motion_stops_continuous_scene_redraw`) fails when that file is
  run alone. It depends on state created by earlier tests in the same process.
  This predates the new tooling and is not caused by `dev.ps1`.
- `test-fast` excludes only `tests/test_webui.py`; run `.\dev.ps1 test` or
  `.\dev.ps1 test-webui` before a release.

## Build speed

`build/package.py` already reuses `.build-work`, so repeated builds are
incremental. `dev.ps1 build` forwards extra arguments, for example
`.\dev.ps1 build --distpath dist-fast`.
