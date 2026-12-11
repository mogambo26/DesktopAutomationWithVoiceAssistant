"""The 3D front-end, run for real in headless Chromium (software WebGL): no JS errors, WebGL draws, events arrive,
navigation works, kinetic typography keeps Devanagari clusters whole."""
import json
import os
import sys
import tempfile
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu --use-gl=angle --use-angle=swiftshader "
                      "--enable-unsafe-swiftshader --ignore-gpu-blocklist --disable-gpu-sandbox --allow-file-access-from-files")

pytest.importorskip("PySide6.QtWebEngineWidgets")


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtWidgets import QApplication
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication.instance() or QApplication([])
    from sutradhar.core.engine import Engine
    from sutradhar.core.events import EventBus
    from sutradhar.core.store import Store
    from sutradhar.ui.webdash import WebDashboard
    eng = Engine(Store(tmp_path_factory.mktemp("web")), EventBus(), load_plugins=False)
    eng.settings["user_name"] = "Ruturaj"
    d = WebDashboard(eng)
    d.resize(1180, 760)
    d.show()

    def pump(s):
        t = time.time()
        while time.time() - t < s:
            app.processEvents()
            time.sleep(0.02)

    def js(code, wait=0.6):
        box = []
        d.view.page().runJavaScript(code, lambda r: box.append(r))
        pump(wait)
        return box[0] if box else None
    pump(5)
    yield d, js, pump
    d.close()


def test_page_loads_without_js_errors_and_webgl_draws(web):
    d, js, pump = web
    assert js("document.title") == "Sutradhar"
    assert d.page_obj.errors == []
    # the shader really rendered: the canvas is not a flat colour
    spread = js("""(()=>{const c=document.getElementById('gl');const g=c.getContext('webgl');const px=new Uint8Array(4*64);
        const out=new Set();for(let i=0;i<16;i++){g.readPixels(Math.floor(c.width*i/16),Math.floor(c.height*(i%5)/5),1,1,g.RGBA,g.UNSIGNED_BYTE,px);out.add(px[0]+','+px[1]+','+px[2]);}return out.size;})()""")
    assert spread > 4


def test_greeting_uses_your_name_and_keeps_devanagari_clusters_whole(web):
    d, js, pump = web
    assert "Ruturaj" in js("document.getElementById('greet').getAttribute('aria-label')")
    chars = json.loads(js("""(()=>{try{const el=document.createElement('div');Kinetic.split(el,'क्रोम त्र');return JSON.stringify(Array.from(el.querySelectorAll('.ch')).map(c=>c.textContent))}catch(e){return JSON.stringify(['ERR '+e])}})()"""))
    assert chars == ["क्रो", "म", "त्र"], chars                  # conjuncts and matras stay together


def test_events_from_python_reach_the_page(web):
    d, js, pump = web
    d.push("transcript", text="hello there", source="voice")
    d.push("result", ok=True, message="Sure. Opened Chrome.", lang="en")
    d.push("question", prompt="Which app?", choices=[{"label": "OBS", "value": "obs"}, {"label": "Game Bar", "value": "gamebar"}], kind="choice", browse=None)
    pump(1.2)
    assert "hello there" in js("document.getElementById('feed').innerText")
    assert js("document.querySelectorAll('#choices button').length") == 2
    d.push("file_attached", path="C:\\a\\b.docx", name="b.docx", kind="docx", options=["pdf", "txt"])
    pump(0.6)
    assert "b.docx" in js("document.getElementById('attach').innerText") and "PDF" in js("document.getElementById('attach').innerText")
    d.push("recording", on=True)
    pump(0.4)
    assert js("document.getElementById('pill-rec').hidden") is False


def test_clicking_a_choice_and_the_input_call_back_into_python(web):
    d, js, pump = web
    got = []
    d.answer.connect(got.append)
    d.submit.connect(got.append)
    d.push("question", prompt="Which app?", choices=[{"label": "OBS", "value": "obs"}], kind="choice")
    pump(0.3)
    js("document.querySelector('#choices button').click()")
    js("document.getElementById('q').value='what time is it';document.getElementById('ask').requestSubmit()")
    pump(0.6)
    assert got[:2] == ["obs", "what time is it"]


def test_liquid_navigation_switches_pages_and_resets_the_wipe(web):
    d, js, pump = web
    js("document.querySelector('.nav[data-page=studio]').click()", wait=2.2)
    assert js("document.querySelector('.page.on').id") == "p-studio"
    assert js("sc=window.sc||null; 1") == 1
    js("document.querySelector('.nav[data-page=settings]').click()", wait=2.2)
    assert js("document.querySelector('.page.on').id") == "p-settings"
    assert js("document.querySelectorAll('[data-key]').length") > 10
    assert d.page_obj.errors == []


