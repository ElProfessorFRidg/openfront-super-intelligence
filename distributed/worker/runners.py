"""Executeurs de taches. Le coordinateur n'envoie JAMAIS de commande : seulement un type de tache + des parametres, convertis ici en arguments
par LISTE BLANCHE vers les scripts du projet (dans le bundle signe). Aucun chemin absolu ni '..' n'est accepte dans les parametres.

Contrat commun (celui de ofsi/rl2/ppo2.py) : dossier de run <version>/runs/dist_<tache>/ ; metrics.jsonl (progression) ; ckpt_latest.pt + .sha256 ;
STOP = sauvegarde puis arret propre ; PAUSE = attente. La reprise sur une autre machine part du dernier checkpoint remonte au coordinateur."""
import json, math, os, pathlib, re, signal, subprocess, sys, threading, time, glob

try: from . import games as _G                           # comptage des parties terminees (sortie de la tache) ; absent = pas de comptage
except ImportError: _G = None

SAFE = re.compile(r"^[\w.,:+=@/ -]{0,200}$")


def _safe(v):
    s = str(v)
    if not SAFE.match(s) or ".." in s or s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", s): raise ValueError(f"parametre refuse : {s!r}")
    return s


JSON_PARAMS = {"agent_params", "agent_a_params", "agent_b_params"}          # parametres dont la valeur est un OBJET JSON plat (ex. {"ally_mode":"threats"}) passe tel quel comme UN argument (jamais par un shell)


def _json_arg(v):
    """Objet JSON plat {cle: nombre|texte|booleen|null}, cles alphanumeriques : refuse tout le reste (pas de chemin, pas d'imbrication, pas d'option deguisee)."""
    o = json.loads(v) if isinstance(v, str) else v
    if not isinstance(o, dict) or len(o) > 30: raise ValueError(f"parametre JSON refuse : {str(v)[:80]!r}")
    for k, x in o.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,40}", str(k)) or not (x is None or isinstance(x, (bool, int, float)) or (isinstance(x, str) and len(x) <= 80 and SAFE.match(x) and ".." not in x and not x.startswith(("/", "\\", "-")) and not re.match(r"^[A-Za-z]:", x))):
            raise ValueError(f"parametre JSON refuse : {k}={x!r}")
    return json.dumps(o, separators=(",", ":"), sort_keys=True)


def _args(params, allowed, bools=()):
    out = []
    for k, flag in allowed.items():
        if k in params and params[k] is not None and params[k] != "": out += [flag, _json_arg(params[k]) if k in JSON_PARAMS else _safe(params[k])]
    for k, flag in bools:
        if params.get(k): out.append(flag)
    return out


def mcnemar_exact(b, c):
    n = b + c
    if n == 0: return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def run_name(task):
    """Dossier de run : `dist_<tache>` (historique, mono-slot) ; en multi-slots, `dist_<tache>_<bail>` = un dossier PAR TENTATIVE (deux tentatives de la
    meme tache sur la meme machine, l'une perimee, ne partagent jamais metrics.jsonl, STOP ni checkpoint). La reprise vient du checkpoint du coordinateur."""
    lease = str(task.get("lease_id") or "")
    if (task.get("slots", 1) > 1 or task.get("_isolate")) and re.fullmatch(r"l_[0-9a-f]{4,32}", lease): return f"dist_{task['id']}_{lease[-8:]}"
    return f"dist_{task['id']}"


