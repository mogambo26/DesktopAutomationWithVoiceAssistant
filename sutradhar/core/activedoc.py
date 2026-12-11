"""'This file' -- work out which document/image/selection the user means, without asking.

Order: selected file in Explorer -> the live Office document (COM) -> a file name in the window title.
The engine remembers the last window that was *not* Sutradhar, so this keeps working after you click our panel.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

KIND = {".pptx": "pptx", ".ppt": "legacy", ".docx": "docx", ".doc": "legacy", ".xlsx": "xlsx", ".xls": "legacy",
        ".csv": "csv", ".pdf": "pdf", ".txt": "txt", ".md": "txt", ".png": "image", ".jpg": "image", ".jpeg": "image",
        ".bmp": "image", ".gif": "image", ".webp": "image", ".tif": "image", ".tiff": "image", ".ico": "image",
        ".odt": "office", ".odp": "office", ".rtf": "office", ".html": "office"}
OFFICE_PROCS = {"powerpnt.exe": ("pptx", "PowerPoint.Application", "ActivePresentation"),
                "winword.exe": ("docx", "Word.Application", "ActiveDocument"),
                "excel.exe": ("xlsx", "Excel.Application", "ActiveWorkbook")}
_NAME_RE = re.compile(r"([\w\-. ()\[\]]+?\.(?:pptx|docx|xlsx|pdf|png|jpe?g|bmp|gif|webp|csv|txt|tiff?|ppt|doc|xls))", re.I)


def kind_of(path: str | Path) -> str:
    return KIND.get(Path(path).suffix.lower(), "other")


def name_from_title(title: str) -> str | None:
    """'Report.docx - Word' -> 'Report.docx';  'Deck - PowerPoint' -> 'Deck'."""
    m = _NAME_RE.search(title or "")
    if m:
        return m.group(1).strip()
    m = re.match(r"^(.+?)\s+[-–—]\s+(?:PowerPoint|Word|Excel|Photos|Paint|Adobe|Microsoft)", title or "", re.I)
    if m:
        return re.sub(r"^[\W_]+|\s*\[.*?\]$|\s*-\s*Saved$", "", m.group(1)).strip() or None
    return None


def find_by_name(name: str, roots: list[Path], depth: int = 4, budget: float = 3.0) -> Path | None:
    """Newest file whose name (or stem, when the extension is hidden) matches."""
    stem, has_ext = Path(name).stem.casefold(), bool(Path(name).suffix)
    best: tuple[float, Path] | None = None
    deadline = time.time() + budget
    for root in roots:
        base = len(root.parts)
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ("node_modules", "appdata", "__pycache__")]
            if len(Path(dirpath).parts) - base >= depth:
                dirs[:] = []
            for f in files:
                p = Path(f)
                ok = (f.casefold() == name.casefold()) if has_ext else (p.stem.casefold() == stem and p.suffix.lower() in KIND)
                if ok:
                    full = Path(dirpath) / f
                    try:
                        mt = full.stat().st_mtime
                    except OSError:
                        continue
                    if best is None or mt > best[0]:
                        best = (mt, full)
            if time.time() > deadline:
                break
    return best[1] if best else None


def _com_office(proc: str):
    kind, progid, attr = OFFICE_PROCS[proc]
    import win32com.client
    app = win32com.client.GetActiveObject(progid)
    obj = getattr(app, attr)
    return kind, app, str(obj.FullName)


def _is_the_window_document(title: str, full: str) -> bool:
    """True only when the window we are told about shows that same file.

    Office exposes one COM object per application, not per window, so attaching by
    process name alone would edit whichever document happens to be open — even when
    the user is looking at a different file. Require the window title to name it.
    """
    name = name_from_title(title)
    if not name:
        return False
    return Path(name).stem.casefold() == Path(full).stem.casefold()


def explorer_selection(hwnd: int) -> list[str]:
    try:
        import win32com.client
        for w in win32com.client.Dispatch("Shell.Application").Windows():
            if int(w.HWND) == int(hwnd):
                return [str(i.Path) for i in w.Document.SelectedItems()]
    except Exception:
        pass
    return []


def active_document(fg: dict | None, roots: list[Path]) -> dict | None:
    """-> {'path', 'kind', 'live', 'app'} or None."""
    if not fg:
        return None
    proc, title = fg.get("proc", ""), fg.get("title", "")
    if proc == "explorer.exe":
        sel = explorer_selection(fg.get("hwnd", 0))
        if len(sel) >= 1 and Path(sel[0]).is_file():
            return {"path": sel[0], "kind": kind_of(sel[0]), "live": False}
    if proc in OFFICE_PROCS:
        try:
            kind, app, full = _com_office(proc)
            if Path(full).exists() and _is_the_window_document(title, full):
                return {"path": full, "kind": kind, "live": True, "app": app}
        except Exception:
            pass
    name = name_from_title(title)
    if name:
        p = find_by_name(name, roots)
        if p:
            return {"path": str(p), "kind": kind_of(p), "live": False}
    return None


def newest_file(folder: Path, exts: set[str] | None = None) -> Path | None:
    files = [p for p in folder.glob("*") if p.is_file() and (not exts or p.suffix.lower() in exts)]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None
