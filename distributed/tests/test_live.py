"""Categorie 07, spectateur en direct : derniere image de replay d'une evaluation tracee EN COURS, bornee et a la demande.
Recorder (fichier LIVE), executeur (lecture bornee), extension coordinateur ext_live (demande admin, heartbeat sans image, route worker dediee,
cadence, taille, bail, nettoyage), aller-retour HTTP et -- si le moteur est installe -- une vraie evaluation (ecriture seulement sur demande, surcout mesure).
Lancer : python -m unittest distributed.tests.test_live -v"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, threading, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from ofsi.rl2 import replay_trace as RT
from distributed.coordinator import ext_live as X
from distributed.coordinator.server import make_server
from distributed.common.protocol import Client, HTTPError
from distributed.tests.test_coordinator03 import mk, claim_one, ADMIN

HW = {"cores": 8, "ram_gb": 16, "os": "linux", "engine": True, "torch": True}


def enroll(app, name="W"): return app.store.enroll(app.store.create_enroll("t", uses=0), name, HW)[0]
from distributed.tests.test_replay import FakeSess
from distributed.worker import runners


class RecorderLive(unittest.TestCase):
    def setUp(self): self.d = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.d, True)

    def test_nothing_written_without_request(self):
        r = RT.Recorder(every=1, size=40, live=str(self.d)); r.capture(FakeSess(), 0, gid=3)
        self.assertEqual(list(self.d.iterdir()), [])                                         # pas de fichier LIVE : aucun ecrit
        r2 = RT.Recorder(every=1, size=40); r2.capture(FakeSess(), 0)                       # pas de dossier : comportement historique intact
        self.assertIsNone(r2.live)

    def test_last_frame_only_after_request_and_bounded(self):
        r = RT.Recorder(every=1, size=40, live=str(self.d)); (self.d / "LIVE").touch()
        for k in range(5): r.capture(FakeSess(), k, gid=7)
        j = json.loads((self.d / "live.json").read_text()); self.assertEqual(j["frame"]["d"], 4); self.assertEqual(j["game"], 7)      # DERNIERE image seulement
        self.assertLessEqual((self.d / "live.json").stat().st_size, RT.LIVE_MAX_BYTES); self.assertEqual(len(RT.decode_owners(j["frame"]["own"], j["gw"], j["gh"])), 100)
        self.assertFalse((self.d / "live.json.tmp").exists()); self.assertEqual(j["unit_types"], RT.UNIT_TYPES)

    def test_oversize_frame_replaced_by_stub(self):
        r = RT.Recorder(every=1, size=40, live=str(self.d)); (self.d / "LIVE").touch(); old = RT.LIVE_MAX_BYTES; RT.LIVE_MAX_BYTES = 100
        try: r.capture(FakeSess(), 0, gid=1)
        finally: RT.LIVE_MAX_BYTES = old
        j = json.loads((self.d / "live.json").read_text()); self.assertIn("too_big", j); self.assertNotIn("frame", j)


class RunnerLive(unittest.TestCase):
    def test_flag_and_bounded_read(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, True)
        run = runners.Eval({"id": "t1", "kind": "eval", "params": {"trace": 1}}, tmp, sys.executable, {}, tmp / "l.log"); run.build()
        self.assertIn("--live-dir", run.steps[0]); self.assertEqual(run.steps[0][run.steps[0].index("--live-dir") + 1], "runs/dist_t1")
        run2 = runners.Eval({"id": "t2", "kind": "eval", "params": {}}, tmp, sys.executable, {}, tmp / "l.log"); run2.build(); self.assertNotIn("--live-dir", run2.steps[0])      # sans trace : rien
        run.live_set(True); self.assertTrue((run.rd / "LIVE").exists()); run.live_set(False); self.assertFalse((run.rd / "LIVE").exists())
        self.assertIsNone(run.live_read()); (run.rd / "live.json").write_text('{"v":1,"frame":{}}'); self.assertEqual(run.live_read()["v"], 1)
        self.assertIsNone(run.live_read())                                                   # deja lue : rien de nouveau, pas de renvoi
        time.sleep(0.01); (run.rd / "live.json").write_text(json.dumps({"x": "y" * 17000})); self.assertIsNone(run.live_read())           # > 16 Ko : jamais lu


def frame(tick=1, pad=0): return {"v": 1, "t": time.time(), "game": 0, "gw": 10, "gh": 10, "W": 100, "H": 100, "self": 2, "names": {"2": "moi"}, "unit_types": RT.UNIT_TYPES,
                                    "frame": {"d": tick, "t": tick * 20, "own": "eJw=", "p": [[2, 5, 6, 7, 1, 0]], "u": []}, "pad": "x" * pad}


class Coordinator(unittest.TestCase):
    def setUp(self):
        self.app, self.tmp = mk(); self.w = enroll(self.app); self.s = self.app.store
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [{"id": "ev", "name": "ev", "kind": "eval", "params": {"trace": 2, "per": 1}, "est_cost": 10, "unit": "seconds"},
                                                                    {"id": "nt", "name": "nt", "kind": "eval", "params": {"per": 1}, "est_cost": 10, "unit": "seconds"}]})
        self.t = claim_one(self.app, self.w, "ev")
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)
    def post(self, **kw): return X.route_frame(self.app, {"body": {"task_id": "ev", "lease_id": self.t["lease_id"], **kw}, "worker": self.w})
    def start(self, tid="ev"): return X.start(self.app, {"match": __import__("re").match(r"(.*)", tid)})
    def get(self): return X.get(self.app, {"match": __import__("re").match(r"(.*)", "ev")})[1]

    def test_start_validation(self):
        self.assertEqual(self.start("zz")[0], 404)
        self.assertEqual(self.start("nt")[0], 409)                                           # tache en attente et non tracee
        self.assertEqual(self.s.kv_get("live.req", {}), {})

    def test_no_request_no_view_and_frames_ignored(self):
        r = {}; X.worker_response(self.app, self.w, r); self.assertNotIn("live_view", r)
        self.assertEqual(self.post(live=frame())[1]["stored"], False); self.assertIsNone(self.get()["frame"])

    def test_full_flow_latest_only_bounded_rate_and_cleanup(self):
        self.assertEqual(self.start()[0], 200); r = {}; X.worker_response(self.app, self.w, r); self.assertEqual(r["live_view"], {"task_id": "ev"})
        other = enroll(self.app, "W2"); r2 = {}; X.worker_response(self.app, other, r2); self.assertNotIn("live_view", r2)      # seulement la machine qui execute la tache
        self.assertEqual(self.post(live=frame(1))[1], {"stored": True}); self.assertEqual(self.post(live=frame(2))[1]["stored"], False)           # cadence : trop rapproche
        old = self.s.kv_get("live.frame.ev"); old["received"] -= 10; self.s.kv_set("live.frame.ev", old); self.assertTrue(self.post(live=frame(3))[1]["stored"])
        g = self.get(); self.assertEqual(g["frame"]["frame"]["d"], 3); self.assertLess(g["age_s"], 5); self.assertTrue(g["requested"])             # derniere image, pas d'historique
        self.assertEqual(self.post(live=frame(4, pad=17000))[0], 413)                        # > 16 Ko refuse
        self.assertEqual(X.route_frame(self.app, {"body": {"task_id": "ev", "lease_id": "autre", "live": frame()}, "worker": self.w})[0], 409)       # mauvais bail
        self.assertEqual(X.route_frame(self.app, {"body": {"task_id": "ev", "lease_id": self.t["lease_id"], "live": frame()}, "worker": other})[0], 409)   # mauvaise machine
        X.on_complete(self.app, "ev", {}); self.assertIsNone(self.s.kv_get("live.frame.ev")); self.assertEqual(self.s.kv_get("live.req"), {})

    def test_heartbeat_size_unchanged_and_expiry(self):
        self.start(); r = {}; X.worker_response(self.app, self.w, r); self.assertLess(len(json.dumps(r)), 100)             # le canal de controle ne porte aucune image
        self.post(live=frame()); req = self.s.kv_get("live.req"); req["ev"] = time.time() - 1; self.s.kv_set("live.req", req)
        r = {}; X.worker_response(self.app, self.w, r); self.assertNotIn("live_view", r); X.tick(self.app); self.assertIsNone(self.s.kv_get("live.frame.ev")); self.assertFalse(self.get()["requested"])

    def test_stop_and_max_active(self):
        self.start(); X.stop(self.app, {"match": __import__("re").match(r"(.*)", "ev")}); self.assertEqual(self.s.kv_get("live.req"), {})
        self.s.kv_set("live.req", {f"x{i}": time.time() + 99 for i in range(X.MAX_ACTIVE)}); self.assertEqual(self.start()[0], 429)


class Http(unittest.TestCase):
    def test_admin_start_worker_view_frame_reader_get(self):
        app, tmp = mk(); srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start(); url = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            tok = app.store.create_enroll("t", uses=0); wid, wt = app.store.enroll(tok, "W", HW); adm = Client(url, ADMIN); wk = Client(url, wt)
            app.planner.submit({"experiment": {"id": "e"}, "tasks": [{"id": "ev", "name": "ev", "kind": "eval", "params": {"trace": 1}, "est_cost": 10, "unit": "seconds"}]})
            t = wk.post("/api/v1/worker/claim", {})["task"]
            with self.assertRaises(HTTPError): wk.post("/api/v1/x/live/ev/start", {})                       # un worker ne demande rien
            adm.post("/api/v1/x/live/ev/start", {}); hb = wk.post("/api/v1/worker/heartbeat", {"task_id": "ev", "lease_id": t["lease_id"], "progress": {}})
            self.assertEqual(hb["live_view"], {"task_id": "ev"}); self.assertNotIn("frame", json.dumps(hb))
            self.assertTrue(wk.post("/api/v1/worker/live/frame", {"task_id": "ev", "lease_id": t["lease_id"], "live": frame(5)})["stored"])
            g = adm.get("/api/v1/x/live/ev"); self.assertEqual(g["frame"]["frame"]["d"], 5); self.assertTrue(g["running"])
            adm.post("/api/v1/x/live/ev/stop", {}); self.assertIsNone(adm.get("/api/v1/x/live/ev")["frame"])
        finally: srv.shutdown(); srv.server_close(); app.store.db.close(); shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless((ROOT / "vendor/openfront-engine/node_modules").is_dir() and (ROOT / ".venv").is_dir(), "moteur non installe (./ofsi.sh setup)")
class RealEngine(unittest.TestCase):
    def run_eval(self, tmp, flag):
        py = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"); run = tmp / ("a" if flag else "b"); run.mkdir()
        if flag: (run / "LIVE").touch()
        env = {**os.environ, "PATH": str(ROOT / "tools/node24/node_modules/.bin") + os.pathsep + os.environ["PATH"]}; t0 = time.time()
        r = subprocess.run([str(py), "-u", "ofsi/rl2/eval2.py", "--agent", "teacher", "--per", "1", "--difficulties", "Easy", "--maps", "heldout", "--bots", "12", "--envs", "4", "--max-steps", "60", "--seed0", "3100000",
                            "--trace", "1", "--frame-every", "3", "--trace-out", str(run / "t.json"), "--out", str(run / "e.json"), "--live-dir", str(run)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
        self.assertEqual(r.returncode, 0, r.stdout[-800:] + r.stderr[-800:]); return run, time.time() - t0

    def test_live_written_only_on_request_and_within_bound(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, True)
        off, s_off = self.run_eval(tmp, False); on, s_on = self.run_eval(tmp, True)
        self.assertFalse((off / "live.json").exists())                                       # sans demande : rien d'ecrit
        sz = (on / "live.json").stat().st_size; j = json.loads((on / "live.json").read_text()); self.assertLessEqual(sz, RT.LIVE_MAX_BYTES); self.assertNotIn("too_big", j)
        self.assertEqual(len(RT.decode_owners(j["frame"]["own"], j["gw"], j["gh"])), j["gw"] * j["gh"])
        print(f"\n[direct reel] live.json {sz} octets ; evaluation courte sans direct {s_off:.1f} s, avec direct {s_on:.1f} s")


if __name__ == "__main__":
    unittest.main()
