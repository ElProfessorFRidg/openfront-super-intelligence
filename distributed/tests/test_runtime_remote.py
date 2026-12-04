"""Installation / reparation du runtime depuis le tableau de bord (ext_runtime + worker/runtime_remote) : commande livree par claim/heartbeat, progression
stockee, bornee et expurgee, resultat et evenements, refus en lecture seule, expiration ; cote worker : thread d'installation avec un Installer SIMULE,
refus si une tache tourne, mise a jour de worker.json + redemarrage propre, rapport `system`. Aucun vrai PyTorch/Node n'est installe ici (non teste sur un vrai PC Windows)."""
import json, os, pathlib, shutil, sys, tempfile, threading, time, types, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import ext_runtime as X
from distributed.coordinator.server import App, make_server
from distributed.common.protocol import Client, HTTPError
from distributed.worker import runtime_remote as RR, worker as WK
from distributed.exe import runtime as R

ADMIN = "a" * 32; READ = "r" * 32
GH = "ghp_" + "Q" * 36


def _tmp(prefix):
    base = os.environ.get("OFSI_TEST_TMP")
    if base: os.makedirs(base, exist_ok=True)
    return tempfile.mkdtemp(prefix=prefix, dir=base or None)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = _tmp("ofsi_rt_"); self.app = App(pathlib.Path(self.tmp) / "c", ADMIN, READ)
        self.srv = make_server(self.app, "127.0.0.1", 0); threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        tok = self.app.store.create_enroll("t", uses=0); self.wid, self.wt = self.app.store.enroll(tok, "PC-A", {"cores": 4, "ram_gb": 8, "os": "linux"})
        self.wid2, self.wt2 = self.app.store.enroll(tok, "PC-B", {"cores": 4, "ram_gb": 8, "os": "linux"})
        self.adm = Client(self.url, ADMIN, proxy="none"); self.rd = Client(self.url, READ, proxy="none"); self.wk = Client(self.url, self.wt, proxy="none"); self.wk2 = Client(self.url, self.wt2, proxy="none")

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.app.stop.set(); self.app.store.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def events(self, typ): return [e for e in self.app.store.q("SELECT type,attention,data FROM events") if e["type"] == typ]

    def view(self, wid=None): return self.adm.get(f"/api/v1/x/runtime/{wid or self.wid}?lines=500")


