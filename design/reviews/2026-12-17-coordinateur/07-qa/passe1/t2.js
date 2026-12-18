const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const ctx=await b.newContext({ viewport: { width: 390, height: 844 }, isMobile:true, hasTouch:true }); const p = await ctx.newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(1500);
  await p.evaluate(()=>{location.hash='#/resultats'}); await sl(1500);
  console.log(await p.evaluate(()=>{const e=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Courbes'); const c=getComputedStyle(e); const pr=e.parentElement; return JSON.stringify({cls:e.className,par:pr.className+'|'+pr.id, parStyle:getComputedStyle(pr).position+' '+getComputedStyle(pr).clip+' '+getComputedStyle(pr).overflow, w:e.getBoundingClientRect().width, vis:c.visibility, op:c.opacity, tabindex:e.getAttribute('tabindex'), ariahidden:!!e.closest('[aria-hidden=true]'), hidden:!!e.closest('[hidden]')})}));
  // Autres vues: reach Courbes
  await p.locator('#subnav >> text=Autres vues').scrollIntoViewIfNeeded().catch(()=>{}); await p.locator('#subnav >> text=Autres vues').tap().catch(e=>console.log('no tap',e.message.slice(0,60))); await sl(800); await p.screenshot({path:'shots/r-autres-vues.png'}); console.log(await p.evaluate(()=>(document.querySelector('.menu,.dlg')||{innerText:'rien'}).innerText.replace(/\n+/g,' | ').slice(0,200)));
  await b.close() })();
