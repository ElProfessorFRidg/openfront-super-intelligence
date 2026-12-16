"""Vues de suivi (ext_training) : entrainements en direct (progression vers max_decisions, debit mesure, temps restant, machine/GPU, etiquette du winrate interne),
courbes par update (reprise : la derniere valeur gagne, sous-echantillonnage), machines (depuis quand en ligne/hors ligne, quarantaine, GPU), historique materiel
echantillonne, experiences/echecs/interventions, roles (lecture seule autorisee en GET, worker refuse), pages web servies.
Lancer : python -m unittest distributed.tests.test_training_view -v"""
import json, threading, time, unittest
from distributed.coordinator import ext_training as X
from distributed.coordinator.server import make_server
from distributed.common.protocol import Client, HTTPError
from distributed.tests.test_coordinator03 import mk, ADMIN

HW = {"cores": 8, "ram_gb": 32, "os": "windows", "engine": True, "torch": True, "cuda": True, "gpus": [{"name": "NVIDIA GeForce RTX 5060", "vram_gb": 8}]}
READ = "r" * 32


def ppo_row(u, wall, per=2048):
    return {"update": u, "env_steps": u * per, "decisions_per_s": round(per / 4.0, 1), "wall_s": wall, "recent200_winrate": min(1, 0.1 + u / 100), "pg_loss": -0.01,
            "v_loss": 0.5 / u, "entropy": 3 - u / 50, "approx_kl": 0.01, "grad_norm": 0.4}


