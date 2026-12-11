from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import threading
import urllib.parse
import webbrowser

from ..i18n import lexicon as lx
from .base import Ctx, fail, ok, skill


def _open_chrome(url: str) -> bool:
    candidates = [shutil.which('chrome.exe')]
    for key in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
        if base := os.environ.get(key):
            candidates.append(Path(base) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe')
    for executable in candidates:
        if executable and Path(executable).is_file():
            try:
                subprocess.Popen([str(executable), url], creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                return True
            except OSError:
                continue
    return False


@skill("web.search", online=True)
def web_search(ctx: Ctx, query: str):
    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))
    return ok()


@skill("web.youtube_search", online=True)
def yt_search(ctx: Ctx, query: str):
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    return ok() if _open_chrome(url) else fail('r.fail', why='Google Chrome is not installed or could not start')


@skill("web.youtube_play", online=True)
def yt_play(ctx: Ctx, query: str):
    """Resolve the first matching video with yt-dlp (free); fall back to the YouTube results page."""
    url, box = None, {}

    def look():
        try:
            import yt_dlp
            with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": True}) as y:
                info = y.extract_info(f"ytsearch1:{query}", download=False)
            e = (info.get("entries") or [None])[0]
            if e and e.get("id"):
                box["url"] = f"https://www.youtube.com/watch?v={e['id']}"
        except Exception:
            pass

    th = threading.Thread(target=look, daemon=True)
    th.start()
    th.join(8)
    url = box.get("url") or "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    if ctx.abort.is_set():
        return fail('m.aborted')
    return ok() if _open_chrome(url) else fail('r.fail', why='Google Chrome is not installed or could not start')


@skill("web.open", online=True)
def web_open(ctx: Ctx, site: str):
    url = lx.SITES[site]["url"] if site in lx.SITES else (site if site.startswith("http") else "https://" + site)
    webbrowser.open(url)
    return ok("r.opened", name=lx.display_name("site", site, ctx.lang) if site in lx.SITES else site)


_BROWSER_DONE = {
    "new_tab": ("New tab opened.", "नया टैब खुल गया।", "नवीन टॅब उघडला."),
    "close_tab": ("Tab closed.", "टैब बंद कर दिया।", "टॅब बंद केला."),
    "reopen_tab": ("Reopened the last closed tab.", "पिछला बंद टैब फिर खोल दिया।", "शेवटचा बंद टॅब पुन्हा उघडला."),
    "next_tab": ("Switched tab.", "अगले टैब पर गया।", "पुढच्या टॅबवर गेलो."),
    "prev_tab": ("Switched tab.", "पिछले टैब पर गया।", "मागच्या टॅबवर गेलो."),
    "back": ("Went back.", "पीछे गया।", "मागे गेलो."),
    "forward": ("Went forward.", "आगे गया।", "पुढे गेलो."),
    "refresh": ("Page refreshed.", "पेज रीफ्रेश किया।", "पेज रिफ्रेश केला."),
    "scroll_up": ("Scrolled up.", "ऊपर स्क्रॉल किया।", "वर स्क्रोल केले."),
    "scroll_down": ("Scrolled down.", "नीचे स्क्रॉल किया।", "खाली स्क्रोल केले."),
    "find": ("Find box opened.", "पेज पर खोज खुल गई।", "पेजवर शोध उघडला."),
    "history": ("Opened browser history.", "ब्राउज़र हिस्ट्री खोल दी।", "ब्राउझर इतिहास उघडला."),
    "downloads": ("Opened downloads.", "डाउनलोड खोल दिए।", "डाउनलोड उघडले."),
    "bookmark": ("Bookmark dialog opened.", "बुकमार्क डायलॉग खुल गया।", "बुकमार्क डायलॉग उघडला."),
    "bookmarks": ("Opened bookmarks.", "बुकमार्क्स खोल दिए।", "बुकमार्क्स उघडले."),
    "new_window": ("New browser window opened.", "नई ब्राउज़र विंडो खुल गई।", "नवीन ब्राउझर विंडो उघडली."),
    "zoom_in": ("Zoomed in.", "ज़ूम बढ़ाया।", "झूम वाढवला."),
    "zoom_out": ("Zoomed out.", "ज़ूम घटाया।", "झूम कमी केला."),
    "zoom_reset": ("Zoom reset.", "ज़ूम रीसेट किया।", "झूम रीसेट केला."),
}


def _localized(lang: str, rows: tuple[str, str, str]) -> str:
    return {"en": rows[0], "hi": rows[1], "mr": rows[2]}.get(lang, rows[0])


@skill("browser.control")
def browser_control(ctx: Ctx, action: str, query: str = "", browser: str = ""):
    """One validated entry point for browser launching and shortcut-driven control."""
    from ..core import browser as br
    act = (action or "").strip()
    if act == "open":
        key = br.key_for(browser) or br.key_for(query) or ctx.settings.get("browser_default") or None
        site = lx.lookup("site", query)
        target = lx.SITES[site]["url"] if site in lx.SITES else query
        if not br.open_target(target, key):
            return fail("r.fail", why="Could not open the browser")
        return ok("r.browser_opened", answer=True, target=query[:60], browser=(key or "default").title())
    if act == "default":
        key = br.key_for(query or browser)
        if not key:
            return ok("r.browser_unknown", answer=True)
        ctx.settings["browser_default"] = key
        return ok("r.browser_default", answer=True, browser=key.title())
    if br.foreground_browser() is None:
        return ok("r.browser_no_window", answer=True)
    if not br.press(act, query):
        return fail("r.fail", why="That browser action is not supported")
    return ok("r.browser_action", answer=True, action=_localized(ctx.lang, _BROWSER_DONE.get(act, ("Done.", "हो गया।", "झाले."))))