class Run:
    """Processus d'une tache. `steps` = liste de commandes executees a la suite (paired_eval : deux evaluations)."""

    @property
    def name(self):
        """Nom du dossier de run, toujours derive de la tache (jamais absent, meme pour un objet construit sans __init__)."""
        return getattr(self, "_name", None) or run_name(self.t)

    def __init__(self, task, vdir, python, env, log_path):
        self.t, self.vdir, self.py, self.env, self.log_path = task, pathlib.Path(vdir), python, env, log_path
        self._name = run_name(task); self.rd = self.vdir / "runs" / self.name; self.rd.mkdir(parents=True, exist_ok=True)
        for marker in ("STOP", "PAUSE"):          # marqueur laisse par une suspension precedente SUR CETTE machine : sinon la reprise s'arreterait
            (self.rd / marker).unlink(missing_ok=True)   # aussitot (code 0) et serait comptee comme reussie avec un travail tronque
        self.proc = None; self.steps = []; self.si = 0; self.t0 = time.time(); self.metrics_pos = 0; self.last_ck = None; self.stopping = None
        self.rc = None

    # --- placement des entrees ---
    def place_ckpt(self, src, name, sha):
        """Copie un checkpoint du cache (deja verifie par SHA-256) vers le run + son .sha256 (ofsi/rl2/ckpt.load re-verifie la somme)."""
        import shutil
        dst = self.rd / name; shutil.copyfile(src, dst); (self.rd / (name + ".sha256")).write_text(sha); return dst

    def start(self):
        self.proc = None; self.si = 0
        self._games = _G.Counter(self.t) if _G and _G.script_name(self.t) else None
        try: self._games_pos = os.path.getsize(self.log_path)              # seulement la sortie de CETTE tentative (journal en ajout)
        except OSError: self._games_pos = 0
        self._games_tail = None
        self._next()

    def games(self):
        """Parties TERMINEES par cette tache {done, total, running, t_last_game}, ou None si elle n'en joue pas. Lit seulement la sortie deja produite
        (lignes « [k/N] » d'eval_big, lignes de duel de league) ; jamais l'issue d'une partie. Aucun effet sur la tache."""
        c = getattr(self, "_games", None)
        if c is None: return None
        if c.name in ("eval_big", "league"):
            if self._games_tail is None: self._games_tail = _G.LogTail(self.log_path, self._games_pos)
            from ..common.protocol import open_shared
            c.feed(self._games_tail.read(open_shared))
        return c.snapshot(alive=self.proc is not None and self.proc.returncode is None)

    def _next(self):
        cmd = self.steps[self.si]; self.log = open(self.log_path, "a", encoding="utf-8")
        self.log.write(f"\n=== {time.strftime('%H:%M:%S')} {' '.join(map(str, cmd))}\n"); self.log.flush()
        from ..common.protocol import hidden_kwargs
        # Windows : AUCUNE fenetre (le worker n'a pas de console) + groupe de processus propre ; ailleurs : nouvelle session
        self.proc = subprocess.Popen([str(c) for c in cmd], cwd=self.vdir, stdout=self.log, stderr=subprocess.STDOUT, env=self.env,
                                     **(hidden_kwargs(subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform.startswith("win") else {"start_new_session": True}))

    def poll(self):
        if self.proc is None: return self.rc
        rc = self.proc.poll()
        if rc is None: return None
        self.log.close()
        if rc == 0 and self.si + 1 < len(self.steps) and not self.stopping: self.si += 1; self._next(); return None
        self.rc = rc; self.proc = None; return rc

    def request_stop(self, mode):
        """suspend/requeue/cancel : fichier STOP (le script sauvegarde son checkpoint) ; abort/kill : arret immediat apres un court delai."""
        self.stopping = mode; (self.rd / "STOP").touch()

    def kill(self):
        if self.proc and self.proc.poll() is None:
            try:
                if sys.platform.startswith("win"):      # taskkill /T : tue aussi les moteurs node.exe enfants (CTRL_BREAK echoue sans console : le worker n'en a pas)
                    from ..common.protocol import hidden_kwargs
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True, **hidden_kwargs())
                else: os.killpg(self.proc.pid, signal.SIGTERM); time.sleep(2); os.killpg(self.proc.pid, signal.SIGKILL)
            except (ProcessLookupError, OSError): pass

    def new_metrics(self):
        f = self.rd / "metrics.jsonl"; rows = []
        if f.exists():
            from ..common.protocol import open_shared
            with open_shared(f) as fh:
                fh.seek(self.metrics_pos); data = fh.read(); last_nl = data.rfind(b"\n")
                if last_nl >= 0:
                    for l in data[:last_nl].splitlines():
                        try: rows.append(json.loads(l))
                        except ValueError: pass
                    self.metrics_pos += last_nl + 1
        return rows

    def checkpoint(self, snap_dir):
        """Nouveau checkpoint COMPLET -> copie instantanee (chemin, sha) hors du dossier de la tache, sinon None.
        Le fichier vivant n'est lu qu'UNE fois, le plus vite possible (sous Windows, une lecture concurrente fait echouer le remplacement atomique
        du checkpoint par la tache) ; verification et envoi se font ensuite sur la copie."""
        ck, sh = self.rd / "ckpt_latest.pt", self.rd / "ckpt_latest.pt.sha256"
        if not (ck.exists() and sh.exists()): return None
        sha = sh.read_text().strip()
        if sha == self.last_ck: return None
        import hashlib
        from ..common.protocol import open_shared
        try:
            with open_shared(ck) as f: data = f.read()
        except OSError: return None                                  # remplacement en cours : on reessaiera au prochain heartbeat
        if hashlib.sha256(data).hexdigest() != sha: return None      # ecriture en cours
        snap = pathlib.Path(snap_dir) / sha
        if not snap.exists():
            # nom temporaire UNIQUE : en multi-slots, deux taches peuvent produire au meme moment un checkpoint IDENTIQUE (meme SHA) ;
            # un `.part` commun faisait echouer le renommage du second (FileNotFoundError classe a tort « panne d'environnement »).
            tmp = snap.with_name(f"{sha}.{os.getpid()}.{threading.get_ident()}.part"); tmp.write_bytes(data)
            try: os.replace(tmp, snap)
            except OSError:
                tmp.unlink(missing_ok=True)
                if not snap.exists(): raise                          # vrai probleme ; sinon l'autre ecrivain a deja depose le meme contenu (adresse par contenu)
        return snap, sha                                             # last_ck n'est pose qu'APRES un envoi reussi (worker) : un envoi rate est retente

    # --- spectateur en direct : fichier LIVE = demande active (lue par eval2 --live-dir), live.json = derniere image ; jamais dans le heartbeat ---
    LIVE_MAX = 16384

    def live_set(self, on):
        f = self.rd / "LIVE"
        try:
            if on: f.touch()
            else: f.unlink(missing_ok=True)
        except OSError: pass

    def live_read(self):
        """Derniere image si elle est NOUVELLE depuis la derniere lecture, bornee a LIVE_MAX octets ; sinon None."""
        f = self.rd / "live.json"
        try:
            st = f.stat()
            if st.st_mtime_ns == getattr(self, "_live_m", None) or st.st_size > self.LIVE_MAX: return None
            data = json.loads(f.read_text(encoding="utf-8")); self._live_m = st.st_mtime_ns; return data
        except (OSError, ValueError): return None

    def progress(self, rows): return rows[-1] if rows else {}
    def result(self): return {"summary": f"code {self.rc}"}
    def artifacts(self): return []
    def tail(self, n=60):
        try: return pathlib.Path(self.log_path).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
        except OSError: return []


