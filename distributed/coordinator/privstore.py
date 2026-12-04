"""Stockage PRIVE des artefacts scientifiques (CTRL-12 / CTRL-17 / CTRL-19 / CTRL-20) : checkpoints, datasets, traces, rapports complets.

Choix du proprietaire : Hugging Face Hub PRIVE. Ce module definit l'interface `Backend` et deux implementations :
- `HFBackend` : `huggingface_hub` (import paresseux, version epinglee cote serveur). Avant CHAQUE envoi elle relit `private` du depot ; si ce n'est pas exactement
  `True` (public, inconnu, erreur reseau), l'envoi est REFUSE. Le jeton (`OFSI_HF_TOKEN`) n'existe que dans l'environnement du coordinateur (secret Coolify) : jamais dans
  GitHub, jamais envoye aux workers, jamais dans un journal. **Non valide contre le vrai Hub dans cette contribution : aucun compte, depot ni jeton n'a ete cree.**
- `LocalDirBackend` : dossier prive local (staging, tests, ou disque monte) ; meme contrat, meme verification.

Chaine d'ACK durable : artefact sur le VPS -> envoi -> RE-TELECHARGEMENT independant -> SHA-256 identique -> etat `verified`. Un artefact n'est supprimable du VPS (GC) qu'une fois
`verified` ; on ne le declare « sauvegarde » jamais avant cette preuve. Quota central : seuils indicatifs 70/85/95 %, estimation avant grosse campagne, aucun depassement payant."""
import hashlib, io, json, os, pathlib, time, secrets

CHUNK = 1 << 20
KIND_DIRS = {"checkpoint": "models", "dataset": "data", "trace": "traces", "report": "reports", "eval": "evals", "bundle": "bundles"}


class PrivacyError(RuntimeError): pass


class Backend:
    name = "backend"
    def is_private(self): raise NotImplementedError          # True | False | None (inconnu = refus)
    def put(self, key, path): raise NotImplementedError      # -> locator
    def get(self, locator, dest): raise NotImplementedError  # ecrit dans dest
    def used_bytes(self): raise NotImplementedError
    def has(self, key, size=None):                           # CTRL-19 : l'objet est-il DEJA la (taille identique) ? Faux par defaut = on renvoie (idempotent de toute facon)
        return False


class LocalDirBackend(Backend):
    name = "local"
    def __init__(self, root, private=True, quota_bytes=100 * 2**30):
        self.root = pathlib.Path(root); self.root.mkdir(parents=True, exist_ok=True); self._private = private; self.quota = quota_bytes
    def is_private(self): return self._private
    def put(self, key, path):
        dst = self.root / key; dst.parent.mkdir(parents=True, exist_ok=True)
        for old in dst.parent.glob(dst.name + ".part*"): old.unlink(missing_ok=True)      # reprise apres coupure : reste d'un envoi interrompu, jamais un objet visible
        tmp = dst.parent / (dst.name + ".part" + secrets.token_hex(2))
        with open(path, "rb") as f, open(tmp, "wb") as o:
            while True:
                b = f.read(CHUNK)
                if not b: break
                o.write(b)
        os.replace(tmp, dst); return key
    def get(self, locator, dest):
        src = self.root / locator
        if not src.is_file(): raise FileNotFoundError(locator)
        with open(src, "rb") as f, open(dest, "wb") as o:
            while True:
                b = f.read(CHUNK)
                if not b: break
                o.write(b)
    def used_bytes(self): return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
    def has(self, key, size=None):
        f = self.root / key; return f.is_file() and (size is None or f.stat().st_size == size)


