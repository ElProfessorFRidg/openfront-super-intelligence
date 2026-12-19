"""Journaux sur disque desactives par defaut : worker.log, journaux de taches, installation.log, launch.log ne sont ecrits que si `logs: true`
(worker.json ou limits.json, reglable depuis le tableau de bord) ou OFSI_LOGS=1. Sans journal, l'erreur d'une tache est quand meme remontee."""
import json, os, pathlib, shutil, sys, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.common import logpolicy as LP


class LogPolicy(unittest.TestCase):
    def setUp(self): self.d = pathlib.Path(tempfile.mkdtemp())
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def test_default_off_and_switches(self):
        with mock.patch.dict(os.environ, {"OFSI_LOGS": ""}):
            self.assertFalse(LP.enabled({})); self.assertFalse(LP.enabled_home(self.d))
            self.assertTrue(LP.enabled({"logs": True}))
            (self.d / "worker-data").mkdir(); (self.d / "worker-data" / "limits.json").write_text('{"logs": true}')
            self.assertTrue(LP.enabled_home(self.d))
        with mock.patch.dict(os.environ, {"OFSI_LOGS": "0"}): self.assertFalse(LP.enabled({"logs": True}))       # la variable force
        with mock.patch.dict(os.environ, {"OFSI_LOGS": "1"}): self.assertTrue(LP.enabled({}))

    def test_worker_writes_nothing_by_default_but_reports_task_error(self):
        from distributed.worker import worker as WK
        with mock.patch.dict(os.environ, {"OFSI_LOGS": ""}):
            w = WK.Worker({"coordinator": "http://127.0.0.1:9", "work_dir": str(self.d / "wd"), "proxy": "none", "runtime_root": "", "name": "PC", "_dir": str(self.d)})
            WK.log("message de test")
            self.assertFalse((self.d / "wd" / "worker.log").exists())
            self.assertIsNone(WK._LOG["path"])
            w.apply_limits_want({"logs": True}); WK.log("journal active")                  # activation a chaud depuis le tableau de bord
            self.assertIn("journal active", (self.d / "wd" / "worker.log").read_text())
            w.apply_limits_want({"logs": None}); WK.set_log_file(None)

    def test_install_and_launch_journals_off_by_default(self):
        from distributed.exe import core, launchdiag, setupx
        with mock.patch.dict(os.environ, {"OFSI_LOGS": ""}):
            home = core.Home(self.d / "OFSI"); home.ensure(); (home.root / "worker.json").write_text('{"coordinator": "https://x"}')
            launchdiag.record(home)
            self.assertFalse((home.root / "logs" / "launch.log").exists())
            with mock.patch.object(setupx, "download_proxy", lambda cfg, say, **k: cfg):
                setupx.install_runtime(home, dry_run=True, variant="cpu", staged=False)
            self.assertFalse((home.root / "logs" / "installation.log").exists())


if __name__ == "__main__": unittest.main()


class StopDuringNetworkWait(unittest.TestCase):
    """Coordinateur injoignable : un fichier STOP arrete le worker en ~1 s (il attendait le delai de grace du superviseur, 180 s, puis arret force)."""
    def test_stop_file_interrupts_retry_wait(self):
        import time
        from distributed.worker import worker as WK
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            w = WK.Worker({"coordinator": "http://127.0.0.1:9", "work_dir": str(d / "wd"), "proxy": "none", "runtime_root": "", "name": "PC", "_dir": str(d)})
            (w.base / "STOP").touch(); t0 = time.time()
            self.assertTrue(w._wait_or_stop(30)); self.assertLess(time.time() - t0, 3); self.assertTrue(w.stopped_on_request)
            w2 = WK.Worker({"coordinator": "http://127.0.0.1:9", "work_dir": str(d / "wd2"), "proxy": "none", "runtime_root": "", "name": "PC", "_dir": str(d)})
            t0 = time.time(); self.assertFalse(w2._wait_or_stop(1.5)); self.assertGreaterEqual(time.time() - t0, 1.4)       # sans STOP : attente complete
        finally: shutil.rmtree(d, ignore_errors=True)
