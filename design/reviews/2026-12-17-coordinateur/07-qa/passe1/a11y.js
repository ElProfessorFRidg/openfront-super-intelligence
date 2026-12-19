const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const ctx=await b.newContext({ viewport: { width: 390, height: 844 }, isMobile:true, hasTouch:true }); const p = await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('console',m=>{if(m.type()==='error'||m.type()==='warning')errs.push(m.text().slice(0,120))});
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(1500);
  let noname=[], imgnoalt=0, lang=await p.evaluate(()=>document.documentElement.lang), viewport=await p.evaluate(()=>document.querySelector('meta[name=viewport]').content);
  for (const r of ['accueil','taches','machines','resultats','plus','versions','pilotage','journaux','admin','preferences','diagnostics']) { await p.evaluate(x=>{location.hash='#/'+x},r); await sl(1300);
    const n=await p.evaluate(()=>[...document.querySelectorAll('button,a[href],[role=button],[role=switch],[role=tab],[role=radio],input,select,textarea')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0}).filter(e=>{const name=(e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||e.textContent||e.getAttribute('title')||e.getAttribute('placeholder')||'').trim(); const lab=e.labels&&e.labels.length; const wrap=e.closest('label'); return !name&&!lab&&!wrap}).map(e=>e.tagName+'.'+String(e.className).slice(0,25)));
    if(n.length) noname.push(r+': '+n.slice(0,4).join(','));
    const h1=await p.evaluate(()=>document.querySelectorAll('h1').length); if(h1!==1) noname.push(r+': h1 x'+h1); }
  console.log('sans nom accessible:', noname.length? noname : 'aucun'); console.log('lang',lang,'viewport',viewport); console.log('erreurs console', errs);
  // zoom: user-scalable
  // reduced motion
  await b.close() })();
