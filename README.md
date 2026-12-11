# Sutradhar rebuild

Windows 10/11, Python 3.12. This is a **work-in-progress desktop build**, not a parity-certified release. It uses a separate `SutradharRebuild` user-data directory. See [verification and gaps](docs/PARITY-STATUS.md).

## Run from source

Install **64-bit Python 3.12** with the Windows Python launcher. Open PowerShell in the repository folder containing `start_sutradhar.pyw`. No administrator shell or environment activation is needed for these commands:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\pythonw.exe .\start_sutradhar.pyw
```

The orb appears at startup on the monitor under the cursor; the console, popup, and dashboard stay hidden. Right-click the Sutradhar tray icon for **Show assistant**, **Reset assistant position**, Dashboard, or Quit. `Ctrl+Space` opens the panel, `Ctrl+Alt+Space` listens and `Ctrl+Alt+Esc` cancels. Use `--classic` after the launcher path if Qt WebEngine has problems. Quit any older rebuild instance before launching a newer executable; the single-instance lock otherwise leaves the older instance running.

### Optional features and system dependencies

For **all Python runtime integrations**, use `.\.venv\Scripts\python.exe -m pip install -r requirements-full.txt` instead of the base install, or run it later in the same environment. It includes the desktop and voice packages plus Resemblyzer and Argos Translate. If installation fails building `webrtcvad`, install Microsoft C++ Build Tools with **Desktop development with C++**, then retry the full install. The ordinary install does not require speaker enrollment.

| Feature | One-time setup beyond pip |
|---|---|
| Local AI | `winget install --id Ollama.Ollama --exact`, then reopen PowerShell and run `ollama pull qwen2.5:3b`. The launcher starts the installed service automatically. |
| Offline recognition / **Hey Sutradhar** | Run `.\.venv\Scripts\python.exe scripts\download_models.py small`, then enable wake listening in the tray. For My-Voice-Only, install the full requirements and enroll from the tray. Microphone recognition and speech output have separate controls. |
| Offline neural speech | Install a compatible Piper `.onnx` voice **and its `.onnx.json` config** in `%APPDATA%\SutradharRebuild\voices`, e.g. `hi_female.onnx` and `hi_female.onnx.json`. Windows speech is the fallback. |
| Offline translation | After the full install, run `.\.venv\Scripts\python.exe scripts\install_translation_models.py` to download available English/Hindi/Marathi pairs. |
| OCR / searchable screenshots | Install [Tesseract for Windows](https://tesseract-ocr.github.io/tessdoc/Installation.html) and its `eng`, `hin`, `mar` language data. Verify with `tesseract --list-langs`. |
| WhatsApp Web | Use installed Edge or Chrome, or run `.\.venv\Scripts\python.exe -m playwright install chromium`. Sign in to the dedicated browser profile. |

To diagnose missing modules, models or devices after setup, run `.\.venv\Scripts\python.exe scripts\doctor.py`. pip installs Python libraries; it does not install Windows applications or provision accounts.

For OCR, install Tesseract and the English, Hindi and Marathi language data. WhatsApp uses the current Desktop UI Automation controls; the optional web backend requires `SUTRADHAR_WHATSAPP_BACKEND=web` and a logged-in dedicated profile. Check the recipient and message on screen before approving Send. Office, OBS, Chrome, Game Bar and local model features need their corresponding installations.

## Offline and optional providers

Launching `start_sutradhar.pyw` uses the installed project runtime and starts the enabled services. When local AI is enabled, startup checks the configured loopback Ollama endpoint, reuses a running server or starts `ollama serve` without a console. The orb and voice warm-up do not wait for Ollama. Installed models load when requested; startup does not reinstall Python packages or download models. The Ollama server remains available to other apps after Sutradhar quits.

Recognized commands don't need a remote AI planner. To configure optional free OpenRouter, use `OPENROUTER_API_KEY` in the environment, or create an untracked private dotenv file and point `SUTRADHAR_DOTENV` to it. Configure `SUTRADHAR_FREE_MODELS` as a comma-separated list of free model IDs. Desktop cloud AI defaults off. The legacy Gemini utterance is routed to the configured free Q&A backend, not to Google Gemini. Don't share configuration files or user-data databases. The original launcher key is not included.

## Verified parser examples

| English | हिन्दी | मराठी |
|---|---|---|
| Open Chrome | क्रोम खोलो | क्रोम उघड |
| Volume 40 | आवाज 40 करो | आवाज 40 कर |
| Set a timer for 5 minutes | 5 मिनट का टाइमर लगाओ | 5 मिनिटांचा टायमर लाव |
| Take a screenshot | स्क्रीनशॉट लो | स्क्रीनशॉट घे |

Parser checks do not validate physical desktop actions. Use disposable files and a test chat for live QA.

## Tests and build

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -B -m pytest -q tests
.\.venv\Scripts\python.exe build\package.py
.\.venv\Scripts\python.exe build\source_zip.py
```

The PyInstaller build is a one-directory application: keep `Sutradhar.exe` beside its `_internal` directory. For the installer, run `makensis build\installer.nsi` with NSIS installed, after building the executable. The installer script and auto-start changes need native installation QA. The source ZIP omits model binaries, the Python environment, user data and the historical baseline copy.
