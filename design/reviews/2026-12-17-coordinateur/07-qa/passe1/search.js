const { chromium } = require('playwright'); const sl=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sl(1500);
  for (const q of ['Éval', 'eval', 'it5', 'lot', 'pause', 'Pause', 'machine', 'MSI', 'relancer', 'échec', 'echec', 'version', 'ea67', 'thème', 'journal']) { await p.click('#pal'); await sl(300); await p.keyboard.type(q); await sl(600);
    const t = await p.evaluate(() => { const e = document.querySelector('.pal, .palette, [role=listbox]') || document.querySelector('.dlg'); return e ? e.innerText.replace(/\n+/g, ' | ').slice(0, 260) : 'rien' }); console.log(JSON.stringify(q), '→', t); await p.keyboard.press('Escape'); await sl(300) }
  await b.close() })();
