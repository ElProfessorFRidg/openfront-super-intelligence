const { chromium } = require('playwright'); const sleep = ms => new Promise(r => setTimeout(r, ms)); const U='http://127.0.0.1:8802/',T='admin-token-0123456789abcdef';
(async()=>{const b=await chromium.launch();const c=await b.newContext({viewport:{width:390,height:844}});await c.addInitScript(t=>sessionStorage.setItem('ofsi_tok',t),T);const p=await c.newPage();
const ts=await (await fetch(U+'api/v1/tasks',{headers:{Authorization:'Bearer '+T}})).json();const f=ts.find(t=>t.status==='failed');
await p.goto(U+'#/taches/'+f.id);await p.waitForSelector('.drawer [data-do=retry]');await sleep(500);await p.click('.drawer [data-do=retry]');await sleep(1500);
const g=await (await fetch(U+'api/v1/tasks/'+f.id,{headers:{Authorization:'Bearer '+T}})).json();console.log('retry ->',g.status)
await b.close()})()
