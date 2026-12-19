const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); for (const [w,h,m] of [[1280,800,false],[390,844,true]]) { const ctx=await b.newContext({ viewport: { width: w, height: h }, isMobile:m, hasTouch:m }); const p = await ctx.newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(2000);
  await p.evaluate(()=>{location.hash='#/taches'}); await sl(1200);
  const rect = async()=>p.evaluate(()=>{const d=document.querySelector('.dlg,.drawer');const r=d.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.right),Math.round(r.bottom)]});
  await p.focus('#nt'); await p.keyboard.press('Enter'); await sl(800); const r=await rect(); console.log(w,'dlg',r);
  const x = w/2, y = 6;
  console.log(w,'après voile : ouvert', await p.locator('.dlg,.drawer').count(), 'focus', await p.evaluate(()=>document.activeElement.tagName+'#'+document.activeElement.id+'.'+document.activeElement.className.slice(0,25)));
  // Échap
  await p.focus('#nt'); await p.keyboard.press('Enter'); await sl(800); await p.keyboard.press('Escape'); await sl(600); console.log(w,'après Échap : focus', await p.evaluate(()=>document.activeElement.tagName+'#'+document.activeElement.id));
  await ctx.close() } await b.close() })();