class HFBackend(Backend):
    """Depot Hugging Face PRIVE. `client` injectable (tests) ; sinon `huggingface_hub.HfApi`."""
    name = "huggingface"
    def __init__(self, repo_id, token=None, repo_type="model", client=None, quota_bytes=100 * 2**30):
        self.repo_id, self.repo_type, self.quota = repo_id, repo_type, quota_bytes; self._token = token or os.environ.get("OFSI_HF_TOKEN", "")
        if client is None:
            try: from huggingface_hub import HfApi
            except ImportError as e: raise PrivacyError("huggingface_hub n'est pas installe sur le coordinateur (pip install huggingface_hub==<version epinglee>)") from e
            client = HfApi(token=self._token)
        self.api = client
    def is_private(self):
        try: info = self.api.repo_info(repo_id=self.repo_id, repo_type=self.repo_type); return True if getattr(info, "private", None) is True else (False if getattr(info, "private", None) is False else None)
        except Exception: return None                          # inconnu -> refus (jamais d'hypothese favorable)
    def put(self, key, path):
        self.api.upload_file(path_or_fileobj=str(path), path_in_repo=key, repo_id=self.repo_id, repo_type=self.repo_type, commit_message=f"artefact {key.split('/')[-1][:12]}"); return key
    def get(self, locator, dest):
        from huggingface_hub import hf_hub_download
        p = hf_hub_download(repo_id=self.repo_id, filename=locator, repo_type=self.repo_type, token=self._token, force_download=True)
        import shutil; shutil.copyfile(p, dest)
    def has(self, key, size=None):
        try: return bool(self.api.file_exists(repo_id=self.repo_id, filename=key, repo_type=self.repo_type))
        except Exception: return False                         # doute -> on renvoie : upload_file avec un contenu identique ne cree pas de doublon
    def used_bytes(self):
        try: return sum((getattr(f, "size", 0) or 0) for f in self.api.list_repo_tree(repo_id=self.repo_id, repo_type=self.repo_type, recursive=True))
        except Exception: return 0


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""): h.update(b)
    return h.hexdigest()


