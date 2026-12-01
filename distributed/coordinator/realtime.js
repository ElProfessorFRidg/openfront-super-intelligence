/* Console OpenFront SI : pages, WebSocket (snapshots + deltas, reprise par curseur, fraicheur), journaux en direct, alertes, notifications, palette de commandes, vues, diagnostics, PWA.
   Aucune dependance. Repli automatique : si le WebSocket est indisponible, l'ancien sondage HTTP continue (window.WSLIVE=false). Le jeton n'est jamais mis dans l'URL. */
(()=>{
'use strict';
const PAGES={accueil:'Accueil',taches:'Tâches',machines:'Machines',journaux:'Journaux',diagnostics:'Diagnostics',admin:'Administration'};
const LS={get(k,d){try{const v=localStorage.getItem(k);return v==null?d:JSON.parse(v)}catch{return d}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch{}}};
const $$=s=>[...document.querySelectorAll(s)];
let ws=null,wsTimer=null,backoff=1000,lastMsg=0,cursor=null,helloAt=0,serverSkew=null,rtt=null,pingN=0,pingAt=0,lastStatus=null,wasOpen=false,gTimer=null;
const state={page:'accueil',paused:false,rows:[],oldest:null,filters:{}};
window.WSLIVE=false;

/* ---------- pages ---------- */
function parseHash(){const h=location.hash.replace(/^#\/?/,'');const [path,q]=h.split('?');return {page:PAGES[path]?path:'accueil',params:new URLSearchParams(q||'')}}
function go(page,params){const q=params&&[...params].length?'?'+params:'';location.hash='#/'+page+q}
function route(){
 const {page,params}=parseHash();state.page=page;
 $$('[data-page]').forEach(s=>{if(s.id==='legacyJournal')return;s.hidden=!s.dataset.page.split(' ').includes(page)});
 $$('#pages a').forEach(a=>{if(a.dataset.nav===page)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
 document.title='OpenFront SI · '+PAGES[page];
 if(page==='journaux'){readFilters(params);loadLogs(true)}
 if(page==='diagnostics')runDiag();
 if(page==='accueil')loadAlerts();
}
addEventListener('hashchange',route);

/* ---------- fraicheur ---------- */
function setFresh(){
 const el=document.getElementById('fresh');if(!el)return;
 if(!navigator.onLine){el.className='chip off';el.textContent='Hors ligne';el.title='Aucune connexion réseau : dernier état connu affiché'}
 else if(window.WSLIVE){const s=Math.round((Date.now()-lastMsg)/1000);el.className='chip '+(s>25?'stale':'live');el.textContent=s>25?'Données anciennes ('+s+' s)':'● En direct';el.title='WebSocket actif · dernier message il y a '+s+' s'}
 else if(TOK){el.className='chip '+(navigator.onLine?'stale':'off');el.textContent=navigator.onLine?'Mode secours (sondage 5 s)':'Hors ligne';el.title='WebSocket indisponible : actualisation périodique'}
 const b=document.getElementById('logLive');if(b)b.textContent=window.WSLIVE&&!state.paused?'● direct':state.paused?'⏸ pause':'sondage';
 offlineBanner();
}
setInterval(setFresh,1000);addEventListener('online',setFresh);addEventListener('offline',setFresh);
function offlineBanner(){
 let b=document.getElementById('offlineBanner');const off=!navigator.onLine;
 if(!off){if(b)b.remove();return}
 const last=LS.get('ofsi-last',null);
 if(!b){b=document.createElement('div');b.id='offlineBanner';b.setAttribute('role','status');document.getElementById('app').prepend(b)}
 b.textContent='Hors ligne'+(last?' · dernier état connu il y a '+Math.round((Date.now()/1000-last.t)/60)+' min : '+last.summary:'')+' (consultation seule)';
}

/* ---------- WebSocket ---------- */
function wsURL(){return (location.protocol==='https:'?'wss://':'ws://')+location.host+'/api/v1/stream'}
function connect(){
 if(!TOK||ws)return;
 try{ws=new WebSocket(wsURL(),['ofsi.v1','bearer.'+TOK])}catch{ws=null;schedule();return}   // jeton non valide comme sous-protocole : repli sondage
 const mine=ws;
 ws.onopen=()=>{backoff=1000;lastMsg=Date.now();wasOpen=true};
 ws.onmessage=e=>{lastMsg=Date.now();let m;try{m=JSON.parse(e.data)}catch{return}handle(m)};
 ws.onclose=()=>{if(ws===mine){ws=null;window.WSLIVE=false;setFresh();if(TOK)schedule()}};
 ws.onerror=()=>{try{mine.close()}catch{}};
}
function schedule(){clearTimeout(wsTimer);const d=Math.min(30000,backoff)*(0.8+Math.random()*0.4);backoff=Math.min(30000,backoff*2);wsTimer=setTimeout(connect,d)}
function disconnect(){clearTimeout(wsTimer);window.WSLIVE=false;if(ws){const w=ws;ws=null;try{w.close()}catch{}}}
function send(o){if(ws&&ws.readyState===1)ws.send(JSON.stringify(o))}
let refreshT=null;function debouncedRefresh(){clearTimeout(refreshT);refreshT=setTimeout(()=>{refresh();loadAlerts()},400)}
function handle(m){
 if(m.type==='hello'){
  helloAt=Date.now();serverSkew=Date.now()/1000-m.t;cursor=m.cursor;window.WSLIVE=true;lastStatus=m.status;rememberStatus(m.status);
  initEvents(m.gap);debouncedRefresh();setFresh();
 }else if(m.type==='events'){
  cursor=m.cursor;ingest(m.events);
 }else if(m.type==='status'){
  lastStatus={...(lastStatus||{}),...m.changed};rememberStatus(lastStatus);debouncedRefresh();
 }else if(m.type==='pong'){
  if(m.n===pingN)rtt=Date.now()-pingAt;
 }
}
async function initEvents(gap){
 try{
  const data=await api('/api/v1/events?latest=1&limit=150');
  events=data.reverse();eventCursor=events.length?events.at(-1).seq:0;eventOnline=true;renderEvents();showEventState();
 }catch{}
}
function ingest(rows){
 if(!rows||!rows.length)return;
 events=[...events,...rows].slice(-500);eventCursor=rows.at(-1).seq;renderEvents();
 if(state.page==='journaux'&&!state.paused)appendLogs(rows);
 for(const r of rows)if(r.severity==='error'||r.type==='task_failed')notifyEvent(r);
}
function rememberStatus(s){
 if(!s)return;const on=(s.workers||[]).filter(w=>w.online).length,T=s.tasks||{};
 LS.set('ofsi-last',{t:Date.now()/1000,summary:on+'/'+(s.workers||[]).length+' machines en ligne · '+((T.running||0)+(T.leased||0))+' en cours · '+(T.failed||0)+' échouées'});
}

/* ---------- journaux en direct ---------- */
function readFilters(p){
 const f={level:p.get('level')||'',period:p.get('period')||'86400',type:p.get('type')||'',task:p.get('task')||'',worker:p.get('worker')||'',q:p.get('q')||''};
 state.filters=f;document.getElementById('lvl').value=f.level;document.getElementById('lper').value=f.period;document.getElementById('ltype').value=f.type;
 document.getElementById('ltask').value=f.task;document.getElementById('lworker').value=f.worker;document.getElementById('lq').value=f.q;
}
function formFilters(){return {level:lvl.value,period:lper.value,type:ltype.value.trim(),task:ltask.value.trim(),worker:lworker.value.trim(),q:lq.value.trim()}}
function filterParams(f){const p=new URLSearchParams();for(const [k,v] of Object.entries(f))if(v&&!(k==='period'&&v==='86400'))p.set(k,v);return p}
function apiQuery(f,extra){
 const p=new URLSearchParams();if(f.level)p.set('level',f.level);if(f.type)p.set('type',f.type);if(f.task)p.set('task',f.task);if(f.worker)p.set('worker',f.worker);if(f.q)p.set('q',f.q);
 if(f.period&&f.period!=='0')p.set('since',String(Date.now()/1000-Number(f.period)));for(const [k,v] of Object.entries(extra||{}))p.set(k,v);return p;
}
function matches(e,f){
 if(f.level){if(f.level==='error'){if(!(e.severity==='error'||e.type==='task_failed'))return false}else if(e.severity!==f.level)return false}
 if(f.type&&e.type!==f.type)return false;if(f.task&&e.task_id!==f.task)return false;if(f.worker&&e.worker_id!==f.worker)return false;
 if(f.q&&!(e.type+' '+JSON.stringify(e.data)+' '+(e.task_id||'')+' '+(e.worker_id||'')).toLowerCase().includes(f.q.toLowerCase()))return false;
 return true;
}
async function loadLogs(reset){
 if(!TOK)return;const f=state.filters;
 try{
  const r=await api('/api/v1/logs?'+apiQuery(f,{limit:'300'}));
  state.rows=r.events;state.oldest=r.first;renderLogs(reset);
 }catch(e){document.getElementById('lcount').textContent='Chargement impossible : '+e.message}
}
function sevClass(e){return e.severity==='error'||e.type==='task_failed'?'err':e.severity==='warning'?'warn':e.severity==='success'?'ok':''}
function logRow(e){
 const {error,...rest}=e.data||{};const det=[error,Object.keys(rest).length?JSON.stringify(rest):''].filter(Boolean).join('\n');
 const help=e.cause?`<div class="mut" style="margin-top:4px"><b>Cause probable :</b> ${esc(e.cause)}<br><b>Que faire :</b> ${esc(e.advice)}</div>`:'';
 return `<tr data-seq="${e.seq}"><td class="mut">${dateTime.format(new Date(e.t*1000))}</td><td class="${sevClass(e)}">${esc(e.severity)} · ${esc(e.type)}</td><td>${e.task_id?`<a href="#/taches" onclick="sel('${esc(e.task_id)}')">${esc(e.task_id)}</a>`:''}</td><td>${esc(e.worker_id)}</td><td>${esc(det)}${help}</td></tr>`;
}
function renderLogs(scrollEnd){
 const v=document.getElementById('lview'),body=document.getElementById('lrows');
 body.innerHTML=state.rows.map(logRow).join('')||'<tr><td colspan="5" class="mut">Aucun événement pour ces filtres.</td></tr>';
 document.getElementById('lcount').textContent=state.rows.length+' événement(s)';if(scrollEnd)v.scrollTop=v.scrollHeight;
}
function appendLogs(rows){
 const add=rows.filter(e=>matches(e,state.filters)&&!state.rows.some(r=>r.seq===e.seq));if(!add.length)return;
 const v=document.getElementById('lview'),follow=v.scrollHeight-v.scrollTop-v.clientHeight<40;
 state.rows=[...state.rows,...add].slice(-2000);renderLogs(false);if(follow)v.scrollTop=v.scrollHeight;
}
document.getElementById('logForm').onsubmit=e=>{e.preventDefault();go('journaux',filterParams(formFilters()))};
document.getElementById('lpause').onclick=()=>{state.paused=!state.paused;document.getElementById('lpause').textContent=state.paused?'Reprendre le direct':'Mettre en pause';if(!state.paused)loadLogs(true);setFresh()};
document.getElementById('lolder').onclick=async()=>{
 if(!state.oldest)return;const r=await api('/api/v1/logs?'+apiQuery(state.filters,{limit:'300',before:String(state.oldest)}));
 if(r.events.length){state.rows=[...r.events,...state.rows];state.oldest=r.first;renderLogs(false)}else document.getElementById('lcount').textContent='Début de l\'historique atteint.'
};
document.getElementById('lexport').onclick=async()=>{
 const r=await fetch('/api/v1/logs/export?'+apiQuery(state.filters,{limit:'20000'}),{headers:{Authorization:'Bearer '+TOK}});if(!r.ok)return;
 const a=document.createElement('a');a.href=URL.createObjectURL(await r.blob());a.download='ofsi-journal-expurge.jsonl';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
document.getElementById('llink').onclick=()=>copy(location.origin+'/#/journaux'+(filterParams(state.filters).toString()?'?'+filterParams(state.filters):''),'Lien copié.');
async function copy(text,msg){try{await navigator.clipboard.writeText(text)}catch{prompt('Copier :',text);return}toast(msg)}
function toast(m){const n=document.getElementById('consoleNotice');if(!n)return;n.hidden=false;n.textContent=m;clearTimeout(toast.t);toast.t=setTimeout(()=>n.hidden=true,4000)}

/* ---------- alertes + notifications ---------- */
let alertData=[];
const ack=()=>LS.get('ofsi-ack',{});
function visibleAlerts(){const a=ack(),now=Date.now()/1000;return alertData.filter(x=>!(a[x.key]&&a[x.key]>now))}
async function loadAlerts(){
 if(!TOK)return;
 try{const r=await api('/api/v1/alerts');alertData=r.alerts;renderAlerts();notifyAlerts()}catch{}
}
function renderAlerts(){
 const vis=visibleAlerts(),box=document.getElementById('alertList');
 box.innerHTML=vis.length?vis.map(a=>`<div class="alert-card ${esc(a.severity)}" data-key="${esc(a.key)}"><b>${esc(a.title)}</b>${a.count>1?` <span class="chip">${a.count}</span>`:''}<div>${esc(a.detail)}</div>${a.cause?`<div class="why"><b>Cause probable :</b> ${esc(a.cause)}</div>`:''}${a.advice?`<div class="why"><b>Que faire :</b> ${esc(a.advice)}</div>`:''}<div class="toolbar" style="margin-top:6px"><button data-snooze="3600" data-k="${esc(a.key)}">Reporter 1 h</button><button data-snooze="86400" data-k="${esc(a.key)}">Reporter 24 h</button></div></div>`).join(''):'<p class="mut">Aucune alerte active.</p>';
 const b=document.getElementById('bell');document.getElementById('bellN').textContent=vis.length;b.classList.toggle('has',vis.length>0);b.setAttribute('aria-label','Alertes : '+vis.length);
}
document.getElementById('alertList').onclick=e=>{const b=e.target.closest('button[data-snooze]');if(!b)return;const a=ack();a[b.dataset.k]=Date.now()/1000+Number(b.dataset.snooze);LS.set('ofsi-ack',a);renderAlerts()};
document.getElementById('bell').onclick=()=>go('accueil');
const COOLDOWN=1800;
function canNotify(){return 'Notification' in window&&Notification.permission==='granted'&&LS.get('ofsi-notif',false)}
function pushNotif(title,body,tag){
 if(!canNotify())return;
 const opts={body,tag,icon:'/icon.svg',badge:'/icon.svg'};
 navigator.serviceWorker&&navigator.serviceWorker.ready.then(r=>r.showNotification(title,opts)).catch(()=>{try{new Notification(title,opts)}catch{}});
}
function notifyAlerts(){
 if(!canNotify())return;const sent=LS.get('ofsi-notified',{}),now=Date.now()/1000;let ch=false;
 for(const a of visibleAlerts()){if(a.severity==='info')continue;if(!sent[a.key]||now-sent[a.key]>COOLDOWN){pushNotif(a.title,a.detail||a.advice,a.key);sent[a.key]=now;ch=true}}
 if(ch)LS.set('ofsi-notified',sent);
}
function notifyEvent(e){
 if(!canNotify())return;const sent=LS.get('ofsi-notified',{}),k='ev:'+e.type+':'+(e.task_id||''),now=Date.now()/1000;
 if(sent[k]&&now-sent[k]<COOLDOWN)return;sent[k]=now;LS.set('ofsi-notified',sent);pushNotif(e.type+(e.task_id?' · '+e.task_id:''),e.cause||'Voir les journaux.',k);
}
async function toggleNotif(){
 if(!('Notification' in window)){toast('Notifications non prises en charge par ce navigateur.');return}
 if(LS.get('ofsi-notif',false)){LS.set('ofsi-notif',false);toast('Notifications désactivées.');syncNotifBtn();return}
 const p=Notification.permission==='granted'?'granted':await Notification.requestPermission();
 if(p==='granted'){LS.set('ofsi-notif',true);toast('Notifications activées (cooldown 30 min par alerte).')}else toast('Autorisation refusée : modifiez-la dans les réglages du navigateur.');
 syncNotifBtn();
}
function syncNotifBtn(){document.getElementById('notifBtn').textContent=canNotify()?'Désactiver les notifications':'Activer les notifications'}
document.getElementById('notifBtn').onclick=toggleNotif;

/* ---------- diagnostics ---------- */
let lastDiag=null;
async function runDiag(){
 const box=document.getElementById('diagList');box.innerHTML='<p class="mut">Tests en cours…</p>';
 const items=[];const add=(name,ok,level,detail,advice)=>items.push({name,ok,level:ok?'ok':level,detail,advice:advice||''});
 let server=null;try{server=await api('/api/v1/diagnostics')}catch(e){add('serveur',false,'error','diagnostic serveur indisponible : '+e.message,'Vérifier la connexion au VPS (OFSI-Connect) et le jeton.')}
 if(server)items.push(...server.items.map(i=>({...i,name:'serveur · '+i.name})));
 pingN++;pingAt=Date.now();send({op:'ping',n:pingN});await new Promise(r=>setTimeout(r,600));
 add('websocket',window.WSLIVE,'warning',window.WSLIVE?'actif'+(rtt!=null?' · aller-retour '+rtt+' ms':''):'inactif : mode sondage','Un proxy peut bloquer WebSocket ; la console reste utilisable en mode secours.');
 if(serverSkew!=null)add('horloge_navigateur',Math.abs(serverSkew)<120,'warning','écart avec le serveur : '+Math.round(serverSkew)+' s','Resynchroniser l\'heure de cet appareil.');
 add('reseau_navigateur',navigator.onLine,'error',navigator.onLine?'en ligne':'hors ligne','Vérifier la connexion.');
 add('notifications',canNotify(),'info',('Notification' in window)?(canNotify()?'activées':'permission : '+Notification.permission):'non prises en charge','Bouton « Activer les notifications » (page Accueil).');
 add('application_installable',!!(navigator.serviceWorker&&navigator.serviceWorker.controller),'info',navigator.serviceWorker&&navigator.serviceWorker.controller?'service worker actif (PWA)':'service worker non actif','HTTPS requis pour installer la PWA.');
 add('role',true,'info',document.body.dataset.write==='true'?'administrateur (écriture)':'lecture seule');
 lastDiag={t:new Date().toISOString(),items};
 box.innerHTML=items.map(i=>`<div class="diag-item"><b class="${i.ok?'ok':i.level==='error'?'err':i.level==='warning'?'warn':'mut'}">${i.ok?'✔':i.level==='error'?'✖':i.level==='warning'?'▲':'ℹ'} ${esc(i.name)}</b><span>${esc(i.detail)}${!i.ok&&i.advice?`<br><span class="mut">→ ${esc(i.advice)}</span>`:''}</span></div>`).join('');
}
document.getElementById('diagRun').onclick=runDiag;
document.getElementById('diagCopy').onclick=()=>lastDiag&&copy(JSON.stringify(lastDiag,null,1),'Rapport copié (aucun jeton dedans).');

/* ---------- vues, palette, raccourcis ---------- */
const views=()=>LS.get('ofsi-views',[]);
function saveView(){const name=prompt('Nom de la vue (page + filtres actuels) :');if(!name)return;LS.set('ofsi-views',[...views().filter(v=>v.name!==name),{name,hash:location.hash||'#/accueil'}])}
function commands(){
 const c=[];for(const [k,l] of Object.entries(PAGES))c.push({label:'Aller à : '+l,run:()=>go(k)});
 c.push({label:'Actualiser maintenant',run:()=>{refresh();loadAlerts()}},{label:'Basculer le thème clair/sombre',run:()=>{const t=document.getElementById('theme');t.value=document.documentElement.dataset.theme==='dark'?'light':'dark';t.onchange()}},
  {label:(canNotify()?'Désactiver':'Activer')+' les notifications',run:toggleNotif},{label:'Copier le lien de cette vue',run:()=>copy(location.href,'Lien copié.')},{label:'Enregistrer cette vue…',run:saveView},
  {label:'Exporter le journal (JSONL expurgé)',run:()=>{go('journaux');setTimeout(()=>document.getElementById('lexport').click(),300)}},{label:'Erreurs des dernières 24 h',run:()=>go('journaux',new URLSearchParams({level:'error'}))},
  {label:'Afficher les raccourcis',run:()=>document.getElementById('helpDlg').showModal()},{label:'Se déconnecter',run:()=>logout()});
 if(document.body.dataset.write==='true')c.push({label:'Créer une tâche…',run:()=>document.getElementById('newTask').click()},{label:'Ajouter un ordinateur…',run:()=>newMachine()});
 if(deferredInstall)c.push({label:'Installer l\'application',run:()=>deferredInstall.prompt()});
 for(const v of views()){c.push({label:'Vue : '+v.name,run:()=>{location.hash=v.hash}});c.push({label:'Supprimer la vue : '+v.name,run:()=>LS.set('ofsi-views',views().filter(x=>x.name!==v.name))})}
 return c;
}
let palSel=0,palItems=[];
function palRender(){
 const q=palQ.value.toLowerCase().trim();palItems=commands().filter(c=>c.label.toLowerCase().includes(q));palSel=Math.min(palSel,Math.max(0,palItems.length-1));
 palList.innerHTML=palItems.map((c,i)=>`<li role="option" data-i="${i}" aria-selected="${i===palSel}">${esc(c.label)}</li>`).join('')||'<li class="mut">Aucune commande.</li>';
}
function palOpen(){if(!document.getElementById('app').hidden){palQ.value='';palSel=0;palRender();palette.showModal();palQ.focus()}}
function palRun(i){const c=palItems[i];if(!c)return;palette.close();setTimeout(c.run,0)}
palQ.oninput=()=>{palSel=0;palRender()};
palQ.onkeydown=e=>{if(e.key==='ArrowDown'){palSel=Math.min(palItems.length-1,palSel+1);palRender();e.preventDefault()}else if(e.key==='ArrowUp'){palSel=Math.max(0,palSel-1);palRender();e.preventDefault()}else if(e.key==='Enter'){palRun(palSel);e.preventDefault()}};
palList.onclick=e=>{const li=e.target.closest('li[data-i]');if(li)palRun(+li.dataset.i)};
document.getElementById('palBtn').onclick=palOpen;
addEventListener('keydown',e=>{
 const tag=(e.target.tagName||'').toLowerCase(),typing=['input','textarea','select'].includes(tag)||e.target.isContentEditable;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();palOpen();return}
 if(typing||e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.key==='?'){document.getElementById('helpDlg').showModal();return}
 if(e.key==='/'){e.preventDefault();go('journaux');setTimeout(()=>document.getElementById('lq').focus(),150);return}
 if(gTimer){clearTimeout(gTimer);gTimer=null;const m={a:'accueil',t:'taches',m:'machines',j:'journaux',d:'diagnostics',x:'admin'}[e.key];if(m)go(m);return}
 if(e.key==='g'){gTimer=setTimeout(()=>gTimer=null,1200)}
});

/* ---------- PWA ---------- */
let deferredInstall=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferredInstall=e});
if('serviceWorker' in navigator&&(location.protocol==='https:'||location.hostname==='localhost'||location.hostname==='127.0.0.1'))navigator.serviceWorker.register('/sw.js').catch(()=>{});

/* ---------- cycle de vie ---------- */
const _boot=window.boot;window.boot=function(){_boot();route();connect();syncNotifBtn()};
const _logout=window.logout;window.logout=function(){disconnect();_logout()};
setInterval(()=>{if(window.WSLIVE){refresh();loadAlerts()}},30000);          // filet de securite si un delta est perdu
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&TOK){if(!ws)connect();debouncedRefresh()}});
route();if(TOK)connect();
window.OFSI_RT={go,state,route,ws:()=>ws};
})();
