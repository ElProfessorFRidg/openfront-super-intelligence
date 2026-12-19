"""Tests des EXE OpenFront SI (distributed/exe) : Connect (faux coordinateur, faux proxy 407, DNS/TCP/TLS), Setup (check/config/migration/rollback), superviseur
(relance, backoff, fatal, arret gracieux, pause), autostart (plans), Updater (signature, hash, A/B, rollback, zip-slip), Manager (GUI locale, export expurge).
Ce sont des tests automatiques sur la machine courante (Windows ou Linux) : ils ne remplacent pas un test sur PC Windows vierge.
Lancer : python -m unittest distributed.tests.test_exe -v"""
import io, json, os, pathlib, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.request, zipfile, http.server, socketserver, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common import ed25519, bundle as B
from distributed.exe import core, connect, setupx, supervisor, autostart, updater, manager, cli
from distributed.tests.harness import rmtree_force


class FakeCoordinator:
    def __init__(self, health=None, status=200, t_offset=0.0):
        outer = self; self.hits = []; self.status = status; self.health = health; self.t_offset = t_offset
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                outer.hits.append((self.path, self.headers.get("Authorization")))
                if self.path == "/healthz":
                    if outer.status != 200: self.send_response(outer.status); self.end_headers(); return
                    b = json.dumps(outer.health if outer.health is not None else {"ok": True, "t": time.time() + outer.t_offset}).encode()
                elif self.path == "/api/v1/versions":
                    if self.headers.get("Authorization") != "Bearer good": self.send_response(401); self.end_headers(); return
                    b = b"[]"
                else: self.send_response(404); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); self.port = self.srv.server_address[1]; self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def close(self): self.srv.shutdown(); self.srv.server_close()