class Coordinator(Base):
    def test_variants_match_installer_matrix(self):
        self.assertEqual(set(X.VARIANTS), {"cpu"} | {v for _, v in R.CUDA_MATRIX}); self.assertEqual(set(X.STEPS), set(R.STEPS))

    def test_read_only_and_validation(self):
        with self.assertRaises(HTTPError) as c: self.rd.post(f"/api/v1/x/runtime/{self.wid}/install", {})
        self.assertEqual(c.exception.code, 403)
        self.assertIsNone(self.rd.get(f"/api/v1/x/runtime/{self.wid}")["job"])                                  # lecture : permise
        for bad in ({"variant": "rocm"}, {"variant": "cu999"}):
            with self.assertRaises(HTTPError) as c: self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", bad)
            self.assertEqual(c.exception.code, 400)
        with self.assertRaises(HTTPError): self.adm.post("/api/v1/x/runtime/inconnu/install", {})
        self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {"variant": "cu132"})
        with self.assertRaises(HTTPError) as c: self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})   # une seule a la fois
        self.assertEqual(c.exception.code, 400)

    def test_delivery_progress_bounded_redacted_and_result(self):
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {"variant": "cu132", "repair": False})["job"]["job"]
        self.assertNotIn("runtime_install", self.wk2.post("/api/v1/worker/claim", {}))                        # jamais livree a une autre machine
        r = self.wk.post("/api/v1/worker/claim", {}); self.assertEqual(r["runtime_install"], {"job": jid, "variant": "cu132", "repair": False})
        self.assertNotIn("runtime_install", self.wk.post("/api/v1/worker/heartbeat", {}))                     # pas de relivraison immediate
        with self.assertRaises(HTTPError) as c: self.wk2.post("/api/v1/worker/runtime/progress", {"job": jid, "lines": ["x"]})
        self.assertEqual(c.exception.code, 404)
        leak = f"     Downloading torch-2.15 depuis /home/alice/secret/OFSI token={GH} 10.1.2.3"
        self.wk.post("/api/v1/worker/runtime/progress", {"job": jid, "lines": ["[venv] ...", "[pip] ...", leak, "x" * 5000]})
        for i in range(6): self.wk.post("/api/v1/worker/runtime/progress", {"job": jid, "lines": [f"ligne {i}-{k}" for k in range(150)]})
        v = self.view(); j = v["job"]; log = "\n".join(j["log"])
        self.assertEqual(j["status"], "running"); self.assertEqual(j["step"], "pip"); self.assertLessEqual(len(j["log"]), X.LOG_MAX)
        self.assertEqual(j["lines_total"], 4 + 6 * 150); self.assertTrue(all(len(l) <= X.LINE_MAX for l in j["log"]))
        allj = json.dumps(self.app.store.kv_get("rt.job." + jid))
        for secret in ("alice", GH, "10.1.2.3"): self.assertNotIn(secret, allj)
        self.assertIn("ligne 5-149", log)
        with self.assertRaises(HTTPError) as c: self.wk.post("/api/v1/worker/runtime/progress", {"job": jid, "lines": ["y" * 1000] * 100})
        self.assertEqual(c.exception.code, 413)
        st = [w for w in self.adm.get("/api/v1/workers") if w["id"] == self.wid][0]; self.assertEqual(st["runtime_job"]["status"], "running")
        sysb = {"runtime": {"present": True, "variant": "cu132", "torch": "2.15.0+cu132", "cuda": True, "smoke_ok": True, "smoke": [{"name": "cuda_compute", "ok": True}]},
                "engine": {"ok": True}, "gpus": [{"name": "RTX 5070", "driver": "580.88", "vram_gb": 12}], "autostart": {"mode": "task", "admin": True}, "launch": "service",
                "agent": "1.8", "secret": GH}
        self.wk.post("/api/v1/worker/runtime/result", {"job": jid, "ok": True, "variant": "cu132", "smoke": {"ok": True, "checks": [{"name": "cuda_compute", "ok": True, "detail": "calcul GPU reel"}]},
                                                       "steps": [{"step": "pip", "seconds": 12}], "tail": ["fin"], "restart": True, "system": sysb})
        self.assertEqual(self.wk.post("/api/v1/worker/runtime/result", {"job": jid, "ok": False}).get("duplicate"), True)   # renvoi : compte une fois
        v = self.view(); self.assertEqual(v["job"]["status"], "done"); self.assertTrue(v["job"]["result"]["smoke"]["ok"])
        self.assertEqual(v["system"]["runtime"]["variant"], "cu132"); self.assertEqual(v["system"]["autostart"]["mode"], "task"); self.assertNotIn("secret", v["system"])
        ev = self.events("runtime_install_ok"); self.assertEqual(len(ev), 1); self.assertEqual(ev[0]["attention"], 0)
        st = [w for w in self.adm.get("/api/v1/workers") if w["id"] == self.wid][0]; self.assertEqual(st["system"]["gpus"][0]["driver"], "580.88"); self.assertEqual(st["runtime_job"]["status"], "done")
        self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {"repair": True})                                # nouvelle demande possible apres la fin

    def test_failure_refusal_expiry_and_hello(self):
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})["job"]["job"]; self.wk.post("/api/v1/worker/claim", {})
        self.wk.post("/api/v1/worker/runtime/result", {"job": jid, "ok": False, "error": "RuntimeError: pip install : ERROR: No matching distribution (/home/bob/x)"})
        v = self.view(); self.assertEqual(v["job"]["status"], "failed"); self.assertIn("No matching", v["job"]["error"]); self.assertNotIn("bob", v["job"]["error"])
        ev = self.events("runtime_install_failed"); self.assertEqual(len(ev), 1); self.assertEqual(ev[0]["attention"], 1)
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})["job"]["job"]; self.wk.post("/api/v1/worker/heartbeat", {})
        self.wk.post("/api/v1/worker/runtime/progress", {"job": jid, "state": "refused", "reason": "une tache tourne"})
        self.assertEqual(self.view()["job"]["status"], "refused")
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})["job"]["job"]                         # machine qui ne se presente plus
        j = self.app.store.kv_get("rt.job." + jid); j["created"] -= X.EXPIRE_S + 1; self.app.store.kv_set("rt.job." + jid, j)
        X.tick(self.app); self.assertEqual(self.view()["job"]["status"], "expired")
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})["job"]["job"]; self.wk.post("/api/v1/worker/claim", {})
        self.wk.post("/api/v1/worker/runtime/progress", {"job": jid, "lines": ["[pip] ..."]})
        j = self.app.store.kv_get("rt.job." + jid); j["updated"] -= X.STALE_S + 1; self.app.store.kv_set("rt.job." + jid, j)
        X.tick(self.app); self.assertEqual(self.view()["job"]["status"], "failed")
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})["job"]["job"]
        self.adm.post(f"/api/v1/x/runtime/{self.wid}/cancel", {}); self.assertEqual(self.view()["job"]["status"], "cancelled")
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "1.8", "system": {"runtime": {"present": False}, "launch": "n'importe quoi", "autostart": {"mode": "hack"}}})
        s = self.view()["system"]; self.assertFalse(s["runtime"]["present"]); self.assertEqual(s["launch"], "inconnu"); self.assertEqual(s["autostart"]["mode"], "")


