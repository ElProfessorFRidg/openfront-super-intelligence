"""Etat persistant du coordinateur : SQLite en mode WAL, toutes les mutations sous UN verrou et dans UNE transaction (operations atomiques).
Tables : workers, enroll, versions, experiments, tasks, artifacts, events (journal persistant, numerote), results (idempotence), publish (file GitHub).
Rien n'est garde en memoire seulement : un redemarrage du VPS reprend exactement l'etat (baux compris, qui expirent normalement)."""
import json, os, re, sqlite3, threading, time, hashlib, secrets, pathlib, shutil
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
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, kind TEXT, mode TEXT, actor TEXT, subject TEXT, reason TEXT, detail TEXT,
  applied INTEGER DEFAULT 0, undone INTEGER DEFAULT 0, before TEXT DEFAULT 'null', after TEXT DEFAULT 'null');
CREATE INDEX IF NOT EXISTS decisions_t ON decisions(t);
CREATE TABLE IF NOT EXISTS private_refs(sha TEXT NOT NULL, backend TEXT NOT NULL, locator TEXT, state TEXT NOT NULL DEFAULT 'local', size INTEGER, t REAL, verified_t REAL,
  manifest TEXT DEFAULT '{}', error TEXT, PRIMARY KEY(sha, backend));
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS games_min(worker_id TEXT NOT NULL, minute INTEGER NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(worker_id, minute));
CREATE TABLE IF NOT EXISTS games_lease(lease_id TEXT PRIMARY KEY, worker_id TEXT NOT NULL, task_id TEXT, done INTEGER NOT NULL DEFAULT 0, total INTEGER,
  running INTEGER NOT NULL DEFAULT 0, t REAL NOT NULL, t_game REAL);
