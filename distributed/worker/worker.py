"""Worker autonome OpenFront SI : se connecte au coordinateur, declare son materiel, demande la meilleure tache, l'execute, remonte progression et
checkpoints, transmet les resultats, recommence. Bibliotheque standard uniquement ; fonctionne sous Windows (paquet portable) et Linux.

Garanties :
- JAMAIS de `git pull` : chaque version de code est un bundle SIGNE, verifie (Ed25519 + SHA-256) puis extrait dans versions/<id>/ ; plusieurs versions
  coexistent ; une tache en cours n'est jamais touchee par une mise a jour.
- Resultat persiste dans outbox/ AVANT envoi (identifiant unique) : une coupure reseau ou une extinction n'en perd aucun, et un renvoi n'est jamais compte deux fois.
- Fichier PAUSE dans le dossier du worker (ou PAUSE_WORKER.bat) : la tache courante sauvegarde son checkpoint et repart sur une autre machine.
- Garde memoire : si la RAM libre passe sous `min_free_ram_gb`, la tache est suspendue proprement (votre PC reste utilisable).
Usage : python -m distributed.worker.worker --config worker.json"""
import argparse, json, os, pathlib, platform, random, shutil, signal, sys, threading, time, traceback, uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common.protocol import Client, HTTPError, sha256_file, check_task_env, system_proxy, PROFILE_KEYS
from distributed.common import bundle as B, slots as SL
from distributed.worker import hw as HW, autostart as AS, profiles as PR, diagnostics as DG, deploy as DEP, agent_update as AU, runtime_remote as RR, remote_cmd as _RC  # noqa: F401 (inclus dans l'EXE)
from distributed.worker.runners import KINDS
from distributed.worker import ckpt_profile as CKP
from distributed.worker import gpu_watch as GW
from distributed.worker import device_check as DC
from distributed.common import device_mode as DM
from distributed.worker import power as PW
from distributed.worker import update_guard as UG

def gpu_visible(env, cuda, windows=None):
    """Un GPU CUDA est-il visible pour un processus lance avec `env` ? Variable absente = tout visible ; "-1" (ou une liste sans indice) = rien ;
    valeur VIDE = rien sous Linux mais TOUT sous Windows (une variable vide y equivaut a une variable absente)."""
    if not cuda or env is None: return False
    windows = sys.platform.startswith("win") if windows is None else windows
    v = env.get("CUDA_VISIBLE_DEVICES")
    if v is None: return True
    v = v.strip()
    if v == "": return windows
    return v.split(",")[0].strip().isdigit()


def used_gpu_of(device, env, cuda):
    """used_gpu du resultat : peripherique REELLEMENT vu par la tache (sonde) s'il est connu, sinon deduit de son environnement. L'ancien calcul
    (`CUDA_VISIBLE_DEVICES != ""`) comptait en GPU une tache masquee par "-1" et en CPU une tache dont le GPU restait visible sous Windows."""
    if device and "non verifie" not in device: return device.startswith("cuda")
    return gpu_visible(env, cuda)


GAMES_EVERY_S = 15                                     # parties terminees : remontees a chaque changement, au plus toutes les 15 s
LIVE_EVERY_S = 10                                       # spectateur en direct : au plus une image toutes les ~10 s
RESTART_EXIT = 75                                      # code de sortie « redemarrez-moi » (le superviseur EXE traitait 0 comme un arret definitif)
AGENT_VERSION = "3.4"                                  # 3.4 : parties terminees comptees par tache (sortie [k/N], fin d eval ; jamais d issue) et remontees (heartbeat, canal instantane) ; gardien de mise a jour independant du nouvel agent (update_guard) ; verrou d instance par configuration et par identite + identifiant de session ; 3.3 : canal de controle instantane (long-polling POST /api/v1/worker/wait : console, activation, pause/arret, ordres de tache en ~1 s ; repli silencieux sur le heartbeat si 404/5xx/reseau), sortie partielle de la console, bridage EcoQoS desactive (Windows) ; mode de calcul par tache (device_mode, PR #9) ; GPU masque par CUDA_VISIBLE_DEVICES=-1 (valeur NON vide : la valeur vide etait sans effet sous Windows) pour TOUTES les taches CPU, historiques comprises, + OFSI_DEVICE lu par les scripts ; sonde du peripherique au demarrage (classe config si un GPU reste visible en CPU) ; used_gpu juste ; materiel : modele exact du processeur, coeurs physiques sous Windows ; 3.2 : arret (fichier STOP) pris en compte pendant les attentes reseau ; 3.1 : surveillance GPU (GPU eteint / en veille / pilote installe apres l installation -> PyTorch CUDA installe en arriere-plan puis bascule automatique) ; 3.0 : console sans motif de porte derobee (pas de Bypass, code sur l entree standard) ; 2.9 : OFSI_FRACS/OFSI_SPAWNFEAT acceptes + profil verifie contre l'arch du checkpoint (classe config) ; 2.8 : console activable depuis l'interface (interrupteur de prod + code secret ; verrou local « never ») ; 2.7 : console a distance (opt-in LOCAL) ; 2.6 : utilisation processeur mesuree sous Windows (jauge « n/d ») ; 2.5 : mode et performances choisis depuis le tableau de bord (limits_want), profil effectif rapporte ; 2.4 : diagnostic du lancement (compte, session, comptes du PC) remonte au tableau de bord ; 2.3 : audit (instance du moteur suit les reparations du runtime, renommages reessayes, verrou des liens, rollback = relance) ; 2.2 : liens du moteur poses APRES le renommage de l'instance (jonctions absolues) ; 2.1 : proxy pour l'installation depuis le tableau de bord, etat reel du demarrage auto ; 2.0 : mise a jour automatique des installations EXE (agent/ superpose), code 75 = redemarrage ; 1.9 : liens npm du moteur sous Windows (jonctions) ; 1.8 : installation du runtime depuis le tableau de bord + statut `system`
DEFAULTS = {"coordinator": "", "enroll_token": "", "name": platform.node()[:32] or "pc", "work_dir": "worker-data", "runtime_root": "", "python": "",
            "public_key": "", "allow_unsigned": False, "allow_remote_commands": False, "proxy": "", "reauth_poll_s": 30, "cafile": None, "heartbeat_s": 15, "poll_s": 20, "instant_control": True, "disable_ecoqos": True, "ckpt_upload_every_s": 120, "cache_gb": 10,
            "keep_versions": 3, "limits": {"max_cores": None, "max_ram_gb": None, "use_gpu": True, "allowed_kinds": None, "max_task_hours": None,
                                           "active_hours": "", "min_free_ram_gb": 1.0}}


_LOG = {"path": None}


def set_log_file(path):
    _LOG["path"] = pathlib.Path(path) if path else None


def log(*a):
    """Journal : console (si elle existe : lancement manuel) ET, seulement si les journaux sont ACTIVES (distributed/common/logpolicy), fichier
    worker-data/worker.log. Par defaut rien n'est ecrit sur le disque. Rotation a 5 Mo."""
    msg = " ".join(str(x) for x in a)
    try: print(time.strftime("%H:%M:%S"), msg, flush=True)
    except Exception: pass                                          # pythonw.exe : pas de console
    p = _LOG["path"]
    if p is None: return
    try:
        if p.exists() and p.stat().st_size > 5 * 2**20: os.replace(p, p.with_suffix(".log.1"))
        with open(p, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + msg + "\n")
    except OSError: pass


class Fatal(Exception): pass


