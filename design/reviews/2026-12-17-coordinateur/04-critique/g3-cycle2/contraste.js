// Contraste mesuré sur pixels : capture du fond avec le texte rendu transparent, couleur du texte calculée (alpha mélangé au fond réel).
const { chromium, open, logger } = require('./lib');
const log = logger('contraste.log');
const VIEWS = ['accueil', 'taches', 'machines', 'resultats', 'plus', 'versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'preferences', 'connexion'];
const lum = ([r, g, b]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
(async () => {
  const b = await chromium.launch();
  const all = [];
  const scenes = [];
  for (const th of ['sombre', 'clair']) {
    for (const v of VIEWS) scenes.push({ th, v, w: 390, mob: true });
    for (const v of ['accueil', 'taches', 'machines', 'resultats', 'versions']) scenes.push({ th, v, w: 1280, mob: false });
    for (const [k, id] of [['detail', 'ppo'], ['detail', 'eval'], ['detail', 'm:msi'], ['detail', 'm:cloud'], ['detail', 'x:it5'], ['install', 'cloud'], ['approve'], ['newtask'], ['add'], ['more', 'm:pcsalon']]) scenes.push({ th, v: 'accueil', w: 390, mob: true, k, id });
    for (const e of ['horsligne', 'lecture', 'ancien']) scenes.push({ th, v: 'accueil', w: 390, mob: true, e });
  }
  for (const s of scenes) {
    const p = await open(b, { w: s.w, h: s.mob ? 844 : 800, mobile: s.mob, qs: `theme=${s.th}${s.e ? '&etat=' + s.e : ''}`, hash: s.v });
    if (s.k) { await p.evaluate(([kk, ii]) => { if (kk === 'detail') NC.openDetail(ii); else NC.openLayer({ k: kk, id: ii }); }, [s.k, s.id]); await p.waitForTimeout(700); }
    const H = s.mob && !s.k ? await p.evaluate(() => document.documentElement.scrollHeight) : (s.mob ? 844 : 800);
    for (let y = 0; y < H; y += 700) {
      if (!s.k) { await p.evaluate((yy) => scrollTo(0, yy), y); await p.waitForTimeout(200); }
      const items = await p.evaluate(() => {
        const out = []; const vh = innerHeight, vw = innerWidth;
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
        while ((n = walker.nextNode())) {
          const t = n.textContent.trim(); if (!t) continue; const el = n.parentElement; if (!el || el.closest('svg') || el.closest('.vh') || el.closest('[inert]')) continue;
          const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || parseFloat(cs.opacity) < .05) continue;
          const dis = !!el.closest('[disabled], [aria-disabled="true"]');
          const rg = document.createRange(); rg.selectNodeContents(n); const r = rg.getBoundingClientRect();
          if (r.width < 3 || r.height < 6 || r.top < 0 || r.bottom > vh || r.left < 0 || r.right > vw) continue;
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); if (!hit || !(hit === el || el.contains(hit) || hit.contains(el))) continue; // texte recouvert (voile, dock) : ignoré
          // opacité cumulée
          let op = 1, a = el; while (a && a !== document.documentElement) { op *= parseFloat(getComputedStyle(a).opacity); a = a.parentElement; }
          const m = cs.color.match(/[\d.]+/g).map(Number);
          out.push({ t: t.slice(0, 28), x: r.left, y: r.top, w: r.width, h: r.height, c: m.slice(0, 3), a: (m[3] === undefined ? 1 : m[3]) * op, fs: parseFloat(cs.fontSize), fw: parseInt(cs.fontWeight), dis });
        }
        return out;
      });
      const style = await p.addStyleTag({ content: '*{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;caret-color:transparent!important} input::placeholder{color:transparent!important}' });
      await p.waitForTimeout(80);
      const png = (await p.screenshot()).toString('base64');
      await style.evaluate((n) => n.remove());
      const bgs = await p.evaluate(async ({ png, items }) => {
        const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
        const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
        return items.map((it) => {
          const d = x.getImageData(Math.max(0, Math.floor(it.x)), Math.max(0, Math.floor(it.y)), Math.max(1, Math.floor(it.w)), Math.max(1, Math.floor(it.h))).data;
          // le fond le plus proche de la couleur du texte (pire cas) et la médiane
          const px = []; for (let i = 0; i < d.length; i += 16) px.push([d[i], d[i + 1], d[i + 2]]);
          const L = (p) => 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]; px.sort((a, b) => L(a) - L(b));
          return px[Math.floor(px.length / 2)];
        });
      }, { png, items });
      items.forEach((it, i) => {
        const bg = bgs[i]; const fg = it.c.map((v, k) => v * it.a + bg[k] * (1 - it.a));
        const r = ratio(fg, bg); const large = it.fs >= 24 || (it.fs >= 18.66 && it.fw >= 700);
        all.push({ scene: `${s.w} ${s.th} #${s.v}${s.k ? ' ' + s.k + ':' + (s.id || '') : ''}${s.e ? ' état=' + s.e : ''} y${y}`, t: it.t, r: Math.round(r * 100) / 100, need: large ? 3 : 4.5, dis: it.dis, fs: it.fs });
      });
      if (s.k || !s.mob) break;
    }
    await p.context().close();
  }
  const active = all.filter((x) => !x.dis);
  const fails = active.filter((x) => x.r < x.need);
  log(`Textes mesurés : ${all.length} (${active.length} actifs, ${all.length - active.length} désactivés) sur ${scenes.length} scènes`);
  log(`Minimum actif : ${Math.min(...active.map((x) => x.r))}`);
  log('Plus faibles actifs :'); active.sort((a, b) => a.r - b.r).slice(0, 25).forEach((x) => log(`  ${x.r}:1 (seuil ${x.need}) « ${x.t} » ${x.fs}px — ${x.scene}`));
  log(`Sous le seuil (actifs) : ${fails.length}`); fails.forEach((x) => log(`  ÉCHEC ${x.r}:1 « ${x.t} » ${x.fs}px — ${x.scene}`));
  const dis = all.filter((x) => x.dis).sort((a, b) => a.r - b.r);
  log('Désactivés les plus faibles :'); dis.slice(0, 10).forEach((x) => log(`  ${x.r}:1 « ${x.t} » — ${x.scene}`));
  await b.close();
})().catch((e) => { log('ERREUR', e.stack); process.exit(1); });
