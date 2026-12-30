"""Categorie 03 : garde-fous P0 (checkpoints confirmes, contrat de fin), classification/retry/disjoncteur, separation public/prive, stockage prive verifie,
superviseur « Pilotage » (dry-run, auto borne, annulation, incidents). Tests en processus (sans HTTP) sur une vraie base SQLite, plus quelques appels HTTP reels."""
import base64, hashlib, io, json, os, pathlib, shutil, subprocess, sys, tempfile, threading, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import planner as P, pilot, privacy, incidents
from distributed.coordinator.server import App, make_server
from distributed.coordinator.store import J, L
from distributed.coordinator.privstore import PrivateStore, LocalDirBackend, HFBackend
from distributed.coordinator.publisher import Publisher
from distributed.common.protocol import Client

ADMIN = "t" * 32
VER = {"version": "v_test1", "commit": "c" * 40, "compat": {"engine": "e1", "model": "m1", "eval": "ev1", "train": "t1"}, "bundle_sha256": "b" * 64}


def mk():
    tmp = tempfile.mkdtemp(prefix="ofsi_c03_"); app = App(pathlib.Path(tmp) / "c", ADMIN); app.store.add_version(VER, status="approved"); return app, tmp


def enroll(app, name="W", cores=8):
    tok = app.store.create_enroll("t", uses=0); wid, wt = app.store.enroll(tok, name, {"cores": cores, "ram_gb": 16, "os": "linux"}); return wid


def syn(tid, **kw):
    return {"id": tid, "name": tid, "kind": "synthetic", "params": {"steps": 3, "tag": tid}, "est_cost": 10, "unit": "seconds", "max_attempts": kw.pop("max_attempts", 3), **kw}


def put_art(app, data, kind="checkpoint", task=None):
    sha = hashlib.sha256(data).hexdigest(); st, _ = app.store.put_artifact(sha, io.BytesIO(data), len(data), kind, "x.pt", "w", task); assert st in (200, 201); return sha


def claim_one(app, wid, tid):
    r = app.planner.claim(wid); assert r["task"] and r["task"]["id"] == tid, r; return r["task"]


def finish(app, wid, task, outcome="succeeded", **kw):
    return app.planner.complete(wid, {"task_id": task["id"], "lease_id": task["lease_id"], "result_id": "r_" + os.urandom(4).hex(), "outcome": outcome, **kw})


