"""Tableau de bord local (loopback uniquement). Affiche UNIQUEMENT des donnees reelles lues dans runs/ et benchmarks/.
Controles : fichiers STOP/PAUSE dans runs/<nom>/ (noms valides par liste blanche, aucune commande arbitraire)."""
import json, re, sys, shutil, pathlib, argparse, time, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
NAME_RE = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
START = time.time()

PAGE = r"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>OpenFront SI - tableau de bord</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#10151d">
<style>
:root{color-scheme:dark;--bg:#10151d;--panel:#171f2b;--control:#101722;--ink:#edf3fa;--muted:#aebcd0;--line:#303e50;--edge:#596b80;--accent:#75e1bf;--warn:#ffd188}
body{font:14px/1.45 system-ui,sans-serif;margin:0;background:var(--bg);color:var(--ink)}
header{padding:16px 20px;background:var(--panel);display:flex;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:20px;margin:0} main{padding:16px 20px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:14px}
.card{min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px} .card h2{font-size:15px;margin:0 0 8px}
.kv{display:grid;grid-template-columns:auto 1fr;gap:2px 12px} .kv b{color:var(--muted);font-weight:500}
button,select{font:inherit;min-height:34px;background:var(--control);color:var(--ink);border:1px solid var(--edge);border-radius:7px;padding:5px 9px;cursor:pointer}
button:hover:enabled{border-color:var(--accent)} button:disabled{opacity:.55;cursor:default}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px} a{color:#a2ceff}
canvas{width:100%;height:150px;background:var(--control);border-radius:4px} #rpCanvas{max-width:100%;object-fit:contain}
.warn{color:var(--warn)}.na{color:var(--muted)} table{border-collapse:collapse;width:100%} td,th{padding:3px 6px;border-bottom:1px solid var(--line);text-align:right} th:first-child,td:first-child{text-align:left}
.journal{grid-column:1/-1}.toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
#trainLog{box-sizing:border-box;width:100%;min-height:180px;margin-top:10px;padding:10px;background:var(--control);color:var(--ink);border:1px solid var(--edge);border-radius:7px;font:13px/1.5 ui-monospace,Consolas,monospace;resize:vertical}
progress{accent-color:var(--accent);width:100%;margin-top:8px}
</style>
<header><h1>OpenFront Super Intelligence - local</h1>
<label>Run <select id="run"></select></label>
<button onclick="ctl('pause')">Suspendre</button><button onclick="ctl('resume')">Reprendre</button>
<button onclick="if(confirm('Arreter proprement (checkpoint sauvegarde) ?'))ctl('stop')">Arreter proprement</button>
<span id="status" class="na"></span><span id="banner" style="margin-left:auto;font-weight:600"></span></header>
<main>
<div class="card"><h2>État de l’entraînement</h2><div class="kv" id="state"></div><progress id="trainProgress" aria-label="Mises à jour effectuées" hidden></progress></div>
<section class="card journal"><h2>Journal de l’entraînement</h2>
<div class="toolbar"><label>Sortie <select id="trainLogFilter"><option value="out">Sortie standard</option><option value="err">Erreurs</option></select></label>
<button id="trainLogPause" type="button">Mettre en pause</button><button id="trainLogCopy" type="button" disabled>Copier la vue</button>
<button id="trainLogErrors" type="button" disabled>Copier les erreurs</button><span id="trainLogState" class="na"></span></div>
<textarea id="trainLog" readonly wrap="soft" aria-label="Journal de l’entraînement"></textarea>
<p id="trainLogNote" class="na" role="status"></p></section>
<div class="card"><h2>Taux de victoire (200 derniers episodes) - entrainement</h2><canvas id="c_wr"></canvas></div>
<div class="card"><h2>Retour moyen (200 derniers)</h2><canvas id="c_ret"></canvas></div>
<div class="card"><h2>Progression vers le seuil de victoire (200 derniers, 1.0 = victoire)</h2><canvas id="c_prog"></canvas></div>
<div class="card"><h2>Entropie de la politique</h2><canvas id="c_ent"></canvas></div>
<div class="card"><h2>Decisions / s (debit)</h2><canvas id="c_fps"></canvas></div>
<div class="card"><h2>Curriculum (etape courante)</h2><canvas id="c_stage"></canvas><div id="cur" class="na"></div></div>
<div class="card"><h2>Distribution des actions (derniere mise a jour)</h2><div id="acts"></div></div>
<div class="card"><h2>Benchmarks mesures</h2><div id="bench" class="na">aucun</div></div>
<div class="card" style="grid-column:1/-1"><h2>Visualiseur de parties (rejeu enregistre)</h2>
<div><select id="rp"></select> <button id="rpPlay">Lecture</button> <input id="rpSlider" type="range" min="0" max="0" value="0" style="width:40%"> <span id="rpInfo" class="na">aucun rejeu</span></div>
<canvas id="rpCanvas" width="480" height="480" style="width:480px;height:480px;image-rendering:pixelated;margin-top:6px"></canvas>
<div class="na" id="rpLegend">gris fonce = mer · gris = terre neutre · <span style="color:#4ade80">vert = moi</span> · <span style="color:#60a5fa">bleu = allie</span> · <span style="color:#f87171">rouge = ennemi</span></div></div>
<div class="card"><h2>Notifications</h2><div id="notifs" class="na">aucune</div></div>
<!--DIST-->
<div class="card"><h2>Materiel</h2><div class="kv" id="hw"></div></div>
</main>
<script>
const $=id=>document.getElementById(id); let run=null;
const ACT2=["STOP","Attaque terre neutre","Attaque joueur","Bateau (invasion)","Build City","Build Port","Build Defense Post","Build Factory","Build SAM","Build Silo","Upgrade","Bombe atomique","Bombe H","MIRV","Build Warship","Deplacer warships","Annuler attaque","Annuler bateau","Supprimer unite","Alliance: demande","Alliance: rejet","Alliance: prolongation","Alliance: rupture","Cibler joueur","Don d'or","Don de troupes","Embargo ON","Embargo OFF","Embargo global ON","Embargo global OFF","Spawn","Emoji"];
const ACT=["noop","expand",...[0,1,2,3,4,5].map(i=>"attaque v"+i),"build City","build Port","build DefensePost","build Factory","build SAM","build Warship",...[0,1,2,3,4,5].map(i=>"alliance v"+i)];
function draw(id,xs,ys,color){const c=$(id),d=c.getContext('2d');c.width=c.clientWidth*2;c.height=300;d.clearRect(0,0,c.width,c.height);
 const v=ys.map((y,i)=>[xs[i],y]).filter(p=>p[1]!==null&&p[1]!==undefined);if(v.length<2){d.fillStyle='#7b8794';d.font='22px sans-serif';d.fillText('pas encore de donnees',20,60);return}
 const x0=v[0][0],x1=v[v.length-1][0],ymin=Math.min(...v.map(p=>p[1])),ymax=Math.max(...v.map(p=>p[1])),sp=(ymax-ymin)||1;
 d.strokeStyle=color;d.lineWidth=3;d.beginPath();v.forEach((p,i)=>{const X=(p[0]-x0)/((x1-x0)||1)*(c.width-70)+60,Y=c.height-20-(p[1]-ymin)/sp*(c.height-50);i?d.lineTo(X,Y):d.moveTo(X,Y)});d.stroke();
 d.fillStyle='#9fb3c8';d.font='22px sans-serif';d.fillText(ymax.toPrecision(3),2,28);d.fillText(ymin.toPrecision(3),2,c.height-22);}
async function ctl(a){if(!run)return;const r=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run,action:a})});$('status').textContent=(await r.json()).msg}
async function refresh(){
 const runs=await (await fetch('/api/runs')).json(); const sel=$('run'); if(!sel.options.length||sel.options.length!==runs.length){sel.innerHTML=runs.map(r=>`<option>${r}</option>`).join('')} if(!run&&runs.length){run=sel.value=runs[0]} run=sel.value||run;
 if(run){const m=await (await fetch('/api/metrics?run='+run+'&n=400')).json(); const last=m.rows[m.rows.length-1];
  const progress=$('trainProgress');
  progress.hidden=!last || !m.target_updates || last.update>m.target_updates;
  if(!progress.hidden){progress.max=m.target_updates;progress.value=last.update;}
  if(last){const xs=m.rows.map(r=>r.env_steps);
   $('state').innerHTML=`<b>Etat</b><span>${m.state}</span><b>Update</b><span>${last.update}</span><b>Decisions cumulees</b><span>${last.env_steps}</span><b>Temps d'entrainement</b><span>${(last.t_total_s/3600).toFixed(2)} h</span><b>Debit</b><span>${last.decisions_per_s} decisions/s</span><b>Etape curriculum</b><span>${last.stage}</span><b>Win rate (200 derniers)</b><span>${last.recent200_winrate===null?'n/a':(last.recent200_winrate*100).toFixed(1)+' %'}</span><b>Actions inexecutables (candidat perime)</b><span>${(((last.invalid_exec_frac??last.invalid_build_exec_frac)||0)*100).toFixed(1)} %</span><b>Dernier checkpoint</b><span>${m.ckpt||'aucun'}</span>`;
   draw('c_wr',xs,m.rows.map(r=>r.recent200_winrate),'#4ade80');draw('c_ret',xs,m.rows.map(r=>r.recent200_mean_return),'#60a5fa');draw('c_prog',xs,m.rows.map(r=>r.recent200_progress??null),'#34d399');draw('c_ent',xs,m.rows.map(r=>r.entropy),'#f472b6');draw('c_fps',xs,m.rows.map(r=>r.decisions_per_s),'#fbbf24');draw('c_stage',xs,m.rows.map(r=>r.stage),'#c084fc');
   $('cur').textContent=m.curriculum_log.length?m.curriculum_log.map(c=>`update ${c.update}: etape ${c.from} -> ${c.to} (winrate ${(c.winrate*100).toFixed(0)} % sur ${c.n})`).join(' | '):'aucune montee d\'etape pour l\'instant';
   const H=last.type_hist||last.action_hist, L=last.type_hist?ACT2:ACT; $('acts').innerHTML='<table>'+H.map((p,i)=>`<tr><td>${L[i]||i}</td><td>${(p*100).toFixed(1)} %</td></tr>`).join('')+'</table>';
  } else $('state').innerHTML='<b>Etat</b><span class="na">aucune mesure encore</span>'}
 const b=await (await fetch('/api/benchmarks')).json(); $('bench').innerHTML=b.length?b.map(x=>`<div><b>${x.file}</b><br><span class="na">${x.summary}</span></div>`).join(''):'aucun';
 const st=await (await fetch('/api/status')).json(); const bn=$('banner'); bn.textContent=st.banner; bn.style.color=st.level==='success'?'#4ade80':st.level==='warning'?'#f0b429':'#60a5fa';
 const nt=await (await fetch('/api/notifications')).json(); $('notifs').innerHTML=nt.length?nt.map(n=>`<div class="${n.level==='error'||n.level==='warning'?'warn':''}"><b>${n.t}</b> ${n.title}<br><span class="na">${n.detail}</span></div>`).join(''):'aucune';
 const h=await (await fetch('/api/hardware')).json(); $('hw').innerHTML=Object.entries(h).map(([k,v])=>`<b>${k}</b><span class="${String(v).startsWith('non')?'warn':''}">${v}</span>`).join('');}
