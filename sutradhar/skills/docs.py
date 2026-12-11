"""Edit the font of the document you're working in: PowerPoint, Word, Excel -- live if open, else on the file."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from ..core import activedoc
from ..core.store import data_dir
from ..platform_win import win
from .base import Ctx, Result, fail, ok, skill

DEFAULT_PT = 18


def candidate_roots() -> list[Path]:
    return [win.known_folder(k) for k in ("desktop", "documents", "downloads")]


def _resolve_pptx_title(shape) -> bool:
    try:
        from pptx.enum.shapes import PP_PLACEHOLDER
        return shape.is_placeholder and shape.placeholder_format.type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)
    except Exception:
        return False


def _pptx_frames(shapes, scope: str):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _pptx_frames(sh.shapes, scope)
            continue
        is_title = _resolve_pptx_title(sh)
        if scope == "title" and not is_title or scope == "body" and is_title:
            continue
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            yield sh.text_frame, is_title
        if getattr(sh, "has_table", False) and sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    yield cell.text_frame, False


def _set_font(font, size, delta, name, fallback):
    if size is not None or delta is not None:
        cur = font.size.pt if getattr(font, "size", None) else fallback
        new = size if size is not None else max(6, min(400, cur + delta))
        from pptx.util import Pt
        font.size = Pt(new)
    if name:
        font.name = name


def edit_pptx(path: Path, out: Path, size=None, delta=None, scope="all", slide=None, font=None) -> int:
    from pptx import Presentation
    prs = Presentation(str(path))
    slides = [prs.slides[slide - 1]] if slide and 1 <= slide <= len(prs.slides) else list(prs.slides)
    n = 0
    for sl in slides:
        for frame, is_title in _pptx_frames(sl.shapes, scope):
            for p in frame.paragraphs:
                targets = list(p.runs) or [p]
                for r in targets:
                    f = r.font if hasattr(r, "font") else p.font
                    _set_font(f, size, delta, font, 40 if is_title else DEFAULT_PT)
                    n += 1
    prs.save(str(out))
    return n


def edit_docx(path: Path, out: Path, size=None, delta=None, scope="all", font=None, **_) -> int:
    import docx
    from docx.shared import Pt
    d = docx.Document(str(path))
    paras = list(d.paragraphs)
    for t in d.tables:
        for row in t.rows:
            for cell in row.cells:
                paras.extend(cell.paragraphs)
    n = 0
    for p in paras:
        is_title = (p.style.name or "").startswith(("Heading", "Title"))
        if scope == "title" and not is_title or scope == "body" and is_title:
            continue
        for r in p.runs:
            if size is not None or delta is not None:
                cur = r.font.size.pt if r.font.size else (p.style.font.size.pt if p.style.font.size else 11)
                r.font.size = Pt(size if size is not None else max(6, min(400, cur + delta)))
            if font:
                r.font.name = font
            n += 1
    d.save(str(out))
    return n


def edit_xlsx(path: Path, out: Path, size=None, delta=None, font=None, **_) -> int:
    import copy

    import openpyxl
    wb = openpyxl.load_workbook(str(path))
    n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                f = copy.copy(c.font)
                if size is not None or delta is not None:
                    f.size = size if size is not None else max(6, min(400, (f.size or 11) + delta))
                if font:
                    f.name = font
                c.font = f
                n += 1
    wb.save(str(out))
    return n


EDITORS = {"pptx": edit_pptx, "docx": edit_docx, "xlsx": edit_xlsx}


def ppt_live(app, size=None, delta=None, scope="all", slide=None, font=None) -> int:
    """Edit the presentation that is open in PowerPoint right now (undoable with Ctrl+Z)."""
    pres = app.ActivePresentation
    slides = [pres.Slides(slide)] if slide else [pres.Slides(i + 1) for i in range(pres.Slides.Count)]
    n = 0

    def apply(tr, is_title):
        nonlocal n
        if size is not None:
            tr.Font.Size = size
        elif delta is not None:
            tr.Font.Size = max(6, min(400, tr.Font.Size + delta))
        if font:
            tr.Font.Name = font
        n += 1

    def walk(sh):
        if sh.Type == 6:
            for it in sh.GroupItems:
                walk(it)
            return
        is_title = sh.Type == 14 and sh.PlaceholderFormat.Type in (1, 3)
        if scope == "title" and not is_title or scope == "body" and is_title:
            return
        if sh.HasTextFrame and sh.TextFrame.HasText:
            apply(sh.TextFrame.TextRange, is_title)
        if sh.HasTable:
            for r in range(1, sh.Table.Rows.Count + 1):
                for c in range(1, sh.Table.Columns.Count + 1):
                    apply(sh.Table.Cell(r, c).Shape.TextFrame.TextRange, False)
    for sl in slides:
        for sh in sl.Shapes:
            walk(sh)
    return n


def _backup(path: Path) -> Path:
    d = data_dir() / "backups"
    d.mkdir(exist_ok=True)
    b = d / f"{time.strftime('%Y%m%d_%H%M%S')}_{path.name}"
    shutil.copy2(path, b)
    return b


def apply_edit(ctx: Ctx, doc: dict, **opts) -> Result:
    kind = doc["kind"]
    if kind == "pptx" and doc.get("live") and doc.get("app") is not None:
        try:
            return ok("r.font_done_live", n=ppt_live(doc["app"], **opts))
        except Exception:
            pass                                                  # fall through to editing the file
    if kind not in EDITORS:
        return fail("r.doc_unsupported", kind=kind)
    path = Path(doc["path"])
    editor = EDITORS[kind]
    try:
        _backup(path)
        n = editor(path, path, **opts)
        return ok("r.font_done", n=n)
    except PermissionError:                                       # file is open elsewhere: write a copy instead
        out = path.with_name(f"{path.stem}_edited{path.suffix}")
        n = editor(path, out, **opts)
        win.launch(str(out))
        return ok("r.font_copy", n=n, file=out.name)


def _with_document(ctx: Ctx, cont):
    from .files import current
    attached = current(ctx.engine)                       # a file you dropped on the orb beats guessing
    doc = ({"path": attached["path"], "kind": attached["kind"], "live": False} if attached
           else activedoc.active_document(ctx.engine.context.get("last_fg"), candidate_roots()))
    if doc:
        return cont(doc)
    latest = activedoc.newest_file(win.known_folder("downloads"), {".pptx", ".docx", ".xlsx"})
    choices = [(f"{latest.name}  (latest download)", str(latest))] if latest else []

    def picked(value: str) -> Result:
        p = Path(value)
        return cont({"path": str(p), "kind": activedoc.kind_of(p), "live": False}) if p.is_file() else fail("r.doc_none")
    return ctx.ask("q.file_pick", choices, picked, "file", browse="file", free_text=False)


@skill("doc.font_size")
def font_size(ctx: Ctx, size: int, scope: str = "all", slide: int | None = None, **_):
    return _with_document(ctx, lambda doc: apply_edit(ctx, doc, size=size, scope=scope, slide=slide))


@skill("doc.font_step")
def font_step(ctx: Ctx, delta=2, sign=1, **_):
    d = int(delta) * int(sign)
    return _with_document(ctx, lambda doc: apply_edit(ctx, doc, delta=d))


@skill("doc.font_name")
def font_name(ctx: Ctx, font: str, **_):
    return _with_document(ctx, lambda doc: apply_edit(ctx, doc, font=font.strip().title()))


def _advance_show(forward):
    from win32com.client import GetActiveObject
    shows = GetActiveObject("PowerPoint.Application").SlideShowWindows
    if shows.Count != 1:
        return False
    view = shows.Item(1).View
    if forward:
        view.Next()
    else:
        view.Previous()
    return True


def _slide(forward):
    try:
        from ..platform_win.win import com_apartment
        with com_apartment():
            if _advance_show(forward):
                return ok()
    except Exception:
        pass
    return fail("r.need_slideshow")


@skill("slide.next")
def next_slide(ctx, **_):
    return _slide(True)


@skill("slide.previous")
def previous_slide(ctx, **_):
    return _slide(False)
