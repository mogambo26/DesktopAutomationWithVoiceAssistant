"""Translate what is on screen, live, as an overlay -- Windows' own language is never changed."""
from __future__ import annotations

import threading
import time

from ..core import screenocr
from ..core.translate import LANG_NAME, Translator, script_lang
from ..i18n.strings import LANG_LABEL
from .base import Ctx, fail, ok, say, skill

_PUBLISH_LOCK = threading.RLock()


def translation_help(ctx):
    if ctx.settings["force_offline"] or ctx.settings["translate_engine"] == "offline":
        return "Offline translation needs an installed language pair. Run setup_translation.bat and select offline setup."
    return "Translation providers did not return a translation. Run setup_translation.bat to test the online service and OCR or install offline translation."


def _translator(ctx: Ctx) -> Translator:
    e = ctx.engine
    if not hasattr(e, "translator"):
        e.translator = Translator(e.settings, lambda: not e.settings["force_offline"])
    return e.translator


def translate_screen_once(ctx: Ctx, target: str, img=None, stop_event=None) -> tuple[int, str]:
    """-> (blocks translated, engine). Emits 'translation' for the overlay."""
    from .screen import _grab
    tr = _translator(ctx)
    if img is None:
        img = _grab(ctx)
    blocks = screenocr.find_blocks(img)
    texts = [b.text for b in blocks]
    outs = tr.many(texts, target)
    if not any(outs) and any(script_lang(t) != target for t in texts):
        raise RuntimeError(translation_help(ctx))
    shown = [dict(x=b.x, y=b.y, w=b.w, h=b.h, text=o, bg=b.bg, fg=b.fg) for b, o in zip(blocks, outs) if o]
    with _PUBLISH_LOCK:
        if stop_event is not None and (stop_event.is_set() or ctx.engine.context.get("live_translate_stop") is not stop_event):
            return 0, tr.last_engine
        ctx.bus.emit("translation", boxes=shown, lang=target, size=list(img.size))
    return len(shown), tr.last_engine


@skill("translate.screen")
def screen(ctx: Ctx, lang: str, **_):
    if lang not in LANG_NAME:
        return fail("r.fail", why=lang)
    if screenocr.tesseract()[0] is None:
        return fail("r.need_ocr")
    if not _translator(ctx).available():
        return fail("r.fail", why=translation_help(ctx))
    n, engine = translate_screen_once(ctx, lang)
    if n == 0:
        return fail("r.translate_none")
    return ok("r.translated", lang=LANG_LABEL[lang], n=n)


def _fingerprint(img) -> bytes:
    small = img.convert("L").resize((48, 27))
    return bytes(v // 24 for v in small.tobytes())


@skill("translate.live")
def live(ctx: Ctx, lang: str, **_):
    e = ctx.engine
    if lang not in LANG_NAME:
        return fail("r.fail", why=lang)
    if screenocr.tesseract()[0] is None:
        return fail("r.need_ocr")
    if not _translator(ctx).available():
        return fail("r.fail", why=translation_help(ctx))
    with _PUBLISH_LOCK:
        stop = e.context.get("live_translate_stop")
        if stop:
            stop.set()
        stop = threading.Event()
        e.context["live_translate_stop"] = stop

    def loop():
        last, last_run = b"", 0.0
        waiting_for_text = False
        while not stop.is_set():
            try:
                img = _grab_quiet(ctx)
                fp = _fingerprint(img)
                changed = sum(1 for a, b in zip(fp, last) if a != b) > 25 if last else True
                if changed or time.time() - last_run > 6:
                    count, _ = translate_screen_once(ctx, lang, img, stop_event=stop)
                    if count == 0 and not waiting_for_text and not stop.is_set():
                        e.bus.emit("result", ok=True, lang=ctx.lang, message="Waiting for readable text to translate on the primary display.")
                    waiting_for_text = count == 0
                    last, last_run = fp, time.time()
            except Exception as exc:
                import logging
                logging.getLogger(__name__).exception("Live translation cycle failed")
                with _PUBLISH_LOCK:
                    if e.context.get("live_translate_stop") is stop and not stop.is_set():
                        e._reply(f"Live translation stopped. {exc}", False, ctx.lang)
                break
            stop.wait(1.2)
        # Only the owner of the current session may clear its overlay.
        with _PUBLISH_LOCK:
            if e.context.get("live_translate_stop") is stop:
                e.context.pop("live_translate_stop", None)
                e.bus.emit("translation_clear")
    threading.Thread(target=loop, daemon=True, name="Sutradhar-LiveTranslate").start()
    return ok("r.translate_live_on", lang=LANG_LABEL[lang])


def _grab_quiet(ctx: Ctx):
    """Capture without hiding the UI (the overlay is excluded from capture by the OS where supported)."""
    import os
    from PIL import Image, ImageGrab
    from ..platform_win import win

    if ctx.engine.context.get("capture_excluded"):
        return ImageGrab.grab()
    if not win.IS_WIN:
        raise RuntimeError("Live window capture requires Windows.")
    import win32api, win32gui, win32process
    target = win.foreground_info(os.getpid()) or ctx.engine.context.get("last_fg")
    hwnd = (target or {}).get("hwnd")
    if not hwnd or not win32gui.IsWindow(hwnd) or win32gui.IsIconic(hwnd):
        raise RuntimeError("Bring the window you want translated to the foreground and try again.")
    if win32process.GetWindowThreadProcessId(hwnd)[1] != target["pid"]:
        raise RuntimeError("The selected window has closed. Select it again.")
    # Capture the target window directly so the overlay and panel stay on screen.
    frame = ImageGrab.grab(window=hwnd)
    x, y = win32gui.ClientToScreen(hwnd, (0, 0))
    _, _, width, height = win32gui.GetClientRect(hwnd)
    right, bottom = win32gui.ClientToScreen(hwnd, (width, height))
    physical = (right - x, bottom - y)
    if min(physical) < 1:
        raise RuntimeError("The selected window has no visible content.")
    if frame.size != physical:
        frame = frame.resize(physical)
    canvas = Image.new("RGB", (win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1)))
    canvas.paste(frame, (x, y))
    return canvas


@skill("translate.stop")
def stop(ctx: Ctx, **_):
    with _PUBLISH_LOCK:
        st = ctx.engine.context.pop("live_translate_stop", None)
        if st:
            st.set()
        ctx.bus.emit("translation_clear")
    return ok("r.translate_off")


@skill("translate.text")
def text(ctx: Ctx, text: str, lang: str, **_):
    out = _translator(ctx).one(text, lang) if lang in LANG_NAME else None
    return say(out) if out else fail("r.fail", why=translation_help(ctx))
