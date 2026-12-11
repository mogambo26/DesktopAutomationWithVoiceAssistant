"""The file you gave me: attach (drop / browse), ask what I have, clear."""
from __future__ import annotations

from pathlib import Path
import re

from ..core import activedoc, fileops
from .base import Ctx, Result, fail, ok, skill

OPTIONS = {"image": ["pdf", "png", "jpg", "webp"], "pdf": ["png", "jpg", "txt"], "docx": ["pdf", "txt"], "pptx": ["pdf", "png", "txt"],
           "xlsx": ["pdf", "csv"], "csv": ["xlsx"], "txt": ["pdf", "docx"], "office": ["pdf"], "legacy": ["pdf"]}


def attach(engine, path: str) -> Result:
    p = Path(path)
    if not p.is_file():
        return Result(False, "r.doc_none")
    kind = activedoc.kind_of(p)
    engine.context["current_file"] = {"path": str(p), "kind": kind, "ts": __import__("time").time()}
    engine.bus.emit("file_attached", path=str(p), name=p.name, kind=kind, options=OPTIONS.get(kind, []))
    return Result(True, "r.file_attached", {"name": p.name}, spoken_key="r.file_attached", answer=True)


def current(engine) -> dict | None:
    f = engine.context.get("current_file")
    return f if f and Path(f["path"]).is_file() else None


@skill("file.attach")
def file_attach(ctx: Ctx, **_):
    return ctx.ask("q.file_pick", [], lambda v: attach(ctx.engine, v), "file", browse="file")


@skill("file.current")
def file_current(ctx: Ctx, **_):
    f = current(ctx.engine)
    if not f:
        return ok("r.file_none", answer=True)
    return ok("r.file_current", answer=True, name=Path(f["path"]).name, kind=f["kind"].upper())


@skill("file.clear")
def file_clear(ctx: Ctx, **_):
    ctx.engine.context.pop("current_file", None)
    ctx.bus.emit("file_attached", path="", name="", kind="", options=[])
    return ok("r.file_cleared")


_THIS_PC = {"this pc", "my laptop", "my computer", "this laptop"}


def _local_folder(location):
    from ..i18n import lexicon
    from ..platform_win import win
    name = location.strip().strip('"')
    if name.casefold() in {"my files", "home", "my home", "my profile"}:
        return Path.home()
    drive = re.fullmatch(r"(?:drive ([a-z])|([a-z]) drive|([a-z]):)", name, re.I)
    if drive and win.IS_WIN:
        name = next(group for group in drive.groups() if group) + ":\\"
    known = lexicon.lookup("folder", name)
    path = win.known_folder(known) if known else Path(name).expanduser()
    if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
        return None
    return path if path.is_dir() else None


def _search(ctx, query, location, field):
    from urllib.parse import quote
    from ..platform_win import win
    # Explorer handles indexing, file-type filters, progress, and opening results.
    if not win.IS_WIN:
        return fail("r.fail", why="File Explorer search requires Windows")
    if location.casefold() in _THIS_PC:
        scope = "::{20D04FE0-3AEA-1069-A2D8-08002B30309D}"
    else:
        scope = _local_folder(location)
        if scope is None:
            return fail("r.fail", why=f"Folder not found: {location}. Use a folder name or full local path.")
    phrase = query.strip().strip('"')
    if not phrase:
        return fail("r.fail", why="Give me a file name or words to search for")
    expression = field + ':"' + phrase.replace('"', '""') + '"'
    uri = "search-ms:query=" + quote(expression, safe="") + "&crumb=" + quote("location:" + str(scope), safe="")
    if not win.launch(uri):
        return fail("r.fail", why="Windows could not open the Explorer search")
    return Result(True, text=f'Searching {location} for “{phrase}” in File Explorer.', answer=True)


@skill("file.find")
def find_files(ctx, query, location="my files", **_):
    return _search(ctx, query, location, "System.FileName")


@skill("file.find_content")
def find_content(ctx, query, location="my files", **_):
    return _search(ctx, query, location, "System.Search.Contents")


@skill("files.navigate")
def navigate(ctx, location, **_):
    from ..platform_win import win
    path = "shell:MyComputerFolder" if win.IS_WIN and location.casefold() in _THIS_PC else _local_folder(location)
    if path is None or not win.launch(str(path)):
        return fail("r.fail", why=f"Could not open folder: {location}")
    return Result(True, text=f"Opened {path}", answer=True)


