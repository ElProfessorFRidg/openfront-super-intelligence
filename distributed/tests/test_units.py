"""Tests unitaires : Ed25519 (vecteurs officiels RFC 8032), signature de manifeste, bundle deterministe, extraction securisee, cles de compatibilite."""
import io, json, os, subprocess, pathlib, shutil, sys, tarfile, tempfile, unittest, gzip
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common import ed25519, bundle as B
from distributed.tests.harness import git, rmtree_force


class Units(unittest.TestCase):
    def test_rfc8032_vectors(self):
        for sk, pk, msg, sig in [
            ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60", "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
             "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
            ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb", "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
             "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")]:
            sk, pk, msg, sig = map(bytes.fromhex, (sk, pk, msg, sig))
            self.assertEqual(ed25519.public_key(sk), pk); self.assertEqual(ed25519.sign(sk, msg), sig)
            self.assertTrue(ed25519.verify(pk, msg, sig)); self.assertFalse(ed25519.verify(pk, msg + b"x", sig))
            self.assertFalse(ed25519.verify(pk, msg, sig[:-1] + bytes([sig[-1] ^ 1])))

    def test_worker_materializes_deep_engine_dependencies(self):
        from distributed.worker.worker import _engine_fs_path, link_engine

        root = pathlib.Path(tempfile.mkdtemp()).resolve()
        try:
            runtime = root / "OpenFront-SI-PR1-Windows-x64-cuda"
            dependency = pathlib.Path("node_modules", *("dependency-" + "x" * 62,) * 4, "entry.js")
            engine = runtime / "vendor" / "openfront-engine"
            src = _engine_fs_path(engine / dependency)
            self.assertGreater(len(str(engine / dependency)), 260)
            src.parent.mkdir(parents=True)
            src.write_bytes(b"engine dependency")
            versions = root / "worker-data" / "versions"
            for version in ("one", "two"):
                target = versions / version
                (target / "adapter").mkdir(parents=True)
                (target / "adapter" / "daemon.mts").write_bytes(b"adapter")
                link_engine(runtime, target)
                installed = target / "vendor" / "openfront-engine"
                self.assertEqual(_engine_fs_path(installed / dependency).read_bytes(), b"engine dependency")
                self.assertEqual((installed / "osi" / "daemon.mts").read_bytes(), b"adapter")
            self.assertEqual(len(list((versions.parent / "e").iterdir())), 1)      # instance du moteur partagee par les deux versions (dossier court)
        finally:
            shutil.rmtree(_engine_fs_path(root))

    def test_manifest_signature(self):
        sk, pk = ed25519.generate(); m = B.sign_manifest({"version": "abc", "bundle_sha256": "00", "compat": {"model": "x"}}, sk)
        self.assertTrue(B.verify_manifest(m, pk))
        self.assertFalse(B.verify_manifest({**m, "bundle_sha256": "11"}, pk), "manifeste modifie accepte")
        self.assertFalse(B.verify_manifest(m, ed25519.generate()[1]), "mauvaise cle acceptee")

    def test_bundle_deterministic_and_compat(self):
        d = pathlib.Path(tempfile.mkdtemp()); r = d / "r"; (r / "ofsi/rl2").mkdir(parents=True); (r / "runs").mkdir()
        (r / "ofsi/rl2/model.py").write_text("a=1\n"); (r / "ofsi/rl2/space.py").write_text("s=1\n"); (r / "runs/big.pt").write_bytes(b"0" * 1000)
        (r / "ofsi.sh").write_text('ENGINE_COMMIT="' + "d" * 40 + '"\n')
        git(r, "init", "-q"); git(r, "add", "-A"); git(r, "commit", "-qm", "1")
        b1, m1 = B.build(r, "HEAD", d / "o1"); b2, m2 = B.build(r, "HEAD", d / "o2")
        self.assertEqual(m1["bundle_sha256"], m2["bundle_sha256"], "meme commit -> meme bundle")
        with tarfile.open(b1) as t: names = t.getnames()
        self.assertFalse(any(n.startswith("runs") for n in names), "les checkpoints ne doivent pas etre dans le bundle")
        self.assertEqual(m1["compat"]["engine"], "d" * 12)
        (r / "ofsi/rl2/model.py").write_text("a=2\n"); git(r, "commit", "-qam", "2"); _, m3 = B.build(r, "HEAD", d / "o3")
        self.assertNotEqual(m3["compat"]["model"], m1["compat"]["model"]); self.assertEqual(m3["compat"]["actions"], m1["compat"]["actions"])
        rmtree_force(d)

    def test_safe_extract_rejects_traversal_and_links(self):
        d = pathlib.Path(tempfile.mkdtemp())
        for name, kind in (("../evil.txt", "file"), ("/abs.txt", "file")):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as t:
                ti = tarfile.TarInfo(name); data = b"x"; ti.size = 1; t.addfile(ti, io.BytesIO(data))
            p = d / "b.tar.gz"; p.write_bytes(buf.getvalue())
            with self.assertRaises(ValueError): B.safe_extract(p, d / "out")
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            ti = tarfile.TarInfo("lien"); ti.type = tarfile.SYMTYPE; ti.linkname = "/etc/passwd"; t.addfile(ti)
        p = d / "l.tar.gz"; p.write_bytes(buf.getvalue()); B.safe_extract(p, d / "out2")
        self.assertFalse((d / "out2" / "lien").exists(), "lien symbolique extrait")
        rmtree_force(d)

    def test_schema_migration_adds_columns(self):
        import sqlite3, tempfile
        from distributed.coordinator.store import Store
        d = pathlib.Path(tempfile.mkdtemp()); db = sqlite3.connect(d / "coordinator.sqlite3")
        db.execute("CREATE TABLE tasks(id TEXT PRIMARY KEY, status TEXT)"); db.execute("INSERT INTO tasks VALUES('ancienne','succeeded')"); db.commit(); db.close()
        s = Store(d); cols = {r["name"] for r in s.q("PRAGMA table_info(tasks)")}
        self.assertIn("env", cols); self.assertEqual(s.q1("SELECT status FROM tasks WHERE id='ancienne'")["status"], "succeeded")
        s.db.close(); rmtree_force(d)

    def test_client_proxy_routing(self):
        """Le client passe par le proxy configure (nom d'hote inexistant : seul le proxy sait y aller) ; 'none' = connexion directe."""
        import http.server, threading, json as _j
        seen = []
        class Proxy(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path); body = _j.dumps({"ok": True, "via": "proxy"}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def log_message(self, *a): pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy); threading.Thread(target=srv.serve_forever, daemon=True).start()
        from distributed.common.protocol import Client
        r = Client("http://coordinator.invalid:8787", proxy=f"http://127.0.0.1:{srv.server_address[1]}").get("/healthz")
        self.assertEqual(r["via"], "proxy"); self.assertEqual(seen, ["http://coordinator.invalid:8787/healthz"])
        with self.assertRaises(OSError): Client("http://coordinator.invalid:8787", proxy="none", timeout=5).get("/healthz")
        srv.shutdown()

    def test_worker_route_memory_and_lock(self):
        import json as _j
        from distributed.worker.worker import Worker, acquire_lock
        d = pathlib.Path(tempfile.mkdtemp()); (d / "data").mkdir(); (d / "data" / "state.json").write_text(_j.dumps({"proxy": "http://127.0.0.1:9"}))
        w = Worker({"coordinator": "http://127.0.0.1:1", "work_dir": str(d / "data")})
        self.assertEqual(w.routes, ["http://127.0.0.1:9", None], "dernier proxy connu d'abord, puis le defaut")
        self.assertEqual(w.client.proxy, "http://127.0.0.1:9"); w._route_failed(); self.assertIsNone(w.client.proxy)
        w._route_ok(); self.assertNotIn("proxy", _j.loads((d / "data" / "state.json").read_text()), "un acces direct qui marche doit oublier l'ancien proxy")
        w2 = Worker({"coordinator": "http://127.0.0.1:1", "work_dir": str(d / "data"), "proxy": "none"}); self.assertEqual(w2.routes, ["none"])
        l1 = acquire_lock(d / "data" / "worker.lock"); self.assertIsNotNone(l1); self.assertIsNone(acquire_lock(d / "data" / "worker.lock"), "second verrou accorde")
        l1.close(); l3 = acquire_lock(d / "data" / "worker.lock"); self.assertIsNotNone(l3); l3.close(); rmtree_force(d)

    def test_every_spawn_in_the_worker_is_windowless(self):
        """Lint : tout subprocess.run/Popen/... du worker (et du client reseau) doit passer **hidden_kwargs() : sinon une fenetre clignote sous Windows
        quand le worker tourne sans console (pythonw.exe). Verifie par analyse du code source (Linux comme Windows)."""
        import ast
        root = pathlib.Path(__file__).resolve().parents[1]; bad = []
        for f in list((root / "worker").glob("*.py")) + [root / "common" / "protocol.py"]:
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("run", "Popen", "call", "check_call", "check_output") \
                        and isinstance(n.func.value, ast.Name) and n.func.value.id == "subprocess":
                    if not any(k.arg is None and "hidden_kwargs" in ast.dump(k.value) for k in n.keywords): bad.append(f"{f.name}:{n.lineno}")
        self.assertEqual(bad, [], f"lancements sans hidden_kwargs : {bad}")

    @unittest.skipUnless(os.name == "nt", "Windows seulement")
    def test_hidden_child_has_no_console_window(self):
        from distributed.common.protocol import hidden_kwargs
        r = subprocess.run([sys.executable, "-c", "import ctypes;print(ctypes.windll.kernel32.GetConsoleWindow())"], capture_output=True, text=True, **hidden_kwargs())
        self.assertEqual(r.stdout.strip(), "0", "le processus enfant a une fenetre console")

    def test_log_goes_to_file_with_rotation_even_without_console(self):
        import io, contextlib
        from distributed.worker import worker as W
        d = pathlib.Path(tempfile.mkdtemp()); W.set_log_file(d / "worker.log")
        with contextlib.redirect_stdout(None): W.log("sans", "console")                              # pythonw.exe : sys.stdout vaut None
        self.assertIn("sans console", (d / "worker.log").read_text(encoding="utf-8"))
        (d / "worker.log").write_bytes(b"x" * (5 * 2**20 + 10)); W.log("apres rotation")
        self.assertTrue((d / "worker.log.1").exists()); self.assertEqual(len((d / "worker.log").read_text(encoding="utf-8").splitlines()), 1)
        W.set_log_file(None); rmtree_force(d)

    def test_extended_windows_paths(self):
        from distributed.worker.worker import extended_path as xp
        self.assertEqual(xp("C:\\Users\\a\\b", nt=True), "\\\\?\\C:\\Users\\a\\b")
        self.assertEqual(xp("\\\\serveur\\partage\\x", nt=True), "\\\\?\\UNC\\serveur\\partage\\x")
        self.assertEqual(xp("\\\\?\\C:\\deja", nt=True), "\\\\?\\C:\\deja"); self.assertEqual(xp("/tmp/x", nt=False), "/tmp/x")

    def test_json_params_are_flat_and_safe(self):
        from distributed.worker.runners import _args, EVAL_ALLOWED
        ok = _args({"agent_params": "{\"ally_mode\":\"threats\"}", "per": 2}, EVAL_ALLOWED)
        self.assertEqual(ok, ["--per", "2", "--agent-params", "{\"ally_mode\":\"threats\"}"] if ok[0] == "--per" else ok)
        self.assertIn("--agent-params", ok); self.assertEqual(_args({"agent_params": {"a": 1, "b": True, "c": None}}, EVAL_ALLOWED)[1], "{\"a\":1,\"b\":true,\"c\":null}")
        for bad in ('{"x": {"imbrique": 1}}', '{"x": "../../etc"}', '{"x": "/abs"}', '{"x": "--option"}', '{"x": "C:\\\\win"}', '["liste"]', '{"cle invalide": 1}', "pas du json"):
            with self.assertRaises((ValueError, TypeError)): _args({"agent_params": bad}, EVAL_ALLOWED)
        with self.assertRaises(ValueError): _args({"per": "../x"}, EVAL_ALLOWED)                     # les autres parametres restent stricts

    def test_runner_param_whitelist(self):
        from distributed.worker.runners import _safe, _args
        for bad in ("../x", "/etc/passwd", "C:\\Windows", "a;rm -rf /", "$(id)"):
            with self.assertRaises(ValueError): _safe(bad)
        self.assertEqual(_args({"envs": 4, "evil": "--x"}, {"envs": "--envs"}), ["--envs", "4"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
