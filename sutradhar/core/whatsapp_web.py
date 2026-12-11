"""Visible, local WhatsApp Web session. No unofficial API, scraping service or credentials.
All Playwright calls are serialized on their own thread. Never send to a guessed chat.
"""
from __future__ import annotations
import queue
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit


def identity(value):
    return ' '.join(value.split()).casefold()


class WhatsAppError(RuntimeError):
    pass


class WhatsAppWeb:
    def __init__(self, profile: Path):
        self.profile = profile
        self.jobs = queue.Queue()
        self.browser = self.page = self.pw = None
        threading.Thread(target=self._worker, daemon=True, name='WhatsAppWeb').start()

    def _worker(self):
        while True:
            job = self.jobs.get()
            if job is None:
                try:
                    if self.browser: self.browser.close()
                    if self.pw: self.pw.stop()
                except Exception: pass
                return
            fn, abort, result = job
            try:
                if abort.is_set():
                    raise WhatsAppError('Cancelled.')
                result.put((True, fn(abort)))
            except Exception as exc:
                result.put((False, str(exc)[:400]))

    def close(self):
        self.jobs.put(None)

    def call(self, fn, abort):
        result = queue.Queue(1)
        self.jobs.put((fn, abort, result))
        # Do not abandon a live send job on timeout; its waits are bounded and cancel-aware.
        ok, value = result.get()
        if not ok:
            raise WhatsAppError(value)
        return value

    def _check(self, abort):
        if abort.is_set():
            raise WhatsAppError('Cancelled.')

    def _wait(self, fn, abort, seconds=12):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self._check(abort)
            val = fn()
            if val:
                return val
            abort.wait(.2)
        return None

    def _page(self, abort):
        self._check(abort)
        if self.page is not None and not self.page.is_closed():
            if urlsplit(self.page.url).hostname == 'web.whatsapp.com':
                self.page.bring_to_front()
                return self.page
            self.page.goto('https://web.whatsapp.com/', wait_until='domcontentloaded', timeout=20000)
            return self.page
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise WhatsAppError('Install the project requirements (Playwright is required).') from None
        if self.browser is not None:
            try: self.browser.close()
            except Exception: pass
        if self.pw is None:
            self.pw = sync_playwright().start()
        errors = []
        for channel in ('msedge', 'chrome', None):
            self._check(abort)
            try:
                opts = dict(headless=False, timeout=12000, viewport=None)
                if channel: opts['channel'] = channel
                self.browser = self.pw.chromium.launch_persistent_context(str(self.profile), **opts)
                break
            except Exception as exc:
                errors.append(str(exc).splitlines()[0])
        else:
            raise WhatsAppError('Could not open Edge/Chrome. Close other Sutradhar instances or install Chromium with python -m playwright install chromium.')
        self.page = self.browser.pages[0] if self.browser.pages else self.browser.new_page()
        self.page.set_default_timeout(3500)
        self.page.goto('https://web.whatsapp.com/', wait_until='domcontentloaded', timeout=20000)
        self.page.bring_to_front()
        return self.page

    def _searchbox(self, p):
        return p.locator('#side [contenteditable="true"][role="textbox"], #side [contenteditable="true"]').first

    def _ready(self, p, abort):
        if not self._wait(lambda: self._searchbox(p).is_visible(), abort, 90):
            raise WhatsAppError('WhatsApp is not ready. Scan the QR code in the opened browser, wait for chats, then repeat your command.')

    def _header(self, p):
        # Chat title is the titled span in the conversation header, not a sidebar result.
        primary = p.locator('#main header [data-testid="conversation-info-header-chat-title"][title]')
        if primary.count() == 1 and primary.is_visible():
            return [primary.get_attribute("title") or ""]
        headers = p.locator('#main header span[title]')
        return [x.get_attribute('title') or '' for x in headers.all() if x.is_visible()]

    def _verify(self, p, name):
        titles = self._header(p)
        return len(titles) == 1 and identity(titles[0]) == identity(name)

    def open_chat(self, name, phone, abort):
        p = self._page(abort)
        self._ready(p, abort)
        if phone:
            if not re.fullmatch(r'[1-9][0-9]{7,14}', phone):
                raise WhatsAppError('Invalid international phone number.')
            p.goto('https://web.whatsapp.com/send?phone='+quote(phone), wait_until='domcontentloaded', timeout=20000)
            def phone_header():
                h = self._header(p)
                return h[0] if len(h)==1 and self._composer(p).is_visible() else None
            title = self._wait(phone_header, abort, 25)
            if not title:
                raise WhatsAppError('Could not open that phone number. Check whether it is registered on WhatsApp.')
            return title
        search = self._searchbox(p)
        search.fill(name)
        def exact_rows():
            rows = p.locator('#pane-side span[title], #side [role="listitem"] span[title]')
            return [x for x in rows.all() if x.is_visible() and identity(x.get_attribute('title') or '') == identity(name)]
        def fuzzy_rows():
            rows = p.locator('#pane-side span[title], #side [role="listitem"] span[title]')
            q = identity(name)
            cands = []
            for x in rows.all():
                if not x.is_visible():
                    continue
                t = identity(x.get_attribute('title') or '')
                if t and (q in t or t in q):
                    cands.append(x)
            return cands
        rows = self._wait(exact_rows, abort, 6)
        matched_title = name
        if not rows:
            rows = self._wait(fuzzy_rows, abort, 4)
            if rows and len(rows) == 1:
                matched_title = rows[0].get_attribute('title') or name
            elif rows and len(rows) > 1:
                titles = ", ".join((r.get_attribute('title') or '') for r in rows[:4])
                raise WhatsAppError(f'Multiple matching chats found ({titles}). Say the full chat name or phone number.')
        if not rows:
            raise WhatsAppError(f'No WhatsApp chat named "{name}" found. Make sure it exists in WhatsApp or save their phone number in memory ("remember {name}\'s number is ...").')
        # Allow search results to settle before checking duplicate names.
        abort.wait(.5); self._check(abort)
        if matched_title == name:
            rows = exact_rows() or fuzzy_rows()
        else:
            rows = fuzzy_rows()
        if len(rows) != 1:
            raise WhatsAppError('Multiple matching chats, or results changed. Use an international phone number.')
        matched_title = rows[0].get_attribute('title') or matched_title
        rows[0].click()
        if not self._wait(lambda: self._verify(p, matched_title) and self._composer(p).is_visible(), abort):
            raise WhatsAppError('Could not verify the selected conversation. No message sent.')
        return matched_title

    def _composer(self, p):
        return p.locator('#main footer [contenteditable="true"][role="textbox"], #main footer [contenteditable="true"]').first

    def messages(self, name, abort):
        p = self._page(abort)
        if not self._verify(p, name):
            raise WhatsAppError('The selected chat changed. Repeat your read request.')
        rows = p.locator('#main .message-in, #main .message-out').all()[-10:]
        result = []
        for row in rows:
            self._check(abort)
            parts = row.locator('.selectable-text.copyable-text').all_inner_texts()
            if parts:
                direction = 'You' if 'message-out' in (row.get_attribute('class') or '') else name
                result.append(direction+': '+' '.join(parts))
        if not self._verify(p, name):
            raise WhatsAppError('Chat changed while reading.')
        return result

    def draft(self, name, text, abort):
        p = self._page(abort)
        if not self._verify(p, name):
            raise WhatsAppError('Selected chat changed. No draft composed.')
        composer = self._composer(p)
        if not composer.is_visible() or composer.inner_text().strip():
            raise WhatsAppError('Message composer unavailable or already has a draft.')
        self._check(abort)
        composer.fill(text)
        if not self._verify(p, name) or composer.inner_text().rstrip('\n') != text:
            raise WhatsAppError('Could not verify draft. Nothing sent automatically.')
        return True

    def send(self, name, text, abort):
        p = self._page(abort)
        if not self._verify(p, name):
            raise WhatsAppError('The selected chat changed. No message sent.')
        composer = self._composer(p)
        if not composer.is_visible():
            raise WhatsAppError('Message composer unavailable.')
        if composer.inner_text().strip():
            raise WhatsAppError('There is already a draft. Clear or send it manually first.')
        def outgoing():
            return p.locator('#main .message-out .selectable-text.copyable-text').all_inner_texts()
        before = outgoing().count(text)
        composer.fill(text)
        self._check(abort)
        if not self._verify(p, name) or composer.inner_text().rstrip('\n') != text:
            raise WhatsAppError('Draft or recipient verification failed. Nothing sent automatically.')
        self._check(abort)
        composer.press('Enter')
        if self._wait(lambda: self._verify(p, name) and outgoing().count(text) > before, abort, 12):
            return True
        raise WhatsAppError('Send was attempted but the outgoing message could not be verified. Check WhatsApp before retrying to avoid duplicates.')
