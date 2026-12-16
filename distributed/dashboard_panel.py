"""Panneau « Calcul distribue » du tableau de bord local (ofsi/dashboard.py). Le tableau de bord reste en loopback : il interroge le coordinateur
CÔTÉ SERVEUR avec OFSI_COORD_URL / OFSI_COORD_TOKEN (le jeton n'est jamais envoye au navigateur). Sans configuration : « non configure »."""
import json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

HTML = """<div class="card" style="grid-column:1/-1"><h2>Calcul distribue (coordinateur VPS)</h2><div id="dist" class="na">chargement...</div></div>"""
JS = """async function distLoad(){try{const d=await (await fetch('/api/distributed')).json();const el=document.getElementById('dist');if(!el)return;
 if(d.error){el.textContent=d.error;return}const e=s=>String(s??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
 el.innerHTML=`<p><b>${d.workers.filter(w=>w.online).length}</b> machine(s) en ligne / ${d.workers.length} · taches ${e(JSON.stringify(d.tasks))} · <b>${d.attention}</b> intervention(s) requise(s) · <a href="${e(d.url)}" target="_blank" rel="noopener">supervision complete</a></p>`+
 d.workers.map(w=>`<div>${w.online?'●':'○'} <b>${e(w.name)}</b> ${e(w.hw.cores)} coeurs ${e(w.hw.ram_gb)} Go ${(w.hw.gpus||[]).map(g=>e(g.name)).join(',')||'sans GPU'} : ${w.task?e(w.task.kind+' '+w.task.id+' '+JSON.stringify(w.task.progress).slice(0,100)):'<span class=na>'+e(w.idle_reason||(w.paused?'pause':'inactive'))+'</span>'}</div>`).join('')+
 (d.blocked.length?'<p class=warn>Bloquees : '+d.blocked.map(b=>e(b.id+' ('+b.reason+')')).join(' ; ')+'</p>':'')}catch(x){}}
setInterval(distLoad,10000);distLoad();"""


def status():
    url, tok = os.environ.get("OFSI_COORD_URL", ""), os.environ.get("OFSI_COORD_TOKEN", "")
    if not url: return {"error": "non configure (definir OFSI_COORD_URL et OFSI_COORD_TOKEN avant de lancer le tableau de bord)"}
    from distributed.common.protocol import Client
    try: s = Client(url, tok, os.environ.get("OFSI_COORD_CA"), timeout=8).get("/api/v1/status"); s["url"] = url; return s
    except Exception as e: return {"error": f"coordinateur injoignable : {str(e)[:200]}"}
