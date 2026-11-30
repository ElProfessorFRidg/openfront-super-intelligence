"""Banc d'essai : un coordinateur reel (HTTP, SQLite, thread de balayage) + N workers = N PROCESSUS separes (meme code que sur un vrai PC).
Tout se passe dans un dossier temporaire ; rien n'est ecrit dans runs/ du projet. Les « machines » sont simulees sur UNE seule machine."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, threading, time, signal
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from distributed.common.protocol import Client
from distributed.common import bundle as B, ed25519
from distributed.coordinator import planner as P
from distributed.coordinator.server import App, make_server

ADMIN = "test-admin-token-0123456789abcdef"
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.5")      # marge disque reduite pour les machines de CI
CODE_EXCLUDE = {".git", "runs", "data", "benchmarks", "reports", "vendor", "tools", ".venv", ".venv-gpu", "node_modules", "__pycache__", "perf", "portable-windows"}


def rmtree_force(path):
    """Suppression d'un dossier de test, y compris les objets git en lecture seule (Windows : WinError 5 sans chmod)."""
    import stat
    def onexc(fn, p, exc):
        try: os.chmod(p, stat.S_IWRITE); fn(p)
        except OSError: pass
    shutil.rmtree(path, onexc=onexc)


def make_code_repo(dst):
    """Copie du code de travail courant dans un depot git jetable (les bundles se construisent depuis un commit, comme en production)."""
    dst = pathlib.Path(dst); dst.mkdir(parents=True)
    for p in ROOT.iterdir():
        if p.name in CODE_EXCLUDE: continue
        (shutil.copytree(p, dst / p.name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")) if p.is_dir() else shutil.copy2(p, dst / p.name))
    git(dst, "init", "-q"); git(dst, "add", "-A"); git(dst, "commit", "-q", "-m", "v1"); return dst


def git(repo, *a):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True, env=env).stdout.strip()


class Cluster:
    def __init__(self, lease_s=6, offline_s=8, sweep_s=1, quota_gb=1.0, publish_remote=None, max_artifact_mb=512):
        base = os.environ.get("OFSI_TEST_TMP")
        if base: os.makedirs(base, exist_ok=True)
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_dist_", dir=base or None)); self.sk, self.pk = ed25519.generate()
        P.LEASE_S, P.OFFLINE_S = lease_s, offline_s; self.sweep_s = sweep_s; self.quota_gb = quota_gb; self.publish_remote = publish_remote
        self.max_artifact_mb = max_artifact_mb; self.workers = {}; self.port = None; self.start_coordinator()
        self.admin = Client(self.url, ADMIN)

    def start_coordinator(self):
        self.app = App(self.tmp / "coord", ADMIN, pubkey=self.pk, quota_gb=self.quota_gb, max_artifact_mb=self.max_artifact_mb)
        if self.publish_remote:
            from distributed.coordinator.publisher import Publisher
            self.app.publisher = Publisher(self.app.store, str(self.publish_remote), "ofsi-distributed-results", "", self.tmp / "coord" / "publish-repo")
        self.srv = make_server(self.app, "127.0.0.1", self.port or 0); self.port = self.srv.server_address[1]; self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); threading.Thread(target=self.app.sweeper, args=(self.sweep_s,), daemon=True).start()

    def stop_coordinator(self):
        self.app.stop.set(); self.srv.shutdown(); self.srv.server_close(); self.app.store.db.close()

    def release(self, repo, status="approved", auto=True):
        bp, man = B.build(repo, "HEAD", self.tmp / "bundles"); man = B.sign_manifest(man, self.sk)
        self.admin.post("/api/v1/versions", {"manifest": man})
        self.admin._req("PUT", f"/api/v1/versions/{man['version']}/bundle?status={status}&auto_approve={1 if auto else 0}", raw=bp.read_bytes())
        return man

    def add_worker(self, name, runtime_root="", public_key=None, limits=None, extra=None):
        tok = self.admin.post("/api/v1/enroll-tokens", {"label": name, "uses": 1})["enroll_token"]
        wd = self.tmp / f"w_{name}"; wd.mkdir()
        cfg = {"coordinator": self.url, "enroll_token": tok, "name": name, "work_dir": str(wd / "data"), "runtime_root": runtime_root,
               "public_key": public_key or self.pk, "heartbeat_s": 1, "poll_s": 1, "reauth_poll_s": 2, "ckpt_upload_every_s": 0, "limits": {"min_free_ram_gb": 0.2, **(limits or {})}, **(extra or {})}
        (wd / "worker.json").write_text(json.dumps(cfg)); self.workers[name] = {"dir": wd, "cfg": cfg}; self.spawn(name); return wd

    def spawn(self, name):
        wd = self.workers[name]["dir"]; f = open(wd / "worker.log", "a")
        kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        p = subprocess.Popen([sys.executable, "-u", "-m", "distributed.worker.worker", "--config", str(wd / "worker.json")], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, **kw)
        self.workers[name]["proc"] = p; self.workers[name]["log"] = f

    def kill(self, name):
        """Extinction brutale simulee (SIGKILL du groupe de processus ; sous Windows : TerminateProcess de l'arbre)."""
        p = self.workers[name]["proc"]
        try:
            if os.name == "nt": subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            else: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait(timeout=20); self.workers[name]["log"].close()

    def wid(self, name):
        st = json.loads((self.workers[name]["dir"] / "data" / "state.json").read_text()); return st["worker_id"]

    def submit(self, spec): return self.admin.post("/api/v1/experiments", spec)
    def task(self, tid): return self.admin.get(f"/api/v1/tasks/{tid}")
    def events(self, **kw): return self.admin.get("/api/v1/events?limit=2000&" + "&".join(f"{k}={v}" for k, v in kw.items()))

    def wait(self, cond, timeout=120, every=0.5, what=""):
        """`what` peut etre une fonction : evaluee AU MOMENT de l'echec (sinon on affiche l'etat du debut de l'attente, trompeur)."""
        t0 = time.time()
        while time.time() - t0 < timeout:
            r = cond()
            if r: return r
            time.sleep(every)
        raise AssertionError(f"delai depasse ({timeout}s) : {what() if callable(what) else what}\n" + self.logs())

    def wait_status(self, tids, statuses=("succeeded",), timeout=180):
        tids = [tids] if isinstance(tids, str) else tids
        return self.wait(lambda: all(self.task(t)["status"] in statuses for t in tids), timeout, what=lambda: f"{tids} -> {statuses} : " + str({t: self.task(t)["status"] for t in tids}))

    def logs(self, n=25):
        """Diagnostic en cas d'echec : journaux des workers, fin des journaux de TACHES et derniers evenements du coordinateur."""
        out = []
        for k, w in self.workers.items():
            try: out.append(f"--- worker {k}\n" + "\n".join((w["dir"] / "worker.log").read_text(errors="replace").splitlines()[-n:]))
            except OSError: pass
        for f in sorted(self.tmp.glob("w_*/data/logs/*.log"), key=lambda p: p.stat().st_mtime)[-6:]:
            try: out.append(f"--- tache {f.parent.parent.parent.name}/{f.name}\n" + "\n".join(f.read_text(errors="replace").splitlines()[-12:]))
            except OSError: pass
        try:
            ev = self.admin.get("/api/v1/events?latest=1&limit=40")
            out.append("--- 40 derniers evenements\n" + "\n".join(f"#{e['seq']} {e['type']} t={e['task_id']} w={e['worker_id']} {json.dumps(e['data'])[:200]}" for e in reversed(ev)))
        except Exception as e: out.append(f"(evenements indisponibles : {e})")
        return "\n".join(out)

    def close(self):
        for k in list(self.workers):
            p = self.workers[k].get("proc")
            if p and p.poll() is None: self.kill(k)
        try: self.stop_coordinator()
        except Exception: pass
        if not os.environ.get("OFSI_KEEP_TMP"): rmtree_force(self.tmp)