class FakeInstaller:
    def __init__(self, home, variant, cfg, log, gate=None, fail=None):
        self.p = types.SimpleNamespace(root=home.root / "runtime" / variant); self.variant = variant; self.log = log; self.meta = {}; self.gate = gate; self.fail = fail; self.calls = []

    def install(self, only=None, force=False):
        self.calls.append(("install", force)); self.log("[venv] ..."); self.log("[pip] ...")
        self.log("     Collecting torch==2.15.0"); self.log(f"     Downloading https://download.pytorch.org/x.whl ({pathlib.Path.home()}/cache)")
        if self.gate: self.gate.wait(10)
        self.log("     ... toujours en cours (30 s ; gros telechargement possible, ne fermez pas la fenetre)")
        if self.fail: raise RuntimeError(self.fail)
        sm = {"ok": True, "checks": [{"name": "python_torch", "ok": True, "detail": "2.15"}]}
        self.p.root.mkdir(parents=True, exist_ok=True); (self.p.root / "install.json").write_text(json.dumps({"variant": self.variant, "smoke": sm, "installed": "2026-12-02T10:00:00", "node": "24.22.3"}))
        return {"ok": True, "variant": self.variant, "root": str(self.p.root), "steps": [{"step": "venv", "seconds": 1}], "smoke": sm}

    def repair(self): self.calls.append(("repair",)); return self.install(force=True)


