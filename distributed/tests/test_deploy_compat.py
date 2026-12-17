"""Compatibilite de deploiement (agents et coordinateur d'ages differents), avec du VRAI code ancien extrait de l'historique git :

- AGENT 3.1 (code de f572ee1, l'agent de la flotte en production) contre le NOUVEAU coordinateur : heartbeat, claim et resultat d'une tache
  historique, console a distance livree par le heartbeat (l'agent 3.1 ignore /wait), puis mise a jour automatique 3.1 -> 3.4 depuis une version
  signee approuvee ; apres redemarrage, l'agent 3.4 ouvre le canal instantane. Debit de parties : 0 pour l'agent 3.1 (aucun compte), jamais d'erreur.
- AGENT 3.4 (code courant) contre l'ANCIEN coordinateur (code de ea67dc9, sans /api/v1/worker/wait ni rcmd/progress : 404) : repli silencieux,
  tache executee, console livree par le heartbeat.
- AGENT 3.3 (code de 0999ff8, en production) contre le NOUVEAU coordinateur : eval_big (script synthetique) executee, debit 0 (aucun compte), statut
  et /api/v1/public/live intacts.
- AGENT 3.4 contre le coordinateur 0999ff8 (en production) : `games` du heartbeat ignore, POST /api/v1/worker/games -> 404 -> repli silencieux
  sur le heartbeat ; `instance` ignore ; la tache se termine, aucune trace d'erreur.

Chaque cote tourne dans son propre processus (aucun melange de deux paquets `distributed` dans un meme interpreteur). Si l'historique git n'est pas
disponible (archive sans .git, clone superficiel), les tests sont ignores. Limites : Linux, sans GPU ni Windows reels, sans Traefik."""
import json, os, pathlib, shutil, socket, subprocess, sys, tarfile, io, time, unittest
from distributed.tests.harness import Cluster, make_code_repo, git, ROOT, ADMIN, rmtree_force
from distributed.common.protocol import Client
from distributed.common import bundle as B, ed25519
from distributed.worker import agent_update as AU

OLD_AGENT_COMMIT = "f572ee1"          # agent 3.1 (production : MSI Windows et cloud Linux)
OLD_COORD_COMMIT = "ea67dc9"          # coordinateur en production (plan/worker-manager-v2) avant cette integration
PROD_COMMIT = "0999ff8"               # coordinateur ET agent 3.3 en production au 2026-12-17 (base de feat/live-gph)


def extract(commit, dst, paths=("distributed",)):
    """Extrait `paths` du commit dans dst (git archive). None si le commit est introuvable."""
    try:
        data = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", commit, *paths], capture_output=True, check=True, timeout=120).stdout
    except (OSError, subprocess.SubprocessError): return None
    dst = pathlib.Path(dst); dst.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf: tf.extractall(dst, filter="data") if hasattr(tarfile, "data_filter") else tf.extractall(dst)
    return dst


def popen(cmd, cwd, logf, env=None):
    env = {**os.environ, **(env or {})}; env.pop("PYTHONPATH", None)
    kw = {"start_new_session": True} if os.name != "nt" else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return subprocess.Popen(cmd, cwd=cwd, stdout=open(logf, "a"), stderr=subprocess.STDOUT, env=env, **kw)


def stop(p):
    if p and p.poll() is None:
        p.terminate()
        try: p.wait(timeout=20)
        except subprocess.TimeoutExpired: p.kill(); p.wait(timeout=10)


def wait(cond, timeout, what="", logs=lambda: ""):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = cond()
        if r: return r
        time.sleep(0.5)
    raise AssertionError(f"delai depasse ({timeout}s) : {what() if callable(what) else what}\n{logs()}")


def tail(p, n=40):
    try: return f"--- {p}\n" + "\n".join(pathlib.Path(p).read_text(errors="replace").splitlines()[-n:])
    except OSError: return ""


