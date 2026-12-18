const { chromium, sleep, fresh, Sess } = require('./lib'); const PORT = 8792;
(async () => { const b = await chromium.launch(); await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: 1280, h: 800 });
  let n = 0, ok = false, seq = []; for (; n < 40; n++) { await p.keyboard.press('Tab'); const t = await p.evaluate(() => { const e = document.activeElement; return (e.getAttribute('aria-label') || e.textContent || e.id || e.tagName).trim().replace(/\s+/g, ' ').slice(0, 28) }); seq.push(t); if (/^Relancer$/.test(t)) { ok = true; break } }
  console.log('Tab jusqu’à Relancer :', ok, 'après', n + 1, 'Tab'); console.log(seq.join(' > '));
  const of = await p.evaluate(() => { const e = document.activeElement, cs = getComputedStyle(e); return cs.outlineStyle + ' ' + cs.outlineWidth + ' ' + cs.outlineColor + ' | ' + cs.boxShadow.slice(0, 80) }); console.log('focus', of);
  await p.keyboard.press('Enter'); await sleep(2500); console.log('après Entrée au clavier: verdict', await S.vN(), 'échouées', (await S.api('/api/v1/status')).tasks.failed || 0, 'focus', await p.evaluate(() => document.activeElement.textContent.trim().slice(0, 30)));
  await p.evaluate(() => document.activeElement.blur()); await p.mouse.click(700, 60); await p.keyboard.press('Shift+Slash'); await sleep(600); console.log('? ouvre l’aide :', await p.locator('.dlg h2').allInnerTexts()); await p.keyboard.press('Escape'); await sleep(300);
  await p.keyboard.press('?'); await sleep(600); console.log('? (touche directe) :', await p.locator('.dlg h2').allInnerTexts());
  await b.close(); })().catch(e => { console.log('FATAL', e.message.split('\n')[0]) });
