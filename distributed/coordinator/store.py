"""Etat persistant du coordinateur : SQLite en mode WAL, toutes les mutations sous UN verrou et dans UNE transaction (operations atomiques).
Tables : workers, enroll, versions, experiments, tasks, artifacts, events (journal persistant, numerote), results (idempotence), publish (file GitHub).
Rien n'est garde en memoire seulement : un redemarrage du VPS reprend exactement l'etat (baux compris, qui expirent normalement)."""
import json, os, sqlite3, threading, time, hashlib, secrets, pathlib, shutil
from ..common.protocol import TERMINAL, COMPAT_FOR, fingerprint

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS workers(id TEXT PRIMARY KEY, name TEXT, token_hash TEXT UNIQUE, created REAL, revoked INTEGER DEFAULT 0, last_seen REAL,
  online INTEGER DEFAULT 0, paused INTEGER DEFAULT 0, hw TEXT DEFAULT '{}', limits TEXT DEFAULT '{}', perf TEXT DEFAULT '{}', live TEXT DEFAULT '{}',
  agent TEXT DEFAULT '', canary INTEGER DEFAULT 0, sessions TEXT DEFAULT '[]', command TEXT DEFAULT '', idle_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS enroll(token_hash TEXT PRIMARY KEY, label TEXT, created REAL, expires REAL, uses_left INTEGER, canary INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY, commit_sha TEXT, created REAL, status TEXT, manifest TEXT, bundle_sha TEXT, equiv TEXT DEFAULT '{}', notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY, title TEXT, hypothesis TEXT, created REAL, status TEXT DEFAULT 'active', priority REAL DEFAULT 0,
  rules TEXT DEFAULT '[]', meta TEXT DEFAULT '{}');
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, experiment_id TEXT, name TEXT, kind TEXT, params TEXT, req TEXT, version TEXT, compat_need TEXT,
  priority REAL DEFAULT 0, value REAL DEFAULT 1, est_cost REAL DEFAULT 1, unit TEXT DEFAULT 'seconds', deps TEXT DEFAULT '[]', init_from TEXT DEFAULT 'null',
  inputs TEXT DEFAULT '[]', watch TEXT DEFAULT 'null', obsolete_if TEXT DEFAULT '[]', status TEXT, reason TEXT DEFAULT '', control TEXT DEFAULT '',
  attempts INTEGER DEFAULT 0, max_attempts INTEGER DEFAULT 3, lease_id TEXT, lease_worker TEXT, lease_expires REAL, progress TEXT DEFAULT '{}',
  best TEXT DEFAULT '{}', checkpoint_sha TEXT DEFAULT '', resolved TEXT DEFAULT '{}', result TEXT DEFAULT 'null', excluded TEXT DEFAULT '[]',
  fingerprint TEXT UNIQUE, created REAL, updated REAL, started REAL, finished REAL, waiting_since REAL, attention INTEGER DEFAULT 0, gpu_seconds REAL DEFAULT 0,
  cpu_seconds REAL DEFAULT 0, env TEXT DEFAULT '{}');
CREATE INDEX IF NOT EXISTS tasks_status ON tasks(status);
CREATE TABLE IF NOT EXISTS artifacts(sha TEXT PRIMARY KEY, size INTEGER, kind TEXT, name TEXT, created REAL, worker TEXT, task_id TEXT, pinned INTEGER DEFAULT 0,
  last_access REAL, compat TEXT DEFAULT '{}', meta TEXT DEFAULT '{}');
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, type TEXT, severity TEXT, task_id TEXT, worker_id TEXT, experiment_id TEXT,
  data TEXT, attention INTEGER DEFAULT 0, acked INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS events_att ON events(attention, acked);
