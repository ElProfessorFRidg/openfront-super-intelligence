"""Coordinateur local de démonstration pour la revue de design : données 100 % synthétiques (fixtures du dépôt), aucun lien avec la production.
Dérivé du montage de distributed/tests/test_ui_browser.py, avec plusieurs machines et des tâches dans tous les états.
Usage : python3 seed_server.py [port]   (jetons : ADMIN / READ ci-dessous)"""
import hashlib, json, math, pathlib, random, sys, tempfile, threading, time
ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from http.server import ThreadingHTTPServer
from distributed.coordinator.server import App, Handler
from distributed.common.protocol import Client

ADMIN, READ = "admin-token-0123456789abcdef", "read-token-0123456789abcdef"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
FIX = ROOT / "distributed" / "tests" / "fixtures"

tmp = tempfile.mkdtemp(prefix="ofsi_design_")
app = App(tmp, ADMIN, READ)
srv = ThreadingHTTPServer(("127.0.0.1", PORT), type("H", (Handler,), {"app": app})); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
adm = Client(f"http://127.0.0.1:{PORT}", ADMIN); S = app.store; now = time.time()


def sql(q, a=()):
    with S.lock: S.db.execute(q, a); S.db.commit()


def put(kind, task, name, body):
    adm._req("PUT", f"/api/v1/artifacts/{hashlib.sha256(body).hexdigest()}?kind={kind}&task={task}&name={name}", raw=body)


# ---- machines : une GPU qui travaille, un serveur cloud libre, un portable en pause, un PC hors ligne
def machine(name, hw, **cols):
    wid, _ = S.enroll(S.create_enroll(name), name, hw)
    for k, v in cols.items(): sql(f"UPDATE workers SET {k}=? WHERE id=?", (json.dumps(v) if isinstance(v, (dict, list)) else v, wid))
    return wid

msi = machine("MSI", {"cores": 16, "cpu_model": "Intel Core i7-13700H", "cpu": "Intel Core i7-13700H", "ram_gb": 32, "engine": True, "gpu": True, "gpus": [{"name": "RTX 4070", "vram_gb": 12}], "os": "Windows 11"}, agent="3.3",
              live={"cpu_pct": 71, "ram_avail_gb": 9.4, "disk_free_gb": 212.0, "gpu_util": [88], "vram_free_gb": [4.1], "load1": 9.2})
cloud = machine("cloud-ovh-1", {"cpu_model": "AMD EPYC 7543", "cpu": "AMD EPYC 7543", "cores": 8, "ram_gb": 16, "engine": True, "os": "Linux"}, agent="3.3", live={"cpu_pct": 12, "ram_avail_gb": 11.8, "disk_free_gb": 38.5, "gpu_util": [], "vram_free_gb": [], "load1": 0.6}, idle_reason="aucune tâche compatible")
laptop = machine("Portable Aubin", {"cpu_model": "AMD Ryzen 7 5800U", "cpu": "AMD Ryzen 7 5800U", "cores": 8, "ram_gb": 16, "engine": True, "os": "Windows 11"}, agent="3.2", paused=1, live={"cpu_pct": 4, "ram_avail_gb": 7.1, "disk_free_gb": 120.3, "gpu_util": [], "vram_free_gb": [], "load1": 0.3})
salon = machine("PC salon", {"cpu_model": "Intel Core i5-10400F", "cpu": "Intel Core i5-10400F", "cores": 6, "ram_gb": 16, "engine": False, "gpu": True, "gpus": [{"name": "RTX 3060", "vram_gb": 12, "driver": "581.15"}], "os": "Windows 10"}, agent="1.8", online=0, last_seen=now - 26 * 3600)

from distributed.coordinator import ext_runtime as XR
jr = XR.request(app, salon, "cu132")
XR.r_progress(app, {"worker": salon, "body": {"job": jr["jid"], "lines": ["[venv] création", "[pip] téléchargement", "     Collecting torch==2.15.0+cu132"]}})
XR._store_system(S, salon, {"runtime": {"present": False}, "engine": {"ok": False}, "gpus": [{"name": "RTX 3060", "driver": "581.15"}], "autostart": {"mode": "unsupported"}, "launch": "console", "agent": "1.8"})

# ---- tâches
def evres(rate):
    out = {"heldout": {}}
    for d, f in (("Easy", 1.0), ("Medium", .8), ("Hard", .55), ("Impossible", .2)):
        k = round(min(16, 16 * rate * f)); out["heldout"][d] = {"parties": 16, "victoires": k, "taux": round(k / 16, 3), "ic95": [0, 1]}
    k = sum(v["victoires"] for v in out["heldout"].values()); out["heldout"]["ALL"] = {"parties": 64, "victoires": k, "taux": round(k / 64, 3), "ic95": [0, 1]}; return out

def new(preset, name, params):
    return adm.post("/api/v1/console/tasks", {"preset": preset, "name": name, "params": params})["created"][0]

