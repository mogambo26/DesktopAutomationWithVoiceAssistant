"""Convert whatever you are looking at: image -> PDF/PNG/JPG..., Office -> PDF, PDF -> images/text, and
"make a PDF of my screen" (with a searchable text layer in Marathi/Hindi/English when Tesseract is installed)."""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from ..core import activedoc
from ..platform_win import win
from .base import Ctx, Result, fail, ok, skill
from .docs import candidate_roots

IMG_FMT = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "bmp": "BMP", "gif": "GIF", "ico": "ICO"}
OFFICE_KINDS = {"pptx", "docx", "xlsx", "office", "txt", "legacy"}


class Unsupported(Exception):
    pass


class NeedOffice(Exception):
    pass


def unique(path: Path) -> Path:
    if not path.exists():
        return path
    for i in range(2, 200):
        cand = path.with_name(f"{path.stem}_{i}{path.suffix}")
        if not cand.exists():
            return cand
    return path


def out_path(src: Path, ext: str) -> Path:
    target = unique(src.with_suffix("." + ext))
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.access(target.parent, os.W_OK):
            return target
    except OSError:
        pass
    fallback = win.known_folder("documents") / "Sutradhar" / "Converted"
    fallback.mkdir(parents=True, exist_ok=True)
    return unique(fallback / target.name)


# ---------------------------------------------------------------- engines
def soffice() -> str | None:
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if exe:
        return exe
    for p in (r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if os.path.exists(p):
            return p
    return None


def slides_to_pdf(src: Path, dest: Path) -> Path:
    """Neither Office nor LibreOffice is available: draw each slide's text and pictures onto a
    page image and write a multi-page PDF. Layout is approximate; nothing is dropped."""
    from PIL import Image, ImageDraw, ImageFont
    from pptx import Presentation

    def px(emu) -> int:
        return int((emu or 0) / 914400 * 96)

    def font(size_pt):
        try:
            return ImageFont.load_default(size=max(9, int(size_pt or 18)))
        except TypeError:                                      # Pillow < 10.1 has no size argument
            return ImageFont.load_default()

    prs = Presentation(str(src))
    width, height = max(320, px(prs.slide_width)), max(240, px(prs.slide_height))
    pages = []
    for slide in prs.slides:
        page = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(page)
        for shape in slide.shapes:
            x, y = px(shape.left), px(shape.top)
            if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    size = next((run.font.size.pt for run in para.runs if run.font.size), 18)
                    text = "".join(run.text for run in para.runs)
                    if text.strip():
                        draw.text((x, y), text, fill="black", font=font(size))
                    y += int(size * 1.4)
                continue
            try:
                pic = Image.open(io.BytesIO(shape.image.blob)).convert("RGB")
            except Exception:
                continue
            page.paste(pic.resize((max(1, px(shape.width)), max(1, px(shape.height)))), (x, y))
        pages.append(page)
    if not pages:
        raise NeedOffice()
    pages[0].save(dest, "PDF", resolution=96.0, save_all=True, append_images=pages[1:])
    return dest


def office_to_pdf(src: Path, dest: Path) -> Path:
    """Microsoft Office via COM if present (best fidelity), else LibreOffice (free)."""
    if win.IS_WIN:
        try:
            import win32com.client
            ext = src.suffix.lower()
            if ext in (".pptx", ".ppt"):
                app = win32com.client.Dispatch("PowerPoint.Application")
                pres = app.Presentations.Open(str(src), WithWindow=False)
                pres.SaveAs(str(dest), 32)
                pres.Close()
                return dest
            if ext in (".docx", ".doc", ".rtf", ".txt"):
                app = win32com.client.Dispatch("Word.Application")
                doc = app.Documents.Open(str(src), ReadOnly=True)
                doc.SaveAs2(str(dest), FileFormat=17)
                doc.Close(False)
                return dest
            if ext in (".xlsx", ".xls", ".csv"):
                app = win32com.client.Dispatch("Excel.Application")
                wb = app.Workbooks.Open(str(src))
                wb.ExportAsFixedFormat(0, str(dest))
                wb.Close(False)
                return dest
        except Exception:
            pass
    exe = soffice()
    if not exe:
        if src.suffix.lower() == ".pptx":
            return slides_to_pdf(src, dest)
        raise NeedOffice()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(src)], capture_output=True,
                       timeout=180, check=True, **win._NOWIN)
        produced = Path(tmp) / (src.stem + ".pdf")
        if not produced.exists():
            raise NeedOffice()
        shutil.move(str(produced), str(dest))
    return dest


