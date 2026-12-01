"""Publication centralisee et securisee des resultats sur GitHub.

- UN SEUL publieur (le coordinateur) : les workers n'ont AUCUN identifiant GitHub.
- Branche dediee orpheline (defaut `ofsi-distributed-results`) : petite (pas l'historique de 280 Mo du depot), clone superficiel -> peu de disque sur le VPS.
- Ajouts seulement, chemins uniques (results/<experience>/<tache>/<issue>_<result_id>.json) : aucun conflit, aucun ecrasement possible.
  Un fichier deja present avec un contenu DIFFERENT n'est jamais remplace (evenement `publish_conflict`).
- Commits groupes (toutes les OFSI_PUBLISH_INTERVAL_S secondes), poussee rapide uniquement ; en cas de refus (branche avancee ailleurs) : fetch + rebase
  (trivial : que des ajouts) puis nouvel essai. Jamais de --force.
- Jeton : GitHub fine-grained PAT limite a CE depot, permission « Contents: read and write » ; transmis par en-tete HTTP a chaque commande, jamais ecrit sur disque.
Claude integre ensuite les resultats utiles dans la PR #1 (branche principale de travail) : la publication automatique n'ecrit JAMAIS sur la branche de la PR."""
import base64, os, re, subprocess, time, pathlib, json, shutil
from . import privacy