CREATE TABLE IF NOT EXISTS lease_meta(lease_id TEXT PRIMARY KEY, task_id TEXT, worker_id TEXT, t_claim REAL, claim TEXT, t_result REAL, result TEXT);
CREATE INDEX IF NOT EXISTS lease_meta_task ON lease_meta(task_id);
"""
# lease_meta : tracabilite des baux (instances.py, STR-121). games_min / games_lease : comptes de parties terminees par minute et par bail (ext_gph.py, debit en direct) ; tables NOUVELLES, ignorees par un
# coordinateur plus ancien (retour arriere sans migration inverse).
MIGRATIONS = [("tasks", "env", "TEXT DEFAULT '{}'"),
              ("tasks", "placement", "TEXT NOT NULL DEFAULT '{}'"),
              ("tasks", "description", "TEXT NOT NULL DEFAULT ''"),
              ("tasks", "fenced", "INTEGER NOT NULL DEFAULT 0"),
              ("enroll", "token", "TEXT"), ("enroll", "revoked", "INTEGER DEFAULT 0"), ("enroll", "uses_total", "INTEGER DEFAULT 0"), ("enroll", "last_used", "REAL"),
              ("workers", "enroll_hash", "TEXT"), ("workers", "autostart", "TEXT NOT NULL DEFAULT '{}'"), ("workers", "autostart_want", "TEXT NOT NULL DEFAULT ''"),
              ("tasks", "not_before", "REAL NOT NULL DEFAULT 0"), ("tasks", "error_class", "TEXT NOT NULL DEFAULT ''"),
              ("workers", "quarantine_until", "REAL NOT NULL DEFAULT 0"), ("workers", "trips", "INTEGER NOT NULL DEFAULT 0"),
              ("publish", "verdict", "TEXT NOT NULL DEFAULT ''"),
              ("publish", "attempts", "INTEGER NOT NULL DEFAULT 0"), ("publish", "verified_t", "REAL"),
              ("publish", "mode", "TEXT NOT NULL DEFAULT 'append'"),          # 'replace' : instantane de telemetrie (le fichier est REMPLACE a chaque publication) ; colonne ignoree par l'ancienne version
              ("results", "digest", "TEXT NOT NULL DEFAULT ''"),               # STR-077C : idempotence liee au contenu (lignes anciennes : '' = non verifie)
              ("tasks", "device_mode", "TEXT NOT NULL DEFAULT ''"),          # mode de calcul par tache ('' = historique, derive de req.gpu / params.device)
              ("tasks", "device_used", "TEXT NOT NULL DEFAULT ''")]          # peripherique REELLEMENT vu par le processus de la tache (heartbeat / resultat)
J = json.dumps
def L(s, default=None):
    if s is None: return default
    try: return json.loads(s)
    except (TypeError, ValueError): return default
def hash_token(t): return hashlib.sha256(("ofsi-dist:" + t).encode()).hexdigest()
def dur_fr(sec):
    """Duree lisible pour l'affichage (texte envoye a l'interface) : 45 s, 16 min, 2 h 05, 3 j."""
    try: n = int(round(float(sec)))
    except (TypeError, ValueError): return "?"
    n = max(n, 0)
    if n < 60: return f"{n} s"
    if n < 3600: return f"{round(n / 60)} min" if n < 3570 else "1 h"
    if n < 86400: h, m = divmod(round(n / 60), 60); return f"{h} h {m:02d}" if m else f"{h} h"
    return f"{n // 86400} j" + (f" {n % 86400 // 3600} h" if n % 86400 // 3600 else "")


class Store:
    def __init__(self, data_dir, artifact_quota_gb=5.0, max_artifact_mb=512, min_free_disk_gb=None):
        self.dir = pathlib.Path(data_dir); self.dir.mkdir(parents=True, exist_ok=True); (self.dir / "artifacts").mkdir(exist_ok=True); (self.dir / "bundles").mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.dir / "coordinator.sqlite3", check_same_thread=False, isolation_level=None); self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock(); self.quota = int(artifact_quota_gb * 2**30); self.max_artifact = int(max_artifact_mb * 2**20)
        self.min_free = float(os.environ.get("OFSI_MIN_FREE_DISK_GB", "8") if min_free_disk_gb is None else min_free_disk_gb) * 2**30
        with self.lock:
            self.migration_snapshot = self._snapshot_before_migration()
            self.db.executescript(SCHEMA); self.db.execute("PRAGMA synchronous=NORMAL")
            for table, col, decl in MIGRATIONS:                       # bases creees par une version anterieure : ajout des colonnes manquantes
                if col not in {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}: self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")

    def _pending_migrations(self):
        have = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "tasks" not in have: return []                     # base neuve : rien a migrer
        pend = []
        for table, col, _ in MIGRATIONS:
            if table in have and col not in {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}: pend.append(f"{table}.{col}")
        return pend + [f"table:{t}" for t in ("decisions", "private_refs", "kv") if t not in have]

    def _snapshot_before_migration(self):
        """Base existante dont le schema doit evoluer : copie coherente (VACUUM INTO) AVANT toute modification. Les migrations n'ajoutent que des colonnes/tables
        (compatibles avec les anciens workers 1.x) ; le retour arriere = restaurer ce fichier avec l'ancienne version du coordinateur."""
        pend = self._pending_migrations()
        if not pend: return None
        snap = self.dir / "snapshots"; snap.mkdir(exist_ok=True); dst = snap / time.strftime("pre_migration_%Y%m%d_%H%M%S.sqlite3")
        if dst.exists(): dst = snap / (dst.stem + "_" + secrets.token_hex(2) + ".sqlite3")
        self.db.execute(f"VACUUM INTO '{dst}'"); return {"file": str(dst), "pending": pend}

    def close(self):
        """Ferme la base SOUS le verrou des requetes : fermer une connexion sqlite pendant qu'un autre thread l'utilise fait planter Python
        (erreur de segmentation, observee en CI quand un test fermait la base pendant qu'un thread du serveur repondait encore)."""
        with self.lock: self.db.close()

    # ---------- transactions ----------
    def tx(self):
        store = self
        class _Tx:
            def __enter__(s): store.lock.acquire(); store.db.execute("BEGIN IMMEDIATE"); return store.db
            def __exit__(s, et, ev, tb):
                try: store.db.execute("COMMIT" if et is None else "ROLLBACK")
                finally: store.lock.release()
        return _Tx()

    def kv_get(self, k, default=None):
        r = self.q1("SELECT v FROM kv WHERE k=?", (k,)); return L(r["v"], default) if r else default

    def kv_set(self, k, v):
        with self.tx() as db: db.execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, J(v)))

    def q(self, sql, args=()):
        with self.lock: return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def q1(self, sql, args=()):
        r = self.q(sql, args); return r[0] if r else None

    # ---------- evenements ----------
    def event(self, db, type_, severity="info", task=None, worker=None, experiment=None, attention=False, **data):
        db.execute("INSERT INTO events(t,type,severity,task_id,worker_id,experiment_id,data,attention) VALUES(?,?,?,?,?,?,?,?)",
                   (time.time(), type_, severity, task, worker, experiment, J(data, ensure_ascii=False), 1 if attention else 0))

    # ---------- workers / jetons ----------
    def create_enroll(self, label="", ttl_h=0, uses=0, canary=False):
        """Jeton d'enrolement. ttl_h <= 0 : n'expire JAMAIS ; uses <= 0 : nombre d'enrolements illimite. Le jeton est conserve en clair (lisible par
        l'administrateur seulement) pour pouvoir le reafficher et le copier ; il se REVOQUE depuis l'interface (et se reautorise)."""
        tok = "enr_" + secrets.token_urlsafe(24)
        with self.tx() as db:
            db.execute("INSERT INTO enroll(token_hash,label,created,expires,uses_left,canary,token,revoked,uses_total) VALUES(?,?,?,?,?,?,?,0,0)",
                       (hash_token(tok), label[:80], time.time(), time.time() + ttl_h * 3600 if ttl_h and ttl_h > 0 else 0, uses if uses and uses > 0 else -1, 1 if canary else 0, tok))
            self.event(db, "enroll_token_created", label=label, uses=uses if uses and uses > 0 else "illimite", ttl_h=ttl_h if ttl_h and ttl_h > 0 else "jamais")
        return tok

    def enroll_tokens(self, with_secret=False):
        rows = self.q("""SELECT e.rowid, e.token_hash, e.label, e.created, e.expires, e.uses_left, e.uses_total, e.last_used, e.revoked, e.canary, e.token,
                         (SELECT COUNT(*) FROM workers w WHERE w.enroll_hash=e.token_hash) machines,
                         (SELECT COUNT(*) FROM workers w WHERE w.enroll_hash=e.token_hash AND w.revoked=0) machines_active FROM enroll e ORDER BY e.created DESC""")
        out = []
        for r in rows:
            expired = bool(r["expires"]) and r["expires"] < time.time(); exhausted = r["uses_left"] == 0
            out.append({"id": r["token_hash"][:12], "label": r["label"], "created": r["created"], "expires": r["expires"] or None, "uses_left": None if r["uses_left"] < 0 else r["uses_left"],
                        "uses_total": r["uses_total"] or 0, "last_used": r["last_used"], "revoked": bool(r["revoked"]), "canary": bool(r["canary"]), "machines": r["machines"],
                        "machines_active": r["machines_active"], "state": "revoque" if r["revoked"] else "expire" if expired else "epuise" if exhausted else "actif",
                        **({"token": r["token"]} if with_secret else {})})
        return out

    def enroll_control(self, tid, action, machines=False):
        with self.tx() as db:
            e = db.execute("SELECT token_hash, label FROM enroll WHERE substr(token_hash,1,12)=?", (tid,)).fetchone()
            if not e: raise ValueError("jeton inconnu")
            h = e["token_hash"]; ws = [r["id"] for r in db.execute("SELECT id FROM workers WHERE enroll_hash=?", (h,)).fetchall()]
            if action == "revoke":
                db.execute("UPDATE enroll SET revoked=1 WHERE token_hash=?", (h,))
                if machines: db.execute("UPDATE workers SET revoked=1, online=0 WHERE enroll_hash=?", (h,))
            elif action == "allow":
                db.execute("UPDATE enroll SET revoked=0 WHERE token_hash=?", (h,))
                if machines: db.execute("UPDATE workers SET revoked=0 WHERE enroll_hash=?", (h,))
            elif action == "delete": db.execute("DELETE FROM enroll WHERE token_hash=?", (h,))
            else: raise ValueError("action inconnue")
            self.event(db, "enroll_token_control", "warning" if action == "revoke" else "info", label=e["label"], action=action, machines=bool(machines), affected=len(ws) if machines else 0)
        return ws if (machines and action == "revoke") else []

    def enroll(self, enroll_token, name, hw):
        with self.tx() as db:
            e = db.execute("SELECT * FROM enroll WHERE token_hash=?", (hash_token(enroll_token),)).fetchone()
            if not e or e["revoked"] or (e["expires"] and e["expires"] < time.time()) or e["uses_left"] == 0: return None
            if e["uses_left"] > 0: db.execute("UPDATE enroll SET uses_left=uses_left-1 WHERE token_hash=?", (e["token_hash"],))
            db.execute("UPDATE enroll SET uses_total=COALESCE(uses_total,0)+1, last_used=? WHERE token_hash=?", (time.time(), e["token_hash"]))
            wid = "w_" + secrets.token_hex(4); tok = "wkr_" + secrets.token_urlsafe(32)
            db.execute("INSERT INTO workers(id,name,token_hash,created,last_seen,online,hw,canary,enroll_hash) VALUES(?,?,?,?,?,1,?,?,?)",
                       (wid, (name or wid)[:64], hash_token(tok), time.time(), time.time(), J(hw), e["canary"], e["token_hash"]))
            self.event(db, "worker_enrolled", worker=wid, name=name, hw=_hw_summary(hw), token_label=e["label"])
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

    def artifact_confirmed(self, sha):
        """Un artefact est CONFIRME seulement si la ligne existe ET que le fichier est present avec la taille enregistree (jamais sur simple declaration du worker)."""
        if not isinstance(sha, str) or len(sha) != 64: return False
        a = self.q1("SELECT size FROM artifacts WHERE sha=?", (sha,)); p = self.artifact_path(sha)
        try: return bool(a) and p.is_file() and p.stat().st_size == a["size"]
        except OSError: return False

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

    # ---------- POLITIQUE DE RETENTION (CTRL-12 / CTRL-20) ----------
    # Jamais supprimes : (1) artefacts epingles ; (2) champions (table champions) ; (3) checkpoints de reprise CONFIRMES de toute tache (checkpoint_sha) ;
    # (4) artefacts references par une tache non terminee (entrees, init) ; (5) artefacts references par le resultat d'une tache reussie ;
    # (6) tout `report` pas encore `verified` dans le stockage prive (copie unique). Le reste (non epingle, non reference) n'est supprime que si,
    # QUAND un stockage prive est configure (`private_required`), l'artefact y est `verified` : on ne detruit jamais la seule copie.
    PROTECT_REASONS = ("pinned", "champion", "checkpoint_reprise", "reference_tache", "resultat_reference", "rapport_non_sauvegarde")
    private_required = False          # passe a True par PrivateStore des qu'un stockage prive est configure

    def protected(self):
        """sha -> raison de protection (la premiere qui s'applique). Calcul pur, sans effet de bord."""
        out = {}
        def add(sha, why):
            if isinstance(sha, str) and len(sha) == 64: out.setdefault(sha, why)
        for a in self.q("SELECT sha FROM artifacts WHERE pinned=1"): add(a["sha"], "pinned")
        for c in self.q("SELECT sha FROM champions"): add(c["sha"], "champion")
        for t in self.q("SELECT checkpoint_sha, resolved, inputs, status, result FROM tasks"):
            if t["checkpoint_sha"] and self.artifact_confirmed(t["checkpoint_sha"]): add(t["checkpoint_sha"], "checkpoint_reprise")
            if t["status"] not in TERMINAL:
                for i in L(t["inputs"], []): add(i.get("sha"), "reference_tache")
                add(L(t["resolved"], {}).get("init_sha"), "reference_tache")
            if t["status"] == "succeeded":
                for m in re.findall(r"[0-9a-f]{64}", t["result"] or ""): add(m, "resultat_reference")
        for r in self.q("SELECT a.sha FROM artifacts a LEFT JOIN private_refs r ON r.sha=a.sha AND r.backend='primary' WHERE a.kind='report' AND COALESCE(r.state,'local')<>'verified'"):
            add(r["sha"], "rapport_non_sauvegarde")
        return out

    def private_verified(self, sha):
        r = self.q1("SELECT state FROM private_refs WHERE sha=? AND backend='primary'", (sha,)); return bool(r and r["state"] == "verified")

    def retention_report(self):
        prot = self.protected(); rows = self.q("SELECT sha,size,pinned FROM artifacts"); by = {}; deletable = 0; blocked = 0
        for a in rows:
            if a["sha"] in prot: by[prot[a["sha"]]] = by.get(prot[a["sha"]], 0) + 1
            elif self.private_required and not self.private_verified(a["sha"]): blocked += 1
            else: deletable += 1
        return {"private_required": self.private_required, "protected": by, "deletable": deletable, "kept_until_private_verified": blocked, "total": len(rows)}

    def gc(self, need=0):
        """Libere de la place selon la politique ci-dessus, du plus ancien acces au plus recent. Chaque suppression est journalisee ; chaque refus lie au stockage prive aussi."""
        prot = self.protected(); freed = 0; target = self.used_bytes() + need - self.quota; held = 0
        for a in self.q("SELECT sha,size FROM artifacts WHERE pinned=0 ORDER BY last_access ASC"):
            if freed >= target: break
            if a["sha"] in prot: continue
            if self.private_required and not self.private_verified(a["sha"]): held += 1; continue
            self.artifact_path(a["sha"]).unlink(missing_ok=True)
            with self.tx() as db: db.execute("DELETE FROM artifacts WHERE sha=?", (a["sha"],)); self.event(db, "artifact_gc", sha=a["sha"], size=a["size"])
            freed += a["size"]
        if held and freed < target:
            with self.tx() as db: self.event(db, "gc_blocked_private", "warning", attention=True, held=held, why="artefacts non référencés conservés : pas encore vérifiés dans le stockage privé")
        return freed

    # ---------- rapports PRIVES (version complete, non expurgee, jamais envoyee a GitHub) ----------
    def enqueue_private(self, db, path, obj):
        """Rapport complet (machine, parametres, erreur brute...) : ecrit comme artefact `report` adresse par contenu, EPINGLE tant que le stockage prive ne l'a pas
        confirme (verifie par re-telechargement). Appele dans la transaction de fin de tache : tout ou rien avec le resultat canonique."""
        data = J(obj, indent=1, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"); sha = hashlib.sha256(data).hexdigest(); p = self.artifact_path(sha)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_suffix(".part." + secrets.token_hex(3)); tmp.write_bytes(data); os.replace(tmp, p)
        now = time.time()
        db.execute("INSERT OR IGNORE INTO artifacts VALUES(?,?,?,?,?,?,?,1,?,?,?)", (sha, len(data), "report", path.split("/")[-1], now, None, obj.get("task") if isinstance(obj, dict) else None, now, "{}", J({"path": path})))
        db.execute("INSERT OR IGNORE INTO private_refs(sha,backend,state,size,t) VALUES(?,?,?,?,?)", (sha, "primary", "local", len(data), now)); return sha

    # ---------- publication GitHub (file persistante) ----------
    def enqueue_publish(self, db, path, obj, replace=False):
        """Chemins UNIQUES (identifiants d'experience, de tache et de resultat) : jamais d'ecrasement ; un doublon exact est ignore.
        replace=True (instantanes de telemetrie, `reports/<exp>/telemetrie.*`) : UNE ligne par chemin, remise en attente quand le contenu change ; une chaine est ecrite telle quelle (markdown)."""
        content = obj if isinstance(obj, str) else J(obj, indent=1, ensure_ascii=False, sort_keys=True)
        if not replace: db.execute("INSERT OR IGNORE INTO publish(path,content,created) VALUES(?,?,?)", (path, content, time.time())); return
        db.execute("INSERT INTO publish(path,content,created,mode) VALUES(?,?,?,'replace') ON CONFLICT(path) DO UPDATE SET content=excluded.content, created=excluded.created, status='pending', "
                   "commit_sha=NULL, error=NULL, verdict='', attempts=0, verified_t=NULL WHERE publish.mode='replace' AND publish.content<>excluded.content", (path, content, time.time()))


def _hw_summary(hw):
    g = hw.get("gpus") or []
    return {"cpu": hw.get("cpu_model", "?"), "cores": hw.get("cores"), "ram_gb": hw.get("ram_gb"), "gpu": (g[0]["name"] + f" {g[0]['vram_gb']} Go") if g else "aucun", "os": hw.get("os")}
