"""Console a distance : boutons « Copier la commande / le resultat / les deux » et « Copier tout l'historique » dans un VRAI navigateur (Chromium/Playwright) :
contenu exact du presse-papiers (horodatage, PC, type, code, statut, sortie ; historique en ordre chronologique), retour « Copie », repli si le presse-papiers est refuse.
Ignore si Node/Playwright sont absents. Lancer : NODE_PATH=$(npm root -g) python -m unittest distributed.tests.test_rcmd_copy_browser -v"""
import json, os, pathlib, subprocess, tempfile, threading, time, unittest
from distributed.coordinator.server import App, make_server
from distributed.tests.test_ui_browser import have_playwright

ADMIN = "admin-token-0123456789abcdef"
SHOT = os.environ.get("OFSI_SHOT", str(pathlib.Path(tempfile.gettempdir()) / "rcmd_copy.png"))


@unittest.skipUnless(have_playwright(), "Node + Playwright indisponibles")
class CopyButtons(unittest.TestCase):
    def test_copy_buttons(self):
        app = App(tempfile.mkdtemp(), ADMIN); self.addCleanup(app.stop.set); s = app.store
        wid = s.enroll(s.create_enroll("t"), "PC-RTX5060", {"cores": 16, "ram_gb": 32, "os": "windows"})[0]
        with s.tx() as db: db.execute("UPDATE workers SET agent='2.9' WHERE id=?", (wid,))
        s.kv_set("rt.w." + wid, {"system": {"remote_commands": True}})
        t0 = time.time() - 600
        s.kv_set("rcmd.w." + wid, [
            {"id": "rc_premiere", "kind": "powershell", "code": "Get-Process | Select -First 3", "timeout": 60, "status": "done", "t": t0, "done_t": t0 + 2, "output": "Id ProcessName\n 4 System", "exit_code": 0, "seconds": 1.4, "sends": 1},
            {"id": "rc_seconde", "kind": "cmd", "code": "nvidia-smi", "timeout": 60, "status": "sent", "t": t0 + 300, "output": "", "sends": 1}])
        srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.shutdown); self.addCleanup(srv.server_close)
        js = pathlib.Path(__file__).with_name("rcmd_copy_check.js")
        r = subprocess.run(["node", str(js), f"http://127.0.0.1:{srv.server_port}", ADMIN, wid, SHOT], capture_output=True, text=True, timeout=180, env={**os.environ})
        o = json.loads(r.stdout.strip().splitlines()[-1]); self.assertNotIn("fatal", o, r.stderr)
        self.assertEqual(o["errors"], []); self.assertEqual(o["cmd"], "nvidia-smi")                              # historique : la plus recente en tete
        self.assertEqual(o["cmd_label"], "Copié"); self.assertEqual(o["out"], "Id ProcessName\n 4 System")      # sortie de rc_premiere (2e carte)
        self.assertTrue(o["out_disabled"])                                                                        # commande en cours sans sortie : bouton desactive
        b = o["both"]
        for part in ("=== Commande rc_seconde ===", "PC : PC-RTX5060 (" + wid + ")", "Type : cmd", "Statut : sent", "--- Commande ---\nnvidia-smi", "(aucune sortie)", "Horodatage : "): self.assertIn(part, b)
        a = o["all"]; self.assertLess(a.index("rc_premiere"), a.index("rc_seconde"))                             # ordre chronologique
        for part in ("Type : PowerShell", "Code de sortie : 0 · durée 1.4 s", "Statut : done", "Id ProcessName\n 4 System"): self.assertIn(part, a)
        self.assertEqual(o["all_label"], "Copié"); self.assertIn(o["fallback_label"], ("Copié", "Sélectionné : Ctrl C"))
        self.assertTrue(pathlib.Path(SHOT).exists())


if __name__ == "__main__": unittest.main()
