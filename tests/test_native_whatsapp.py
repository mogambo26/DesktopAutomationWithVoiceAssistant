import threading
from types import SimpleNamespace
from unittest.mock import patch
from sutradhar.nlu import parser
from sutradhar.skills import messaging
from sutradhar.core.whatsapp_web import WhatsAppError

def test_compose_intents():
    assert parser.parse('compose msg on whatsapp').intent == 'whatsapp.draft_prompt'
    c = parser.parse('compose a message to Rahul on WhatsApp saying Hello!')
    assert c.intent == 'whatsapp.draft' and c.slots == {'contact':'Rahul','text':'Hello!'}
    assert parser.parse('compose message to Rahul on WhatsApp').intent == 'whatsapp.draft_to'

def test_default_native_dispatch(monkeypatch):
    from sutradhar.core.whatsapp_desktop import WhatsAppDesktop
    monkeypatch.delenv('SUTRADHAR_WHATSAPP_BACKEND', raising=False)
    ctx = SimpleNamespace(engine=SimpleNamespace(context={}))
    assert isinstance(messaging._browser(ctx), WhatsAppDesktop)

def test_draft_never_sends():
    calls=[]
    class Backend:
        def call(self,fn,abort): return fn(abort)
        def draft(self,name,text,abort): calls.append((name,text)); return True
        def send(self,*args): raise AssertionError('draft sent')
    ctx=SimpleNamespace(abort=threading.Event())
    with patch.object(messaging,'_open_verified',return_value=(Backend(),'Rahul')):
        r=messaging.whatsapp_draft(ctx,'Rahul','Hello!')
    assert r.ok and calls==[('Rahul','Hello!')]

def test_native_draft_fails_on_wrong_chat():
    from sutradhar.core.whatsapp_desktop import WhatsAppDesktop
    b=WhatsAppDesktop()
    with patch.object(b,'_window',return_value=object()), patch.object(b,'_verified',return_value=False):
        try: b.draft('Rahul','Hello',threading.Event())
        except WhatsAppError: pass
        else: raise AssertionError('unverified chat accepted')

def test_native_draft_success_does_not_send_or_overwrite():
    from sutradhar.core.whatsapp_desktop import WhatsAppDesktop
    class Edit:
        value=''
        def get_value(self): return self.value
        def set_edit_text(self,text): self.value=text
    b=WhatsAppDesktop(); edit=Edit()
    with patch.object(b,'_window',return_value=object()), patch.object(b,'_verified',return_value=True), patch.object(b,'_composer',return_value=edit):
        assert b.draft('Rahul','Hello',threading.Event()) and edit.value=='Hello'
        import pytest
        with pytest.raises(WhatsAppError,match='already a draft'):
            b.draft('Rahul','Overwrite',threading.Event())
        assert edit.value=='Hello'

def test_compose_followup_engine(tmp_path,monkeypatch):
    from sutradhar.core.engine import Engine
    from sutradhar.core.store import Store
    e=Engine(Store(tmp_path),load_plugins=False)
    calls=[]
    class Backend:
        def call(self,fn,abort): return fn(abort)
        def draft(self,name,text,abort): calls.append((name,text)); return True
        def send(self,*args): raise AssertionError('draft sent')
    monkeypatch.setattr(messaging,'_open_verified',lambda ctx,contact:(Backend(),contact))
    e.handle_text('compose msg on whatsapp')
    assert e.question and e.question.kind=='contact'
    e.answer('Rahul'); assert e.question and e.question.kind=='message'
    result=e.answer('Meet at 7:30!')
    assert result['ok'] and calls==[('Rahul','Meet at 7:30!')]