class Worker:
    AGENT = AGENT_VERSION

    def __init__(self, cfg):
        self.cfg = {**DEFAULTS, **cfg, "limits": {**DEFAULTS["limits"], **cfg.get("limits", {})}}
        self.base = pathlib.Path(self.cfg["work_dir"]).resolve()
        for d in ("cache", "versions", "outbox", "logs", "e"): (self.base / d).mkdir(parents=True, exist_ok=True)
        from distributed.common import logpolicy as _LP
        self._lp = _LP
        set_log_file(self.base / "worker.log" if _LP.enabled({**self.cfg, **self.limits()}) else None)   # journal sur disque : seulement si active
        self.state_f = self.base / "state.json"; self.state = json.loads(self.state_f.read_text()) if self.state_f.exists() else {}
        self.runtime = self.cfg["runtime_root"] and str(pathlib.Path(self.cfg["runtime_root"]).resolve())
        self.python = HW.find_python(self.runtime, self.cfg["python"]); self.node = HW.find_node(self.runtime)
        self.routes = self._build_routes(); self.route_i = 0
        self.client = Client(self.cfg["coordinator"], self.state.get("token", ""), self.cfg["cafile"], proxy=self.routes[0]); self.stop_evt = threading.Event()
        self.server_paused = False; self.hw = {}; self.autostart = {}; self.autostart_t = 0.0; self.restarting = False; self._diag_seen = []; self._diag_thread = None; self._au_failed = set(); self.pkg = pathlib.Path(self.cfg.get('_dir') or '.')
        # multi-slots (opt-in) : verrous des ressources partagees entre boucles d'execution (etat, boite d'envoi, versions, cache d'artefacts)
        self._slock = threading.RLock(); self._olock = threading.Lock(); self._vlock = threading.RLock(); self._flock = threading.Lock()
        self.slots = 1; self.active = {}; self._done = 0; self._fatal = None
        self.rt = RR.RemoteInstall(self, logf=log)                         # installation du runtime demandee depuis le tableau de bord
        self.gw = GW.GpuWatch(self, logf=log)                               # GPU apparu apres l'installation (eteint, veille, pilote) : bascule automatique
        self._wake = threading.Condition(); self._wake_gen = 0; self._rclock = threading.RLock(); self.ctl_state = "off"   # canal de controle instantane
        self.prev_session = None                                            # session du processus precedent sur CE dossier (relais, pas un doublon)
        self.instance = uuid.uuid4().hex[:16]                               # session de CE processus : le coordinateur detecte deux sessions simultanees d'une identite
        self._games_push = True                                             # POST /api/v1/worker/games (canal instantane) ; False apres un 404 (coordinateur ancien)

    def _build_routes(self):
        """Routes reseau essayees dans l'ordre : proxy explicite seul ; sinon proxy du systeme (Windows : reglages Internet, PAC, WPAD) puis DERNIER proxy qui a
        fonctionne (indispensable quand le worker demarre en SYSTEM au boot : aucun reglage utilisateur) puis le comportement par defaut d'urllib."""
        p = self.cfg["proxy"]
        if p: return [p]                                   # "none" = connexion directe ; "http://hote:port"
        routes = []
        for cand in (system_proxy(self.cfg["coordinator"]), self.state.get("proxy")):
            if cand and cand not in routes: routes.append(cand)
        routes.append(None)
        if routes[0]: log(f"proxy utilise : {routes[0]}")
        return routes

    def _route_failed(self):
        if len(self.routes) < 2: return
        self.route_i = (self.route_i + 1) % len(self.routes); self.client.set_proxy(self.routes[self.route_i]); log(f"route reseau suivante : {self.routes[self.route_i] or 'par defaut'}")

    def _route_ok(self):
        r = self.routes[self.route_i]
        with self._slock:
            if r and r != "none" and self.state.get("proxy") != r: self.state["proxy"] = r; self.save_state()
            elif not r and self.state.get("proxy"): self.state.pop("proxy", None); self.save_state()      # acces direct qui marche : l'ancien proxy n'a plus lieu d'etre

    def save_state(self):
        with self._slock:
            tmp = self.state_f.with_suffix(".tmp"); tmp.write_text(json.dumps(self.state))
            for i in range(40):                       # Windows : lecture simultanee de state.json (OFSI-Setup status, Manager) -> WinError 5/32 passager
                try: os.replace(tmp, self.state_f); break
                except PermissionError:
                    if i == 39: raise
                    time.sleep(0.05)

    # ------------------------------------------------------------------ tentatives en cours (etat persistant : redemarrage brutal detecte au prochain lancement)
    def _mark(self, task, slot):
        with self._slock:
            if slot is None: self.state["current"] = {"task_id": task["id"], "lease_id": task["lease_id"]}      # mono-slot : format historique
            else: self.state.setdefault("running", {})[task["lease_id"]] = {"task_id": task["id"], "slot": slot}
            self.save_state()

    def _unmark(self, task, slot):
        with self._slock:
            if slot is None: self.state.pop("current", None)
            else:
                (self.state.get("running") or {}).pop(task["lease_id"], None)
                if not self.state.get("running"): self.state.pop("running", None)
            self.save_state()

    def _note_rd(self, task, slot, rd):
        """Dossier de run de la tentative en cours : au redemarrage apres coupure, son checkpoint local (plus recent que le dernier envoye) est sauve."""
        with self._slock:
            e = self.state.get("current") if slot is None else (self.state.get("running") or {}).get(task["lease_id"])
            if isinstance(e, dict) and e.get("lease_id", task["lease_id"]) == task["lease_id"]: e["rd"] = str(rd); self.save_state()

    def rescue_checkpoints(self):
        """Apres une coupure : envoie le dernier checkpoint COMPLET laisse sur le disque par chaque tentative interrompue.
        Retourne [{task_id, lease_id, checkpoint_sha}] pour le coordinateur (qui ne l'accepte que si la tache n'est pas repartie ailleurs)."""
        out = []
        entries = ([self.state["current"]] if isinstance(self.state.get("current"), dict) else []) + \
                  [{**v, "lease_id": k} for k, v in (self.state.get("running") or {}).items() if isinstance(v, dict)]
        for e in entries:
            rd = e.get("rd")
            if not rd or not e.get("task_id") or not e.get("lease_id"): continue
            ck, sh = pathlib.Path(rd) / "ckpt_latest.pt", pathlib.Path(rd) / "ckpt_latest.pt.sha256"
            try:
                if not (ck.exists() and sh.exists()): continue
                want = sh.read_text().strip()
                if sha256_file(ck) != want: log(f"checkpoint local de {e['task_id']} incomplet (coupure pendant l'ecriture) : ignore"); continue
                sha = self.upload(ck, "checkpoint", e["task_id"], "ckpt_latest.pt")
                if sha: out.append({"task_id": e["task_id"], "lease_id": e["lease_id"], "checkpoint_sha": sha}); log(f"checkpoint local de {e['task_id']} sauve apres coupure ({sha[:12]})")
            except Exception as ex: log(f"checkpoint local de {e.get('task_id')} non sauve : {type(ex).__name__}: {ex}")
        return out

    def busy(self): return "current" in self.state or bool(self.state.get("running"))

    # ------------------------------------------------------------------ reseau avec reprise
    def call(self, fn, *a, retries=None, **kw):
        delay, n = 2, 0
        while True:
            try:
                r = fn(*a, **kw); self._route_ok(); return r
            except HTTPError as e:
                if e.code == 407: raise Fatal("le proxy exige une authentification (407) : indiquez un proxy sans authentification dans worker.json (\"proxy\") ou demandez a votre administrateur reseau d'autoriser ce domaine")
                if e.code == 401:
                    if retries is not None: raise                  # en cours de tache : l'appelant abandonne tout de suite (machine revoquee)
                    err = e; log("non autorise : machine revoquee ? Elle reprendra toute seule des qu'elle sera reautorisee dans l'interface (sinon supprimez worker-data\\state.json pour la reenroler)")
                elif e.code in (400, 403, 404, 409, 413): raise
                else: err = e
            except OSError as e:
                err = e; self._route_failed()
            if not (isinstance(err, HTTPError) and err.code == 401): UG.probe(self.base, "reseau")      # mise a jour en attente : le nouvel agent tourne, le coordinateur manque
            n += 1
            if retries is not None and n > retries: raise err
            auth = isinstance(err, HTTPError) and err.code == 401
            if auth: delay = self.cfg["reauth_poll_s"]
            else: log(f"coordinateur injoignable ({type(err).__name__}: {str(err)[:120]}), nouvel essai dans {delay}s")
            if self._wait_or_stop(delay): raise Fatal("arret")
            if not auth: delay = min(delay * 2, 60)

    def _wait_or_stop(self, delay):
        """Attente entre deux essais reseau, interrompue par le fichier STOP (verifie chaque seconde) : sans serveur joignable, un arret demande
        n'attendait plus que le delai de grace du superviseur (180 s) puis un arret force."""
        end = time.time() + delay
        while True:
            if (self.base / "STOP").exists() and not self.stop_evt.is_set():
                self.stopped_on_request = True; log("fichier STOP : arret demande (coordinateur injoignable)"); self.stop_evt.set()
            left = end - time.time()
            if self.stop_evt.wait(max(0.0, min(1.0, left))): return True
            if left <= 1.0: return False

    def enroll(self):
        if self.state.get("token"): return
        if not self.cfg["enroll_token"]: raise Fatal("aucun jeton : renseignez enroll_token (fourni par l'administrateur du coordinateur)")
        while True:
            try: r = self.call(self.client.post, "/api/v1/enroll", {"enroll_token": self.cfg["enroll_token"], "name": self.cfg["name"], "hw": self.hw}); break
            except HTTPError as e:
                if e.code != 403: raise
                log(f"jeton d'enrolement refuse (revoque, epuise ou invalide) : nouvel essai dans {self.cfg['reauth_poll_s']} s ; il suffit de le reautoriser dans l'interface")
                if self.stop_evt.wait(self.cfg["reauth_poll_s"]): raise Fatal("arret")
        self.state.update(worker_id=r["worker_id"], token=r["token"]); self.save_state(); self.client.token = r["token"]
        log(f"machine enregistree : {r['worker_id']}")

    def identity_lock(self):
        """Premier demarrage (identite obtenue a l'enrolement) : prend aussi le verrou d'identite ; deja tenu -> arret propre (code 3)."""
        cfgp = getattr(self, "_cfgp", None)
        if cfgp is None or getattr(self, "_id_locked", False): return
        held = instance_locks(cfgp, self, only_identity=True)
        if isinstance(held, str): log(held); self.stop_evt.set(); raise SystemExit(3)
        self._locks = list(getattr(self, "_locks", None) or []) + held; self._id_locked = True

    def limits(self):
        lim = dict(self.cfg["limits"]); f = self.base / "limits.json"
        if f.exists():
            try: lim.update(json.loads(f.read_text()))
            except ValueError: pass
        return lim

    def hello(self, restarted, rescued=None):
        self._sent_limits = self.limits()
        body = {"hw": self.hw, **self.session_fields(), "restarted": restarted, "limits": self._sent_limits, "autostart": self.check_autostart(True)}
        if rescued: body["rescued"] = rescued
        try: body["deploy"] = DEP.collect(self.base)       # champ optionnel : un coordinateur ancien l'ignore
        except Exception: pass
        try: body["system"] = RR.system_report(self); self.rt.last_system = time.time()     # statut reel (runtime, moteur, GPU/pilote, demarrage auto, lancement)
        except Exception as e: log(f"statut systeme non calcule : {type(e).__name__}")
        UG.probe(self.base, "hello")
        r = self.call(self.client.post, "/api/v1/worker/hello", body)
        self.server_paused = r.get("paused", False); self.apply_autostart(r.get("autostart_want"))
        done = AU.commit(self.base)                                   # le nouvel agent a joint le coordinateur : mise a jour definitive
        if done: log(f"mise a jour de l'agent confirmee ({done.get('from')} -> {AGENT_VERSION})"); self.agent_report("committed", done.get("from"), AGENT_VERSION)
        last = self.base / "agent_update_last.json"
        if last.exists():
            try:
                st = json.loads(last.read_text())
                if st.get("rolled_back") and not st.get("reported"):
                    self.agent_report("rolled_back", st.get("to"), AGENT_VERSION, st.get("why", "")); st["reported"] = time.time(); last.write_text(json.dumps(st, indent=1))
            except (OSError, ValueError): pass

    def agent_report(self, status, frm="", to="", message=""):
        try: self.call(self.client.post, "/api/v1/worker/agent/report", {"status": status, "from": frm or "", "to": to or "", "message": message[:400]}, retries=1)
        except Exception as e: log(f"rapport de mise a jour non transmis : {type(e).__name__}")

    def agent_update(self, req):
        """Commande `agent_update` {version, agent, manifest} : seulement sans tache en cours. Meme verification de signature qu'une tache (prepare_version).
        Retourne True si le nouvel agent est installe (le worker redemarre alors pour le charger)."""
        if not isinstance(req, dict) or self.busy() or self.active or not isinstance(req.get("manifest"), dict): return False
        key = f"{req.get('version')}:{req.get('agent')}"
        if key in self._au_failed: return False
        try:
            vdir = self.prepare_version(req["manifest"])
            rep = AU.update_from(vdir, self.pkg, self.base, sys.executable, log=log)
        except Exception as e:
            self._au_failed.add(key); log(f"mise a jour de l'agent en echec : {type(e).__name__}: {e}"); self.agent_report("failed", AGENT_VERSION, req.get("agent"), f"{type(e).__name__}: {e}"); return False
        if not rep.get("ok") or rep.get("skipped"):
            self._au_failed.add(key); self.agent_report("skipped" if rep.get("ok") else "failed", AGENT_VERSION, req.get("agent"), rep.get("reason", "")); log(f"mise a jour de l'agent : {rep.get('reason')}"); return False
        self.spawn_update_guard()
        self.agent_report("applied", rep["from"], rep["to"]); return True

    def spawn_update_guard(self):
        """Gardien DETACHE (update_guard.py de CET agent, eprouve, copie dans worker-data/agent_guard/) : sans confirmation du nouvel agent dans les
        5 min (import impossible, blocage avant hello, sortie en code 2, lanceur passe en « fatal »...), il restaure l'ancien agent et relance."""
        try:
            frozen = bool(getattr(sys, "frozen", False)); pkg = self.pkg.resolve()
            py = self.python if frozen else sys.executable                    # EXE : l'EXE ne sait pas executer un .py ; le Python du runtime, si.
            if frozen: relaunch = [sys.executable, "start", "--home", str(pkg)]
            elif os.name == "nt" and (pkg / "START_WORKER.bat").is_file(): relaunch = ["cmd.exe", "/c", "start", "OFSI worker", "/min", str(pkg / "START_WORKER.bat")]
            elif (pkg / "start_worker.sh").is_file(): relaunch = ["/bin/sh", str(pkg / "start_worker.sh")]
            else: relaunch = None
            p = UG.spawn_watchdog(self.base, AU.agent_root(self.pkg), py, relaunch=relaunch, relaunch_cwd=str(pkg),
                                  stop_markers=[str(self.base / "STOPPED"), str(pkg / "supervisor" / "manual_stop")], supervisor_dir=str(pkg / "supervisor") if frozen else None)
            log("gardien de mise a jour lance (retour arriere automatique sans confirmation du nouvel agent)" if p else "gardien de mise a jour non lance (pas de Python separe) : garde du superviseur seule")
        except Exception as e: log(f"gardien de mise a jour non lance : {type(e).__name__}: {e}")

    # ------------------------------------------------------------------ demarrage automatique / commandes depuis l'interface
    def session_fields(self):
        """Tracabilite (STR-121) : version de l'agent, session (tiree au demarrage), session precedente de ce dossier, PID, empreinte de l'installation
        (chemin de l'EXE ou du paquet, hache : aucun nom d'utilisateur). Joints au hello, a chaque claim et a chaque resultat."""
        if not hasattr(self, "_install_fp"):
            import hashlib
            where = sys.executable if getattr(sys, "frozen", False) else str(pathlib.Path(__file__).resolve().parents[2])
            self._install_fp = hashlib.sha256(os.path.normcase(where).encode("utf-8", "replace")).hexdigest()[:16]
        return {"agent": AGENT_VERSION, "session": self.instance, "prev_session": self.prev_session, "pid": os.getpid(), "install": self._install_fp}

    def claim_body(self):
        """Corps de claim : `limits` n'est joint que s'il a change depuis le dernier envoi (limits.json modifie sans redemarrage, ex. `slots`) : le coordinateur applique la meme capacite."""
        body = {**self.session_fields(), "live": HW.live(self.base), "autostart": self.check_autostart()}; lim = self.limits()
        with self._slock:
            if lim != getattr(self, "_sent_limits", None): body["limits"] = lim; self._sent_limits = lim
        return body

    def _lim_delta(self):
        """`limits` a joindre a un heartbeat s'il a change (mode modifie depuis le tableau de bord pendant une tache) ; {} sinon."""
        lim = self.limits()
        with self._slock:
            if lim != getattr(self, "_sent_limits", None): self._sent_limits = lim; return {"limits": lim}
        return {}

    def check_autostart(self, force=False):
        if force or not self.autostart or time.time() - self.autostart_t > 300:
            self.autostart = AS.status(self.pkg); self.autostart_t = time.time()
        return self.autostart

    PERF_KEYS = ("profile", "slots", "max_cores", "max_ram_gb", "use_gpu", "max_task_hours", "night_hours", "night_profile", "day_profile", "extreme_optin", "logs")

    def apply_limits_want(self, want):
        """Mode et performances choisis depuis le tableau de bord : fusionnes dans worker-data/limits.json (None = retour au defaut du PC). Sans redemarrage :
        limits() relit le fichier ; les garde-fous mesures (batterie, temperature, charge) peuvent encore REDUIRE le profil (profiles.resolve)."""
        f = self.base / "limits.json"
        try: cur = json.loads(f.read_text()) if f.exists() else {}
        except ValueError: cur = {}
        new = dict(cur)
        for k, v in want.items():
            if k not in self.PERF_KEYS: continue
            if v is None: new.pop(k, None)
            else: new[k] = v
        if new == cur: return False
        tmp = f.with_suffix(".tmp"); tmp.write_text(json.dumps(new, indent=1)); os.replace(tmp, f)
        log("mode / performances modifies depuis le tableau de bord : " + ", ".join(f"{k}={want[k]}" for k in want if k in self.PERF_KEYS))
        set_log_file(self.base / "worker.log" if self._lp.enabled({**self.cfg, **self.limits()}) else None)     # journaux actives/desactives a chaud
        try: self.effective()
        except Exception: pass
        return True

    def apply_autostart(self, want):
        """Etat voulu par l'interface ('on'/'off'), reapplique tant que le coordinateur le redemande ; le resultat est rapporte au prochain appel."""
        if want not in ("on", "off"): return
        cur = self.check_autostart(); on = cur.get("mode") in ("task", "user")
        if on == (want == "on") and cur.get("mode") not in ("error", "unsupported"): return
        log(f"demarrage automatique : {'activation' if want == 'on' else 'desactivation'} demandee depuis l'interface")
        self.autostart = AS.apply(self.pkg, want); self.autostart_t = time.time()
        log(f"demarrage automatique : etat {self.autostart.get('mode')} {self.autostart.get('detail', '')}")

    def on_command(self, r):
        """Commandes du coordinateur (reponses de claim/heartbeat). Retourne True si le worker doit s'arreter (stop/restart)."""
        self.apply_autostart(r.get("autostart_want")); self.start_diagnose(r.get("diagnose"))
        if r.get("runtime_install"): self.rt.start(r["runtime_install"])
        self.rt.maybe_report()
        if isinstance(r.get("limits_want"), dict): self.apply_limits_want(r["limits_want"])
        self.handle_rcmd(r)
        if r.get("agent_update") and self.agent_update(r["agent_update"]):
            self.restarting = True; log("nouvel agent installe : redemarrage du worker pour le charger (~30 s)"); self.stop_evt.set(); return True
        cmd = r.get("command")
        if cmd == "restart": self.restarting = True; log("redemarrage demande depuis l'interface : le lanceur relancera le worker dans ~30 s"); self.stop_evt.set(); return True
        if cmd == "stop": self.stopped_on_request = True; log("arret demande depuis l'interface"); self.stop_evt.set(); return True
        return False

    def handle_rcmd(self, r):
        """Activation de la console et commande a distance : appele par le heartbeat/claim ET par le canal instantane (thread a part), sous verrou.
        Une commande deja vue (identifiant) n'est jamais executee deux fois (RemoteCmd.seen)."""
        with self._rclock:
            if isinstance(r.get("rcmd_enable"), dict):
                from distributed.worker.remote_cmd import set_enabled
                if set_enabled(self, bool(r["rcmd_enable"].get("on")), log):
                    try: self.call(self.client.post, "/api/v1/worker/runtime/system", RR.system_report(self), retries=1)   # etat a jour tout de suite
                    except Exception: pass
            if isinstance(r.get("remote_cmd"), dict):
                if not hasattr(self, "rcmd"):
                    from distributed.worker.remote_cmd import RemoteCmd
                    self.rcmd = RemoteCmd(self, log)
                self.rcmd.start(r["remote_cmd"])

    # ------------------------------------------------------------------ canal de controle instantane (coordinateur : doorbell.py)
    WAIT_S = 25

    def poke(self):
        """Reveille les boucles (attente au repos, pause, heartbeat de tache) : heartbeat/claim immediat."""
        with self._wake: self._wake_gen += 1; self._wake.notify_all()

    def nap(self, seconds):
        """Comme stop_evt.wait(seconds), mais rend aussi la main des qu'un ordre arrive par le canal instantane. True = reveil anticipe (ordre ou arret)."""
        end = time.monotonic() + seconds
        with self._wake:
            g = self._wake_gen
            while self._wake_gen == g and not self.stop_evt.is_set():
                left = end - time.monotonic()
                if left <= 0: return False
                self._wake.wait(min(left, 0.5))
        return True

    def start_control_channel(self):
        if not self.cfg.get("instant_control", True): log("canal de controle instantane desactive (worker.json instant_control=false) : heartbeat seul"); return None
        t = threading.Thread(target=self._control_loop, daemon=True, name="ofsi-control"); t.start(); return t

    def _control_loop(self):
        """Long-polling POST /api/v1/worker/wait (<= 25 s), independant des taches. Jamais bloquant pour le reste : en cas d'echec, le heartbeat
        habituel continue de livrer tous les ordres (repli automatique). 404 = coordinateur ancien ou canal coupe : nouvel essai toutes les 10 min."""
        cli = Client(self.cfg["coordinator"], self.client.token, self.cfg["cafile"], timeout=self.WAIT_S + 20, proxy=self.client.proxy)
        since = None; delay = 5.0; said = ""; quick = 0; wait_s = float(self.WAIT_S)
        def state(st, msg):
            nonlocal said
            self.ctl_state = st
            if said != st: said = st; log(msg)
        while not self.stop_evt.is_set():
            cli.token = self.client.token
            if cli.proxy != self.client.proxy: cli.set_proxy(self.client.proxy)          # meme route reseau que le worker (proxy systeme, dernier proxy qui a marche...)
            t0 = time.monotonic()
            try:
                r = cli.post("/api/v1/worker/wait", {"since": since, "timeout": wait_s, "agent": AGENT_VERSION})
                if not isinstance(r, dict): raise ValueError("reponse non JSON (proxy ?)")
            except HTTPError as e:
                if e.code == 404: state("unsupported", "canal de controle instantane absent du coordinateur : commandes recues par le heartbeat (~15-20 s)"); self.stop_evt.wait(600); continue
                if e.code == 401: self.stop_evt.wait(self.cfg["reauth_poll_s"]); continue
                wait = delay; held = time.monotonic() - t0
                if e.code in (502, 504) and held >= 5: wait_s = max(5.0, min(wait_s, held - 3))       # delai du proxy / de Traefik plus court que l'attente
                if e.code == 503:
                    try: wait = max(delay, float(json.loads(e.body or "{}").get("retry_s", 60)))
                    except (ValueError, AttributeError): wait = max(delay, 60)
                state("fallback", f"canal de controle instantane indisponible (HTTP {e.code}) : heartbeat en attendant"); self.stop_evt.wait(wait); delay = min(delay * 2, 120); continue
            except (OSError, ValueError) as e:
                held = time.monotonic() - t0
                if held >= 5 and held < wait_s + 5: wait_s = max(5.0, min(wait_s, held - 3))   # un proxy coupe les requetes longues : attentes plus courtes ensuite
                state("fallback", f"canal de controle instantane interrompu ({type(e).__name__}) : heartbeat en attendant"); self.stop_evt.wait(delay); delay = min(delay * 2, 120); continue
            delay = 5.0; state("ok", "canal de controle instantane actif : console et ordres recus en ~1 s")
            since = r.get("gen") or since
            try: self.handle_rcmd(r)
            except Exception as e: log(f"canal instantane : commande non traitee ({type(e).__name__}: {e})")
            if r.get("wake"): self.poke()
            useful = "remote_cmd" in r or "rcmd_enable" in r
            quick = quick + 1 if time.monotonic() - t0 < 0.5 and not useful else 0
            if quick >= 3: self.stop_evt.wait(0.5)                          # jamais de boucle serree (au-dela de 3 reponses immediates de suite)

    def effective(self):
        """Profil d'execution effectif (categorie 04) : profil demande (limits.json 'profile') reduit par les garde-fous mesures ; le plafond local prime."""
        eff = PR.resolve(self.limits(), self.hw, PR.sensors()); self.eff_profile = eff
        if eff["reduced"] and eff["reasons"] != getattr(self, "_eff_logged", None): self._eff_logged = eff["reasons"]; log("profil effectif " + eff["profile"] + " : " + " ; ".join(eff["reasons"]))
        return eff

    def start_diagnose(self, reqs):
        """Commande `diagnose` (CTRL-06/07) : diagnostics de la liste fermee de diagnostics.py, executes dans un THREAD A PART (jamais dans la boucle de calcul ni
        de heartbeat). Un seul a la fois ; une demande deja traitee (correlation_id) est ignoree ; le coordinateur redemande si le resultat n'arrive pas."""
        if not isinstance(reqs, list): return
        for req in reqs[:3]:
            cid = str(req.get("correlation_id") or "")
            if not cid or cid in self._diag_seen or (self._diag_thread and self._diag_thread.is_alive()): continue
            self._diag_seen = (self._diag_seen + [cid])[-50:]
            self._diag_thread = threading.Thread(target=self._diagnose, args=(req,), daemon=True); self._diag_thread.start()

    def _diagnose(self, req):
        try:
            ctx = DG.Ctx(self.base, self.runtime or "", self.python, self.node, self.client, busy=self.busy)
            out = DG.run_request(req, ctx); log(f"diagnostic {out['correlation_id']} : " + ", ".join(f"{x['diag']}={x['status']}" for x in out["results"]) + (f" | reparation {out['repair']['action']} : {'faite' if out['repair'].get('done') else 'non faite'}" if out.get("repair") else ""))
            self.call(self.client.post, "/api/v1/worker/diag/result", out, retries=2)
        except Exception as e: log(f"diagnostic {req.get('correlation_id')} en echec : {type(e).__name__}")

    # ------------------------------------------------------------------ pause / horaires
    def locally_paused(self):
        if self.rt.running: return "installation du moteur en cours"     # aucune tache pendant l'installation du runtime (les heartbeats continuent)
        if (self.base / "PAUSE").exists(): return "fichier PAUSE"
        ah = self.limits().get("active_hours") or ""
        if ah:
            a, b = [int(x) for x in ah.split("-")]; h = time.localtime().tm_hour
            inside = (a <= h < b) if a < b else (h >= a or h < b)
            if not inside: return f"hors des heures autorisees ({ah})"
        return ""

    # ------------------------------------------------------------------ artefacts et versions
    def fetch(self, sha):
        with self._flock: return self._fetch(sha)            # multi-slots : deux tentatives ne telechargent jamais le meme .part en meme temps

    def _fetch(self, sha):
        p = self.base / "cache" / sha
        if p.exists() and sha256_file(p) == sha: os.utime(p); return p
        tmp = p.with_suffix(".part"); self.call(self.client.download, f"/api/v1/artifacts/{sha}", str(tmp))
        if sha256_file(tmp) != sha: tmp.unlink(missing_ok=True); raise RuntimeError(f"artefact {sha[:12]} corrompu au telechargement")
        os.replace(tmp, p); return p

    def upload(self, path, kind, task_id, name=None, device=None):
        sha = sha256_file(path)
        from urllib.parse import quote
        extra = f"&device={quote(device, safe='')}" if device else ""      # checkpoint : peripherique reellement utilise (metadonnees de l'artefact)
        for i in range(6):
            try:
                self.call(self.client.put_file, f"/api/v1/artifacts/{sha}?kind={kind}&task={task_id}&name={name or pathlib.Path(path).name}{extra}", str(path), retries=8)
                return sha
            except HTTPError as e:
                if e.code == 507 and i < 5: log("coordinateur plein, nouvel essai d'envoi dans 60 s"); self.stop_evt.wait(60); continue
                raise
        return None

    def prepare_version(self, man):
        with self._vlock: return self._prepare_version(man)  # multi-slots : une seule extraction d'une version a la fois

    def _prepare_version(self, man):
        vid = man["version"]; vdir = self.base / "versions" / vid
        if (vdir / ".ready").exists():
            eng = vdir / "vendor" / "openfront-engine"
            if self.runtime and HW.engine_ok(self.runtime)[0]:
                want = engine_instance(pathlib.Path(self.runtime), vdir)
                cur = os.path.realpath(eng) if os.path.lexists(eng) else ""
                if not (eng / ".inst-v3").exists() or os.path.normcase(cur) != os.path.normcase(os.path.realpath(want)):   # instance v1/v2, absente, ou runtime repare depuis
                    try: link_engine(pathlib.Path(self.runtime), vdir); log(f"version {vid} : moteur re-lie (instance a jour)")
                    except Exception as e: log(f"version {vid} : re-liaison du moteur impossible ({type(e).__name__}: {e})")
            os.utime(vdir / ".ready"); return vdir
        if self.cfg["public_key"]:
            if not B.verify_manifest(man, self.cfg["public_key"]): raise RuntimeError(f"signature INVALIDE pour la version {vid} : refusee")
        elif not self.cfg["allow_unsigned"]: raise RuntimeError("aucune cle publique configuree : versions non signees refusees (public_key dans worker.json)")
        bp = self.base / "cache" / f"bundle_{vid}.tar.gz"
        if not bp.exists() or sha256_file(bp) != man["bundle_sha256"]:
            self.call(self.client.download, f"/api/v1/versions/{vid}/bundle", str(bp))
            if sha256_file(bp) != man["bundle_sha256"]: bp.unlink(missing_ok=True); raise RuntimeError(f"bundle {vid} : SHA-256 different du manifeste signe")
        tmp = vdir.with_name(vid + ".tmp"); shutil.rmtree(tmp, ignore_errors=True); B.safe_extract(bp, tmp)
        if self.runtime and HW.engine_ok(self.runtime)[0]: link_engine(pathlib.Path(self.runtime), tmp)
        (tmp / "version.json").write_text(json.dumps(man, indent=1)); (tmp / ".ready").write_text(time.strftime("%F %T"))
        shutil.rmtree(vdir, ignore_errors=True); _replace_dir(tmp, vdir); log(f"version {vid} installee ({man.get('subject', '')[:60]})")
        return vdir

    def gc(self, keep_vid=None):
        with self._vlock:
            if self.active: return                            # multi-slots : jamais de menage pendant qu'une autre tentative utilise une version
            self._gc(keep_vid)

    def _gc(self, keep_vid=None):
        vs =sorted((p for p in (self.base / "versions").iterdir() if (p / ".ready").exists()), key=lambda p: (p / ".ready").stat().st_mtime, reverse=True)
        for p in vs[self.cfg["keep_versions"]:]:
            if p.name != keep_vid: shutil.rmtree(p, ignore_errors=True)       # le lien vers l'instance du moteur est supprime, pas sa cible
        used = {os.path.realpath(v / "vendor" / "openfront-engine") for v in (self.base / "versions").iterdir()}
        for root in ("e", "engines"):                                   # "engines" = ancien emplacement (chemins trop longs sous Windows)
            if not (self.base / root).is_dir(): continue
            for inst in (self.base / root).iterdir():
                if os.path.realpath(inst) not in used: shutil.rmtree(_lp(inst), ignore_errors=True)   # liens physiques : le moteur du runtime n'est pas touche
        files =sorted((p for p in (self.base / "cache").iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True); tot = 0
        for p in files:
            tot += p.stat().st_size
            if tot > self.cfg["cache_gb"] * 2**30: p.unlink(missing_ok=True)

    # ------------------------------------------------------------------ resultats (boite d'envoi persistante)
    def send_outbox(self):
        with self._olock: return self._send_outbox()          # multi-slots : un seul envoi de la boite a la fois (pas de double unlink)

    def _send_outbox(self):
        for f in sorted((self.base / "outbox").glob("*.json")):
            body = json.loads(f.read_text())
            try:
                r = self.call(self.client.post, "/api/v1/worker/complete", body, retries=3)
                log(f"resultat {body['task_id']} ({body['outcome']}) transmis : {r}"); f.unlink()
            except (OSError, HTTPError) as e:
                if isinstance(e, HTTPError) and e.code == 400: log(f"resultat refuse definitivement : {e}"); f.rename(f.with_suffix(".rejected"))
                else: return False
        return True

    # ------------------------------------------------------------------ execution d'une tache
    def task_env(self, task):
        lim = self.limits(); env = dict(os.environ); eff = self.effective(); cores = str(eff["cores"]); self.eff_profile = eff
        multi = task.get("slots", 1) > 1
        if multi:                                         # multi-slots : les coeurs du profil sont PARTAGES entre emplacements (au moins ceux demandes par la tache)
            share = max(1, eff["cores"] // max(1, self.slots)); want = int((task.get("req") or {}).get("cores", 1) or 1)
            cores = str(max(1, min(eff["cores"], max(share, want))))
        env.update(PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", OMP_NUM_THREADS=cores, MKL_NUM_THREADS=cores, OFSI_TORCH_THREADS=cores, OFSI_DIST_TASK=task["id"],
                   OFSI_AGENT_DIR=str(self.pkg), OFSI_AGENT_RESTART_BY_COMMAND="1")
        if eff["max_ram_gb"]: env["OFSI_MAX_RAM_GB"] = str(eff["max_ram_gb"])          # indicatif pour les taches ; le garde-fou applique reste min_free_ram_gb
        if self.node: env["OFSI_NODE"] = self.node
        for k in PROFILE_KEYS: env.pop(k, None)     # jamais herite de la machine (OFSI_FRACS/OFSI_SPAWNFEAT compris) : seul le profil de la tache compte
        env.update(check_task_env(task.get("env")))                                                # revalide cote worker (VPS non fiable)
        env.pop(DM.ENV, None)                             # OFSI_DEVICE : jamais herite de la machine ; pose ci-dessous d'apres le placement de la tache
        if task.get("device_mode"): return self._mode_env(task, env, eff, multi)
        use_gpu = eff["use_gpu"] and task["params"].get("device", "cpu" if task["kind"] in ("eval", "paired_eval") else "auto") != "cpu"
        if multi:                                         # une seule tache GPU par GPU : indice attribue par l'admission du coordinateur, sinon GPU masque
            gidx = task.get("gpu_index")
            if not use_gpu or gidx is None: use_gpu = False; env["CUDA_VISIBLE_DEVICES"] = DM.CPU_MASK
            else: env["CUDA_VISIBLE_DEVICES"] = str(int(gidx))
        elif not use_gpu: env["CUDA_VISIBLE_DEVICES"] = DM.CPU_MASK          # NON vide : sous Windows "" vaut variable absente (GPU visible, calcul « CPU » fait en bf16 sur la carte)
        if env.get("CUDA_VISIBLE_DEVICES") == DM.CPU_MASK and not use_gpu: env[DM.ENV] = "cpu"      # lu par les scripts (ofsi/rl2/devsel.py) : CPU impose
        return env, use_gpu and bool(self.hw.get("cuda"))

    def _mode_env(self, task, env, eff, multi):
        """Tache a device_mode explicite : le peripherique decide par le coordinateur (task['device']) est applique ici. CPU = GPU MASQUE par une valeur
        NON VIDE (CUDA_VISIBLE_DEVICES=-1 : sous Windows une valeur vide vaut variable absente et laissait le GPU visible), en mono comme en
        multi-emplacements. GPU = indice attribue par l'admission (multi-emplacements) ; en mono-emplacement, l'environnement de la machine est garde."""
        mode = DM.check(task["device_mode"]); dev = task.get("device") or DM.choose(mode, self.hw.get("cuda"), True, True)
        if dev == "gpu" and not eff["use_gpu"]:                      # GPU coupe localement (limits.json / garde-fou du profil) depuis l'attribution
            if mode == "gpu": raise DC.DeviceMismatch("device_mode=gpu mais le GPU est desactive sur ce PC (use_gpu=false ou garde-fou du profil)")
            dev = "cpu"
        if dev == "gpu" and multi and task.get("gpu_index") is None:
            if mode == "gpu": raise DC.DeviceMismatch("device_mode=gpu sans indice de GPU attribue (multi-emplacements)")
            dev = "cpu"
        if dev == "gpu":
            if multi: env["CUDA_VISIBLE_DEVICES"] = str(int(task["gpu_index"]))
            if mode == "gpu": env[DM.ENV] = "gpu"                     # GPU exige : le script refuse de tourner sans CUDA (jamais de repli CPU silencieux)
        else: dev = "cpu"; env["CUDA_VISIBLE_DEVICES"] = DM.CPU_MASK; env[DM.ENV] = "cpu"
        task["_placed"] = dev
        if task["kind"] == "ppo_train": task["params"] = {**task["params"], "device": "cuda" if dev == "gpu" else "cpu"}   # ppo2 --device coherent avec le placement
        return env, dev == "gpu" and bool(self.hw.get("cuda"))

    def check_device(self, task, env, vdir, label):
        """Sonde AVANT le script, avec l'environnement EXACT de la tache : peripherique reellement visible (rapporte au coordinateur), None si la tache
        n'est pas sondee. device_mode explicite : incoherence -> DeviceMismatch (echec `config` sans jouer). Tache historique : information seulement,
        SAUF si le worker y a masque le GPU (OFSI_DEVICE=cpu) et qu'il reste visible : jamais de calcul « CPU » execute en silence sur la carte."""
        if not (task.get("device_mode") or task["kind"] in ("ppo_train", "eval", "paired_eval")): return None
        placed = task.get("_placed") or ("cpu" if env.get(DM.ENV) == "cpu" else None)
        pr = DC.probe(self.python, env, cwd=vdir); device = task["_seen"] = DC.label(pr, placed) or None     # _seen : rapporte meme si la verification echoue
        log(f"{label} : peripherique vu par la tache = {device or 'inconnu'}" + (f" (device_mode={task['device_mode']})" if task.get("device_mode") else ""))
        if task.get("device_mode"): DC.verify(task["device_mode"], placed, pr)
        elif placed == "cpu": DC.verify("cpu", "cpu", pr)
        return device

    def execute(self, task, man, slot=None):
        """Execute UNE tentative. `slot` None = mode historique mono-slot ; sinon numero d'emplacement (multi-slots) : etat, journal, dossier de run et
        heartbeat propres a CETTE tentative (cle = bail)."""
        tid = task["id"]; tag = f"[emplacement {slot}] " if slot is not None else ""
        log(f"{tag}tache {tid} ({task['kind']}, {task['name']}) essai {task['attempt']}")
        self._mark(task, slot); self.active[task["lease_id"]] = tid
        try: return self._execute(task, man, slot, tid, tag)
        finally: self.active.pop(task["lease_id"], None)

    def _execute(self, task, man, slot, tid, tag):
        t0 = time.time(); run = None; uploaded_ck = task.get("resume_sha") or ""; outcome = None; error = ""; rc = None; requeue = False; device = None
        keep_logs = self._lp.enabled({**self.cfg, **self.limits()})
        if keep_logs: logf = self.base / "logs" / (f"{tid}.log" if slot is None else f"{tid}_{str(task['lease_id'])[-8:]}.log")
        else:                                                              # journaux desactives : sortie de la tache dans un fichier TEMPORAIRE, supprime apres l'envoi
            import tempfile
            logf = pathlib.Path(tempfile.gettempdir()) / f"ofsi-{os.getpid()}-{uuid.uuid4().hex[:8]}.log"
        try:
            vdir = self.prepare_version(man); env, used_gpu = self.task_env(task)
            device = self.check_device(task, env, vdir, f"{tag}{tid}")
            run = KINDS[task["kind"]](task, vdir, self.python, env, logf)
            self._note_rd(task, slot, run.rd)
            init_path = None; agent_paths = {}
            for i in task.get("inputs", []):                                   # donnees / modeles d'entree (verifies par SHA-256)
                dst = (vdir / i["path"]).resolve()
                if not str(dst).startswith(str(vdir.resolve())) or ".." in i["path"]: raise ValueError(f"chemin d'entree interdit {i['path']}")
                dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(self.fetch(i["sha"]), dst)
            start_ck = None
            if task.get("resume_sha"): start_ck = run.place_ckpt(self.fetch(task["resume_sha"]), "ckpt_latest.pt", task["resume_sha"]); run.last_ck = task["resume_sha"]
            elif task.get("init_sha"): init_path = start_ck = run.place_ckpt(self.fetch(task["init_sha"]), "init.pt", task["init_sha"])
            if task["kind"] == "ppo_train" and start_ck:               # profil de la tache == architecture du checkpoint ? sinon refus explicite AVANT de lancer
                CKP.check(start_ck, env, "checkpoint de reprise" if task.get("resume_sha") else "checkpoint de depart (init_from)")
            for k in ("agent", "agent_a", "agent_b"):
                if isinstance(task["params"].get(k), dict): agent_paths[k] = run.place_ckpt(self.fetch(task["params"][k]["sha"]), f"{k}.pt", task["params"][k]["sha"])
            if task["kind"] in ("eval", "paired_eval"): run.build(agent_paths=agent_paths)
            else: run.build(init_path=init_path, resume=bool(task.get("resume_sha")))
            log("commande :", " ".join(map(str, run.steps[0])), f"(+{len(run.steps) - 1} etape(s) ensuite)" if len(run.steps) > 1 else "", "| profil :", json.dumps(task.get("env") or {}))
            run.start(); self._unthrottle(run); last_eco = time.time(); hb_gen = self._wake_gen; last_row = {}; last_plog = 0; last_hb = 0; last_ck_up = time.time() if task.get("resume_sha") else 0; pending_rows = []; live_on = False; last_live = 0
            g_last = None; g_sent = 0.0                                       # parties terminees : derniere valeur remontee, heure de l'envoi
            while True:
                rc = run.poll(); done = rc is not None
                if live_on and not done and time.time() - last_live >= LIVE_EVERY_S:      # envoi SEPARE du heartbeat : au plus 1 image / ~10 s, <= 16 Ko, derniere image seulement
                    last_live = time.time(); fr = run.live_read()
                    if fr:
                        try: self.call(self.client.post, "/api/v1/worker/live/frame", {"task_id": tid, "lease_id": task["lease_id"], "live": fr}, retries=0)
                        except Exception as e: log(f"image de direct non envoyee ({e}) : sans consequence")
                gs = self._games_of(run)
                if gs is not None and gs != g_last and time.time() - g_sent >= GAMES_EVERY_S:      # a chaque changement, au plus toutes les 15 s
                    g_sent = time.time(); g_last = gs
                    if not (self.ctl_state == "ok" and self.push_games(task, gs)): hb_gen = -1             # sans canal instantane : heartbeat tout de suite
                rows = run.new_metrics(); pending_rows += rows
                if rows: last_row = rows[-1]
                if not done and time.time() - last_eco >= 20: last_eco = time.time(); self._unthrottle(run)      # moteurs node.exe / python.exe lances depuis
                if done or time.time() - last_hb >= self.cfg["heartbeat_s"] or hb_gen != self._wake_gen:
                    hb_gen = self._wake_gen
                    ck_sha = ""
                    ck = run.checkpoint(self.base / "cache") if (done or time.time() - last_ck_up >= self.cfg["ckpt_upload_every_s"]) else None
                    if ck:
                        # checkpoint FINAL : quelques essais avant de conclure (sinon la tache serait acceptee avec un checkpoint perime)
                        for k in range(4 if done else 1):
                            try:
                                ck_sha = self.upload(ck[0], "checkpoint", tid, "ckpt_latest.pt", device=device) or ""
                                if ck_sha: uploaded_ck = ck_sha; run.last_ck = ck[1]
                                last_ck_up = time.time(); break
                            except Exception as e:
                                log(f"envoi du checkpoint {'final ' if done else ''}differe : {e}")
                                if done and k < 3: time.sleep(2 ** k)
                    if done: break
                    prog = {k: v for k, v in (pending_rows[-1] if pending_rows else {}).items() if not isinstance(v, (list, dict))}
                    if prog: prog["step"] = prog.get("update", prog.get("step", 0))
                    if prog and time.time() - last_plog > 30:
                        last_plog = time.time(); log(f"{tid} :", ", ".join(f"{k}={round(v, 4) if isinstance(v, float) else v}" for k, v in list(prog.items())[:7]))
                    body = {"task_id": tid, "lease_id": task["lease_id"], "progress": prog, "metrics": [{k: v for k, v in r.items() if not isinstance(v, (list, dict))} for r in pending_rows[-50:]],
                            "checkpoint_sha": ck_sha, "session": self.instance, "live": HW.live(self.base), "autostart": self.check_autostart(), **self._lim_delta(), **({"device": device} if device else {}), **({"games": gs} if gs is not None else {})}
                    if gs is not None: g_last = gs; g_sent = time.time()
                    try:
                        r = self.call(self.client.post, "/api/v1/worker/heartbeat", body, retries=2); pending_rows = []; last_hb = time.time()
                        cmd = r.get("task_command") or ""
                        if cmd and not run.stopping:
                            log(f"commande du coordinateur pour {tid} : {cmd} {r.get('reason', '')}"); run.request_stop(cmd)
                            if cmd == "abort": run.kill()
                        lv = (r.get("live_view") or {}).get("task_id") == tid
                        if lv != live_on: live_on = lv; run.live_set(lv)             # demande « regarder en direct » active (ou levee) pour CETTE tache
                        if r.get("command") == "pause": self.server_paused = True
                        self.on_command(r)
                    except (OSError, HTTPError) as e:
                        last_hb = time.time()
                        if isinstance(e, HTTPError) and e.code == 401 and not run.stopping:
                            log(f"machine revoquee pendant {tid} : tache abandonnee (le coordinateur l'a deja reattribuee)"); run.request_stop("abort"); run.kill()
                        else: log(f"heartbeat en echec ({e}) : la tache continue, le resultat sera transmis plus tard")
                    why = self.locally_paused() or ("pause demandee par le coordinateur" if self.server_paused else "") or ("fichier STOP" if (self.base / "STOP").exists() else "")
                    if (why or self.stop_evt.is_set()) and not run.stopping: log(f"suspension de {tid} : {why or 'arret du worker'}"); run.request_stop("requeue")
                    free = HW.ram_gb()[1]
                    if free < self.limits().get("min_free_ram_gb", 1.0) and not run.stopping:
                        log(f"RAM libre {free} Go < seuil : suspension de {tid}"); run.request_stop("requeue"); error = f"suspendue : RAM libre {free} Go"
                if run.stopping and time.time() - getattr(run, "_stop_t", time.time()) > 600: run.kill()
                if run.stopping and not hasattr(run, "_stop_t"): run._stop_t = time.time()
                time.sleep(0.5)
            if run.stopping == "abort":
                log(f"{tag}{tid} abandonnee (bail perdu ou machine revoquee)"); self._unmark(task, slot)
                if slot is not None: shutil.rmtree(run.rd, ignore_errors=True)        # dossier propre a cette tentative perimee
                return
            if rc == 0 and run.stopping in ("suspend", "requeue"): outcome = "suspended"; requeue = run.stopping == "requeue"
            elif run.stopping == "cancel": outcome = "cancelled"
            elif rc == 0: outcome = "succeeded"
            else: outcome = "failed"; error = "\n".join(run.tail(80))
        except Fatal: raise
        except (CKP.ProfileMismatch, DC.DeviceMismatch) as e:            # erreur de configuration : classe « config », pas de reprise a l'identique
            device = device or task.get("_seen"); outcome = "failed"; error = f"{type(e).__name__}: {e}"; rc = -1; env_err = "config"; log(f"{tag}{tid} refusee avant lancement : {e}")
        except Exception as e:
            outcome = "failed"; error = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-2000:]}"; rc = rc if rc is not None else -1
            if run and run.proc: run.kill()
            env_err = isinstance(e, (RuntimeError, ValueError, OSError))
        else: env_err = False
        result, arts = None, []
        if outcome == "succeeded":
            try:
                result = run.result()
                if device and isinstance(result, dict): result["device"] = device
                for p, kind in run.artifacts(): arts.append({"sha": self.upload(p, kind, tid, p.name), "kind": kind, "name": p.name, "size": p.stat().st_size})
            except Exception as e: outcome, error = "failed", f"collecte du resultat impossible : {e}\n" + "\n".join(run.tail(40))
        if not keep_logs:
            try: logf.unlink(missing_ok=True)                            # l'erreur (fin de sortie) est deja lue : rien ne reste sur le disque
            except OSError: pass
        body = {"task_id": tid, "lease_id": task["lease_id"], "result_id": "r_" + uuid.uuid4().hex[:16], "outcome": outcome, "result": result, "error": error[-6000:],
                "exit_code": rc, "error_class": env_err if isinstance(env_err, str) else ("env" if env_err else ""), "checkpoint_sha": uploaded_ck, "artifacts": arts, "elapsed_s": round(time.time() - t0, 1),
                "used_gpu": used_gpu_of(device, run.env if run else None, self.hw.get("cuda")), "requeue": requeue,
                "metrics_tail": [{k: v for k, v in r.items() if not isinstance(v, (list, dict))} for r in (run.new_metrics() if run else [])][-20:]}
        fg = self._games_of(run)
        if fg is not None: body["games"] = {**fg, "running": 0}                  # dernier compte (rien ne se perd entre deux heartbeats)
        final = {k: v for k, v in (locals().get("last_row") or {}).items() if not isinstance(v, (list, dict))}
        if final: final["step"] = final.get("update", final.get("step", 0)); body["progress"] = final       # derniere progression REELLE (et non celle du dernier heartbeat)
        if device: body["device"] = device
        body.update(self.session_fields())                                 # tracabilite du resultat (STR-121)
        if device: body["calcul"] = {"device": device.split(" ")[0], **({"dtype": "fp32"} if device == "cpu" else {})}
        (self.base / "outbox" / f"{body['result_id']}.json").write_text(json.dumps(body))
        self._unmark(task, slot); self.send_outbox()
        if outcome == "succeeded" and run: shutil.rmtree(run.rd, ignore_errors=True)              # disque : les sorties sont sur le coordinateur
        elif slot is not None and run and outcome in ("suspended", "cancelled"): shutil.rmtree(run.rd, ignore_errors=True)   # multi-slots : dossier PAR tentative ; la reprise part du checkpoint du coordinateur
        log(f"{tag}tache {tid} : {outcome}" + (f" ({(result or {}).get('summary', '')})" if result else ""))

    @staticmethod
    def _games_of(run):
        try: return run.games() if run is not None and hasattr(run, "games") else None
        except Exception: return None                                     # le comptage ne doit jamais gener la tache

    def push_games(self, task, gs):
        """Parties terminees par le canal instantane (POST /api/v1/worker/games, leger). False si indisponible (404 = coordinateur ancien : plus essaye)."""
        if not self._games_push: return False
        try:
            self.call(self.client.post, "/api/v1/worker/games", {"games": [{"task_id": task["id"], "lease_id": task["lease_id"], **gs}]}, retries=0); return True
        except HTTPError as e:
            if e.code == 404: self._games_push = False
            return False
        except Exception: return False

    def _unthrottle(self, run):
        """Windows : retire le bridage d'energie EcoQoS de l'arbre de processus de la tache (moteurs lances en arriere-plan bridees a ~1/3 de coeur
        mesure sur Core Ultra 7 155H). Sans droits admin ; sans effet hors Windows ou si desactive (worker.json disable_ecoqos=false)."""
        if not self.cfg.get("disable_ecoqos", True): return
        try:
            pid = getattr(getattr(run, "proc", None), "pid", None)
            if pid: PW.unthrottle_tree(pid)
        except Exception: pass

    def _watch_stop_file(self):
        while not self.stop_evt.is_set():
            if (self.base / "STOP").exists(): self.stopped_on_request = True; log("fichier STOP : arret demande"); self.stop_evt.set(); return
            time.sleep(1)

    # ------------------------------------------------------------------ boucle principale
    def run(self, once=False, max_tasks=None):
        if self.cfg.get("disable_ecoqos", True):
            try:
                if PW.unthrottle_self(): log("bridage d'energie Windows (EcoQoS) desactive pour le worker et ses taches")
            except Exception: pass
        self.hw = HW.detect(self.base, self.runtime, self.cfg["python"]); self.hw["agent"] = AGENT_VERSION
        background = sys.stdout is None or os.path.basename(sys.executable).lower() == "pythonw.exe" or bool(os.environ.get("OFSI_NONINTERACTIVE"))
        log(f"mode : {'arriere-plan, sans fenetre' if background else 'console (lancement manuel)'} | journaux : {('ACTIVES (' + str(self.base / 'worker.log') + ', ' + str(self.base / 'logs') + ')') if _LOG['path'] else 'desactives (rien ecrit sur le disque ; activer : logs=true)'} | demarrage a {time.strftime('%F %T')}")
        log(f"materiel : {self.hw.get('cpu_model')} | {self.hw['cores']} coeurs | {self.hw['ram_gb']} Go | GPU {[g['name'] for g in self.hw['gpus']] or 'aucun'} | "
            f"moteur {'OK' if self.hw['engine'] else 'ABSENT (' + self.hw.get('engine_error', '') + ')'} | torch {self.hw.get('torch_version', 'absent')}")
        for stale in ("STOP", "STOPPED"): (self.base / stale).unlink(missing_ok=True)       # reliquat d'un arret precedent : ne doit pas arreter ce demarrage
        self.stopped_on_request = False
        threading.Thread(target=self._watch_stop_file, daemon=True).start()               # STOP honore aussi pendant une attente reseau (superviseur EXE, STOP_WORKER.bat)
        self.enroll(); self.identity_lock(); restarted = self.busy()
        rescued = []
        if restarted:
            try: rescued = self.rescue_checkpoints()
            except Exception as e: log(f"sauvegarde des checkpoints locaux impossible : {type(e).__name__}")
        self.hello(restarted, rescued)
        if restarted:
            log("redemarrage apres interruption : le coordinateur reattribue la ou les taches depuis leur dernier checkpoint")
            with self._slock: self.state.pop("current", None); self.state.pop("running", None); self.save_state()
        self.start_control_channel()
        self.send_outbox(); done = 0; idle_logged = ""
        if not once: self.gw.start()
        self.slots = self.slot_limit()
        if self.slots > 1: return self._run_multi(once, max_tasks)
        while not self.stop_evt.is_set():
            if (self.base / "STOP").exists(): (self.base / "STOP").unlink(); self.stopped_on_request = True; log("fichier STOP : arret demande"); break
            if not once and not self.busy() and self.slot_limit() > 1:       # limits.json a change (slots > 1) sans redemarrage : bascule en multi-slots entre deux taches
                self.slots = self.slot_limit(); log("limits.json : plusieurs emplacements demandes, passage en multi-slots sans redemarrage"); return self._run_multi(once, max_tasks)
            why = self.locally_paused()
            if why or self.server_paused:
                if idle_logged != why: log(f"en pause : {why or 'demandee par le coordinateur'}"); idle_logged = why
                try:
                    r = self.call(self.client.post, "/api/v1/worker/heartbeat", {"session": self.instance, "live": HW.live(self.base), "autostart": self.check_autostart(), **self._lim_delta()}, retries=1)
                    self.server_paused = r.get("command") == "pause"
                    if self.on_command(r): break
                except (OSError, HTTPError): pass
                self.nap(self.cfg["poll_s"]); continue
            self.send_outbox()
            r = self.call(self.client.post, "/api/v1/worker/claim", self.claim_body())
            if not r.get("task"):
                if r.get("reason") == "machine en pause": self.server_paused = True
                if self.on_command(r): break
                if idle_logged != r.get("reason"): log(f"aucune tache : {r.get('reason')}"); idle_logged = r.get("reason")
                if once: break
                self.nap(self.cfg["poll_s"] * (0.8 + 0.4 * random.random())); continue
            idle_logged = ""; log(f"decision du coordinateur : {r.get('decision')}")
            self.execute(r["task"], r["version"]); done += 1; self.gc()
            if max_tasks and done >= max_tasks: break
        self._stopped()

    def _stopped(self):
        if self.restarting: log("worker arrete pour redemarrage")       # pas de STOPPED : le lanceur (.bat) relance
        elif self.stop_evt.is_set() or self.stopped_on_request: (self.base / "STOPPED").touch()      # dit au lanceur (.bat) de NE PAS redemarrer le worker
        log("worker arrete")

    # ------------------------------------------------------------------ multi-slots (opt-in : limits.json "slots" > 1)
    def slot_limit(self):
        """Emplacements utilisables MAINTENANT : demande de limits.json plafonnee par le profil EFFECTIF (garde-fous batterie/temperature/charge compris),
        les coeurs et la RAM (common/slots.py, meme regle que l'admission du coordinateur). 1 = mode historique."""
        lim = self.limits()
        if SL.requested(lim) <= 1: return 1
        eff = self.effective(); ram = eff.get("max_ram_gb") or self.hw.get("ram_gb")
        return SL.slot_cap(lim, eff["cores"], ram, profile=eff["profile"])

    def _run_multi(self, once, max_tasks):
        """N boucles d'execution independantes (un thread de controle par emplacement, chacun avec son bail, son heartbeat, son dossier de run) ; ce thread-ci
        ne fait que surveiller STOP/pause et interroger le coordinateur quand plus aucune tache ne tourne. STOP, pause et arret suspendent TOUTES les taches
        (checkpoint de chacune, remise en file)."""
        log(f"multi-slots : {self.slots} emplacements (opt-in limits.json \"slots\")")
        threads = {}; last_hb = 0.0; last_adj = 0.0; idle_logged = ""; hb_gen = self._wake_gen
        def spawn(n):
            for i in range(n):
                if i not in threads or not threads[i].is_alive():
                    threads[i] = threading.Thread(target=self._slot_main, args=(i, once, max_tasks), daemon=True, name=f"slot{i}"); threads[i].start()
        spawn(self.slots)
        while any(t.is_alive() for t in threads.values()):
            if not self.stop_evt.is_set() and not once and time.time() - last_adj >= 2:
                last_adj = time.time()                                          # `slots` modifie dans limits.json (ou garde-fou du profil) : on relit sans redemarrer
                try: want = self.slot_limit()
                except Exception: want = self.slots
                if want != self.slots:
                    log(f"multi-slots : {self.slots} -> {want} emplacement(s) (limites relues ; un emplacement en trop s'arrete APRES sa tache en cours)"); self.slots = want
                if not (max_tasks and self._done >= max_tasks): spawn(self.slots)
            if not self.stop_evt.is_set():
                if (self.base / "STOP").exists(): self.stopped_on_request = True; log("fichier STOP : arret demande (toutes les taches sont suspendues)"); self.stop_evt.set()
                why = self.locally_paused()
                if (why or self.server_paused) and not self.active:
                    if idle_logged != why: log(f"en pause : {why or 'demandee par le coordinateur'}"); idle_logged = why
                    if time.time() - last_hb >= self.cfg["poll_s"] or hb_gen != self._wake_gen:
                        last_hb = time.time(); hb_gen = self._wake_gen
                        try:
                            r = self.call(self.client.post, "/api/v1/worker/heartbeat", {"session": self.instance, "live": HW.live(self.base), "autostart": self.check_autostart(), **self._lim_delta()}, retries=1)
                            self.server_paused = r.get("command") == "pause"; self.on_command(r)
                        except (OSError, HTTPError, Fatal): pass
                else: idle_logged = ""
            for t in list(threads.values()): t.join(0.25 / max(1, len(threads)))
        if (self.base / "STOP").exists(): (self.base / "STOP").unlink(missing_ok=True)
        if self._fatal: raise self._fatal
        self._stopped()

    def _slot_main(self, i, once, max_tasks):
        try: self._slot_loop(i, once, max_tasks)
        except Fatal as e:
            if str(e) != "arret": self._fatal = e; self.stop_evt.set()
        except Exception:
            log(f"[emplacement {i}] erreur inattendue :\n" + traceback.format_exc()); self.stop_evt.set()

    def _slot_loop(self, i, once, max_tasks):
        idle_logged = ""; tag = f"[emplacement {i}] "
        if i: self.stop_evt.wait(0.3 * i)                                       # decale les premieres demandes (journal lisible)
        while not self.stop_evt.is_set():
            if max_tasks and self._done >= max_tasks: break
            if i and i >= self.slot_limit() and not once:
                log(f"{tag}emplacement retire (limites relues) : arret apres la tache en cours"); break   # on n'est ici qu'entre deux taches : aucun calcul coupe
            if self.locally_paused() or self.server_paused or (self.base / "STOP").exists() or i >= self.slot_limit():
                self.nap(min(self.cfg["poll_s"], 2)); continue
            self.send_outbox()
            r = self.call(self.client.post, "/api/v1/worker/claim", self.claim_body())
            if not r.get("task"):
                if r.get("reason") == "machine en pause": self.server_paused = True
                if self.on_command(r): break
                if idle_logged != r.get("reason"): log(f"{tag}aucune tache : {r.get('reason')}"); idle_logged = r.get("reason")
                if once: break
                self.nap(self.cfg["poll_s"] * (0.8 + 0.4 * random.random())); continue
            idle_logged = ""; log(f"{tag}decision du coordinateur : {r.get('decision')}")
            task = r["task"]
            task["_isolate"] = True                                           # dossier de run par tentative meme si le coordinateur ne gere qu'un emplacement
            self.execute(task, r["version"], slot=i)
            with self._slock: self._done += 1
            self.gc()


