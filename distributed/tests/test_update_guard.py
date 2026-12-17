"""Retour arriere d'une mise a jour d'agent INDEPENDANT du code du nouvel agent (incident du 2026-12-17, PC MSI : `applied` puis plus rien).

Trois cas de nouvel agent defaillant, chacun contre les deux gardes :
  - il plante a l'IMPORT (le retour arriere historique, execute par le nouvel agent lui-meme, ne joue jamais) ;
  - il BLOQUE sans jamais faire `hello` ;
  - il sort en CODE 2 (superviseur et START_WORKER.bat passaient en « fatal » : plus aucune relance).
Garde 1 : le superviseur (code deja en memoire, jamais celui du nouvel agent). Garde 2 : le gardien detache (copie de update_guard.py de l'agent qui
applique, execute par `python -I`), avec un lanceur qui relance (START_WORKER.bat / start_worker.sh) ou qui s'arrete (fatal).
De bout en bout : un VRAI worker 3.4 recoit du coordinateur une version signee 9.3 dont le main() sort en code 2 ; le gardien restaure 3.4 et relance
le lanceur ; l'agent 3.4 revient et rapporte « rolled_back »."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, threading, time, unittest
from distributed.exe import core, supervisor
from distributed.worker import agent_update as AU, update_guard as UG
from distributed.tests.harness import Cluster, make_code_repo, git, ROOT

PY = sys.executable

OLD = """import os, sys, pathlib
d = pathlib.Path(sys.argv[1]); (d / 'ran_old.txt').write_text((d / 'ran_old.txt').read_text() + 'x' if (d / 'ran_old.txt').exists() else 'x')
sys.exit(0)
"""
NEW = {
    "import": "import module_qui_n_existe_pas_xyz\n",
    "hang": """import os, sys, time, pathlib
