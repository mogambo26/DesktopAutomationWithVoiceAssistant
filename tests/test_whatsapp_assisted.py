import threading
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from sutradhar.core.whatsapp_web import WhatsAppError
from sutradhar.core.whatsapp_desktop import WhatsAppDesktop
from sutradhar.skills import messaging


def test_native_search_failure_can_offer_assisted_draft():
    from sutradhar.core.whatsapp_desktop import WhatsAppAccessibilityError
    b=WhatsAppDesktop(); calls=[]
    ctx=SimpleNamespace(abort=threading.Event(),engine=SimpleNamespace(context={'wa_browser':b}))
    def ask(prompt,choices,handler,kind):
        calls.append((prompt, choices))
        return handler('paste')
    ctx.ask=ask
    with patch.object(messaging,'_open_verified',side_effect=WhatsAppAccessibilityError('No search')), patch.object(b,'call',side_effect=lambda fn,abort:fn(abort)), patch.object(b,'assisted_draft',return_value=True) as paste:
        result=messaging.whatsapp_draft(ctx,'Rahul','Hello')
    assert result.ok and 'not sent' in result.text.lower()
    assert 'Rahul' in calls[0][0] and 'Hello' in calls[0][0]
    paste.assert_called_once_with('Hello',ctx.abort)


def test_uncertain_write_does_not_offer_fallback():
    b=WhatsAppDesktop()
    ctx=SimpleNamespace(abort=threading.Event(),engine=SimpleNamespace(context={'wa_browser':b}))
    with patch.object(messaging,'_open_verified',side_effect=WhatsAppError('Could not verify text')):
        assert not messaging.whatsapp_draft(ctx,'Rahul','Hello').ok


def test_hotkey_guard_never_pastes_in_other_app():
    from sutradhar.core.whatsapp_assisted import wait_and_paste
    calls=[]
    with pytest.raises(WhatsAppError):
        wait_and_paste('Hello',threading.Event(),hotkey=lambda:True,foreground=lambda:False,paste=lambda text:calls.append(text),timeout=.01)
    assert calls==[]


def test_hotkey_guard_pastes_only_after_release_and_trigger():
    from sutradhar.core.whatsapp_assisted import wait_and_paste
    keys=iter([False,True,False]); calls=[]
    wait_and_paste('Hello',threading.Event(),hotkey=lambda:next(keys,False),foreground=lambda:True,paste=lambda text:calls.append(text),timeout=.5)
    assert calls==['Hello']


def test_cancel_does_not_paste():
    from sutradhar.core.whatsapp_assisted import wait_and_paste
    abort=threading.Event(); abort.set(); calls=[]
    with pytest.raises(WhatsAppError):
        wait_and_paste('Hello',abort,hotkey=lambda:True,foreground=lambda:True,paste=lambda t:calls.append(t),timeout=.1)
    assert calls==[]
