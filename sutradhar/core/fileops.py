"""Reversible file operations: Recycle Bin deletes and a small undo journal.

Everything is local and free of extra dependencies. On Windows deletes go to
the Recycle Bin through ``SHFileOperationW``; the journal stores what changed so
"undo the last file operation" can put it back.
"""
from __future__ import annotations

import ctypes
import json
import shutil
import sys
import threading
import time
from pathlib import Path

FO_DELETE = 3
FOF_ALLOWUNDO = 0x40
FOF_SILENT = 0x04
FOF_NOCONFIRMATION = 0x10
FOF_NOERRORUI = 0x400


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("wFunc", ctypes.c_uint),
        ("pFrom", ctypes.c_wchar_p),
        ("pTo", ctypes.c_wchar_p),
        ("fFlags", ctypes.c_ushort),
        ("fAnyOperationsAborted", ctypes.c_int),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", ctypes.c_wchar_p),
    ]


def _shell_delete(path: Path) -> bool:
    """Move one file or folder to the Windows Recycle Bin (no confirmation UI)."""
    if sys.platform != "win32":
        return False
    op = _SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = str(path) + "\0"              # SHFileOperation wants a double-terminated list
    op.fFlags = FOF_ALLOWUNDO | FOF_SILENT | FOF_NOCONFIRMATION | FOF_NOERRORUI
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return result == 0 and not op.fAnyOperationsAborted


def _restore_from_recycle(path: Path) -> bool:
    """Best-effort restore of a Recycle Bin item through the shell namespace."""
    if sys.platform != "win32":
        return False
    try:
        import win32com.client           # pywin32, already a Windows dependency
        shell = win32com.client.Dispatch("Shell.Application")
        recycle = shell.NameSpace(10)
        target = str(path).casefold()
        for item in recycle.Items():
            if str(item.Path).casefold() != target:
                continue
            for verb in ("undelete", "Restore", "&Restore"):
                try:
                    item.InvokeVerb(verb)
                except Exception:
                    continue
                if path.exists():
                    return True
    except Exception:
        return False
    return path.exists()


def recycle(path: str | Path) -> bool:
    """Send a file or folder to the Recycle Bin. Never silently deletes for good."""
    return _shell_delete(Path(path))


def restore(path: str | Path) -> bool:
    """Restore a previously recycled path, or open the Recycle Bin if the shell refuses."""
    target = Path(path)
    if _restore_from_recycle(target):
        return True
    try:
        import subprocess
        subprocess.run(["explorer.exe", "shell:RecycleBinFolder"], check=False)
    except OSError:
        pass
    return False


class FileJournal:
    """Persistent, size-capped log of file changes with one-step undo."""

    MAX = 50

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.items: list[dict] = self._load()

    def _load(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data[-self.MAX:] if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.items = self.items[-self.MAX:]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def record(self, op: str, **data) -> None:
        with self._lock:
            self.items.append({"op": op, "ts": time.time(), **data})
            self._save()

    def recent(self, limit: int = 8) -> list[str]:
        """Existing files touched most recently, newest first."""
        seen: set[str] = set()
        out: list[str] = []
        with self._lock:
            for entry in reversed(self.items):
                candidates = [entry.get(k) for k in ("dst", "src", "path")]
                candidates += [i.get("dst") for i in reversed(entry.get("items", []))]
                for value in candidates:
                    if not value or value in seen:
                        continue
                    seen.add(value)
                    if Path(value).exists():
                        out.append(value)
                        if len(out) >= limit:
                            return out
        return out

    def undo(self) -> tuple[bool, str]:
        """Revert the newest entry once. Returns (ok, short description)."""
        with self._lock:
            if not self.items:
                return False, ""
            entry = self.items.pop()
            ok, what = self._undo(entry)
            if ok:
                self._save()
            else:
                self.items.append(entry)
            return ok, what

    def _undo(self, entry: dict) -> tuple[bool, str]:
        op = entry.get("op", "")
        try:
            if op.endswith("_batch"):
                done = 0
                for item in reversed(entry.get("items", [])):
                    ok, _ = self._undo({"op": op[:-6], **item})
                    done += 1 if ok else 0
                return done > 0, f"{done}"
            if op in ("move", "rename"):
                src, dst = Path(entry["src"]), Path(entry["dst"])
                if not dst.exists() or src.exists():
                    return False, dst.name
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(src))
                return True, src.name
            if op in ("copy", "create_file"):
                target = Path(entry.get("dst") or entry.get("path", ""))
                if not target.exists():
                    return False, target.name
                return recycle(target), target.name
            if op == "create_folder":
                target = Path(entry["path"])
                if target.is_dir() and not any(target.iterdir()):
                    target.rmdir()
                    return True, target.name
                return False, target.name
            if op == "delete":
                target = Path(entry["path"])
                return restore(target), target.name
        except (OSError, KeyError, ValueError):
            return False, ""
        return False, ""