class Synthetic(Run):
    def build(self, init_path=None, resume=False):
        p = self.t["params"]; cmd = [self.py, "-u", "distributed/worker/synthetic_task.py", "--run", f"runs/{self.name}"]
        cmd += _args(p, {"steps": "--steps", "step_s": "--step-s", "ckpt_every": "--ckpt-every", "fail_at": "--fail-at", "oom_at": "--oom-at", "curve": "--curve", "fail_if_init": "--fail-if-init"})
        if init_path: cmd += ["--init", str(init_path.relative_to(self.vdir))]
        if resume: cmd.append("--resume")
        self.steps = [cmd]

    def result(self):
        rows = [json.loads(l) for l in (self.rd / "metrics.jsonl").read_text().splitlines()] if (self.rd / "metrics.jsonl").exists() else []
        last = rows[-1] if rows else {}; final = last.get("score")
        r = {"summary": f"synthetique : {len(rows)} pas, score final {final}", "final_score": final, "obs_profile": last.get("obs_profile"), "units_done": float(self.t["params"].get("steps", 20)) * float(self.t["params"].get("step_s", 0.2))}
        if self.t["params"].get("champion_if_score") is not None and final is not None and final >= self.t["params"]["champion_if_score"]: r["champion"] = True
        return r


class PPOTrain(Run):
    ALLOWED = {"envs": "--envs", "T": "--T", "max_decisions": "--max-decisions", "seed": "--seed", "ckpt_every": "--ckpt-every", "lr": "--lr", "ent": "--ent",
               "value_warmup": "--value-warmup", "kl_ref": "--kl-ref", "bc_coef": "--bc-coef", "bc_data": "--bc-data", "stage0": "--stage0", "max_steps": "--max-steps",
               "d_model": "--d-model", "layers": "--layers", "heads": "--heads", "ff": "--ff", "selfplay_opp": "--selfplay-opp", "device": "--device", "updates": "--updates", "epochs": "--epochs", "mb": "--mb", "clip": "--clip",
               "gamma": "--gamma", "lam": "--lam", "bc_bs": "--bc-bs",
               "maps": "--maps", "difficulties": "--difficulties", "bots": "--bots", "nations": "--nations"}       # scenario CIBLE (micro-entrainement, cat. 08) : optionnel, absent = curriculum historique

    @staticmethod
    def check_scenario(p):
        """Validation stricte des parametres de scenario (en plus de _safe) ; ppo2.py re-verifie les cartes contre le moteur installe."""
        if not any(p.get(k) not in (None, "") for k in ("maps", "difficulties", "bots", "nations")): return
        if p.get("real"): raise ValueError("scenario cible (maps/difficulties/bots/nations) incompatible avec real")
        if not re.fullmatch(r"[A-Za-z0-9]{1,40}(,[A-Za-z0-9]{1,40}){0,5}", str(p.get("maps") or "")): raise ValueError(f"maps : 1 a 6 cartes alphanumeriques ({p.get('maps')!r})")
        if p.get("difficulties") not in (None, "") and not set(str(p["difficulties"]).split(",")) <= {"Easy", "Medium", "Hard", "Impossible"}: raise ValueError(f"difficulties refusees : {p['difficulties']!r}")
        if p.get("bots") not in (None, "") and (not re.fullmatch(r"\d{1,3}(,\d{1,3}){0,3}", str(p["bots"])) or max(map(int, str(p["bots"]).split(","))) > 400): raise ValueError(f"bots : 1 a 4 entiers 0..400 ({p['bots']!r})")
        if p.get("nations") not in (None, "", "default", "disabled"): raise ValueError(f"nations : default ou disabled ({p['nations']!r})")

    def build(self, init_path=None, resume=False):
        p = self.t["params"]; self.check_scenario(p); cmd = [self.py, "-u", "ofsi/rl2/ppo2.py", "--name", self.name] + _args(p, self.ALLOWED, [("proc_env", "--proc-env"), ("real", "--real")])
        if resume: cmd.append("--resume")
        elif init_path: cmd += ["--init", str(init_path.relative_to(self.vdir))]
        self.steps = [cmd]

    def result(self):
        rows = [json.loads(l) for l in (self.rd / "metrics.jsonl").read_text().splitlines() if l.strip()] if (self.rd / "metrics.jsonl").exists() else []
        last = rows[-1] if rows else {}
        return {"summary": f"PPO : {last.get('update', 0)} MAJ, {last.get('env_steps', 0)} decisions, victoires recentes {last.get('recent200_winrate')}",
                "last": {k: last.get(k) for k in ("update", "env_steps", "recent200_winrate", "recent200_mean_return", "decisions_per_s", "entropy", "approx_kl")},
                "units_done": last.get("env_steps", 0) - (self.t.get("_resume_steps") or 0)}

    def artifacts(self): return [(self.rd / "metrics.jsonl", "metrics")] if (self.rd / "metrics.jsonl").exists() else []