d = pathlib.Path(sys.argv[1]); f = open(d / 'worker.lock', 'a+')
import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
(d / 'worker.pid').write_text(str(os.getpid())); (d / 'ran_new.txt').write_text('x')
time.sleep(600)
""",
    "exit2": "import sys, pathlib; (pathlib.Path(sys.argv[1]) / 'ran_new.txt').write_text('x'); sys.exit(2)\n",
    "good": f"import sys, pathlib; sys.path.insert(0, {str(ROOT)!r}); from distributed.worker import agent_update as AU\n"
            "d = pathlib.Path(sys.argv[1]); (d / 'ran_new.txt').write_text('x'); AU.commit(d); sys.exit(0)\n",
}


def install(tmp, mode):
    """Agent « ancien » dans root (EXE : <home>/agent), puis mise a jour REELLE (AU.apply : sauvegarde + agent_update.json) vers un nouvel agent defaillant."""
    home = core.Home(tmp / "home").ensure(); home.config.write_text(json.dumps({"coordinator": "https://x"}))
    root = home.root / "agent"; w = root / "distributed/worker/worker.py"; w.parent.mkdir(parents=True); w.write_text(OLD)
    st = tmp / "stage" / "distributed/worker"; st.mkdir(parents=True); (st / "worker.py").write_text(NEW[mode])
    AU.apply(tmp / "stage", root, home.data, "3.4", "3.5", "v_test")
    return home, root, w


class SupervisorGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_ug_")); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bo = supervisor.Backoff.__init__.__defaults__; supervisor.Backoff.__init__.__defaults__ = (0.05, 0.1, None)
        self.addCleanup(setattr, supervisor.Backoff.__init__, "__defaults__", self.bo)

    def run_sup(self, mode, deadline=None):
        home, root, w = install(self.tmp, mode)
        if deadline: old = UG.DEADLINE_S; UG.DEADLINE_S = deadline; self.addCleanup(setattr, UG, "DEADLINE_S", old)
        res = {}; t = threading.Thread(target=lambda: res.setdefault("rc", supervisor.run_supervisor(home, cmd=[PY, "-B", str(w), str(home.data)], grace=5)), daemon=True)
        t0 = time.time(); t.start(); t.join(90); self.assertFalse(t.is_alive(), "le superviseur devait finir (ancien agent restaure, sortie 0)")
        return home, root, w, res["rc"], time.time() - t0

    def check_restored(self, home, w, by="superviseur"):
        self.assertEqual(w.read_text(), OLD, "ancien agent restaure")
        self.assertTrue((home.data / "ran_old.txt").exists(), "l'ancien agent a ete relance")
        last = json.loads((home.data / "agent_update_last.json").read_text()); self.assertTrue(last["rolled_back"]); self.assertEqual(last["by"], by)
        self.assertIsNone(UG.pending(home.data)); self.assertNotEqual(supervisor.read_state(home).get("state"), "fatal")

    def test_new_agent_crashes_at_import(self):
        home, root, w, rc, dt = self.run_sup("import")
        self.assertEqual(rc, 0); self.check_restored(home, w)
        self.assertIn("lancements du nouvel agent sans confirmation", json.loads((home.data / "agent_update_last.json").read_text())["why"])

    def test_new_agent_hangs_before_hello(self):
        home, root, w, rc, dt = self.run_sup("hang", deadline=3)
        self.assertEqual(rc, 0); self.check_restored(home, w); self.assertTrue((home.data / "ran_new.txt").exists())
        self.assertIn("aucune confirmation", json.loads((home.data / "agent_update_last.json").read_text())["why"])

    def test_new_agent_exits_code_2_is_not_fatal(self):
        home, root, w, rc, dt = self.run_sup("exit2")
        self.assertEqual(rc, 0, "code 2 pendant une mise a jour : retour arriere, pas d'etat fatal"); self.check_restored(home, w)

    def test_commit_wins_against_late_rollback(self):
        home, root, w = install(self.tmp, "exit2")
        self.assertTrue(AU.commit(home.data)); self.assertIsNone(UG.rollback(home.data, root, "trop tard")); self.assertEqual(w.read_text(), NEW["exit2"])

    def test_network_outage_extends_deadline(self):
        home, root, w = install(self.tmp, "hang"); st = UG.pending(home.data); now = st["t"] + 400
        self.assertTrue(UG.overdue(home.data, now=now, deadline=300))
        (home.data / UG.PROBE).write_text(json.dumps({"phase": "reseau", "t": now - 10}))
        self.assertEqual(UG.overdue(home.data, now=now, deadline=300), "", "coordinateur injoignable : pas de faux retour arriere")
        self.assertTrue(UG.overdue(home.data, now=st["t"] + UG.NET_GRACE_MAX_S + 1, deadline=300))

    def test_interrupted_rollback_is_resumed(self):
        home, root, w = install(self.tmp, "exit2")
        os.replace(home.data / UG.PENDING, home.data / UG.CLAIM)                # coupure juste apres le renommage
        self.assertTrue(UG.overdue(home.data)); self.assertTrue(UG.rollback(home.data, None, "reprise")); self.assertEqual(w.read_text(), OLD)

    def test_frozen_supervisor_detected_and_replaced_by_watchdog_task(self):
        home = core.Home(self.tmp / "h2").ensure(); home.config.write_text(json.dumps({"coordinator": "https://x"}))
        holder = subprocess.Popen([PY, "-c", "import sys,time,fcntl; f=open(sys.argv[1],'a+'); fcntl.flock(f, fcntl.LOCK_EX); time.sleep(600)", str(home.supervisor_dir / "supervisor.lock")])
        self.addCleanup(lambda: holder.poll() is None and holder.kill())
        (home.supervisor_dir / "supervisor.pid").write_text(str(holder.pid))
        supervisor.write_state(home, state="ready", worker_pid=999999)
        time.sleep(1); self.assertTrue(supervisor._lock_probe(home.supervisor_dir / "supervisor.lock"))
        self.assertEqual(supervisor.stale_reason(home), "", "battement recent : pas fige")
        old = time.time() - supervisor.STALE_S - 60; supervisor.beat(home); os.utime(home.supervisor_dir / supervisor.BEAT, (old, old))
        self.assertIn("superviseur fige", supervisor.stale_reason(home))
        script = self.tmp / "c.py"; script.write_text("import sys; sys.exit(0)\n")
        rc = supervisor.run_supervisor(home, cmd=[PY, str(script)], watchdog=True)
        self.assertEqual(rc, 0); holder.wait(10); self.assertIsNotNone(holder.returncode, "le superviseur fige a ete arrete")

    def test_stop_forces_a_frozen_supervisor(self):
        home = core.Home(self.tmp / "h4").ensure(); home.config.write_text(json.dumps({"coordinator": "https://x"}))
        holder = subprocess.Popen([PY, "-c", "import sys,time,fcntl; f=open(sys.argv[1],'a+'); fcntl.flock(f, fcntl.LOCK_EX); time.sleep(600)", str(home.supervisor_dir / "supervisor.lock")],
                                  start_new_session=True)
        self.addCleanup(lambda: holder.poll() is None and holder.kill())
        (home.supervisor_dir / "supervisor.pid").write_text(str(holder.pid)); supervisor.write_state(home, state="ready", worker_pid=999999); supervisor.beat(home)
        old = time.time() - supervisor.STALE_S - 60; os.utime(home.supervisor_dir / supervisor.BEAT, (old, old)); time.sleep(1)
        t0 = time.time(); r = supervisor.request_stop(home, wait=60)
        self.assertTrue(r["ok"], r); self.assertTrue(r.get("forced")); self.assertLess(time.time() - t0, 30, "pas d'attente de 60 s sur un superviseur fige"); holder.wait(10)

    def test_internal_loop_watch_exits_when_loop_blocks(self):
        home = core.Home(self.tmp / "h3").ensure(); codes = []
        lw = supervisor.LoopWatch(home, limit=0.4, exit=codes.append).start(); time.sleep(1.5); lw.stop()
        self.assertIn(70, codes); self.assertIn("boucle du superviseur bloquee", supervisor.read_state(home)["reason"])


LAUNCHER = """import subprocess, sys, time, pathlib
# lanceur simule : 'loop' = START_WORKER.bat / start_worker.sh (relance apres une sortie, sauf code 2) ; 'once' = lance une fois
mode, w, d = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
while True:
    rc = subprocess.call([sys.executable, '-B', w, str(d)])
    (d / 'launcher.log').open('a').write(f'{rc}\\n')
    if mode == 'once' or rc in (0, 2): break
    time.sleep(0.3)