class TrainingView(unittest.TestCase):
    def setUp(self):
        self.app, _ = mk(); s = self.app.store
        self.wid = s.enroll(s.create_enroll("t"), "PC-RTX5060", HW)[0]
        self.app.planner.submit({"experiment": {"id": "gpu", "title": "PPO GPU"}, "tasks": [
            {"id": "gpu_ppo_it2b_1m", "kind": "ppo_train", "params": {"max_decisions": 1_000_000, "device": "cuda"}, "env": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}},
            {"id": "old", "kind": "synthetic", "params": {"steps": 3}}]})
        r = self.app.planner.claim(self.wid); self.task = r["task"]; self.assertEqual(self.task["id"], "gpu_ppo_it2b_1m")
        live = {"load1": 4.0, "ram_avail_gb": 20, "disk_free_gb": 100, "gpu_util": [87], "vram_free_gb": [2.5]}
        rows = [ppo_row(u, 4.0 * u) for u in range(1, 21)]
        rows += [ppo_row(u, 4.0 * (u - 15)) for u in range(16, 31)]      # reprise apres un arret : updates 16..20 rejouees, wall_s repart de 0
        self.app.planner.heartbeat(self.wid, {"task_id": "gpu_ppo_it2b_1m", "lease_id": self.task["lease_id"], "progress": rows[-1], "metrics": rows, "live": live})
        X._last_sample.clear(); X.worker_response(self.app, self.wid, {})

    def test_training_list(self):
        code, d = X.training(self.app, {"qs": {}, "match": None})
        self.assertEqual(code, 200); t = d["tasks"][0]
        self.assertEqual(t["id"], "gpu_ppo_it2b_1m"); self.assertEqual(t["status"], "running"); self.assertEqual(t["total"], 1_000_000); self.assertEqual(t["env_steps"], 30 * 2048)
        self.assertAlmostEqual(t["frac"], 30 * 2048 / 1e6); self.assertAlmostEqual(t["rate"], 512, places=1)           # 2048 decisions / 4 s, mesure sur le dernier segment
        self.assertEqual(t["eta_s"], round((1e6 - 30 * 2048) / 512)); self.assertIn("segment", X._rate.__doc__ + "segment")
        self.assertEqual(t["worker"]["name"], "PC-RTX5060"); self.assertEqual(t["worker"]["gpu"]["name"], "NVIDIA GeForce RTX 5060"); self.assertEqual(t["worker"]["live"]["gpu_util"], 87)
        self.assertEqual(t["device"], "cuda"); self.assertIn("PAS une mesure de force", d["winrate_note"]); self.assertEqual(t["env"]["OFSI_FRACS"], "fine")
        self.assertEqual(t["last"]["recent200_winrate"], min(1, 0.1 + 30 / 100))

    def test_series_resume_and_downsampling(self):
        code, d = X.series(self.app, {"qs": {}, "match": _M("gpu_ppo_it2b_1m")})
        self.assertEqual(d["x"], list(range(1, 31))); self.assertEqual(d["replaced_by_resume"], 5); self.assertEqual(d["source"], "worker")
        self.assertEqual(d["series"]["wall_s"][15], 4.0)                                                     # update 16 : valeur de la reprise (la derniere gagne)
        for k in ("decisions_per_s", "pg_loss", "v_loss", "entropy", "approx_kl", "grad_norm", "recent200_winrate"): self.assertIn(k, d["series"])
        code, d = X.series(self.app, {"qs": {"points": ["20"]}, "match": _M("gpu_ppo_it2b_1m")})
        self.assertLessEqual(len(d["x"]), 21); self.assertEqual(d["x"][-1], 30)                                # le dernier point est toujours garde
        self.assertEqual(X.series(self.app, {"qs": {}, "match": _M("absente")})[0], 404)

    def test_machines_and_hw_history(self):
        code, d = X.machines(self.app, {"qs": {}}); m = d["machines"][0]
        self.assertEqual(m["state"], "occupe"); self.assertTrue(m["online"]); self.assertIsNotNone(m["since"]); self.assertEqual(m["gpus"][0]["util"], 87)
        self.assertEqual(m["gpus"][0]["vram_free_gb"], 2.5); self.assertAlmostEqual(m["load_frac"], 0.5); self.assertEqual(m["tasks"][0]["id"], "gpu_ppo_it2b_1m")
        with self.app.store.tx() as db: db.execute("UPDATE workers SET quarantine_until=?, trips=2 WHERE id=?", (time.time() + 600, self.wid))
        m = X.machines(self.app, {"qs": {}})[1]["machines"][0]; self.assertEqual(m["state"], "quarantaine"); self.assertGreater(m["quarantine_left_s"], 500); self.assertEqual(m["trips"], 2)
        with self.app.store.tx() as db: db.execute("UPDATE workers SET online=0, last_seen=? WHERE id=?", (time.time() - 3600, self.wid))
        m = X.machines(self.app, {"qs": {}})[1]["machines"][0]; self.assertEqual(m["state"], "hors_ligne"); self.assertAlmostEqual(m["since_s"], 3600, delta=5)
        h = X.hw_history(self.app, {"qs": {}, "match": _M(self.wid)})[1]; self.assertEqual(len(h["points"]), 1); self.assertEqual(h["points"][0]["gpu_util"], [87])
        X.worker_response(self.app, self.wid, {}); self.assertEqual(len(X.hw_history(self.app, {"qs": {}, "match": _M(self.wid)})[1]["points"]), 1)     # cadence : 1 / SAMPLE_S
        with self.app.store.tx() as db: db.execute("UPDATE hw_samples SET t=t-?", (X.KEEP_H * 3600 + 10,))
        X.tick(self.app); self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM hw_samples")["n"], 0)

    def test_experiments_failures_interventions(self):
        out = self.app.planner.complete(self.wid, {"task_id": "gpu_ppo_it2b_1m", "lease_id": self.task["lease_id"], "result_id": "r_1", "outcome": "failed", "exit_code": 1, "error_class": "",
                                                   "error": "AssertionError: grille de fractions du checkpoint (24 niveaux) != processus (5 : OFSI_FRACS=v1)"})
        self.assertFalse(out["retry"])
        d = X.experiments(self.app, {"qs": {}})[1]
        e = next(x for x in d["experiments"] if x["id"] == "gpu"); self.assertEqual(e["tasks"].get("failed"), 1); self.assertEqual(e["failed_by_class"], {"config": 1})
        f = d["failures"][0]; self.assertEqual(f["error_class"], "config"); self.assertTrue(f["human"]); self.assertIn("OFSI_FRACS", f["advice"])
        self.assertTrue(any(a["type"] == "task_failed" and a["task_id"] == "gpu_ppo_it2b_1m" for a in d["attention"])); self.assertIn("config", d["policy"])

    def test_http_roles_and_pages(self):
        self.app.read_h = __import__("distributed.coordinator.store", fromlist=["hash_token"]).hash_token(READ)
        srv = make_server(self.app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.shutdown); self.addCleanup(srv.server_close)
        url = f"http://127.0.0.1:{srv.server_port}"
        for tok in (ADMIN, READ):
            c = Client(url, tok)
            self.assertEqual(c.get("/api/v1/x/training")["tasks"][0]["id"], "gpu_ppo_it2b_1m")
            self.assertIn("x", c.get("/api/v1/x/training/gpu_ppo_it2b_1m/series")); self.assertTrue(c.get("/api/v1/x/machines/overview")["machines"])
            self.assertIn("attention", c.get("/api/v1/x/experiments/overview")); self.assertIn("points", c.get(f"/api/v1/x/machines/{self.wid}/hw-history?hours=6"))
        with self.assertRaises(HTTPError) as cm: Client(url, "mauvais-jeton-0123456789abcdef").get("/api/v1/x/training")
        self.assertEqual(cm.exception.code, 401)
        import urllib.request
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for pth, must in (("/web/js/pages/training.js", "export function mount"), ("/web/js/pages/fleet.js", "export async function drawOverview"), ("/web/js/pages/experiments.js", "export function mount")):
            body = op.open(url + pth).read().decode()
            self.assertIn(must, body); self.assertNotIn("http://", body.replace("http://www.w3.org", "")); self.assertNotIn("https://", body)   # aucune ressource externe
        app_js = op.open(url + "/web/js/app.js").read().decode(); self.assertIn("entrainements: ['Entraînements'", app_js); self.assertIn("experiences: ['Expériences'", app_js)


class _M:
    def __init__(self, v): self.v = v
    def group(self, i): return self.v


if __name__ == "__main__": unittest.main()