def acquire_lock(path):
    """Une seule instance par dossier (demarrage automatique + double-clic, plusieurs sessions Windows). Retourne le fichier verrouille (a garder ouvert) ou None.
    Les scripts STOP/STATUS detectent « worker en cours » en essayant d'ouvrir ce fichier en exclusivite (impossible tant qu'il est tenu)."""
    f = open(path, "a+")
    try:
        f.seek(0)
        if os.name == "nt":
            import msvcrt; msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close(); return None


def instance_keys(cfgp, w):
    """Cles d'instance unique, INDEPENDANTES du dossier de donnees : fichier de configuration (chemin reel) et identite (coordinateur + machine).
    Constat du 2026-12-17 : 4 workers (4 OFSI-Setup.exe differents, meme worker.json, meme identite w_...) tournaient en meme temps."""
    import hashlib
    cp = str(pathlib.Path(cfgp).resolve()); cp = cp.lower() if os.name == "nt" else cp
    keys = {"configuration " + cp: "cfg-" + hashlib.sha256(cp.encode()).hexdigest()[:24]}
    ident = w.state.get("worker_id")
    if ident:
        k = (str(w.cfg.get("coordinator") or "").rstrip("/").lower() + "|" + str(ident))
        keys["identite " + str(ident)] = "id-" + hashlib.sha256(k.encode()).hexdigest()[:24]
    return keys


