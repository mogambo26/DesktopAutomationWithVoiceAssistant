"""Windows-native WhatsApp automation. Fail closed on inaccessible or ambiguous UI."""
from __future__ import annotations
import os, re, time
from .whatsapp_web import WhatsAppError, identity

class WhatsAppAccessibilityError(WhatsAppError):
    """No verified accessible target; no message has been written."""


class WhatsAppDesktop:
    def close(self): pass

    def call(self, fn, abort):
        if os.name != 'nt': raise WhatsAppError('Native WhatsApp requires Windows.')
        import pythoncom
        pythoncom.CoInitialize()
        try:
            self._check(abort)
            return fn(abort)
        except WhatsAppError: raise
        except Exception as e: raise WhatsAppError('Windows WhatsApp automation failed: '+str(e)[:300]) from e
        finally: pythoncom.CoUninitialize()

    def _check(self, abort):
        if abort.is_set(): raise WhatsAppError('Cancelled.')

    def _wait(self, fn, abort, seconds=15):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            self._check(abort)
            value=fn()
            if value: return value
            abort.wait(.25)
        return None

    def _windows(self):
        import psutil
        from pywinauto import Desktop
        found=[]
        for w in Desktop(backend='uia').windows():
            try:
                proc=psutil.Process(w.element_info.process_id)
                if proc.name().casefold() in ('whatsapp.exe','whatsapp.root.exe') and 'whatsapp' in w.window_text().casefold() and w.is_visible(): found.append(w)
            except Exception: continue
        return found

    def _window(self, abort, launch=False):
        self._check(abort)
        windows=self._windows()
        if not windows and launch:
            self._check(abort)
            from ..platform_win import win
            apps=[target for name,target in win.start_apps() if identity(name)=='whatsapp']
            if len(apps)==1: win.launch(apps[0])
            else:
                try: os.startfile('whatsapp:')
                except OSError: raise WhatsAppError('Installed WhatsApp could not be launched. Open the desktop app manually.')
            windows=self._wait(self._windows,abort,20) or []
        if len(windows)!=1: raise WhatsAppError('Could not identify one installed WhatsApp window. Open it manually. Browser fallback was not used.')
        return windows[0]

    @staticmethod
    def _name(c): return str(c.element_info.name or '').strip()

    @staticmethod
    def _controls(w, types):
        result=[]
        for c in w.descendants():
            try:
                if c.element_info.control_type in types and c.is_visible() and c.is_enabled(): result.append(c)
            except Exception: continue
        return result

    def _edits(self,w, labels):
        return [c for c in self._controls(w,{'Edit'}) if identity(self._name(c)) in labels]

    def _composer(self,w):
        items=self._edits(w,{'type a message','message','type message','enter a message','message input','write a message'})
        return items[0] if len(items)==1 else None

    def _header_control(self, w, name):
        """Find the chat header control matching the given name near the top of the message pane."""
        composer = self._composer(w)
        if not composer:
            return None
        r = w.rectangle()
        cr = composer.rectangle()
        for c in self._controls(w, {'Text', 'Header', 'Button', 'Group', 'Hyperlink'}):
            b = c.rectangle()
            if identity(self._name(c)) == identity(name) and b.left >= cr.left - 90 and b.top >= r.top and b.bottom <= r.top + max(130, int(r.height() * .20)):
                return c
        return None

    def _verified(self, abort):
        """Check if the currently open window shows a verified chat header with composer."""
        w = self._window(abort, launch=False)
        return self._verified_window(w)

    def _verified_window(self, w):
        composer = self._composer(w)
        if not composer:
            return False
        r = w.rectangle()
        cr = composer.rectangle()
        for c in self._controls(w, {'Text', 'Header', 'Button', 'Group', 'Hyperlink'}):
            b = c.rectangle()
            if b.left >= cr.left - 90 and b.top >= r.top and b.bottom <= r.top + max(130, int(r.height() * .20)):
                return True
        return False

    @staticmethod
    def _value(edit):
        try: return str(edit.get_value() or '')
        except Exception: raise WhatsAppError('This version of WhatsApp does not expose a readable message field. No automatic typing performed.')

    def _set(self,edit,text):
        # UIA value operation instead of keyboard/clipboard, so no Enter/send is generated.
        try: edit.set_edit_text(text)
        except Exception as e: raise WhatsAppError('WhatsApp did not expose a writable accessibility field. No keyboard fallback was attempted.') from e
        if self._value(edit)!=text: raise WhatsAppError('Could not verify text in WhatsApp. Check the visible draft manually.')

    def _verified(self, abort):
        """Check if the currently open window shows a verified chat header with composer."""
        w = self._window(abort, launch=False)
        return self._verified_window(w)

    def _verified_window(self, w):
        composer = self._composer(w)
        if not composer:
            return False
        r = w.rectangle()
        cr = composer.rectangle()
        for c in self._controls(w, {'Text', 'Header', 'Button', 'Group', 'Hyperlink'}):
            b = c.rectangle()
            if b.left >= cr.left - 90 and b.top >= r.top and b.bottom <= r.top + max(130, int(r.height() * .20)):
                return True
        return False

    def open_chat(self, name, phone, abort):
        w = self._window(abort, launch=True)
        try:
            w.set_focus()
        except Exception:
            pass
        query = name.strip()
        if phone and re.fullmatch(r'[+\d\s()-]+', query):
            query = '+' + phone
        if self._verified_window(w) and self._name(self._header_control(w, query)):
            return query
        def get_search():
            items=self._edits(w,{'search','search chats','search or start a new chat','search or start new chat','search or start a chat'})
            return items[0] if len(items)==1 else None
        search=self._wait(get_search,abort,12)
        if not search: raise WhatsAppAccessibilityError('WhatsApp chat search is not accessible in this app version.')
        self._set(search,query)
        def rows():
            r=search.rectangle(); result=[]
            for c in self._controls(w,{'ListItem','DataItem','Button','Text','TreeItem'}):
                b=c.rectangle()
                if identity(self._name(c))==identity(query) and b.top>=r.bottom and b.left>=r.left-40 and b.right<=r.right+50:
                    result.append(c)
            # Prefer actual selectable rows over repeated text within those rows.
            preferred=[c for c in result if c.element_info.control_type in ('ListItem','DataItem','TreeItem','Button')]
            return preferred or result
        hits=self._wait(rows,abort,10)
        if not hits: raise WhatsAppError('No exact accessible WhatsApp chat found for '+query+'. Use the full display name or select it manually.')
        abort.wait(.6); self._check(abort); hits=rows()
        if len(hits)!=1: raise WhatsAppError('Chat search is ambiguous. No message composed.')
        self._check(abort)
        hits[0].click_input()
        if not self._wait(lambda:self._verified(w,query),abort,10): raise WhatsAppAccessibilityError('Could not verify the selected chat header. No message composed.')
        return query

    def draft(self,name,text,abort):
        w=self._window(abort)
        if not self._verified(w,name): raise WhatsAppAccessibilityError('Selected chat could not be verified. No draft composed.')
        c=self._composer(w)
        if self._value(c).strip(): raise WhatsAppError('There is already a draft. Clear or send it manually first.')
        self._check(abort)
        self._set(c,text)
        if not self._verified(w,name): raise WhatsAppError('Chat changed while composing. Check the visible draft; nothing sent automatically.')
        return True

    def send(self,name,text,abort):
        # Deliberately leave actual send to the user's approved click unless UIA can identify and verify it.
        self.draft(name,text,abort)
        w=self._window(abort)
        if not self._verified(w,name): raise WhatsAppError('Chat changed; draft left unsent.')
        composer=self._composer(w); cr=composer.rectangle()
        buttons=[c for c in self._controls(w,{'Button'}) if identity(self._name(c)) in ('send','send message') and abs(c.rectangle().top-cr.top)<90 and c.rectangle().left>=cr.left]
        if len(buttons)!=1 or self._value(composer)!=text: raise WhatsAppError('Draft composed, but Send is not uniquely accessible. Press Send manually.')
        def visible_count():
            return sum(identity(self._name(c))==identity(text) and c.rectangle().left>=cr.left-90 and c.rectangle().bottom<cr.top for c in self._controls(w,{'Text','ListItem'}))
        before=visible_count(); self._check(abort)
        if not self._verified(w,name) or self._value(composer)!=text: raise WhatsAppError('Recipient/draft changed. Nothing sent automatically.')
        # Invoke via accessibility rather than global keyboard.
        buttons[0].invoke()
        if self._wait(lambda:self._verified(w,name) and not self._value(self._composer(w)).strip() and visible_count()>before,abort,8): return True
        raise WhatsAppError('Send was attempted but could not be verified. Check WhatsApp before retrying.')

    def assisted_draft(self,text,abort):
        from .whatsapp_assisted import native_paste
        return native_paste(text,abort)

    def messages(self,name,abort):
        raise WhatsAppError('Native chat reading is not yet supported. No browser was opened. Read the visible conversation manually.')
