/* Sutradhar dashboard — bridge to Python (QWebChannel), WebGL scene driver, liquid page transitions, scroll-driven motion. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const S = { lang: 'en', page: 'assistant', state: 'idle', online: true, learn: false, settings: {}, commands: {}, level: 0, target: { level: 0 }, fileName: '', exitArmed: 0, orbHidden: false, recording: false };
  let backend = null, scene = null, runHideTimer;
  let requestSceneFrame = () => {};
  const systemMotion = matchMedia('(prefers-reduced-motion: reduce)');
  function syncMotion() {
    const reduced = !!S.settings.reduce_motion || systemMotion.matches;
    document.body.classList.toggle('reduce', reduced);
    Kinetic.setReduced(reduced);
    requestSceneFrame();
  }
  systemMotion.addEventListener('change', syncMotion);
  const tx = k => (T[S.lang] && T[S.lang][k] !== undefined) ? T[S.lang][k] : (T.en[k] !== undefined ? T.en[k] : k);
  const call = (m, ...a) => { try { backend && backend[m](...a); } catch (e) { console.warn(m, e); } };
  const toast = (t) => { const el = $('#toast'); el.textContent = t; el.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove('show'), 3200); };

  /* ------------------------------------------------------------------ bridge */
  function connect() {
    if (typeof QWebChannel !== 'undefined' && window.qt && qt.webChannelTransport) {
      new QWebChannel(qt.webChannelTransport, ch => {
        backend = ch.objects.backend;
        backend.event.connect((name, json) => { try { onEvent(name, JSON.parse(json)); } catch (e) { console.error(e); } });
        backend.snapshot(js => {
          init(JSON.parse(js));
          backend.pageReady();
        });
      });
    } else {                                                 // opened in a plain browser: demo mode for design work
      backend = { submit: t => { addMsg('user', t); setTimeout(() => onEvent('result', { ok: true, message: 'Demo mode — open me from Sutradhar to run commands.', lang: S.lang }), 500); }, answer() { }, action() { }, setting() { }, call() { }, snapshot(cb) { cb('{}'); } };
      init({ settings: { ui_lang: 'auto' }, commands: {}, insights: { by_hour: [0, 0, 0, 0, 0, 0, 0, 1, 2, 6, 4, 3, 2, 1, 2, 3, 4, 2, 1, 3, 5, 4, 1, 0], top: [['app.open|chrome', 8], ['app.open|vscode', 6]], phrases: {} }, online: true });
    }
  }

  function init(snap) {
    Object.assign(S.settings, snap.settings || {});
    S.commands = snap.commands || {};
    S.online = snap.online !== false;
    S.learn = !!(snap.settings && snap.settings.learn_enabled);
    if (snap.lang) S.lang = snap.lang;
    const ul = (snap.settings || {}).ui_lang; if (ul && ul !== 'auto') S.lang = ul;
    syncMotion();
    startScene(); applyLang(true); bindUI(); bindSettings(); renderInsights(snap.insights); renderSkills(); updatePills();
    (snap.history || []).slice(-3).forEach(e => { if (e.raw) addMsg('user', e.raw, true); });
  }

  /* ------------------------------------------------------------------ language / text */
  function applyLang(first) {
    document.documentElement.lang = S.lang;
    $$('[data-i]').forEach(el => { const k = el.dataset.i; if (el.classList.contains('kinetic') && !first && el.textContent === tx(k)) return; if (el.classList.contains('kinetic')) Kinetic.reveal(el, tx(k)); else el.textContent = tx(k); });
    $$('[data-ph]').forEach(el => el.placeholder = tx(el.dataset.ph));
    const h = new Date().getHours(), part = h < 5 ? 'night' : h < 12 ? 'morning' : h < 17 ? 'afternoon' : h < 22 ? 'evening' : 'night';
    const name = (S.settings.user_name || '').trim();
    Kinetic.reveal($('#greet'), tx(part) + (name ? ', ' + name : ''));
    $('#lead').textContent = tx('lead'); $('#eyebrow').textContent = tx('eyebrow');
    $('#chips').innerHTML = ''; tx('hint_chips').forEach(t => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = t; b.onclick = () => run(t); $('#chips').appendChild(b); });
    $('#marquee').innerHTML = ''; for (let r = 0; r < 4; r++) tx('marquee').forEach(w => { const s = document.createElement('span'); s.textContent = w + '  ·  '; $('#marquee').appendChild(s); });
    const g = $('#do-grid'); g.innerHTML = '';
    tx('do').forEach(([ic, t, d, ex, runnable]) => {
      const c = document.createElement('article'); c.className = 'glass tilt do';
      c.innerHTML = `<span class="ico">${ic}</span><h3>${t}</h3><p>${d}</p><em>“${ex}”</em>`;
      c.onclick = () => runnable ? run(ex) : (($('#q').value = ex), $('#q').focus()); g.appendChild(c);
    });
    const gg = $('#gauges'); if (!gg.children.length || first) { gg.innerHTML = ''; ['cpu', 'ram', 'disk', 'bat'].forEach((k, i) => { const e = document.createElement('div'); e.className = 'gauge'; e.id = 'g-' + k; e.innerHTML = '<div class="ring"></div><div class="val">–</div><div class="nm"></div>'; gg.appendChild(e); }); }
    ['cpu', 'ram', 'disk', 'bat'].forEach((k, i) => $('#g-' + k + ' .nm').textContent = tx('gauges')[i]);
    $('#orb-toggle b').textContent = tx(S.orbHidden ? 'show_orb' : 'hide_orb');
    setState(S.state); updatePills(); renderSkills(); bindTilt();
  }

  function updatePills() {
    const n = $('#pill-net'); n.textContent = tx(S.online ? 'online' : 'offline'); n.className = 'pill ' + (S.online ? 'on' : 'off');
    const l = $('#pill-learn'); l.textContent = tx(S.learn ? 'learn_pill_on' : 'learn_pill_off'); l.className = 'pill ' + (S.learn ? 'on' : '');
    $('#pill-rec').hidden = !S.recording;
  }

  /* ------------------------------------------------------------------ assistant feed */
  const feed = () => $('#feed');
  function addMsg(kind, text, quiet) {
    const m = document.createElement('div'); m.className = 'msg ' + kind; feed().prepend(m);
    if (kind.startsWith('ai') && !quiet && !document.body.classList.contains('reduce')) Kinetic.type(m, text); else m.textContent = text;
    while (feed().children.length > 5) feed().removeChild(feed().lastChild);
    return m;
  }
  function addUnderstood(d) {
    const m = document.createElement('div'); m.className = 'msg ai und'; const rows = { en: 'EN', hi: 'हि', mr: 'मर' };
    const e = d.echoes; Object.keys(rows).forEach(l => { const r = document.createElement('div'); r.className = 'r' + (l === d.lang ? ' me' : ''); const b = document.createElement('b'); b.textContent = rows[l]; const span = document.createElement('span'); span.textContent = e.map(x => x[l]).join(' → '); r.append(b, span); m.appendChild(r); }); const c = document.createElement('div'); c.className = 'conf'; const i = document.createElement('i'); i.style.width = Math.round(d.confidence * 100) + '%'; c.appendChild(i); m.appendChild(c);
    feed().prepend(m); while (feed().children.length > 5) feed().removeChild(feed().lastChild);
  }
  function run(text) { if (!text.trim()) return; addMsg('user', text); call('submit', text); if (S.page !== 'assistant') navigate('assistant'); }
  function setChoices(items, browse, kind) {
    const c = $('#choices'); c.replaceChildren(); c.dataset.kind = kind;
    (items || []).forEach((it, i) => { const b = document.createElement('button'); b.className = 'btn' + (i === 0 && kind !== 'teach' ? ' primary' : ''); b.textContent = it.label; b.onclick = () => { c.innerHTML = ''; call('answer', it.value); }; c.appendChild(b); });
    if (browse) { const b = document.createElement('button'); b.className = 'btn'; b.textContent = tx('browse'); b.onclick = () => call('answer', '__browse__'); c.appendChild(b); }
  }
  function setState(st) {
    S.state = st;
    const col = { idle: [0, .9, 1], listening: [.22, 1, .6], processing: [1, .72, .2], executing: [.62, .45, 1], speaking: [.25, .7, 1], error: [1, .3, .4] }[st] || [0, .9, 1];
    if (scene) scene.target = col;
    requestSceneFrame();
    const b = $('#statebadge'); b.textContent = tx('st_' + st); b.style.color = `rgb(${col.map(v => Math.round(v * 255)).join(',')})`;
    $('#mic-level').hidden = st !== 'listening';
    if (st !== 'listening') $('#mic-level').value = 0;
    $('#mic').classList.toggle('listening', st === 'listening');
  }

  /* ------------------------------------------------------------------ events from Python */
  function markStep(row, status) {
    if (!row) return;
    row.dataset.status = status;
    row.lastElementChild.textContent = tx('step_' + status);
  }
  function startRun(steps) {
    clearTimeout(runHideTimer);
    const list = $('#runsteps');
    list.replaceChildren();
    for (const step of steps) {
      const row = document.createElement('li');
      const label = document.createElement('span');
      label.textContent = step.echo;
      row.append(label, document.createElement('small'));
      markStep(row, 'waiting');
      list.appendChild(row);
    }
    $('#runfill').style.width = '0%';
    $('#runstop').hidden = false;
    $('#runbar').hidden = false;
  }
  function onEvent(name, d) {
    switch (name) {
      case 'state': setState(d.state); break;
      case 'transcript': if (d.source === 'voice') addMsg('user', d.text); break;
      case 'contract': addUnderstood(d); break;
      case 'confirm': addMsg('ai', d.message); setChoices([{ label: tx('yes'), value: '__yes__' }, { label: tx('no'), value: '__no__' }], false, 'confirm'); break;
      case 'question': addMsg('ai', d.prompt); setChoices(d.choices, d.browse, d.kind); break;
      case 'result': if (d.message) { addMsg('ai' + (d.ok ? '' : ' bad'), d.message); if (!d.lang || d.lang === S.lang) { } else if ((S.settings.ui_lang || 'auto') === 'auto') { S.lang = d.lang; applyLang(); } } if ($('#choices').dataset.kind === 'confirm') $('#choices').replaceChildren(); break;
      case 'cancelled':
        $('#choices').replaceChildren();
        clearTimeout(runHideTimer);
        $('#runbar').hidden = true;
        break;
      case 'plan': startRun(d.steps); break;
      case 'step':
        markStep($('#runsteps').children[d.i], d.status);
        $('#runfill').style.width = (100 * (d.i + (d.status === 'done' ? 1 : 0)) / d.n) + '%';
        break;
      case 'done':
        $$('#runsteps [data-status="waiting"]').forEach(row => markStep(row, 'skipped'));
        $('#runstop').hidden = true;
        clearTimeout(runHideTimer);
        runHideTimer = setTimeout(() => { $('#runbar').hidden = true; }, d.ok ? 2500 : 6500);
        break;
      case 'countdown': if (d.remaining > 0 && d.total > 0) $('#runfill').style.width = Math.round((1 - d.remaining / d.total) * 100) + '%'; break;
      case 'level':
        S.target.level = Math.max(0, Math.min(1, d.v * 1.6));
        if (S.state === 'listening') $('#mic-level').value = S.target.level;
        break;
      case 'recording': S.recording = !!(d.on ?? d.active); updatePills(); break;
      case 'streaming': $('#pill-stream').hidden = !d.active; $('#stream-state').textContent = d.active ? 'OBS reports LIVE' : 'OBS reports offline'; break;
      case 'ocr_check':
        $('#ocr-check').disabled = false;
        $('#ocr-status').hidden = false;
        $('#ocr-status').textContent = tx(d.ok ? 'tr_read' : 'tr_fix') + ' ' + d.detail;
        break;
      case 'translation': { const area = $('#translation-reading'); area.replaceChildren(); (d.boxes || []).forEach(b => { const p = document.createElement('p'); p.textContent = b.text; area.appendChild(p); }); break; }
      case 'translation_clear': $('#translation-reading').textContent = 'Translation stopped.'; break;
      case 'teaching': $('#pill-teach').hidden = !d.active; $('#pill-teach').textContent = tx('teach_pill'); break;
      case 'file_attached': renderAttach(d); break;
      case 'file_ready': toast('📄 ' + d.path.split(/[\\/]/).pop()); if (d.thumb) { const m = addMsg('ai', '', true); m.innerHTML = `<img src="${d.thumb}" style="max-width:100%;border-radius:12px;display:block">`; } showFileReady(d.path); break;
      case 'system': S.online = d.online; S.learn = d.learn; updatePills(); setGauge('cpu', d.cpu); setGauge('ram', d.ram); setGauge('disk', d.disk); setGauge('bat', d.bat, d.bat < 0 ? 'AC' : null); break;
      case 'lang': if ((S.settings.ui_lang || 'auto') === 'auto' && d.lang !== S.lang) { S.lang = d.lang; applyLang(); } break;
      case 'page': navigate(d.page === 'home' ? 'assistant' : (d.page === 'commands' ? 'skills' : d.page === 'studio' ? 'studio' : d.page)); break;
      case 'insights': renderInsights(d.insights); break;
      case 'workspace': S.settings.workspace = d.path; $('#ws-label').textContent = '📁 ' + d.path; break;
      case 'history': break;
      case 'settings': Object.assign(S.settings, d); if ('wake_enabled' in d) { const el = $('[data-key="wake_enabled"]'); if (el) el.checked = !!d.wake_enabled; } syncMotion(); break;
      case 'wake_status': { const el = $('#wake-status'); if (el) el.textContent = ({off:'Off', starting:'Loading offline model…', armed:'Ready — say Hey Sutradhar, then wait for Listening', paused:'Paused during activity', error:'Check offline voice setup'})[d.status] || d.status; break; }
    }
  }
  function setGauge(k, v, text) { const e = $('#g-' + k); if (!e) return; const val = Math.max(0, v); e.style.setProperty('--p', val); $('.ring', e).style.setProperty('--p', val); $('.ring', e).style.background = `conic-gradient(${val > 85 ? '#ff5c7a' : 'var(--acc)'} ${val}%, rgba(255,255,255,.1) 0)`; $('.val', e).textContent = text || Math.round(val) + '%'; }
  function renderAttach(d) {
    const a = $('#attach'); a.innerHTML = ''; if (!d.path) { a.hidden = true; return; }
    a.hidden = false; const l = document.createElement('span'); l.textContent = '📎 ' + d.name; a.appendChild(l);
    (d.options || []).slice(0, 4).forEach(f => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = '→ ' + f.toUpperCase(); b.onclick = () => run('convert this to ' + f); a.appendChild(b); });
    const x = document.createElement('button'); x.className = 'chip'; x.textContent = '✕'; x.onclick = () => run('clear the file'); a.appendChild(x);
    $('#file-name').textContent = d.name; renderFmtChips(d.options || []);
  }
  function renderFmtChips(opts) { const c = $('#fmt-chips'); c.innerHTML = ''; (opts.length ? opts : ['pdf', 'png', 'jpg', 'txt']).forEach(f => { const b = document.createElement('button'); b.textContent = f.toUpperCase(); b.onclick = () => run('convert this to ' + f); c.appendChild(b); }); }
  function showFileReady(path) {
    const a = $('#file-actions'); a.replaceChildren(); const open = document.createElement('button'); open.className = 'btn'; open.textContent = tx('open'); open.onclick = () => call('call', 'open_path', JSON.stringify({ path, folder: false }));
    const fo = document.createElement('button'); fo.className = 'btn'; fo.textContent = tx('folder'); fo.onclick = () => call('call', 'open_path', JSON.stringify({ path, folder: true })); a.appendChild(open); a.appendChild(fo);
  }

  /* ------------------------------------------------------------------ navigation with a liquid wipe */
  let navBusy = false;
  const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  function tween(ms, fn, done) { const t0 = performance.now(); (function f(now) { const p = Math.min(1, (now - t0) / ms); fn(p); p < 1 ? requestAnimationFrame(f) : done && done(); })(t0); }
  function navigate(page, origin) {
    if (page === S.page || navBusy) return;
    const from = $('#p-' + S.page), to = $('#p-' + page); if (!to) return;
    navBusy = true;
    const r = (origin || $('.nav[data-page="' + page + '"]')).getBoundingClientRect();
    if (scene) scene.s.wipeC = [(r.left + r.width / 2) / innerWidth, 1 - (r.top + r.height / 2) / innerHeight];
    $$('.nav[data-page]').forEach(n => n.classList.toggle('on', n.dataset.page === page));
    const quick = document.body.classList.contains('reduce') || !scene;
    from.classList.add('leaving');
    tween(quick ? 1 : 480, p => { if (scene) scene.s.wipe = ease(p); }, () => {
      from.classList.remove('leaving', 'on'); to.classList.add('on', 'entering'); S.page = page; $('#stage').scrollTop = 0;
      $$('.kinetic', to).forEach(k => { if (k.dataset.i) Kinetic.reveal(k, tx(k.dataset.i)); }); bindTilt();
      if (page === 'insights') call('snapshot', js => renderInsights(JSON.parse(js).insights));
      tween(quick ? 1 : 560, p => { if (scene) scene.s.wipe = 1 - ease(p); }, () => { to.classList.remove('entering'); navBusy = false; if (scene) scene.s.wipe = 0; requestSceneFrame(); });
    });
  }

  /* ------------------------------------------------------------------ scene driver (scroll-driven 3D core) */
  function startScene() {
    if (scene) return;
    try { scene = new SutraScene($('#gl')); } catch (e) { console.warn('WebGL off:', e); document.body.style.background = 'radial-gradient(circle at 70% 40%,#10315a,#04070f 70%)'; return; }
    scene.target = [0, .9, 1]; scene.s.tint = [0, .9, 1];
    const canvas = $('#gl');
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); canvas.classList.add('gpu-lost'); });
    canvas.addEventListener('webglcontextrestored', () => {
      try {
        const restored = new SutraScene(canvas);
        restored.s = scene.s;
        restored.target = scene.target;
        scene = restored;
        canvas.classList.remove('gpu-lost');
        requestSceneFrame();
      } catch (error) { console.warn('WebGL restore:', error); }
    });
    addEventListener('resize', () => { scene.resize(); requestSceneFrame(); });
    addEventListener('pointermove', e => { scene.mouseT = [e.clientX / innerWidth, 1 - e.clientY / innerHeight]; });
    const stage = $('#stage'); let lastScroll = 0, smooth = 0, t0 = performance.now(), frameId = null;
    const lerp = (a, b, t) => a + (b - a) * t;
    requestSceneFrame = () => {
      if (frameId === null && !document.hidden) frameId = requestAnimationFrame(loop);
    };
    stage.addEventListener('scroll', requestSceneFrame, {passive: true});
    new ResizeObserver(requestSceneFrame).observe($('#core-anchor'));
    document.addEventListener('visibilitychange', requestSceneFrame);
    function loop(now) {
      frameId = null;
      if (document.hidden || canvas.classList.contains('gpu-lost') || scene.gl.isContextLost()) return;
      const reduce = document.body.classList.contains('reduce');
      scene.static = reduce;
      if (!reduce) requestSceneFrame();
      const s = scene.s, dt = Math.min(0.05, (now - t0) / 1000); t0 = now;
      if (!reduce) s.time += dt;
      // scroll: smoothed progress + velocity (feeds kinetic type, particles, aurora)
      const sc = stage.scrollTop, vel = sc - lastScroll; lastScroll = sc; smooth = reduce ? sc : lerp(smooth, sc, .12);
      const prog = Math.min(1, smooth / (innerHeight * .8)); Kinetic.setVelocity(reduce ? 0 : vel);
      s.scroll = smooth / 1800; s.hue = smooth / 2600;
      // colour + mic level + mouse easing
      for (let i = 0; i < 3; i++) s.tint[i] = reduce ? scene.target[i] : lerp(s.tint[i], scene.target[i], .07);
      const spk = S.state === 'speaking' ? .22 + .18 * Math.sin(s.time * 9) : 0;
      S.level = lerp(S.level, Math.max(S.target.level, spk), .22); S.target.level *= .9; s.level = S.level;
      scene.mouseT && (s.mouse[0] = lerp(s.mouse[0], scene.mouseT[0], .06), s.mouse[1] = lerp(s.mouse[1], scene.mouseT[1], .06));
      // where the core lives: inside the hero (shrinking as you scroll), or a small companion on other pages
      let tc, ts;
      if (S.page === 'assistant') {
        const a = $('#core-anchor').getBoundingClientRect(), f = a.height / innerHeight;
        tc = [(a.left + a.width / 2) / innerWidth, 1 - (a.top + a.height / 2) / innerHeight + prog * .16]; ts = f * .62 * (1 - prog * .55);
      } else { tc = [1 - 78 / innerWidth, 1 - 118 / innerHeight]; ts = (80 / innerHeight) * .62; }
      const follow = reduce ? 1 : .09;
      s.core[0] = lerp(s.core[0], tc[0], follow);
      s.core[1] = lerp(s.core[1], tc[1], follow);
      s.coreScale = lerp(s.coreScale, ts, follow);
      scene.draw(now);
      // marquee speed follows scroll velocity
      const mq = $('#marquee'); if (!reduce && mq && S.page === 'assistant') { mq._x = ((mq._x || 0) - (.6 + Math.abs(vel) * .5)) % (mq.scrollWidth / 4); mq.style.transform = `translateX(${mq._x}px)`; }
      // scroll-linked reveal for blocks
      $$('.block .tilt, .block h2').forEach(el => { const r = el.getBoundingClientRect(), p = reduce ? 1 : Math.max(0, Math.min(1, 1 - (r.top - innerHeight * .55) / (innerHeight * .45))); el.style.opacity = p; if (!el.matches(':hover')) el.style.translate = `0 ${(1 - p) * 40}px`; if (el.tagName === 'H2') el.style.letterSpacing = ((1 - p) * .35 - .01) + 'em'; });
    }
    requestSceneFrame();
  }

  /* ------------------------------------------------------------------ UI bindings */
  function bindTilt() {
    $$('.tilt').forEach(el => {
      if (el._t) return; el._t = true;
      el.addEventListener('pointermove', e => { const r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height; el.style.setProperty('--mx', x * 100 + '%'); el.style.setProperty('--my', y * 100 + '%'); el.style.transform = `perspective(900px) rotateY(${(x - .5) * 9}deg) rotateX(${(.5 - y) * 9}deg) translateZ(8px)`; });
      el.addEventListener('pointerleave', () => el.style.transform = '');
    });
  }
  function ripple(e) { const b = e.target.closest('.btn'); if (!b) return; const r = b.getBoundingClientRect(), s = Math.max(r.width, r.height) * 2, i = document.createElement('i'); i.className = 'rip'; i.style.cssText = `width:${s}px;height:${s}px;left:${e.clientX - r.left - s / 2}px;top:${e.clientY - r.top - s / 2}px`; b.appendChild(i); setTimeout(() => i.remove(), 650); }

  function bindUI() {
    if (bindUI.done) return; bindUI.done = true;
    document.addEventListener('pointerdown', ripple);
    $$('.nav[data-page]').forEach(n => n.onclick = () => navigate(n.dataset.page, n));
    $$('[data-act]').forEach(b => b.onclick = () => call('action', b.dataset.act));
    $('#bar').addEventListener('pointerdown', e => { if (e.target.closest('button,.pill')) return; call('call', 'drag_start', 'null'); const mv = () => call('call', 'drag_move', 'null'), up = () => { call('call', 'drag_end', 'null'); removeEventListener('pointermove', mv); removeEventListener('pointerup', up); }; addEventListener('pointermove', mv); addEventListener('pointerup', up); });
    $('#bar').addEventListener('dblclick', e => { if (!e.target.closest('button')) call('action', 'maximize'); });
    $('#orb-toggle').onclick = () => { S.orbHidden = !S.orbHidden; call('action', S.orbHidden ? 'hide_orb' : 'show_orb'); $('#orb-toggle b').textContent = tx(S.orbHidden ? 'show_orb' : 'hide_orb'); };
    $('#exit').onclick = () => { const now = Date.now(), b = $('#exit'); if (now - S.exitArmed < 3000) { call('action', 'exit'); return; } S.exitArmed = now; b.classList.add('confirm'); $('b', b).textContent = tx('exit_again'); setTimeout(() => { b.classList.remove('confirm'); $('b', b).textContent = tx('exit'); }, 3000); };
    $('#ask').onsubmit = e => { e.preventDefault(); const q = $('#q'); const t = q.value; q.value = ''; run(t); };
    $('#mic').onclick = () => call('action', S.state === 'listening' ? 'stop' : 'listen');
    $('#runstop').onclick = () => call('action', 'stop');
    const sessions = {'quick-screenshot':'take a screenshot','quick-explorer':'open explorer','quick-downloads':'open downloads folder','quick-documents':'open documents folder','quick-vscode':'open vscode','quick-memory':'show memory','quick-stop-translation':'stop translation','quick-stop-recording':'stop screen recording','quick-stop-stream':'stop live stream','quick-mic-test':'test my microphone','quick-voice-test':'test your voice','stream-start':'start live stream','stream-stop':'stop live stream','stream-status':'stream status'};
    Object.entries(sessions).forEach(([id, command]) => { $('#' + id).onclick = () => run(command); });
    addEventListener('keydown', e => { if (e.key === '/' && document.activeElement.tagName !== 'INPUT') { e.preventDefault(); $('#q').focus(); } });
    // choices that are really confirm buttons
    $('#choices').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; });
    const origSet = setChoices;
    // Studio
    const lang = () => ({ en: 'english', hi: 'hindi', mr: 'marathi' })[$('#tr-lang .on').dataset.v];
    $('#tr-once').onclick = () => run('translate my screen to ' + lang()); $('#tr-live').onclick = () => run('start live translation in ' + lang()); $('#tr-stop').onclick = () => run('stop translation');
    $('#rec-min').oninput = e => $('#rec-out').textContent = e.target.value || '∞';
    $('#rec-start').onclick = () => { const m = +$('#rec-min').value; run('record my screen' + (m ? ` for ${m} minutes` : '')); }; $('#rec-stop').onclick = () => run('stop screen recording');
    $('#pick-file').onclick = () => call('action', 'pick_file'); $('#pick-folder').onclick = () => call('action', 'pick_folder'); $('#open-vsc').onclick = () => run('open the project in vs code');
    $('#code-go').onclick = () => { const v = $('#code-q').value.trim(); if (v) run('write code for ' + v + ' in vs code'); };
    $('#wa-send').onclick = () => { const to = $('#wa-to').value.trim(), m = $('#wa-msg').value.trim(); if (to && m) run(`send a whatsapp message to ${to} saying ${m}`); };
    $('#font-size').oninput = e => $('#font-out').textContent = e.target.value; seg('#font-scope');
    $('#font-go').onclick = () => { const sc = $('#font-scope .on').dataset.v, v = $('#font-size').value; run((sc === 'title' ? 'set title font size to ' : sc === 'body' ? 'set body font size to ' : 'set font size to ') + v); };
    renderFmtChips([]);
    // drag & drop uploads (page-wide, plus the drop zone)
    ['dragenter', 'dragover'].forEach(ev => addEventListener(ev, e => { e.preventDefault(); $('#drop').classList.add('over'); }));
    ['dragleave', 'drop'].forEach(ev => addEventListener(ev, e => { e.preventDefault(); $('#drop').classList.remove('over'); }));
    addEventListener('drop', e => { const f = e.dataTransfer.files && e.dataTransfer.files[0]; if (!f) return; if (f.size > 80e6) { toast('File too large (80 MB max)'); return; } const rd = new FileReader(); rd.onload = () => call('call', 'attach_blob', JSON.stringify({ name: f.name, data: rd.result.split(',')[1] })); rd.readAsDataURL(f); navigate('assistant'); });
    // Insights
    $('#learn-on').onchange = e => { S.learn = e.target.checked; call('setting', 'learn_enabled', JSON.stringify(S.learn)); updatePills(); };
    $('#learn-apps').onchange = e => call('setting', 'learn_activity', JSON.stringify(e.target.checked));
    $('#wipe').onclick = () => call('action', 'wipe_learning');
    // Skills
    seg('#sk-lang', () => renderSkills()); $('#sk-q').oninput = renderSkills;
    $('#ocr-check').onclick = () => {
      $('#ocr-check').disabled = true;
      $('#ocr-status').hidden = false;
      $('#ocr-status').textContent = tx('tr_checking');
      call('action', 'check_ocr');
    };
    $('#test-microphone').onclick = () => call('call', 'test_microphone', 'null');
    $('#set-gemini-key').onclick = () => call('call', 'set_gemini_key', 'null');
    $('#test-voice').onclick = () => call('call', 'test_voice', 'null');
    $('#copy-console-token').onclick = () => call('call', 'copy_console_token', 'null');
    $('#open-browser-console').onclick = () => call('call', 'open_browser_console', 'null');
  }
  function seg(sel, cb) { const g = $(sel); $$('button', g).forEach(b => b.onclick = () => { $$('button', g).forEach(x => x.classList.remove('on')); b.classList.add('on'); cb && cb(b.dataset.v); }); }

  function bindSettings() {
    $$('[data-key]').forEach(el => {
      const key = el.dataset.key, val = S.settings[key], save = v => { S.settings[key] = v; call('setting', key, JSON.stringify(v)); };
      if (el.classList.contains('seg')) { $$('button', el).forEach(b => { b.classList.toggle('on', b.dataset.v === String(val)); b.onclick = () => { $$('button', el).forEach(x => x.classList.remove('on')); b.classList.add('on'); save(b.dataset.v); if (key === 'ui_lang') { S.lang = b.dataset.v === 'auto' ? S.lang : b.dataset.v; applyLang(); } }; }); }
      else if (el.type === 'checkbox') { el.checked = !!val; el.onchange = () => { save(el.checked); if (key === 'reduce_motion') syncMotion(); }; }
      else if (el.type === 'range') { el.value = val; const o = el.parentElement.querySelector('output'); o.textContent = val; el.oninput = () => { o.textContent = el.value; save(+el.value); }; }
      else { el.value = val || ''; el.onchange = () => { save(el.value); if (key === 'user_name') applyLang(); }; }
    });
    $('#learn-on').checked = !!S.settings.learn_enabled; $('#learn-apps').checked = !!S.settings.learn_activity;
    $('#ws-label').textContent = S.settings.workspace ? '📁 ' + S.settings.workspace : '—';
  }

  /* ------------------------------------------------------------------ pages: skills + insights */
  function renderSkills() {
    const L = $('#sk-lang .on') ? $('#sk-lang .on').dataset.v : 'en', q = ($('#sk-q').value || '').toLowerCase(), box = $('#sk-list'); box.innerHTML = '';
    const data = (S.commands[L] || {}); Object.keys(data).sort().forEach(intent => {
      const it = data[intent]; if (q && !(intent + it.title + it.phrases.join(' ')).toLowerCase().includes(q)) return;
      const c = document.createElement('article'); c.className = 'glass sk'; c.innerHTML = `<h4>${it.title}</h4><div class="ph"></div>`;
      it.phrases.slice(0, 6).forEach(p => { const b = document.createElement('button'); b.textContent = p; b.onclick = () => { if (/[‹]/.test(p)) { $('#q').value = p.replace(/‹(\w+)›/g, '').trim(); navigate('assistant'); $('#q').focus(); } else run(p); }; $('.ph', c).appendChild(b); }); box.appendChild(c);
    });
    if (!box.children.length) box.innerHTML = `<p class="muted">${tx('nothing')}</p>`;
  }
  function renderInsights(ins) {
    if (!ins) return;
    $('#learn-on').checked = !!S.settings.learn_enabled;
    const top = $('#top-list'); top.innerHTML = ''; (ins.top || []).forEach(([sig, n]) => { const li = document.createElement('li'); const label = document.createElement('span'); label.textContent = sig; const count = document.createElement('b'); count.textContent = `${n}×`; li.append(label, count); top.appendChild(li); }); if (!top.children.length) top.innerHTML = `<li class="muted">${tx('nothing')}</li>`;
    const ph = $('#phrase-list'); ph.innerHTML = ''; Object.entries(ins.phrases || {}).slice(0, 14).forEach(([k, v]) => { const li = document.createElement('li'); const steps = (v.steps || [{ intent: v.intent }]).map(s => s.intent).join(' → '); const label = document.createElement('span'); label.textContent = `“${k}” → ${steps}`; li.appendChild(label); const b = document.createElement('button'); b.textContent = '✕'; b.onclick = () => call('call', 'forget_phrase', JSON.stringify(k)); li.appendChild(b); ph.appendChild(li); }); if (!ph.children.length) ph.innerHTML = `<li class="muted">${tx('nothing')}</li>`;
    drawHours(ins.by_hour || []);
  }
  let hoursAnim = 0;
  function drawHours(vals) {
    const cv = $('#hours'), ctx = cv.getContext('2d'), dpr = devicePixelRatio || 1; cv.width = cv.clientWidth * dpr; cv.height = 150 * dpr; ctx.scale(dpr, dpr);
    const W = cv.clientWidth, H = 150, mx = Math.max(1, ...vals), t0 = performance.now(); cancelAnimationFrame(hoursAnim);
    (function f(now) { const p = Math.min(1, (now - t0) / 900), e = 1 - Math.pow(1 - p, 3); ctx.clearRect(0, 0, W, H); const bw = W / 24;
      vals.forEach((v, i) => { const h = Math.max(3, (v / mx) * (H - 34) * e), x = i * bw + 3, y = H - 20 - h, g = ctx.createLinearGradient(0, y, 0, H - 20); g.addColorStop(0, '#7cf6ff'); g.addColorStop(1, '#8e6cff'); ctx.fillStyle = g; ctx.beginPath(); ctx.roundRect(x, y, bw - 6, h, 5); ctx.fill(); if (i % 3 === 0) { ctx.fillStyle = '#9db2d4'; ctx.font = '11px sans-serif'; ctx.fillText(String(i).padStart(2, '0'), x, H - 4); } });
      if (p < 1) hoursAnim = requestAnimationFrame(f); })(t0);
  }

  window.addEventListener('DOMContentLoaded', connect);
})();