def instance_locks(cfgp, w, lock_dir=None, only_identity=False):
    """Prend les verrous d'instance (dossier temporaire du compte, partage par tous les EXE et lanceurs). Retourne la liste des fichiers tenus (a garder
    ouverts) ou un message d'erreur clair si l'un est deja tenu par un autre worker."""
    import tempfile
    d = pathlib.Path(lock_dir or os.environ.get("OFSI_INSTANCE_LOCK_DIR") or tempfile.gettempdir()) / "ofsi-worker-locks"
    try: d.mkdir(parents=True, exist_ok=True)
    except OSError: return []
    held = []
    for what, name in instance_keys(cfgp, w).items():
        if only_identity and not what.startswith("identite"): continue
        try: f = acquire_lock(d / (name + ".lock"))
        except OSError: continue                                                # dossier temporaire inutilisable : verrou du dossier de donnees seul
        if f is None:
            for x in held: x.close()
            return (f"un autre worker tourne deja avec la meme {what.split(' ')[0]} ({what.split(' ', 1)[1]}) : celui-ci s'arrete. "
                    "Un seul worker par identite : arreter l'autre (OFSI-Setup stop, STOP_WORKER.bat) ou fermer sa fenetre")
        held.append(f)
    return held


def extended_path(p, nt=None):
    """Chemin etendu Windows (\\\\?\\) : leve la limite de 260 caracteres pour creer/lier/copier. Hors Windows : inchange. `nt` : forcer le mode (tests)."""
    import ntpath
    p = str(p); nt = (os.name == "nt") if nt is None else nt
    if not nt or p.startswith("\\\\?\\"): return p
    p = ntpath.abspath(p)
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def _lp(p): return extended_path(p)


