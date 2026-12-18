const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const ctx=await b.newContext({ viewport: { width: 390, height: 844 }, isMobile:true, hasTouch:true }); const p = await ctx.newPage();
  await p.addInitScript(()=>{try{localStorage.setItem('ofsi-theme','dark')}catch{}});
  await p.goto('http://127.0.0.1:8797'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(2000);
  await p.screenshot({path:'shots/e-accueil.png'}); console.log((await p.locator('.verdict').innerText()).replace(/\n/g,' '));
  const btns = await p.locator('button:has-text("Réparer")').allInnerTexts(); console.log('boutons Réparer', btns);
  await p.locator('button:has-text("Réparer")').first().tap(); await sl(1000); await p.screenshot({path:'shots/e-reparer.png'}); console.log('après tap:', (await p.locator('.dlg,.drawer').first().innerText().catch(()=> 'rien')).replace(/\n+/g,' | ').slice(0,300));
  await b.close() })();
