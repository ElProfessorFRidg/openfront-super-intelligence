const { chromium } = require('playwright');
const U='http://127.0.0.1:8791/', T='admin-token-0123456789abcdef'; const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  const [w,h,theme,dir]=[+process.argv[2],+process.argv[3],process.argv[4],process.argv[5]];
  const b=await chromium.launch(); const errs=[];
  const ctx=await b.newContext({viewport:{width:w,height:h},deviceScaleFactor:1,isMobile:w<700,hasTouch:w<700,colorScheme:theme==='light'?'light':'dark'});
  await ctx.addInitScript(([t,th])=>{sessionStorage.setItem('ofsi_tok',t);localStorage.setItem('ofsi-theme',JSON.stringify(th))},[T,theme]);
  const p=await ctx.newPage(); p.on('pageerror',e=>errs.push('PAGEERR '+e.message)); p.on('console',m=>{if(m.type()==='error')errs.push('CONSOLE '+m.text())});
  await p.goto(U+'#/taches?g=all'); await p.waitForSelector('#app:not([hidden])'); await sleep(1500);
  const shot=async n=>{await sleep(700); await p.screenshot({path:`${dir}/st-${n}-${w}-${theme}.png`})};
  await p.click('tr.rw >> nth=3'); await p.waitForSelector('.drawer'); await shot('tiroir'); await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(()=>location.hash='#/machines'); await sleep(1500); await p.click('.pc [data-act=pc-menu] >> nth=0'); await shot('menu'); await p.keyboard.press('Escape');
  await p.click(w<900?'#fab':'#create'); await shot('creer');
  await p.click('[data-c=task]'); await p.waitForSelector('#mk'); await shot('creer-tache'); await p.keyboard.press('Escape'); await sleep(300);
  await p.click('#pal'); await sleep(300); await p.keyboard.type('mach'); await shot('recherche'); await p.keyboard.press('Escape');
  await p.evaluate(()=>location.hash='#/plus'); await sleep(500); await shot('plus');
  await p.evaluate(()=>location.hash='#/preferences'); await sleep(600); await shot('prefs');
  console.log(JSON.stringify(errs)); await b.close();
})();