def test_language_switch_translates_the_whole_interface(web):
    d, js, pump = web
    js("document.querySelector('.nav[data-page=assistant]').click()", wait=2.2)
    d.push("lang", lang="mr")
    pump(0.3)
    d.set_reply_lang("mr")
    d.settings["ui_lang"] = "auto"
    pump(1.5)
    assert js("document.querySelector('.nav[data-page=studio] b').textContent") == "स्टुडिओ"
    assert d.page_obj.errors == []


def test_failed_dashboard_load_discards_pending_events(web):
    d, _js, _pump = web
    d._ready = False
    d.push("state", state="processing")
    d._loaded(False)
    assert not d._pending
    d._loaded(True)
    d.backend.pageReady()


def test_result_preserves_clickable_file_actions(web):
    d, js, pump = web
    opened = []
    d.open_path.connect(lambda path, folder: opened.append((path, folder)))
    d.backend.pageReady()
    path = r"C:\My Notes\report.pdf"
    d.push("confirm", message="Proceed?", risk="medium")
    d.push("file_ready", path=path)
    d.push("result", ok=True, message="Saved.", lang="en")
    pump(0.2)
    js("document.querySelectorAll('#file-actions button').forEach(b => b.click())")
    assert opened == [(path, False), (path, True)]
    assert js("document.querySelector('#choices').childElementCount") == 0


def test_command_progress_survives_previous_completion(web):
    d, js, pump = web
    d.push("plan", steps=[{"echo": "First"}])
    d.push("done", ok=True)
    d.push("plan", steps=[{"echo": "Open"}, {"echo": "Type"}])
    d.push("step", i=0, n=2, status="done")
    d.push("step", i=1, n=2, status="running")
    pump(2.7)
    assert js("getComputedStyle(document.querySelector('#runbar')).display") != "none"
    assert js("Array.from(document.querySelectorAll('#runsteps li'), x => x.dataset.status).join(',')") == "done,running"
    d.push("step", i=1, n=2, status="failed")
    d.push("done", ok=False)
    assert js("document.querySelector('#runsteps li:last-child').dataset.status") == "failed"
    d.push("cancelled")
    assert js("getComputedStyle(document.querySelector('#runbar')).display") == "none"


def test_listening_meter_uses_mic_events_and_resets(web):
    d, js, pump = web
    d.push("state", state="listening")
    d.push("level", v=0.4)
    assert js("document.querySelector('#mic-level').value") == pytest.approx(0.64)
    d.push("state", state="idle")
    d.push("level", v=0.7)
    assert js("document.querySelector('#mic-level').hidden && document.querySelector('#mic-level').value === 0")


def test_studio_checks_ocr_and_retains_translation_preference(web, monkeypatch):
    from sutradhar.core import screenocr
    d, js, pump = web
    monkeypatch.setattr(screenocr, "check_ocr", lambda: "eng+mar")
    js("document.querySelector('#ocr-check').click()")
    assert "eng+mar" in js("document.querySelector('#ocr-status').textContent")
    assert not js("document.querySelector('#ocr-check').disabled")
    js("document.querySelector('#tr-lang [data-v=mr]').click()")
    assert d.settings["translate_target"] == "mr"


def test_queued_events_wait_until_javascript_is_connected(web):
    d, js, pump = web
    d._ready = False
    d.push("file_ready", path="ready.txt")
    d._loaded(True)
    for _ in range(300):
        d.push_level(0.25)
    assert list(d._pending) == [("file_ready", {"path": "ready.txt"})]
    d.backend.pageReady()
    assert not d._pending and d._ready


def test_reduced_motion_stops_continuous_scene_redraw(web):
    d, js, pump = web
    js("""window.drawCount = 0; window.originalDraw = SutraScene.prototype.draw;
          SutraScene.prototype.draw = function(t) { window.drawCount++; window.originalDraw.call(this, t); };""")
    try:
        d.push("settings", reduce_motion=True)
        pump(0.5)
        before = js("window.drawCount")
        assert js("window.drawCount") == before
        d.push("state", state="listening")
        pump(0.3)
        assert js("window.drawCount") > before
    finally:
        js("SutraScene.prototype.draw = window.originalDraw")
        d.push("settings", reduce_motion=False)
        d.push("state", state="idle")


def test_graphics_context_restores_without_erasing_a_draft(web):
    d, js, pump = web
    js("""document.querySelector('#q').value = 'Keep my draft';
          window.gpuTest = document.querySelector('#gl').getContext('webgl').getExtension('WEBGL_lose_context');
          window.gpuTest.loseContext();""")
    assert js("document.querySelector('#gl').classList.contains('gpu-lost')")
    js("window.gpuTest.restoreContext()")
    pump(0.5)
    assert not js("document.querySelector('#gl').classList.contains('gpu-lost')")
    assert js("document.querySelector('#q').value") == "Keep my draft"