# ==================== File & Folder Automation (new) ====================

import os
import shutil
import datetime
from pathlib import Path


def _journal(ctx: Ctx) -> fileops.FileJournal:
    """Per-user undo journal; plugins and tests get their own store directory."""
    return fileops.FileJournal(ctx.store.base / "file_journal.json")


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


@skill("folder.create")
def folder_create(ctx: Ctx, path: str, parents: bool = True) -> Result:
    """Create a new folder."""
    try:
        p = Path(path).expanduser()
        existed = p.exists()
        p.mkdir(parents=parents, exist_ok=True)
        if not existed:
            _journal(ctx).record("create_folder", path=str(p))
        return ok("r.folder_created", answer=True, path=str(p))
    except Exception as e:
        return fail("r.fail", why=str(e))


@skill("file.create")
def file_create(ctx: Ctx, path: str, content: str = "", parents: bool = True) -> Result:
    """Create a new file with optional content."""
    try:
        p = Path(path).expanduser()
        if parents:
            p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        _journal(ctx).record("create_file", path=str(p))
        return ok("r.file_created", answer=True, path=str(p))
    except Exception as e:
        return fail("r.fail", why=str(e))


@skill("file.rename")
def file_rename(ctx: Ctx, path: str, new_name: str) -> Result:
    """Rename a file or folder."""
    try:
        src = Path(path).expanduser()
        if not src.exists():
            return fail("r.fail", why=f"Path not found: {path}")
        dst = src.with_name(new_name)
        if dst.exists():
            return fail("r.fail", why=f"Destination already exists: {new_name}")
        src.rename(dst)
        _journal(ctx).record("rename", src=str(src), dst=str(dst))
        return ok("r.file_renamed", answer=True, old=str(src), new=str(dst))
    except Exception as e:
        return fail("r.fail", why=str(e))


@skill("file.copy")
def file_copy(ctx: Ctx, src: str, dst: str, overwrite: bool = False) -> Result:
    """Copy a file or folder."""
    try:
        src_p = Path(src).expanduser()
        dst_p = Path(dst).expanduser()
        if not src_p.exists():
            return fail("r.fail", why=f"Source not found: {src}")
        if dst_p.exists() and not overwrite:
            return fail("r.fail", why=f"Destination exists: {dst}")
        if src_p.is_dir():
            shutil.copytree(src_p, dst_p, dirs_exist_ok=overwrite)
        else:
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_p, dst_p)
        _journal(ctx).record("copy", src=str(src_p), dst=str(dst_p))
        return ok("r.file_copied", answer=True, src=str(src_p), dst=str(dst_p))
    except Exception as e:
        return fail("r.fail", why=str(e))


@skill("file.move")
def file_move(ctx: Ctx, src: str, dst: str, overwrite: bool = False) -> Result:
    """Move a file or folder."""
    try:
        src_p = Path(src).expanduser()
        dst_p = Path(dst).expanduser()
        if not src_p.exists():
            return fail("r.fail", why=f"Source not found: {src}")
        if dst_p.exists() and not overwrite:
            return fail("r.fail", why=f"Destination exists: {dst}")
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src_p), str(dst_p))
        _journal(ctx).record("move", src=str(src_p), dst=str(dst_p))
        return ok("r.file_moved", answer=True, src=str(src_p), dst=str(dst_p))
    except Exception as e:
        return fail("r.fail", why=str(e))


@skill("file.delete")
def file_delete(ctx: Ctx, path: str, recursive: bool = False, confirm: bool = False, permanent: bool = False) -> Result:
    """Delete a file or folder to the Recycle Bin. Requires confirm=True for safety."""
    if not confirm:
        return fail("r.fail", why="Deletion requires confirm=True for safety")
    try:
        p = Path(path).expanduser()
        if not p.exists():
            return fail("r.fail", why=f"Path not found: {path}")
        if not permanent:
            if not fileops.recycle(p):
                return fail("r.recycle_failed", name=p.name)
            _journal(ctx).record("delete", path=str(p))
            return ok("r.file_recycled", answer=True, name=p.name)
        if p.is_dir():
            if recursive:
                shutil.rmtree(p)
            else:
                p.rmdir()  # only empty dirs
        else:
            p.unlink()
        return ok("r.file_deleted", answer=True, path=str(p))
    except Exception as e:
        return fail("r.fail", why=str(e))