class FakeProxy407:
    """Proxy qui repond toujours 407 (authentification requise)."""
    def __init__(self):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _r(self): self.send_response(407); self.send_header("Proxy-Authenticate", 'Basic realm="x"'); self.send_header("Content-Length", "0"); self.end_headers()
            do_GET = do_CONNECT = do_POST = _r
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def close(self): self.srv.shutdown(); self.srv.server_close()


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class TmpHome(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_exe_")).resolve(); self.home = core.Home(self.tmp / "home").ensure()
    def tearDown(self): rmtree_force(self.tmp)


class ConnectTests(unittest.TestCase):
    def test_ok_and_json_contract(self):
        c = FakeCoordinator()
        try:
            r = connect.diagnose(c.url, allow_system=False, env={})
            self.assertTrue(r["ok"]); self.assertEqual(r["diagnostic"]["code"], "OK"); self.assertEqual(r["effective_route"]["route"], "direct"); self.assertTrue(r["readonly"])
            self.assertEqual([s["step"] for s in r["routes"][0]["steps"]][:3], ["tcp", "http", "clock"]); json.dumps(r)
        finally: c.close()

    def test_refused_dns_url(self):
        r = connect.diagnose(f"http://127.0.0.1:{free_port()}", allow_system=False, env={}); self.assertEqual(r["diagnostic"]["code"], "NET_TCP_REFUSED"); self.assertFalse(r["ok"])
        r = connect.diagnose("https://nom-inexistant.invalid", allow_system=False, env={}, timeout=5); self.assertIn(r["diagnostic"]["code"], ("NET_DNS_FAIL", "NET_TCP_FAIL", "NET_TCP_TIMEOUT"))
        self.assertEqual(connect.diagnose("ftp://x", env={})["diagnostic"]["code"], "NET_URL_INVALID"); self.assertEqual(connect.diagnose("", env={})["diagnostic"]["code"], "NET_URL_INVALID")

    def test_http_statuses(self):
        for st, code in ((429, "NET_HTTP_429"), (503, "NET_HTTP_5XX"), (401, "NET_HTTP_401"), (403, "NET_HTTP_403")):
            c = FakeCoordinator(status=st)
            try: self.assertEqual(connect.diagnose(c.url, allow_system=False, env={})["diagnostic"]["code"], code, st)
            finally: c.close()

    def test_bad_health_and_clock_skew(self):
        c = FakeCoordinator(health={"hello": "portail captif"})
        try: self.assertEqual(connect.diagnose(c.url, allow_system=False, env={})["diagnostic"]["code"], "NET_HEALTH_BAD")
        finally: c.close()
        c = FakeCoordinator(t_offset=3600)
        try:
            r = connect.diagnose(c.url, allow_system=False, env={}); self.assertTrue(r["ok"]); self.assertTrue(any(s.get("code") == "NET_CLOCK_SKEW" for s in r["routes"][0]["steps"]))
        finally: c.close()

    def test_proxy_407_then_direct_fallback_and_explicit_only(self):
        c, p = FakeCoordinator(), FakeProxy407()
        saved = {k: os.environ.pop(k) for k in list(os.environ) if k.lower() in ("no_proxy", "http_proxy", "https_proxy", "all_proxy")}      # urllib ignore le proxy pour 127.0.0.1 si NO_PROXY le dit
        self.addCleanup(os.environ.update, saved)
        try:
            r = connect.diagnose(c.url, proxy=p.url, allow_system=False, env={}); self.assertFalse(r["ok"]); self.assertEqual(r["diagnostic"]["code"], "NET_PROXY_407"); self.assertEqual(len(r["routes"]), 1)   # proxy explicite = seule route
            r = connect.diagnose(c.url, allow_system=False, env={"HTTPS_PROXY": p.url}); self.assertTrue(r["ok"]); self.assertEqual([x["route"] for x in r["routes"]], ["env:HTTPS_PROXY", "direct"])
            self.assertEqual(r["routes"][0]["diagnostic"]["code"], "NET_PROXY_407")
            r = connect.diagnose(c.url, allow_system=False, env={"HTTPS_PROXY": p.url, "NO_PROXY": "127.0.0.1"}); self.assertEqual([x["route"] for x in r["routes"]], ["direct"])
        finally: c.close(); p.close()

    def test_dead_proxy(self):
        c = FakeCoordinator()
        try: self.assertEqual(connect.diagnose(c.url, proxy=f"http://127.0.0.1:{free_port()}", allow_system=False, env={})["diagnostic"]["code"], "NET_PROXY_FAIL")
        finally: c.close()

    def test_auth_and_no_secret_leak(self):
        c = FakeCoordinator()
        try:
            r = connect.diagnose(c.url, token="good", allow_system=False, env={}); self.assertTrue(r["ok"]); self.assertEqual(r["routes"][0]["steps"][-1]["code"], "NET_AUTH_OK")
            r = connect.diagnose(c.url, token="SECRET-BAD-TOKEN", allow_system=False, env={}); self.assertEqual(r["diagnostic"]["code"], "NET_HTTP_401")
            self.assertNotIn("SECRET-BAD-TOKEN", json.dumps(r))
            r = connect.diagnose(c.url, proxy=f"http://user:hunter2@127.0.0.1:{free_port()}", allow_system=False, env={}); self.assertNotIn("hunter2", json.dumps(core.redact(r)))
        finally: c.close()

    def test_tls_untrusted_self_signed(self):
        try: import ssl; subprocess.run(["openssl", "version"], capture_output=True, check=True)
        except Exception: self.skipTest("openssl indisponible")
        d = pathlib.Path(tempfile.mkdtemp()); 
        try:
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(d / "k.pem"), "-out", str(d / "c.pem"), "-days", "2", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"], capture_output=True, check=True)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(str(d / "c.pem"), str(d / "k.pem"))
            class H(http.server.BaseHTTPRequestHandler):
                def log_message(self, *a): pass
                def do_GET(self): b = json.dumps({"ok": True, "t": time.time()}).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); srv.socket = ctx.wrap_socket(srv.socket, server_side=True); threading.Thread(target=srv.serve_forever, daemon=True).start()
            url = f"https://127.0.0.1:{srv.server_address[1]}"
            self.assertEqual(connect.diagnose(url, allow_system=False, env={})["diagnostic"]["code"], "NET_TLS_UNTRUSTED")          # jamais de TLS desactive
            r = connect.diagnose(url, cafile=str(d / "c.pem"), allow_system=False, env={}); self.assertTrue(r["ok"], r)             # CA fournie par l'administrateur : OK
            srv.shutdown(); srv.server_close()
        finally: rmtree_force(d)

    def test_cli_exit_codes(self):
        c = FakeCoordinator()
        try:
            self.assertEqual(cli.main(["connect", "--url", c.url, "--json", "--no-system-proxy"]), core.EXIT_OK)
            self.assertEqual(cli.main(["connect", "--url", f"http://127.0.0.1:{free_port()}", "--no-system-proxy", "--json"]), core.EXIT_NETWORK)
            self.assertEqual(cli.main(["connect", "--json"] if not os.environ.get("OFSI_COORDINATOR") else ["version"]), core.EXIT_CONFIG if not os.environ.get("OFSI_COORDINATOR") else core.EXIT_OK)
        finally: c.close()


