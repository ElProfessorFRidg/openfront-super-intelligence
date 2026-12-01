"""Mise a jour de l'agent worker depuis une version SIGNEE : unitaire (preparation, validation, sauvegarde, retour arriere) et de bout en bout avec de
vrais workers installes dans un dossier isole (disposition du paquet ZIP) : agent recent -> commande `agent_update` ; agent ancien -> tache `script`."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, time, unittest
from distributed.tests.harness import Cluster, make_code_repo, git, ROOT
from distributed.worker import agent_update as AU


def make_agent(dst, version):
    """Installe un agent comme le paquet ZIP (distributed/{__init__,allowed_scripts.json,common,worker} + scripts du paquet a la racine), version imposee."""
    dst = pathlib.Path(dst); dst.mkdir(parents=True, exist_ok=True)
    for src, rel in AU.files(ROOT):
        (dst / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst / rel)
    set_version(dst / "distributed/worker/worker.py", version); return dst


def set_version(path, version):
    p = pathlib.Path(path); p.write_text(re.sub(r'^AGENT_VERSION = "[0-9.]+"', f'AGENT_VERSION = "{version}"', p.read_text(), count=1, flags=re.M))


class Unit(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_au_")); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = make_agent(self.tmp / "src", "9.1"); self.root = make_agent(self.tmp / "root", "1.4"); (self.root / "worker.json").write_text("{}")
        self.base = self.root / "worker-data"; self.base.mkdir()

    def test_update_backup_and_rollback_after_failed_starts(self):
        old_runners = (self.root / "distributed/worker/runners.py").read_bytes()
        (self.src / "distributed/worker/runners.py").write_text((self.src / "distributed/worker/runners.py").read_text() + "\n# v9.1\n")
        pk = self.src / "distributed/worker/package"; pk.mkdir(parents=True, exist_ok=True)          # une version signee contient le paquet a cet endroit
        (pk / "STOP_WORKER.bat").write_text("rem nouveau\n"); (pk / "START_WORKER.bat").write_text("rem NE DOIT PAS etre copie\n")
        (self.root / "START_WORKER.bat").write_text("rem lanceur en cours\n"); start_bat = (self.root / "START_WORKER.bat").read_bytes()
        r = AU.update_from(self.src, self.root, self.base, sys.executable, log=lambda m: None)
        self.assertTrue(r["ok"]); self.assertEqual((r["from"], r["to"]), ("1.4", "9.1")); self.assertEqual(AU.agent_version(self.root), "9.1")
        self.assertTrue((self.root / "distributed/worker/runners.py").read_text().endswith("# v9.1\n"))
        self.assertEqual((self.root / "START_WORKER.bat").read_bytes(), start_bat, "un lanceur en cours d'execution ne doit jamais etre reecrit")
        self.assertEqual((self.root / "STOP_WORKER.bat").read_text(), "rem nouveau\n")
        self.assertTrue((self.base / AU.PENDING).exists())
        for i in range(AU.MAX_START_ATTEMPTS): self.assertEqual(AU.on_start(self.root, self.base)[0], "")
        state, _ = AU.on_start(self.root, self.base); self.assertEqual(state, "rollback")
        self.assertEqual(AU.agent_version(self.root), "1.4"); self.assertEqual((self.root / "distributed/worker/runners.py").read_bytes(), old_runners)
        self.assertFalse((self.base / AU.PENDING).exists()); self.assertTrue(json.loads((self.base / "agent_update_last.json").read_text())["rolled_back"])

    def test_commit_and_already_up_to_date(self):
        AU.update_from(self.src, self.root, self.base, sys.executable, log=lambda m: None)
        self.assertEqual(AU.on_start(self.root, self.base)[0], ""); self.assertTrue(AU.commit(self.base)); self.assertFalse((self.base / AU.PENDING).exists())
        r = AU.update_from(self.src, self.root, self.base, sys.executable, log=lambda m: None); self.assertTrue(r["skipped"]); self.assertIn("deja a jour", r["reason"])

    def test_invalid_new_agent_is_refused_and_nothing_changes(self):
        (self.src / "distributed/worker/runners.py").write_text("def casse(:\n")
        before = (self.root / "distributed/worker/worker.py").read_bytes()
        with self.assertRaises(RuntimeError): AU.update_from(self.src, self.root, self.base, sys.executable, log=lambda m: None)
        self.assertEqual((self.root / "distributed/worker/worker.py").read_bytes(), before); self.assertFalse((self.base / AU.PENDING).exists())

    def test_exe_install_is_left_alone(self):
        shutil.rmtree(self.root / "distributed")
        r = AU.update_from(self.src, self.root, self.base, sys.executable, log=lambda m: None); self.assertTrue(r["skipped"]); self.assertIn("OFSI-Updater", r["reason"])


class EndToEnd(unittest.TestCase):
    """Vrais workers (processus) dans des dossiers isoles ; version 9.x publiee et signee ; le coordinateur pilote la mise a jour."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); repo = make_code_repo(cls.c.tmp / "repo")
        set_version(repo / "distributed/worker/worker.py", "9.2"); git(repo, "commit", "-qam", "agent 9.2"); cls.v = cls.c.release(repo)

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def start(self, name, agent, old=False):
        c = self.c; tok = c.admin.post("/api/v1/enroll-tokens", {"label": name, "uses": 1})["enroll_token"]; d = make_agent(c.tmp / f"agent_{name}", agent)
        if old:                                      # agent ancien : ne sait pas se faire redemarrer apres la tache (pas d'OFSI_AGENT_RESTART_BY_COMMAND)
            w = d / "distributed/worker/worker.py"; w.write_text(w.read_text().replace(', OFSI_AGENT_RESTART_BY_COMMAND="1")', ')'))
        cfg = {"coordinator": c.url, "enroll_token": tok, "name": name, "work_dir": "worker-data", "runtime_root": "", "public_key": c.pk, "heartbeat_s": 1, "poll_s": 1,
               "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "limits": {"min_free_ram_gb": 0.2}}
        (d / "worker.json").write_text(json.dumps(cfg)); c.workers[name] = {"dir": d, "cfg": cfg}; self.spawn(name); return d

    def spawn(self, name):
        d = self.c.workers[name]["dir"]; f = open(d / "worker.log", "a"); env = {**os.environ, "OFSI_SELF_UPDATE_DELAY": "4"}; env.pop("PYTHONPATH", None)
        kw = {"start_new_session": True} if os.name != "nt" else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        self.c.workers[name].update(proc=subprocess.Popen([sys.executable, "-u", "-B", "-m", "distributed.worker.worker", "--config", "worker.json"], cwd=d, stdout=f, stderr=subprocess.STDOUT, env=env, **kw), log=f)

    def wid(self, name): return json.loads((self.c.workers[name]["dir"] / "worker-data/state.json").read_text())["worker_id"]
    def agent(self, name): return next((w["agent"] for w in self.c.admin.get("/api/v1/workers") if w["name"] == name), None)
    def exited(self, name, timeout=90): return self.c.wait(lambda: self.c.workers[name]["proc"].poll() is not None, timeout, what=f"{name} devait s'arreter pour redemarrer")

    def test_a_status_reads_agent_from_signed_bundle(self):
        st = self.c.admin.get("/api/v1/x/agent"); self.assertEqual(st["latest"], {"version": self.v["version"], "agent": "9.2"}); self.assertTrue(st["auto"])

    def test_b_recent_agent_updates_by_command_and_commits(self):
        self.start("N", "1.6"); self.exited("N")
        d = self.c.workers["N"]["dir"]; self.assertFalse((d / "worker-data/STOPPED").exists(), "redemarrage : le lanceur doit relancer"); self.assertEqual(AU.agent_version(d), "9.2")
        log = (d / "worker-data/worker.log").read_text(errors="replace"); self.assertIn("nouvel agent installe", log)
        self.spawn("N")                                                     # le lanceur (.bat / service) relance le worker
        self.c.wait(lambda: self.agent("N") == "9.2", 60, what="le nouvel agent se presente")
        self.c.wait(lambda: any(e["type"] == "agent_updated" and e["data"].get("status") == "committed" for e in self.c.events()), 30, what="mise a jour confirmee")
        self.assertFalse((d / "worker-data" / AU.PENDING).exists())
        self.assertEqual([w for w in self.c.admin.get("/api/v1/x/agent")["workers"] if w["name"] == "N"][0]["state"], "a_jour")

    def test_c_old_agent_updates_through_a_task_then_resumes(self):
        d = self.start("O", "1.5", old=True)
        self.c.wait(lambda: any(t["id"].startswith("agent_update_") and t["status"] == "succeeded" for t in self.c.admin.get("/api/v1/tasks?experiment=agent_updates&limit=50")), 150, what="tache de mise a jour reussie")
        w = [x for x in self.c.admin.get("/api/v1/workers") if x["name"] == "O"][0]; self.assertTrue(w["paused"], "pause pendant le redemarrage")
        self.exited("O", 60)                                                # arret programme par le script (le lanceur relance)
        d = self.c.workers["O"]["dir"]; self.assertEqual(AU.agent_version(d), "9.2"); self.assertFalse((d / "worker-data/STOPPED").exists())
        self.spawn("O"); self.c.wait(lambda: self.agent("O") == "9.2", 60, what="le nouvel agent se presente")
        self.c.wait(lambda: not [x for x in self.c.admin.get("/api/v1/workers") if x["name"] == "O"][0]["paused"], 30, what="reprise automatique apres la mise a jour")
        self.assertTrue(any(e["type"] == "agent_updated" and e["data"].get("via") == "tache" for e in self.c.events()))

    def test_d_auto_off_means_nothing_happens(self):
        self.c.admin.post("/api/v1/x/agent/settings", {"auto": False}); self.addCleanup(self.c.admin.post, "/api/v1/x/agent/settings", {"auto": True})
        self.start("M", "1.6"); self.c.wait(lambda: self.agent("M") == "1.6", 30); time.sleep(4)
        self.assertIsNone(self.c.workers["M"]["proc"].poll(), "aucune mise a jour sans le reglage automatique"); self.assertEqual(AU.agent_version(self.c.workers["M"]["dir"]), "1.6")
        r = self.c.admin.post("/api/v1/x/agent/update", {"worker": self.wid("M")}); self.assertIn("9.2", r["message"])      # forcee depuis l'interface
        self.exited("M"); self.assertEqual(AU.agent_version(self.c.workers["M"]["dir"]), "9.2")


if __name__ == "__main__":
    unittest.main()