def _engine_fs_path(path):
    """Alias conserve (test d'integration du proprietaire du PC) : chemin etendu Windows sous forme de pathlib.Path ; inchange hors Windows."""
    return pathlib.Path(extended_path(path))


def engine_instance(runtime, vdir):
    """Dossier de l'instance du moteur pour cette version : empreinte du moteur du runtime (chemin + DATE de son installation npm : une reparation ou
    reinstallation du runtime donne une NOUVELLE instance, sinon l'ancienne, faite de liens physiques vers les anciens fichiers, restait utilisee) + adaptateur."""
    import hashlib
    src = runtime / "vendor" / "openfront-engine"; h = hashlib.sha256(b"inst-v3:" + str(src.resolve()).encode())   # v3 : instances v1/v2 (liens npm casses sous Windows) jamais reutilisees
    for marker in ("node_modules/.package-lock.json", "package-lock.json", "package.json"):
        try: h.update(f"{marker}:{(src / marker).stat().st_mtime_ns}".encode())
        except OSError: pass
    for f in sorted((vdir / "adapter").rglob("*")) if (vdir / "adapter").is_dir() else []:
        if f.is_file(): h.update(f.relative_to(vdir).as_posix().encode() + f.read_bytes())
    return vdir.parents[1] / "e" / h.hexdigest()[:10]


