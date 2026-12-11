# Rebuild test report

Run from the rebuild folder using the isolated Python 3.12 environment:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests
```

- Full rebuild suite: **79 passed** in 46.54 s; includes 14 migrated Qt WebEngine tests. The loopback host restriction was added after the run started. Subsequent focused run of three core/migration/integrity files: **22 passed**.
- Offscreen source smoke verified construction, no visible orb/panel/dashboard at startup, calculator, bundled joke and shutdown. The optional Piper dependency was absent; this smoke does not verify speech or startup on real Windows desktop. Hotkeys, registry writes, foreground watching, provider probing and warm-up were disabled in the harness.
- All 154 baseline manifest entries still match the original extracted project. No legacy baseline rerun.
- See [baseline](BASELINE-REPORT.md) for the older suite, failures and exclusions. See [parity ledger](PARITY-STATUS.md) for coverage limits and open work. No claim of full release parity. Native compositor performance, actual model inference, external messaging, live credentials, mixed-DPI behavior and physical devices are separate validation targets.