class SetupTests(TmpHome):
    def test_check_not_ready_without_config_then_configure_and_backup(self):
        rep = setupx.check(self.home); self.assertFalse(rep["ready"]); self.assertIn("config", rep["blocking"]); json.dumps(rep)
        r = setupx.configure(self.home, "https://x.example/", name="pc1", enroll_token="ENROLL-SECRET"); self.assertIsNone(r["backup"])
        cfg = json.loads(self.home.config.read_text()); self.assertEqual(cfg["coordinator"], "https://x.example"); self.assertNotEqual(cfg["enroll_token"], "ENROLL-SECRET"); from distributed.exe import secrets as _s; self.assertEqual(_s.reveal(cfg["enroll_token"]), "ENROLL-SECRET")      # jamais en clair
        r = setupx.configure(self.home, "https://y.example"); self.assertTrue(pathlib.Path(r["backup"]).exists()); self.assertEqual(json.loads(pathlib.Path(r["backup"]).read_text())["coordinator"], "https://x.example")
        ok, _ = setupx.rollback_migration(self.home); self.assertTrue(ok); self.assertEqual(json.loads(self.home.config.read_text())["coordinator"], "https://x.example")
        self.assertNotIn("ENROLL-SECRET", json.dumps(core.redact(setupx.check(self.home))))

    def test_v14_migration_keeps_identity(self):
        self.home.config.write_text(json.dumps({"coordinator": "https://old", "name": "pc", "limits": {"max_cores": 4}, "custom": 1}))
        (self.home.data / "state.json").write_text(json.dumps({"worker_id": "w-123", "token": "TOK-OLD"}))
        (self.home.data / "ckpt_latest.pt").write_bytes(b"abc"); before = (self.home.data / "state.json").read_bytes()
        self.assertTrue(setupx.detect_v14(self.home)["present"])
        r = setupx.configure(self.home, "https://new", enroll_token="NEWTOK"); self.assertTrue(r["migrated_in_place"])
        cfg = json.loads(self.home.config.read_text()); self.assertEqual(cfg["custom"], 1); self.assertEqual(cfg["limits"]["max_cores"], 4); self.assertNotIn("enroll_token", cfg)    # pas de double enrolement
        self.assertEqual((self.home.data / "state.json").read_bytes(), before); self.assertEqual((self.home.data / "ckpt_latest.pt").read_bytes(), b"abc")

    def test_repair_is_nondestructive_and_dry_run(self):
        self.home.config.write_text(json.dumps({"coordinator": "https://x"})); (self.home.data / "ckpt_latest.pt").write_bytes(b"ck")
        r = setupx.repair(self.home, dry_run=True); self.assertTrue(any("cles absentes" in a for a in r["actions"])); self.assertEqual(json.loads(self.home.config.read_text()), {"coordinator": "https://x"})
        setupx.repair(self.home); cfg = json.loads(self.home.config.read_text()); self.assertEqual(cfg["coordinator"], "https://x"); self.assertIn("heartbeat_s", cfg); self.assertEqual((self.home.data / "ckpt_latest.pt").read_bytes(), b"ck")
        self.assertFalse(setupx.verify_checkpoints(self.home)[0]["ok"] if setupx.verify_checkpoints(self.home) else False)

    def test_noninteractive_requires_consent(self):
        self.assertEqual(cli.main(["--home", str(self.home.root), "setup", "--url", "https://x", "--noninteractive", "--json"]), core.EXIT_USAGE); self.assertFalse(self.home.config.exists())
        tf = self.tmp / "tok"; tf.write_text("T0K\n")
        self.assertEqual(cli.main(["--home", str(self.home.root), "setup", "--url", "https://x", "--noninteractive", "--yes", "--token-file", str(tf), "--json"]), core.EXIT_OK)
        from distributed.exe import secrets as _s; self.assertEqual(_s.reveal(json.loads(self.home.config.read_text())["enroll_token"]), "T0K")
        self.assertEqual(cli.main(["--home", str(self.home.root), "setup", "--check", "--json"]), core.EXIT_PREREQ)                  # engine absent : pas de faux succes

    def test_windows_store_alias_discarded(self):
        self.assertFalse(any("windowsapps" in c["path"].lower() for c in setupx.python_candidates()))