"""


class DetachedGuardian(unittest.TestCase):
    """Gardien detache (garde 2) : seul acteur, sans superviseur ; lanceur qui relance ou qui s'arrete (fatal)."""
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_ugw_")); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.launcher = self.tmp / "launcher.py"; self.launcher.write_text(LAUNCHER)

    def guardian(self, home, root, relaunch=None):
        env = {**os.environ, "OFSI_AGENT_GUARD_RELAUNCH_S": "3"}
        old = os.environ.copy(); os.environ.update(env); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        p = UG.spawn_watchdog(home.data, root, PY, relaunch=relaunch, relaunch_cwd=str(self.tmp), deadline=3)
        self.assertIsNotNone(p); self.addCleanup(lambda: p.poll() is None and p.kill())
        self.assertTrue((home.data / UG.GUARD_DIR / "update_guard.py").is_file(), "copie du code de l'agent QUI applique")
        return p

    def wait(self, cond, t=60):
        t0 = time.time()
        while time.time() - t0 < t:
            if cond(): return True
            time.sleep(0.2)
        return False

    def launch(self, w, home, mode="loop"):
        return subprocess.Popen([PY, str(self.launcher), mode, str(w), str(home.data)], start_new_session=True)

    def test_import_crash_with_restarting_launcher(self):
        home, root, w = install(self.tmp, "import"); g = self.guardian(home, root); l = self.launch(w, home)
        self.assertTrue(self.wait(lambda: l.poll() is not None), "le lanceur relance jusqu'a l'ancien agent (code 0)")
        self.assertEqual(w.read_text(), OLD); self.assertTrue((home.data / "ran_old.txt").exists())
        self.assertEqual(g.wait(30), 0); self.assertEqual(json.loads((home.data / "agent_update_last.json").read_text())["by"], "gardien")

    def test_hang_is_killed_then_launcher_restarts_old(self):
        home, root, w = install(self.tmp, "hang"); g = self.guardian(home, root); l = self.launch(w, home)
        self.assertTrue(self.wait(lambda: l.poll() is not None), "worker bloque tue par le gardien, puis ancien agent relance par le lanceur")
        self.assertTrue((home.data / "ran_new.txt").exists()); self.assertTrue((home.data / "ran_old.txt").exists()); self.assertEqual(w.read_text(), OLD)

    def test_exit2_launcher_dead_guardian_relaunches(self):
        home, root, w = install(self.tmp, "exit2"); relaunch = [PY, str(self.launcher), "once", str(w), str(home.data)]
        g = self.guardian(home, root, relaunch=relaunch); l = self.launch(w, home, "once")
        l.wait(30); self.assertTrue((home.data / "ran_new.txt").exists())
        self.assertTrue(self.wait(lambda: (home.data / "ran_old.txt").exists()), "lanceur arrete (fatal) : le gardien restaure ET relance")
        self.assertEqual(w.read_text(), OLD)

    def test_no_relaunch_after_wanted_stop(self):
        home, root, w = install(self.tmp, "exit2"); (home.data / "STOPPED").touch()
        relaunch = [PY, str(self.launcher), "once", str(w), str(home.data)]
        os.environ["OFSI_AGENT_GUARD_RELAUNCH_S"] = "1"; self.addCleanup(os.environ.pop, "OFSI_AGENT_GUARD_RELAUNCH_S", None)
        p = UG.spawn_watchdog(home.data, root, PY, relaunch=relaunch, deadline=1, stop_markers=[str(home.data / "STOPPED")])
        p.wait(60); self.assertEqual(w.read_text(), OLD); time.sleep(1); self.assertFalse((home.data / "ran_old.txt").exists(), "arret voulu : jamais relance")

    def test_frozen_supervisor_new_agent_never_started(self):
        """Scenario MSI du 2026-12-17 : sortie 75, superviseur FIGE (verrou tenu, ne relance rien), nouvel agent jamais demarre. Le gardien ne
        restaure PAS un agent qui n'a rien fait : il arrete le superviseur fige et relance ; le nouvel agent (sain) demarre et confirme."""
        home, root, w = install(self.tmp, "good")
        holder = subprocess.Popen([PY, "-c", "import sys,time,fcntl; f=open(sys.argv[1],'a+'); fcntl.flock(f, fcntl.LOCK_EX); time.sleep(600)", str(home.supervisor_dir / "supervisor.lock")],
                                  start_new_session=True)
        self.addCleanup(lambda: holder.poll() is None and holder.kill()); (home.supervisor_dir / "supervisor.pid").write_text(str(holder.pid)); time.sleep(0.5)
        env = {**os.environ, "OFSI_AGENT_GUARD_RELAUNCH_S": "3"}; old = os.environ.copy(); os.environ.update(env); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        g = UG.spawn_watchdog(home.data, root, PY, relaunch=[PY, str(self.launcher), "once", str(w), str(home.data)], deadline=3, supervisor_dir=home.supervisor_dir)
        self.addCleanup(lambda: g.poll() is None and g.kill())
        self.assertTrue(self.wait(lambda: (home.data / "ran_new.txt").exists()), "le nouvel agent a ete lance par le gardien")
        self.assertEqual(g.wait(60), 0); holder.wait(10)
        self.assertEqual(w.read_text(), NEW["good"], "aucun retour arriere : l'agent etait sain, le lanceur etait fige")
        self.assertTrue(json.loads((home.data / "agent_update_last.json").read_text()).get("committed"))
        self.assertIn("superviseur fige", (home.data / UG.GUARD_DIR / "guard.log").read_text())

    def test_committed_update_left_alone(self):
        home, root, w = install(self.tmp, "exit2"); g = self.guardian(home, root)
        time.sleep(0.5); self.assertTrue(AU.commit(home.data)); self.assertEqual(g.wait(30), 0)
        self.assertEqual(w.read_text(), NEW["exit2"]); self.assertIn("(committed)", (home.data / UG.GUARD_DIR / "guard.log").read_text())


