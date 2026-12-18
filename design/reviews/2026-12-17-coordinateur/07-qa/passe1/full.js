const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const ctx=await b.newContext({ viewport: { width: 390, height: 844 }, isMobile:true, hasTouch:true }); const p = await ctx.newPage();
  await p.addInitScript(()=>{try{localStorage.setItem('ofsi-theme','dark')}catch{}});
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(2000);
  for (const r of ['accueil','taches','machines','resultats','plus','versions','journaux']) { await p.evaluate(x=>{location.hash='#/'+x},r); await sl(1500); const h = await p.evaluate(()=>{const v=document.getElementById('view');return [document.documentElement.scrollHeight, v.scrollHeight, innerHeight]}); console.log(r,h); await p.screenshot({path:`fid/real-${r}.png`,fullPage:true}); }
  await b.close() })();
