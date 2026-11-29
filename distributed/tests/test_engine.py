"""Tests distribues sur le VRAI moteur officiel et le VRAI code d'entrainement/evaluation (ppo2.py, eval2.py), avec 2 workers = 2 processus
sur UNE machine (test SIMULE du multi-PC). Ignore si le runtime (vendor/openfront-engine, .venv avec torch) n'est pas installe.
Les parties sont volontairement COURTES (max_steps 150) : on valide la mecanique et le determinisme, pas le niveau de jeu.
Lancer : python -m unittest distributed.tests.test_engine -v"""
import json, os, pathlib, subprocess, sys, time, unittest, signal
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.tests.harness import Cluster, make_code_repo, ROOT
from distributed.worker import hw as HW

PY = HW.find_python(str(ROOT)); READY = HW.engine_ok(str(ROOT))[0] and HW.probe_python(PY).get("torch")
EV = {"maps": "train", "per": 1, "difficulties": "Easy", "max_steps": 150, "envs": 2, "sample": True}


@unittest.skipUnless(READY, "runtime OpenFront absent (./ofsi.sh setup)")
class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(lease_s=20, offline_s=25); cls.repo = make_code_repo(cls.c.tmp / "repo")
        for n in ("P1", "P2"): cls.c.add_worker(n, runtime_root=str(ROOT), limits={"max_cores": 2})

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_1_canary_selftest_then_pipeline(self):
        man = self.c.release(self.repo, status="canary")                                   # deploiement progressif : auto-test sur le vrai moteur d'abord
        self.c.wait_status(f"selftest_{man['version']}", timeout=300)
        st = self.c.task(f"selftest_{man['version']}"); self.assertTrue(st["result"]["ok"], st["result"]); self.assertGreater(st["result"]["ticks_per_s"], 0)
        self.c.wait(lambda: any(v["status"] == "approved" for v in self.c.admin.get("/api/v1/versions")), 20, what="version approuvee")
        spec = {"experiment": {"id": "e_real", "title": "pipeline reel", "hypothesis": "mecanique distribuee sur le vrai moteur"}, "tasks": [
            {"id": "real_train", "kind": "ppo_train", "params": {"envs": 2, "T": 16, "max_decisions": 96, "ckpt_every": 1, "seed": 7, "max_steps": 300},
             "req": {"cores": 2, "ram_gb": 1}, "est_cost": 96, "unit": "decisions", "priority": 10, "watch": {"metric": "recent200_mean_return", "patience": 50}},
            {"id": "real_teacher_eval", "kind": "eval", "params": {**EV, "agent": "teacher", "seed0": 2000000}, "req": {"cores": 2}, "est_cost": 8, "unit": "games"}] + [
            {"id": f"real_shard{i}", "kind": "paired_eval", "params": {**EV, "agent_a": "teacher", "agent_b": {"from_task": "real_train"}, "seed0": 1000000 + 100 * i, "compare_key": "teacher_vs_cand"},
             "req": {"cores": 2}, "est_cost": 16, "unit": "games", "compat_need": "checkpoint"} for i in range(2)]}
        self.c.submit(spec); ids = ["real_train", "real_teacher_eval", "real_shard0", "real_shard1"]
        self.c.wait_status(ids, timeout=900)
        tr = self.c.task("real_train"); self.assertTrue(tr["checkpoint_sha"]); self.assertGreaterEqual(tr["result"]["last"]["env_steps"], 96)
        for i in range(2):
            s = self.c.task(f"real_shard{i}"); self.assertEqual(s["result"]["n"], 8); self.assertEqual(s["params"]["agent_b"]["from_task"], "real_train")
        ev = self.c.task("real_teacher_eval"); self.assertLess(ev["started"], tr["finished"], "l'evaluation independante n'a pas tourne pendant l'entrainement")
        workers = {e["worker_id"] for e in self.c.events(type="task_started") if e["task_id"] in ids}; self.assertEqual(len(workers), 2, workers)
        agg = self.c.admin.get("/api/v1/aggregate/e_real")["teacher_vs_cand"]; self.assertEqual(agg["n"], 16); self.assertTrue(agg["complete"])
        metrics = self.c.admin.get("/api/v1/tasks/real_train/metrics"); self.assertGreaterEqual(len(metrics), 1)
        # Determinisme : la meme evaluation rejouee HORS du systeme distribue (eval2.py direct, meme commit) donne les memes parties.
        s0 = self.c.task("real_shard0"); art = [a for a in s0["result"]["artifacts"] if a["name"] == "eval_agent_a.json"][0]
        got = self.c.tmp / "dist_a.json"; self.c.admin.download(f"/api/v1/artifacts/{art['sha']}", str(got))
        ref = self.c.tmp / "ref_a.json"
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "OFSI_NODE": HW.find_node(str(ROOT))}
        subprocess.run([PY, "ofsi/rl2/eval2.py", "--agent", "teacher", "--out", str(ref), "--maps", "train", "--per", "1", "--difficulties", "Easy", "--max-steps", "150",
                        "--envs", "2", "--sample", "--seed0", "1000000"], cwd=ROOT, check=True, capture_output=True, env=env)
        key = lambda f: sorted((p["cfg"]["_id"], p["cfg"]["map"], p["win"], p["end"], round(p["progress"], 6)) for p in json.loads(f.read_text())["parties"])
        self.assertEqual(key(got), key(ref), "les parties jouees par le systeme distribue different d'une execution directe")
        self.__class__.version = man

    def test_2_real_training_survives_worker_kill(self):
        """Extinction brutale pendant un VRAI entrainement PPO : reprise sur l'autre machine depuis le checkpoint (--resume), decisions cumulees."""
        self.c.submit({"experiment": {"id": "e_real_kill"}, "tasks": [{"id": "real_long", "kind": "ppo_train", "params": {"envs": 2, "T": 16, "max_decisions": 192, "ckpt_every": 1, "seed": 9, "max_steps": 300},
                                                                       "req": {"cores": 2}, "est_cost": 192, "unit": "decisions", "priority": 50, "max_attempts": 3}]})
        t = self.c.wait(lambda: (lambda t: t if t["checkpoint_sha"] and t["status"] == "running" else None)(self.c.task("real_long")), 400, what="premier checkpoint reel")
        victim = [n for n in self.c.workers if self.c.wid(n) == t["lease_worker"]][0]; self.c.kill(victim)
        self.c.wait_status("real_long", timeout=900)
        t2 = self.c.task("real_long"); self.assertNotEqual(t2["lease_worker"], t["lease_worker"]); self.assertGreaterEqual(t2["result"]["last"]["env_steps"], 192)
        log = "".join(p.read_text(errors="replace") for p in self.c.tmp.glob("w_*/data/logs/real_long.log"))
        self.assertIn("--resume", log, "l'autre machine n'a pas repris depuis le checkpoint")
        self.c.spawn(victim)


if __name__ == "__main__":
    unittest.main(verbosity=2)