common = {"maps": "heldout", "difficulties": "Easy,Medium,Hard,Impossible", "per": 8, "bots": "12", "envs": 4, "seed0": 2000000, "max_steps": 1500}

train = new("synthetic", "Entraînement PPO it5 (démonstration)", {"steps": 300})
with S.lock:
    S.db.execute("UPDATE tasks SET status='running', lease_worker=?, started=?, progress=? WHERE id=?", (msi, now - 5400, json.dumps({"step": 212, "total": 300}), train))
    for i in range(212):
        S.db.execute("INSERT INTO metrics(task_id,step,t,row) VALUES(?,?,?,?)", (train, i, now - 5400 + i * 25, json.dumps(
            {"update": i, "winrate": round(0.18 + 0.45 * (1 - math.exp(-i / 70)) + 0.02 * math.sin(i / 5), 4), "loss": round(1.4 * math.exp(-i / 90) + 0.2, 4), "entropy": round(2.1 - i / 300, 4)})))
    S.db.commit()
put("checkpoint", train, "ckpt_latest.pt", b"poids-fictifs-de-demonstration")
put("dataset", train, "demos.npz", b"x" * 4096)

for nm, ag, rate in (("Éval professeur", "teacher", .9), ("Éval élève it4", "random", .45), ("Éval aléatoire", "random", .25)):
    e = new("eval", nm, {"agent": ag, **common})
    sql("UPDATE tasks SET status='succeeded', result=?, finished=? WHERE id=?", (json.dumps({"summary": "ok", "n": 64, "by_difficulty": evres(rate)}), now - 7200, e))
    rg = random.Random(7)
    parties = [{"cfg": {"map": m, "difficulty": d, "bots": 12, "_id": f"{m}{d}{i}"}, "end": "win" if rg.random() < rate else "timeout", "win": rg.random() < rate,
                "progress": round(rg.random(), 3), "steps": 100 + i, "tick": 900} for m in ("Europe", "Asie", "Monde") for d in ("Easy", "Medium", "Hard", "Impossible") for i in range(5)]
    put("eval", e, "eval_agent.json", json.dumps({"agent": ag, "specs": len(parties), "secondes": 42, "resume": evres(rate),
                                                    "usage_types": {"ATTACK": 120 if ag == "teacher" else 10, "BUILD": 60, "SPAWN": 5}, "parties": parties}).encode())

rpe = new("paired", "Replay A/B it4 contre it3", {"agent_a": "teacher", "agent_b": "random", **common, "seed0": 3000000})
sql("UPDATE tasks SET status='succeeded', result=?, created=created-100 WHERE id=?", (json.dumps({"n": 4, "a_wins": 0, "b_wins": 0, "b_only": 0, "a_only": 0, "p": 1}), rpe))
for nm, src in (("trace_agent_a.json", "trace_replay_teacher.json"), ("trace_agent_b.json", "trace_replay_random.json")): put("trace", rpe, nm, (FIX / src).read_bytes())

pe = new("paired", "Professeur contre aléatoire", {"agent_a": "teacher", "agent_b": "random", **common})
sql("UPDATE tasks SET status='succeeded', result=? WHERE id=?", (json.dumps({"n": 60, "a_wins": 52, "b_wins": 17, "b_only": 3, "a_only": 38, "p": 1e-8}), pe))
ta = (FIX / "trace_real_sample.json").read_bytes(); tb = json.loads(ta); next(iter(tb["games"].values()))["steps"][3][2] = [[2, 5, 1]]
put("trace", pe, "trace_agent_a.json", ta); put("trace", pe, "trace_agent_b.json", json.dumps(tb, separators=(",", ":")).encode())

for i in range(3): new("eval", f"Éval it5 lot {i + 1}", {"agent": "random", **common, "seed0": 4000000 + i})          # en file d'attente
bad = new("eval", "Éval it5 carte Monde", {"agent": "random", **common, "seed0": 5000000})
sql("UPDATE tasks SET status='failed', reason=?, finished=?, lease_worker=?, attention=1, attempts=3 WHERE id=?", ("Moteur introuvable : node a quitté avec le code 1 (tsconfig)", now - 1800, cloud, bad))
with S.lock:
    S.event(S.db, "task_failed", "error", task=bad, worker=cloud, attention=True, error="Moteur introuvable : node a quitté avec le code 1 (tsconfig)")
    S.event(S.db, "worker_offline", "warning", worker=salon, attention=True)
    S.event(S.db, "task_succeeded", "info", task=pe, worker=msi)
    S.db.commit()

S.add_version({"version": "d4865a22", "commit": "d4865a223161" + "0" * 28, "bundle_sha256": "b" * 64, "compat": {"model": "m1"}}, "approved")
S.add_version({"version": "ea67dc90", "commit": "ea67dc9" + "0" * 33, "bundle_sha256": "c" * 64, "compat": {"model": "m1"}}, "canary")

print(f"prêt : http://127.0.0.1:{PORT}  admin={ADMIN}  lecture={READ}  données={tmp}", flush=True)
threading.Event().wait()