class OldAgentOnNewCoordinator(unittest.TestCase):
    """Agent 3.1 (vrai code) -> coordinateur de cette integration."""

    @classmethod
    def setUpClass(cls):
        cls.c = Cluster()
        cls.agent_dir = extract(OLD_AGENT_COMMIT, cls.c.tmp / "agent31", ("distributed/__init__.py", "distributed/allowed_scripts.json", "distributed/common", "distributed/worker"))
        if cls.agent_dir is None or AU.agent_version(cls.agent_dir) != "3.1":
            cls.c.close(); raise unittest.SkipTest(f"agent 3.1 ({OLD_AGENT_COMMIT}) introuvable dans l'historique git")
        cls.c.admin.post("/api/v1/x/agent/settings", {"auto": False})                    # d'abord : l'agent 3.1 tel quel (pas encore de mise a jour)
        cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v = cls.c.release(cls.repo)   # version signee approuvee : agent 3.3 (code courant)
        tok = cls.c.admin.post("/api/v1/enroll-tokens", {"label": "old", "uses": 1})["enroll_token"]
        cls.cfg = {"coordinator": cls.c.url, "enroll_token": tok, "name": "OLD31", "work_dir": "worker-data", "runtime_root": "", "public_key": cls.c.pk,
                   "heartbeat_s": 1, "poll_s": 1, "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "allow_remote_commands": True, "limits": {"min_free_ram_gb": 0.2}}
        (cls.agent_dir / "worker.json").write_text(json.dumps(cls.cfg)); cls.proc = None; cls.spawn()

    @classmethod
    def spawn(cls):
        cls.proc = popen([sys.executable, "-u", "-B", "-m", "distributed.worker.worker", "--config", "worker.json"], cls.agent_dir, cls.agent_dir / "worker.out",
                         {"OFSI_SELF_UPDATE_DELAY": "4"})

    @classmethod
    def tearDownClass(cls):
        stop(cls.proc); cls.c.close()

    def logs(self): return tail(self.agent_dir / "worker.out") + "\n" + tail(self.agent_dir / "worker-data" / "worker.log")
    def me(self): return next((w for w in self.c.admin.get("/api/v1/workers") if w["name"] == "OLD31"), None)

    def test_old_agent_full_cycle_then_update(self):
        c = self.c
        w = wait(lambda: (lambda w: w if w and w["online"] and w["agent"] == "3.1" else None)(self.me()), 90, "agent 3.1 en ligne", self.logs)
        wid = w["id"]
        # 1) claim + heartbeat + resultat d'une tache historique (sans device_mode)
        c.submit({"experiment": {"id": "e_old"}, "tasks": [{"id": "old_syn", "name": "old_syn", "kind": "synthetic", "params": {"steps": 6, "step_s": 0.2, "ckpt_every": 2},
                                                           "est_cost": 2, "unit": "seconds", "placement": {"workers": [wid]}}]})
        wait(lambda: c.task("old_syn")["status"] == "succeeded", 120, lambda: c.task("old_syn"), self.logs)
        t = c.task("old_syn"); self.assertEqual(t["device_mode"], ""); self.assertNotIn("device", t["resolved"])
        me = next(x for x in c.admin.get("/api/v1/status")["workers"] if x["name"] == "OLD31")
        self.assertEqual((me["gph"], me["today"], me["running"]), (0.0, 0, 0), "agent 3.1 : aucun compte, debit 0 (jamais d'erreur)")
        # 2) une tache device_mode ne lui est JAMAIS attribuee (elle reste prete, motif explicite)
        c.submit({"experiment": {"id": "e_old"}, "tasks": [{"id": "dm_cpu", "name": "dm_cpu", "kind": "synthetic", "device_mode": "cpu", "params": {"steps": 2},
                                                           "est_cost": 1, "unit": "seconds", "placement": {"workers": [wid]}}]})
        time.sleep(4); self.assertEqual(c.task("dm_cpu")["status"], "ready")
        # 3) console a distance : livree par le heartbeat (l'agent 3.1 n'ouvre pas /wait), resultat remonte
        cid = c.admin.post(f"/api/v1/x/rcmd/{wid}", {"kind": "python", "code": "print(6*7)", "timeout": 60})["history"][0]["id"]
        done = wait(lambda: next((h for h in c.admin.get(f"/api/v1/x/rcmd/{wid}")["history"] if h["id"] == cid and h["status"] not in ("pending", "sent", "running")), None),
                    90, lambda: c.admin.get(f"/api/v1/x/rcmd/{wid}")["history"][0], self.logs)
        self.assertEqual(done["status"], "done", done); self.assertIn("42", done["output"])
        self.assertNotIn("/api/v1/worker/wait", (self.agent_dir / "worker-data" / "worker.log").read_text(errors="replace") if (self.agent_dir / "worker-data" / "worker.log").exists() else "")
        # 4) mise a jour automatique 3.1 -> 3.3 (commande agent_update, machine sans tache) ; le lanceur relance ; le canal instantane s'ouvre
        c.admin.post("/api/v1/x/agent/settings", {"auto": True})
        wait(lambda: self.proc.poll() is not None, 120, "l'agent 3.1 devait s'arreter pour charger le nouvel agent", self.logs)
        self.assertEqual(self.proc.returncode, 75, self.logs()); self.assertEqual(AU.agent_version(self.agent_dir), "3.4")
        self.spawn()
        wait(lambda: (self.me() or {}).get("agent") == "3.4", 90, "le nouvel agent 3.4 se presente", self.logs)
        wait(lambda: any(e["type"] == "agent_updated" and e["data"].get("status") == "committed" for e in c.events()), 60, "mise a jour confirmee", self.logs)
        wait(lambda: "canal de controle instantane actif" in tail(self.agent_dir / "worker-data" / "worker.log", 400), 60, "canal instantane ouvert", self.logs)
        wait(lambda: c.task("dm_cpu")["status"] == "succeeded", 120, lambda: c.task("dm_cpu"), self.logs)       # la tache device_mode passe maintenant
        self.assertEqual(c.task("dm_cpu")["device_used"].split(" ")[0], "cpu")
        cid = c.admin.post(f"/api/v1/x/rcmd/{wid}", {"kind": "python", "code": "print('apres')", "timeout": 60})["history"][0]["id"]
        done = wait(lambda: next((h for h in c.admin.get(f"/api/v1/x/rcmd/{wid}")["history"] if h["id"] == cid and h["status"] == "done"), None), 60, "console apres mise a jour", self.logs)
        self.assertIn("apres", done["output"])


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class NewAgentOnOldCoordinator(unittest.TestCase):
    """Agent 3.4 (code courant) -> coordinateur ea67dc9 (vrai code, processus separe) : /wait et rcmd/progress repondent 404."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_compat_"))
        cls.old = extract(OLD_COORD_COMMIT, cls.tmp / "oldcoord")
        if cls.old is None or not (cls.old / "distributed/coordinator/server.py").is_file() or (cls.old / "distributed/coordinator/doorbell.py").exists():
            shutil.rmtree(cls.tmp, ignore_errors=True); raise unittest.SkipTest(f"coordinateur {OLD_COORD_COMMIT} introuvable dans l'historique git")
        cls.sk, cls.pk = ed25519.generate(); cls.port = free_port(); cls.url = f"http://127.0.0.1:{cls.port}"
        cls.coord = popen([sys.executable, "-u", "-B", "-m", "distributed.coordinator.server", "--data", str(cls.tmp / "cdata"), "--port", str(cls.port)], cls.old,
                          cls.tmp / "coord.out", {"OFSI_ADMIN_TOKEN": ADMIN, "OFSI_SIGNING_PUBKEY": cls.pk, "OFSI_MIN_FREE_DISK_GB": os.environ.get("OFSI_MIN_FREE_DISK_GB", "0.5")})
        cls.admin = Client(cls.url, ADMIN, proxy="none")
        def up():
            try: return cls.admin.get("/api/v1/status") is not None
            except Exception: return False
        wait(up, 60, "ancien coordinateur demarre", lambda: tail(cls.tmp / "coord.out"))
        repo = make_code_repo(cls.tmp / "repo"); bp, man = B.build(repo, "HEAD", cls.tmp / "bundles"); man = B.sign_manifest(man, cls.sk)
        cls.admin.post("/api/v1/versions", {"manifest": man}); cls.admin._req("PUT", f"/api/v1/versions/{man['version']}/bundle?status=approved&auto_approve=1", raw=bp.read_bytes())
        tok = cls.admin.post("/api/v1/enroll-tokens", {"label": "new", "uses": 1})["enroll_token"]
        cls.wd = cls.tmp / "w_new"; cls.wd.mkdir()
        cfg = {"coordinator": cls.url, "enroll_token": tok, "name": "NEW33", "work_dir": str(cls.wd / "data"), "runtime_root": "", "public_key": cls.pk, "heartbeat_s": 1,
               "poll_s": 1, "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "allow_remote_commands": True, "logs": True, "limits": {"min_free_ram_gb": 0.2}}
        (cls.wd / "worker.json").write_text(json.dumps(cfg))
        cls.worker = popen([sys.executable, "-u", "-m", "distributed.worker.worker", "--config", str(cls.wd / "worker.json")], ROOT, cls.wd / "worker.out")

    @classmethod
    def tearDownClass(cls):
        stop(cls.worker); stop(cls.coord); rmtree_force(cls.tmp)

    def logs(self): return tail(self.wd / "worker.out") + "\n" + tail(self.tmp / "coord.out", 15)

    def test_new_agent_falls_back_silently(self):
        a = self.admin
        w = wait(lambda: next((w for w in a.get("/api/v1/workers") if w["name"] == "NEW33" and w["online"]), None), 90, "agent 3.4 en ligne", self.logs)
        self.assertEqual(w["agent"], "3.4")
        wait(lambda: "canal de controle instantane absent du coordinateur" in tail(self.wd / "worker.out", 400), 60, "repli sur le heartbeat (404)", self.logs)
        a.post("/api/v1/experiments", {"experiment": {"id": "e_new"}, "tasks": [{"id": "n_syn", "name": "n_syn", "kind": "synthetic", "params": {"steps": 6, "step_s": 0.2},
                                                                                "est_cost": 2, "unit": "seconds"}]})
        wait(lambda: a.get("/api/v1/tasks/n_syn")["status"] == "succeeded", 120, lambda: a.get("/api/v1/tasks/n_syn"), self.logs)
        cid = a.post(f"/api/v1/x/rcmd/{w['id']}", {"kind": "python", "code": "import time\nprint('debut', flush=True)\ntime.sleep(3)\nprint(6*7)", "timeout": 60})["history"][0]["id"]
        done = wait(lambda: next((h for h in a.get(f"/api/v1/x/rcmd/{w['id']}")["history"] if h["id"] == cid and h["status"] == "done"), None), 90,
                    lambda: a.get(f"/api/v1/x/rcmd/{w['id']}")["history"][0], self.logs)
        self.assertIn("42", done["output"])                                       # sortie partielle refusee (404) sans bruit, resultat final livre
        out = tail(self.wd / "worker.out", 2000)
        self.assertNotIn("Traceback", out, out); self.assertIsNone(self.worker.poll(), "le worker doit rester en marche")


if __name__ == "__main__":
    unittest.main()


SYNTH_EVAL_BIG = """import sys, time
n = int(sys.argv[sys.argv.index('--games') + 1])
print(f'deja 0 ; a jouer {n}', flush=True)
for k in range(1, n + 1):
    time.sleep(1); print(f'[{k}/{n}] Synth 20 timeout', flush=True)
"""


def fake_runtime(d):
    from distributed.tests.test_engine_links import fake_engine
    e = fake_engine(d); (e / "src").mkdir(exist_ok=True); return str(d)


class Agent33OnNewCoordinator(unittest.TestCase):
    """Agent 3.3 (vrai code de 0999ff8, en production) -> nouveau coordinateur : eval_big executee, aucun compte (debit 0), rien ne casse."""
    @classmethod
    def setUpClass(cls):
        os.environ["OFSI_PUBLIC_LIVE"] = "1"
        cls.c = Cluster()
        cls.agent_dir = extract(PROD_COMMIT, cls.c.tmp / "agent33", ("distributed/__init__.py", "distributed/allowed_scripts.json", "distributed/common", "distributed/worker"))
        if cls.agent_dir is None or AU.agent_version(cls.agent_dir) != "3.3":
            cls.c.close(); raise unittest.SkipTest(f"agent 3.3 ({PROD_COMMIT}) introuvable dans l'historique git")
        cls.c.admin.post("/api/v1/x/agent/settings", {"auto": False})
        repo = make_code_repo(cls.c.tmp / "repo"); (repo / "ofsi/rl2/eval_big.py").write_text(SYNTH_EVAL_BIG); git(repo, "commit", "-qam", "synth"); cls.c.release(repo)
        tok = cls.c.admin.post("/api/v1/enroll-tokens", {"label": "a33", "uses": 1})["enroll_token"]
        cfg = {"coordinator": cls.c.url, "enroll_token": tok, "name": "A33", "work_dir": "worker-data", "runtime_root": fake_runtime(cls.c.tmp / "rt"), "public_key": cls.c.pk,
               "heartbeat_s": 1, "poll_s": 1, "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "limits": {"min_free_ram_gb": 0.2}}
        (cls.agent_dir / "worker.json").write_text(json.dumps(cfg))
        cls.proc = popen([sys.executable, "-u", "-B", "-m", "distributed.worker.worker", "--config", "worker.json"], cls.agent_dir, cls.agent_dir / "worker.out")

    @classmethod
    def tearDownClass(cls):
        stop(cls.proc); os.environ.pop("OFSI_PUBLIC_LIVE", None); cls.c.close()

    def logs(self): return tail(self.agent_dir / "worker.out")

    def test_eval_big_runs_and_counts_zero(self):
        c = self.c
        wait(lambda: any(w["name"] == "A33" and w["online"] and w["agent"] == "3.3" for w in c.admin.get("/api/v1/workers")), 90, "agent 3.3 en ligne", self.logs)
        c.submit({"experiment": {"id": "e33"}, "tasks": [{"id": "eb33", "name": "eb33", "kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--games", "3"]}, "est_cost": 5}]})
        wait(lambda: c.task("eb33")["status"] == "succeeded", 150, lambda: c.task("eb33"), self.logs)
        self.assertEqual(c.task("eb33")["device_mode"], "cpu")
        res = [r["result"] for r in c.admin.get("/api/v1/x/sessions?task=eb33")["leases"] if r["result"]]
        self.assertEqual(res[0]["session"], "session inconnue", "agent ancien : accepte, marque « session inconnue »")
        me = next(x for x in c.admin.get("/api/v1/status")["workers"] if x["name"] == "A33"); self.assertEqual((me["gph"], me["today"]), (0.0, 0))
        import urllib.request
        with urllib.request.urlopen(c.url + "/api/v1/public/live", timeout=10) as r: p = json.loads(r.read())
        from distributed.coordinator import ext_gph
        self.assertEqual(ext_gph.whitelist_violations(p), []); self.assertEqual(p["machines"][0]["name"], "A33")
        self.assertNotIn("Traceback", tail(self.agent_dir / "worker.out", 2000)); self.assertIsNone(self.proc.poll())


class NewAgentOnProdCoordinator(unittest.TestCase):
    """Agent 3.4 (code courant) -> coordinateur 0999ff8 (vrai code, processus separe) : champs `games` / `instance` ignores, /games -> 404 -> repli."""
    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_compat_prod_"))
        cls.old = extract(PROD_COMMIT, cls.tmp / "prodcoord")
        if cls.old is None or not (cls.old / "distributed/coordinator/doorbell.py").exists() or (cls.old / "distributed/coordinator/ext_gph.py").exists():
            shutil.rmtree(cls.tmp, ignore_errors=True); raise unittest.SkipTest(f"coordinateur {PROD_COMMIT} introuvable dans l'historique git")
        cls.sk, cls.pk = ed25519.generate(); cls.port = free_port(); cls.url = f"http://127.0.0.1:{cls.port}"
        cls.coord = popen([sys.executable, "-u", "-B", "-m", "distributed.coordinator.server", "--data", str(cls.tmp / "cdata"), "--port", str(cls.port)], cls.old,
                          cls.tmp / "coord.out", {"OFSI_ADMIN_TOKEN": ADMIN, "OFSI_SIGNING_PUBKEY": cls.pk, "OFSI_MIN_FREE_DISK_GB": os.environ.get("OFSI_MIN_FREE_DISK_GB", "0.5")})
        cls.admin = Client(cls.url, ADMIN, proxy="none")
        def up():
            try: return cls.admin.get("/api/v1/status") is not None
            except Exception: return False
        wait(up, 60, "coordinateur 0999ff8 demarre", lambda: tail(cls.tmp / "coord.out"))
        repo = make_code_repo(cls.tmp / "repo"); (repo / "ofsi/rl2/eval_big.py").write_text(SYNTH_EVAL_BIG); git(repo, "commit", "-qam", "synth")
        bp, man = B.build(repo, "HEAD", cls.tmp / "bundles"); man = B.sign_manifest(man, cls.sk)
        cls.admin.post("/api/v1/versions", {"manifest": man}); cls.admin._req("PUT", f"/api/v1/versions/{man['version']}/bundle?status=approved&auto_approve=1", raw=bp.read_bytes())
        tok = cls.admin.post("/api/v1/enroll-tokens", {"label": "n34", "uses": 1})["enroll_token"]
        cls.wd = cls.tmp / "w_new"; cls.wd.mkdir()
        cfg = {"coordinator": cls.url, "enroll_token": tok, "name": "NEW34", "work_dir": str(cls.wd / "data"), "runtime_root": fake_runtime(cls.tmp / "rt"), "public_key": cls.pk,
               "heartbeat_s": 1, "poll_s": 1, "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "logs": True, "limits": {"min_free_ram_gb": 0.2}}
        (cls.wd / "worker.json").write_text(json.dumps(cfg))
        cls.worker = popen([sys.executable, "-u", "-m", "distributed.worker.worker", "--config", str(cls.wd / "worker.json")], ROOT, cls.wd / "worker.out")

    @classmethod
    def tearDownClass(cls):
        stop(cls.worker); stop(cls.coord); rmtree_force(cls.tmp)

    def logs(self): return tail(self.wd / "worker.out") + "\n" + tail(self.tmp / "coord.out", 15)

    def test_games_fields_ignored_and_fallback(self):
        a = self.admin
        w = wait(lambda: next((w for w in a.get("/api/v1/workers") if w["name"] == "NEW34" and w["online"]), None), 90, "agent 3.4 en ligne", self.logs)
        self.assertEqual(w["agent"], "3.4")
        a.post("/api/v1/experiments", {"experiment": {"id": "e34"}, "tasks": [{"id": "eb34", "name": "eb34", "kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--games", "4"]}, "est_cost": 5}]})
        wait(lambda: a.get("/api/v1/tasks/eb34")["status"] == "succeeded", 150, lambda: a.get("/api/v1/tasks/eb34"), self.logs)
        self.assertEqual(a.get("/api/v1/tasks/eb34")["device_mode"], "", "coordinateur 0999ff8 : pas de cpu par defaut (comportement d'origine)")
        st = a.get("/api/v1/status"); self.assertNotIn("games", st); self.assertNotIn("gph", next(x for x in st["workers"] if x["name"] == "NEW34"))
        out = tail(self.wd / "worker.out", 3000)
        self.assertNotIn("Traceback", out, out); self.assertIsNone(self.worker.poll(), "le worker doit rester en marche")
