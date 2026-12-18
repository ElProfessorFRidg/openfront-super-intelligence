// États : node states.js <thème> <largeur>   (serveur neuf recommandé)
const { chromium } = require('playwright'); const fs = require('fs');
const THEME = process.argv[2] || 'dark', W = +(process.argv[3] || 390), H = ({360:780,390:844,768:1024,1280:800})[W], MOB = W < 700; const sl = ms => new Promise(r => setTimeout(r, ms));
const ADMIN = 'admin-token-0123456789abcdef', READ = 'read-token-0123456789abcdef'; const log = [];
async function open(token = ADMIN, ctxopts = {}) { const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: MOB, hasTouch: MOB, ...ctxopts });
  const p = await ctx.newPage(); p.on('pageerror', e => log.push('PAGEERR ' + e.message)); await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, THEME);
  return { b, ctx, p } }
async function login(p, token = ADMIN) { await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', token); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(1500) }
const shot = (p, n) => p.screenshot({ path: `shots/s-${THEME}-${W}-${n}.png` });
const H_ = async (p, h) => { await p.evaluate(x => { location.hash = x }, h); await sl(1300) };
(async () => {
  const { b, ctx, p } = await open(); await login(p);
  const step = async (n, fn) => { try { await fn(); await sl(700); await shot(p, n); console.log('ok', n) } catch (e) { log.push(`${n}: ${e.message.split('\n')[0]}`); console.log('KO', n, e.message.split('\n')[0]); try { await shot(p, 'KO-' + n) } catch { } } };
  const esc = async () => { await p.keyboard.press('Escape'); await sl(500) };
  await step('accueil-haut', async () => { await H_(p, '#/accueil') });
  await step('accueil-bas', async () => { await p.evaluate(() => scrollTo(0, 99999)); await sl(300) });
  await p.evaluate(() => scrollTo(0, 0));
  await step('menu-carte-echec', async () => { await p.locator('.todo [data-do=more]').first().click() }); 
  await step('relancer-ailleurs', async () => { await p.locator('.menu >> text=Relancer ailleurs').click(); await p.waitForSelector('.dlg') }); await esc(); await esc();
  await step('carte-echec-ouvrir', async () => { await H_(p, '#/accueil'); await p.locator('.todo .c-title').first().click(); await sl(800) }); await esc();
  await step('tache-echouee', async () => { await H_(p, '#/taches?g=all'); await p.click('text=Éval it5 carte Monde >> nth=0'); await p.waitForSelector('.drawer,.dlg') });
  await step('tache-echouee-journal', async () => { await p.locator('.drawer [role=tab]:has-text("Journal"), .drawer button:has-text("Journal")').first().click() }); await esc();
  await step('tache-en-cours', async () => { await H_(p, '#/taches?g=all'); await p.click('text=Entraînement PPO it5 >> nth=0'); await p.waitForSelector('.drawer,.dlg') }); 
  await step('tache-en-cours-bas', async () => { await p.evaluate(() => { const d = document.querySelector('.drawer'); (d.querySelector('.body,.dr-body') || d).scrollTop = 9999 }) }); await esc();
  await step('tache-reussie', async () => { await H_(p, '#/taches?g=done'); const r = p.locator('#view .task, #view [data-act=task], #view li, #view .row').first(); await r.click(); await p.waitForSelector('.drawer,.dlg') }); await esc();
  await step('creer-tache', async () => { await H_(p, '#/taches'); await p.click('#nt'); await sl(800) });
  await step('creer-tache-bas', async () => { await p.evaluate(() => { const d = document.querySelector('.dlg,.drawer,.sheet'); const s = d && (d.querySelector('form') || d); s.scrollTop = 9999 }) }); await esc();
  await step('machines', async () => { await H_(p, '#/machines') });
  await step('machines-bas', async () => { await p.evaluate(() => scrollTo(0, 99999)) }); await p.evaluate(() => scrollTo(0, 0));
  await step('menu-machine', async () => { await p.locator('[data-act=pc-menu]').first().click() }); await esc();
  await step('fiche-machine', async () => { await p.locator('[data-act=mc-open], #view .mc-title, #view .pc-name').first().click(); await sl(800) });
  for (const t of ['Tâches', 'Performances', 'Moteur', 'Journal']) await step('fiche-machine-' + t, async () => { await p.locator(`.drawer [role=tab]:has-text("${t}"), .drawer button:has-text("${t}")`).first().click() });
  await esc();
  await step('suivi-installation', async () => { await H_(p, '#/machines'); await p.locator('text=Suivre l’installation').first().click(); await sl(800) }); await esc();
  await step('fab', async () => { await H_(p, '#/accueil'); await p.click('#fab') });
  await step('ajout-ordi-1', async () => { await p.click('.dlg [data-c=machine]') });
  await step('ajout-ordi-2', async () => { await p.click('.dlg button[type=submit]'); await sl(800) }); await esc();
  await step('recherche', async () => { await p.click('#pal') });
  await step('recherche-saisie', async () => { await p.keyboard.type('pause'); await sl(500) }); await esc();
  await step('versions-confirm-revoque', async () => { await H_(p, '#/versions'); await p.locator('button:has-text("Révoquer")').first().click(); await p.waitForSelector('.dlg') }); await esc();
  await step('versions-confirm-approuver', async () => { await H_(p, '#/versions'); await p.locator('.slide-k, button:has-text("Approuver")').first().click(); await p.waitForSelector('.dlg') }); await esc();
  await step('confirm-approbation-accueil', async () => { await H_(p, '#/accueil'); await p.locator('.todo [data-slide] .slide-k').first().click(); await p.waitForSelector('.dlg') }); await esc();
  await step('notifications', async () => { await p.click('#bell'); await sl(600) }); await esc();
  await step('compte', async () => { await p.locator('#who, .avatar, header.top button').last().click(); await sl(600) }); await esc();
  await step('fraicheur', async () => { await p.click('#fresh'); await sl(800) }); await esc();
  // hors ligne
  await step('hors-ligne', async () => { await H_(p, '#/accueil'); await ctx.setOffline(true); await sl(9000) });
  await ctx.setOffline(false); await sl(3000);
  console.log(log.length ? log : 'aucune erreur'); fs.writeFileSync(`mesures/states-${THEME}-${W}.log`, log.join('\n')); await b.close();
  // lecture seule
  { const { b, ctx, p } = await open(); await login(p, READ);
    for (const [n, h] of [['accueil', '#/accueil'], ['taches', '#/taches'], ['machines', '#/machines'], ['versions', '#/versions'], ['admin', '#/admin'], ['pilotage', '#/pilotage'], ['plus', '#/plus']]) { await H_(p, h); await shot(p, 'ro-' + n) }
    const w = await p.evaluate(() => { const out = []; for (const h of ['#/accueil', '#/taches', '#/machines', '#/versions', '#/resultats', '#/plus', '#/pilotage', '#/admin']) { } return [...document.querySelectorAll('button:not([hidden]),[data-slide],.slide')].filter(e => e.getBoundingClientRect().width > 0 && /Relancer|Approuver|Révoquer|Créer|Ajouter|Pause|Annuler|Supprimer|Publier|Glisser/.test(e.textContent)).map(e => e.textContent.trim().slice(0, 30)) });
    console.log('RO visibles (dernière vue)', w); await b.close() }
})();
