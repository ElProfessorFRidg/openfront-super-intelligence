#!/usr/bin/env python3
"""File jamais vide (consigne d'Aubin, 17/12) : sans IA. S'il reste < MIN_READY tâches en attente sur le coordinateur, soumet les collectes DAgger
it5 suivantes (recette d'it4 : sam_pression complet, élève it4, NorthAmerica 20/100 bots, horizon 2500 + overtime), graine suivante, après contrôle par le
filtre d'arguments du worker. Plafond : 300 000 décisions au total. Aucune issue lue. État : state.json ; journal : keepbusy.log."""
import json, os, pathlib, subprocess, sys, time
sys.path.insert(0, "/home/user/ofsi-worker/release"); from distributed.worker.runners import _safe
D = pathlib.Path(__file__).parent; C = "https://ofsi.57.128.183.60.sslip.io"; TOK = (pathlib.Path("/root/.ofsi_admin_token").read_text().strip() if pathlib.Path("/root/.ofsi_admin_token").is_file() else os.environ.get("OPEN_SI_ADMIN_TOKEN", ""))
VERSION = "0fabd38ff740"; MIN_READY = 2; PER_TASK = 10000; CAP = 300000; WORKERS = ["w_40f01106", "w_b820a1a1"]
def log(m): open(D / "keepbusy.log", "a").write(time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + m + "\n")
def api(path): return json.loads(subprocess.run(["curl", "-s", "-f", "-m", "60", "-H", f"Authorization: Bearer {TOK}", C + path], capture_output=True, text=True, check=True).stdout)
st_p = D / "state.json"; st = json.loads(st_p.read_text()) if st_p.exists() else {"next_seed": 722, "submitted": 60000}
if st["submitted"] >= CAP: log(f"plafond atteint ({st['submitted']} décisions) : rien soumis — à relancer avec une nouvelle recette"); sys.exit(0)
tasks = api("/api/v1/tasks"); ready = sum(t["status"] == "ready" for t in tasks); running = sum(t["status"] in ("running", "leased") for t in tasks)
if ready >= MIN_READY: log(f"file ok (ready {ready}, en cours {running})"); sys.exit(0)
ref = json.loads(pathlib.Path("/home/user/ofsi-worker/d1/spec_dagger_it5_r2.json").read_text())["tasks"][0]
new = []
for _ in range(MIN_READY - ready + 1):
    if st["submitted"] + PER_TASK > CAP: break
    s = st["next_seed"]; t = json.loads(json.dumps(ref)); out = f"data/dagger_e2na_it5_s{s}"
    a = t["params"]["args"]; a[a.index("--seed") + 1] = str(s); a[a.index("--out") + 1] = out
    t["params"]["outputs"] = [f"{out}/meta_{s}.json"] + [f"{out}/shard_{s}_{i:04d}.npz" for i in range(8)]
    t["id"] = f"dagger_it5_s{s}"; t["version"] = VERSION; t["placement"] = {"workers": WORKERS}
    for x in a + t["params"]["outputs"] + [t["params"]["script"]]: _safe(x)          # refus = exception : rien n'est soumis
    new.append(t); st["next_seed"] += 1; st["submitted"] += PER_TASK
if not new: log("rien à soumettre"); sys.exit(0)
spec = {"experiment": {"id": "dagger_it5", "title": "DAgger it5 : démonstrations sam_pression, élève it4", "priority": 30}, "tasks": new}
f = D / "spec_next.json"; f.write_text(json.dumps(spec))
env = dict(os.environ, OFSI_COORD_URL=C, OFSI_COORD_TOKEN=TOK)
r = subprocess.run([sys.executable, "/home/user/ofsi-worker/release/distributed/cli/ofsi_dist.py", "submit", str(f)], env=env, capture_output=True, text=True)
if r.returncode == 0: st_p.write_text(json.dumps(st)); log(f"soumis {[t['id'] for t in new]} (total {st['submitted']} décisions ; ready avant {ready})")
else: log("ECHEC soumission : " + (r.stderr or r.stdout)[-300:])