class Publisher:
    def __init__(self, store, remote, branch, token, workdir, interval=300, author="ofsi-coordinator <ofsi-coordinator@users.noreply.github.com>"):
        self.s, self.remote, self.branch, self.token, self.dir, self.interval = store, remote, branch, token, pathlib.Path(workdir), interval
        self.author = author; self.gate = privacy.Gate(); self.visibility_fn = None      # injectable (tests) ; None = deduit de l'URL GitHub
        self.last_visibility = None

    def _slug(self):
        m = re.match(r"https://(?:[^@/]+@)?github\.com/([^/]+/[^/.]+)", self.remote or ""); return m.group(1) if m else None

    def check_visibility(self):
        """GitHub : 'public' | 'private' | 'unknown'. Un depot non GitHub (staging) n'est pas verifie. 'unknown' BLOQUE : jamais d'hypothese favorable."""
        fn = self.visibility_fn
        if fn is None:
            slug = self._slug()
            if not slug: return "n/a"
            fn = lambda: privacy.visibility(slug, self.token)
        self.last_visibility = fn(); return self.last_visibility

    def _git(self, *args, check=True):
        cfg = []
        if self.token and self.remote.startswith("https://"):
            cred = base64.b64encode(f"x-access-token:{self.token}".encode()).decode(); cfg = ["-c", f"http.extraHeader=Authorization: Basic {cred}"]
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_AUTHOR_NAME": self.author.split(" <")[0], "GIT_AUTHOR_EMAIL": self.author.split("<")[1].rstrip(">"),
               "GIT_COMMITTER_NAME": self.author.split(" <")[0], "GIT_COMMITTER_EMAIL": self.author.split("<")[1].rstrip(">")}
        r = subprocess.run(["git", *cfg, "-C", str(self.dir), *args], capture_output=True, text=True, env=env, timeout=300)
        if check and r.returncode != 0: raise RuntimeError(f"git {args[0]} : {(r.stderr or r.stdout).strip()[-500:]}".replace(self.token or "\0", "***"))
        return r

    def _ensure_repo(self):
        if not (self.dir / ".git").exists():
            self.dir.mkdir(parents=True, exist_ok=True); self._git("init", "-q"); self._git("remote", "add", "origin", self.remote)
        r = self._git("fetch", "--depth=1", "origin", self.branch, check=False)
        if r.returncode == 0: self._git("checkout", "-q", "-B", self.branch, "FETCH_HEAD")
        else:   # branche absente : creation orpheline
            if self._git("rev-parse", "--verify", "-q", "HEAD", check=False).returncode != 0:
                self._git("checkout", "-q", "--orphan", self.branch)
                (self.dir / "README.md").write_text("# Resultats distribues OpenFront SI\n\nBranche ecrite UNIQUEMENT par le coordinateur (ajouts seulement). "
                                                    "Voir `distributed/README.md` sur la branche principale.\n", encoding="utf-8")
                self._git("add", "README.md"); self._git("commit", "-q", "-m", "Initialisation de la branche des resultats distribues")

    def flush(self):
        rows = self.s.q("SELECT id,path,content FROM publish WHERE status='pending' ORDER BY id LIMIT 500")
        if not rows: return {"published": 0}
        vis = self.check_visibility()
        if vis == "unknown":
            with self.s.tx() as db: self.s.event(db, "publish_blocked", "error", attention=True, why="visibilite du depot GitHub inconnue : aucune publication (aucune hypothese favorable)")
            return {"blocked": "visibilite inconnue"}
        clean = []
        for r in rows:       # porte de publication : tout ce qui ressemble a un secret / chemin local / adresse privee est mis en QUARANTAINE, jamais pousse
            g = self.gate.check(r["path"], r["content"])
            if g["verdict"] == "ok": clean.append(r); continue
            with self.s.tx() as db:
                db.execute("UPDATE publish SET status='quarantined', verdict=?, error=? WHERE id=?", (json.dumps(g["findings"], ensure_ascii=False), "contenu sensible detecte : non publie", r["id"]))
                self.s.event(db, "publish_quarantined", "error", attention=True, path=r["path"], rules=sorted({f["rule"] for f in g["findings"]}), where=[f["where"] for f in g["findings"]][:5])
        rows = clean
        if not rows: return {"published": 0, "quarantined": True}
        try:
            self._ensure_repo(); written, conflicts = [], []
            for r in rows:
                p = self.dir / r["path"]
                if ".." in pathlib.PurePosixPath(r["path"]).parts: conflicts.append((r, "chemin interdit")); continue
                if p.exists():
                    if p.read_text(encoding="utf-8") == r["content"]: written.append(r); continue
                    conflicts.append((r, "fichier existant avec un contenu different (jamais ecrase)")); continue
                p.parent.mkdir(parents=True, exist_ok=True); p.write_text(r["content"], encoding="utf-8"); written.append(r)
            for r, why in conflicts:
                with self.s.tx() as db:
                    db.execute("UPDATE publish SET status='conflict', error=? WHERE id=?", (why, r["id"])); self.s.event(db, "publish_conflict", "warning", attention=True, path=r["path"], why=why)
            if not written: return {"published": 0, "conflicts": len(conflicts)}
            self._git("add", "-A")
            if self._git("diff", "--cached", "--quiet", check=False).returncode != 0:
                exps = sorted({r["path"].split("/")[1] for r in written if r["path"].count("/") >= 2})
                self._git("commit", "-q", "-m", f"Resultats distribues : {len(written)} fichier(s) ({', '.join(exps)[:200]})")
            for attempt in range(4):
                r = self._git("push", "origin", f"HEAD:refs/heads/{self.branch}", check=False)
                if r.returncode == 0: break
                self._git("fetch", "--depth=50", "origin", self.branch, check=False)
                if self._git("rebase", "FETCH_HEAD", check=False).returncode != 0:
                    self._git("rebase", "--abort", check=False); raise RuntimeError("rebase impossible : " + r.stderr[-300:])
                time.sleep(2 ** attempt)
            else: raise RuntimeError("push refuse apres 4 essais")
            sha = self._git("rev-parse", "HEAD").stdout.strip()
            with self.s.tx() as db:
                db.executemany("UPDATE publish SET status='published', commit_sha=? WHERE id=?", [(sha, r["id"]) for r in written])
                self.s.event(db, "new_commit", "success", commit=sha, branch=self.branch, files=len(written))
            return {"published": len(written), "commit": sha, "conflicts": len(conflicts)}
        except Exception as e:
            with self.s.tx() as db: self.s.event(db, "publish_error", "error", attention=True, error=str(e)[:800])
            return {"error": str(e)[:800]}

    def loop(self, stop):
        while not stop.wait(self.interval): self.flush()