def _replace_dir(src, dst, tries=40):
    """os.replace d'un dossier tout juste ecrit : sous Windows, Defender / l'indexeur tiennent brievement des fichiers ouverts (WinError 5/32) -> on reessaie."""
    for i in range(tries):
        try: os.replace(src, dst); return
        except PermissionError:
            if i == tries - 1: raise
            time.sleep(0.25 + 0.05 * i)


def link_engine(runtime, vdir):
    """vdir/vendor/openfront-engine -> instance du moteur propre a l'ADAPTATEUR de cette version (e/<empreinte>/).
    Instance = arbre de LIENS PHYSIQUES vers le moteur du runtime (aucun espace disque supplementaire, moteur epingle jamais modifie) + osi/ = adaptateur
    de la version. Un arbre REEL (et non des liens symboliques par dossier) est indispensable : le chargeur tsx resout les alias `src/*` sans suivre les liens,
    ce qui chargeait deux fois les memes modules (erreur moteur `unitInfo` mesuree le 2026-11-29). Plusieurs versions partagent la meme instance.
    Dossier COURT (`e\\<10 hex>`) et chemins etendus : le fichier le plus profond du moteur fait ~155 caracteres ; avec `worker-data\\engines\\<16 hex>.tmp\\` le
    chemin depassait 260 caracteres sur un PC (WinError 3, mesure le 2026-11-30)."""
    src = runtime / "vendor" / "openfront-engine"; inst = engine_instance(runtime, vdir)
    if not (inst / ".ready").exists():
        tmp = inst.with_name(inst.name + "~"); shutil.rmtree(_lp(tmp), ignore_errors=True); inst.parent.mkdir(parents=True, exist_ok=True)
        try:
            srcx = _engine_fs_path(src)                                    # le moteur source peut lui-meme etre dans un dossier profond
            for d, dirs, files in os.walk(srcx):
                rel = pathlib.Path(d).relative_to(srcx)
                if rel.parts[:1] in (("osi",), (".git",)): dirs[:] = []; continue
                os.makedirs(_lp(tmp / rel), exist_ok=True)
                for name in list(dirs):
                    p = pathlib.Path(d) / name
                    if _is_link(p): dirs.remove(name); _copy_link(p, tmp / rel / name, srcx, tmp)
                for name in files:
                    p = pathlib.Path(d) / name; t = tmp / rel / name
                    if _is_link(p): _copy_link(p, t, srcx, tmp); continue
                    try: os.link(_lp(p), _lp(t))
                    except OSError: shutil.copy2(_lp(p), _lp(t))
            shutil.copytree(vdir / "adapter", tmp / "osi")
            from distributed.common import engine_links
            engine_links.repair(tmp, log)                                  # liens npm d'espaces de travail -> paquets DE L'INSTANCE (meme si la source a ete mal copiee)
        except OSError as e:
            shutil.rmtree(_lp(tmp), ignore_errors=True)
            raise RuntimeError(f"preparation du moteur impossible ({type(e).__name__}: {e}). Si c'est « chemin introuvable » : le dossier est trop profond pour Windows (260 caracteres) : "
                               f"deplacez la distribution pres de la racine (ex. C:\\OFSI) ou activez les chemins longs (LongPathsEnabled). Dossier de travail : {vdir.parents[1]}") from e
        shutil.rmtree(_lp(inst), ignore_errors=True); _replace_dir(_lp(tmp), _lp(inst))
        # APRES le renommage : une jonction Windows enregistre un chemin ABSOLU ; creee dans `<inst>~` elle pointait vers un dossier disparu apres
        # os.replace (« Cannot find package '@openfront/engine' », mesure le 2026-12-02). Les liens sont donc (re)poses sur l'instance definitive.
        from distributed.common import engine_links
        engine_links.repair(inst, log)
        (inst / ".inst-v3").write_text("liens npm d'espaces de travail verifies apres installation definitive"); (inst / ".ready").write_text(time.strftime("%F %T"))
    dst = vdir / "vendor" / "openfront-engine"; dst.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(dst):                                             # re-liaison : l'ancien lien n'est retire qu'une fois la nouvelle instance PRETE
        try: os.rmdir(dst) if sys.platform.startswith("win") else os.unlink(dst)
        except OSError: shutil.rmtree(dst, ignore_errors=True)
    if sys.platform.startswith("win"):
        import _winapi; _winapi.CreateJunction(str(inst), str(dst))
    else: os.symlink(inst, dst, target_is_directory=True)