def pdf_to_images(pdf: Path, fmt: str, dest_stem: Path) -> Path:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(pdf))
    ext = "jpg" if fmt == "jpg" else fmt
    if len(doc) == 1:
        out = unique(dest_stem.with_suffix("." + ext))
        _save_image(doc[0].render(scale=200 / 72).to_pil(), out, fmt)
        return out
    folder = unique(dest_stem.with_name(dest_stem.name + "_pages"))
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(len(doc)):
        _save_image(doc[i].render(scale=200 / 72).to_pil(), folder / f"page_{i + 1:02d}.{ext}", fmt)
    return folder


def _save_image(img, out: Path, fmt: str):
    if fmt in ("jpg", "bmp") and img.mode in ("RGBA", "LA", "P"):
        from PIL import Image
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[-1])
        img = bg
    elif fmt in ("jpg", "bmp"):
        img = img.convert("RGB")
    if fmt == "ico":
        img.save(out, sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256) if s <= max(img.size)] or [(32, 32)])
    else:
        img.save(out, IMG_FMT[fmt])


def image_to_pdf(src: Path, dest: Path):
    from PIL import Image
    img = Image.open(src)
    if img.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", img.size, "white")
        rgba = img.convert("RGBA")
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")
    img.save(dest, "PDF", resolution=150.0)


