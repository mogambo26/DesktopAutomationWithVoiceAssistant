/* Kinetic typography — original. Splits text into grapheme clusters (so Devanagari conjuncts like क्र / त्र never break),
 * reveals them with staggered motion, and keeps them alive: waving, reacting to the cursor and to scroll velocity. */
(function () {
  const seg = (typeof Intl !== 'undefined' && Intl.Segmenter) ? new Intl.Segmenter(undefined, { granularity: 'grapheme' }) : null;
  const graphemes = s => seg ? Array.from(seg.segment(s), x => x.segment) : Array.from(s);
  const live = new Set();
  let reduced = false, frameId = null;
  let mouse = { x: -999, y: -999 }, vel = 0;
  addEventListener('pointermove', e => { mouse.x = e.clientX; mouse.y = e.clientY; });

  function split(el, text) {
    text = text !== undefined ? text : el.textContent;
    el.textContent = ''; el.setAttribute('aria-label', text);
    let i = 0;
    text.split(/(\s+)/).forEach(tok => {
      if (/^\s+$/.test(tok)) { el.appendChild(document.createTextNode(' ')); return; }
      const w = document.createElement('span'); w.className = 'w';
      graphemes(tok).forEach(g => { const c = document.createElement('span'); c.className = 'ch'; c.style.setProperty('--i', i++); c.textContent = g; w.appendChild(c); });
      el.appendChild(w);
    });
    return el;
  }
  function reveal(el, text) {
    split(el, text); el.classList.add('k-pre'); el.classList.remove('k-in');
    requestAnimationFrame(() => requestAnimationFrame(() => { el.classList.remove('k-pre'); el.classList.add('k-in'); }));
    if (el.classList.contains('live')) { live.add(el); schedule(); }
  }
  /* assistant replies: letters arrive with a soft blur-in, speed scales with length so long answers never drag */
  function type(el, text) {
    el.textContent = '';
    const gs = graphemes(text), per = Math.max(6, Math.min(26, 1100 / gs.length)); let i = 0;
    text.split(/(\s+)/).forEach(tok => {
      if (/^\s+$/.test(tok)) { el.appendChild(document.createTextNode(' ')); return; }
      const w = document.createElement('span'); w.style.cssText = 'display:inline-block;white-space:nowrap'; el.appendChild(w);   // words never break mid-letter
      graphemes(tok).forEach(g => {
        const s = document.createElement('span'); s.textContent = g;
        s.style.cssText = 'display:inline-block;opacity:0;filter:blur(6px);transform:translateY(6px);transition:all .45s cubic-bezier(.2,1,.3,1) ' + (i++ * per) + 'ms'; w.appendChild(s);
        requestAnimationFrame(() => requestAnimationFrame(() => { s.style.opacity = 1; s.style.filter = 'none'; s.style.transform = 'none'; }));
      });
    });
  }
  function setVelocity(v) { vel = v; }
  function schedule() {
    if (!reduced && !document.hidden && live.size && frameId === null)
      frameId = requestAnimationFrame(frame);
  }
  function setReduced(value) {
    reduced = value;
    if (reduced) {
      cancelAnimationFrame(frameId);
      frameId = null;
      live.forEach(el => el.querySelectorAll('.ch').forEach(c => {
        c.style.removeProperty('transform');
        c.style.removeProperty('text-shadow');
      }));
    } else schedule();
  }
  document.addEventListener('visibilitychange', schedule);
  function frame(t) {
    frameId = null;
    if (document.hidden || reduced) return;
    const time = t / 1000;
    live.forEach(el => {
      if (!el.isConnected) { live.delete(el); return; }
      if (!el.offsetParent) return;
      const skew = Math.max(-12, Math.min(12, vel * 0.35));
      el.querySelectorAll('.ch').forEach((c, i) => {
        const r = c.getBoundingClientRect(), dx = r.left + r.width / 2 - mouse.x, dy = r.top + r.height / 2 - mouse.y, d = Math.hypot(dx, dy);
        const near = Math.max(0, 1 - d / 140), wave = Math.sin(time * 1.6 + i * 0.45) * 2.2;
        c.style.transform = 'translate(' + (dx / (d + 1)) * near * 8 + 'px,' + (wave - near * 10) + 'px) scale(' + (1 + near * 0.28) + ') skewX(' + skew + 'deg)';
        c.style.textShadow = near > 0.05 ? '0 0 ' + (14 * near) + 'px rgba(0,229,255,' + (0.9 * near) + ')' : 'none';
      });
    });
    schedule();
  }
  window.Kinetic = { split, reveal, type, setVelocity, setReduced, graphemes };
})();
