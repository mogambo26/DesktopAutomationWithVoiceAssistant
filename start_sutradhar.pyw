"""Windowed entry point used by the Windows shortcut and compatibility launcher."""
import ctypes
import faulthandler
import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path


def alert(message):
    ctypes.windll.user32.MessageBoxW(None, message, "Sutradhar", 0x10)


def launch():
    root = Path(__file__).resolve().parent
    local_python = root / ".venv" / "Scripts" / "pythonw.exe"
    shared_python = Path(os.environ.get("LOCALAPPDATA", "")) / "Sutradhar" / "runtime" / "py312" / "Scripts" / "pythonw.exe"
    if Path(sys.executable) not in (local_python, shared_python):
        launcher = root / "Start Sutradhar.exe"
        if launcher.is_file():
            subprocess.Popen([str(launcher), *sys.argv[1:]], cwd=root)
            return 0
        runtime = next((path for path in (local_python, shared_python) if path.is_file()), None)
        if runtime:
            subprocess.Popen([str(runtime), str(Path(__file__).resolve()), *sys.argv[1:]], cwd=root)
            return 0
        alert("Extract the complete Sutradhar ZIP and open Start Sutradhar.exe.")
        return 1
    os.chdir(root)
    if "--classic" in sys.argv[1:]:
        os.environ["SUTRADHAR_CLASSIC"] = "1"
    from sutradhar.core.store import data_dir
    path = data_dir() / datetime.now().strftime("startup-%Y%m%d-%H%M%S-%f.log")
    with path.open("w", encoding="utf-8", buffering=1) as log:
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = log
        try:
            faulthandler.enable(log)
            from sutradhar.app import main
            code = main()
        except Exception:
            traceback.print_exc()
            code = 1
        finally:
            faulthandler.disable()
            sys.stdout, sys.stderr = old_out, old_err
    if code:
        alert(f"Sutradhar could not start. See the startup log:\n{path}")
    return code


if __name__ == "__main__":
    try:
        status = launch()
    except Exception as exc:
        alert(str(exc))
        status = 1
    sys.exit(status)