def set_version(path, version):
    p = pathlib.Path(path); p.write_text(re.sub(r'^AGENT_VERSION = "[0-9.]+"', f'AGENT_VERSION = "{version}"', p.read_text(), count=1, flags=re.M))


class EndToEndBrokenAgent(unittest.TestCase):
    """VRAI worker 3.4 (paquet ZIP + start_worker.sh) ; le coordinateur lui envoie une version signee 9.3 dont main() sort en code 2 AVANT hello
    (l'import passe : la validation l'accepte). Le lanceur s'arrete (code 2 = fatal) ; le gardien restaure 3.4 et relance start_worker.sh."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); repo = make_code_repo(cls.c.tmp / "repo"); w = repo / "distributed/worker/worker.py"
        set_version(w, "9.3"); w.write_text(w.read_text().replace("def main():\n", "def main():\n    sys.exit(2)                                     # agent defaillant (test)\n", 1))
        git(repo, "commit", "-qam", "agent 9.3 casse"); cls.v = cls.c.release(repo)

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_rollback_and_report(self):
        c = self.c; d = c.tmp / "agent34"; d.mkdir()
        for src, rel in AU.files(ROOT): (d / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, d / rel)
        self.assertEqual(AU.agent_version(d), "3.4")
        tok = c.admin.post("/api/v1/enroll-tokens", {"label": "e2e", "uses": 1})["enroll_token"]
        (d / "worker.json").write_text(json.dumps({"coordinator": c.url, "enroll_token": tok, "name": "BRK", "work_dir": "worker-data", "runtime_root": "", "public_key": c.pk,
                                                   "heartbeat_s": 1, "poll_s": 1, "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "limits": {"min_free_ram_gb": 0.2}}))
        sh = d / "start_worker.sh"; sh.write_text(sh.read_text().replace("sleep 30", "sleep 1"))         # lanceur reel, attente raccourcie
        env = {**os.environ, "OFSI_WORKER_PYTHON": PY, "OFSI_AGENT_GUARD_S": "8", "OFSI_AGENT_GUARD_RELAUNCH_S": "3"}; env.pop("PYTHONPATH", None)
        log = open(d / "launcher.out", "a")
        l = subprocess.Popen(["/bin/sh", str(sh)], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        def cleanup():
            for p in (l,):
                if p.poll() is None: os.killpg(p.pid, 9)
            subprocess.run(["pkill", "-f", str(d)], capture_output=True)
        self.addCleanup(cleanup)
        logs = lambda: (d / "launcher.out").read_text(errors="replace")[-3000:] + "\n" + ((d / "worker-data/agent_guard/guard.log").read_text(errors="replace") if (d / "worker-data/agent_guard/guard.log").exists() else "")
        c.wait(lambda: l.poll() is not None, 120, what=lambda: "le lanceur devait s'arreter (nouvel agent en code 2)\n" + logs())
        self.assertEqual(l.returncode, 2, logs())
        c.wait(lambda: any(e["type"] == "agent_update_failed" and e["data"].get("status") == "rolled_back" for e in c.events()), 120, what=lambda: "rapport rolled_back\n" + logs())
        self.assertEqual(AU.agent_version(d), "3.4"); self.assertIn("gardien", (d / "worker-data/agent_guard/guard.log").read_text())
        last = json.loads((d / "worker-data/agent_update_last.json").read_text()); self.assertEqual(last["by"], "gardien")
        w = next(x for x in c.admin.get("/api/v1/workers") if x["name"] == "BRK"); self.assertEqual(w["agent"], "3.4")


if __name__ == "__main__":
    unittest.main()
