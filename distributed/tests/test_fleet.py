"""Categorie 01 : telemetrie de deploiement. Worker (distributed/worker/deploy.py), ecriture du dernier resultat d'update (updater), hello -> extension `ext_fleet`
(repartition, rollbacks recents, machines en retard), rejet des entrees non conformes, anciens workers inchanges."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.common import ed25519
from distributed.coordinator import ext_fleet as F, extensions as EXT
from distributed.exe import core, updater
from distributed.tests.harness import rmtree_force
from distributed.tests.test_coordinator03 import mk, enroll
from distributed.tests.test_exe import make_release
from distributed.worker import deploy as DEP


class WorkerSide(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_fleet_")).resolve(); self.home = core.Home(self.tmp / "home").ensure()
        self.sk = os.urandom(32); self.home.config.write_text(json.dumps({"coordinator": "https://x", "public_key": ed25519.public_key(self.sk).hex()}))
    def tearDown(self): rmtree_force(self.tmp)

    def test_mode_detection_never_guesses(self):
        self.assertEqual(DEP.run_mode({"OFSI_RUN_MODE": "service"}, tty=False), "service")
        self.assertEqual(DEP.run_mode({"OFSI_RUN_MODE": "task"}, tty=False), "tache")
        self.assertEqual(DEP.run_mode({"INVOCATION_ID": "x"}, tty=False, euid=0), "service")
        self.assertEqual(DEP.run_mode({"INVOCATION_ID": "x"}, tty=False, euid=1000), "tache")
        self.assertEqual(DEP.run_mode({}, tty=True), "console"); self.assertEqual(DEP.run_mode({}, tty=False), "inconnu")
        self.assertEqual(DEP.run_mode({"OFSI_RUN_MODE": "n'importe quoi"}, tty=False), "inconnu")

    def test_collect_without_install_only_mode(self):
        d = DEP.collect(self.tmp / "nowhere" / "worker-data", env={}, tty=False); self.assertEqual(d, {"mode": "inconnu"})

    def test_updater_records_ok_rollback_error_and_worker_reads_them(self):
        env = {"OFSI_HOME": str(self.home.root)}
        mp, pkg = make_release(self.tmp, "2.0.1", self.sk); updater.update(self.home, mp, pkg)
        d = DEP.collect(self.home.data, env=env, tty=False)
        self.assertEqual((d["exe_version"], d["channel"], d["last_update"]["status"], d["last_update"]["version"]), ("2.0.1", "stable", "ok", "2.0.1"))
        mp2, pkg2 = make_release(self.tmp, "2.0.2", self.sk); calls = {"n": 0}
        def flaky(cmd, **kw):
            calls["n"] += 1
            return subprocess.run(cmd, **kw) if calls["n"] == 1 else subprocess.CompletedProcess(cmd, 1, "", "boom")
        with self.assertRaises(updater.UpdateError): updater.update(self.home, mp2, pkg2, runner=flaky)
        d = DEP.collect(self.home.data, env=env, tty=False); self.assertEqual((d["exe_version"], d["last_update"]["status"], d["last_update"]["version"]), ("2.0.1", "rollback", "2.0.2"))
        mp3, pkg3 = make_release(self.tmp, "2.0.3", self.sk, entry_ok=False)
        with self.assertRaises(updater.UpdateError): updater.update(self.home, mp3, pkg3)
        self.assertEqual(DEP.collect(self.home.data, env=env, tty=False)["last_update"]["status"], "erreur")
        updater.update(self.home, mp, pkg, dry_run=True, allow_downgrade=True)                  # un dry-run ne change rien
        self.assertEqual(DEP.collect(self.home.data, env=env, tty=False)["last_update"]["status"], "erreur")
        json.dumps(d)


class Coordinator(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk()
    def tearDown(self): self.app.store.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def hello(self, wid, deploy=None):
        body = {"hw": {}, "agent": "1.5"}
        if deploy is not None: body["deploy"] = deploy
        EXT.worker_hello(self.app, wid, body)

    def get(self, days=14): return EXT.dispatch(self.app, "GET", "/api/v1/x/fleet", {"days": [str(days)]}, {}, "read")

    def test_distribution_behind_rollbacks_and_old_workers(self):
        a, b, c, old = (enroll(self.app, n) for n in ("A", "B", "C", "ancien"))
        now = time.strftime("%Y-%m-%dT%H:%M:%S%z"); stale = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(time.time() - 40 * 86400))
        self.hello(a, {"exe_version": "2.1.0", "channel": "stable", "mode": "service", "last_update": {"status": "ok", "version": "2.1.0", "time": now}})
        self.hello(b, {"exe_version": "2.0.9", "channel": "beta", "mode": "console", "last_update": {"status": "rollback", "version": "2.1.0", "time": now, "why": "auto-test", "code": "UPD_HEALTH"}})
        self.hello(c, {"exe_version": "2.0.9", "channel": "stable", "mode": "tache", "last_update": {"status": "erreur", "version": "2.1.0", "time": stale}})
        self.hello(old)                                                                           # ancien worker : pas de champ deploy
        code, r = self.get(); self.assertEqual(code, 200)
        self.assertEqual((r["n"], r["reported"], r["newest"]), (4, 3, "2.1.0"))
        self.assertEqual(r["versions"], {"2.1.0": 1, "2.0.9": 2, "non rapportee": 1}); self.assertEqual(r["channels"]["beta"], 1); self.assertEqual(r["channels"]["non rapporte"], 1)
        self.assertEqual({x["name"] for x in r["behind"]}, {"B", "C"})                           # l'ancien worker n'est PAS declare en retard (inconnu)
        self.assertEqual([x["name"] for x in r["rollbacks"]], ["B"])                              # l'erreur de C date de 40 j : hors fenetre de 14 j
        self.assertEqual({x["name"] for x in self.get(60)[1]["rollbacks"]}, {"B", "C"})
        m = {x["name"]: x for x in r["machines"]}; self.assertFalse(m["ancien"]["reported"]); self.assertIsNone(m["ancien"]["exe_version"])

    def test_hello_overwrites_and_rejects_garbage(self):
        w = enroll(self.app)
        self.hello(w, {"exe_version": "2.0.0", "channel": "stable", "mode": "console"}); self.hello(w, {"exe_version": "2.0.1", "channel": "stable", "mode": "console"})
        self.assertEqual(self.get()[1]["versions"], {"2.0.1": 1})
        self.hello(w, {"exe_version": "<script>", "channel": "x" * 99, "mode": "root", "last_update": {"status": "pirate"}})       # tout est rejete : l'etat precedent reste
        self.assertEqual(self.get()[1]["versions"], {"2.0.1": 1})
        self.hello(w, "pas un objet"); self.hello(w, [1, 2]); self.assertEqual(self.get()[1]["reported"], 1)
        self.assertIsNone(F.clean({"exe_version": "../../x"})); self.assertEqual(F.clean({"exe_version": 2.1, "mode": "console"}), {"exe_version": "2.1", "mode": "console"})

    def test_http_hello_accepts_optional_deploy_and_old_payload(self):
        import threading
        from distributed.coordinator.server import make_server
        from distributed.common.protocol import Client
        tok = self.app.store.create_enroll("t", uses=0); wid, wt = self.app.store.enroll(tok, "H", {"cores": 4, "ram_gb": 8, "os": "linux"})
        srv = make_server(self.app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            cl = Client(f"http://127.0.0.1:{srv.server_address[1]}", wt)
            r = cl.post("/api/v1/worker/hello", {"hw": {}, "agent": "1.5", "restarted": False, "limits": {}})                    # ancien format
            self.assertEqual(r["worker_id"], wid); self.assertEqual(self.get()[1]["reported"], 0)
            cl.post("/api/v1/worker/hello", {"hw": {}, "agent": "1.5", "restarted": False, "limits": {}, "deploy": {"exe_version": "2.0.0", "channel": "canary", "mode": "service"}})
            r = self.get()[1]; self.assertEqual((r["reported"], r["channels"], r["modes"]), (1, {"canary": 1}, {"service": 1}))
        finally: srv.shutdown(); srv.server_close()


if __name__ == "__main__":
    unittest.main()
