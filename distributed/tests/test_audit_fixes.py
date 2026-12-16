"""Regressions des defauts CONFIRMES par l'audit independant (2026-12-01) : chaque test echoue sur l'ancien code."""
import hashlib, json, os, pathlib, shutil, sys, tempfile, threading, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import privacy


class Audit(unittest.TestCase):
    def test_2_checkpoint_not_marked_sent_before_upload(self):
        from distributed.worker import runners
        d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_aud_")); self.addCleanup(shutil.rmtree, d, True)
        r = runners.Run.__new__(runners.Run); r.rd = d / "run"; r.rd.mkdir(); (d / "cache").mkdir(); r.last_ck = None; r.t = {"id": "t"}
        data = b"ck"; sha = hashlib.sha256(data).hexdigest(); (r.rd / "ckpt_latest.pt").write_bytes(data); (r.rd / "ckpt_latest.pt.sha256").write_text(sha)
        self.assertIsNotNone(r.checkpoint(d / "cache")); self.assertIsNotNone(r.checkpoint(d / "cache"), "envoi rate : le meme checkpoint doit etre repropose")
        r.last_ck = sha; self.assertIsNone(r.checkpoint(d / "cache"))                      # seulement apres un envoi reussi

    def test_4_live_dir_is_the_attempt_run_dir_in_multislot(self):
        from distributed.worker import runners
        d = tempfile.mkdtemp(prefix="ofsi_aud_"); self.addCleanup(shutil.rmtree, d, True)
        t = {"id": "t2", "kind": "paired_eval", "lease_id": "l_0123456789abcdef", "_isolate": True, "params": {"trace": 1, "games": 2}}
        r = runners.Eval(t, d, sys.executable, {}, os.path.join(d, "log"))
        try: r.build(agent_paths={"agent_a": pathlib.Path(d) / "a.pt", "agent_b": pathlib.Path(d) / "b.pt"})
        except TypeError: r.build(None, False, {})
        live = [s[s.index("--live-dir") + 1] for s in r.steps if "--live-dir" in s]
        self.assertTrue(live); self.assertTrue(all(x == f"runs/{r.name}" for x in live), (live, r.name)); self.assertIn("_", r.name.replace("dist_", ""))

    def test_5_diag_result_never_overwritten_by_redelivery(self):
        from distributed.coordinator import ext_diag as X
        self.assertTrue(hasattr(X, "DOC_LOCK"))
        src = pathlib.Path(X.__file__).read_text(encoding="utf-8")
        self.assertIn("with DOC_LOCK", src[src.index("def worker_response"):src.index("def _red")]); self.assertIn("with DOC_LOCK", src[src.index("def route_result"):])

    def test_6_gate_catches_all_absolute_paths_private_ipv6_and_signed_urls(self):
        for bad in [r"C:\OFSI\worker.json", r"D:\Jean\runs\x", "/opt/ofsi/data", "/srv/x", "/tmp/abc", "fd00::1", "fe80::1", "https://s3/x?X-Amz-Credential=AKIAXXXXXXXXXXXX%2F2026", r"\\serveur\partage\x"]:
            self.assertEqual(privacy.Gate().check("r/x.json", json.dumps({"v": bad}))["verdict"], "quarantine", bad)
        for ok in ["score 0.5 a 12:30", "ratio 3:1", "https://github.com/o/r", "v1.2.3", "2026-12-01T10:00:00Z", "/api/v1/status", "C: 3 parties"]:
            self.assertEqual(privacy.Gate().check("r/x.json", json.dumps({"v": ok}))["verdict"], "ok", ok)

    def test_7_github_token_never_in_git_argv(self):
        from distributed.coordinator import publisher as PB
        seen = {}
        def fake_run(args, **kw): seen["args"] = args; seen["env"] = kw.get("env", {}); return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
        old = PB.subprocess.run; PB.subprocess.run = fake_run
        try:
            p = PB.Publisher.__new__(PB.Publisher); p.token = "ghp_" + "S" * 36; p.remote = "https://github.com/o/r.git"; p.dir = pathlib.Path(tempfile.gettempdir()); p.author = "a <a@b>"
            p._git("status")
        finally: PB.subprocess.run = old
        self.assertNotIn("S" * 36, " ".join(seen["args"])); self.assertNotIn("extraHeader", " ".join(seen["args"]))
        self.assertEqual(seen["env"].get("GIT_CONFIG_KEY_0"), "http.extraHeader")

    def test_7b_rejected_late_result_does_not_trigger_extensions(self):
        src = (ROOT / "distributed/coordinator/server.py").read_text(encoding="utf-8")
        i = src.index('"/api/v1/worker/complete"'); blk = src[i:i + 600]
        self.assertIn('r.get("accepted")', blk); self.assertLess(blk.index('r.get("accepted")'), blk.index("EXT.on_complete"))


if __name__ == "__main__":
    unittest.main()