let RP=null,rpTimer=null;const COL={'0':'#0b1d2e','1':'#4b5563','2':'#4ade80','3':'#60a5fa','4':'#f87171'};
function rpDraw(i){if(!RP)return;const f=RP.frames[i],c=$('rpCanvas'),d=c.getContext('2d'),w=RP.gw,h=RP.gh,cw=c.width/w,ch=c.height/h;for(let y=0;y<h;y++)for(let x=0;x<w;x++){d.fillStyle=COL[f.grid[y*w+x]]||'#000';d.fillRect(Math.floor(x*cw),Math.floor(y*ch),Math.ceil(cw),Math.ceil(ch))}
 $('rpInfo').textContent=`image ${i+1}/${RP.frames.length} · tick ${f.tick} · tuiles ${f.tiles} · troupes ${f.troops} · or ${f.gold} · adversaires vivants ${f.others} · actions : ${f.actions.join(', ')||'-'} · issue : ${RP.end}`}
async function rpLoad(n){if(!n)return;RP=await (await fetch('/api/replay?name='+encodeURIComponent(n))).json();const sl=$('rpSlider');sl.max=RP.frames.length-1;sl.value=0;rpDraw(0)}
async function rpList(){const l=await (await fetch('/api/replays')).json();const sel=$('rp');if(sel.options.length!==l.length){sel.innerHTML=l.map(r=>`<option>${r.name}</option>`).join('');if(l.length)rpLoad(sel.value)}}
$('rp').onchange=e=>rpLoad(e.target.value);$('rpSlider').oninput=e=>rpDraw(+e.target.value);
$('rpPlay').onclick=()=>{if(rpTimer){clearInterval(rpTimer);rpTimer=null;$('rpPlay').textContent='Lecture';return}$('rpPlay').textContent='Pause';rpTimer=setInterval(()=>{const sl=$('rpSlider');if(!RP||+sl.value>=+sl.max){clearInterval(rpTimer);rpTimer=null;$('rpPlay').textContent='Lecture';return}sl.value=+sl.value+1;rpDraw(+sl.value)},80)};
let trainLogPaused=false, trainLogReading=false, trainLogContent={out:'',err:''};
function renderTrainingLog() {
 const output=$('trainLog'), key=$('trainLogFilter').value, content=trainLogContent[key]||'';
 if(output.value!==content){
  const top=output.scrollTop, following=output.scrollHeight-top-output.clientHeight<32;
  output.value=content;
  output.scrollTop=following?output.scrollHeight:top;
 }
 output.placeholder=run?'Aucune ligne disponible pour cette sortie.':'Aucun entraînement sélectionné.';
 $('trainLogCopy').disabled=!content;
 $('trainLogErrors').disabled=!trainLogContent.err;
}
async function pollTrainingLog() {
 if(!run||trainLogPaused||trainLogReading)return;
 const expected=run;
 trainLogReading=true;
 try{
  const response=await fetch('/api/training/logs?run='+encodeURIComponent(expected),{cache:'no-store'});
  if(!response.ok)throw Error();
  const data=await response.json();
  if(run!==expected||trainLogPaused)return;
  trainLogContent=data;
  renderTrainingLog();
  $('trainLogState').textContent='En direct';
 }catch{if(run===expected&&!trainLogPaused)$('trainLogState').textContent='Journal indisponible';}
 finally{trainLogReading=false;}
}
$('trainLogPause').onclick=()=>{
 trainLogPaused=!trainLogPaused;
 $('trainLogPause').textContent=trainLogPaused?'Reprendre le direct':'Mettre en pause';
 $('trainLogState').textContent=trainLogPaused?'En pause':'Connexion…';
 if(!trainLogPaused)pollTrainingLog();
};
$('trainLogFilter').onchange=renderTrainingLog;
async function copyTrainingLog(key){
 const content=trainLogContent[key];
 if(!content)return;
 try{
  if(!navigator.clipboard)throw Error();
  await navigator.clipboard.writeText(content);
  $('trainLogNote').textContent='Journal copié.';
 }catch{
  $('trainLogFilter').value=key;
  renderTrainingLog();$('trainLog').select();
  $('trainLogNote').textContent='Sélection prête à copier avec Ctrl+C.';
 }
}
$('trainLogCopy').onclick=()=>copyTrainingLog($('trainLogFilter').value);
$('trainLogErrors').onclick=()=>copyTrainingLog('err');
rpList();refresh().then(pollTrainingLog);setInterval(refresh,3000);setInterval(pollTrainingLog,1250);
$('run').onchange=e=>{
 run=e.target.value;trainLogContent={out:'',err:''};renderTrainingLog();
 $('trainLogNote').textContent='';refresh();pollTrainingLog();
};
</script></html>"""
try:                                                    # panneau du calcul distribue (distributed/dashboard_panel.py), sans effet si le dossier est absent
    from distributed import dashboard_panel as _dp
    PAGE = PAGE.replace("<!--DIST-->", _dp.HTML).replace("</script></html>", _dp.JS + "</script></html>")
except ImportError: pass


def read_metrics(run, n):
    f = RUNS / run / "metrics.jsonl"
    rows = []
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines()[-n:]:
            try: rows.append(json.loads(line))
            except Exception: pass
    return rows


def run_state(run):
    d = RUNS / run
    if (d / "STOP").exists(): return "arret demande"
    if (d / "PAUSE").exists(): return "suspendu"
    f = d / "metrics.jsonl"
    if f.exists() and time.time() - f.stat().st_mtime < 120: return "en cours"
    return "inactif"


def training_log(run, suffix):
    path = ROOT / f"runs_{run}.{suffix}"
    try:
        if path.is_symlink() or not path.is_file():
            return ""
        with path.open("rb") as stream:
            end = stream.seek(0, os.SEEK_END)
            stream.seek(max(0, end - 65536))
            data = stream.read(65536)
        if end > 65536 and b"\n" in data:
            data = data.split(b"\n", 1)[1]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype + "; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path == "/": return self._send(200, PAGE, "text/html")
        if u.path == "/api/runs": return self._send(200, json.dumps([p.name for p in sorted((p for p in RUNS.iterdir() if p.is_dir() and not p.name.startswith("_") and ((p / "metrics.jsonl").exists() or (p / "ckpt_latest.pt").exists())), key=lambda p: -max((f.stat().st_mtime for f in (p / "metrics.jsonl", p / "ckpt_latest.pt") if f.exists()), default=0))] if RUNS.exists() else []))
        if u.path == "/api/training/logs":
            if self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
                return self._send(403, '{"error":"adresse locale attendue"}')
            run = q.get("run", [""])[0]
            if not NAME_RE.fullmatch(run):
                return self._send(400, '{"error":"nom invalide"}')
            return self._send(200, json.dumps({"out": training_log(run, "log"), "err": training_log(run, "err")}))
        if u.path == "/api/metrics":
            run = q.get("run", [""])[0]
            if not NAME_RE.match(run): return self._send(400, '{"error":"nom invalide"}')
            ck = RUNS / run / "ckpt_latest.pt"
            try:
                target = json.loads((RUNS / run / "config.json").read_text(encoding="utf-8")).get("args", {}).get("updates")
            except (OSError, ValueError, AttributeError):
                target = None
            cur = []
            if ck.exists():
                try:
                    import torch; cur = torch.load(ck, weights_only=False, map_location="cpu").get("cur_log", [])
                except Exception: cur = []
            return self._send(200, json.dumps({"rows": read_metrics(run, int(q.get("n", ["400"])[0])), "state": run_state(run), "curriculum_log": cur,
                                               "target_updates": target if type(target) is int and target > 0 else None,
                                               "ckpt": (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ck.stat().st_mtime)) if ck.exists() else None)}))
        if u.path == "/api/benchmarks":
            out = []
            for f in sorted((ROOT / "benchmarks").glob("*.json")):
                try:
                    j = json.loads(f.read_text(encoding="utf-8")); rep = j.get("report", j)
                    s = rep.get("runs") and ", ".join(f"{r['envs']} envs: {r['agg_ticks_per_s']} t/s" for r in rep["runs"]) or (f"{rep.get('games_total')} parties, {rep.get('games_per_hour')}/h" if "games_total" in rep else "")
                    out.append({"file": f.name, "summary": s})
                except Exception: out.append({"file": f.name, "summary": "illisible"})
            return self._send(200, json.dumps(out))
        if u.path == "/api/replays":
            d = RUNS / "_replays"; out = []
            for f in sorted(d.glob("*.json")) if d.exists() else []:
                try: j = json.loads(f.read_text(encoding="utf-8")); out.append({"name": f.stem, "end": j["end"], "frames": len(j["frames"]), "agent": j["agent"], "map": j["cfg"]["map"]})
                except Exception: pass
            return self._send(200, json.dumps(out))
        if u.path == "/api/replay":
            name = q.get("name", [""])[0]
            if not NAME_RE.match(name) or not (RUNS / "_replays" / f"{name}.json").exists(): return self._send(404, '{"error":"rejeu introuvable"}')
            return self._send(200, (RUNS / "_replays" / f"{name}.json").read_text(encoding="utf-8"))
        if u.path == "/api/status":
            from ofsi import notify; notify.scan(); return self._send(200, json.dumps(notify.status(), ensure_ascii=False))
        if u.path == "/api/notifications":
            from ofsi import notify; return self._send(200, json.dumps(notify.read(30), ensure_ascii=False))
        if u.path == "/api/distributed":
            from distributed import dashboard_panel; return self._send(200, json.dumps(dashboard_panel.status(), ensure_ascii=False))
        if u.path == "/api/hardware":
            du = shutil.disk_usage(ROOT)
            return self._send(200, json.dumps({"CPU logiques": os.cpu_count(), "Disque libre": f"{du.free / 2**30:.1f} Go", "GPU CUDA": "non disponible (cuInit=100, aucun peripherique)",
                                               "Temperatures": "non mesurees", "RAM/VRAM": "non mesurees par le tableau de bord"}))
        self._send(404, '{"error":"introuvable"}')
    def do_POST(self):
        if self.path != "/api/control": return self._send(404, '{"error":"introuvable"}')
        try: body = json.loads(self.rfile.read(min(4096, int(self.headers.get("Content-Length", "0")))))
        except Exception: return self._send(400, '{"msg":"json invalide"}')
        run, act = str(body.get("run", "")), str(body.get("action", ""))
        if not NAME_RE.match(run) or not (RUNS / run).is_dir() or act not in ("stop", "pause", "resume"): return self._send(400, '{"msg":"parametres invalides"}')
        d = RUNS / run
        if act == "stop": (d / "STOP").write_text("1"); msg = "arret propre demande (checkpoint sauvegarde a la fin de la mise a jour)"
        elif act == "pause": (d / "PAUSE").write_text("1"); msg = "suspendu"
        else:
            (d / "PAUSE").unlink(missing_ok=True); msg = "repris"
        self._send(200, json.dumps({"msg": msg}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8765); a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)   # loopback uniquement
    print(f"tableau de bord : http://127.0.0.1:{a.port}", flush=True); srv.serve_forever()