class Guards(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app)
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_unconfirmed_checkpoint_is_never_kept(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        fake = "a" * 64                                               # declare par le worker, jamais televerse
        self.app.planner.heartbeat(self.w, {"task_id": "t1", "lease_id": t["lease_id"], "checkpoint_sha": fake, "progress": {"step": 1}})
        self.assertEqual(self.app.store.q1("SELECT checkpoint_sha FROM tasks WHERE id='t1'")["checkpoint_sha"], "")
        self.assertTrue(any(e["type"] == "checkpoint_unconfirmed" for e in self.app.store.q("SELECT type FROM events")))
        real = put_art(self.app, b"vrai checkpoint " * 100, task="t1")
        self.app.planner.heartbeat(self.w, {"task_id": "t1", "lease_id": t["lease_id"], "checkpoint_sha": real})
        self.assertEqual(self.app.store.q1("SELECT checkpoint_sha FROM tasks WHERE id='t1'")["checkpoint_sha"], real)
        # fichier tronque sur disque : plus « confirme »
        p = self.app.store.artifact_path(real); p.write_bytes(p.read_bytes()[:10]); self.assertFalse(self.app.store.artifact_confirmed(real))
        self.assertFalse(self.app.store.artifact_confirmed("zz")); self.assertFalse(self.app.store.artifact_confirmed(None))

    def test_completion_contract(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        with self.assertRaises(ValueError): finish(self.app, self.w, t, outcome="gagne")
        r = finish(self.app, self.w, t, result={"summary": "ok", "score": float("nan")}, checkpoint_sha="b" * 64, artifacts=[{"sha": "c" * 64, "kind": "eval"}])
        self.assertTrue(r["accepted"]); row = self.app.store.q1("SELECT status, error_class, reason, checkpoint_sha FROM tasks WHERE id='t1'")
        # STR-077C : NaN refuse ET jamais un succes -> echec de validation (classe data, pas de reprise aveugle)
        self.assertEqual(row["checkpoint_sha"], ""); self.assertEqual(row["status"], "failed"); self.assertEqual(row["error_class"], "data")
        self.assertIn("valeur non finie", row["reason"])

    def test_large_result_truncated(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        finish(self.app, self.w, t, result={"summary": "gros", "blob": "x" * 700000})
        row = self.app.store.q1("SELECT status, reason FROM tasks WHERE id='t1'")      # STR-077C : tronque -> jamais un succes
        self.assertEqual(row["status"], "failed"); self.assertIn("tronqué", row["reason"])
        self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM events WHERE type='result_truncated'")["n"], 1)


class Pulse(unittest.TestCase):
    """Taches sans metrics.jsonl (eval, script...) : le coordinateur enregistre un point « pouls » (au plus 1/60 s), sans jamais prendre sa place quand le worker envoie ses metriques."""
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app)
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def _rows(self, tid): return [json.loads(r["row"]) for r in self.app.store.q("SELECT row FROM metrics WHERE task_id=? ORDER BY id", (tid,))]

    def test_pulse_for_task_without_metrics_throttled(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        hb = {"task_id": "t1", "lease_id": t["lease_id"], "live": {"load1": 3.5, "ram_avail_gb": 9.0, "gpu_util": [42], "vram_free_gb": []}}
        self.app.planner.heartbeat(self.w, hb); self.app.planner.heartbeat(self.w, hb)        # deuxieme appel < 60 s : pas de doublon
        rows = self._rows("t1"); self.assertEqual(len(rows), 1); r = rows[0]
        self.assertEqual((r["source"], r["update"], r["load1"], r["ram_avail_gb"], r["gpu_util_0"]), ("coordinateur", 1, 3.5, 9.0, 42)); self.assertGreaterEqual(r["elapsed_s"], 0)
        self.app.planner.PULSE_EVERY_S = 0; self.app.planner.heartbeat(self.w, hb); self.assertEqual([x["update"] for x in self._rows("t1")], [1, 2])
        self.assertEqual(json.loads(self.app.store.q1("SELECT progress FROM tasks WHERE id='t1'")["progress"])["source"], "coordinateur")

    def test_no_pulse_when_worker_sends_metrics_or_progress(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        self.app.planner.heartbeat(self.w, {"task_id": "t1", "lease_id": t["lease_id"], "progress": {"update": 5, "score": 1.0}, "metrics": [{"update": 5, "score": 1.0}], "live": {"load1": 1.0}})
        rows = self._rows("t1"); self.assertEqual(len(rows), 1); self.assertNotIn("source", rows[0]); self.assertEqual(rows[0]["score"], 1.0)


class Failures(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app); self.w2 = enroll(self.app, "W2")
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_classification(self):
        c = incidents.classify
        self.assertEqual(c("CUDA error: no kernel image")[0], "gpu"); self.assertEqual(c("OSError [Errno 28] No space left on device")[0], "disk")
        self.assertEqual(c("ConnectionResetError: [WinError 10054]")[0], "network"); self.assertEqual(c("ModuleNotFoundError: No module named torch")[0], "env")
        self.assertEqual(c("loss is nan at step 4")[0], "diverge"); self.assertEqual(c("", 137)[0], "oom"); self.assertEqual(c("boum")[0], "crash")
        self.assertEqual(c("ssl.SSLError: CERTIFICATE_VERIFY_FAILED")[0], "network")
        # un chemin de venv dans une trace (C:\\...\\.venv\\Scripts\\python.exe) ne doit PAS classer l'erreur en « env » (bug reel du 2026-12-02 : toutes les erreurs l'etaient)
        self.assertEqual(c('File "C:\\OFSI\\runtime\\cu132\\.venv\\Lib\\site-packages\\x.py", line 3\nKeyError: obs')[0], "crash")
        self.assertEqual(c("/home/u/.venv/bin/python: boum")[0], "crash"); self.assertEqual(c("echec de creation du venv")[0], "env")
        for k in incidents.CLASSES: self.assertIn(k, incidents.POLICY)

    def test_network_retries_with_backoff_not_immediately(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        r = finish(self.app, self.w, t, outcome="failed", error="ConnectionResetError: reset", exit_code=1); self.assertTrue(r["retry"]); self.assertEqual(r["error_class"], "network")
        row = self.app.store.q1("SELECT status, not_before FROM tasks WHERE id='t1'"); self.assertEqual(row["status"], "ready"); self.assertGreater(row["not_before"], time.time() + 10)
        cl = self.app.planner.claim(self.w2); self.assertIsNone(cl["task"]); self.assertIn("backoff", cl["reason"])
        self.app.store.q("SELECT 1"); 
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET not_before=0 WHERE id='t1'")
        self.assertEqual(self.app.planner.claim(self.w2)["task"]["id"], "t1")

    def test_oom_excludes_machine_and_raises_ram(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", req={"ram_gb": 2})]}); t = claim_one(self.app, self.w, "t1")
        finish(self.app, self.w, t, outcome="failed", error="MemoryError", exit_code=137)
        row = self.app.store.q1("SELECT excluded, req FROM tasks WHERE id='t1'"); self.assertIn(self.w, json.loads(row["excluded"])); self.assertEqual(json.loads(row["req"])["ram_gb"], 3.0)

    def test_scientific_failure_is_not_retried_blindly(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1")
        r = finish(self.app, self.w, t, outcome="failed", error="loss is NaN", exit_code=1); self.assertFalse(r["retry"])
        self.assertEqual(self.app.store.q1("SELECT status, attention FROM tasks WHERE id='t1'")["status"], "failed")
        ev = [e for e in self.app.store.q("SELECT data FROM events WHERE type='task_failed'")][-1]; self.assertTrue(json.loads(ev["data"])["human_needed"])

    def test_circuit_breaker_quarantines_machine_then_releases(self):
        for i in range(3):
            self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn(f"t{i}")]}); t = claim_one(self.app, self.w, f"t{i}")
            finish(self.app, self.w, t, outcome="failed", error="ENOSPC: no space left", exit_code=1)
            with self.app.store.tx() as db: db.execute("UPDATE tasks SET not_before=0, excluded='[]'")
        w = self.app.store.q1("SELECT quarantine_until, trips FROM workers WHERE id=?", (self.w,)); self.assertGreater(w["quarantine_until"], time.time()); self.assertEqual(w["trips"], 1)
        cl = self.app.planner.claim(self.w); self.assertIsNone(cl["task"]); self.assertIn("quarantaine", cl["reason"])
        self.assertTrue(any(e["type"] == "worker_quarantined" for e in self.app.store.q("SELECT type FROM events")))
        self.assertIsNotNone(self.app.planner.claim(self.w2)["task"])           # une autre machine saine continue
        with self.app.store.tx() as db: db.execute("UPDATE workers SET quarantine_until=0 WHERE id=?", (self.w,))
        self.assertEqual(incidents.breaker_quarantine(["network"] * 2), 0); self.assertEqual(incidents.breaker_quarantine(["diverge"] * 5), 0)
        self.assertEqual(incidents.breaker_quarantine(["gpu"] * 3, 20), 6 * 3600)

    def test_backoff_bounds(self):
        class R: 
            @staticmethod
            def random(): return 0.5
        self.assertEqual(incidents.backoff_s("network", 1, R), 20.0); self.assertEqual(incidents.backoff_s("network", 30, R), 3600.0); self.assertEqual(incidents.backoff_s("diverge", 1, R), 0.0)


class Privacy(unittest.TestCase):
    def test_scan_finds_secrets_paths_ips_even_encoded(self):
        tok = "ghp_" + "A1b2C3d4" * 5; hf = "hf_" + "Zy9x" * 8
        self.assertEqual(privacy.scan({"a": "tout va bien", "n": 3, "p": 0.5}), [])
        for bad, rule in [({"x": tok}, "github_token"), ({"x": hf}, "huggingface_token"), ({"x": "wkr_" + "q" * 32}, "worker_token"), ({"x": "Bearer " + "z" * 30}, "bearer"),
                          ({"x": "C:\\Users\\Alice\\Documents\\x"}, "windows_path"), ({"x": "voir /home/alice/runs/a"}, "unix_home_path"), ({"x": "http://192.168.1.20:8787"}, "private_ip"),
                          ({"x": "https://u:pw@exemple.fr/x"}, "url_credentials"), ({"x": "-----BEGIN PRIVATE KEY-----"}, "private_key"),
                          ({"x": base64.b64encode(tok.encode()).decode()}, "github_token"), ({"nested": [{"deep": hf}]}, "huggingface_token"),
                          ({"api_key": "x"}, "sensitive_key"), ({"x": "https://h.fr/f?X-Amz-Signature=abcdef0123456789"}, "signed_url")]:
            f = privacy.scan(bad); self.assertTrue(f and f[0]["rule"] == rule, (bad, f))
            self.assertNotIn(tok[8:], json.dumps(f)); self.assertNotIn(hf[6:], json.dumps(f))        # le constat ne recopie jamais le secret
        self.assertEqual(privacy.redact("token ghp_" + "A" * 30 + " dans /home/bob/x"), "token [github_token] dans [unix_home_path]")

    def test_public_view_is_allowlist_and_pseudonymous(self):
        doc = {"experiment": "e", "task": "t", "name": "n", "kind": "eval", "outcome": "succeeded", "result_id": "r", "params": {"games": 8}, "attempts": 1,
               "reproducibility": {"code_commit": "c" * 40, "version": "v", "compat": {"model": "m"}, "machine": {"worker": "w_ab12", "cpu": "Intel(R) du bureau de Alice", "cores": 8, "ram_gb": 16, "os": "Windows 11", "gpu": ["RTX 4070"]}},
               "result": {"summary": "ok", "win": 0.5, "log": "C:\\Users\\Alice\\x", "artifacts": [{"sha": "d" * 64, "kind": "trace", "name": "trace_Alice.json", "url": "http://x"}]},
               "error": "Traceback in C:\\Users\\Alice", "artifacts": [{"sha": "d" * 64, "kind": "trace", "name": "trace_Alice.json", "size": 5}], "metrics_tail": [{"secret": 1}], "password": "x"}
        v = privacy.public_view(doc); txt = json.dumps(v)
        for leak in ("Alice", "w_ab12", "C:\\\\", "password", "metrics_tail", "trace_Alice", "Intel"): self.assertNotIn(leak, txt)
        self.assertEqual(privacy.scan(v), []); self.assertEqual(v["reproducibility"]["machine"]["id"], privacy.pseudonym("w_ab12")); self.assertEqual(v["result"]["win"], 0.5)
        self.assertEqual(v["artifacts"], [{"kind": "trace", "sha256": "d" * 64, "size": 5}])

    def test_gate_rejects_traversal_and_secrets(self):
        g = privacy.Gate(); self.assertEqual(g.check("results/e/t/x.json", '{"a":1}')["verdict"], "ok")
        self.assertEqual(g.check("../x.json", "{}")["verdict"], "quarantine"); self.assertEqual(g.check("/abs.json", "{}")["verdict"], "quarantine")
        self.assertEqual(g.check("C:/x.json", "{}")["verdict"], "quarantine"); self.assertEqual(g.check("r/x.json", '{"t":"ghp_' + "a" * 30 + '"}')["verdict"], "quarantine")

    def test_visibility_unknown_on_error(self):
        def boom(*a, **k): raise OSError("reseau")
        self.assertEqual(privacy.visibility("a/b", "", opener=boom), "unknown")
        class R:
            def __init__(s, d): s.d = d
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return json.dumps(s.d).encode()
        self.assertEqual(privacy.visibility("a/b", "", opener=lambda *a, **k: R({"private": False})), "public"); self.assertEqual(privacy.visibility("a/b", "", opener=lambda *a, **k: R({"private": True})), "private")
        self.assertEqual(privacy.visibility("a/b", "", opener=lambda *a, **k: R({})), "unknown")


class PublisherGate(unittest.TestCase):
    def setUp(self):
        self.app, self.tmp = mk(); self.remote = pathlib.Path(self.tmp) / "remote.git"; subprocess.run(["git", "init", "--bare", "-q", str(self.remote)], check=True)
        self.pub = Publisher(self.app.store, str(self.remote), "ofsi-distributed-results", "", pathlib.Path(self.tmp) / "pub")
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_secret_quarantined_clean_published_unknown_visibility_blocks(self):
        with self.app.store.tx() as db:
            self.app.store.enqueue_publish(db, "results/e/t/ok.json", {"a": 1}); self.app.store.enqueue_publish(db, "results/e/t/leak.json", {"log": "token ghp_" + "Q" * 30})
        self.pub.visibility_fn = lambda: "unknown"; r = self.pub.flush(); self.assertIn("blocked", r)
        self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM publish WHERE status='pending'")["n"], 2)       # rien n'est perdu, rien n'est parti
        self.pub.visibility_fn = lambda: "public"; r = self.pub.flush(); self.assertEqual(r["published"], 1)
        st = {x["path"]: x["status"] for x in self.app.store.q("SELECT path,status FROM publish")}; self.assertEqual(st["results/e/t/leak.json"], "quarantined"); self.assertEqual(st["results/e/t/ok.json"], "published")
        out = subprocess.run(["git", "--git-dir", str(self.remote), "log", "--all", "-p"], capture_output=True, text=True).stdout
        self.assertNotIn("ghp_", out); self.assertTrue(any(e["type"] == "publish_quarantined" for e in self.app.store.q("SELECT type FROM events")))

    def test_task_report_published_is_public_view_and_full_is_private(self):
        w = enroll(self.app, "PC-de-Alice"); self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, w, "t1")
        finish(self.app, w, t, result={"summary": "ok"}, error="sous C:\\Users\\Alice\\x")
        pubrow = self.app.store.q1("SELECT content FROM publish WHERE path LIKE 'results/e/t1/%'"); self.assertNotIn("Alice", pubrow["content"]); self.assertNotIn(w, pubrow["content"]); self.assertEqual(privacy.scan(json.loads(pubrow["content"])), [])
        rep = self.app.store.q1("SELECT sha, pinned FROM artifacts WHERE kind='report'"); self.assertEqual(rep["pinned"], 1)
        self.assertIn("Alice", self.app.store.artifact_path(rep["sha"]).read_text(encoding="utf-8"))        # le rapport PRIVE garde tout


class PrivateStoreTests(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.priv = pathlib.Path(self.tmp) / "private"
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sync_verifies_by_redownload_and_unpins_report(self):
        ps = PrivateStore(self.app.store, LocalDirBackend(self.priv)); a = put_art(self.app, os.urandom(5000)); self.assertFalse(ps.releasable(a))
        w = enroll(self.app); self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, w, "t1"); finish(self.app, w, t, result={"summary": "ok"})
        out = ps.sync(); self.assertEqual(out["error"], 0); self.assertGreaterEqual(out["verified"], 2)
        self.assertTrue(ps.releasable(a)); self.assertTrue((self.priv / f"models/{a[:2]}/{a}.pt").exists()); self.assertTrue((self.priv / f"manifests/{a[:2]}/{a}.json").exists())
        man = json.loads((self.priv / f"manifests/{a[:2]}/{a}.json").read_text()); self.assertEqual(man["sha256"], a); self.assertEqual(man["schema"], 1)
        self.assertEqual(self.app.store.q1("SELECT pinned FROM artifacts WHERE kind='report'")["pinned"], 0)
        self.assertEqual(ps.public_reference(a), {"sha256": a, "storage": "prive", "state": "verified"})

    def test_corrupted_backend_is_not_acked(self):
        class Bad(LocalDirBackend):
            def get(self, locator, dest): super().get(locator, dest); open(dest, "ab").write(b"x")
        ps = PrivateStore(self.app.store, Bad(self.priv)); a = put_art(self.app, os.urandom(3000)); ps.sync()
        self.assertFalse(ps.releasable(a)); self.assertIn("différent", self.app.store.q1("SELECT error FROM private_refs WHERE sha=?", (a,))["error"])

    def test_public_or_unknown_backend_refuses_every_upload(self):
        a = put_art(self.app, os.urandom(2000))
        for visible in (False, None):
            ps = PrivateStore(self.app.store, LocalDirBackend(self.priv, private=visible)); ps.sync()
            self.assertFalse(ps.releasable(a)); self.assertEqual([p for p in self.priv.rglob("*") if p.is_file()], [])
        self.assertTrue(any(e["type"] == "private_store_refused" for e in self.app.store.q("SELECT type FROM events")))

    def test_hf_backend_checks_private_flag_each_time(self):
        class Info: 
            def __init__(s, p): s.private = p
        class Fake:
            def __init__(s): s.private = True; s.files = {}; s.up = 0
            def repo_info(s, **k): return Info(s.private)
            def upload_file(s, path_or_fileobj, path_in_repo, **k): s.files[path_in_repo] = pathlib.Path(path_or_fileobj).read_bytes(); s.up += 1
            def list_repo_tree(s, **k): return [type("F", (), {"size": len(v)}) for v in s.files.values()]
        fake = Fake(); hb = HFBackend("moi/prive", token="t", client=fake)
        class Dl(HFBackend):
            def get(s, locator, dest): pathlib.Path(dest).write_bytes(fake.files[locator])
        hb = Dl("moi/prive", token="t", client=fake); ps = PrivateStore(self.app.store, hb); a = put_art(self.app, os.urandom(2500)); self.assertEqual(ps.sync()["error"], 0); self.assertTrue(ps.releasable(a)); n = fake.up
        b = put_art(self.app, os.urandom(2600)); fake.private = False; ps.sync(); self.assertEqual(fake.up, n); self.assertFalse(ps.releasable(b))     # le depot devient public : plus rien ne part
        fake.private = True; ps.sync(); self.assertTrue(ps.releasable(b)); self.assertTrue(all(k.split("/")[0] in ("models", "reports", "manifests", "evals", "data", "traces", "other") for k in fake.files))

    def test_quota_levels_and_planning(self):
        ps = PrivateStore(self.app.store, LocalDirBackend(self.priv, quota_bytes=10000)); put_art(self.app, os.urandom(5000))
        self.assertEqual(ps.quota_state()["level"], "normal"); self.assertEqual(ps.quota_state(2500)["level"], "attention"); self.assertEqual(ps.quota_state(4000)["level"], "eleve")
        q = ps.quota_state(4800); self.assertEqual(q["level"], "critique"); q2 = ps.quota_state(6000); self.assertFalse(q2["allow_new_uploads"])


class Pilot(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app)
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_dry_run_applies_nothing(self):
        self.assertEqual(pilot.get_config(self.app.store)["mode"], "auto", "autonome par defaut (feat/coord-autonome) ; `dry` reste disponible")
        pilot.set_config(self.app.store, mode="dry")
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", version="v_old")]})
        with self.app.store.tx() as db: db.execute("INSERT INTO versions(id,commit_sha,created,status,manifest,bundle_sha) VALUES('v_old','x',0,'revoked',?,'z')", (J({"compat": VER["compat"]}),))
        r = pilot.tick(self.app); self.assertEqual(r["applied"], 0); self.assertGreaterEqual(r["recorded"], 1)
        self.assertEqual(self.app.store.q1("SELECT version FROM tasks WHERE id='t1'")["version"], "v_old")
        d = self.app.store.q1("SELECT * FROM decisions WHERE kind='retarget_version'"); self.assertEqual(d["applied"], 0); self.assertIn("dry-run", d["reason"])
        self.assertEqual(pilot.tick(self.app)["recorded"], 0)                          # anti-tempete : meme decision pas reenregistree

    def test_auto_retargets_then_undo_and_budget_and_pause(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", version="v_old"), syn("t2", version="v_old")]})
        with self.app.store.tx() as db: db.execute("INSERT INTO versions(id,commit_sha,created,status,manifest,bundle_sha) VALUES('v_old','x',0,'revoked',?,'z')", (J({"compat": VER["compat"]}),))
        pilot.set_config(self.app.store, mode="auto", paused=True); r = pilot.tick(self.app); self.assertEqual(r["applied"], 0)
        self.assertIn("pause", self.app.store.q1("SELECT reason FROM decisions WHERE kind='retarget_version' ORDER BY id LIMIT 1")["reason"])
        with self.app.store.tx() as db: db.execute("DELETE FROM decisions")
        pilot.set_config(self.app.store, paused=False, budget_per_h=1); r = pilot.tick(self.app); self.assertEqual(r["applied"], 1)       # budget horaire = 1
        done = self.app.store.q1("SELECT id, subject FROM decisions WHERE applied=1"); self.assertEqual(self.app.store.q1("SELECT version FROM tasks WHERE id=?", (done["subject"],))["version"], "v_test1")
        pilot.undo(self.app, done["id"]); self.assertEqual(self.app.store.q1("SELECT version FROM tasks WHERE id=?", (done["subject"],))["version"], "v_old")
        with self.assertRaises(ValueError): pilot.undo(self.app, done["id"])
        pilot.set_config(self.app.store, mode="off"); self.assertEqual(pilot.tick(self.app)["observations"], 0)
        with self.assertRaises(ValueError): pilot.set_config(self.app.store, mode="turbo")

    def test_retry_transient_once_only(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", max_attempts=1)]}); t = claim_one(self.app, self.w, "t1")
        finish(self.app, self.w, t, outcome="failed", error="getaddrinfo failed", exit_code=1); self.assertEqual(self.app.store.q1("SELECT status FROM tasks WHERE id='t1'")["status"], "failed")
        pilot.set_config(self.app.store, mode="auto"); r = pilot.tick(self.app); self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM decisions WHERE kind='retry_transient' AND applied=1")["n"], 1); self.assertIn(self.app.store.q1("SELECT status FROM tasks WHERE id='t1'")["status"], ("waiting", "ready"))
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET status='failed', attention=1 WHERE id='t1'")
        self.assertEqual(pilot.tick(self.app, now=time.time() + 5000)["applied"], 0)               # deja relancee une fois : plus de relance automatique

    def test_worker_states_never_count_stale_as_free(self):
        now = time.time(); s = self.app.store
        with s.tx() as db: db.execute("UPDATE workers SET last_seen=?, online=1 WHERE id=?", (now - 300, self.w))
        st = {w["id"]: w for w in pilot.inspect(s, now)["workers"]}; self.assertEqual(st[self.w]["state"], "stale")
        with s.tx() as db: db.execute("UPDATE workers SET last_seen=?, online=1, paused=1 WHERE id=?", (now, self.w))
        self.assertEqual(pilot.inspect(s, now)["workers"][0]["state"], "paused")
        with s.tx() as db: db.execute("UPDATE workers SET paused=0, quarantine_until=? WHERE id=?", (now + 500, self.w)); self.assertEqual(pilot.inspect(s, now)["workers"][0]["state"], "quarantined")

    def test_eta_unknown_without_measurement_and_ranged_with(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", est_cost=100)]}); e = pilot.inspect(self.app.store)["eta"]
        self.assertIsNone(e["items"][0]["eta_s"]); self.assertIsNone(e["total_range_s"])
        with self.app.store.tx() as db: db.execute("UPDATE workers SET perf=?, online=1 WHERE id=?", (J({"synthetic:seconds": 2.0}), self.w))
        e = pilot.inspect(self.app.store)["eta"]; self.assertEqual(e["items"][0]["range_s"], [50, 50]); self.assertEqual(e["total_range_s"], [50, 50])

    def test_incident_repaired_only_after_real_success(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1"), syn("t2")]}); t = claim_one(self.app, self.w, "t1")
        finish(self.app, self.w, t, outcome="failed", error="ConnectionResetError", exit_code=1)
        inc = pilot.incident_list(self.app.store)["incidents"][0]; self.assertEqual(inc["state"], "en cours de reprise"); self.assertEqual(inc["class"], "network")
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET not_before=0")
        t = self.app.planner.claim(self.w)["task"]; time.sleep(0.02); finish(self.app, self.w, t, result={"summary": "ok"})
        t = self.app.planner.claim(self.w)["task"]; finish(self.app, self.w, t, result={"summary": "ok"})
        st = pilot.incident_list(self.app.store); self.assertEqual(st["incidents"][0]["state"], "repare verifie"); self.assertEqual(st["stats"]["repares_verifies"], 1)


class HttpApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.tmp = mk(); cls.srv = make_server(cls.app, "127.0.0.1", 0); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.admin = Client(f"http://127.0.0.1:{cls.srv.server_address[1]}", ADMIN)
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close(); cls.app.store.close(); shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_pilot_endpoints(self):
        p = self.admin.get("/api/v1/pilot"); self.assertEqual(p["config"]["mode"], "auto"); self.assertIn("workers", p["state"])
        self.assertEqual(self.admin.post("/api/v1/pilot/control", {"mode": "auto", "paused": True})["paused"], True)
        self.assertEqual(self.admin.post("/api/v1/pilot/control", {"mode": "dry", "paused": False})["mode"], "dry")
        self.assertIn("observations", self.admin.post("/api/v1/pilot/tick", {}))
        self.assertIn("incidents", self.admin.get("/api/v1/incidents")); ps = self.admin.get("/api/v1/private-store"); self.assertFalse(ps["configured"])
        self.assertIn("error", self.admin.post("/api/v1/private-store/sync", {}))



def setUpModule():       # les campagnes du depot ne doivent pas ajouter de taches dans les bases de ces tests
    import tempfile
    global _camp; from distributed.coordinator import ext_continuous as EC; _camp, EC.DIR = EC.DIR, tempfile.mkdtemp(prefix="ofsi_nocamp_")


def tearDownModule():
    from distributed.coordinator import ext_continuous as EC; EC.DIR = _camp


if __name__ == "__main__":
    unittest.main()


class LateAndThrottle(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.a = enroll(self.app, "A"); self.b = enroll(self.app, "B")
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_late_result_kept_only_when_nobody_holds_the_task(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.a, "t1")
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET status='ready', lease_id=NULL, lease_worker=NULL WHERE id='t1'")        # bail expire, personne ne l'a reprise
        r = self.app.planner.complete(self.a, {"task_id": "t1", "lease_id": t["lease_id"], "result_id": "r1", "outcome": "succeeded", "result": {"summary": "tardif"}}); self.assertTrue(r["accepted"] and r["late"])
        self.assertEqual(self.app.store.q1("SELECT status FROM tasks WHERE id='t1'")["status"], "succeeded")

    def test_late_result_ignored_when_another_worker_holds_lease_and_is_not_cancelled(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t1 = claim_one(self.app, self.a, "t1")
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET status='ready', lease_id=NULL, lease_worker=NULL WHERE id='t1'")
        t2 = claim_one(self.app, self.b, "t1")
        r = self.app.planner.complete(self.a, {"task_id": "t1", "lease_id": t1["lease_id"], "result_id": "r1", "outcome": "succeeded", "result": {"summary": "tardif"}}); self.assertFalse(r["accepted"]); self.assertTrue(r["stale_attempt"])
        row = self.app.store.q1("SELECT status, control, lease_worker FROM tasks WHERE id='t1'"); self.assertEqual((row["status"], row["control"], row["lease_worker"]), ("leased", "", self.b))
        self.assertTrue(finish(self.app, self.b, t2, result={"summary": "ok"})["accepted"])

    def test_throttle_window_and_forwarded_for_trust(self):
        from distributed.coordinator.server import Throttle, client_key
        th = Throttle(limit=3, window=10); now = 1000.0
        for i in range(3): self.assertEqual(th.blocked("k", now), 0); th.fail("k", now)
        self.assertGreater(th.blocked("k", now + 1), 0); self.assertEqual(th.blocked("k", now + 11), 0); self.assertEqual(th.blocked("autre", now), 0)
        small = Throttle(limit=1, window=10, max_keys=5)
        for i in range(50): small.fail(f"k{i}", now)
        self.assertLessEqual(len(small.hits), 5)
        class H:
            def __init__(s, ip, xf=""): s.client_address = (ip, 1); s.headers = {"X-Forwarded-For": xf} if xf else {}
        self.assertEqual(client_key(H("127.0.0.1", "203.0.113.9, 10.0.0.1")), "203.0.113.9"); self.assertEqual(client_key(H("198.51.100.4", "1.2.3.4")), "198.51.100.4")
        self.assertEqual(client_key(H("127.0.0.1", "pas une ip!")), "127.0.0.1")
        # proxy dans un autre conteneur Docker (Caddy/Traefik) : adresse privee 172.x ; les clients restent distincts
        self.assertEqual(client_key(H("172.18.0.5", "203.0.113.9")), "203.0.113.9"); self.assertEqual(client_key(H("172.18.0.5", "198.51.100.7")), "198.51.100.7")
        # un client qui ajoute un faux en-tete a GAUCHE ne choisit pas sa cle : on lit de droite a gauche
        self.assertEqual(client_key(H("172.18.0.5", "1.2.3.4, 203.0.113.9")), "203.0.113.9"); self.assertEqual(client_key(H("172.18.0.5", "203.0.113.9, 10.0.0.2")), "203.0.113.9")

    def test_http_bruteforce_gets_429_and_valid_token_still_works_for_others(self):
        os.environ["OFSI_AUTH_FAIL_LIMIT"] = "3"
        try: app, tmp = mk()
        finally: os.environ.pop("OFSI_AUTH_FAIL_LIMIT")
        srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start(); url = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            import urllib.request, urllib.error
            def call(tok, hdr=None):
                rq = urllib.request.Request(url + "/api/v1/status", headers={"Authorization": "Bearer " + tok, **(hdr or {})})
                try: return urllib.request.urlopen(rq, timeout=10).status
                except urllib.error.HTTPError as e: return e.code
            self.assertEqual([call("mauvais" * 4, {"X-Forwarded-For": "203.0.113.50"}) for _ in range(3)], [401, 401, 401])
            self.assertEqual(call("mauvais" * 4, {"X-Forwarded-For": "203.0.113.50"}), 429)
            self.assertEqual(call(ADMIN, {"X-Forwarded-For": "203.0.113.50"}), 200)          # un jeton VALIDE n'est jamais bloque (audit : sinon deni de service sur admin/workers)
            self.assertEqual(call(ADMIN, {"X-Forwarded-For": "203.0.113.77"}), 200)          # un autre client n'est pas affecte
        finally: srv.shutdown(); srv.server_close(); app.store.close(); shutil.rmtree(tmp, ignore_errors=True)


class Migration(unittest.TestCase):
    def test_old_database_is_snapshotted_then_migrated_without_data_loss(self):
        import sqlite3
        from distributed.coordinator.store import Store
        tmp = tempfile.mkdtemp(prefix="ofsi_mig_"); d = pathlib.Path(tmp)
        try:
            db = sqlite3.connect(d / "coordinator.sqlite3")      # schema « ancien » : sans les colonnes de la categorie 03 ni les nouvelles tables
            db.executescript("CREATE TABLE tasks(id TEXT PRIMARY KEY, status TEXT, name TEXT); CREATE TABLE workers(id TEXT PRIMARY KEY, name TEXT); INSERT INTO tasks VALUES('t1','succeeded','ancienne tache'); INSERT INTO workers VALUES('w1','vieux PC');")
            db.commit(); db.close()
            s = Store(d); snap = s.migration_snapshot
            self.assertIsNotNone(snap); self.assertIn("tasks.not_before", snap["pending"]); self.assertTrue(pathlib.Path(snap["file"]).exists())
            self.assertEqual(s.q1("SELECT name, not_before FROM tasks WHERE id='t1'"), {"name": "ancienne tache", "not_before": 0})
            old = sqlite3.connect(snap["file"]); cols = {r[1] for r in old.execute("PRAGMA table_info(tasks)")}; self.assertNotIn("not_before", cols)      # l'instantane garde l'ancien schema
            self.assertEqual(old.execute("SELECT name FROM tasks").fetchone()[0], "ancienne tache"); old.close(); s.db.close()
            s2 = Store(d); self.assertIsNone(s2.migration_snapshot); s2.db.close()                       # base a jour : aucun nouvel instantane
            fresh = Store(pathlib.Path(tmp) / "neuve"); self.assertIsNone(fresh.migration_snapshot); fresh.db.close()
        finally: shutil.rmtree(tmp, ignore_errors=True)
