"""Voice and typed commands for the selected automation integrations."""
from __future__ import annotations

import json
import os
import re
import webbrowser

from ..integrations import http
from ..integrations.knowledge import wikipedia_articles
from .base import fail, say, skill


@skill("web.wikipedia", online=True)
def wikipedia(ctx, query: str):
    query = query.strip()
    if not query or len(query) > 250:
        return say("Enter a Wikipedia topic of 1–250 characters.", ok=False)
    if ctx.abort.is_set():
        return fail("m.aborted")
    try:
        articles = wikipedia_articles(query, ctx.lang)
    except (OSError, ValueError, TypeError, AttributeError):
        return say("Wikipedia lookup is unavailable. Try again or use Search the web.", ok=False)
    if ctx.abort.is_set():
        return fail("m.aborted")
    if not articles:
        return say("Wikipedia found no matching articles.", ok=False)
    choices = [(title, str(i)) for i, (title, _) in enumerate(articles, 1)]
    links = {str(i): article for i, article in enumerate(articles, 1)}

    def open_article(value):
        if ctx.abort.is_set():
            return fail("m.aborted")
        if value not in links:
            return say("Choose an article from the search results.", ok=False)
        title, url = links[value]
        opened = webbrowser.open(url)
        return say(f"Opened {title}." if opened else "The browser could not be opened.", ok=opened)

    return ctx.ask("Which Wikipedia article should I open?", choices, open_article)


@skill("workflow.codewords", online=True)
def codewords(ctx, workflow: str):
    key = os.environ.get("CODEWORDS_API_KEY", "").strip()
    if not key:
        return say("CodeWords is optional. Its API requires a CodeWords Pro or Business key.", ok=False)
    try:
        config = json.loads(os.environ.get("SUTRADHAR_CODEWORDS_WORKFLOWS", "{}"))
        entry = config.get(workflow.strip().casefold())
        service_id = entry.get("id") if isinstance(entry, dict) else None
        inputs = entry.get("inputs", {}) if isinstance(entry, dict) else {}
        if (not isinstance(service_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", service_id)
                or not isinstance(inputs, dict)):
            raise ValueError
    except (ValueError, AttributeError):
        return say("That CodeWords workflow is missing or invalid in the local configuration.", ok=False)
    if ctx.abort.is_set():
        return fail("m.aborted")

    def run(value):
        if value != "yes" or ctx.abort.is_set():
            return fail("m.aborted")
        try:
            result = http.request_json(f"https://runtime.codewords.ai/run/{service_id}", inputs,
                                       headers={"Authorization": f"Bearer {key}"}, timeout=30)
        except (OSError, ValueError):
            return say("CodeWords did not confirm a result. Check its run history before retrying.", ok=False)
        if ctx.abort.is_set():
            return fail("m.aborted")
        return say(json.dumps(result, ensure_ascii=False)[:1600], silent=True)

    return ctx.ask(f"Run CodeWords service {service_id} with its configured inputs?",
                   [("Run workflow", "yes"), ("Cancel", "__cancel__")], run, kind="confirm")


@skill("desktop.visual_click")
def visual_click(ctx, label: str):
    from ..integrations.desktop import propose_click
    return propose_click(ctx, label)


@skill("desktop.describe")
def desktop_description(ctx):
    from ..integrations.desktop import describe_window
    return describe_window(ctx)


@skill("browser.links")
def browser_links(ctx):
    from ..platform_win import win
    from .windowsctl import _controls

    app = win.foreground_info(os.getpid())
    if not app or app["hwnd"] != ctx.input_target or app["proc"].lower() not in {
        "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "vivaldi.exe", "opera.exe",
    }:
        return say("Select a browser window first.", ok=False)
    controls = _controls(ctx)
    labels = list(dict.fromkeys(c.element_info.name.strip() for c in controls
                               if c.element_info.control_type == "Hyperlink"))[:25]
    if ctx.abort.is_set():
        return fail("m.aborted")
    if not labels:
        return say("This browser exposed no named links on the active page.", ok=False)
    return say("\n".join(f"{i}. {label[:120]}" for i, label in enumerate(labels, 1)), silent=True)


@skill("desktop.focus_window")
def focus_window(ctx, title: str):
    from ..platform_win import win
    from .windowsctl import enum_windows, plan_close

    if not win.IS_WIN:
        return say("Window switching requires Windows.", ok=False)
    term = title.strip().casefold()
    if not term or len(term) > 160 or ctx.abort.is_set():
        return say("Enter a window title.", ok=False)
    windows = plan_close(enum_windows(), os.getpid())
    exact = [w for w in windows if term == w["title"].casefold()]
    matches = exact or [w for w in windows if term in w["title"].casefold()]
    if not matches:
        return say("No open app matches that title.", ok=False)
    offered = {str(i): w for i, w in enumerate(matches[:4], 1)}

    def focus(value):
        if value not in offered or ctx.abort.is_set():
            return fail("m.aborted")
        target = offered[value]
        current = next((w for w in plan_close(enum_windows(), os.getpid())
                        if (w["hwnd"], w["pid"], w["title"]) ==
                        (target["hwnd"], target["pid"], target["title"])), None)
        if current is None:
            return say("The window changed. Search for it again.", ok=False)
        import win32con
        import win32gui
        try:
            if win32gui.IsIconic(current["hwnd"]):
                win32gui.ShowWindow(current["hwnd"], win32con.SW_RESTORE)
            if ctx.abort.is_set():
                return fail("m.aborted")
            win32gui.SetForegroundWindow(current["hwnd"])
        except Exception:
            return say("Windows declined the focus change.", ok=False)
        if win.hwnd_foreground() != current["hwnd"]:
            return say("Windows declined the focus change.", ok=False)
        return say(f'Focused {current["title"]}.')

    return ctx.ask("Which window should I focus?", [(w["title"], i) for i, w in offered.items()], focus)


@skill("llm.gemini", online=True)
def ask_gemini(ctx, prompt: str):
    # Preserve the legacy utterance, not the incompatible cloud provider.
    from .ai import ask
    return ask(ctx, prompt)
