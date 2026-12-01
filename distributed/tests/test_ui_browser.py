"""Verification dans un VRAI navigateur (Chromium via Playwright, Node) : connexion, WebSocket en direct, navigation par pages et clavier, journaux filtres en direct, palette,
diagnostics, alertes, PWA (manifeste + service worker), hors ligne, mobile sans defilement horizontal, aucune erreur JavaScript. Ignore si Node/Playwright sont absents (CI par defaut).
Lancer : NODE_PATH=$(npm root -g) python -m unittest distributed.tests.test_ui_browser -v"""
import os, pathlib, shutil, subprocess, tempfile, threading, time, unittest
from http.server import ThreadingHTTPServer
from distributed.coordinator.server import App, Handler


def have_playwright():
    if not shutil.which("node"): return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, env={**os.environ}).returncode == 0


@unittest.skipUnless(have_playwright(), "Node + Playwright indisponibles")
class Browser(unittest.TestCase):
    def test_console_in_real_browser(self):
        tmp = tempfile.mkdtemp(); app = App(tmp, "admin-token-0123456789abcdef", "read-token-0123456789abcdef"); self.addCleanup(app.stop.set); self.addCleanup(app.store.db.close)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (Handler,), {"app": app})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        enroll = app.store.create_enroll("t"); wid, _ = app.store.enroll(enroll, "PC-demo", {"cores": 8, "ram_gb": 16, "engine": True})
        trigger = pathlib.Path(tmp) / "trigger"; stop = threading.Event()
        def feeder():
            while not stop.wait(0.3):
                if trigger.exists():
                    trigger.unlink()
                    with app.store.lock: app.store.event(app.store.db, "task_failed", "error", task="demo-1", worker=wid, attention=True, error="boom token=SECRET"); app.store.db.commit()
        threading.Thread(target=feeder, daemon=True).start(); self.addCleanup(stop.set)
        env = {**os.environ, "OFSI_URL": f"http://127.0.0.1:{srv.server_port}", "OFSI_TOKEN": "admin-token-0123456789abcdef", "OFSI_TRIGGER": str(trigger), "OFSI_SHOTS": tmp}
        r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("ui_browser_check.js"))], capture_output=True, text=True, env=env, cwd=tmp, timeout=180)
        print(r.stdout, r.stderr); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for needle in ("fresh: \u25cf En direct", "hash: #/journaux", "filtered: 1", "sw: true", "hscroll: false", "js errors: []"): self.assertIn(needle, r.stdout)
        self.assertNotIn("SECRET", r.stdout)


if __name__ == "__main__":
    unittest.main()
