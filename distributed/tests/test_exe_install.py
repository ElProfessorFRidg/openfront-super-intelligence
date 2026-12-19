"""Tests de l'installateur : transfert reprenable, runtime isole (bundle hors ligne reel : venv + pip --no-index, faux Node/moteur sous Linux), mises a jour distantes
(canaux, rollout, anti-rejeu, halt, revocation), service Windows (plans), profils, installation A/B. Les parties Windows reelles (SCM, ACL) sont testees par la CI windows-latest.
Lancer : python -m unittest distributed.tests.test_exe_install -v"""
import hashlib, platform, http.server, io, json, os, pathlib, stat, subprocess, sys, tarfile, tempfile, threading, time, unittest, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common import ed25519, bundle as B
from distributed.exe import lite, release, secrets as sec, core, transfer, runtime, remote, updater, winservice, supervisor, cli
from distributed.tests.test_exe import TmpHome, make_release, free_port, FakeCoordinator
from distributed.tests.harness import rmtree_force


class RangeServer:
    """Serveur de fichiers avec Range, coupures programmables et codes d'erreur programmables."""
    def __init__(self, files, cut_first=False, fail_first=0, ignore_range=False):
        outer = self; self.files = files; self.hits = []; self.fail = fail_first; self.cut = cut_first; self.ignore = ignore_range
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                outer.hits.append((self.path, self.headers.get("Range")))
                if outer.fail > 0: outer.fail -= 1; self.send_response(503); self.send_header("Retry-After", "0"); self.end_headers(); return
                d = outer.files.get(self.path)
                if d is None: self.send_response(404); self.end_headers(); return
                rng = self.headers.get("Range"); start = 0
                if rng and not outer.ignore: start = int(rng.split("=")[1].split("-")[0])
                if start >= len(d): self.send_response(416); self.end_headers(); return
                self.send_response(206 if start else 200)
                if start: self.send_header("Content-Range", f"bytes {start}-{len(d) - 1}/{len(d)}")
                self.send_header("Content-Length", str(len(d) - start)); self.end_headers()
                body = d[start:]
                if outer.cut and not start: outer.cut = False; self.wfile.write(body[: len(body) // 2]); self.wfile.flush(); self.connection.close(); return
                self.wfile.write(body)
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def close(self): self.srv.shutdown(); self.srv.server_close()


class TransferTests(TmpHome):
    def setUp(self):
        super().setUp(); self._env = {k: os.environ.pop(k) for k in list(os.environ) if k.lower() in ("no_proxy", "http_proxy", "https_proxy", "all_proxy")}
    def tearDown(self): os.environ.update(self._env); super().tearDown()

    def dl(self, srv, path, **kw): return transfer.download(srv.url + path, self.tmp / "out.bin", allow_system_proxy=False, env={}, sleep=lambda s: None, **kw)

    def test_ok_hash_and_cache(self):
        data = os.urandom(3 << 20); srv = RangeServer({"/a": data})
        try:
            r = self.dl(srv, "/a", sha256=hashlib.sha256(data).hexdigest()); self.assertEqual((self.tmp / "out.bin").read_bytes(), data); self.assertFalse(r["resumed"])
            n = len(srv.hits); r = self.dl(srv, "/a", sha256=hashlib.sha256(data).hexdigest()); self.assertTrue(r["cached"]); self.assertEqual(len(srv.hits), n)       # deja la et valide : aucun telechargement
        finally: srv.close()

    def test_resume_after_cut_connection(self):
        data = os.urandom(2 << 20); srv = RangeServer({"/a": data}, cut_first=True)
        try:
            r = self.dl(srv, "/a", sha256=hashlib.sha256(data).hexdigest()); self.assertTrue(r["resumed"]); self.assertEqual((self.tmp / "out.bin").read_bytes(), data)
            self.assertTrue(any(h[1] and h[1].startswith("bytes=") and h[1] != "bytes=0-" for h in srv.hits))
        finally: srv.close()

    def test_server_ignoring_range_restarts(self):
        data = os.urandom(1 << 20); srv = RangeServer({"/a": data}, cut_first=True, ignore_range=True)
        try: self.dl(srv, "/a", sha256=hashlib.sha256(data).hexdigest()); self.assertEqual((self.tmp / "out.bin").read_bytes(), data)
        finally: srv.close()

    def test_hash_mismatch_discards_and_errors(self):
        srv = RangeServer({"/a": b"x" * 1000})
        try:
            with self.assertRaises(transfer.TransferError) as e: self.dl(srv, "/a", sha256="0" * 64)
            self.assertEqual(e.exception.code, "TR_HASH"); self.assertFalse((self.tmp / "out.bin").exists()); self.assertFalse((self.tmp / "out.bin.part").exists())
        finally: srv.close()

    def test_retry_503_then_ok_and_404_no_retry(self):
        srv = RangeServer({"/a": b"hello"}, fail_first=2)
        try:
            r = self.dl(srv, "/a"); self.assertEqual(r["attempts"], 3)
            with self.assertRaises(transfer.TransferError) as e: self.dl(srv, "/zzz")
            self.assertEqual(e.exception.code, "TR_HTTP_404")
        finally: srv.close()

    def test_local_file_cache_and_parallel(self):
        src = self.tmp / "src"; src.mkdir(); items = []
        for i in range(5): (src / f"f{i}").write_bytes(os.urandom(1000 + i)); items.append({"url": (src / f"f{i}").as_uri(), "dest": self.tmp / "d" / f"f{i}", "sha256": transfer.file_sha256(src / f"f{i}")})
        res = transfer.download_many(items, workers=3, sleep=lambda s: None); self.assertEqual([r["size"] for r in res], [1000 + i for i in range(5)])
        items[2]["sha256"] = "1" * 64
        with self.assertRaises(transfer.TransferError): transfer.download_many([items[2]], sleep=lambda s: None)

    def test_rate_limit_sleeps(self):
        srv = RangeServer({"/a": b"x" * (1 << 20)}); slept = []
        try: transfer.download(srv.url + "/a", self.tmp / "o", limit_bps=512 * 1024, sleep=slept.append, allow_system_proxy=False, env={}); self.assertTrue(sum(slept) > 1.0)
        finally: srv.close()

    def test_disk_check_and_dead_server(self):
        with self.assertRaises(transfer.TransferError) as e: transfer.download(f"http://127.0.0.1:{free_port()}/a", self.tmp / "o", retries=1, sleep=lambda s: None, allow_system_proxy=False, env={})
        self.assertEqual(e.exception.code, "TR_NET")
        with self.assertRaises(transfer.TransferError) as e: transfer._space(self.tmp, 1 << 60)
        self.assertEqual(e.exception.code, "TR_DISK")


def tiny_wheel(path):
    name = "ofsitiny-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path / name, "w") as z:
        z.writestr("ofsitiny/__init__.py", "VALUE = 16\n")
        z.writestr("ofsitiny-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: ofsitiny\nVersion: 1.0\n")
        z.writestr("ofsitiny-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr("ofsitiny-1.0.dist-info/RECORD", "ofsitiny/__init__.py,,\nofsitiny-1.0.dist-info/METADATA,,\nofsitiny-1.0.dist-info/WHEEL,,\nofsitiny-1.0.dist-info/RECORD,,\n")


FAKE_NODE = f"""#!/usr/bin/env python3
import sys, os, pathlib
a = sys.argv[1:]
if a[:1] == ['-v']: print('v{runtime.NODE_VERSION}')
elif a and a[0].endswith('npm-cli.js'):
    if '--cache' in a: c = pathlib.Path(a[a.index('--cache') + 1]); c.mkdir(parents=True, exist_ok=True); (c / '_logs.txt').write_text('log')      # comme le vrai npm : ecrit dans son cache
    d = pathlib.Path('node_modules/tsx/dist'); d.mkdir(parents=True, exist_ok=True); (d / 'cli.mjs').write_text('//')
elif a and a[0].endswith('cli.mjs'): print('tsx fake 1.0')
else: sys.exit(3)
"""


def make_node_archive(dst):
    """Archive Node factice (Linux) : node/bin/node (script Python) + lib/node_modules/npm/bin/npm-cli.js."""
    asset = dst / runtime.node_asset(); dst.mkdir(parents=True, exist_ok=True)
    with tarfile.open(asset, "w:xz") as t:
        for name, data, mode in (("bin/node", FAKE_NODE.encode(), 0o755), ("lib/node_modules/npm/bin/npm-cli.js", b"//", 0o644)):
            ti = tarfile.TarInfo(f"node-v{runtime.NODE_VERSION}-linux-x64/{name}"); ti.size = len(data); ti.mode = mode; t.addfile(ti, io.BytesIO(data))
    return asset


def make_npm_tgz(dst):
    dst.mkdir(parents=True, exist_ok=True); p = dst / f"npm-{runtime.NPM_VERSION}.tgz"
    with tarfile.open(p, "w:gz") as t:
        ti = tarfile.TarInfo("package/bin/npm-cli.js"); ti.size = 2; t.addfile(ti, io.BytesIO(b"//"))
    return p


def make_engine_tar(dst):
    dst.mkdir(parents=True, exist_ok=True); p = dst / f"{runtime.ENGINE_COMMIT}.tar.gz"
    with tarfile.open(p, "w:gz") as t:
        for name, data in (("package.json", b'{"name":"engine"}'), ("src/index.ts", b"//")):
            ti = tarfile.TarInfo(f"openfrontio-{runtime.ENGINE_COMMIT}/{name}"); ti.size = len(data); t.addfile(ti, io.BytesIO(data))
    return p


@unittest.skipIf(os.name == "nt", "faux Node = script POSIX ; le chemin Windows est exerce par la CI (runtime reel)")
class RuntimeTests(TmpHome):
    def make_bundle(self, sk=None, variant="cpu"):
        b = self.tmp / "bundle"; (b / "wheels").mkdir(parents=True); tiny_wheel(b / "wheels"); make_node_archive(b / "node"); make_npm_tgz(b / "npm"); make_engine_tar(b / "engine"); (b / "npm-cache").mkdir()
        (b / "npm-cache" / "index").write_text("x"); lock = "ofsitiny==1.0\n"; (b / "lock.txt").write_text(lock)
        runtime.write_manifest(b, variant, lock, sk.hex() if sk else None, f"{sys.version_info[0]}.{sys.version_info[1]}"); return b

    def installer(self, b, **cfg):
        ins = runtime.Installer(self.home, "cpu", {"allow_unsigned_bundle": True, **cfg}, b, log=lambda *a: None, lock="ofsitiny==1.0\n"); ins.smoke_imports = ("ofsitiny",); return ins

    def test_offline_install_verify_repair(self):
        b = self.make_bundle(); ins = self.installer(b); r = ins.install()
        self.assertTrue(r["ok"], r); self.assertTrue(ins.p.py.exists()); self.assertEqual([s["step"] for s in r["steps"]], runtime.STEPS)
        from distributed.worker import hw as HW
        self.assertTrue(HW.engine_ok(str(ins.p.root))[0] or (ins.p.engine / "node_modules").is_dir()); self.assertEqual(HW.find_python(str(ins.p.root)), str(ins.p.root / ".venv/bin/python")); self.assertEqual(HW.find_node(str(ins.p.root)), str(ins.p.node_bin))
        self.assertTrue(ins.verify()["ok"]); runtime.verify_bundle(b, "cpu", "", True)                                        # le bundle reste intact apres installation (npm n'y a pas ecrit)
        r2 = ins.install(); self.assertEqual(r2["steps"], [])                         # idempotent : rien a refaire
        import shutil; shutil.rmtree(ins.p.npm_dir); self.assertEqual(ins.verify()["failed_steps"], ["node"]); shutil.rmtree(ins.p.node)                                                                         # on casse UNE piece
        v = ins.verify(); self.assertFalse(v["ok"]); self.assertEqual(v["failed_steps"], ["node"])
        rr = ins.repair(); self.assertTrue(rr["ok"]); self.assertEqual(rr["repaired"], ["node"]); self.assertTrue(ins.verify()["ok"])
        shutil.rmtree(ins.p.engine / "node_modules"); self.assertEqual(ins.verify()["failed_steps"], ["npm"]); self.assertEqual(ins.repair()["repaired"], ["npm"])

    def test_relative_bundle_path_is_resolved(self):
        b = self.make_bundle(); old = os.getcwd(); os.chdir(b.parent)
        try:
            ins = runtime.Installer(self.home, "cpu", {"allow_unsigned_bundle": True}, "bundle", log=lambda *a: None, lock="ofsitiny==1.0\n"); ins.smoke_imports = ("ofsitiny",)
            self.assertTrue(ins.bundle.is_absolute()); os.chdir(self.tmp); self.assertTrue(ins.install()["ok"])           # le cwd change (npm tourne dans le dossier du moteur)
        finally: os.chdir(old)

    def test_bundle_integrity_signature_and_variant(self):
        sk = os.urandom(32); pk = ed25519.public_key(sk).hex(); b = self.make_bundle(sk)
        self.assertEqual(runtime.verify_bundle(b, "cpu", pk)["variant"], "cpu")
        with self.assertRaises(RuntimeError): runtime.verify_bundle(b, "cpu", "")                                         # signe mais pas de cle de confiance
        with self.assertRaises(RuntimeError): runtime.verify_bundle(b, "cpu", ed25519.public_key(os.urandom(32)).hex())  # mauvaise cle
        with self.assertRaises(RuntimeError): runtime.verify_bundle(b, "cu128", pk)                                       # mauvaise variante
        (b / "wheels" / "ofsitiny-1.0-py3-none-any.whl").write_bytes(b"corrompu")
        with self.assertRaises(RuntimeError) as e: runtime.verify_bundle(b, "cpu", pk)
        self.assertIn("corrompu", str(e.exception))

    def test_unsigned_bundle_refused_without_consent_and_extra_files(self):
        b = self.make_bundle()
        with self.assertRaises(RuntimeError) as e: runtime.verify_bundle(b, "cpu", "", False)
        self.assertIn("non signe", str(e.exception)); runtime.verify_bundle(b, "cpu", "", True)
        (b / "extra.sh").write_text("rm -rf /")
        with self.assertRaises(RuntimeError) as e: runtime.verify_bundle(b, "cpu", "", True)
        self.assertIn("non declares", str(e.exception))

    def test_install_refused_on_wrong_python_for_bundle(self):
        b = self.make_bundle(); m = json.loads((b / "bundle.json").read_text()); m["python"] = "2.7"; (b / "bundle.json").write_text(json.dumps(m))
        with self.assertRaises(RuntimeError) as e: runtime.verify_bundle(b, "cpu", "", True)
        self.assertIn("Python 2.7", str(e.exception))

    def test_safe_extract_blocks_traversal_and_links(self):
        evil = self.tmp / "evil.tar"
        with tarfile.open(evil, "w") as t:
            ti = tarfile.TarInfo("top/../../escape.txt"); ti.size = 1; t.addfile(ti, io.BytesIO(b"x"))
        with self.assertRaises(ValueError): runtime.safe_extract(evil, self.tmp / "o1", strip=1)
        evil2 = self.tmp / "evil2.tar"
        with tarfile.open(evil2, "w") as t:
            ti = tarfile.TarInfo("top/link"); ti.type = tarfile.SYMTYPE; ti.linkname = "../../../etc/passwd"; t.addfile(ti)
        with self.assertRaises(ValueError): runtime.safe_extract(evil2, self.tmp / "o2", strip=1)
        z = self.tmp / "evil.zip"
        with zipfile.ZipFile(z, "w") as zf: zf.writestr("top/../../x.txt", "x")
        with self.assertRaises(ValueError): runtime.safe_extract(z, self.tmp / "o3", strip=1)
        self.assertFalse((self.tmp / "escape.txt").exists() or (self.tmp / "x.txt").exists())

    def test_cli_runtime_commands(self):
        b = self.make_bundle(); self.home.config.write_text(json.dumps({"coordinator": "https://x", "allow_unsigned_bundle": True}))
        self.assertEqual(cli.main(["--home", str(self.home.root), "runtime", "verify", "--json"]), core.EXIT_PREREQ)           # rien d'installe : pas de faux succes
        self.assertEqual(cli.main(["--home", str(self.home.root), "runtime", "install", "--variant", "cpu", "--bundle", str(b), "--dry-run", "--json"]), 0)
        self.assertEqual(cli.main(["--home", str(self.home.root), "runtime", "variant", "--json"]), 0)


class VariantTests(unittest.TestCase):
    def test_matrix(self):
        """Logique pilote -> variante seule (disponibilite des roues supposee : testee a part dans VariantAvailabilityTests)."""
        A = lambda v: True; cv = lambda gp, **k: runtime.choose_variant(gp, py_tag="cp312", torch_version="2.15.0", available=A, **k)
        g = lambda drv, cc: [{"name": "g", "driver": float(drv), "driver_major": drv, "cc": cc}]
        self.assertEqual(runtime.choose_variant([])["variant"], "cpu"); self.assertEqual(cv(g(590, 12.0))["variant"], "cu132"); self.assertEqual(cv(g(575, 12.0))["variant"], "cu129")
        self.assertEqual(cv(g(561, 8.9))["variant"], "cu126"); self.assertEqual(cv(g(530, 7.5))["variant"], "cu121"); self.assertEqual(cv(g(470, 7.5))["variant"], "cpu")
        self.assertEqual(cv(g(551, 12.0))["variant"], "cpu"); self.assertEqual(cv(g(551, 12.0), force="cu126")["variant"], "cu126")
        self.assertEqual(cv([{"driver_major": 575, "cc": 8.9, "name": "a"}, {"driver_major": 530, "cc": 8.0, "name": "b"}])["variant"], "cu121")      # le plus ancien pilote decide
        self.assertEqual(cv([{"driver_major": 530, "cc": 12.0, "name": "a"}])["variant"], "cpu")                 # Blackwell + pilote ancien : repli CPU explicite
        self.assertEqual(runtime.lock_for_variant("torch==2.15.0+cpu\nnumpy==1\n", "cu128"), "torch==2.15.0+cu128\nnumpy==1\n")
    def test_pins_match_ofsi_sh(self):
        s = (pathlib.Path(__file__).resolve().parents[2] / "ofsi.sh").read_text(); self.assertIn(runtime.ENGINE_COMMIT, s); self.assertIn(runtime.NODE_VERSION, s)


class RemoteUpdateTests(TmpHome):
    def setUp(self):
        super().setUp(); self.sk = os.urandom(32); self.pk = ed25519.public_key(self.sk).hex(); self.cfg = {"coordinator": "https://x", "public_key": self.pk}
        self.home.config.write_text(json.dumps(self.cfg)); self.site = self.tmp / "site"; self.site.mkdir(); self.base = self.site.as_uri(); self.seq = 0
    def publish(self, version, channel="stable", **kw):
        mp, pkg = make_release(self.tmp, version, self.sk); (self.site / mp.name).write_bytes(mp.read_bytes()); (self.site / pkg.name).write_bytes(pkg.read_bytes())
        self.seq += 1; idx = {"product": updater.PRODUCT, "channel": channel, "sequence": self.seq, "issued": time.time(), "expires": time.time() + 3600, "version": version, "manifest": mp.name, "package": pkg.name, **kw}
        (self.site / f"{channel}.json").write_text(json.dumps(B.sign_manifest(idx, self.sk.hex()))); return idx
    def apply(self, channel="stable", **kw): return remote.apply(self.home, self.base, channel, self.pk, {**self.cfg, **kw.pop("cfg", {})}, **kw)

    def test_full_flow_and_up_to_date(self):
        self.publish("2.1.0"); r = self.apply(); self.assertEqual(r["to"], "2.1.0"); self.assertEqual(updater.read_pointer(self.home)["current"], "2.1.0")
        r = self.apply(); self.assertEqual(r["action"], "none"); self.assertIn("a jour", r["reason"])

    def test_signature_expiry_replay(self):
        idx = self.publish("2.1.0"); other = os.urandom(32)
        with self.assertRaises(updater.UpdateError) as e: remote.fetch_index(self.home, self.base, "stable", ed25519.public_key(other).hex(), self.cfg)
        self.assertEqual(e.exception.code, "UPD_SIGNATURE")
        with self.assertRaises(updater.UpdateError) as e: remote.fetch_index(self.home, self.base, "stable", self.pk, self.cfg, now=time.time() + 7200)
        self.assertEqual(e.exception.code, "UPD_EXPIRED")
        old = (self.site / "stable.json").read_bytes(); self.publish("2.1.1")
        remote.fetch_index(self.home, self.base, "stable", self.pk, self.cfg)                                              # sequence 2 enregistree
        (self.site / "stable.json").write_bytes(old)                                                                       # un attaquant rejoue l'ancien index (sequence 1)
        with self.assertRaises(updater.UpdateError) as e: remote.fetch_index(self.home, self.base, "stable", self.pk, self.cfg)
        self.assertEqual(e.exception.code, "UPD_REPLAY"); self.assertIsNone(updater.read_pointer(self.home).get("current"))

    def test_halt_revoked_pin_defer_urgent(self):
        self.publish("2.1.0", halt=True); self.assertIn("suspendu", self.apply()["reason"])
        self.publish("2.1.1", revoked=["2.1.1"]); self.assertIn("revoquee", self.apply()["reason"])
        self.publish("2.1.2"); self.assertIn("epinglee", self.apply(cfg={"update_pin": "2.0.9"})["reason"])
        self.assertIn("reportee", self.apply(cfg={"update_defer_until": time.time() + 999})["reason"])
        self.publish("2.1.3", urgent=True); r = self.apply(cfg={"update_defer_until": time.time() + 999}); self.assertTrue(r["urgent"]); self.assertEqual(updater.read_pointer(self.home)["current"], "2.1.3")   # urgence securite : le report local ne s'applique pas

    def test_canary_optin_and_rollout_buckets(self):
        self.publish("2.1.0", channel="canary"); self.assertIn("opt-in", self.apply("canary")["reason"])
        r = self.apply("canary", cfg={"update_channel": "canary"}); self.assertEqual(r["to"], "2.1.0")
        ids = [hashlib.sha256(str(i).encode()).hexdigest() for i in range(400)]; inside = sum(remote.bucket(m, "v") < 25 for m in ids); self.assertTrue(70 < inside < 130)
        self.assertEqual(remote.bucket("m", "v"), remote.bucket("m", "v"))                                                  # stable pour une machine donnee
        self.publish("2.2.0", rollout={"percent": 0, "salt": "s"}); self.assertIn("progressif", self.apply()["reason"])
        self.publish("2.2.1", rollout={"percent": 100}); self.assertEqual(self.apply()["to"], "2.2.1")

    def test_unreachable_index_is_not_fatal_and_no_key_refused(self):
        r = remote.fetch_index(self.home, (self.tmp / "nope").as_uri(), "stable", self.pk, self.cfg); self.assertEqual(r["action"], "blocked")
        self.publish("2.1.0")
        with self.assertRaises(updater.UpdateError) as e: remote.fetch_index(self.home, self.base, "stable", "", self.cfg)
        self.assertEqual(e.exception.code, "UPD_NO_KEY")

    def test_cli_check_and_apply(self):
        self.publish("2.1.0"); self.assertEqual(cli.main(["--home", str(self.home.root), "update", "--url", self.base, "--check", "--json"]), 0)
        self.assertIsNone(updater.read_pointer(self.home).get("current")); self.assertEqual(cli.main(["--home", str(self.home.root), "update", "--url", self.base, "--json"]), 0)
        self.assertEqual(updater.read_pointer(self.home)["current"], "2.1.0")


class SecretsAndBreakerTests(TmpHome):
    def test_protect_roundtrip_and_setup_never_writes_plain_token(self):
        v = sec.protect("TOP-SECRET"); self.assertTrue(sec.is_protected(v)); self.assertNotIn("TOP-SECRET", v); self.assertEqual(sec.reveal(v), "TOP-SECRET"); self.assertEqual(sec.reveal("brut"), "brut")
        from distributed.exe import setupx
        setupx.configure(self.home, "https://x", enroll_token="TOP-SECRET"); raw = self.home.config.read_text(); self.assertNotIn("TOP-SECRET", raw)
        self.assertEqual(sec.reveal(json.loads(raw)["enroll_token"]), "TOP-SECRET")
        if not core.IS_WINDOWS: self.assertEqual(stat.S_IMODE(self.home.config.stat().st_mode), 0o600)

    def test_worker_main_decodes_protected_token(self):
        from distributed.worker import worker as W
        cfg = {"coordinator": "http://127.0.0.1:9", "enroll_token": sec.protect("TOK"), "work_dir": str(self.home.data)}; self.home.config.write_text(json.dumps(cfg)); seen = {}
        class Stop(Exception): pass
        def fake_init(c): seen["tok"] = c["enroll_token"]; raise Stop()
        old = W.Worker.__init__; W.Worker.__init__ = lambda self, c: fake_init(c)
        try:
            sys.argv = ["w", "--config", str(self.home.config)]
            with self.assertRaises(Stop): W.main()
        finally: W.Worker.__init__ = old
        self.assertEqual(seen["tok"], "TOK")

    def test_circuit_breaker_blocks_retry_of_failed_version(self):
        sk = os.urandom(32); pk = ed25519.public_key(sk).hex(); self.home.config.write_text(json.dumps({"public_key": pk})); site = self.tmp / "site"; site.mkdir()
        mp, pkg = make_release(self.tmp, "2.5.0", sk, entry_ok=False); (site / mp.name).write_bytes(mp.read_bytes()); (site / pkg.name).write_bytes(pkg.read_bytes())
        idx = {"product": updater.PRODUCT, "channel": "stable", "sequence": 1, "expires": time.time() + 600, "version": "2.5.0", "manifest": mp.name, "package": pkg.name}
        (site / "stable.json").write_text(json.dumps(B.sign_manifest(idx, sk.hex())))
        with self.assertRaises(updater.UpdateError): remote.apply(self.home, site.as_uri(), "stable", pk, {"public_key": pk})                  # auto-test echoue (protocole incompatible)
        self.assertIn("2.5.0", updater.failed_versions(self.home))
        idx["sequence"] = 2; (site / "stable.json").write_text(json.dumps(B.sign_manifest(idx, sk.hex())))
        r = remote.apply(self.home, site.as_uri(), "stable", pk, {"public_key": pk}); self.assertEqual(r["action"], "none"); self.assertIn("disjoncteur", r["reason"])


FAKE_EXE = "#!/bin/sh\nprintf '{\\n \"version\": \"%s\",\\n \"protocol\": 1\\n}\\n'\n"          # JSON indente multi-lignes, comme le vrai `version --json`


@unittest.skipIf(os.name == "nt", "faux EXE = script POSIX ; Lite reel teste par la CI (EXE geles)")
class LiteTests(TmpHome):
    def setUp(self):
        super().setUp(); self.sk = os.urandom(32); self.pk = ed25519.public_key(self.sk).hex(); self.dist = self.tmp / "dist"; self.dist.mkdir()
        for n in ("OFSI-Connect", "OFSI-Setup", "OFSI-Worker", "OFSI-Manager", "OFSI-Updater"): (self.dist / n).write_text(FAKE_EXE % "2.9.0"); (self.dist / n).chmod(0o755)
        self.rel = self.tmp / "rel"; release.make_release(self.dist, self.rel, self.sk.hex(), version="2.9.0")
    def lite(self, *a): return lite.main(["--home", str(self.home.root), "--json", *a])

    def test_download_exes_from_signed_release_then_idempotent(self):
        self.assertEqual(self.lite("--url", self.rel.as_uri(), "--public-key", self.pk, "--components", "exes", "--source", str(self.tmp / "vide"), "--yes"), 0)
        self.assertEqual(updater.read_pointer(self.home)["current"], "2.9.0"); self.assertTrue((self.home.root / "bin" / "OFSI-Worker").exists()); self.assertTrue((self.home.versions / "2.9.0" / "OFSI-Setup").exists())
        self.assertEqual(self.lite("--url", self.rel.as_uri(), "--public-key", self.pk, "--components", "exes", "--check"), 0)           # deja en place : rien a faire

    def test_wrong_key_refused_and_nothing_installed(self):
        self.assertNotEqual(self.lite("--url", self.rel.as_uri(), "--public-key", ed25519.public_key(os.urandom(32)).hex(), "--components", "exes", "--source", str(self.tmp / "vide"), "--yes"), 0)
        self.assertFalse(updater.pointer_path(self.home).exists())

    def test_uses_local_source_without_any_url(self):
        self.assertEqual(self.lite("--source", str(self.dist), "--components", "exes", "--yes"), 0); self.assertEqual(updater.read_pointer(self.home)["current"], core.EXE_VERSION)

    def test_nothing_available_is_reported_and_consent_required(self):
        self.assertEqual(self.lite("--source", str(self.tmp / "vide"), "--components", "exes", "--check"), core.EXIT_PREREQ)
        self.assertEqual(self.lite("--source", str(self.dist), "--components", "exes"), core.EXIT_USAGE)                                  # non interactif sans --yes

    def test_plan_prefers_local_bundle_for_runtime(self):
        b = self.tmp / "src" / "bundle"; b.mkdir(parents=True); (b / "bundle.json").write_text("{}"); plan = lite.inspect(self.home, lite.argparse.Namespace(url="", public_key="", source=str(self.tmp / "src"), bundle=None, variant="cpu", allow_unsigned=True), {})
        self.assertEqual(plan["components"]["runtime"]["action"], "local-source"); self.assertEqual(plan["components"]["exes"]["action"], "missing")


@unittest.skipIf(os.name == "nt", "wrapper POSIX")
class StandalonePythonTests(TmpHome):
    def test_bundle_python_used_when_system_has_none(self):
        arch = self.tmp / "pbs.tar.gz"; w = f"#!/bin/sh\nexec {sys.executable} \"$@\"\n".encode()
        with tarfile.open(arch, "w:gz") as t:
            ti = tarfile.TarInfo("python/bin/python3"); ti.size = len(w); ti.mode = 0o755; t.addfile(ti, io.BytesIO(w))
        b = self.tmp / "b"; (b / "python").mkdir(parents=True); (b / "python" / arch.name).write_bytes(arch.read_bytes())
        ins = runtime.Installer(self.home, "cpu", {}, str(b), log=lambda *a: None, lock="x==1\n"); py = ins._standalone_python()
        self.assertTrue(py and py.endswith("python/bin/python3")); self.assertTrue(pathlib.Path(py).exists())
        ins2 = runtime.Installer(self.home, "cpu", {}, None, log=lambda *a: None, lock="x==1\n"); self.assertIsNone(ins2._standalone_python())                  # sans archive ni python_url+sha256 : jamais de telechargement non verifie


class WizardTests(TmpHome):
    def io(self, answers, lines=None):
        from distributed.exe import wizard
        out = []; return wizard.IO(answers, say=out.append, scripted=True), out

    def test_scripted_wizard_creates_everything_and_tests_connection(self):
        from distributed.exe import wizard
        c = FakeCoordinator()
        try:
            io, out = self.io({"home": str(self.home.root), "url": c.url, "name": "pc-test", "token": "ENROLL-XYZ", "profile": "eco", "gpu": False, "autostart": "manual", "install_exes": False, "install_runtime": False, "start": False})
            os.environ["NO_PROXY"] = "127.0.0.1"
            self.assertEqual(wizard.run(None, io, components=True), 0)
        finally: c.close(); os.environ.pop("NO_PROXY", None)
        cfg = json.loads(self.home.config.read_text()); raw = self.home.config.read_text()
        self.assertEqual((cfg["name"], cfg["profile"], cfg["limits"]["use_gpu"], cfg["coordinator"]), ("pc-test", "eco", False, c.url)); self.assertNotIn("ENROLL-XYZ", raw); self.assertEqual(sec.reveal(cfg["enroll_token"]), "ENROLL-XYZ")
        txt = "\n".join(out); self.assertIn("serveur joignable", txt); self.assertIn("Jeton enregistre protege", txt); self.assertNotIn("ENROLL-XYZ", txt)

    def test_invalid_answers_abort_cleanly(self):
        from distributed.exe import wizard
        io, out = self.io({"home": str(self.home.root), "url": "ftp://nope"})
        with self.assertRaises(wizard.Aborted): wizard.run(None, io)
        self.assertFalse(self.home.config.exists())
        io, out = self.io({"home": str(self.home.root), "url": "http://example.com"})                                       # http hors machine locale : refuse
        with self.assertRaises(wizard.Aborted): wizard.run(None, io)

    def test_interactive_retry_with_proxy_then_success(self):
        from distributed.exe import wizard
        c = FakeCoordinator(); said = []
        # url refuse d'abord (port ferme), l'utilisateur corrige l'adresse puis la connexion marche
        bad = f"http://127.0.0.1:{free_port()}"; seq = iter(["", str(self.home.root), bad, "n", "n", "o", c.url, "pc", "", "", "balanced", "o", "manual", "n", "n", "n"])      # code (Entree = manuel), dossier, url KO, pas de proxy, ne pas continuer, reessayer, bonne url, nom, cle, releases, profil, gpu, demarrage, exes, runtime, start
        def ask(prompt): return next(seq)
        io = wizard.IO({}, say=said.append, ask=ask, secret=lambda p: "TOKEN1")
        os.environ["NO_PROXY"] = "127.0.0.1"
        try: rc = wizard.run(None, io)
        finally: c.close(); os.environ.pop("NO_PROXY", None)
        self.assertEqual(rc, 0); txt = "\n".join(said); self.assertIn("ECHEC", txt); self.assertIn("NET_TCP_REFUSED", txt); self.assertIn("serveur joignable", txt); self.assertEqual(json.loads(self.home.config.read_text())["coordinator"], c.url)

    def test_cli_wizard_requires_tty_or_answers_and_reads_answers_file(self):
        from distributed.exe import wizard
        c = FakeCoordinator(); af = self.tmp / "a.json"; af.write_text(json.dumps({"home": str(self.home.root), "url": c.url, "name": "n", "token": "T", "autostart": "manual", "install_exes": False, "install_runtime": False, "start": False}))
        os.environ["NO_PROXY"] = "127.0.0.1"
        try: self.assertEqual(wizard.main(["--answers", str(af)]), 0)
        finally: c.close(); os.environ.pop("NO_PROXY", None)
        self.assertTrue(self.home.config.exists()); self.assertEqual(wizard.main(["--answers", str(self.tmp / "absent.json")]), core.EXIT_USAGE)


class NativeGuiTests(TmpHome):
    def test_view_model_and_window(self):
        from distributed.exe import nativegui
        self.home.config.write_text(json.dumps({"coordinator": "https://x", "profile": "eco"})); m = nativegui.view_model(self.home)
        self.assertEqual((m["state"], m["profile"], m["running"]), ("Arrete", "eco", False)); self.assertIn("non installe", m["runtime"])
        try:
            import tkinter; root = tkinter.Tk()
        except Exception: self.skipTest("pas d'affichage / tkinter (ex. Linux headless) : fenetre testee sous Windows en CI")
        root.destroy()
        rc = {}; old = tkinter.Tk.mainloop; tkinter.Tk.mainloop = lambda self, n=0: self.update() or self.destroy()          # une iteration puis fermeture
        try: rc["v"] = nativegui.run(self.home)
        finally: tkinter.Tk.mainloop = old
        self.assertEqual(rc["v"], core.EXIT_OK)

    def test_graceful_without_display(self):
        from distributed.exe import nativegui
        import builtins; real = builtins.__import__
        def fake(name, *a, **k):
            if name == "tkinter": raise ImportError("absent")
            return real(name, *a, **k)
        builtins.__import__ = fake
        try: self.assertEqual(nativegui.run(self.home), core.EXIT_USAGE)
        finally: builtins.__import__ = real


class ServiceAndProfileTests(TmpHome):
    def test_service_plan(self):
        plan = winservice.install_plan(self.home, exe="C:\\OFSI\\OFSI-Worker.exe"); flat = [" ".join(c) for c in plan]
        self.assertIn("delayed-auto", flat[0]); self.assertIn("service run", flat[0]); self.assertTrue(any("failure" in f and "restart" in f for f in flat)); self.assertTrue(any("icacls" in f and "S-1-5-32-545:(OI)(CI)RX" in f for f in flat))
        os.environ["PW_T"] = "s3cret"
        try:
            r = winservice.install(self.home, account=".\\svc", password_env="PW_T", dry_run=True, exe="x.exe"); self.assertNotIn("s3cret", json.dumps(r)); self.assertIn("***", json.dumps(r))
        finally: os.environ.pop("PW_T")
        self.assertEqual(winservice.uninstall(dry_run=True)["plan"][-1][1], "delete")

    def test_service_stub_requires_onedir(self):
        self.assertIsNone(winservice.find_worker_onedir() if not (pathlib.Path(sys.executable).parent / "_internal").is_dir() else None)
        d = self.tmp / "w" / "OFSI-Worker"; (d / "_internal").mkdir(parents=True); (d / ("OFSI-Worker.exe" if core.IS_WINDOWS else "OFSI-Worker")).write_bytes(b"x")
        old = sys.executable; sys.executable = str(d / ("OFSI-Worker.exe" if core.IS_WINDOWS else "OFSI-Worker"))
        try:
            self.assertEqual(winservice.find_worker_onedir(), d.resolve()); exe = winservice.install_stub(self.home); self.assertTrue(exe.exists()); self.assertEqual(exe, winservice.stub_exe(self.home)); self.assertTrue((exe.parent / "_internal").is_dir())
            self.assertEqual(winservice.refresh(self.home)["ok"] if not core.IS_WINDOWS else True, True)
        finally: sys.executable = old

    def test_service_refusals_and_linux_behaviour(self):
        r = winservice.install(self.home, dry_run=False, consent=False)
        self.assertFalse(r["ok"])
        if not core.IS_WINDOWS:
            self.assertEqual(winservice.run_service(self.home), core.EXIT_USAGE); self.assertIsNone(winservice.state())

    def test_profiles(self):
        self.assertEqual(supervisor.thread_budget("high", {}, phys=8), 8); self.assertEqual(supervisor.thread_budget("balanced", {}, phys=8), 6); self.assertEqual(supervisor.thread_budget("eco", {}, phys=8), 2)
        self.assertEqual(supervisor.thread_budget("eco", {}, phys=2), 1); self.assertEqual(supervisor.thread_budget("high", {"limits": {"max_cores": 3}}, phys=8), 3)
        self.home.config.write_text(json.dumps({"profile": "eco", "limits": {"max_cores": 2}})); env = supervisor.worker_env(self.home); self.assertEqual(env["OMP_NUM_THREADS"], "2")
        self.assertEqual(supervisor.profile_of(self.home)[0], "eco"); self.home.config.write_text(json.dumps({"profile": "extreme"})); self.assertEqual(supervisor.profile_of(self.home)[0], "balanced")    # Extreme n'existe pas ici
        self.assertEqual(cli.main(["--home", str(self.home.root), "profile", "high", "--json"]), 0); self.assertEqual(json.loads(self.home.config.read_text())["profile"], "high")
        if not core.IS_WINDOWS:
            p = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(5)"])
            try: supervisor.apply_priority(p.pid, "eco"); self.assertEqual(os.getpriority(os.PRIO_PROCESS, p.pid), 10)
            finally: p.kill(); p.wait()

    def test_bootstrap_install_idempotent_and_reexec_pointer(self):
        src = self.tmp / "dist"; src.mkdir()
        for n in ("OFSI-Connect", "OFSI-Worker"): (src / n).write_bytes(b"#!/bin/sh\necho " + n.encode()); (src / n).chmod(0o755)
        (src / "OFSI-Dir").mkdir(); (src / "OFSI-Dir" / "_internal").mkdir(); (src / "OFSI-Dir" / "OFSI-Dir").write_bytes(b"x"); (src / "OFSI-Dir" / "_internal" / "lib.so").write_bytes(b"y")     # EXE onedir
        (src / "notes.txt").write_text("x"); self.home.config.write_text('{"keep":1}')
        r = updater.bootstrap_install(self.home, src, "2.0.0"); self.assertEqual(sorted(r["files"]), ["OFSI-Connect", "OFSI-Dir", "OFSI-Worker"]); self.assertTrue((self.home.versions / "2.0.0" / "OFSI-Dir" / "_internal" / "lib.so").exists()); self.assertTrue((self.home.root / "bin" / "OFSI-Dir" / "_internal").is_dir()); self.assertEqual(updater.read_pointer(self.home)["current"], "2.0.0")
        self.assertTrue((self.home.root / "bin" / "OFSI-Worker").exists()); self.assertTrue((self.home.versions / "2.0.0" / "OFSI-Connect").exists())
        updater.bootstrap_install(self.home, src, "2.0.0"); self.assertEqual(json.loads(self.home.config.read_text()), {"keep": 1})
        with self.assertRaises(updater.UpdateError): updater.bootstrap_install(self.home, self.tmp / "vide", "2.0.0")
        self.assertEqual(cli.main(["--home", str(self.home.root), "install", "--dry-run", "--json"]), 0)


if __name__ == "__main__":
    unittest.main()


class ConnectCodeTests(TmpHome):
    """Installation « un seul code » : le code de connexion contient serveur + jeton + cle ; l'assistant n'a plus rien a demander."""
    def io(self, answers):
        from distributed.exe import wizard
        out = []; return wizard.IO(answers, say=out.append, scripted=True), out
    def test_roundtrip_and_errors(self):
        from distributed.common import connect_code as CC
        c = CC.encode("https://ofsi.exemple.fr/", "enr_ABC-def_123", "ab" * 32, "https://rel.exemple.fr/")
        self.assertTrue(c.startswith("OFSI1-")); d = CC.decode("  " + c + "\n")
        self.assertEqual(d, {"url": "https://ofsi.exemple.fr", "token": "enr_ABC-def_123", "public_key": "ab" * 32, "releases": "https://rel.exemple.fr"})
        self.assertEqual(CC.find("OFSI-Setup_" + c + ".exe")["token"], "enr_ABC-def_123"); self.assertIsNone(CC.find("OFSI-Setup.exe", ""))
        body, crc = c[6:].rsplit("-", 1)
        for bad in ("bonjour", c[:-1] + ("0" if c[-1] != "0" else "1"), "OFSI1-" + body[:-3] + "-" + crc):
            with self.assertRaises(CC.CodeError): CC.decode(bad)
        with self.assertRaises(CC.CodeError): CC.encode("ftp://x", "t")
        with self.assertRaises(CC.CodeError): CC.encode("https://x", "")

    def test_js_encoder_is_identical_to_python(self):
        import shutil, subprocess
        from distributed.common import connect_code as CC
        node = shutil.which("node")
        if not node: self.skipTest("node absent")
        src = (pathlib.Path(__file__).resolve().parents[1] / "coordinator" / "web" / "js" / "operator.js").read_text(encoding="utf-8")
        fn = src[src.index("const CRC = "):src.index("export function showEnroll")].replace("export function", "function")
        cases = [("https://ofsi.exemple.fr", "enr_x", "", ""), ("http://127.0.0.1:8787/", "enr_" + "Z9_-" * 10, "cd" * 32, "https://r.fr/")]
        js = fn + "\nconst C=" + json.dumps(cases) + ";console.log(JSON.stringify(C.map(c=>connectCode(...c))))"
        out = json.loads(subprocess.run([node, "--input-type=module"], input=js, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual(out, [CC.encode(*c) for c in cases])

    def test_express_wizard_with_only_the_code_configures_everything(self):
        from distributed.exe import wizard
        from distributed.common import connect_code as CC
        c = FakeCoordinator(); code = CC.encode(c.url, "ENROLL-CODE-1", "ef" * 32)
        try:
            os.environ["NO_PROXY"] = "127.0.0.1"
            io, out = self.io({"code": code, "home": str(self.home.root), "install_exes": False, "install_runtime": False, "start": False, "autostart": "manual"})
            self.assertEqual(wizard.run(None, io, components=True), 0)
        finally: c.close(); os.environ.pop("NO_PROXY", None)
        cfg = json.loads(self.home.config.read_text()); raw = self.home.config.read_text()
        self.assertEqual((cfg["coordinator"], cfg["public_key"], cfg["profile"]), (c.url, "ef" * 32, "balanced")); self.assertEqual(cfg["name"], (platform.node() or "pc")[:32])
        self.assertEqual(sec.reveal(cfg["enroll_token"]), "ENROLL-CODE-1"); self.assertNotIn("ENROLL-CODE-1", raw); txt = "\n".join(out)
        self.assertIn("Code de connexion reconnu", txt); self.assertIn("serveur joignable", txt); self.assertNotIn("ENROLL-CODE-1", txt)

    def test_code_from_exe_name_and_bad_code_aborts(self):
        from distributed.exe import wizard
        from distributed.common import connect_code as CC
        code = CC.encode("https://ofsi.exemple.fr", "T1"); old = sys.argv[0]
        try:
            sys.argv[0] = str(self.tmp / f"OFSI-Setup_{code}.exe"); io, _ = self.io({}); self.assertEqual(wizard.connection_code(io)["token"], "T1")
        finally: sys.argv[0] = old
        io, _ = self.io({"code": "OFSI1-abcdefghijklmnopqrst-00000000", "home": str(self.home.root)})
        with self.assertRaises(wizard.Aborted): wizard.run(None, io)
        self.assertFalse(self.home.config.exists())

    def test_setup_cli_accepts_code(self):
        from distributed.exe import cli
        from distributed.common import connect_code as CC
        code = CC.encode("https://ofsi.exemple.fr", "ENR-CLI-9", "aa" * 32)
        self.assertEqual(cli.main(["--home", str(self.home.root), "setup", "--code", code, "--yes", "--json"]), 0)
        cfg = json.loads(self.home.config.read_text()); self.assertEqual((cfg["coordinator"], cfg["public_key"]), ("https://ofsi.exemple.fr", "aa" * 32)); self.assertEqual(sec.reveal(cfg["enroll_token"]), "ENR-CLI-9")
        self.assertNotEqual(cli.main(["--home", str(self.home.root), "setup", "--code", "OFSI1-pasbon", "--yes", "--json"]), 0)


class ConfigPermissions(TmpHome):
    """Audit : le jeton d'enrolement (protege « plain: » hors Windows) ne doit jamais devenir lisible par les autres comptes apres une reecriture."""
    @unittest.skipIf(os.name == "nt", "droits POSIX")
    def test_config_with_token_stays_0600_after_every_rewrite(self):
        from distributed.exe import wizard, setupx
        from distributed.common import connect_code as CC
        c = FakeCoordinator()
        try:
            os.environ["NO_PROXY"] = "127.0.0.1"
            io = wizard.IO({"code": CC.encode(c.url, "ENR-PERM-1"), "home": str(self.home.root), "install_exes": False, "install_runtime": False, "start": False, "autostart": "manual"}, say=lambda *a: None, scripted=True)
            self.assertEqual(wizard.run(None, io, components=True), 0)
        finally: c.close(); os.environ.pop("NO_PROXY", None)
        self.assertEqual(stat.S_IMODE(self.home.config.stat().st_mode), 0o600)
        cfg = json.loads(self.home.config.read_text()); cfg["profile"] = "eco"; core.write_json_atomic(self.home.config, cfg)
        self.assertEqual(stat.S_IMODE(self.home.config.stat().st_mode), 0o600)
        core.write_json_atomic(self.tmp / "public.json", {"a": 1}); self.assertNotEqual(stat.S_IMODE((self.tmp / "public.json").stat().st_mode), 0o600)   # sans secret : droits par defaut


class DoubleClickTests(TmpHome):
    """Retour utilisateur : un EXE lance par double-clic ouvrait une console qui se fermait aussitot (« worker.json manquant ») sans rien laisser lire."""
    def test_window_waits_for_enter_even_on_error(self):
        from distributed.exe import cli
        seen = []
        old = (core.launched_by_double_click, __builtins__["input"] if isinstance(__builtins__, dict) else __builtins__.input)
        core.launched_by_double_click = lambda: True
        import builtins; real_input = builtins.input; builtins.input = lambda p="": seen.append(p) or ""
        old_argv = sys.argv
        try:
            sys.argv = ["OFSI-Setup.exe", "--home", str(self.home.root), "setup", "--code", "OFSI1-invalide", "--yes"]
            rc = cli.main(None, default_cmd="setup"); self.assertNotEqual(rc, 0)
            self.assertEqual(len(seen), 1, "une seule pause, meme en cas d'erreur")
            sys.argv = ["OFSI-Setup.exe", "--version"]; seen.clear(); self.assertEqual(cli.main(None, default_cmd="setup"), 0); self.assertEqual(len(seen), 1)
            seen.clear(); cli.main(["--version"], default_cmd="setup"); self.assertEqual(seen, [], "appel programmatique : jamais de pause")
            core.launched_by_double_click = lambda: False; sys.argv = ["OFSI-Setup.exe", "--version"]; cli.main(None, default_cmd="setup"); self.assertEqual(seen, [], "terminal deja ouvert : pas de pause")
        finally: builtins.input = real_input; core.launched_by_double_click = old[0]; sys.argv = old_argv

    def test_unexpected_crash_is_shown_not_swallowed(self):
        from distributed.exe import cli
        import builtins, io, contextlib
        real = cli._main; cli._main = lambda a, d: (_ for _ in ()).throw(RuntimeError("panne simulee"))
        core_dc = core.launched_by_double_click; core.launched_by_double_click = lambda: True
        prompts = []; real_input = builtins.input; builtins.input = lambda p="": prompts.append(p) or ""
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): rc = cli.main(None, default_cmd="setup")
        finally: cli._main = real; core.launched_by_double_click = core_dc; builtins.input = real_input
        self.assertNotEqual(rc, 0); self.assertIn("panne simulee", out.getvalue()); self.assertIn("lisez le message", out.getvalue()); self.assertTrue(prompts and "Appuyez sur Entree" in prompts[0])

    def test_worker_exe_on_unconfigured_pc_starts_the_wizard(self):
        from distributed.exe import cli
        old_home = os.environ.get("OFSI_HOME"); os.environ["OFSI_HOME"] = str(self.tmp / "jamais_configure"); called = {}
        real = cli._mod
        class FakeTTY:
            def isatty(self): return True
        real_stdin = sys.stdin; sys.stdin = FakeTTY()
        cli._mod = lambda n: type("M", (), {"main": staticmethod(lambda a: called.setdefault("wizard", a) or 0)}) if n == "wizard" else real(n)
        old_cwd = os.getcwd(); os.chdir(self.tmp)
        try: rc = cli.main([], default_cmd="supervise")
        finally: cli._mod = real; sys.stdin = real_stdin; os.chdir(old_cwd); (os.environ.pop("OFSI_HOME") if old_home is None else os.environ.__setitem__("OFSI_HOME", old_home))
        self.assertIn("wizard", called, "OFSI-Worker sur un PC non configure doit ouvrir l'assistant au lieu d'echouer")


class RelaunchTests(TmpHome):
    def setUp(self):
        super().setUp()
        from distributed.exe import autostart
        self._au = (autostart.current, autostart.apply); self.au_applied = []
        autostart.current = lambda h: "login" if self.au_applied else "manual"; autostart.apply = lambda h, m, d=False, c=False: self.au_applied.append(m) or {"ok": True}
    def tearDown(self):
        from distributed.exe import autostart
        autostart.current, autostart.apply = self._au; super().tearDown()

    """Retour utilisateur : relancer OFSI-Setup sur un PC deja installe redemandait le code de connexion. Il doit seulement verifier et demarrer."""
    def _tty(self):
        class T:
            def isatty(self): return True
            def readline(self): raise AssertionError("aucune question ne doit etre posee")
        return T()

    def test_relaunch_on_installed_pc_asks_nothing_and_starts_worker(self):
        from distributed.exe import cli, supervisor
        self.home.ensure(); core.write_json_atomic(self.home.config, {"coordinator": "https://ofsi.exemple.fr", "name": "PC-salon"})
        core.write_json_atomic(self.home.data / "state.json", {"worker_id": "w_abc", "token": "wkr_x"})
        rt = self.home.root / "runtime" / "cpu"; rt.mkdir(parents=True); core.write_json_atomic(rt / "install.json", {"installed": "x", "smoke": {"ok": True}})
        started = []; real_status, real_start = supervisor.status, supervisor.start_background
        supervisor.status = lambda h: {"running": False, "paused": False, "state": "stopped"}; supervisor.start_background = lambda h: started.append(str(h.root)) or {"ok": True}
        old = os.environ.get("OFSI_HOME"); os.environ["OFSI_HOME"] = str(self.home.root); real_stdin = sys.stdin; sys.stdin = self._tty()
        import io, contextlib, builtins
        real_input = builtins.input; builtins.input = lambda p="": (_ for _ in ()).throw(AssertionError("question posee : " + p))
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out): rc = cli.main([], default_cmd="setup")
        finally:
            supervisor.status, supervisor.start_background = real_status, real_start; sys.stdin = real_stdin; builtins.input = real_input
            os.environ.pop("OFSI_HOME") if old is None else os.environ.__setitem__("OFSI_HOME", old)
        self.assertEqual(rc, 0); self.assertEqual(started, [str(self.home.root)]); txt = out.getvalue()
        self.assertIn("deja installe", txt); self.assertIn("PC-salon", txt); self.assertIn("enregistree (w_abc)", txt); self.assertNotIn("CODE DE CONNEXION", txt)
        self.assertEqual(self.au_applied, ["login"], "le demarrage automatique doit etre garanti a chaque lancement"); self.assertIn("Demarrage auto : active", txt); self.assertIn("FERMER cette fenetre", txt)

    def test_relaunch_with_interrupted_runtime_finishes_install_first(self):
        from distributed.exe import cli, supervisor, setupx
        self.home.ensure(); core.write_json_atomic(self.home.config, {"coordinator": "https://ofsi.exemple.fr", "name": "PC"}); core.write_json_atomic(self.home.data / "state.json", {"worker_id": "w1", "token": "t"})
        (self.home.root / "runtime" / "cu128" / ".venv").mkdir(parents=True)                 # installation interrompue pendant pip (cas reel)
        calls = []; rs, rb, ri = supervisor.status, supervisor.start_background, setupx.install_runtime
        supervisor.status = lambda h: {"running": False, "paused": False, "state": "stopped"}; supervisor.start_background = lambda h: calls.append("start") or {"ok": True}
        setupx.install_runtime = lambda h, *a, **k: calls.append("runtime" + ("+gpu-detache" if k.get("detach_gpu") else "")) or {"ok": True, "variant": "cu132"}
        old = os.environ.get("OFSI_HOME"); os.environ["OFSI_HOME"] = str(self.home.root); real_stdin = sys.stdin; sys.stdin = self._tty()
        import io, contextlib
        try:
            with contextlib.redirect_stdout(io.StringIO()): rc = cli.main([], default_cmd="setup")
        finally:
            supervisor.status, supervisor.start_background, setupx.install_runtime = rs, rb, ri; sys.stdin = real_stdin
            os.environ.pop("OFSI_HOME") if old is None else os.environ.__setitem__("OFSI_HOME", old)
        self.assertEqual(rc, 0); self.assertEqual(calls, ["runtime+gpu-detache", "start"], "runtime termine AVANT le worker ; etape GPU detachee (la fenetre peut etre fermee)")

    def test_first_launch_still_runs_the_wizard(self):
        from distributed.exe import cli
        called = {}; real = cli._mod
        cli._mod = lambda n: type("M", (), {"main": staticmethod(lambda a: called.setdefault("wizard", True) or 0)}) if n == "wizard" else real(n)
        old = os.environ.get("OFSI_HOME"); os.environ["OFSI_HOME"] = str(self.tmp / "neuf"); real_stdin = sys.stdin; sys.stdin = self._tty()
        try: cli.main([], default_cmd="setup")
        finally: cli._mod = real; sys.stdin = real_stdin; os.environ.pop("OFSI_HOME") if old is None else os.environ.__setitem__("OFSI_HOME", old)
        self.assertTrue(called.get("wizard"))


class VariantAvailabilityTests(unittest.TestCase):
    """Retour d'un vrai PC Windows : installation bloquee sur pip car la variante choisie (cu128) n'existe pas pour torch 2.15 (publie seulement cpu/cu132)."""
    INDEX = {"cu132": "torch-2.15.0%2Bcu132-cp315-cp315-win_amd64.whl torch-2.15.0%2Bcu132-cp312-cp312-win_amd64.whl",
             "cu130": "torch-2.11.0%2Bcu130-cp312-cp312-win_amd64.whl", "cu128": "torch-2.11.0%2Bcu128-cp314-cp314-win_amd64.whl", "cu126": ""}
    def setUp(self): runtime._IDX.clear()
    def avail(self, py):
        return lambda v: runtime.wheel_available(v, "2.15.0", py, "win_amd64", fetch=lambda url: self.INDEX.get(url.rstrip("/").split("/")[-2], ""))
    def gpu(self, drv, cc=8.9): return [{"name": "RTX", "driver_major": drv, "cc": cc}]

    def test_recent_driver_gets_the_only_published_cuda_variant(self):
        r = runtime.choose_variant(self.gpu(590), py_tag="cp315", torch_version="2.15.0", available=self.avail("cp315")); self.assertEqual(r["variant"], "cu132")

    def test_old_driver_falls_back_to_cpu_with_actionable_reason(self):
        r = runtime.choose_variant(self.gpu(572), py_tag="cp315", torch_version="2.15.0", available=self.avail("cp315"))
        self.assertEqual(r["variant"], "cpu"); self.assertIn("repli CPU", r["reason"])

    def test_never_picks_an_unpublished_variant(self):
        r = runtime.choose_variant(self.gpu(590), py_tag="cp313", torch_version="2.15.0", available=self.avail("cp313")); self.assertEqual(r["variant"], "cpu")
        self.assertIn("aucune variante CUDA publiee", r["reason"])

    def test_offline_keeps_driver_choice_and_says_so(self):
        r = runtime.choose_variant(self.gpu(590), py_tag="cp315", torch_version="2.15.0", available=lambda v: None)
        self.assertEqual(r["variant"], "cu132"); self.assertIn("non verifiee", r["reason"])

    def test_lock_torch_version_and_real_regex(self):
        self.assertEqual(runtime.locked_torch_version("numpy==2\ntorch==2.15.0+cpu\n"), "2.15.0")
        self.assertTrue(self.avail("cp315")("cu132")); self.assertFalse(self.avail("cp315")("cu128"))

    def test_pip_progress_is_streamed(self):
        lines = []
        runtime._run_stream([sys.executable, "-c", "print('Collecting torch');print('bruit');print('Downloading torch (2.5 GB)')"], log=lines.append, keep=("Collecting", "Downloading"))
        self.assertTrue(any("Collecting torch" in l for l in lines) and any("Downloading" in l for l in lines)); self.assertFalse(any(l.startswith("     ") and "bruit" in l for l in lines))
        with self.assertRaises(RuntimeError): runtime._run_stream([sys.executable, "-c", "import sys;print('ERROR: rien');sys.exit(1)"], log=lambda *a: None)


class FullSetupTests(TmpHome):
    """Full Setup GPU : bundle `bundle/` a cote de l'EXE detecte automatiquement ; son Python embarque est prioritaire sur celui du PC."""
    def test_sibling_bundle_detected_and_bundled_python_preferred(self):
        from distributed.exe import wizard
        pkg = self.tmp / "OFSI-Full-Setup-cu132"; (pkg / "bundle" / "python").mkdir(parents=True)
        (pkg / "bundle" / "bundle.json").write_text(json.dumps({"product": "ofsi-bundle", "variant": "cu132", "files": []}))
        old = sys.argv[0]
        try: sys.argv[0] = str(pkg / "OFSI-Setup.exe"); sb = wizard.sibling_bundle()
        finally: sys.argv[0] = old
        self.assertEqual((sb["variant"], sb["signed"]), ("cu132", False)); self.assertEqual(pathlib.Path(sb["path"]), pkg / "bundle")
        ins = runtime.Installer(self.home, "cu132", {}, str(pkg / "bundle"), log=lambda *a: None, lock="x==1\n")
        picked = []
        ins._standalone_python = lambda: "BUNDLED-PY"; real = runtime._pick_python; runtime._pick_python = lambda h, c: "SYSTEM-PY"
        real_run = runtime._run; runtime._run = lambda cmd, **k: picked.append(cmd[0]) or ""
        try: ins.step_venv()
        finally: runtime._pick_python = real; runtime._run = real_run
        self.assertEqual(picked, ["BUNDLED-PY"], "un Full Setup doit utiliser SON Python (les roues sont faites pour lui), pas celui du PC")


class GpuDetachTests(TmpHome):
    def test_gpu_stage_runs_in_a_detached_process_and_switches_worker(self):
        from distributed.exe import setupx
        self.home.ensure(); core.write_json_atomic(self.home.config, {"coordinator": "https://x.fr"})
        spawned = []; rs = setupx.start_gpu_upgrade; setupx.start_gpu_upgrade = lambda h, v: spawned.append(v) or {"ok": True, "pid": 4242}
        class FI:
            def __init__(s, home, var, cfg, bundle, log=None): s.var = var; s.p = type("P", (), {"root": home.root / "runtime" / var})()
            def install(s): return {"ok": True, "variant": s.var, "root": str(s.p.root)}
        real = (runtime.Installer, runtime.choose_variant); runtime.Installer = FI; runtime.choose_variant = lambda **k: {"variant": "cu132", "reason": "t"}
        ready = []
        try:
            import io, contextlib
            out = io.StringIO()
            with contextlib.redirect_stdout(out): r = setupx.install_runtime(self.home, on_ready=lambda x: ready.append(x["variant"]), detach_gpu=True)
        finally: runtime.Installer, runtime.choose_variant = real; setupx.start_gpu_upgrade = rs
        self.assertEqual((ready, spawned), (["cpu"], ["cu132"])); self.assertIn("FERMER cette fenetre", out.getvalue()); self.assertTrue(r["gpu_background"]["ok"])

    def test_detached_upgrade_switches_runtime_and_restarts_worker(self):
        from distributed.exe import setupx, supervisor
        self.home.ensure(); core.write_json_atomic(self.home.config, {"coordinator": "https://x.fr", "runtime_root": str(self.home.root / "runtime" / "cpu")})
        class FI:
            def __init__(s, home, var, cfg, bundle, log=None): s.var = var; s.p = type("P", (), {"root": home.root / "runtime" / var})()
            def install(s): return {"ok": True, "variant": s.var, "root": str(s.p.root)}
        ev = []; real = (runtime.Installer, supervisor.status, supervisor.request_stop, supervisor.start_background)
        runtime.Installer = FI; supervisor.status = lambda h: {"running": True}; supervisor.request_stop = lambda h, w=60: ev.append("stop") or {"ok": True}; supervisor.start_background = lambda h: ev.append("start") or {"ok": True}
        try:
            import io, contextlib
            with contextlib.redirect_stdout(io.StringIO()): r = setupx.gpu_upgrade(self.home, "cu132")
        finally: runtime.Installer, supervisor.status, supervisor.request_stop, supervisor.start_background = real
        self.assertTrue(r["ok"]); self.assertEqual(ev, ["stop", "start"]); self.assertTrue(core.read_json(self.home.config, {})["runtime_root"].endswith("cu132"))


class StagedRuntimeTests(TmpHome):
    """Retour utilisateur : installer d'abord le moteur + PyTorch CPU (rapide, PC operationnel), puis CUDA ; reutiliser ce qui existe deja sur le PC."""
    def _fake(self, results):
        calls = []
        class FI:
            def __init__(s, home, var, cfg, bundle, log=None): s.var = var; s.p = type("P", (), {"root": home.root / "runtime" / var})()
            def install(s): calls.append(s.var); return {**results[s.var], "variant": s.var, "root": str(s.p.root)}
        return FI, calls

    def _run(self, results, target="cu132"):
        from distributed.exe import setupx
        self.home.ensure(); core.write_json_atomic(self.home.config, {"coordinator": "https://x.fr"})
        FI, calls = self._fake(results); ev = []
        real = (runtime.Installer, runtime.choose_variant); runtime.Installer = FI; runtime.choose_variant = lambda **k: {"variant": target, "reason": "test"}
        try:
            import io, contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                r = setupx.install_runtime(self.home, on_ready=lambda r: ev.append(("ready", r["variant"])), on_upgrade=lambda r: ev.append(("upgrade", r["variant"])))
        finally: runtime.Installer, runtime.choose_variant = real
        return r, calls, ev, (core.read_json(self.home.config, {}) or {}).get("runtime_root", "")

    def test_cpu_first_then_gpu_then_switch(self):
        r, calls, ev, root = self._run({"cpu": {"ok": True}, "cu132": {"ok": True}})
        self.assertEqual(calls, ["cpu", "cu132"]); self.assertEqual(ev, [("ready", "cpu"), ("upgrade", "cu132")]); self.assertTrue(root.endswith("cu132"))

    def test_gpu_failure_keeps_working_cpu(self):
        r, calls, ev, root = self._run({"cpu": {"ok": True}, "cu132": {"ok": False, "smoke": {"checks": [{"name": "cuda_compute", "ok": False, "detail": "pilote trop ancien"}]}}})
        self.assertEqual(ev, [("ready", "cpu")]); self.assertTrue(root.endswith("cpu")); self.assertTrue(r["ok"]); self.assertIn("gpu_failed", r)

    def test_cpu_target_is_single_install(self):
        r, calls, ev, root = self._run({"cpu": {"ok": True}}, target="cpu"); self.assertEqual(calls, ["cpu"])

    def test_node_engine_deps_reused_from_existing_runtime(self):
        donor = self.home.root / "runtime" / "cpu"; exe = "node.exe" if os.name == "nt" else "bin/node"
        (donor / "node" / exe).parent.mkdir(parents=True, exist_ok=True); (donor / "node" / exe).write_text("x")
        (donor / "npm" / "bin").mkdir(parents=True); (donor / "npm" / "bin" / "npm-cli.js").write_text("x")
        eng = donor / "vendor" / "openfront-engine"; (eng / "node_modules" / "tsx").mkdir(parents=True); (eng / "package.json").write_text("{}")
        core.write_json_atomic(donor / "install.json", {"node": runtime.NODE_VERSION, "engine": runtime.ENGINE_COMMIT, "steps": {s: {"ok": True} for s in ("node", "engine", "npm")}})
        ins = runtime.Installer(self.home, "cu132", {}, None, log=lambda *a: None, lock="x==1\n")
        for s in ("node", "engine", "npm"): self.assertTrue(ins._reuse(s), s)
        self.assertTrue((ins.p.node / exe).exists()); self.assertTrue((ins.p.engine / "node_modules" / "tsx").is_dir())
        __import__("shutil").rmtree(ins.p.root)                                                   # seul donneur restant : la version epinglee DIFFERENTE ci-dessous
        other = runtime.Installer(self.home, "cu130", {}, None, log=lambda *a: None, lock="x==1\n")
        core.write_json_atomic(donor / "install.json", {"node": "0.0.1", "engine": runtime.ENGINE_COMMIT, "steps": {"node": {"ok": True}}})
        self.assertFalse(other._reuse("node"), "jamais de reutilisation d'une autre version epinglee")


class ReuseExistingTests(TmpHome):
    """Retour utilisateur : chercher PyTorch et le moteur deja installes sur le PC avant de telecharger."""
    def test_engine_reused_from_project_clone_only_at_pinned_commit(self):
        clone = self.tmp / "clone"; e = clone / "vendor" / "openfront-engine"; (e / "node_modules" / "tsx").mkdir(parents=True); (e / "package.json").write_text("{}")
        (e / ".git").mkdir(); (e / ".git" / "HEAD").write_text(runtime.ENGINE_COMMIT + "\n")
        old = os.environ.get("OFSI_REUSE_DIRS"); os.environ["OFSI_REUSE_DIRS"] = str(clone)
        try:
            ins = runtime.Installer(self.home, "cpu", {}, None, log=lambda *a: None, lock="torch==2.15.0+cpu\n")
            self.assertTrue(ins._reuse("engine")); self.assertTrue(ins._reuse("npm")); self.assertTrue((ins.p.engine / "node_modules" / "tsx").is_dir()); self.assertFalse((ins.p.engine / ".git").exists())
            (e / ".git" / "HEAD").write_text("0" * 40 + "\n"); __import__("shutil").rmtree(ins.p.root)
            ins2 = runtime.Installer(self.home, "cpu", {}, None, log=lambda *a: None, lock="torch==2.15.0+cpu\n")
            self.assertFalse(ins2._reuse("engine"), "un moteur a un autre commit n'est jamais reutilise")
        finally: os.environ.pop("OFSI_REUSE_DIRS") if old is None else os.environ.__setitem__("OFSI_REUSE_DIRS", old)

    def test_python_with_matching_torch_is_reused(self):
        from distributed.exe import setupx
        bindir = self.tmp / "fakepy"; bindir.mkdir()
        def fake(ver):
            p = bindir / f"py{ver.replace('.', '_').replace('+', '_')}"
            p.write_text(f"#!/bin/sh\ncase \"$2\" in *torch*) echo {ver};; *) echo '3.13.1 64 x86_64';; esac\n"); p.chmod(0o755); return str(p)
        good, other = fake("2.15.0+cu132"), fake("2.11.0+cu128")
        real = setupx.python_candidates; setupx.python_candidates = lambda *a: [{"path": other, "source": "path"}, {"path": good, "source": "path"}]
        try:
            ins = runtime.Installer(self.home, "cu132", {}, None, log=lambda *a: None, lock="torch==2.15.0+cpu\n")
            self.assertEqual(ins.python_with_torch(), (good, "2.15.0+cu132"))
            ins_cpu = runtime.Installer(self.home, "cpu", {}, None, log=lambda *a: None, lock="torch==2.15.0+cpu\n"); self.assertIsNone(ins_cpu.python_with_torch())
        finally: setupx.python_candidates = real
    if os.name == "nt": test_python_with_matching_torch_is_reused = unittest.skip("script shell factice")(test_python_with_matching_torch_is_reused)


class DownloadProbeTests(TmpHome):
    """Retour utilisateur : pip doit passer par la MEME route que la connexion au serveur, avec un diagnostic lisible dans le journal."""
    def test_reachable_and_unreachable_are_classified(self):
        from distributed.exe import connect
        c = FakeCoordinator(); env = {"NO_PROXY": "127.0.0.1"}
        try: ok = connect.probe_download(c.url + "/nimporte", env=env, allow_system=False)
        finally: c.close()
        self.assertTrue(ok["ok"]); self.assertEqual(ok["route"], "direct"); self.assertIn("http", ok["routes"][0])
        ko = connect.probe_download(f"http://127.0.0.1:{free_port()}/", env=env, allow_system=False, timeout=3)
        self.assertFalse(ko["ok"]); self.assertEqual(ko["routes"][0]["code"], "NET_TCP_REFUSED"); self.assertTrue(ko["diagnostic"]["action"])
        via = connect.probe_download("http://127.0.0.1:9/", proxy=f"http://127.0.0.1:{free_port()}", allow_system=False, timeout=3)
        self.assertEqual(via["routes"][0]["route"], "explicit"); self.assertEqual(via["routes"][0]["code"], "NET_PROXY_FAIL")


class AutostartRunKeyFallbackTests(unittest.TestCase):
    """PC d'entreprise : schtasks /Create -> « Acces refuse » (mesure le 2026-12-02) ; repli sur la cle Run de l'utilisateur, etat reel relu."""
    def test_schtasks_denied_falls_back_to_run_key(self):
        from unittest import mock
        import subprocess as sp, tempfile
        from distributed.exe import autostart as au, core as C
        calls = []; reg = {}
        def fake_run(cmd, **kw):
            calls.append(cmd)
            if cmd[:2] == ["schtasks", "/Create"]: return sp.CompletedProcess(cmd, 1, "", "Erreur : Acces refuse.")
            if cmd[:2] == ["schtasks", "/Query"]: return sp.CompletedProcess(cmd, 1, "", "introuvable")
            if cmd[:2] == ["reg", "add"]: reg["v"] = cmd[cmd.index("/d") + 1]; return sp.CompletedProcess(cmd, 0, "OK", "")
            if cmd[:2] == ["reg", "query"]: return sp.CompletedProcess(cmd, 0 if "v" in reg else 1, "", "")
            if cmd[:2] == ["reg", "delete"]: reg.pop("v", None); return sp.CompletedProcess(cmd, 0, "", "")
            return sp.CompletedProcess(cmd, 0, "", "")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(C, "IS_WINDOWS", True), mock.patch.object(au.subprocess, "run", fake_run):
            home = C.Home(d)
            self.assertEqual(au.current(home), "manual")
            r = au.apply(home, "login", False, True)
            self.assertTrue(r["ok"], r); self.assertEqual(r["results"][-1]["fallback"], "run_key")
            self.assertIn("start --autostart --home", reg["v"]); self.assertEqual(au.current(home), "login")
            self.assertTrue(au.apply(home, "manual")["ok"]); self.assertEqual(au.current(home), "manual")

    def test_autostart_start_never_pauses(self):
        from unittest import mock
        from distributed.exe import cli, core as C
        with mock.patch.object(cli, "_main", return_value=0), mock.patch.object(C, "pause_before_close") as pb, mock.patch.object(cli.sys, "argv", ["OFSI-Setup.exe", "start", "--autostart"]):
            cli.main(); pb.assert_not_called()
        with mock.patch.object(cli, "_main", return_value=0), mock.patch.object(C, "pause_before_close") as pb, mock.patch.object(cli.sys, "argv", ["OFSI-Setup.exe"]):
            cli.main(); pb.assert_called_once()


class RelaunchUpdatesWorkerTests(unittest.TestCase):
    def test_outdated_copy_detected_and_replaced(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            home = core.Home(d); new = pathlib.Path(d) / "dl" / "OFSI-Setup.exe"; new.parent.mkdir(); new.write_bytes(b"v2" * 100)
            binf = pathlib.Path(d) / "bin" / ("OFSI-Setup.exe" if core.IS_WINDOWS else "OFSI-Setup")
            with mock.patch.object(core, "FROZEN", True), mock.patch.object(core.sys, "executable", str(new)):
                self.assertTrue(core.installed_copy_outdated(home))                 # pas de copie installee
                core.install_self(home); self.assertFalse(core.installed_copy_outdated(home))
                new.write_bytes(b"v3" * 100); self.assertTrue(core.installed_copy_outdated(home))   # meme taille, contenu different
            self.assertFalse(core.installed_copy_outdated(home))                    # hors EXE compile : jamais


class InstallSelfLockedTests(unittest.TestCase):
    def test_running_exe_is_renamed_not_overwritten(self):
        """Windows : WinError 5 en ecrasant bin/OFSI-Setup.exe en cours d'execution (mesure le 2026-12-02) -> l'ancien est renomme."""
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            home = core.Home(d); new = pathlib.Path(d) / "dl" / "OFSI-Setup.exe"; new.parent.mkdir(); new.write_bytes(b"new")
            dst = pathlib.Path(d) / "bin" / ("OFSI-Setup.exe" if core.IS_WINDOWS else "OFSI-Setup"); dst.parent.mkdir(); dst.write_bytes(b"old")
            real = os.replace; n = {"c": 0}
            def locked(a, b):
                if str(a).endswith(".part") and n["c"] == 0: n["c"] += 1; raise PermissionError(5, "Acces refuse")
                return real(a, b)
            with mock.patch.object(core, "FROZEN", True), mock.patch.object(core.sys, "executable", str(new)), mock.patch.object(core.os, "replace", locked):
                core.install_self(home)
            self.assertEqual(dst.read_bytes(), b"new"); olds = list(dst.parent.glob(dst.name + ".old-*")); self.assertEqual(len(olds), 1)
            with mock.patch.object(core, "FROZEN", True), mock.patch.object(core.sys, "executable", str(new)):
                core.install_self(home)
            self.assertEqual(list(dst.parent.glob(dst.name + ".old-*")), [])        # nettoye au lancement suivant


class WorkerAutostartUnderExeTests(unittest.TestCase):
    """Worker lance par l'EXE : l'etat du demarrage auto vient de distributed.exe.autostart (affiche « non pris en charge » auparavant, 2026-12-02)."""
    def test_status_and_apply_delegate_to_exe(self):
        from unittest import mock
        from distributed.worker import autostart as WA
        from distributed.exe import autostart as EA
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "bin").mkdir(); (pathlib.Path(d) / "bin" / "OFSI-Setup.exe").write_bytes(b"x")
            self.assertIsNotNone(WA._exe_home(d))
            desc = lambda m: {"mode": m, "via": [], "detail": "", "problems": []}
            with mock.patch.object(EA, "describe", return_value=desc("login")): self.assertEqual(WA._exe_status(WA._exe_home(d))["mode"], "user")
            with mock.patch.object(EA, "describe", return_value=desc("manual")): self.assertEqual(WA._exe_status(WA._exe_home(d))["mode"], "none")
            with mock.patch.object(EA, "apply", return_value={"ok": True}) as ap, mock.patch.object(EA, "describe", return_value=desc("login")):
                self.assertEqual(WA.apply(d, "on")["mode"], "user"); self.assertEqual(ap.call_args[0][1], "login")
            (pathlib.Path(d) / "autostart.ps1").write_text("#"); self.assertIsNone(WA._exe_home(d))   # paquet historique : autostart.ps1 reste utilise


class AutostartDescribeTests(unittest.TestCase):
    """Etat reel du demarrage auto : tache desactivee, cle Run desactivee dans le Gestionnaire des taches, ancienne tache."""
    def _run(self, answers):
        import subprocess as sp
        def fake(cmd, **kw):
            for key, (rc, out) in answers.items():
                if key in " ".join(cmd): return sp.CompletedProcess(cmd, rc, out, "")
            return sp.CompletedProcess(cmd, 1, "", "introuvable")
        return fake

    def test_states(self):
        from unittest import mock
        from distributed.exe import autostart as au, core as C
        with tempfile.TemporaryDirectory() as d, mock.patch.object(C, "IS_WINDOWS", True):
            home = C.Home(d)
            cases = [({}, "manual", [], []),
                     ({"/TN OpenFrontSI-Supervisor": (0, "<Task><Principals><Principal><UserId>S-1-5-21-1</UserId></Principal></Principals><Settings><Enabled>true</Enabled><IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd></IdleSettings></Settings></Task>")}, "login", ["tache planifiee"], []),
                     ({"/TN OpenFrontSI-Supervisor": (0, "<Task><Triggers><LogonTrigger><Enabled>true</Enabled></LogonTrigger></Triggers><Settings><Enabled>false</Enabled></Settings></Task>")}, "manual", [], ["tache planifiee presente mais DESACTIVEE"]),
                     ({"/TN OpenFrontSI-Supervisor": (0, "<Task><Principals><Principal><UserId>S-1-5-18</UserId></Principal></Principals><Settings><Enabled>true</Enabled></Settings></Task>")}, "boot", ["tache planifiee"], []),
                     ({"query HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run ": (0, "OpenFrontSI REG_SZ x start --autostart")}, "login", ["cle Run (ouverture de session)"], []),
                     ({"query HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run ": (0, "OpenFrontSI REG_SZ x"), "StartupApproved": (0, "OpenFrontSI    REG_BINARY    030000000000")}, "manual", [], ["cle Run DESACTIVEE dans le Gestionnaire des taches (onglet Demarrage)"]),
                     ({"/TN OpenFrontSI-Worker": (0, "ok")}, "manual", ["ancienne tache OpenFrontSI-Worker"], [])]
            for answers, mode, via, problems in cases:
                with mock.patch.object(au.subprocess, "run", self._run(answers)):
                    r = au.describe(home)
                self.assertEqual((r["mode"], r["via"], r["problems"]), (mode, via, problems), answers)


class DoubleClickDetectionTests(unittest.TestCase):
    def test_piped_output_never_counts_as_double_click(self):
        """EXE onefile lance par un programme qui lit sa sortie (updater, auto-test) : jamais de « Appuyez sur Entree » qui casserait le JSON (CI 2026-12-04)."""
        from unittest import mock
        with mock.patch.object(core, "IS_WINDOWS", True), mock.patch.object(core, "FROZEN", True), \
             mock.patch.object(core.sys, "stdout", io.StringIO()), mock.patch.object(core.sys, "stdin", io.StringIO()):
            self.assertFalse(core.launched_by_double_click())


class LaunchDiagTests(unittest.TestCase):
    """Diagnostic du lancement : journal (qui, session, mecanisme), instantane, resume pour le tableau de bord, rendu console."""
    def test_record_snapshot_summary_render(self):
        from unittest import mock
        from distributed.exe import launchdiag as LD
        with tempfile.TemporaryDirectory() as d:
            home = core.Home(d); home.ensure()
            with mock.patch.dict(os.environ, {LD.HOW_ENV: "ouverture de session (cle Run du compte)"}): LD.record(home, role="superviseur")
            LD.record(home)
            h = LD.history(home)
            self.assertEqual(len(h), 2); self.assertEqual(h[0]["how"], "ouverture de session (cle Run du compte)"); self.assertTrue(h[1]["how"].startswith("direct"))
            self.assertIn("user", h[0]); self.assertIn("session", h[0]); self.assertEqual(h[0]["role"], "superviseur")
            snap = LD.snapshot(home); txt = LD.render(snap)
            self.assertIn("Diagnostic du lancement", txt); self.assertIn("Derniers lancements", txt); self.assertIn("cle Run du compte", txt)
            sm = LD.summary(home); self.assertNotIn("error", sm); self.assertEqual(sm["last_launch"]["how"][:6], "direct")
            for _ in range(LD.MAX_LINES + 20): LD.record(home)
            self.assertLessEqual(len((pathlib.Path(d) / "logs" / "launch.log").read_text().splitlines()), LD.MAX_LINES)

    def test_dashboard_keeps_only_sanitized_launch_info(self):
        from distributed.coordinator import ext_runtime as X
        c = X._clean_system({"launch_info": {"user": "eleve", "session": 2, "admin": False, "last_launch": {"t": "2026-12-04T08:00:00", "how": "tache planifiee", "user": "eleve", "session": 2},
                                              "per_user_install": True, "other_accounts": 3, "other_accounts_with_ofsi": 1, "machine_wide": [], "chemin": "C:\\\\Users\\\\x"}})
        li = c["launch_info"]; self.assertEqual(li["other_accounts"], 3); self.assertTrue(li["per_user_install"]); self.assertNotIn("chemin", li)
        self.assertEqual(X._clean_system({})["launch_info"], {})


class DiagLaunchCliTests(unittest.TestCase):
    def test_cli_diag_launch_prints_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "worker.json").write_text('{"coordinator": "https://x", "name": "PC"}')
            out = io.StringIO()
            from contextlib import redirect_stdout
            with redirect_stdout(out): rc = cli._main(["--home", d, "diag-launch"])
            self.assertEqual(rc, 0); self.assertIn("Diagnostic du lancement", out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out): rc = cli._main(["--home", d, "--json", "diag-launch"])
            self.assertEqual(rc, 0); self.assertIn("autostart_this_account", json.loads(out.getvalue()))


class InstalledExeLocationTests(unittest.TestCase):
    def test_programs_folder_for_default_home_else_bin(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            la = pathlib.Path(d) / "AppData" / "Local"; (la / "OFSI").mkdir(parents=True)
            with mock.patch.object(core, "IS_WINDOWS", True), mock.patch.dict(os.environ, {"LOCALAPPDATA": str(la)}):
                self.assertEqual(core.installed_exe(core.Home(la / "OFSI")), pathlib.Path(os.path.realpath(la)) / "Programs" / "OpenFrontSI" / "OFSI-Setup.exe")   # emplacement standard des applications
                self.assertEqual(core.installed_exe(core.Home(pathlib.Path(d) / "autre")), (pathlib.Path(d) / "autre").resolve() / "bin" / "OFSI-Setup.exe")
            # installation existante (ancien bin/) toujours utilisee si la nouvelle copie n'existe pas encore
            with mock.patch.object(core, "IS_WINDOWS", True), mock.patch.object(core, "FROZEN", True), mock.patch.dict(os.environ, {"LOCALAPPDATA": str(la)}):
                home = core.Home(la / "OFSI"); old = core.legacy_exe(home); old.parent.mkdir(parents=True); old.write_bytes(b"x")
                self.assertEqual(core.self_exe(home), str(old))
                new = core.installed_exe(home); new.parent.mkdir(parents=True); new.write_bytes(b"y")
                self.assertEqual(core.self_exe(home), str(new))


class AutoPythonTests(unittest.TestCase):
    """PC sans Python (mesure le 2026-12-07) : installation automatique par winget, sinon installateur python.org dont la signature est verifiee."""
    def test_winget_first_then_found(self):
        from unittest import mock
        import subprocess as sp
        with tempfile.TemporaryDirectory() as d:
            home = core.Home(d); ins = runtime.Installer(home, "cpu", {}, log=lambda *a: None)
            calls = []
            def fake_run(cmd, **kw): calls.append(cmd); return sp.CompletedProcess(cmd, 0, "Installe", "")
            picks = iter([None, "C:/Python313/python.exe"])
            with mock.patch.object(runtime.shutil, "which", lambda n: "winget.exe" if n == "winget" else None), mock.patch.object(runtime.subprocess, "run", fake_run), \
                 mock.patch.object(runtime, "_pick_python", lambda h, c: next(picks)):
                runtime._pick_python(home, {})                                            # premier appel : aucun Python
                self.assertEqual(ins._install_python_windows(), "C:/Python313/python.exe")
            self.assertIn("--scope", calls[0]); self.assertIn("user", calls[0]); self.assertIn("Python.Python.3.13", calls[0])

    def test_python_org_installer_refused_without_valid_signature(self):
        from unittest import mock
        import subprocess as sp
        with tempfile.TemporaryDirectory() as d:
            home = core.Home(d); ins = runtime.Installer(home, "cpu", {}, log=lambda *a: None)
            exe = pathlib.Path(d) / "python-3.13.13-amd64.exe"; exe.write_bytes(b"x")
            ran = []
            def fake_run(cmd, **kw):
                ran.append(cmd)
                if cmd[0] == "powershell.exe": return sp.CompletedProcess(cmd, 0, "NotSigned|", "")
                return sp.CompletedProcess(cmd, 0, "", "")
            with mock.patch.object(runtime.shutil, "which", lambda n: None), mock.patch.object(runtime.subprocess, "run", fake_run), \
                 mock.patch.object(ins, "_dl", lambda url, dest, **k: {"path": str(exe)}):
                self.assertIsNone(ins._install_python_windows())
            self.assertFalse(any(str(c[0]).endswith(".exe") and "python-3" in str(c[0]) for c in ran))   # installateur jamais lance
            self.assertFalse(exe.exists())


class ReuseOtherEnvsTests(TmpHome):
    """Python, PyTorch and Node that other tools already installed on the PC (conda, pyenv, uv, venv, nvm/fnm/Volta, the PC's own Node)."""

    def _py(self, d, out="3.13.1 64 x86_64"):
        b = d / ("Scripts" if os.name == "nt" else "bin"); b.mkdir(parents=True, exist_ok=True)
        p = b / ("python.exe" if os.name == "nt" else "python3")
        p.write_text(f"#!/bin/sh\necho '{out}'\n"); p.chmod(0o755); return p

    def test_other_envs_finds_conda_pyenv_uv_and_project_venvs(self):
        from distributed.exe import setupx
        hm = self.tmp / "home"
        conda_env = hm / "miniconda3" / "envs" / "ml"; self._py(conda_env)
        pyenv = hm / ".pyenv" / "versions" / "3.13.1"; self._py(pyenv)
        uv = hm / ".local" / "share" / "uv" / "python" / "cpython-3.13"; self._py(uv)
        proj = hm / "projects" / "monprojet" / ".venv"; self._py(proj)
        found = setupx.other_envs(home=hm, environ={})
        srcs = {s for _, s in found}; paths = {str(p) for p, _ in found}
        self.assertTrue({"conda", "pyenv", "uv", "venv"} <= srcs, srcs)
        self.assertTrue(any(str(conda_env) in p for p in paths) and any(str(proj) in p for p in paths))
        self.assertEqual(setupx.other_envs(home=self.tmp / "vide", environ={}), [])

    def test_torch_dist_versions_reads_folder_names_without_import(self):
        env = self.tmp / "env"; py = self._py(env)
        self.assertIsNone(runtime.torch_dist_versions(py), "pas de site-packages : seul un import peut dire")
        sp = env / ("Lib/site-packages" if os.name == "nt" else "lib/python3.13/site-packages"); sp.mkdir(parents=True)
        self.assertEqual(runtime.torch_dist_versions(py), [])
        (sp / "torch-2.15.0+cu132.dist-info").mkdir()
        self.assertEqual(runtime.torch_dist_versions(py), ["2.15.0+cu132"])

    def test_env_with_other_torch_is_skipped_without_running_it(self):
        from distributed.exe import setupx
        env = self.tmp / "conda_old"; py = self._py(env)
        sp = env / ("Lib/site-packages" if os.name == "nt" else "lib/python3.13/site-packages"); sp.mkdir(parents=True)
        (sp / "torch-2.11.0+cu128.dist-info").mkdir()
        marker = self.tmp / "ran"
        py.write_text(f"#!/bin/sh\ntouch {marker}\necho '3.13.1 64 x86_64'\n"); py.chmod(0o755)
        real = setupx.python_candidates; setupx.python_candidates = lambda *a: [{"path": str(py), "source": "conda"}]
        try:
            ins = runtime.Installer(self.home, "cu132", {}, None, log=lambda *a: None, lock="torch==2.15.0+cpu\n")
            self.assertIsNone(ins.python_with_torch())
            self.assertFalse(marker.exists(), "un torch d'une autre version ne fait lancer aucun Python")
        finally: setupx.python_candidates = real
    if os.name == "nt": test_env_with_other_torch_is_skipped_without_running_it = unittest.skip("script shell factice")(test_env_with_other_torch_is_skipped_without_running_it)

    def _node(self, d, version):
        b = d / "bin"; b.mkdir(parents=True, exist_ok=True); n = b / "node"
        n.write_text(f"#!/bin/sh\necho v{version}\n"); n.chmod(0o755); return n

    def test_system_nodes_only_at_the_pinned_version(self):
        hm = self.tmp / "home"
        good = hm / ".nvm" / "versions" / "node" / f"v{runtime.NODE_VERSION}"; self._node(good, runtime.NODE_VERSION)
        bad = hm / ".nvm" / "versions" / "node" / "v22.1.0"; self._node(bad, "22.1.0")
        lying = hm / ".volta" / "tools" / "image" / "node" / runtime.NODE_VERSION; self._node(lying, "22.1.0")
        found = runtime.system_nodes(environ={}, home=hm)
        self.assertEqual([d["node"] for d in found], [good], "seule la version epinglee, verifiee par node -v")
    if os.name == "nt": test_system_nodes_only_at_the_pinned_version = unittest.skip("script shell factice")(test_system_nodes_only_at_the_pinned_version)

    def test_reused_node_gets_the_pinned_npm(self):
        hm = self.tmp / "home"
        nd = hm / ".nvm" / "versions" / "node" / f"v{runtime.NODE_VERSION}"; self._node(nd, runtime.NODE_VERSION)
        old = nd / "lib" / "node_modules" / "npm"; (old / "bin").mkdir(parents=True); (old / "bin" / "npm-cli.js").write_text("")
        (old / "package.json").write_text(json.dumps({"version": "11.0.0"}))
        tgz = self.tmp / f"npm-{runtime.NPM_VERSION}.tgz"
        with tarfile.open(tgz, "w:gz") as t:
            for name, data in (("package/bin/npm-cli.js", b""), ("package/package.json", json.dumps({"version": runtime.NPM_VERSION}).encode())):
                info = tarfile.TarInfo(name); info.size = len(data); t.addfile(info, io.BytesIO(data))
        real_nodes, real_tgz = runtime.system_nodes, runtime.npm_tarball
        runtime.system_nodes = lambda *a, **k: real_nodes(environ={}, home=hm)
        runtime.npm_tarball = lambda *a, **k: tgz
        try:
            ins = runtime.Installer(self.home, "cpu", {}, None, log=lambda *a: None, lock="torch==2.15.0+cpu\n")
            self.assertTrue(ins._reuse("node"))
            self.assertTrue(ins.p.node_bin.exists())
            self.assertEqual(runtime.npm_version(ins.p.npm_dir), runtime.NPM_VERSION, "npm 11 de ce Node remplace par le npm epingle")
        finally: runtime.system_nodes, runtime.npm_tarball = real_nodes, real_tgz
    if os.name == "nt": test_reused_node_gets_the_pinned_npm = unittest.skip("script shell factice")(test_reused_node_gets_the_pinned_npm)