EVAL_ALLOWED = {"per": "--per", "difficulties": "--difficulties", "maps": "--maps", "bots": "--bots", "seed0": "--seed0", "max_steps": "--max-steps",
                "only": "--only", "envs": "--envs", "agent_params": "--agent-params", "trace": "--trace", "nations": "--nations"}


EVAL_MAX_STEPS = 6000          # plafond de SECURITE haut (STR-120) : eval2 coupait a 1500 decisions par defaut ; sur D1, une coupe a 1500 changeait
                               # l'ecart mesure (16 victoires it3 perdues) et une coupe a 600 l'effacait (p = 0,21). Applique si la tache ne fixe pas max_steps.
OUTCOMES = ("win", "loss_winner_other", "dead", "timeout")


def _summ(out):
    d = json.loads(pathlib.Path(out).read_text()); parties = d.get("parties", [])
    return d, {p["cfg"]["_id"]: bool(p["win"]) for p in parties}


def _issue(p):
    """Issue d'une partie d'eval2 (ofsi/rl2/vecenv2.py) : win | loss_winner_other | dead | timeout (partie COUPEE par max_steps) | autre."""
    if p.get("win"): return "win"
    e = p.get("end")
    return e if e in OUTCOMES else "autre"                                     # engine_error, spawn_failed...