class PrivateStore:
    def __init__(self, store, backend, tmpdir=None, max_per_pass=20):
        self.s, self.b = store, backend; self.tmp = pathlib.Path(tmpdir or (store.dir / "private-tmp")); self.tmp.mkdir(parents=True, exist_ok=True); self.max = max_per_pass
        store.private_required = True                           # des maintenant, le ramasse-miettes du VPS ne supprime plus que des artefacts `verified` ici

    @staticmethod
    def key_for(kind, sha, name=""):
        ext = "".join(c for c in os.path.splitext(name or "")[1] if c.isalnum() or c == ".")[:8]
        return f"{KIND_DIRS.get(kind, 'other')}/{sha[:2]}/{sha}{ext}"

    def manifest(self, a, key):
        meta = json.loads(a["meta"] or "{}") if isinstance(a.get("meta"), str) else (a.get("meta") or {}); compat = json.loads(a["compat"] or "{}") if isinstance(a.get("compat"), str) else {}
        t = self.s.q1("SELECT resolved FROM tasks WHERE id=?", (a["task_id"],)) if a.get("task_id") else None
        resolved = json.loads(t["resolved"]) if t and t["resolved"] else {}
        return {"schema": 1, "sha256": a["sha"], "size": a["size"], "kind": a["kind"], "name": a["name"], "created": a["created"], "task_id": a["task_id"],
                "parent_sha256": resolved.get("init_sha") or None, "code_version": resolved.get("version"), "compat": compat, "key": key, "backend": self.b.name}

    def sync_one(self, a):
        """Envoie UN artefact puis le re-telecharge pour prouver qu'il est recuperable. Retourne l'etat final."""
        sha = a["sha"]; src = self.s.artifact_path(sha)
        if not src.is_file(): return self._mark(sha, "error", error="fichier absent du VPS")
        if self.b.is_private() is not True:                      # c'est LA verification qui interdit toute fuite via un depot devenu public
            with self.s.tx() as db: self.s.event(db, "private_store_refused", "error", attention=True, backend=self.b.name, why="visibilite du depot prive non confirmee (publique ou inconnue) : AUCUN envoi")
            return self._mark(sha, "error", error="depot non confirme prive : envoi refuse", count=False)
        key = self.key_for(a["kind"], sha, a["name"]); man = self.manifest(a, key)
        prev = self.s.q1("SELECT state FROM private_refs WHERE sha=? AND backend='primary'", (sha,)); retry_bad = bool(prev and prev["state"] == "error")   # apres une erreur : on renvoie pour de bon
        self._mark(sha, "uploading", count=False)                # etat persistant : apres une coupure, l'artefact reste « en envoi » et sera repris (jamais compte comme sauvegarde)
        try:
            loc = key if (not retry_bad and self.b.has(key, a["size"])) else self.b.put(key, src)         # reprise / ACK perdu : objet deja present -> pas de renvoi, mais re-verification complete ci-dessous
            mp = self.tmp / (sha + ".manifest.json"); mp.write_text(json.dumps(man, sort_keys=True, ensure_ascii=False), encoding="utf-8")
            self.b.put(f"manifests/{sha[:2]}/{sha}.json", mp); mp.unlink(missing_ok=True)
            self._mark(sha, "uploaded", locator=loc, count=False)
            chk = self.tmp / (sha + ".verify"); self.b.get(loc, chk)
            ok = sha256_file(chk) == sha and chk.stat().st_size == a["size"]; chk.unlink(missing_ok=True)
        except Exception as e:
            return self._mark(sha, "error", error=type(e).__name__ + ": " + str(e)[:200])
        if not ok: return self._mark(sha, "error", error="re-telechargement different de l'original (corruption)")
        self._mark(sha, "verified", locator=loc, manifest=man)
        if a["kind"] == "report":                               # le rapport est sauvegarde : plus besoin de l'epingler
            with self.s.tx() as db: db.execute("UPDATE artifacts SET pinned=0 WHERE sha=? AND kind='report'", (a["sha"],))
        return "verified"

    def _mark(self, sha, state, locator=None, manifest=None, error=None, count=True):
        with self.s.tx() as db:
            db.execute("""INSERT INTO private_refs(sha,backend,state,locator,size,t,verified_t,manifest,error) VALUES(?,?,?,?,(SELECT size FROM artifacts WHERE sha=?),?,?,?,?)
                          ON CONFLICT(sha,backend) DO UPDATE SET state=excluded.state, locator=COALESCE(excluded.locator,locator), verified_t=excluded.verified_t,
                          manifest=CASE WHEN excluded.state='verified' THEN excluded.manifest ELSE manifest END, error=excluded.error""",
                       (sha, "primary", state, locator, sha, time.time(), time.time() if state == "verified" else None, json.dumps(manifest or {}), error))
            if state == "verified": self.s.event(db, "private_artifact_verified", sha=sha, backend=self.b.name)
            elif count: self.s.event(db, "private_artifact_error", "warning", sha=sha, backend=self.b.name, error=error)
        return state

    def sync(self):
        rows = self.s.q("""SELECT a.* FROM artifacts a LEFT JOIN private_refs r ON r.sha=a.sha AND r.backend='primary'
                           WHERE COALESCE(r.state,'local')<>'verified' ORDER BY (a.kind='checkpoint') DESC, a.created LIMIT ?""", (self.max,))
        out = {"verified": 0, "error": 0, "refused": 0}
        for a in rows:
            st = self.sync_one(a); out["verified" if st == "verified" else "error"] += 1
        return out

    def upload_status(self, limit=30, now=None):
        """CTRL-20 : etat des envois pour la page Donnees (etat, age, priorite, erreur) ; les `verified` ne sont pas listes."""
        now = now or time.time(); out = []
        for r in self.s.q("""SELECT a.sha,a.kind,a.name,a.size,a.pinned,r.state,r.error,r.t FROM artifacts a LEFT JOIN private_refs r ON r.sha=a.sha AND r.backend='primary'
                             WHERE COALESCE(r.state,'local')<>'verified' ORDER BY (a.kind='checkpoint') DESC, a.created LIMIT ?""", (limit,)):
            out.append({"sha": r["sha"], "kind": r["kind"], "name": r["name"], "size": r["size"], "state": r["state"] or "local", "error": r["error"], "pinned": bool(r["pinned"]),
                        "age_s": int(now - r["t"]) if r["t"] else None, "priority": "haute" if r["kind"] == "checkpoint" else "normale"})
        return out

    def quota_state(self, planned_bytes=0):
        """Etat du quota central + estimation avant une grosse campagne. Jamais de depassement payant : au-dela de 100 %, on suspend les envois qui aggravent."""
        used = self.b.used_bytes(); pending = self.s.q1("SELECT COALESCE(SUM(a.size),0) s FROM artifacts a LEFT JOIN private_refs r ON r.sha=a.sha AND r.backend='primary' WHERE COALESCE(r.state,'local')<>'verified'")["s"]
        q = self.b.quota; frac = (used + pending + planned_bytes) / q if q else 0
        level = "critique" if frac >= .95 else "eleve" if frac >= .85 else "attention" if frac >= .70 else "normal"
        return {"backend": self.b.name, "quota_bytes": q, "used_bytes": used, "pending_bytes": pending, "planned_bytes": planned_bytes, "fraction": round(frac, 4), "level": level,
                "allow_new_uploads": frac < 1.0, "private_confirmed": self.b.is_private()}

    def public_reference(self, sha):
        """Reference PUBLIQUE d'un artefact prive : identifiant opaque (SHA-256) et rien d'autre (ni URL, ni nom de fichier, ni chemin du depot)."""
        r = self.s.q1("SELECT state FROM private_refs WHERE sha=? AND backend='primary'", (sha,)); return {"sha256": sha, "storage": "prive", "state": r["state"] if r else "local"}

    def releasable(self, sha):
        r = self.s.q1("SELECT state FROM private_refs WHERE sha=? AND backend='primary'", (sha,)); return bool(r and r["state"] == "verified")