CHILD = """import os,sys,time,pathlib
d=pathlib.Path(sys.argv[1]); mode=sys.argv[2]; n=d/'runs.txt'; n.write_text((n.read_text() if n.exists() else '')+'x')
if mode=='fatal': sys.exit(2)
if mode=='crash': sys.exit(1)
if mode=='ok': sys.exit(0)
if mode=='crash_once':
    if len(n.read_text())<2: sys.exit(1)
(d/'worker.pid').write_text(str(os.getpid()))
while True:
    if (d/'STOP').exists(): (d/'STOPPED').touch(); (d/'ckpt_saved').write_text('1'); sys.exit(0)
    time.sleep(0.1)
"""


class SupervisorTests(TmpHome):
    def setUp(self):
        super().setUp(); self.home.config.write_text(json.dumps({"coordinator": "https://x"})); self.script = self.tmp / "child.py"; self.script.write_text(CHILD)
    def cmd(self, mode): return [sys.executable, str(self.script), str(self.home.data), mode]

    def test_fatal_not_restarted(self):
        self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("fatal")), 2); self.assertEqual((self.home.data / "runs.txt").read_text(), "x"); self.assertEqual(supervisor.read_state(self.home)["state"], "fatal")
        self.assertFalse(supervisor.status(self.home)["running"])

    def test_clean_exit_not_restarted(self):
        self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("ok")), 0); self.assertEqual(len((self.home.data / "runs.txt").read_text()), 1)

    def test_crash_then_restart_with_backoff_then_graceful_stop(self):
        old = (supervisor.BACKOFF_MIN, supervisor.Backoff.__init__.__defaults__); supervisor.Backoff.__init__.__defaults__ = (0.2, 0.5, None)
        try:
            res = {}; t = threading.Thread(target=lambda: res.setdefault("rc", supervisor.run_supervisor(self.home, cmd=self.cmd("crash_once"), grace=20))); t.start()
            for _ in range(100):
                if (self.home.data / "worker.pid").exists() and len((self.home.data / "runs.txt").read_text()) >= 2: break
                time.sleep(0.1)
            st = supervisor.read_state(self.home); self.assertGreaterEqual(st["restarts"], 1); self.assertEqual(st["state"], "ready")
            (self.home.supervisor_dir / "stop.request").write_text("x")
            t.join(30); self.assertFalse(t.is_alive()); self.assertEqual(res["rc"], 0)
            self.assertTrue((self.home.data / "ckpt_saved").exists())                          # arret GRACIEUX : le worker a pu checkpointer
            self.assertEqual(supervisor.read_state(self.home)["state"], "stopped")
        finally: supervisor.Backoff.__init__.__defaults__ = old[1]

    def test_single_instance_lock(self):
        t = threading.Thread(target=lambda: supervisor.run_supervisor(self.home, cmd=self.cmd("loop"), grace=10)); t.start()
        for _ in range(100):
            if supervisor.status(self.home)["supervised"]: break
            time.sleep(0.1)
        try:
            self.assertTrue(supervisor.status(self.home)["supervised"])
            if os.name != "nt": self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("loop")), 3)       # (Windows : meme verrou, teste via sous-processus ci-dessous)
            r = supervisor.request_stop(self.home, 30); self.assertTrue(r["ok"])
        finally: (self.home.supervisor_dir / "stop.request").write_text("x"); t.join(30)
        self.assertFalse(supervisor.status(self.home)["running"])

    def test_crashloop_gives_up(self):
        supervisor.Backoff.__init__.__defaults__ = (0.01, 0.02, None)
        try: self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("crash"), grace=5, crashloop_cooldown=None), 4)
        finally: supervisor.Backoff.__init__.__defaults__ = (supervisor.BACKOFF_MIN, supervisor.BACKOFF_MAX, None)
        self.assertEqual(supervisor.read_state(self.home)["state"], "crashloop"); self.assertEqual(len((self.home.data / "runs.txt").read_text()), supervisor.CRASHLOOP_N)

    def test_crashloop_cools_down_then_retries(self):
        """Par defaut une boucle de plantages n'abandonne plus : pause puis nouvel essai (machine pas hors ligne des jours)."""
        supervisor.Backoff.__init__.__defaults__ = (0.01, 0.02, None)
        try: rc = supervisor.run_supervisor(self.home, cmd=self.cmd("crash"), grace=5, crashloop_cooldown=0.05, max_runs=supervisor.CRASHLOOP_N + 2)
        finally: supervisor.Backoff.__init__.__defaults__ = (supervisor.BACKOFF_MIN, supervisor.BACKOFF_MAX, None)
        self.assertEqual(rc, 0); self.assertGreater(len((self.home.data / "runs.txt").read_text()), supervisor.CRASHLOOP_N)

    def test_watchdog_respects_manual_stop_and_fatal(self):
        supervisor.mark_manual_stop(self.home, True)
        self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("ok"), watchdog=True), 0); self.assertFalse((self.home.data / "runs.txt").exists())
        supervisor.mark_manual_stop(self.home, False)
        self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("fatal")), 2)
        self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("ok"), watchdog=True), 0); self.assertEqual((self.home.data / "runs.txt").read_text(), "x")
        supervisor.write_state(self.home, state="crashed")
        self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("ok"), watchdog=True), 0); self.assertEqual((self.home.data / "runs.txt").read_text(), "xx")   # mort sans arret voulu : relance
        self.assertTrue(supervisor.request_stop(self.home, 1)["ok"]); self.assertTrue(supervisor.manual_stop_path(self.home).exists())

    def test_pause_resume_and_missing_config(self):
        self.assertTrue(supervisor.set_pause(self.home, True)["paused"]); self.assertTrue((self.home.data / "PAUSE").exists()); supervisor.set_pause(self.home, False); self.assertFalse((self.home.data / "PAUSE").exists())
        self.home.config.unlink(); self.assertEqual(supervisor.run_supervisor(self.home, cmd=self.cmd("ok")), core.EXIT_CONFIG)

    def test_real_background_start_stop_via_cli(self):
        """Vrai superviseur detache (sous-processus) pilote par la CLI ; le 'worker' est le vrai distributed.worker.worker sans coordinateur joignable."""
        env = {**os.environ, "OFSI_HOME": str(self.home.root), "PYTHONPATH": str(pathlib.Path(__file__).resolve().parents[2])}
        cfg = json.loads(self.home.config.read_text()); cfg.update(coordinator=f"http://127.0.0.1:{free_port()}", enroll_token="x", work_dir="worker-data"); self.home.config.write_text(json.dumps(cfg))
        def run(*a): return subprocess.run([sys.executable, "-m", "distributed.exe", *a, "--json"], capture_output=True, text=True, env=env, timeout=120)
        try:
            r = run("start"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            st = json.loads(run("status").stdout); self.assertTrue(st["supervised"]); self.assertIsNotNone(st["supervisor_pid"])
            self.assertEqual(run("start").returncode, core.EXIT_RUNNING)                                 # pas de doublon
            self.assertEqual(run("pause").returncode, 0); self.assertEqual(json.loads(run("status").stdout)["state"], "paused"); run("resume")
            r = run("stop", "--wait", "90"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertFalse(json.loads(run("status").stdout)["running"])
        finally:
            run("stop", "--force")


class AutostartTests(TmpHome):
    def test_plans(self):
        for mode in ("manual", "login", "boot", "off"): self.assertTrue(autostart.plan(self.home, mode))
        with self.assertRaises(ValueError): autostart.plan(self.home, "x")
        r = autostart.apply(self.home, "boot", dry_run=True); self.assertTrue(r["ok"] and r["dry_run"])
        if not autostart.is_admin() or True:
            r = autostart.apply(self.home, "boot", dry_run=False, consent=False); self.assertFalse(r["ok"]); self.assertIn("--yes", r["error"])        # pas de boot sans consentement
        if not core.IS_WINDOWS:
            u = autostart.systemd_unit(self.home, False); self.assertIn("ExecStart=", u); self.assertIn("WantedBy=default.target", u); self.assertNotIn("User=", u)
            self.assertIn("multi-user.target", autostart.systemd_unit(self.home, True))
        else:
            self.assertIn("MINUTE", autostart.plan(self.home, "login")[1]["run"]); self.assertIn(autostart.WATCH_TASK, autostart.plan(self.home, "off")[1]["run"])
            self.assertIn("ONLOGON", autostart.plan(self.home, "login")[0]["run"]); self.assertIn("SYSTEM", autostart.plan(self.home, "boot")[0]["run"])
        self.assertIn("watchdog", autostart.self_command(self.home, "watchdog"))


def make_release(tmp, version, sk, entry_ok=True, platform_tag=None, files=None):
    """Fabrique (manifeste signe, paquet zip) ; l'entree executable est un script Python qui imprime la version."""
    entry = "ofsi_entry.py"
    body = f"import json,sys\nprint(json.dumps({{'version':'{version}','protocol':{core.PROTOCOL if entry_ok else 99}}}))\n"
    contents = {entry: body.encode(), **(files or {})}
    pkg = pathlib.Path(tmp) / f"pkg-{version}.zip"
    with zipfile.ZipFile(pkg, "w") as z:
        for n, d in contents.items(): z.writestr(n, d)
    m = {"product": updater.PRODUCT, "version": version, "channel": "stable", "platform": platform_tag or updater.platform_tag(), "protocol_min": 1, "protocol_max": 1, "entry": entry,
         "files": [{"name": n, "sha256": hashlib.sha256(d).hexdigest(), "size": len(d)} for n, d in contents.items()], "package_sha256": updater.sha256_of(pkg)}
    mp = pathlib.Path(tmp) / f"manifest-{version}.json"; mp.write_text(json.dumps(B.sign_manifest(m, sk.hex()))); return mp, pkg


class UpdaterTests(TmpHome):
    def setUp(self):
        super().setUp(); self.sk = os.urandom(32); self.pk = ed25519.public_key(self.sk).hex(); self.home.config.write_text(json.dumps({"coordinator": "https://x", "public_key": self.pk}))

    def test_update_activate_rollback_and_data_untouched(self):
        (self.home.data / "state.json").write_text('{"token":"T"}'); (self.home.data / "ckpt_latest.pt").write_bytes(b"ck")
        mp, pkg = make_release(self.tmp, "2.0.1", self.sk)
        self.assertTrue(updater.update(self.home, mp, pkg, dry_run=True)["dry_run"]); self.assertFalse(updater.pointer_path(self.home).exists())
        r = updater.update(self.home, mp, pkg); self.assertTrue(r["ok"]); self.assertEqual(updater.read_pointer(self.home)["current"], "2.0.1"); self.assertTrue((self.home.versions / "2.0.1/ofsi_entry.py").exists())
        mp2, pkg2 = make_release(self.tmp, "2.0.2", self.sk); updater.update(self.home, mp2, pkg2); ptr = updater.read_pointer(self.home); self.assertEqual((ptr["current"], ptr["previous"]), ("2.0.2", "2.0.1"))
        r = updater.rollback(self.home); self.assertEqual(r["current"], "2.0.1"); self.assertEqual(updater.read_pointer(self.home)["current"], "2.0.1")
        self.assertEqual((self.home.data / "state.json").read_text(), '{"token":"T"}'); self.assertEqual((self.home.data / "ckpt_latest.pt").read_bytes(), b"ck")

    def test_refusals(self):
        mp, pkg = make_release(self.tmp, "2.0.1", self.sk)
        other = ed25519.public_key(os.urandom(32)).hex()
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp, pkg, public_key=other); self.assertEqual(e.exception.code, "UPD_SIGNATURE")
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp, pkg, public_key=""); 
        self.home.config.write_text(json.dumps({"coordinator": "x"}))
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp, pkg)
        self.assertEqual(e.exception.code, "UPD_NO_KEY"); self.home.config.write_text(json.dumps({"public_key": self.pk}))
        m = json.loads(mp.read_text()); m["version"] = "9.9.9"; bad = self.tmp / "tampered.json"; bad.write_text(json.dumps(m))
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, bad, pkg)
        self.assertEqual(e.exception.code, "UPD_SIGNATURE")
        mp0, pkg0 = make_release(self.tmp, "1.0.0", self.sk)
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp0, pkg0)
        self.assertEqual(e.exception.code, "UPD_DOWNGRADE")
        mpw, pkgw = make_release(self.tmp, "2.0.3", self.sk, platform_tag="amiga-m68k")
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mpw, pkgw)
        self.assertEqual(e.exception.code, "UPD_PLATFORM"); self.assertFalse(updater.pointer_path(self.home).exists())

    def test_hash_mismatch_and_zip_slip_and_selftest_failure_rollback(self):
        mp, pkg = make_release(self.tmp, "2.0.1", self.sk); raw = pkg.read_bytes()
        corrupt = self.tmp / "corrupt.zip"; corrupt.write_bytes(raw[:-30] + b"X" * 30)
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp, corrupt)
        self.assertEqual(e.exception.code, "UPD_HASH")
        m = json.loads(mp.read_text()); m["files"].append({"name": "../evil.txt", "sha256": "0" * 64, "size": 1}); m = B.sign_manifest(m, self.sk.hex()); mp.write_text(json.dumps(m))
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp, pkg)
        self.assertEqual(e.exception.code, "UPD_MANIFEST")
        mpb, pkgb = make_release(self.tmp, "2.0.4", self.sk, entry_ok=False)                      # l'EXE annonce un protocole incompatible : auto-test echoue, rien d'active
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mpb, pkgb)
        self.assertEqual(e.exception.code, "UPD_SELFTEST"); self.assertFalse(updater.pointer_path(self.home).exists()); self.assertFalse((self.home.versions / "2.0.4").exists())
        self.assertFalse((self.tmp / "evil.txt").exists())

    def test_busy_worker_requires_drain_and_post_activation_failure_restores_pointer(self):
        mp, pkg = make_release(self.tmp, "2.0.1", self.sk); updater.update(self.home, mp, pkg)
        mp2, pkg2 = make_release(self.tmp, "2.0.2", self.sk)
        calls = {"n": 0}
        def flaky(cmd, **kw):                                                                       # 1er auto-test (staging) OK, 2e (apres activation) KO
            calls["n"] += 1
            if calls["n"] == 1: return subprocess.run(cmd, **kw)
            return subprocess.CompletedProcess(cmd, 1, "", "boom")
        with self.assertRaises(updater.UpdateError) as e: updater.update(self.home, mp2, pkg2, runner=flaky)
        self.assertEqual(e.exception.code, "UPD_HEALTH"); self.assertEqual(updater.read_pointer(self.home)["current"], "2.0.1")      # retour arriere automatique

    def test_prune_keeps_current_and_previous(self):
        for v in ("2.0.1", "2.0.2", "2.0.3", "2.0.4", "2.0.5"):
            mp, pkg = make_release(self.tmp, v, self.sk); updater.update(self.home, mp, pkg)
        have = sorted(d.name for d in self.home.versions.iterdir() if d.is_dir()); self.assertIn("2.0.5", have); self.assertIn("2.0.4", have); self.assertLessEqual(len(have), updater.KEEP_VERSIONS)