CREATE TABLE IF NOT EXISTS results(result_id TEXT PRIMARY KEY, task_id TEXT, lease_id TEXT, worker_id TEXT, t REAL, outcome TEXT, accepted TEXT, response TEXT);
CREATE TABLE IF NOT EXISTS metrics(id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, step INTEGER, t REAL, row TEXT);
CREATE INDEX IF NOT EXISTS metrics_task ON metrics(task_id, id);
CREATE TABLE IF NOT EXISTS champions(id INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, sha TEXT, experiment TEXT, compare_key TEXT, evidence TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS publish(id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE, content TEXT, created REAL, status TEXT DEFAULT 'pending', commit_sha TEXT, error TEXT);
"""
MIGRATIONS = [("tasks", "env", "TEXT DEFAULT '{}'")]
J = json.dumps
def L(s, default=None):
    if s is None: return default
    try: return json.loads(s)
    except (TypeError, ValueError): return default
def hash_token(t): return hashlib.sha256(("ofsi-dist:" + t).encode()).hexdigest()


class Store:
    def __init__(self, data_dir, artifact_quota_gb=5.0, max_artifact_mb=512, min_free_disk_gb=None):
        self.dir = pathlib.Path(data_dir); self.dir.mkdir(parents=True, exist_ok=True); (self.dir / "artifacts").mkdir(exist_ok=True); (self.dir / "bundles").mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.dir / "coordinator.sqlite3", check_same_thread=False, isolation_level=None); self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock(); self.quota = int(artifact_quota_gb * 2**30); self.max_artifact = int(max_artifact_mb * 2**20)
        self.min_free = float(os.environ.get("OFSI_MIN_FREE_DISK_GB", "8") if min_free_disk_gb is None else min_free_disk_gb) * 2**30
        with self.lock:
            self.db.executescript(SCHEMA); self.db.execute("PRAGMA synchronous=NORMAL")
            for table, col, decl in MIGRATIONS:                       # bases creees par une version anterieure : ajout des colonnes manquantes
                if col not in {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}: self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")

    # ---------- transactions ----------
    def tx(self):
        store = self
        class _Tx:
            def __enter__(s): store.lock.acquire(); store.db.execute("BEGIN IMMEDIATE"); return store.db
            def __exit__(s, et, ev, tb):
                try: store.db.execute("COMMIT" if et is None else "ROLLBACK")
                finally: store.lock.release()
        return _Tx()

    def q(self, sql, args=()):
        with self.lock: return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def q1(self, sql, args=()):
        r = self.q(sql, args); return r[0] if r else None

    # ---------- evenements ----------
    def event(self, db, type_, severity="info", task=None, worker=None, experiment=None, attention=False, **data):
        db.execute("INSERT INTO events(t,type,severity,task_id,worker_id,experiment_id,data,attention) VALUES(?,?,?,?,?,?,?,?)",
                   (time.time(), type_, severity, task, worker, experiment, J(data, ensure_ascii=False), 1 if attention else 0))

    # ---------- workers / jetons ----------
    def create_enroll(self, label="", ttl_h=72, uses=10, canary=False):
        tok = "enr_" + secrets.token_urlsafe(24)
        with self.tx() as db:
            db.execute("INSERT INTO enroll VALUES(?,?,?,?,?,?)", (hash_token(tok), label, time.time(), time.time() + ttl_h * 3600, uses, 1 if canary else 0))
            self.event(db, "enroll_token_created", label=label, uses=uses, ttl_h=ttl_h)
        return tok

    def enroll(self, enroll_token, name, hw):
        with self.tx() as db:
            e = db.execute("SELECT * FROM enroll WHERE token_hash=?", (hash_token(enroll_token),)).fetchone()
            if not e or e["expires"] < time.time() or e["uses_left"] <= 0: return None
            db.execute("UPDATE enroll SET uses_left=uses_left-1 WHERE token_hash=?", (e["token_hash"],))
            wid = "w_" + secrets.token_hex(4); tok = "wkr_" + secrets.token_urlsafe(32)
            db.execute("INSERT INTO workers(id,name,token_hash,created,last_seen,online,hw,canary) VALUES(?,?,?,?,?,1,?,?)",
                       (wid, (name or wid)[:64], hash_token(tok), time.time(), time.time(), J(hw), e["canary"]))
            self.event(db, "worker_enrolled", worker=wid, name=name, hw=_hw_summary(hw))
        return wid, tok

    def worker_by_token(self, tok):
        return self.q1("SELECT * FROM workers WHERE token_hash=? AND revoked=0", (hash_token(tok),))

    # ---------- versions ----------
    def add_version(self, manifest, status="canary"):
        with self.tx() as db:
            if db.execute("SELECT 1 FROM versions WHERE id=?", (manifest["version"],)).fetchone(): return False
            db.execute("INSERT INTO versions(id,commit_sha,created,status,manifest,bundle_sha,notes) VALUES(?,?,?,?,?,?,?)",
                       (manifest["version"], manifest["commit"], time.time(), status, J(manifest), manifest["bundle_sha256"], manifest.get("notes", "")))
            self.event(db, "new_version", version=manifest["version"], commit=manifest["commit"], status=status, compat=manifest["compat"], subject=manifest.get("subject", ""))
        return True

    def version_compat(self, vid):
        v = self.q1("SELECT manifest, equiv FROM versions WHERE id=?", (vid,))
        if not v: return None
        c = dict(L(v["manifest"])["compat"]); c["_equiv"] = L(v["equiv"], {}); return c

    # ---------- artefacts (stockage adresse par contenu, immuable) ----------
    def artifact_path(self, sha): return self.dir / "artifacts" / sha[:2] / sha

    def put_artifact(self, sha, stream, length, kind, name, worker, task_id, compat=None, meta=None):
        """Ecrit puis VERIFIE le SHA-256 avant de publier (fichier temporaire + rename). Idempotent : meme contenu = meme artefact."""
        if length > self.max_artifact: return 413, f"artefact trop gros ({length} > {self.max_artifact} octets)"
        if self.q1("SELECT 1 FROM artifacts WHERE sha=?", (sha,)) and self.artifact_path(sha).exists(): return 200, "deja present"
        free = shutil.disk_usage(self.dir).free
        if free - length < self.min_free:      # disque PARTAGE du VPS : on ne le remplit jamais au-dela de la marge, quel que soit le quota
            self.gc(need=length)
            if shutil.disk_usage(self.dir).free - length < self.min_free:
                with self.tx() as db: self.event(db, "disk_low", "error", task=task_id, worker=worker, attention=True, free_gb=round(free / 2**30, 2), need=length)
                return 507, "espace disque du VPS sous la marge de securite (le worker garde le fichier et reessaiera)"
        if self.used_bytes() + length > self.quota:
            self.gc(need=length)
            if self.used_bytes() + length > self.quota:
                with self.tx() as db: self.event(db, "storage_full", "error", task=task_id, worker=worker, attention=True, need=length, used=self.used_bytes(), quota=self.quota)
                return 507, "quota de stockage du coordinateur atteint (le worker garde le fichier et reessaiera)"
        p = self.artifact_path(sha); p.parent.mkdir(exist_ok=True); tmp = p.with_suffix(".part." + secrets.token_hex(3)); h = hashlib.sha256(); n = 0
        with open(tmp, "wb") as f:
            while n < length:
                chunk = stream.read(min(1 << 20, length - n))
                if not chunk: break
                f.write(chunk); h.update(chunk); n += len(chunk)
        if n != length or h.hexdigest() != sha:
            tmp.unlink(missing_ok=True)
            with self.tx() as db: self.event(db, "artifact_rejected", "warning", task=task_id, worker=worker, sha=sha, reason="SHA-256 ou taille incorrects (corruption en transit ?)")
            return 400, "SHA-256 different : artefact rejete"
        os.replace(tmp, p)
        with self.tx() as db:
            db.execute("INSERT OR IGNORE INTO artifacts VALUES(?,?,?,?,?,?,?,0,?,?,?)", (sha, n, kind, name, time.time(), worker, task_id, time.time(), J(compat or {}), J(meta or {})))
            if kind == "checkpoint": self.event(db, "new_checkpoint", task=task_id, worker=worker, sha=sha, size=n, name=name)
            elif kind == "dataset": self.event(db, "new_dataset", task=task_id, worker=worker, sha=sha, size=n, name=name)
        return 201, "ok"

    def used_bytes(self):
        r = self.q1("SELECT COALESCE(SUM(size),0) s FROM artifacts"); return int(r["s"])

    def referenced(self):
        refs = set()
        for t in self.q("SELECT checkpoint_sha, resolved, inputs, status, result FROM tasks"):
            if t["checkpoint_sha"] and t["status"] not in TERMINAL: refs.add(t["checkpoint_sha"])
            if t["status"] not in TERMINAL:
                for i in L(t["inputs"], []): refs.add(i.get("sha"))
                r = L(t["resolved"], {})
                if r.get("init_sha"): refs.add(r["init_sha"])
        return refs

    def maintenance(self, keep_metrics=5000, keep_snapshots=7):
        """Taches periodiques : ramasse-miettes, plafond des metriques par tache, instantane quotidien de la base (VACUUM INTO, coherent)."""
        freed = self.gc()
        with self.tx() as db:
            for r in db.execute("SELECT task_id, COUNT(*) n FROM metrics GROUP BY task_id HAVING n > ?", (keep_metrics,)).fetchall():
                db.execute("DELETE FROM metrics WHERE task_id=? AND id NOT IN (SELECT id FROM metrics WHERE task_id=? ORDER BY id DESC LIMIT ?)", (r["task_id"], r["task_id"], keep_metrics))
        snap = self.dir / "snapshots"; snap.mkdir(exist_ok=True); today = snap / time.strftime("coordinator_%Y%m%d.sqlite3")
        if not today.exists():
            with self.lock: self.db.execute(f"VACUUM INTO '{today}'")
            for old in sorted(snap.glob("coordinator_*.sqlite3"))[:-keep_snapshots]: old.unlink(missing_ok=True)
        return freed

    def gc(self, need=0):
        """Libere de la place : supprime d'abord les artefacts NON epingles et NON references, du plus ancien acces au plus recent.
        Ne supprime jamais un artefact epingle (champion, resultat valide) ni le dernier checkpoint d'une tache non terminee."""
        refs = self.referenced(); freed = 0; target = self.used_bytes() + need - self.quota
        # le dernier checkpoint de chaque tache terminee avec succes est protege tant que la tache n'est pas archivee
        for t in self.q("SELECT checkpoint_sha FROM tasks WHERE status='succeeded' AND checkpoint_sha!=''"): refs.add(t["checkpoint_sha"])
        for a in self.q("SELECT sha,size FROM artifacts WHERE pinned=0 ORDER BY last_access ASC"):
            if freed >= target: break
            if a["sha"] in refs: continue
            self.artifact_path(a["sha"]).unlink(missing_ok=True)
            with self.tx() as db: db.execute("DELETE FROM artifacts WHERE sha=?", (a["sha"],)); self.event(db, "artifact_gc", sha=a["sha"], size=a["size"])
            freed += a["size"]
        return freed

    # ---------- publication GitHub (file persistante) ----------
    def enqueue_publish(self, db, path, obj):
        """Chemins UNIQUES (identifiants d'experience, de tache et de resultat) : jamais d'ecrasement ; un doublon exact est ignore."""
        db.execute("INSERT OR IGNORE INTO publish(path,content,created) VALUES(?,?,?)", (path, J(obj, indent=1, ensure_ascii=False, sort_keys=True), time.time()))


def _hw_summary(hw):
    g = hw.get("gpus") or []
    return {"cpu": hw.get("cpu_model", "?"), "cores": hw.get("cores"), "ram_gb": hw.get("ram_gb"), "gpu": (g[0]["name"] + f" {g[0]['vram_gb']} Go") if g else "aucun", "os": hw.get("os")}
