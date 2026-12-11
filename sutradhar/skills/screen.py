"""Screenshot, OCR reading and 'click what I say' — works across scripts.

Say «सबमिट वर क्लिक कर» and the English button 'Submit' is found: both are reduced to a
consonant skeleton (sbmt) before comparing.  This is the cross-script click.
"""
from __future__ import annotations

import os
import shutil
import threading
from datetime import datetime
from uuid import uuid4
from tempfile import NamedTemporaryFile
from pathlib import Path

from rapidfuzz import fuzz

from ..i18n.normalize import normalize, skeleton
from ..platform_win import win
from .base import Ctx, fail, ok, skill

_TESS_PATHS = [r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
               str(Path.home() / "AppData/Local/Programs/Tesseract-OCR/tesseract.exe")]


_CAPTURE_LOCK = threading.Lock()


def _grab(ctx: Ctx):
    import pyautogui
    with _CAPTURE_LOCK:
        try:
            img = pyautogui.screenshot()
            if not looks_blank(img):
                return img
        except Exception:
            img = None
        try:
            import mss
            from PIL import Image
            with mss.mss() as sct:
                shot = sct.grab(sct.monitors[1])
                return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        except Exception:
            if img is None:
                raise
            return img


def _tesseract():
    try:
        import pytesseract
    except ImportError:
        return None, ""
    exe = shutil.which("tesseract") or next((p for p in _TESS_PATHS if os.path.exists(p)), None)
    if not exe:
        return None, ""
    pytesseract.pytesseract.tesseract_cmd = exe
    try:
        have = set(pytesseract.get_languages(config=""))
    except Exception:
        have = {"eng"}
    langs = "+".join(l for l in ("eng", "hin", "mar") if l in have) or "eng"
    return pytesseract, langs


def looks_blank(img) -> bool:
    """True if the capture is a single flat colour (all black happens with protected/GPU-only windows)."""
    from PIL import ImageStat
    small = img.convert("RGB").resize((64, 36))
    ext = ImageStat.Stat(small).extrema
    return all(hi - lo < 3 for lo, hi in ext)


def thumb_data_url(img, width: int = 360) -> str:
    """Small JPEG preview so the panel can *show* the screenshot right away."""
    import base64
    import io
    t = img.convert("RGB")
    t.thumbnail((width, int(width * 0.62)))
    buf = io.BytesIO()
    t.save(buf, "JPEG", quality=78)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def screenshot_path(folder: Path) -> Path:
    return folder / (datetime.now().strftime("Sutradhar_%Y%m%d_%H%M%S_%f") + "_" + uuid4().hex[:6] + ".png")


def save_png_verified(img, path: Path) -> None:
    """Write to a temp file, re-open it to prove it is a real image, then rename into place.
    (OneDrive/Explorer can otherwise pick up a half-written file and show a blank icon.)"""
    from PIL import Image
    with NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as handle:
        tmp = Path(handle.name)
    try:
        with tmp.open("wb") as handle:
            img.convert("RGB").save(handle, "PNG")
            handle.flush()
            os.fsync(handle.fileno())
        with Image.open(tmp) as check:
            check.verify()
        with Image.open(tmp) as check:
            check.load()
            if check.size != img.size:
                raise OSError("saved image has the wrong size")
        os.replace(tmp, path)
        if win.IS_WIN:
            try:
                import ctypes
                ctypes.windll.shell32.SHChangeNotify(0x00000002, 0x0005, ctypes.c_wchar_p(str(path)), None)
            except Exception:
                pass
    finally:
        tmp.unlink(missing_ok=True)


@skill("screen.screenshot")
def screenshot(ctx: Ctx, **_):
    img = _grab(ctx)
    if looks_blank(img):
        return fail("r.screenshot_blank")
    # Local-first avoids OneDrive placeholder/hydration issues; use existing local Pictures.
    pictures = win.known_folder("pictures")
    if any("onedrive" in part.casefold() for part in pictures.parts):
        pictures = Path.home() / "Pictures"
    folder = pictures / "Screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    path = screenshot_path(folder)
    try:
        save_png_verified(img, path)
    except OSError as exc:
        return fail("r.fail", why=str(exc))
    ctx.bus.emit("file_ready", path=str(path), thumb=thumb_data_url(img))
    return ok("r.screenshot", spoken="r.screenshot_short", path=str(path))


@skill("screen.read")
def screen_read(ctx: Ctx, **_):
    pt, langs = _tesseract()
    if not pt:
        return fail("r.need_ocr")
    text = " ".join(pt.image_to_string(_grab(ctx), lang=langs).split())
    return ok("r.screen_text", answer=True, text=text[:400]) if text else fail("r.screen_empty")


@skill("screen.click_text")
def click_text(ctx: Ctx, text: str, **_):
    pt, langs = _tesseract()
    if not pt:
        return fail("r.need_ocr")
    import pyautogui
    target = ctx.input_target
    rect = win.window_rect(target) if target else None
    if win.IS_WIN and not rect:
        return fail("r.fail", why="The target window could not be located")
    img = _grab(ctx)
    x0, y0 = 0, 0
    if rect:
        x0, y0, x1, y1 = rect
        crop = (max(0, x0), max(0, y0), min(img.width, x1), min(img.height, y1))
        if crop[0] >= crop[2] or crop[1] >= crop[3]:
            return fail("r.fail", why="Click by text requires the target to be visible on the primary display")
        img = img.crop(crop)
        x0, y0 = crop[:2]
    data = pt.image_to_data(img, lang=langs, output_type=pt.Output.DICT, timeout=10)
    words = [(data["text"][i], data["left"][i], data["top"][i], data["width"][i], data["height"][i],
              (data["block_num"][i], data["par_num"][i], data["line_num"][i]))
             for i in range(len(data["text"])) if data["text"][i].strip() and float(data["conf"][i]) > 35]
    n = max(1, len(text.split()))
    q_norm, q_skel = normalize(text), skeleton(text)
    candidates = []
    for i in range(len(words)):
        chunk = words[i:i + n]
        if len(chunk) < n:
            break
        if any(w[5] != chunk[0][5] for w in chunk):
            continue
        joined = " ".join(w[0] for w in chunk)
        score = max(fuzz.ratio(q_norm, normalize(joined)),
                    fuzz.ratio(q_skel, skeleton(joined)) * 0.95 if len(q_skel) >= 3 else 0)
        if score >= 82:
            x1, y1 = min(w[1] for w in chunk), min(w[2] for w in chunk)
            x2, y2 = max(w[1] + w[3] for w in chunk), max(w[2] + w[4] for w in chunk)
            candidates.append((score, (x0 + (x1 + x2) // 2, y0 + (y1 + y2) // 2)))
    if not candidates:
        return fail("r.text_missing", text=text)
    candidates.sort(reverse=True)
    score, point = candidates[0]
    if len(candidates) > 1 and score - candidates[1][0] < 4:
        return fail("r.fail", why=f'Multiple matches for "{text}". Try a more specific label.')
    if ctx.abort.is_set():
        return fail("m.aborted")
    if target and (win.hwnd_foreground() != target or win.window_rect(target) != rect
                   or not win.window_owns_point(target, *point)):
        return fail("r.fail", why="The target moved or lost focus before the click")
    pyautogui.click(*point)
    return ok("r.clicked", text=text)