def _is_link(p):
    """Lien symbolique OU jonction Windows. npm cree les liens d'espaces de travail (node_modules/@openfront/engine-api -> packages/engine-api) en
    JONCTIONS sous Windows, que `is_symlink()` ignore : elles etaient recopiees comme de vrais dossiers et le moteur ne resolvait plus ses paquets
    (« Cannot find package 'resources' », mesure le 2026-12-02 sur un PC et reproduit en CI Windows)."""
    try: return p.is_symlink() or bool(getattr(os.path, "isjunction", lambda _: False)(p))
    except OSError: return False


def _copy_link(p, t, src_root=None, dst_root=None):
    """Recree le lien dans l'instance. Une cible INTERNE au moteur source (jonction absolue sous Windows) est re-pointee vers la meme cible DANS l'instance :
    sinon l'instance chargerait des modules du runtime (double chargement, alias `src/*` resolus ailleurs)."""
    try: target = os.readlink(p)
    except OSError: target = None
    if target is not None and src_root is not None and dst_root is not None:
        tgt = str(target)
        for pre in ("\\\\?\\", "\\??\\"):
            if tgt.startswith(pre): tgt = tgt[len(pre):]
        root = str(src_root)
        for pre in ("\\\\?\\", "\\??\\"):
            if root.startswith(pre): root = root[len(pre):]
        absolute = pathlib.Path(tgt) if os.path.isabs(tgt) else (pathlib.Path(p).parent / tgt)
        try: inner = pathlib.Path(os.path.normcase(os.path.normpath(absolute))).relative_to(os.path.normcase(os.path.normpath(root)))
        except ValueError: inner = None
        if inner is not None:
            dest = pathlib.Path(dst_root) / inner
            if sys.platform.startswith("win") and (p.is_dir() or os.path.isdir(absolute)):
                try:
                    import _winapi; _winapi.CreateJunction(str(dest), str(t)); return
                except OSError: pass
            try: os.symlink(os.path.relpath(dest, pathlib.Path(t).parent), t, target_is_directory=p.is_dir()); return
            except OSError: pass
    try:
        if target is None: raise OSError("cible illisible")
        os.symlink(target, t, target_is_directory=p.is_dir())
    except OSError:
        (shutil.copytree(p, t, symlinks=False) if p.is_dir() else shutil.copy2(p, t))