def _ends(d): return {p["cfg"]["_id"]: _issue(p) for p in d.get("parties", [])}


def _count(ends, ids=None):
    c = {k: 0 for k in OUTCOMES}
    for i, e in ends.items():
        if ids is None or i in ids: c[e] = c.get(e, 0) + 1
    return c


class Eval(Run):
    def poll(self):
        """Comme Run.poll ; a la fin REUSSIE de chaque etape, compte les parties de son JSON de sortie (longueur de `parties`, aucun champ lu)."""
        si = self.si; rc = super().poll(); c = getattr(self, "_games", None)
        if c is not None and (self.si != si or rc == 0) and si not in getattr(self, "_counted", set()) and si < len(getattr(self, "outs", [])):
            self.__dict__.setdefault("_counted", set()).add(si); c.add(_G.count_parties(self.outs[si][1]))
        if rc is not None and c is not None: c.finished = True
        return rc

    def _agent(self, which, paths):
        a = self.t["params"].get(which, "teacher")
        if isinstance(a, dict): return str(paths[which].relative_to(self.vdir))
        if a not in ("teacher", "random"): raise ValueError("agent : 'teacher', 'random' ou {'sha': ...}")
        return a

    def build(self, init_path=None, resume=False, agent_paths=None):
        p = self.t["params"]; self.outs = []; self.traces = []
        for which in (["agent_a", "agent_b"] if self.t["kind"] == "paired_eval" else ["agent"]):
            # Strategy Studio : parametres PROPRES a chaque agent (`agent_a_params`/`agent_b_params`, JSON plat) ; absents = `agent_params` commun (comportement historique)
            own = p.get(which + "_params") if which != "agent" else None
            q = {**p, "agent_params": own} if own else dict(p)
            if not int(q.get("trace") or 0): q.pop("trace", None)            # --trace 0 = defaut : jamais passe (versions de code anterieures a l'option)
            base = _args(q, EVAL_ALLOWED, [("sample", "--sample")])
            out = f"runs/{self.name}/eval_{which}.json"; self.outs.append((which, self.vdir / out)); tout = f"runs/{self.name}/trace_{which}.json"
            if int(p.get("trace") or 0) > 0: self.traces.append((which, self.vdir / tout))
            if q.get("max_steps") in (None, ""): base += ["--max-steps", str(EVAL_MAX_STEPS)]      # jamais le defaut d'eval2 (1500) : parties coupees
            self.steps.append([self.py, "-u", "ofsi/rl2/eval2.py", "--agent", self._agent(which, agent_paths or {}), "--out", out] + base + (["--trace-out", tout, "--live-dir", f"runs/{self.name}"] if int(p.get("trace") or 0) > 0 else []))

    def result(self):
        if self.t["kind"] == "eval":
            d, wins = _summ(self.outs[0][1]); k = sum(wins.values()); oc = _count(_ends(d))
            warn = f" ; ATTENTION : {oc['timeout']} partie(s) COUPEE(S) (timeout, max_steps) comptee(s) comme non-victoire" if oc["timeout"] else ""
            return {"summary": f"{k}/{len(wins)} victoires" + warn, "n": len(wins), "wins": k, "outcomes": oc, "by_difficulty": d.get("resume"), "units_done": len(wins), "seconds": d.get("secondes")}
        (_, fa), (_, fb) = self.outs; da, A = _summ(fa); db, B = _summ(fb); ids = sorted(set(A) & set(B))
        b = sum(1 for i in ids if B[i] and not A[i]); c = sum(1 for i in ids if A[i] and not B[i])
        EA, EB = _ends(da), _ends(db); oa, ob = _count(EA, set(ids)), _count(EB, set(ids))
        cut = [i for i in ids if EA.get(i) == "timeout" or EB.get(i) == "timeout"]      # paires dont au moins un bras a ete COUPE
        keep = [i for i in ids if i not in cut]; b2 = sum(1 for i in keep if B[i] and not A[i]); c2 = sum(1 for i in keep if A[i] and not B[i])
        warn = (f" ; ATTENTION : parties COUPEES (timeout) A {oa['timeout']}, B {ob['timeout']} ({len(cut)} paire(s)) : comptees comme non-victoires dans ce McNemar ; "
                f"sans ces paires : B seul {b2}, A seul {c2}, p={mcnemar_exact(b2, c2):.3g}") if cut else ""
        return {"summary": f"A {sum(A[i] for i in ids)}/{len(ids)} vs B {sum(B[i] for i in ids)}/{len(ids)} (B seul {b}, A seul {c}, p={mcnemar_exact(b, c):.3g})" + warn,
                "outcomes": {"A": oa, "B": ob}, "paired": {"pairs_with_timeout": len(cut), "n_without_timeout": len(keep), "b_only_without_timeout": b2, "a_only_without_timeout": c2,
                                                           "p_without_timeout": mcnemar_exact(b2, c2)},
                "n": len(ids), "a_wins": sum(A[i] for i in ids), "b_wins": sum(B[i] for i in ids), "b_only": b, "a_only": c, "p": mcnemar_exact(b, c),
                "game_ids_hash": __import__("hashlib").sha256(",".join(map(str, ids)).encode()).hexdigest()[:16], "units_done": 2 * len(ids),
                "by_difficulty": {"A": da.get("resume"), "B": db.get("resume")},
                "agent_params": {"A": da.get("agent_params"), "B": db.get("agent_params")}}        # preuve que chaque agent a recu SES parametres (absent = worker ancien)

    def artifacts(self): return [(p, "eval") for _, p in self.outs if p.exists()] + [(p, "trace") for _, p in getattr(self, "traces", []) if p.exists()]


