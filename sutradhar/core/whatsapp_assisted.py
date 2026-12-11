"""User-targeted native paste fallback. No screenshots, no autonomous send."""
import time
from .whatsapp_web import WhatsAppError


def wait_and_paste(text, abort, *, hotkey, foreground, paste, timeout=45):
    deadline = time.monotonic() + timeout
    armed = False
    triggered = False
    while time.monotonic() < deadline:
        if abort.is_set():
            raise WhatsAppError('Cancelled. Nothing pasted.')
        down = hotkey()
        if not armed:
            armed = not down
        elif not triggered:
            if down and foreground():
                triggered = True
        elif not down:
            if not foreground() or abort.is_set():
                raise WhatsAppError('WhatsApp lost focus or task cancelled. Nothing pasted.')
            paste(text)
            return True
        abort.wait(.025)
    raise WhatsAppError('Timed out waiting for the WhatsApp hotkey. Nothing pasted.')


def native_paste(text, abort):
    import ctypes
    import win32clipboard as cb
    import pyautogui
    from ..platform_win import win
    user32 = ctypes.windll.user32
    def pressed(v):
        return bool(user32.GetAsyncKeyState(v) & 0x8000)
    def hotkey():
        return pressed(0x11) and pressed(0x10) and pressed(0x78)  # Ctrl Shift F9
    def foreground():
        return (win.foreground_process() or '').casefold() in ('whatsapp.exe','whatsapp.root.exe') and 'whatsapp' in win.foreground_title().casefold()
    def paste(body):
        # Wait for modifiers to be released; never send Enter or click Send.
        until=time.monotonic()+3
        while any(pressed(k) for k in (0x11,0x10,0x12,0x78)):
            if abort.wait(.025) or time.monotonic()>=until:
                raise WhatsAppError('Release all shortcut keys and retry. Nothing pasted.')
        if not foreground() or abort.is_set():
            raise WhatsAppError('WhatsApp lost focus. Nothing pasted.')
        cb.OpenClipboard()
        try:
            cb.EmptyClipboard()
            cb.SetClipboardText(body, cb.CF_UNICODETEXT)
        finally:
            cb.CloseClipboard()
        if not foreground() or abort.is_set():
            raise WhatsAppError('WhatsApp lost focus. Text is on the clipboard, but was not pasted.')
        pyautogui.hotkey('ctrl','v')
    return wait_and_paste(text,abort,hotkey=hotkey,foreground=foreground,paste=paste)