def init_config(cfgp):
    """Configuration interactive (premier lancement de START_WORKER.bat / start_worker.sh) : adresse du VPS et jeton d'enrolement."""
    ex = cfgp.with_name("worker.example.json"); cfg = json.loads(ex.read_text(encoding="utf-8-sig")) if ex.exists() else {}
    print("=== Configuration du worker OpenFront SI ===")
    url = input(f"Adresse du coordinateur (ex. https://ofsi.exemple.fr) [{cfg.get('coordinator', '')}] : ").strip() or cfg.get("coordinator", "")
    tok = input("Jeton d'enrolement (enr_...) : ").strip()
    name = input(f"Nom de cette machine [{platform.node()[:32]}] : ").strip() or platform.node()[:32]
    cores = input(f"Coeurs max a utiliser [{os.cpu_count()}] : ").strip()
    gpu = input("Utiliser le GPU s'il existe ? [O/n] : ").strip().lower() not in ("n", "non", "no")
    if not url.startswith("https://") and not url.startswith("http://127.0.0.1"): print("ATTENTION : utilisez une adresse https:// (communications chiffrees).")
    cfg.update(coordinator=url, enroll_token=tok, name=name, work_dir=cfg.get("work_dir", "worker-data"), runtime_root=cfg.get("runtime_root", "."))
    cfg.setdefault("limits", {}).update(max_cores=int(cores) if cores else None, use_gpu=gpu)
    if not cfg.get("public_key"): print("ATTENTION : aucune cle publique de signature dans worker.example.json : les versions seront refusees.")
    cfgp.write_text(json.dumps(cfg, indent=1), encoding="utf-8"); print(f"configuration ecrite dans {cfgp}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", default="worker.json"); ap.add_argument("--once", action="store_true"); ap.add_argument("--max-tasks", type=int)
    ap.add_argument("--init", action="store_true", help="creer worker.json de facon interactive")
    a = ap.parse_args(); cfgp = pathlib.Path(a.config)
    if a.init or not cfgp.exists():
        if not sys.stdin or not sys.stdin.isatty(): sys.exit(f"configuration absente : {cfgp} (copiez worker.example.json)")
        init_config(cfgp)
    cfg = json.loads(cfgp.read_text(encoding="utf-8-sig"))
    if isinstance(cfg.get("enroll_token"), str) and cfg["enroll_token"].split(":", 1)[0] in ("plain", "dpapi-user", "dpapi-machine"):      # jeton protege par OFSI-Setup (DPAPI / 0600)
        from distributed.exe import secrets as _sec
        try: cfg["enroll_token"] = _sec.reveal(cfg["enroll_token"])
        except OSError as e: sys.exit(f"jeton d'enrolement illisible avec ce compte : {e} (refaire `setup --url ... --yes` sous le compte du service)")
    if not cfg.get("work_dir"): cfg["work_dir"] = str(cfgp.resolve().parent / "worker-data")
    elif not os.path.isabs(cfg["work_dir"]): cfg["work_dir"] = str(cfgp.resolve().parent / cfg["work_dir"])
    if cfg.get("runtime_root") and not os.path.isabs(cfg["runtime_root"]): cfg["runtime_root"] = str(cfgp.resolve().parent / cfg["runtime_root"])
    cfg["_dir"] = str(cfgp.resolve().parent); w = Worker(cfg)
    def _graceful(*_): w.stopped_on_request = True; w.stop_evt.set()                       # SIGTERM / Ctrl+Break : meme arret propre que le fichier STOP (checkpoint, tache requeue)
    for _sig in ("SIGTERM", "SIGBREAK"):
        if hasattr(signal, _sig):
            try: signal.signal(getattr(signal, _sig), _graceful)
            except (ValueError, OSError): pass
    lock = acquire_lock(w.base / "worker.lock")
    if lock is None: log("un worker tourne deja avec ce dossier (demarrage automatique ?) : celui-ci s'arrete"); sys.exit(3)
    held = instance_locks(cfgp, w)                                             # meme worker.json / meme identite lances depuis un AUTRE dossier ou un autre EXE
    if isinstance(held, str): log(held); sys.exit(3)
    w._cfgp, w._locks, w._id_locked = cfgp, held, bool(w.state.get("worker_id"))
    (w.base / "worker.pid").write_text(str(os.getpid()))
    try: w.prev_session = json.loads((w.base / "session.json").read_text()).get("session") or None      # relais d'une session precedente de CE dossier
    except (OSError, ValueError, AttributeError): w.prev_session = None
    try: (w.base / "session.json").write_text(json.dumps({"session": w.instance, "pid": os.getpid(), "t": time.time()}))
    except OSError: pass
    state, pend = AU.on_start(AU.agent_root(w.pkg), w.base)                    # nouvel agent qui echoue en boucle -> ancien restaure, redemarrage par le lanceur
    if state == "rollback": log(f"RETOUR ARRIERE : le nouvel agent {pend.get('to')} a echoue {pend.get('attempts', 0) - 1} fois au demarrage ; agent {pend.get('from')} restaure, redemarrage"); sys.exit(RESTART_EXIT)
    UG.probe(w.base, "demarrage")
    if pend: log(f"premier(s) demarrage(s) du nouvel agent {AGENT_VERSION} (essai {pend['attempts']}/{AU.MAX_START_ATTEMPTS}, ancien : {pend.get('from')})")
    try: w.run(once=a.once, max_tasks=a.max_tasks)
    except Fatal as e:
        if str(e) == "arret" and (w.stopped_on_request or w.restarting):        # arret DEMANDE pendant une attente reseau : arret normal, pas une erreur fatale
            if (w.base / "STOP").exists(): (w.base / "STOP").unlink(missing_ok=True)
            w._stopped(); sys.exit(RESTART_EXIT if w.restarting else 0)
        log(f"ARRET : {e}"); sys.exit(2)
    except Exception:                       # pythonw.exe n'a pas de stderr : l'erreur doit finir dans le journal
        log("ERREUR FATALE :\n" + traceback.format_exc()); sys.exit(1)
    except KeyboardInterrupt: (w.base / "STOPPED").touch(); log("interrompu (la tache en cours reprendra ailleurs depuis son dernier checkpoint)"); return
    if w.restarting: sys.exit(RESTART_EXIT)          # redemarrage voulu (interface, nouvel agent) : code distinct, le superviseur de l'EXE relance aussitot


if __name__ == "__main__":
    main()