class Script(Run):
    def build(self, init_path=None, resume=False):
        p = self.t["params"]; allowed = json.loads((self.vdir / "distributed/allowed_scripts.json").read_text())["scripts"]
        if p.get("script") not in allowed: raise ValueError(f"script hors liste blanche : {p.get('script')}")
        self.steps = [[self.py, "-u", p["script"]] + [_safe(x) for x in p.get("args", [])]]

    def result(self): return {"summary": f"script {self.t['params']['script']} termine", "units_done": time.time() - self.t0}

    def artifacts(self):
        out = []
        for g in self.t["params"].get("outputs", []):
            _safe(g)
            for f in sorted(glob.glob(str(self.vdir / g)))[:200]: out.append((pathlib.Path(f), self.t["params"].get("output_kind", "dataset")))
        return out


class SelfTest(Run):
    def build(self, init_path=None, resume=False): self.steps = [[self.py, "-u", "distributed/worker/selftest_task.py"]]

    def result(self):
        try: r = json.loads(self.tail(5)[-1])
        except (ValueError, IndexError): r = {"ok": False}
        return {**r, "summary": f"auto-test {'OK' if r.get('ok') else 'ECHEC'} ({r.get('ticks_per_s', '?')} ticks/s)", "units_done": time.time() - self.t0}


KINDS = {"synthetic": Synthetic, "ppo_train": PPOTrain, "eval": Eval, "paired_eval": Eval, "script": Script, "selftest": SelfTest}
