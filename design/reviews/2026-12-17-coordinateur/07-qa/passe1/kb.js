const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const ctx=await b.newContext({ viewport: { width: 1280, height: 800 } }); const p = await ctx.newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(2000);
  await p.evaluate(()=>{location.hash='#/accueil'}); await sl(1200); await p.evaluate(()=>document.activeElement.blur());
  const stops=[]; for(let i=0;i<70;i++){await p.keyboard.press('Tab'); const t=await p.evaluate(()=>{const e=document.activeElement;return (e.tagName+':'+(e.getAttribute('aria-label')||e.textContent||e.id).trim().replace(/\s+/g,' ').slice(0,22))}); stops.push(t)}
  console.log(stops.join(' > '));
  console.log('idx Relancer', stops.findIndex(s=>/Relancer/.test(s))+1);
  await p.keyboard.press('Shift+Slash'); await sl(500); console.log('? Shift+/ →', await p.evaluate(()=>(document.querySelector('.dlg,.drawer,.pal')||{innerText:'rien'}).innerText.slice(0,100).replace(/\n+/g,' | ')));
  await p.keyboard.press('Escape'); await sl(400); await p.keyboard.type('?'); await sl(500); console.log('type ? →', await p.evaluate(()=>(document.querySelector('.dlg,.drawer,.pal')||{innerText:'rien'}).innerText.slice(0,100).replace(/\n+/g,' | ')));
  await p.keyboard.press('Escape'); await sl(400);
  // scrim focus
  for (const [tag,sel,act] of [['créer(rail)','#create',null]]) { await p.focus(sel); await p.keyboard.press('Enter'); await sl(700); console.log(tag,'ouvert', await p.locator('.dlg').count()); await p.mouse.click(1200,400); await sl(600); console.log(' après clic voile: ouvert', await p.locator('.dlg').count(), 'focus', await p.evaluate(()=>document.activeElement.tagName+'#'+document.activeElement.id)); }
  await p.focus('#create'); await p.keyboard.press('Enter'); await sl(700); await p.keyboard.press('Escape'); await sl(500); console.log('Échap focus', await p.evaluate(()=>document.activeElement.tagName+'#'+document.activeElement.id));
  // drawer by clicking a task row then veil
  await p.evaluate(()=>{location.hash='#/taches?g=all'}); await sl(1500); await p.locator('text=Entraînement PPO it5').first().click(); await sl(900); console.log('drawer', await p.locator('.drawer').count()); await p.mouse.click(300,400); await sl(700); console.log(' clic hors volet: drawer', await p.locator('.drawer').count(), 'focus', await p.evaluate(()=>document.activeElement.tagName+'.'+document.activeElement.className.slice(0,20)));
  await b.close() })();
