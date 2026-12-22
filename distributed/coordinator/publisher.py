"""Publication centralisee et securisee des resultats sur GitHub.

- UN SEUL publieur (le coordinateur) : les workers n'ont AUCUN identifiant GitHub.
- Branche dediee orpheline (defaut `ofsi-distributed-results`) : petite (pas l'historique de 280 Mo du depot), clone superficiel -> peu de disque sur le VPS.
- Ajouts seulement, chemins uniques (results/<experience>/<tache>/<issue>_<result_id>.json) : aucun conflit, aucun ecrasement possible.
  Un fichier deja present avec un contenu DIFFERENT n'est jamais remplace (evenement `publish_conflict`).
- Commits groupes (toutes les OFSI_PUBLISH_INTERVAL_S secondes), poussee rapide uniquement ; en cas de refus (branche avancee ailleurs) : fetch + rebase
  (trivial : que des ajouts) puis nouvel essai. Jamais de --force.
- Jeton : GitHub fine-grained PAT limite a CE depot, permission « Contents: read and write » ; transmis par en-tete HTTP a chaque commande, jamais ecrit sur disque.
ACK DISTANT VERIFIE (CTRL-11/13) : apres la poussee, on relit le distant (`ls-remote` puis `fetch`) : le SHA du commit doit y exister et chaque fichier doit y etre lisible avec
le contenu attendu AVANT de passer `published`. Etats : pending (local) -> pushed (poussee acceptee) -> published (verifie sur le distant) ; sinon `unverified` (nouvel essai borne
a MAX_VERIFY_ATTEMPTS) puis `failed`. Les autres etats : quarantined, conflict.
Claude integre ensuite les resultats utiles dans la PR #1 (branche principale de travail) : la publication automatique n'ecrit JAMAIS sur la branche de la PR."""
import base64, os, re, subprocess, time, pathlib, json, shutil, threading, urllib.request, urllib.error
from . import privacy


