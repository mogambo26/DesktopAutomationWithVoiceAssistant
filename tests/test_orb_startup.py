"""Startup and tray recovery regressions without live automation."""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication

from sutradhar.app import Hotkeys, SutradharApp
from sutradhar.core.store import Store
from sutradhar.platform_win import win


def test_startup_and_tray_recover_an_offscreen_orb(tmp_path, monkeypatch):
    monkeypatch.setenv('SUTRADHAR_HOME', str(tmp_path))
    monkeypatch.setenv('SUTRADHAR_CLASSIC', '1')
    settings = Store().settings
    settings['show_orb_on_start'] = False  # stale value from the previous build
    settings['orb_pos'] = [-100000, 100000]
    for name in ('_warm_up', '_refresh_net', '_track_foreground'):
        monkeypatch.setattr(SutradharApp, name, lambda self: None)
    monkeypatch.setattr(Hotkeys, 'start', lambda self: None)
    monkeypatch.setattr(win, 'autostart', lambda *args, **kwargs: True)
    app = QApplication.instance() or QApplication([])
    ui = SutradharApp(app)
    screen = app.screenAt(QCursor.pos()) or app.primaryScreen()
    bounds = screen.availableGeometry()
    try:
        assert ui.orb.isVisible()
        assert bounds.contains(ui.orb.frameGeometry())
        assert not ui.hud.isVisible() and not ui.dash.isVisible()
        actions = {item.text(): item for item in ui.tray.contextMenu().actions()}
        ui.orb.hide()
        actions['Show assistant'].trigger()
        assert ui.orb.isVisible() and bounds.contains(ui.orb.frameGeometry())
        ui.orb.move(-100000, -100000)
        actions['Reset assistant position'].trigger()
        assert bounds.contains(ui.orb.frameGeometry())
        assert ui.engine.settings['orb_pos'] == [ui.orb.x(), ui.orb.y()]
        assert not ui.hud.isVisible()
    finally:
        ui.orb.close()
        ui.tray.hide()
        ui.quit()
        ui.pool.shutdown(wait=True)
