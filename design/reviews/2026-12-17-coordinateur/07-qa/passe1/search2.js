const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(2500);
  const q=async s=>{await p.click('#pal');await sl(300);await p.keyboard.type(s);await sl(500);const t=await p.evaluate(()=>document.querySelector('.pal').innerText.replace(/\n+/g,' | ').slice(0,200));await p.keyboard.press('Escape');await sl(300);return t};
  console.log('accueil, "lot 3" →', await q('lot 3')); await p.evaluate(()=>location.hash='#/taches'); await sl(2000); console.log('après Tâches, "lot 3" →', await q('lot 3'));
  await p.evaluate(()=>location.hash='#/accueil'); await sl(1500); console.log('retour accueil, "lot 3" →', await q('lot 3'));
  await b.close() })();