MAX_VERIFY_ATTEMPTS = 5
ARCHIVE_EXT = (".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".whl", ".pt", ".pth", ".bin", ".safetensors", ".onnx", ".sqlite3", ".db")


class Publisher:
    def __init__(self, store, remote, branch, token, workdir, interval=300, author="ofsi-coordinator <ofsi-coordinator@users.noreply.github.com>"):
        self.s, self.remote, self.branch, self.token, self.dir, self.interval = store, remote, branch, token, pathlib.Path(workdir), interval
        self.author = author; self.gate = privacy.Gate(); self.visibility_fn = None      # injectable (tests) ; None = deduit de l'URL GitHub
        self.last_visibility = None; self._lock = threading.Lock(); self.dispatch_event = os.environ.get("OFSI_WIDGET_DISPATCH_EVENT", "ofsi-telemetry"); self._dispatched = 0.0
        self.dispatch_min_s = float(os.environ.get("OFSI_WIDGET_DISPATCH_MIN_S", "900")); self.dispatch_fn = None      # injectable (tests)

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
        cfg = []; extra = {}
        if self.token and self.remote.startswith("https://"):
            # jeton passe par l'ENVIRONNEMENT (GIT_CONFIG_*), jamais dans l'argv : la ligne de commande est lisible par tout compte local (/proc/*/cmdline) (audit)
            cred = base64.b64encode(f"x-access-token:{self.token}".encode()).decode()
            extra = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader", "GIT_CONFIG_VALUE_0": f"Authorization: Basic {cred}"}
        env = {**os.environ, **extra, "GIT_TERMINAL_PROMPT": "0", "GIT_AUTHOR_NAME": self.author.split(" <")[0], "GIT_AUTHOR_EMAIL": self.author.split("<")[1].rstrip(">"),
               "GIT_COMMITTER_NAME": self.author.split(" <")[0], "GIT_COMMITTER_EMAIL": self.author.split("<")[1].rstrip(">")}
        # UTF-8 EXPLICITE : sans cela Windows decode la sortie de git avec la page de code locale (cp1252) et un fichier accentue (telemetrie : « décisions »)
        # n'est jamais relu a l'identique -> `unverified` (CI Windows de la PR #14)
        r = subprocess.run(["git", *cfg, "-C", str(self.dir), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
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

    def verify_remote(self, sha, rows):
        """Preuve independante que la publication est reelle : le SHA est la pointe (ou un ancetre) de la branche DISTANTE et chaque fichier y a le contenu attendu. -> (ok, raison)."""
        r = self._git("ls-remote", "origin", f"refs/heads/{self.branch}", check=False)
        head = r.stdout.split()[0] if r.returncode == 0 and r.stdout.strip() else None
        if not head: return False, "branche absente du distant (ou distant injoignable)"
        if self._git("fetch", "--depth=200", "origin", self.branch, check=False).returncode != 0: return False, "fetch de contrôle impossible"
        if head != sha and self._git("merge-base", "--is-ancestor", sha, "FETCH_HEAD", check=False).returncode != 0: return False, f"commit {sha[:12]} absent du distant"
        for r in rows:
            g = self._git("show", f"FETCH_HEAD:{r['path']}", check=False)
            if g.returncode != 0: return False, f"fichier illisible sur le distant : {r['path']}"
            if g.stdout != r["content"]: return False, f"contenu différent sur le distant : {r['path']}"
        return True, ""

    def _remote_branch_missing(self):
        r = self._git("ls-remote", "origin", f"refs/heads/{self.branch}", check=False); return r.returncode == 0 and not r.stdout.strip()

    def flush(self):
        """Une seule publication a la fois (boucle periodique + declenchement apres chaque instantane de telemetrie) ; un second appel concurrent rend la main sans attendre."""
        if not self._lock.acquire(blocking=False): return {"busy": True}
        try: return self._flush()
        finally: self._lock.release()

    def notify_widget(self, written):
        """Apres un instantane de telemetrie VERIFIE sur le distant : declenche le workflow du widget (repository_dispatch, au plus une fois par `dispatch_min_s`).
        Jamais bloquant ni fatal : l'endpoint public du coordinateur reste la source temps reel, status.json n'est que le repli."""
        if not any(r["path"].endswith("/telemetrie.json") for r in written) or time.time() - self._dispatched < self.dispatch_min_s: return False
        slug = self._slug()
        if not slug and not self.dispatch_fn: return False
        self._dispatched = time.time()
        try:
            if self.dispatch_fn: return bool(self.dispatch_fn(slug, self.dispatch_event))
            req = urllib.request.Request(f"https://api.github.com/repos/{slug}/dispatches", data=json.dumps({"event_type": self.dispatch_event}).encode(), method="POST",
                                         headers={"Accept": "application/vnd.github+json", "User-Agent": "ofsi-coordinator", "Content-Type": "application/json", **({"Authorization": f"Bearer {self.token}"} if self.token else {})})
            with urllib.request.urlopen(req, timeout=15) as r: return r.status in (200, 204)
        except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
            with self.s.tx() as db: self.s.event(db, "widget_dispatch_failed", "warning", why=str(e)[:200].replace(self.token or "\0", "***"))
            return False

    def _flush(self):
        if self._slug() and not self.token:       # depot GitHub sans jeton : la poussee echouerait a chaque essai (une erreur toutes les 5 min) ; un seul evenement par heure, la file reste en attente
            if time.time() - getattr(self, "_warned", 0) > 3600:
                self._warned = time.time()
                with self.s.tx() as db: self.s.event(db, "publish_unconfigured", "warning", attention=True, why="OFSI_GITHUB_TOKEN absent : publication GitHub en attente (la file est conservee)")
            return {"blocked": "jeton GitHub absent"}
        with self.s.tx() as db:       # essais epuises : etat final visible, plus de nouvelle tentative automatique
            for r in db.execute("SELECT id,path FROM publish WHERE status IN ('unverified','pushed') AND attempts>=?", (MAX_VERIFY_ATTEMPTS,)).fetchall():
                db.execute("UPDATE publish SET status='failed' WHERE id=?", (r["id"],)); self.s.event(db, "publish_failed", "error", attention=True, path=r["path"], why="vérification distante impossible après essais bornés")
        rows = self.s.q("SELECT id,path,content,mode FROM publish WHERE status IN ('pending','unverified','pushed') ORDER BY id LIMIT 500")
        if not rows: return {"published": 0}
        vis = self.check_visibility()
        if vis == "unknown":
            with self.s.tx() as db: self.s.event(db, "publish_blocked", "error", attention=True, why="visibilité du dépôt GitHub inconnue : aucune publication (aucune hypothèse favorable)")
            return {"blocked": "visibilite inconnue"}
        clean = []
        for r in rows:       # porte de publication : tout ce qui ressemble a un secret / chemin local / adresse privee est mis en QUARANTAINE, jamais pousse
            g = self.gate.check(r["path"], r["content"])
            if g["verdict"] == "ok": clean.append(r); continue
            if g["verdict"] == "withhold":        # issue de partie d'une experience sans verdict libere : retenu (pas une fuite de secret), repris si l'experience est liberee
                with self.s.tx() as db:
                    db.execute("UPDATE publish SET status='withheld', verdict=?, error=? WHERE id=?", (json.dumps(g["findings"], ensure_ascii=False), "issue de partie : retenu (expérience sans verdict libéré)", r["id"]))
                    self.s.event(db, "publish_withheld", "info", path=r["path"], rules=["game_outcome"])
                continue
            with self.s.tx() as db:
                db.execute("UPDATE publish SET status='quarantined', verdict=?, error=? WHERE id=?", (json.dumps(g["findings"], ensure_ascii=False), "contenu sensible détecté : non publié", r["id"]))
                self.s.event(db, "publish_quarantined", "error", attention=True, path=r["path"], rules=sorted({f["rule"] for f in g["findings"]}), where=[f["where"] for f in g["findings"]][:5])
        rows = clean
        if not rows: return {"published": 0, "quarantined": True}
        try:
            self._ensure_repo(); written, conflicts = [], []
            for r in rows:
                p = self.dir / r["path"]
                if ".." in pathlib.PurePosixPath(r["path"]).parts: conflicts.append((r, "chemin interdit")); continue
                if p.exists():
                    if p.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n") == r["content"]: written.append(r); continue
                    if r.get("mode") != "replace": conflicts.append((r, "fichier existant avec un contenu différent (jamais écrasé)")); continue      # seuls les instantanes de telemetrie se remplacent
                p.parent.mkdir(parents=True, exist_ok=True)
                with open(p, "w", encoding="utf-8", newline="\n") as fh: fh.write(r["content"])          # fins de ligne LF sur toutes les plateformes (pas de CRLF ecrit par Windows)
                written.append(r)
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
                if self._remote_branch_missing() and self._git("rev-parse", "--is-shallow-repository", check=False).stdout.strip() == "true":
                    # le distant a PERDU la branche et notre clone est superficiel : il refuse un historique tronque -> on repart d'un commit racine portant le meme arbre (rien n'est perdu cote fichiers)
                    tree = self._git("rev-parse", "HEAD^{tree}").stdout.strip()
                    root = self._git("commit-tree", tree, "-m", "Reconstitution de la branche des resultats (branche absente du distant)").stdout.strip()
                    self._git("checkout", "-q", "-B", self.branch, root)
                    with self.s.tx() as db: self.s.event(db, "publish_branch_recreated", "warning", attention=True, why="branche distante absente : recréée depuis l'état local")
                    continue
                self._git("fetch", "--depth=50", "origin", self.branch, check=False)
                if self._git("rebase", "FETCH_HEAD", check=False).returncode != 0:
                    self._git("rebase", "--abort", check=False); raise RuntimeError("rebase impossible : " + r.stderr[-300:])
                time.sleep(2 ** attempt)
            else: raise RuntimeError("push refusé après 4 essais")
            sha = self._git("rev-parse", "HEAD").stdout.strip()
            with self.s.tx() as db: db.executemany("UPDATE publish SET status='pushed', commit_sha=? WHERE id=?", [(sha, r["id"]) for r in written])
            ok, why = self.verify_remote(sha, written)
            with self.s.tx() as db:
                if ok:
                    db.executemany("UPDATE publish SET status='published', verified_t=?, error=NULL WHERE id=?", [(time.time(), r["id"]) for r in written])
                    self.s.event(db, "new_commit", "success", commit=sha, branch=self.branch, files=len(written), verified=True)
                else:
                    db.executemany("UPDATE publish SET status='unverified', attempts=attempts+1, error=? WHERE id=?", [(why[:300], r["id"]) for r in written])
                    self.s.event(db, "publish_unverified", "warning", attention=True, commit=sha, why=why[:300], files=len(written))
            if not ok: return {"published": 0, "unverified": len(written), "why": why, "commit": sha}
            self.notify_widget(written)
            return {"published": len(written), "commit": sha, "conflicts": len(conflicts)}
        except Exception as e:
            with self.s.tx() as db: self.s.event(db, "publish_error", "error", attention=True, error=str(e)[:800])
            return {"error": str(e)[:800]}

    def loop(self, stop):
        while not stop.wait(self.interval): self.flush()

    def audit_published(self):
        """CTRL-18 : audit de ce qui est DEJA publie (tous les fichiers de la branche distante) avec la meme porte que la publication. Lecture seule : ne reecrit pas l'historique,
        ne supprime rien, ne change aucune visibilite. Les constats sont signales (evenement d'attention) au proprietaire ; tout secret reellement expose doit etre REVOQUE/tourne
        (supprimer le fichier de Git n'efface pas les clones). Les archives/binaires ne sont pas analysables ici : signales comme `non_scanne`."""
        try:
            self._ensure_repo()
            if self._git("fetch", "--depth=1", "origin", self.branch, check=False).returncode != 0: return {"scanned": 0, "findings": [], "note": "branche distante absente : rien à auditer"}
            names = [n for n in self._git("ls-tree", "-r", "--name-only", "FETCH_HEAD").stdout.split("\n") if n]
            findings, scanned, unscanned = [], 0, []
            for n in names:
                if n.lower().endswith(ARCHIVE_EXT): unscanned.append(n); continue
                g = self._git("show", f"FETCH_HEAD:{n}", check=False)
                if g.returncode != 0: unscanned.append(n); continue
                scanned += 1; v = self.gate.check(n, g.stdout)
                if v["verdict"] != "ok": findings.append({"path": n, "rules": sorted({f["rule"] for f in v["findings"]}), "where": [f["where"] for f in v["findings"]][:5]})
            rep = {"branch": self.branch, "files": len(names), "scanned": scanned, "findings": findings, "unscanned": unscanned,
                   "advice": "aucun nettoyage automatique ; révoquer tout secret exposé, puis décision du propriétaire sur l'historique" if findings else "aucun constat"}
            with self.s.tx() as db: self.s.event(db, "publish_audit", "error" if findings else "success", attention=bool(findings or unscanned), files=len(names), findings=len(findings), unscanned=len(unscanned), paths=[f["path"] for f in findings][:10])
            return rep
        except Exception as e: return {"error": str(e)[:500]}
