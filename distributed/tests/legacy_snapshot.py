"""Instantane de NON-REGRESSION du placement et de l'environnement des taches SANS device_mode (comportement historique).

Pour chaque spec d'exemple HISTORIQUE de distributed/examples/ et chaque machine simulee (CPU seul / GPU, mono / multi-emplacements), on soumet la
spec a un vrai planificateur (SQLite), on attribue les taches jusqu'a epuisement, et on enregistre :
- la suite des attributions (tache, peripherique/indice GPU resolus, reponse envoyee au worker sans les identifiants aleatoires, motif de refus) ;
- l'environnement que le worker donnerait au processus de chaque tache (task_env : variables AJOUTEES / MODIFIEES / RETIREES) et le drapeau GPU.

Le fichier de reference tests/fixtures/device_mode_legacy_golden.json a ete produit avec le code de BASE (avant device_mode) :
    OFSI_SNAPSHOT_ROOT=<copie du commit de base> python distributed/tests/legacy_snapshot.py > distributed/tests/fixtures/device_mode_legacy_golden.json
test_device_mode.py rejoue le meme scenario avec le code courant et exige un resultat IDENTIQUE.
Seules des API presentes avant et apres la modification sont utilisees (le script tourne sur les deux versions du code)."""
import json, os, pathlib, re, shutil, sys, tempfile, time

ROOT = pathlib.Path(os.environ.get("OFSI_SNAPSHOT_ROOT") or pathlib.Path(__file__).resolve().parents[2]).resolve()
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

SPECS = ["collect_data.json", "paired_eval_shards.json", "ppo_after_model_b.json", "smoke_synthetic.json", "sweep_lr.json"]   # specs historiques (sans device_mode)
BASE_HW = {"os": "linux 6", "engine": True, "torch": True, "disk_free_gb": 200, "cores": 16, "ram_gb": 32}
MACHINES = {
    "cpu_mono": ({**BASE_HW, "cuda": False, "gpus": []}, {}),
    "gpu_mono": ({**BASE_HW, "cuda": True, "gpus": [{"name": "GPU0", "vram_gb": 8}]}, {}),
    "cpu_multi": ({**BASE_HW, "cuda": False, "gpus": []}, {"slots": 4, "profile": "extreme", "extreme_optin": True}),
    "gpu_multi": ({**BASE_HW, "cuda": True, "gpus": [{"name": "GPU0", "vram_gb": 8}]}, {"slots": 4, "profile": "extreme", "extreme_optin": True}),
}
FAKE_DATA = b"ofsi-golden-checkpoint"
FAKE_SHA = __import__("hashlib").sha256(FAKE_DATA).hexdigest()


def _normalize(spec):
    """Toutes les taches PRETES : sans dependances ni attente de modele (le placement est ce qu'on compare), references remplacees par un SHA fixe."""
    def fix(v):
        if isinstance(v, dict):
            if "from_task" in v or (isinstance(v.get("sha"), str) and v["sha"].startswith("<")): return {"sha": FAKE_SHA}
            return {k: fix(x) for k, x in v.items()}
        if isinstance(v, list): return [fix(x) for x in v]
        return v
    tasks = []
    for t in spec["tasks"]:
        t = {k: v for k, v in t.items() if k not in ("deps", "init_from", "obsolete_if", "watch")}
        t["params"] = fix(t.get("params") or {}); tasks.append(t)
    return {"experiment": {"id": spec["experiment"]["id"]}, "tasks": tasks}


def _app(tmp):
    from distributed.coordinator.server import App
    app = App(pathlib.Path(tmp) / "c", "t" * 32)
    app.store.add_version({"version": "v_test1", "commit": "c" * 40, "compat": {"engine": "e1", "model": "m1", "eval": "ev1", "train": "t1"}, "bundle_sha256": "b" * 64}, status="approved")
    return app


def _worker_stub(hw):
    from distributed.worker.worker import Worker
    w = Worker.__new__(Worker)
    w.hw = hw; w.node = ""; w.pkg = pathlib.Path("/agent"); w.slots = 1
    w.limits = lambda: {}
    w.effective = lambda: {"profile": "legacy", "cores": 8, "torch_threads": 8, "max_ram_gb": None, "use_gpu": True, "nice": 0, "reasons": [], "reduced": False}
    return w


FIXED_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/home/golden", "LANG": "C.UTF-8"}     # environnement du worker fige : independant des autres tests


def _env_delta(env):
    base = dict(FIXED_ENV)
    return {"set": {k: v for k, v in sorted(env.items()) if base.get(k) != v}, "removed": sorted(k for k in base if k not in env)}


def run_one(spec_name, machine):
    from distributed.coordinator.store import J, L
    hw, limits = MACHINES[machine]
    spec = _normalize(json.loads((ROOT / "distributed" / "examples" / spec_name).read_text(encoding="utf-8")))
    tmp = tempfile.mkdtemp(prefix="ofsi_golden_")
    try:
        app = _app(tmp); pl = app.planner
        st, _ = app.store.put_artifact(FAKE_SHA, __import__("io").BytesIO(FAKE_DATA), len(FAKE_DATA), "checkpoint", "x.pt", "admin", None); assert st in (200, 201)
        tok = app.store.create_enroll("t", uses=0); wid, _ = app.store.enroll(tok, "W", hw)
        with app.store.tx() as db: db.execute("UPDATE workers SET hw=?, limits=?, agent='3.1', online=1, last_seen=? WHERE id=?", (J(hw), J(limits), time.time(), wid))
        pl.submit(spec)
        with app.store.tx() as db: db.execute("UPDATE tasks SET created=0, waiting_since=0")     # scores independants de l'heure de soumission
        stub = _worker_stub(hw); out = []
        for _ in range(4 * len(spec["tasks"]) + 4):
            r = pl.claim(wid)
            t = r.get("task")
            if not t:
                reason = re.sub(r"[0-9a-f]{10}", "<id>", r.get("reason", ""))
                out.append({"none": reason})
                active = app.store.q("SELECT id FROM tasks WHERE status IN ('leased','running','suspending')")
                if not active: break
                with app.store.tx() as db: db.execute("UPDATE tasks SET status='succeeded', lease_id=NULL, lease_worker=NULL WHERE status IN ('leased','running','suspending')")
                continue
            row = app.store.q1("SELECT resolved FROM tasks WHERE id=?", (t["id"],))
            resp = {k: v for k, v in t.items() if k not in ("lease_id", "lease_s")}     # lease_s : constante du coordinateur (modifiee par le banc d'essai)
            from unittest import mock
            with mock.patch.dict(os.environ, FIXED_ENV, clear=True): env, used_gpu = stub.task_env(dict(t, params=dict(t["params"])))
            out.append({"task": t["id"], "resolved": L(row["resolved"], {}), "response": resp, "env": _env_delta(env), "used_gpu": used_gpu})
            if not limits.get("slots"):
                with app.store.tx() as db: db.execute("UPDATE tasks SET status='succeeded', lease_id=NULL, lease_worker=NULL WHERE id=?", (t["id"],))
        app.store.close()
        return out
    finally: shutil.rmtree(tmp, ignore_errors=True)


def snapshot():
    return {f"{s}|{m}": run_one(s, m) for s in SPECS for m in MACHINES}


if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=1, sort_keys=True))