class ManagerTests(TmpHome):
    def test_export_support_redacts_secrets(self):
        self.home.config.write_text(json.dumps({"coordinator": "https://x", "enroll_token": "SUPERSECRET", "proxy": "http://u:pw123@proxy:8080"}))
        (self.home.data / "worker.log").write_text("12:00 enroll token=SUPERSECRET ok\nAuthorization: Bearer ABCDEF\nproxy http://u:pw123@proxy:8080\n")
        r = manager.export_support(self.home, self.tmp / "s.zip"); blob = ""
        with zipfile.ZipFile(r["path"]) as z:
            for n in z.namelist(): blob += z.read(n).decode("utf-8", "replace")
        for s in ("SUPERSECRET", "ABCDEF", "pw123"): self.assertNotIn(s, blob, s)
        self.assertIn("SHA256SUMS.json", r["files"])

    def test_gui_requires_token_and_is_local(self):
        self.home.config.write_text(json.dumps({"coordinator": "https://x"})); box = {}; ev = threading.Event()
        def ready(url, token, srv): box.update(url=url, token=token, srv=srv); ev.set()
        t = threading.Thread(target=manager.serve, args=(self.home, 0, False, ready), daemon=True); t.start(); self.assertTrue(ev.wait(10))
        port = box["srv"].server_address[1]; base = f"http://127.0.0.1:{port}"
        try:
            self.assertIn(b"OpenFront SI", urllib.request.urlopen(base + "/").read())
            for path in ("/api/snapshot",):
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(base + path)
                self.assertEqual(e.exception.code, 403)
            req = urllib.request.Request(base + "/api/snapshot", headers={"X-OFSI-Token": box["token"]}); d = json.loads(urllib.request.urlopen(req).read()); self.assertEqual(d["status"]["state"], "stopped")
            req = urllib.request.Request(base + "/api/pause", method="POST", headers={"X-OFSI-Token": "bad"})
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
            self.assertEqual(e.exception.code, 403); self.assertFalse((self.home.data / "PAUSE").exists())
            req = urllib.request.Request(base + "/api/pause", method="POST", headers={"X-OFSI-Token": box["token"]}); urllib.request.urlopen(req); self.assertTrue((self.home.data / "PAUSE").exists())
            self.assertEqual(box["srv"].server_address[0], "127.0.0.1")
        finally: box["srv"].shutdown()


