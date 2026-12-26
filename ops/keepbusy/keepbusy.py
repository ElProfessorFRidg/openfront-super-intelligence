#!/usr/bin/env python3
"""File jamais vide (consigne d'Aubin, 17/12), sans IA. S'il reste < MIN_READY taches en attente, soumet les collectes DAgger it6 suivantes en recopiant la derniere tache reussie
du coordinateur (seules la graine et les sorties changent). Etat = le coordinateur lui-meme : rien a sauver localement (conteneur perdu le 26/12). Aucune issue lue. Journal : keepbusy.log."""
import json, os, pathlib, subprocess, sys, time, urllib.request
REL = "/home/user/ofsi-worker/release"; sys.path.insert(0, REL); from distributed.worker.runners import _safe
D = pathlib.Path("/home/user/ofsi-worker/keepbusy"); D.mkdir(exist_ok=True); C = "https://ofsi.57.128.183.60.sslip.io"; MIN_READY, MAX_SEED, EXP = 3, 1100, "dagger_it6"
T = pathlib.Path("/root/.ofsi_admin_token"); TOK = T.read_text().strip() if T.is_file() else os.environ["OPEN_SI_ADMIN_TOKEN"]
def log(m): open(D / "keepbusy.log", "a").write(time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + m + "\n")
def api(p): return json.loads(urllib.request.urlopen(urllib.request.Request(C + p, headers={"Authorization": "Bearer " + TOK}), timeout=120).read())
tasks = api("/api/v1/tasks"); ready = sum(t["status"] == "ready" for t in tasks)
if ready >= MIN_READY: log(f"file ok (en attente {ready})"); sys.exit(0)
num = lambda t: int(t["id"].rsplit("_s", 1)[1]); mine = [t for t in tasks if t["id"].startswith(EXP + "_s")]; ok = [t for t in mine if t["status"] == "succeeded"]
if not ok: log("aucune collecte de reference : rien soumis"); sys.exit(1)
s0, ref = max(map(num, mine)), api("/api/v1/tasks/" + max(ok, key=num)["id"]); old, new = str(num(ref)), []
for s in range(s0 + 1, min(s0 + MIN_READY - ready + 1, MAX_SEED) + 1):
    t = {k: json.loads(json.dumps(ref[k])) for k in ("kind", "version", "env", "inputs", "device_mode", "params", "req", "est_cost", "unit", "priority", "value")}; a = t["params"]["args"]
    a[a.index("--seed") + 1] = str(s); a[a.index("--out") + 1] = f"data/dagger_e2na_it6_s{s}"; t["params"]["outputs"] = [x.replace("_s" + old, f"_s{s}").replace(f"_{old}", f"_{s}") for x in t["params"]["outputs"]]; t["id"] = f"{EXP}_s{s}"
    for x in a + t["params"]["outputs"] + [t["params"]["script"]]: _safe(x)
    new.append(t)
if not new: log("plafond de graines atteint : rien soumis"); sys.exit(0)
if "--dry" in sys.argv: print(json.dumps(new[0]["params"])); sys.exit(0)
f = D / "spec_next.json"; f.write_text(json.dumps({"experiment": {"id": EXP, "title": "DAgger it6 : demonstrations sam_pression, eleve it5", "priority": 30}, "tasks": new}))
r = subprocess.run([sys.executable, REL + "/distributed/cli/ofsi_dist.py", "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=C, OFSI_COORD_TOKEN=TOK), capture_output=True, text=True)
log(("soumis " + str([t["id"] for t in new])) if r.returncode == 0 else "ECHEC soumission : " + (r.stderr or r.stdout)[-300:])
