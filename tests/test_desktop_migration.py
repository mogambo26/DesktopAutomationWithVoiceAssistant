import json
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from sutradhar.core import llm
from sutradhar.core.engine import Engine
from sutradhar.core.events import EventBus
from sutradhar.core.memory import MemoryManager
from sutradhar.core.scheduler import Scheduler
from sutradhar.core.store import Store
from sutradhar.voice.service import wake_command


def test_reminder_migration_and_catchup(tmp_path):
    store = Store(tmp_path)
    store.timers.add({'id':'legacy', 'end':100, 'label':'old'})
    bus = EventBus()
    notices = []
    bus.on('timer_fired', lambda label: notices.append(label))
    now = [101]
    scheduler = Scheduler(store, bus, clock=lambda: now[0])
    assert scheduler.deliver_due() == 1
    scheduler.add(60, 'recurring', repeat_seconds=60)
    scheduler.close()
    now[0] = 305
    scheduler = Scheduler(store, bus, clock=lambda: now[0])
    assert scheduler.deliver_due() == 1
    assert scheduler.pending()[0]['end'] == 341
    assert notices == ['old', 'recurring']
    assert scheduler.deliver_due() == 0
    scheduler.close()


def test_memory_import_is_non_destructive_and_one_time(tmp_path):
    old = tmp_path/'memory.json'
    source = json.dumps({'facts':{'city':'Pune'}})
    old.write_text(source, encoding='utf8')
    memory = MemoryManager(tmp_path)
    assert memory.data['facts']['city'] == 'Pune'
    memory.clear()
    assert MemoryManager(tmp_path).data['facts'] == {}
    assert old.read_text(encoding='utf8') == source


def test_desktop_cloud_chat_excludes_memory_and_history(tmp_path, monkeypatch):
    e = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    e.settings['cloud_ai'] = True
    e.settings['user_name'] = 'secret-name'
    e.conv.history = [('User','secret-history')]
    monkeypatch.delenv('PYTEST_CURRENT_TEST', raising=False)
    monkeypatch.setattr(e,'is_online',lambda: True)
    monkeypatch.setattr(llm,'available',lambda _:False)
    calls = []
    monkeypatch.setattr(llm,'smart_generate',lambda *a, **k:calls.append((a,k)) or 'Answer')
    assert e.conv.chat('What is Pune?', 'en') == 'Answer'
    assert calls[0][1]['online'] is True
    assert 'secret' not in repr(calls)


def test_api_cannot_confirm_local_command(tmp_path):
    e = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    result = e.handle_text('shutdown')
    assert result.get('pending')
    assert not e.handle_text('yes', 'api')['ok']
    assert e.pending is not None
    e.abort()


def test_mail_draft_needs_local_choice(tmp_path, monkeypatch):
    from sutradhar.skills import mail
    e = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    e.settings['force_offline'] = True
    opened = []
    monkeypatch.setattr(mail.webbrowser, 'open', lambda uri: opened.append(uri) or True)
    assert e.handle_text('compose a mail to alex@example.test about Lunch')['ok']
    assert e.handle_text('Would Tuesday work?')['ok']
    assert not opened
    assert not e.handle_text('Open draft in mail app', 'api')['ok']
    assert not opened
    assert e.answer('draft')['ok']
    assert opened == ['mailto:alex@example.test?subject=Lunch&body=Would%20Tuesday%20work%3F']


def test_wake_default_matches_new_phrase(tmp_path):
    words = Store(tmp_path).settings['wake_words']
    assert wake_command('Hey Sutradhar, Open Calculator!', words) == 'Open Calculator!'
    assert wake_command('हे सूत्रधार', words) == ''
    assert wake_command('Hey Jarvis', words) is None


def test_local_embedding_only(tmp_path):
    import numpy as np
    from sutradhar.voice.identity import SpeakerIdentity
    path = tmp_path/'speaker.npy'
    encoder = lambda audio: np.eye(8, dtype=np.float32)[0 if audio.mean() > 0 else 1]
    identity = SpeakerIdentity(path, encoder)
    voice = np.ones(20000, dtype=np.int16)
    assert not identity.accepts(voice)
    identity.enroll([voice, voice, voice])
    assert path.stat().st_size < 1024
    assert identity.accepts(voice)
    assert not identity.accepts(-voice)
    identity.delete()
    assert not identity.accepts(voice)


def test_hud_does_not_resize_on_command_content(tmp_path):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from sutradhar.ui.hud import HudPanel
    app = QApplication.instance() or QApplication([])
    hud = HudPanel(Store(tmp_path).settings)
    hud.show()
    app.processEvents()
    size = hud.size()
    hud.on_plan([{'echo':'Test step'}]*7)
    hud.on_result(True, 'Long test response ' * 80, 'en')
    QTest.qWait(120)
    assert hud.size() == size
    hud.close()


def test_popup_reflows_shortcuts_and_restores_size(tmp_path):
    from PySide6.QtWidgets import QApplication, QSizeGrip
    from sutradhar.ui.hud import HudPanel
    app = QApplication.instance() or QApplication([])
    panel = HudPanel(Store(tmp_path).settings)
    panel.show()
    assert panel.findChild(QSizeGrip).isVisible()
    assert panel.shortcut_drawer.isHidden()
    panel.shortcut_toggle.click()
    panel.resize(640, 460)
    app.processEvents()
    assert panel.drawer_columns == 4
    panel.resize(360, 320)
    app.processEvents()
    assert panel.drawer_columns < 4
    assert panel.shortcut_drawer.isVisible() and panel.input.isVisible()
    panel.hide()
    restored = HudPanel(Store(tmp_path).settings)
    assert restored.size() == panel.size() and restored.shortcut_toggle.isChecked()
    restored.shortcut_toggle.click()
    assert restored.shortcut_drawer.isHidden()