class CliTests(TmpHome):
    def test_version_status_help_and_default_cmd(self):
        for argv in (["version", "--json"], ["--home", str(self.home.root), "status", "--json"], ["--home", str(self.home.root), "diagnose", "--json"]):
            buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
            try: rc = cli.main(argv)
            finally: sys.stdout = old
            json.loads(buf.getvalue()); self.assertIn(rc, (0, core.EXIT_PREREQ))
        self.assertEqual(cli.main([]), core.EXIT_USAGE)
        self.assertEqual(cli.main(["--home", str(self.home.root), "start", "--json"]), core.EXIT_CONFIG)

    def test_uninstall_keeps_data_unless_purge(self):
        self.home.config.write_text("{}"); (self.home.data / "ckpt_latest.pt").write_bytes(b"c")
        self.assertEqual(cli.main(["--home", str(self.home.root), "uninstall", "--dry-run", "--json"]), 0); self.assertTrue(self.home.config.exists())
        self.assertEqual(cli.main(["--home", str(self.home.root), "uninstall", "--purge", "--json"]), core.EXIT_USAGE); self.assertTrue((self.home.data / "ckpt_latest.pt").exists())

    def test_redaction_and_default_home(self):
        self.assertEqual(core.redact({"token": "x", "a": {"password": "y", "u": "http://a:b@h"}}), {"token": "***", "a": {"password": "***", "u": "http://***@h"}})
        self.assertEqual(core.default_home({"OFSI_HOME": str(self.tmp)}), self.tmp)


if __name__ == "__main__":
    unittest.main()


class ProductDefaultCommandTests(TmpHome):
    def test_product_exe_default_and_explicit_commands(self):
        buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
        try:
            self.assertEqual(cli.main(["--home", str(self.home.root), "status", "--json"], default_cmd="gui"), 0)        # OFSI-Manager status : pas de GUI
            self.assertEqual(cli.main(["--home", str(self.home.root), "--json"], default_cmd="setup"), core.EXIT_PREREQ)  # OFSI-Setup sans commande : verification
        finally: sys.stdout = old
