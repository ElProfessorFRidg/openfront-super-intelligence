// Parcours scripté du lot 5 : node parcours.js <url> <dossier-captures> ; serveur jetable (approuver / révoquer y est sans danger).
const { chromium } = require('playwright'); const fs = require('fs');
const U = process.argv[2] || 'http://127.0.0.1:8805', OUT = process.argv[3] || 'shots/parcours', TOK = 'admin-token-0123456789abcdef';
const sleep = ms => new Promise(r => setTimeout(r, ms)); fs.mkdirSync(OUT, { recursive: true });
const res = []; const errs = [];
const step = async (n, fn) => { try { const r = await fn(); res.push([n, r === false ? 'KO' : 'OK']); if (r === false) console.log('KO', n) } catch (e) { res.push([n, 'KO ' + e.message.split('\n')[0]]); console.log('KO', n, e.message.split('\n')[0]) } };
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }); await ctx.grantPermissions(['clipboard-read', 'clipboard-write']);
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text().slice(0, 160)) });
  await p.addInitScript(() => { try { localStorage.setItem('ofsi-theme', 'dark') } catch { } });
  await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
  const API = path => p.evaluate(path => fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()), path);
  const go = async h => { await p.evaluate(h => location.hash = h, h); await sleep(1300) };
  const vstat = async id => (await API('/api/v1/versions')).find(v => v.id === id)?.status;
  const dlg = () => p.locator('.dlg');
  const slide = async sel => { const k = p.locator(sel + ' .slide-k'); const bb = await k.boundingBox(); await p.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await p.mouse.down(); const sl = await p.locator(sel + ' .slide').boundingBox(); await p.mouse.move(bb.x + sl.width * .5, bb.y + bb.height / 2, { steps: 6 }); await p.mouse.move(bb.x + sl.width - 6, bb.y + bb.height / 2, { steps: 6 }); await p.mouse.up(); await sleep(500) };
  /* ---------- 1. Versions ---------- */
  await go('#/versions');
  await step('versions: 2 cartes, aucun « canari » visible', async () => (await p.locator('#vb tr:has(.mono)').count()) === 2 && !/canari/i.test(await p.innerText('#view')));
  await step('versions: glisser (geste) ouvre la fiche, rien n\'est approuvé', async () => { await slide('[data-id=ea67dc90]'); const ok = await dlg().isVisible() && (await dlg().innerText()).includes('Approuver ea67dc90') && (await vstat('ea67dc90')) === 'canary'; await p.screenshot({ path: OUT + '/m-approuver-fiche.png' }); return ok });
  await step('versions: Fermer ne change rien', async () => { await p.click('.dlg [data-no]'); await sleep(500); return (await vstat('ea67dc90')) === 'canary' && !(await dlg().count()) });
  await step('versions: clic sur la glissière = fiche aussi (clavier)', async () => { await p.click('[data-id=ea67dc90] .slide-k'); await sleep(500); const v = await dlg().isVisible(); await p.click('.dlg [data-no]'); await sleep(400); return v });
  await step('versions: Révoquer (zone danger) demande confirmation, Retour = rien', async () => { await p.click('[data-revoke=d4865a22]'); await sleep(400); const t = await dlg().innerText(); await p.screenshot({ path: OUT + '/m-revoquer-confirmation.png' }); await p.click('.dlg button:has-text("Retour")'); await sleep(500); return t.includes('Révoquer d4865a22') && (await vstat('d4865a22')) === 'approved' });
  await step('versions: Mettre en essai (menu) confirmation, Retour = rien', async () => { await p.click('[data-more=d4865a22]'); await sleep(300); await p.click('.menu button:has-text("Mettre en essai")'); await sleep(400); const ok = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(500); return ok && (await vstat('d4865a22')) === 'approved' });
  await step('versions: Détails (menu)', async () => { await p.click('[data-more=ea67dc90]'); await sleep(300); await p.click('.menu button:has-text("Détails")'); await sleep(400); const t = await dlg().innerText(); await p.click('.dlg [data-x]'); await sleep(400); return t.includes('Compatibilité') && t.includes('ea67dc90') });
  await step('versions: confirmer l\'approbation => approved', async () => { await slide('[data-id=ea67dc90]'); await p.click('.dlg [data-yes]'); await sleep(1500); return (await vstat('ea67dc90')) === 'approved' });
  await step('versions: confirmer Mettre en essai => canary', async () => { await p.click('[data-more=d4865a22]'); await p.click('.menu button:has-text("Mettre en essai")'); await sleep(300); await p.click('.dlg button.pri'); await sleep(1500); return (await vstat('d4865a22')) === 'canary' });
  await step('versions: confirmer Révoquer => revoked', async () => { await p.click('[data-revoke=d4865a22]'); await sleep(300); await p.click('.dlg button.dng'); await sleep(1500); return (await vstat('d4865a22')) === 'revoked' });
  await step('versions: version révoquée => menu Approuver + Mettre en essai', async () => { await p.click('[data-more=d4865a22]'); await sleep(300); const t = await p.locator('.menu').innerText(); await p.keyboard.press('Escape'); return t.includes('Approuver') && t.includes('Mettre en essai') });
  await p.screenshot({ path: OUT + '/m-versions-apres.png', fullPage: true });
  /* ---------- 2. Journaux ---------- */
  await go('#/journaux');
  await step('journaux: liste lisible (≥ 20 lignes, aucun tableau)', async () => (await p.locator('#lr li.mo-ev').count()) >= 20 && (await p.locator('#view table').count()) === 0);
  const nAll = await p.locator('#lr li.mo-ev').count();
  await step('journaux: niveau Erreurs filtre', async () => { await p.click('[data-lv=error]'); await sleep(1200); const n = await p.locator('#lr li.mo-ev').count(); return n >= 1 && n < nAll && /1|2|3/.test(await p.innerText('#lc')) });
  await step('journaux: lien de la vue (hash)', async () => (await p.evaluate(() => location.hash)).includes('level=error'));
  await step('journaux: recherche + Filtrer', async () => { await p.click('[data-lv=""]'); await sleep(700); await p.fill('#lq', 'professeur'); await p.click('#lgf button[type=submit]'); await sleep(1200); const t = await p.innerText('#lr'); return /rofesseur/.test(t) && (await p.locator('#lr li.mo-ev').count()) < nAll });
  await step('journaux: type par libellé', async () => { await p.fill('#lq', ''); await p.selectOption('#lgf select[name=type]', 'task_failed'); await sleep(1200); const n = await p.locator('#lr li.mo-ev').count(); return n >= 1 && (await p.innerText('#lr')).includes('Tâche échouée') });
  await step('journaux: machine', async () => { await p.selectOption('#lgf select[name=type]', ''); await p.selectOption('#lgf select[name=worker]', { index: 1 }); await sleep(1200); const n = await p.locator('#lr li.mo-ev').count(); await p.selectOption('#lgf select[name=worker]', ''); await sleep(900); return n >= 0 });
  await step('journaux: période', async () => { await p.selectOption('#lgf select[name=period]', '3600'); await sleep(900); await p.selectOption('#lgf select[name=period]', '86400'); await sleep(600); return true });
  await step('journaux: déplier une ligne', async () => { const b = p.locator('#lr [data-open]').first(); await b.click(); await sleep(300); return (await b.getAttribute('aria-expanded')) === 'true' });
  await step('journaux: Pause du direct', async () => { await p.click('#lp'); const t = await p.innerText('#lp'); await p.click('#lp'); return t.includes('Reprendre') });
  await step('journaux: Plus ancien', async () => { await p.click('#lo'); await sleep(800); return true });
  await step('journaux: Exporter (téléchargement)', async () => { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 6000 }), p.click('#le')]); return d.suggestedFilename().includes('jsonl') });
  await step('journaux: Lien de la vue copié', async () => { await p.click('#ll'); await sleep(300); return (await p.evaluate(() => navigator.clipboard.readText())).includes('#/journaux') });
  await step('journaux: lien tâche cliquable', async () => { await p.click('[data-lv=""]'); await sleep(800); const a = p.locator('#lr a.mo-ln').first(); return (await a.getAttribute('href')).startsWith('#/taches/') });
  await p.screenshot({ path: OUT + '/m-journaux-final.png' });
  /* ---------- 3. Accès ---------- */
  await go('#/admin');
  await step('acces: titre et rôle', async () => (await p.innerText('#ttl')) === 'Accès et jetons' && (await p.innerText('#av')).includes('Administrateur'));
  await step('acces: Afficher un jeton', async () => { await p.click('[data-do=showtok] >> nth=0'); await sleep(500); const ok = await dlg().isVisible(); await p.screenshot({ path: OUT + '/m-jeton-afficher.png' }); await p.keyboard.press('Escape'); await sleep(400); return ok });
  await step('acces: Ajouter un ordinateur ouvre le dialogue', async () => { await p.click('[data-do=newtok]'); await sleep(900); const ok = await p.locator('.dlg, .drawer').first().isVisible(); await p.keyboard.press('Escape'); await sleep(400); return ok });
  await step('acces: Révoquer = 1re confirmation, Retour = rien', async () => { const n0 = (await API('/api/v1/enroll-tokens')).filter(t => !t.revoked).length; await p.click('[data-do=revoke] >> nth=0'); await sleep(400); const t = await dlg().innerText(); await p.screenshot({ path: OUT + '/m-jeton-revoquer.png' }); await p.click('.dlg button:has-text("Retour")'); await sleep(500); return t.includes('Révoquer') && (await API('/api/v1/enroll-tokens')).filter(t => !t.revoked).length === n0 });
  await step('acces: Révoquer = double confirmation => jeton révoqué + machines', async () => { await p.click('[data-do=revoke] >> nth=0'); await sleep(400); await p.click('.dlg button.dng'); await sleep(600); const second = (await dlg().innerText()).includes('Machines déjà enrôlées'); await p.click('.dlg button.dng'); await sleep(1500); return second && (await API('/api/v1/enroll-tokens')).filter(t => t.revoked).length === 1 });
  await step('acces: Réautoriser', async () => { await go('#/admin'); await p.click('[data-do=allow] >> nth=0'); await sleep(600); if (await dlg().count()) { await p.click('.dlg button.pri'); } await sleep(1500); return (await API('/api/v1/enroll-tokens')).filter(t => t.revoked).length === 0 });
  await p.screenshot({ path: OUT + '/m-acces-final.png', fullPage: true });
  /* ---------- 3b. Stockage ---------- */
  await step('stockage: segment + jauge', async () => { await p.click('#at [data-t=storage]'); await sleep(1200); return (await p.locator('.mo-gbar').count()) === 1 });
  await p.screenshot({ path: OUT + '/m-stockage-final.png', fullPage: true });
  await step('stockage: Publier', async () => { await p.click('[data-do=flush]'); await sleep(900); return (await p.innerText('#toasts')).includes('Publication') });
  await step('stockage: ménage = confirmation, Retour', async () => { await p.click('[data-do=gc]'); await sleep(400); const ok = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(400); return ok });
  await step('stockage: ménage confirmé', async () => { await p.click('[data-do=gc]'); await sleep(400); await p.click('.dlg button.dng'); await sleep(1500); return (await p.innerText('#toasts')).includes('Ménage') || (await p.innerText('#toasts')).includes('Libéré') });
  await step('admin: À traiter (acquitter 1, tout acquitter annulé)', async () => { await p.click('#at [data-t=attention]'); await sleep(1200); const n = await p.locator('[data-do=ack1]').count(); await p.click('[data-do=ack1] >> nth=0'); await sleep(1400); const n2 = await p.locator('[data-do=ack1]').count(); await p.click('#ack'); await sleep(400); const ok = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(300); return n >= 1 && n2 === n - 1 && ok });
  await step('admin: Expériences (priorité 42, pause/reprise, annuler Retour)', async () => { await p.click('#at [data-t=experiments]'); await sleep(1200); await p.click('[data-do=eprio] >> nth=0'); await p.fill('#ep input[name=p]', '42'); await p.click('#ep button[type=submit]'); await sleep(1400); const pr = (await API('/api/v1/status')).experiments.some(e => e.priority === 42); await p.click('[data-do=epause] >> nth=0'); await sleep(1400); const paused = (await API('/api/v1/status')).experiments.some(e => e.status === 'paused'); await p.click('[data-do=eresume] >> nth=0'); await sleep(1400); await p.click('[data-do=ecancel] >> nth=0'); await sleep(400); const ok = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(300); return pr && paused && ok });
  await p.screenshot({ path: OUT + '/m-experiences-final.png', fullPage: true });
  /* ---------- 4. Pilotage ---------- */
  await go('#/pilotage');
  const pmode = async () => (await API('/api/v1/pilot')).config.mode;
  await step('pilotage: 3 choix, mode courant', async () => (await p.locator('#pmodes .radio').count()) === 3 && (await p.inputValue('#pmode')) === (await pmode()));
  await step('pilotage: Automatique demande confirmation, Retour = inchangé', async () => { await p.click('[data-mode=auto]'); await sleep(400); const t = await dlg().innerText(); await p.screenshot({ path: OUT + '/m-pilotage-auto.png' }); await p.click('.dlg button:has-text("Retour")'); await sleep(500); return t.includes('par heure') && (await pmode()) !== 'auto' });
  await step('pilotage: Automatique confirmé', async () => { await p.click('[data-mode=auto]'); await sleep(400); await p.click('.dlg button.pri'); await sleep(1500); return (await pmode()) === 'auto' });
  await step('pilotage: Arrêté (radio) sans confirmation', async () => { await p.click('[data-mode=off]'); await sleep(1500); return (await pmode()) === 'off' });
  await step('pilotage: #pmode select compat (dry)', async () => { await p.selectOption('#pmode', 'dry'); await sleep(1500); return (await pmode()) === 'dry' });
  await step('pilotage: pause / reprise', async () => { await p.click('#ppause'); await sleep(1400); const a = (await API('/api/v1/pilot')).config.paused; await p.click('#ppause'); await sleep(1400); return a === true && (await API('/api/v1/pilot')).config.paused === false });
  await step('pilotage: Observer maintenant', async () => { await p.click('#ptick'); await sleep(900); return (await p.innerText('#toasts')).includes('observation') });
  await p.screenshot({ path: OUT + '/m-pilotage-final.png', fullPage: true });
  /* ---------- 5. Diagnostics ---------- */
  await go('#/diagnostics');
  await step('diagnostics: .chk présents', async () => { await sleep(1500); return (await p.locator('.chk').count()) >= 10 });
  await step('diagnostics: Relancer', async () => { await p.click('#dr'); await sleep(1800); return (await p.locator('.chk').count()) >= 10 });
  await step('diagnostics: Copier le rapport', async () => { await p.click('#dc'); await sleep(400); return (await p.evaluate(() => navigator.clipboard.readText())).includes('serveur') });
  console.log(JSON.stringify({ ok: res.filter(r => r[1] === 'OK').length, total: res.length, ko: res.filter(r => r[1] !== 'OK'), errors: errs }, null, 1));
  fs.writeFileSync(OUT + '/parcours.json', JSON.stringify({ res, errs }, null, 1)); await b.close();
})();