@skill("file.find_pdfs")
def file_find_pdfs(ctx: Ctx, folder: str = "my files", recursive: bool = True) -> Result:
    """Find all PDF files in a folder."""
    from ..platform_win import win
    target = _local_folder(folder)
    if target is None:
        return fail("r.fail", why=f"Folder not found: {folder}")
    pattern = "**/*.pdf" if recursive else "*.pdf"
    pdfs = list(target.glob(pattern))
    if not pdfs:
        return ok("r.no_pdfs_found", answer=True, folder=str(target))
    paths = [str(p) for p in pdfs]
    return ok("r.pdfs_found", answer=True, count=len(paths), paths=paths)


@skill("files.organize_by_type")
def files_organize_by_type(ctx: Ctx, folder: str = "my files", recursive: bool = False, dry_run: bool = True) -> Result:
    """Organize files into subfolders by extension."""
    from ..platform_win import win
    target = _local_folder(folder)
    if target is None:
        return fail("r.fail", why=f"Folder not found: {folder}")

    if not target.is_dir():
        return fail("r.fail", why=f"Not a folder: {folder}")

    pattern = "**/*" if recursive else "*"
    files_moved = []
    files_skipped = []
    moves = []

    for f in target.glob(pattern):
        if not f.is_file():
            continue
        ext = f.suffix.lower().lstrip(".")
        if not ext:
            ext = "no_extension"
        dst_dir = target / ext
        dst = dst_dir / f.name
        if not dry_run:
            dst_dir.mkdir(exist_ok=True)
            # Handle name collisions
            counter = 1
            while dst.exists():
                stem = f.stem
                dst = dst_dir / f"{stem}_{counter}{f.suffix}"
                counter += 1
            shutil.move(str(f), str(dst))
            moves.append({"src": str(f), "dst": str(dst)})
        files_moved.append({"src": str(f), "dst": str(dst)})

    if moves:
        _journal(ctx).record("move_batch", items=moves)

    return ok("r.files_organized", answer=True, dry_run=dry_run, moved=len(files_moved), details=files_moved)


@skill("file.open_last")
def file_open_last(ctx: Ctx, folder: str = "my files", extension: str = "") -> Result:
    """Open the most recently modified file in a folder."""
    from ..platform_win import win
    target = _local_folder(folder)
    if target is None:
        return fail("r.fail", why=f"Folder not found: {folder}")

    pattern = f"**/*{extension}" if extension else "**/*"
    files = [f for f in target.glob(pattern) if f.is_file()]
    if not files:
        return fail("r.fail", why="No files found")

    latest = max(files, key=lambda f: f.stat().st_mtime)
    if not win.launch(str(latest)):
        return fail("r.fail", why=f"Could not open file: {latest}")
    return ok("r.file_opened", answer=True, path=str(latest))


@skill("files.rename_multiple")
def files_rename_multiple(ctx: Ctx, folder: str = "my files", pattern: str = "", replacement: str = "", recursive: bool = False, dry_run: bool = True) -> Result:
    """Rename multiple files using regex pattern replacement."""
    import re
    target = _local_folder(folder)
    if target is None:
        return fail("r.fail", why=f"Folder not found: {folder}")

    if not pattern:
        return fail("r.fail", why="Pattern is required")

    pattern_re = re.compile(pattern)
    files_renamed = []
    renames = []

    for f in target.glob("**/*" if recursive else "*"):
        if not f.is_file():
            continue
        new_name = pattern_re.sub(replacement, f.name)
        if new_name != f.name:
            dst = f.with_name(new_name)
            if not dry_run:
                if dst.exists():
                    files_renamed.append({"src": str(f), "dst": str(dst), "error": "Destination exists"})
                    continue
                f.rename(dst)
                renames.append({"src": str(f), "dst": str(dst)})
            files_renamed.append({"src": str(f), "dst": str(dst)})

    if renames:
        _journal(ctx).record("rename_batch", items=renames)

    return ok("r.files_renamed", answer=True, dry_run=dry_run, count=len(files_renamed), details=files_renamed)