class WorkerSide(Base):
    def setUp(self):
        super().setUp(); RR.FLUSH_S = 0.1
        self.pkg = pathlib.Path(self.tmp) / "pkg"; self.pkg.mkdir(); self.pkg = self.pkg.resolve()      # Windows : chemin long (C:\Users\RUNNER~1 -> runneradmin), comme Home() le resout
        cfg = {"coordinator": self.url, "work_dir": str(self.pkg / "worker-data"), "proxy": "none", "runtime_root": "", "name": "PC-A", "_dir": str(self.pkg)}
        (self.pkg / "worker.json").write_text(json.dumps({k: v for k, v in cfg.items() if k != "_dir"}))
        self.w = WK.Worker(cfg); self.w.state.update(worker_id=self.wid, token=self.wt); self.w.client.token = self.wt
        self.w.hw = {"gpus": [{"name": "RTX 3060", "driver": "581.15", "vram_gb": 12}], "engine": False, "engine_error": f"moteur absent dans {self.pkg}/vendor", "torch": False, "python": "3.12.1"}
        self.inst = []

    def factory(self, **kw):
        def f(home, variant, cfg, log):
            i = FakeInstaller(home, variant, cfg, log, **kw); self.inst.append(i); return i
        return f

    def wait(self, cond, t=10):
        end = time.time() + t
        while time.time() < end:
            if cond(): return True
            time.sleep(0.05)
        self.fail("delai depasse")

    def test_system_report_in_hello(self):
        self.w.hello(False); s = self.view()["system"]
        self.assertFalse(s["runtime"]["present"]); self.assertEqual(s["gpus"][0]["driver"], "581.15"); self.assertEqual(s["agent"], WK.AGENT_VERSION)
        self.assertIn(s["autostart"]["mode"], ("unsupported", "task", "user", "none", "error")); self.assertIn(s["launch"], X.LAUNCH)
        self.assertNotIn(str(self.pkg), json.dumps(s))

    def test_refused_when_task_running(self):
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {})["job"]["job"]
        self.w.rt.factory = self.factory(); self.w.state["current"] = {"task_id": "t1", "lease_id": "l1"}
        self.assertFalse(self.w.on_command({"runtime_install": {"job": jid, "variant": None, "repair": False}}))
        self.assertFalse(self.w.rt.running); self.assertEqual(self.inst, []); self.assertEqual(self.view()["job"]["status"], "refused")

    def test_install_thread_progress_config_and_restart(self):
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {"variant": "cpu"})["job"]["job"]
        gate = threading.Event(); self.w.rt.factory = self.factory(gate=gate)
        r = self.wk.post("/api/v1/worker/claim", {}); t0 = time.time(); self.assertFalse(self.w.on_command(r)); self.assertLess(time.time() - t0, 2)   # jamais bloquant
        self.assertTrue(self.w.rt.running); self.assertEqual(self.w.locally_paused(), "installation du moteur en cours")             # aucune tache pendant l'installation
        self.wait(lambda: len(self.inst) == 1); self.w.on_command(r); time.sleep(0.2); self.assertEqual(len(self.inst), 1)                                                                 # relivraison ignoree
        self.wait(lambda: self.view()["job"]["step"] == "pip")
        gate.set(); self.wait(lambda: self.view()["job"]["status"] == "done")
        self.wait(lambda: self.w.stop_evt.is_set()); self.assertTrue(self.w.restarting)                                               # redemarrage propre (pas de STOPPED)
        v = self.view(); log = "\n".join(v["job"]["log"])
        self.assertIn("Collecting torch", log); self.assertIn("toujours en cours", log); self.assertNotIn(str(pathlib.Path.home()), log)
        self.assertEqual(json.loads((self.pkg / "worker.json").read_text())["runtime_root"], str(self.pkg / "runtime" / "cpu"))
        self.assertTrue(v["system"]["runtime"]["present"]); self.assertEqual(v["system"]["runtime"]["variant"], "cpu"); self.assertTrue(v["system"]["runtime"]["smoke_ok"])
        self.assertFalse((self.pkg / "worker-data" / "STOPPED").exists())

    def test_install_failure_reports_error_and_tail_without_restart(self):
        jid = self.adm.post(f"/api/v1/x/runtime/{self.wid}/install", {"variant": "cu132", "repair": True})["job"]["job"]
        self.w.rt.factory = self.factory(fail=f"pip : ERROR: No matching distribution found for torch==2.15.0+cu132 ({self.pkg})")
        self.w.on_command(self.wk.post("/api/v1/worker/heartbeat", {}))
        self.wait(lambda: self.view()["job"]["status"] == "failed")
        v = self.view()["job"]; self.assertIn("No matching distribution", v["error"]); self.assertNotIn(str(self.pkg), json.dumps(v)); self.assertTrue(v["result"]["tail"])
        self.assertFalse(self.w.restarting); self.assertFalse(self.w.stop_evt.is_set()); self.assertEqual(self.inst[0].calls[0], ("install", True))
        self.assertEqual(json.loads((self.pkg / "worker.json").read_text())["runtime_root"], "")
        self.assertEqual(self.w.locally_paused(), "")


if __name__ == "__main__":
    unittest.main()