def ocr_langs():
    try:
        import pytesseract
    except ImportError:
        return None, ""
    exe = shutil.which("tesseract") or next((p for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",) if os.path.exists(p)), None)
    if not exe:
        return None, ""
    pytesseract.pytesseract.tesseract_cmd = exe
    try:
        have = set(pytesseract.get_languages(config=""))
    except Exception:
        have = {"eng"}
    return pytesseract, "+".join(l for l in ("eng", "hin", "mar") if l in have) or "eng"


def image_to_searchable_pdf(img, dest: Path) -> bool:
    pt, langs = ocr_langs()
    if not pt:
        return False
    try:
        dest.write_bytes(pt.image_to_pdf_or_hocr(img, extension="pdf", lang=langs))
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- the matrix
def convert_file(src: Path, fmt: str) -> Path:
    kind = activedoc.kind_of(src)
    if kind == "image":
        if fmt == "pdf":
            dest = out_path(src, "pdf")
            image_to_pdf(src, dest)
            return dest
        if fmt in IMG_FMT:
            dest = out_path(src, "jpg" if fmt == "jpg" else fmt)
            from PIL import Image
            _save_image(Image.open(src), dest, fmt)
            return dest
        if fmt == "txt":
            pt, langs = ocr_langs()
            if not pt:
                raise Unsupported
            from PIL import Image
            dest = out_path(src, "txt")
            dest.write_text(pt.image_to_string(Image.open(src), lang=langs), encoding="utf-8")
            return dest
    elif kind == "pdf":
        if fmt in IMG_FMT:
            return pdf_to_images(src, fmt, src.with_suffix(""))
        if fmt == "txt":
            import pypdfium2 as pdfium
            doc = pdfium.PdfDocument(str(src))
            dest = out_path(src, "txt")
            dest.write_text("\n\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc))), encoding="utf-8")
            return dest
    elif kind in OFFICE_KINDS or kind == "csv":
        if fmt == "pdf" and kind != "csv":
            dest = out_path(src, "pdf")
            return office_to_pdf(src, dest)
        if fmt in IMG_FMT and kind != "csv":                      # slides/pages -> pdf -> images
            with tempfile.TemporaryDirectory() as tmp:
                pdf = office_to_pdf(src, Path(tmp) / (src.stem + ".pdf"))
                return pdf_to_images(pdf, fmt, src.with_suffix(""))
        if kind == "docx" and fmt == "txt":
            import docx
            dest = out_path(src, "txt")
            dest.write_text("\n".join(p.text for p in docx.Document(str(src)).paragraphs), encoding="utf-8")
            return dest
        if kind == "pptx" and fmt == "txt":
            from pptx import Presentation
            parts = []
            for i, s in enumerate(Presentation(str(src)).slides, 1):
                parts.append(f"--- Slide {i} ---")
                parts += [sh.text_frame.text for sh in s.shapes if getattr(sh, "has_text_frame", False) and sh.has_text_frame]
            dest = out_path(src, "txt")
            dest.write_text("\n".join(parts), encoding="utf-8")
            return dest
        if kind == "xlsx" and fmt == "csv":
            import csv

            import openpyxl
            wb = openpyxl.load_workbook(str(src), data_only=True)
            dest = out_path(src, "csv")
            with open(dest, "w", newline="", encoding="utf-8-sig") as f:
                csv.writer(f).writerows(wb.worksheets[0].iter_rows(values_only=True))
            return dest
        if kind == "csv" and fmt == "xlsx":
            import csv

            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            with open(src, newline="", encoding="utf-8-sig") as f:
                for row in csv.reader(f):
                    ws.append(row)
            dest = out_path(src, "xlsx")
            wb.save(dest)
            return dest
        if kind == "txt" and fmt == "docx":
            import docx
            d = docx.Document()
            for line in src.read_text(encoding="utf-8", errors="ignore").splitlines():
                d.add_paragraph(line)
            dest = out_path(src, "docx")
            d.save(dest)
            return dest
    raise Unsupported


def _pick_source(ctx: Ctx, cont):
    from .files import current
    attached = current(ctx.engine)
    doc = ({"path": attached["path"]} if attached
           else activedoc.active_document(ctx.engine.context.get("last_fg"), candidate_roots()))
    if doc:
        return cont(Path(doc["path"]))
    latest = activedoc.newest_file(win.known_folder("downloads"))
    choices = [(f"{latest.name}  (latest download)", str(latest))] if latest else []

    def picked(v: str) -> Result:
        return cont(Path(v)) if Path(v).is_file() else fail("r.doc_none")
    return ctx.ask("q.file_pick", choices, picked, "file", browse="file")


@skill("convert.file")
def convert_cmd(ctx: Ctx, fmt: str, **_):
    def go(src: Path) -> Result:
        try:
            dest = convert_file(src, fmt)
        except NeedOffice:
            return fail("r.convert_need_office")
        except Unsupported:
            return fail("r.convert_unsupported", src=src.suffix.lstrip(".").upper() or "file", fmt=fmt.upper())
        except Exception as exc:
            return fail("r.fail", why=f"{type(exc).__name__}: {exc}")
        ctx.bus.emit("file_ready", path=str(dest))
        return ok("r.convert_done", spoken="r.convert_short", fmt=fmt.upper(), file=dest.name)
    return _pick_source(ctx, go)


@skill("convert.screen_pdf")
def screen_pdf(ctx: Ctx, **_):
    from .screen import _grab
    img = _grab(ctx)
    fg = ctx.engine.context.get("last_fg")
    rect = win.window_rect(fg["hwnd"]) if fg else None
    if rect:
        l, t, r, b = rect
        img = img.crop((max(0, l), max(0, t), min(img.width, r), min(img.height, b))) if r - l > 200 and b - t > 150 else img
    folder = win.known_folder("documents") / "Sutradhar" / "PDFs"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / time.strftime("Screen_%Y%m%d_%H%M%S.pdf")
    if not image_to_searchable_pdf(img.convert("RGB"), dest):
        img.convert("RGB").save(dest, "PDF", resolution=150.0)
    ctx.bus.emit("file_ready", path=str(dest))
    return ok("r.screen_pdf", spoken="r.screen_pdf_short", file=dest.name)