@skill("files.convert_images_to_pdf")
def files_convert_images_to_pdf(ctx: Ctx, folder: str = "my files", output: str = "combined.pdf", recursive: bool = False) -> Result:
    """Convert images in a folder to a single PDF."""
    try:
        from PIL import Image
    except ImportError:
        return fail("r.fail", why="Pillow not installed. Run: pip install Pillow")

    target = _local_folder(folder)
    if target is None:
        return fail("r.fail", why=f"Folder not found: {folder}")

    img_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}
    pattern = "**/*" if recursive else "*"
    images = [f for f in target.glob(pattern) if f.is_file() and f.suffix.lower() in img_exts]

    if not images:
        return fail("r.fail", why="No images found")

    images.sort(key=lambda f: f.name)
    pil_images = []
    for img_path in images:
        try:
            im = Image.open(img_path)
            if im.mode == "RGBA":
                im = im.convert("RGB")
            pil_images.append(im)
        except Exception as e:
            return fail("r.fail", why=f"Failed to open {img_path}: {e}")

    output_path = Path(output).expanduser()
    if not output_path.is_absolute():
        output_path = target / output_path

    pil_images[0].save(output_path, save_all=True, append_images=pil_images[1:])
    return ok("r.images_to_pdf", answer=True, output=str(output_path), count=len(images))


@skill("files.resize_images")
def files_resize_images(ctx: Ctx, folder: str = "my files", width: int = 1920, height: int = 1080, keep_aspect: bool = True, suffix: str = "_resized", recursive: bool = False) -> Result:
    """Resize images in a folder."""
    try:
        from PIL import Image
    except ImportError:
        return fail("r.fail", why="Pillow not installed. Run: pip install Pillow")

    target = _local_folder(folder)
    if target is None:
        return fail("r.fail", why=f"Folder not found: {folder}")

    img_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}
    pattern = "**/*" if recursive else "*"
    images = [f for f in target.glob(pattern) if f.is_file() and f.suffix.lower() in img_exts]

    if not images:
        return fail("r.fail", why="No images found")

    resized = []
    for img_path in images:
        try:
            im = Image.open(img_path)
            if keep_aspect:
                im.thumbnail((width, height), Image.Resampling.LANCZOS)
            else:
                im = im.resize((width, height), Image.Resampling.LANCZOS)

            dst = img_path.with_stem(img_path.stem + suffix)
            im.save(dst)
            resized.append({"src": str(img_path), "dst": str(dst)})
        except Exception as e:
            resized.append({"src": str(img_path), "error": str(e)})

    return ok("r.images_resized", answer=True, count=len(resized), details=resized)


@skill("files.undo")
def files_undo(ctx: Ctx, **_):
    """Undo the newest journaled file operation (move, copy, rename, create, delete)."""
    done, what = _journal(ctx).undo()
    if not done:
        return ok("r.file_undo_none", answer=True)
    return ok("r.file_undo", answer=True, what=what)


@skill("file.properties")
def file_properties(ctx: Ctx, path: str, **_):
    """Show size, type and timestamps for a file or folder."""
    p = Path(path).expanduser()
    if not p.exists():
        return fail("r.fail", why=f"Path not found: {path}")
    try:
        info = p.stat()
    except OSError as exc:
        return fail("r.fail", why=str(exc))
    modified = datetime.datetime.fromtimestamp(info.st_mtime).strftime("%d %b %Y, %H:%M")
    created = datetime.datetime.fromtimestamp(info.st_ctime).strftime("%d %b %Y, %H:%M")
    kind = "Folder" if p.is_dir() else (p.suffix.lstrip(".").upper() or "File")
    return ok("r.file_props", answer=True, name=p.name, size=_human_size(info.st_size),
              modified=modified, created=created, kind=kind)


@skill("files.recent")
def files_recent(ctx: Ctx, **_):
    """List recently touched files by name (full paths stay on screen only)."""
    items = _journal(ctx).recent(8)
    if not items:
        return ok("r.recent_none", answer=True)
    names = [Path(i).name for i in items]
    return ok("r.recent_files", answer=True, items=", ".join(names), count=len(names))
