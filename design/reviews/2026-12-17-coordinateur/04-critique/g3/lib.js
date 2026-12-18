// Outils communs de la critique G3 (lecture seule du prototype).
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const PROTO = path.resolve(__dirname, '../../05-prototype/directions/5/index.html');
const BASE = 'file://' + PROTO;
const OUT = __dirname;
const FONT = ':root{--font:"Liberation Sans",Arial,sans-serif}';

function logger(name) {
  const f = path.join(OUT, name);
  fs.writeFileSync(f, '');
  return (...a) => { const s = a.map((x) => typeof x === 'string' ? x : JSON.stringify(x)).join(' '); fs.appendFileSync(f, s + '\n'); console.log(s); };
}

async function open(b, { w = 390, h = 844, mobile = true, qs = '', hash = '', errs = [] } = {}) {
  const ctx = await b.newContext(mobile ? { viewport: { width: w, height: h }, isMobile: true, hasTouch: true, deviceScaleFactor: 1 } : { viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errs.push(`[${qs}#${hash}] ${m.type()}: ${m.text()}`); });
  p.on('pageerror', (e) => errs.push(`[${qs}#${hash}] pageerror: ${e.message}`));
  await p.goto(BASE + (qs ? '?' + qs : '') + (hash ? '#' + hash : ''));
  await p.addStyleTag({ content: FONT });
  await p.waitForTimeout(300);
  return p;
}

// Mesures génériques dans la page courante
const MEASURE = () => {
  const vw = innerWidth, vh = innerHeight;
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !el.closest('[inert]') && parseFloat(cs.opacity) > 0.05; };
  const name = (el) => (el.getAttribute('aria-label') || el.textContent || el.id || el.className || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 50);
  const out = { scrollW: document.documentElement.scrollWidth, vw, overflow: document.documentElement.scrollWidth > vw };
  // Flous visibles
  out.blur = [...document.querySelectorAll('*')].filter((e) => { const cs = getComputedStyle(e); const bf = cs.backdropFilter || cs.webkitBackdropFilter; if (!bf || bf === 'none') return false; const r = e.getBoundingClientRect(); return vis(e) && r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw; }).map((e) => e.className.toString().split(' ')[0] || e.tagName);
  // Textes rognés : nœuds texte dont la boîte sort de leur conteneur qui coupe (overflow != visible) ou de la fenêtre horizontalement
  const clipped = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = walker.nextNode())) {
    if (!n.textContent.trim()) continue; const el = n.parentElement; if (!el || !vis(el) || el.closest('svg') || el.closest('.vh')) continue;
    const rg = document.createRange(); rg.selectNodeContents(n); const rs = [...rg.getClientRects()]; if (!rs.length) continue;
    const r = { left: Math.min(...rs.map((x) => x.left)), right: Math.max(...rs.map((x) => x.right)), top: Math.min(...rs.map((x) => x.top)), bottom: Math.max(...rs.map((x) => x.bottom)) };
    let a = el; let clip = null;
    while (a && a !== document.body) { const cs = getComputedStyle(a); if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') { clip = a; break; } a = a.parentElement; }
    const cr = clip ? clip.getBoundingClientRect() : { left: 0, right: vw, top: -1e9, bottom: 1e9 };
    const scrollable = clip && (getComputedStyle(clip).overflowX === 'auto' || getComputedStyle(clip).overflowX === 'scroll');
    const over = Math.max(0, r.right - cr.right, cr.left - r.left);
    const overV = clip && !['auto','scroll'].includes(getComputedStyle(clip).overflowY) ? Math.max(0, r.bottom - cr.bottom - 1, cr.top - r.top - 1) : 0;
    if ((over > 1.5 && !scrollable) || overV > 1.5 || r.right > vw + 1) clipped.push({ t: n.textContent.trim().slice(0, 40), over: Math.round(Math.max(over, overV, r.right - vw)), clip: clip ? clip.className.toString().slice(0, 30) : 'fenêtre' });
    // ellipsis
    const cs = getComputedStyle(el); if (cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) clipped.push({ t: n.textContent.trim().slice(0, 40), over: el.scrollWidth - el.clientWidth, clip: 'ellipsis' });
  }
  out.clipped = clipped;
  // Cibles tactiles : test effectif par sondage elementFromPoint à ±21 px du centre
  const small = [];
  document.querySelectorAll('button, a[href], input, select, [role="switch"], [role="tab"], [role="radio"], label.fld, [data-a]').forEach((el) => {
    if (!vis(el) || el.disabled) return; const r = el.getBoundingClientRect();
    if (r.bottom < 0 || r.top > vh) return;
    if (r.width >= 44 && r.height >= 44) return;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const pts = [[cx - 21, cy], [cx + 21, cy], [cx, cy - 21], [cx, cy + 21]];
    const ok = pts.every(([x, y]) => { const h = document.elementFromPoint(x, y); return h && (h === el || el.contains(h) || h.contains(el) && h.closest('[data-a]') === el.closest('[data-a]')); });
    if (!ok) small.push({ el: el.tagName + '.' + el.className.toString().split(' ')[0], name: name(el), w: Math.round(r.width), h: Math.round(r.height) });
  });
  out.small = small;
  return out;
};

module.exports = { chromium, open, MEASURE, logger, OUT, BASE, path, fs };
