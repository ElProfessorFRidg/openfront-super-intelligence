"""OFSI-Worker : superviseur du worker Python existant (distributed.worker.worker). Un seul superviseur par installation (verrou), relance bornee avec backoff,
arret gracieux par fichier STOP (le worker sauvegarde son checkpoint), puis terminaison de l'arbre de processus. Etats : starting / ready / paused / draining / stopped / crashed / fatal / crashloop.
Windows et Linux ; aucun processus masque : le superviseur est visible dans le Manager (status) et dans la liste des processus."""
import json, os, pathlib, random, signal, subprocess, sys, time
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core
from distributed.worker import update_guard as UG      # importe AU DEMARRAGE du superviseur : code de CET EXE, jamais celui d'un nouvel agent (agent/)

STATE = "state.json"
BACKOFF_MIN, BACKOFF_MAX = 5, 300
CRASHLOOP_N, CRASHLOOP_WINDOW = 8, 600
CRASHLOOP_COOLDOWN = 900                       # boucle de plantages : pause longue puis nouvel essai (avant : abandon definitif, machine hors ligne des jours)
MANUAL_STOP = "manual_stop"                    # marqueur d'arret VOULU (utilisateur, interface) : la tache de surveillance ne relance pas
GRACE_S = 180


def _lock_probe(path):
    """True si un autre processus tient ce verrou (meme technique que les scripts .bat/.ps1 existants)."""
    if not pathlib.Path(path).exists(): return False
    f = open(path, "a+")
    try:
        if os.name == "nt":
            import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(f, fcntl.LOCK_UN)
        return False
    except OSError: return True
    finally: f.close()


WORKER_START_S = 90                                       # le worker prend son verrou en quelques secondes apres son lancement


def _age_s(iso):
    try: return time.time() - time.mktime(time.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError, OverflowError): return None


def read_state(home): return core.read_json(home.supervisor_dir / STATE, {}) or {}


def write_state(home, **kw):
    """Ne leve jamais : sous Windows, os.replace echoue (PermissionError) si state.json est ouvert au meme instant par un lecteur (status, Manager,
    antivirus) ; l'exception sortait de la boucle et arretait le superviseur. Quelques essais, puis l'etat attend la prochaine ecriture."""
    for i in range(10):
        try:
            st = read_state(home); st.update(kw); st["updated"] = core.now_iso(); core.write_json_atomic(home.supervisor_dir / STATE, st); return True
        except OSError: time.sleep(0.2)
    return False


BEAT = "supervisor.beat"
BEAT_EVERY_S = 30
STALE_S = 600                 # boucle du superviseur sans battement depuis 10 min : figee (constat du 2026-12-17 : etat « ready » fige 14 h, worker mort)


def beat(home):
    """Battement de la boucle du superviseur (date de modification d'un petit fichier) : prouve que la boucle tourne, meme quand l'etat ne change pas."""
    try: (home.supervisor_dir / BEAT).write_text(str(int(time.time())))
    except OSError: pass


def stale_reason(home, now=None):
    """Superviseur qui tient son verrou mais ne fait plus rien : battement absent ou vieux de plus de STALE_S, worker absent (ni verrou ni PID vivant).
    Superviseur ancien (sans battement) : etat non mis a jour depuis STALE_S et worker absent. '' sinon."""
    now = time.time() if now is None else now
    if _lock_probe(home.data / "worker.lock"): return ""                       # le worker tourne : rien a reprocher
    st = read_state(home); wpid = st.get("worker_pid")
    if wpid and core.pid_alive(wpid): return ""
    b = home.supervisor_dir / BEAT
    try: age = now - b.stat().st_mtime
    except OSError: age = _age_s(st.get("updated"))
    if age is None or age < STALE_S: return ""
    return f"superviseur fige : aucune activite depuis {int(age // 60)} min, worker absent (PID {wpid or '?'})"


class LoopWatch:
    """Chien de garde INTERNE : un fil surveille la boucle principale ; si elle ne bat plus depuis STALE_S (appel bloque), le superviseur l'ecrit
    dans son etat puis se termine (code 70) : la tache de surveillance (5 min) ou le service Windows le relancent. Jamais pendant un arret demande."""
    def __init__(self, home, limit=STALE_S, exit=os._exit):
        self.home, self.limit, self.exit, self.t, self.on = home, limit, exit, time.monotonic(), True
    def tick(self):
        self.t = time.monotonic()
        if time.time() - getattr(self, "_beat", 0) >= BEAT_EVERY_S: self._beat = time.time(); beat(self.home)      # attentes longues (backoff, crashloop) comprises
    def start(self):
        import threading
        def run():
            while self.on:
                time.sleep(min(5.0, self.limit / 4))
                if self.on and time.monotonic() - self.t > self.limit:
                    write_state(self.home, state="crashed", reason=f"boucle du superviseur bloquee depuis {int(self.limit)} s : arret pour relance automatique")
                    self.exit(70)
        threading.Thread(target=run, daemon=True, name="supervisor-watch").start(); return self
    def stop(self): self.on = False


def _guard_root(home):
    return home.root / "agent"                                                 # EXE : agent superpose (agent/) ; la mise a jour enregistre aussi `root`


def guard_rollback(home, why):
    """Retour arriere d'une mise a jour d'agent non confirmee, par le code de CE superviseur. True si l'ancien agent a ete restaure."""
    try: st = UG.rollback(home.data, _guard_root(home), why, by="superviseur")
    except Exception as e: write_state(home, reason=f"retour arriere impossible : {type(e).__name__}: {e}"); return False
    if st: write_state(home, state="restarting", reason=f"mise a jour de l'agent {st.get('from')} -> {st.get('to')} annulee : {why} ; agent {st.get('from')} restaure")
    return bool(st)


def status(home):
    """Etat observable sans modifier quoi que ce soit : verrous (superviseur / worker), PID, etat declare, pause."""
    sup = _lock_probe(home.supervisor_dir / "supervisor.lock"); wrk = _lock_probe(home.data / "worker.lock")
    st = read_state(home)
    pid = (home.supervisor_dir / "supervisor.pid").read_text().strip() if (home.supervisor_dir / "supervisor.pid").exists() else ""
    wpid = (home.data / "worker.pid").read_text().strip() if (home.data / "worker.pid").exists() else ""
    state = st.get("state", "stopped") if sup else ("running-unsupervised" if wrk else "stopped")
    reason = st.get("reason", "")
    if sup and state == "ready" and not wrk:              # « ready » ecrit au lancement du worker : sans son verrou, il n'est PAS pret (jamais de faux « en marche »)
        age = _age_s(st.get("updated"))
        if age is not None and age < WORKER_START_S: state = "starting"
        else: state = "worker-absent"; reason = ("le superviseur tourne mais le worker ne tient pas son verrou (demarrage bloque ou plante) : "
                                                 "`OFSI-Setup journaux on`, `OFSI-Setup stop --force` puis `OFSI-Setup start --foreground` et `OFSI-Setup logs`")
    if sup and (home.data / "PAUSE").exists(): state = "paused"
    return {"running": sup or wrk, "supervised": sup, "worker_running": wrk, "state": state, "supervisor_pid": int(pid) if pid.isdigit() and sup else None,
            "worker_pid": int(wpid) if wpid.isdigit() and wrk else None, "paused": (home.data / "PAUSE").exists(), "restarts": st.get("restarts", 0),
            "last_exit": st.get("last_exit"), "reason": reason, "worker_ok": bool(wrk), "since": st.get("since"), "home": str(home.root), "version": core.EXE_VERSION}


def worker_command(home):
    cfg = str(home.config)
    if core.FROZEN: return [sys.executable, "worker-run", "--config", cfg]
    return [sys.executable, "-X", "utf8", "-B", "-m", "distributed.worker.worker", "--config", cfg]


PROFILES = {"eco": {"nice": 10, "win_class": 0x4000, "frac": 0.25, "reserve": 0}, "balanced": {"nice": 0, "win_class": 0x20, "frac": 1.0, "reserve": 2}, "high": {"nice": 0, "win_class": 0x20, "frac": 1.0, "reserve": 0}}
# Profils prudents uniquement : pas de priorite temps reel, pas de changement systeme. Le profil Extreme (opt-in, machine dediee) releve de la categorie 04 (autotuning mesure).


def profile_of(home):
    cfg = core.read_json(home.config, {}) or {}; name = cfg.get("profile", "balanced")
    return (name if name in PROFILES else "balanced"), cfg


def thread_budget(name, cfg, phys=None):
    if phys is None:
        from distributed.worker import hw as HW
        phys = HW.physical_cores() or os.cpu_count() or 1
    mc = (cfg.get("limits") or {}).get("max_cores")
    if mc: return max(1, int(mc))
    p = PROFILES[name]; return max(1, min(phys, int(phys * p["frac"]) if p["frac"] < 1 else phys - p["reserve"]))


def apply_priority(pid, name):
    """Priorite du worker selon le profil (abaissee seulement pour eco ; jamais relevee au-dessus de normal)."""
    p = PROFILES[name]
    try:
        if core.IS_WINDOWS:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x0200 | 0x1000, False, pid)         # SET_INFORMATION | QUERY_LIMITED
            if h: k.SetPriorityClass(h, p["win_class"]); k.CloseHandle(h)
        elif p["nice"]: os.setpriority(os.PRIO_PROCESS, pid, p["nice"])
    except (OSError, AttributeError): pass


def worker_env(home):
    env = dict(os.environ); env.setdefault("PYTHONUTF8", "1")
    name, cfg = profile_of(home); n = str(thread_budget(name, cfg))
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"): env.setdefault(k, n)        # evite la sur-souscription CPU (workers x threads)
    root = str(pathlib.Path(__file__).resolve().parents[2])
    if core.FROZEN: env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"        # un EXE gele qui en lance un autre ne doit pas reutiliser le dossier d'extraction du parent
    if not core.FROZEN: env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _spawn(cmd, home, env):
    kw = {"cwd": str(home.root), "env": env}
    if core.IS_WINDOWS: kw.update(hidden_kwargs(subprocess.CREATE_NEW_PROCESS_GROUP))
    else: kw["start_new_session"] = True                                   # groupe de processus propre : kill de tout l'arbre possible
    return subprocess.Popen(cmd, **kw)


def kill_tree(proc):
    if proc.poll() is not None: return
    if core.IS_WINDOWS: subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, **hidden_kwargs())
    else:
        try: os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError): pass
    try: proc.wait(10)
    except subprocess.TimeoutExpired: pass


def stop_child(proc, home, grace=GRACE_S):
    """Arret gracieux : fichier STOP (le worker finit/checkpointe), puis SIGTERM / terminate, puis arbre entier."""
    (home.data / "STOP").touch()
    t0 = time.time()
    while proc.poll() is None and time.time() - t0 < grace: time.sleep(0.5)
    if proc.poll() is None:
        try: proc.terminate()
        except OSError: pass
        try: proc.wait(10)
        except subprocess.TimeoutExpired: pass
    kill_tree(proc)
    return proc.poll()


class Backoff:
    def __init__(self, lo=BACKOFF_MIN, hi=BACKOFF_MAX, rng=None): self.lo, self.hi, self.n, self.rng = lo, hi, 0, rng or random.Random()
    def next(self):
        d = min(self.hi, self.lo * (2 ** self.n)); self.n += 1
        return d * (0.8 + 0.4 * self.rng.random())
    def reset(self): self.n = 0


def manual_stop_path(home): return home.supervisor_dir / MANUAL_STOP


def mark_manual_stop(home, on):
    home.supervisor_dir.mkdir(parents=True, exist_ok=True)
    if on: manual_stop_path(home).write_text(core.now_iso())
    else: manual_stop_path(home).unlink(missing_ok=True)


def run_supervisor(home, grace=GRACE_S, cmd=None, sleep=time.sleep, max_runs=None, watchdog=False, crashloop_cooldown=CRASHLOOP_COOLDOWN):
    """Boucle principale. Retourne un code de sortie : 0 arret demande/termine, 2 erreur fatale du worker, 3 deja en cours, 4 crashloop (seulement si
    crashloop_cooldown est None ; sinon pause de crashloop_cooldown s puis nouvel essai). watchdog=True (tache de surveillance periodique) : ne relance
    pas un worker arrete volontairement (marqueur manual_stop) ni en erreur fatale (reparation necessaire)."""
    from distributed.worker.worker import acquire_lock
    home.ensure()
    if watchdog:
        if manual_stop_path(home).exists(): return 0
        if read_state(home).get("state") == "fatal" and not status(home)["running"] and not UG.pending(home.data): return 0     # fatal PENDANT une mise a jour : on relance (retour arriere)
    lock = None
    for _ in range(15):                                     # status() prend brievement ce verrou pour lire l'etat : un echec isole n'est PAS un autre superviseur
        lock = acquire_lock(home.supervisor_dir / "supervisor.lock")
        if lock is not None: break
        time.sleep(0.1)                                     # un vrai superviseur tient le verrou en continu : 1,5 s d'essais suffit a le distinguer
    if lock is None and watchdog:
        why = stale_reason(home)
        if why:                                                                 # superviseur fige (verrou tenu, plus rien ne bouge) : on le remplace
            pid = (home.supervisor_dir / "supervisor.pid").read_text().strip() if (home.supervisor_dir / "supervisor.pid").exists() else ""
            if pid.isdigit() and int(pid) != os.getpid() and core.pid_alive(int(pid)):
                if core.IS_WINDOWS: subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, **hidden_kwargs())
                else:
                    try: os.kill(int(pid), signal.SIGKILL)
                    except OSError: pass
                time.sleep(2)
            for _ in range(30):
                lock = acquire_lock(home.supervisor_dir / "supervisor.lock")
                if lock is not None: break
                time.sleep(0.5)
            if lock is not None: write_state(home, reason=why + " : remplace par la tache de surveillance")
    if lock is None: print("un superviseur tourne deja pour ce dossier", flush=True); return 3
    (home.supervisor_dir / "supervisor.pid").write_text(str(os.getpid()))
    try:
        from distributed.exe import launchdiag
        launchdiag.record(home, role="superviseur")              # qui / quelle session / quel mecanisme : journal logs/launch.log
    except Exception: pass
    stop_req = home.supervisor_dir / "stop.request"; stop_req.unlink(missing_ok=True)
    stopping = {"v": False}
    def _sig(*_): stopping["v"] = True
    for s in (signal.SIGINT, signal.SIGTERM):
        try: signal.signal(s, _sig)
        except (ValueError, OSError): pass
    if hasattr(signal, "SIGBREAK"):
        try: signal.signal(signal.SIGBREAK, _sig)
        except (ValueError, OSError): pass
    if not home.config.exists():
        write_state(home, state="fatal", reason="worker.json absent : lancer OFSI-Setup configure"); lock.close(); return core.EXIT_CONFIG
    bo = Backoff(); crashes = []; restarts = 0; runs = 0; lock3 = 0; lw = LoopWatch(home).start(); beat(home); last_beat = time.time(); last_guard = 0.0
    write_state(home, state="starting", pid=os.getpid(), since=core.now_iso(), restarts=0, reason="")
    cmd = cmd or worker_command(home); env = worker_env(home)
    code = 0
    try:
        while not stopping["v"] and not stop_req.exists():
            for stale in ("STOP", "STOPPED"): (home.data / stale).unlink(missing_ok=True)
            n_up = UG.note_launch(home.data)                                    # mise a jour d'agent en attente : lancements comptes PAR LE SUPERVISEUR
            why = UG.overdue(home.data) or (f"{n_up - 1} lancements du nouvel agent sans confirmation" if n_up > UG.MAX_LAUNCHES else "")
            if n_up and why: guard_rollback(home, why)
            started = time.time(); mono = time.monotonic(); wall = time.time()
            proc = _spawn(cmd, home, env); runs += 1; apply_priority(proc.pid, profile_of(home)[0])
            write_state(home, state="ready", worker_pid=proc.pid, restarts=restarts, reason="")
            guard_kill = ""
            while proc.poll() is None:
                time.sleep(0.5); lw.tick()
                if time.time() - last_beat >= BEAT_EVERY_S: last_beat = time.time(); beat(home)
                if time.time() - last_guard >= 2:                               # mise a jour non confirmee a temps (bloque avant hello...) : arret + retour arriere
                    last_guard = time.time(); guard_kill = UG.overdue(home.data)
                    if guard_kill: write_state(home, state="restarting", reason=guard_kill); kill_tree(proc); break
                if stopping["v"] or stop_req.exists():
                    write_state(home, state="draining", reason="arret demande"); rc = stop_child(proc, home, grace); break
                dm, dw = time.monotonic() - mono, time.time() - wall; mono, wall = time.monotonic(), time.time()
                if dw - dm > 60: write_state(home, last_wake=core.now_iso(), reason="reveil de veille detecte : reconciliation des baux par le worker")   # l'horloge monotonique ne compte pas (ou pas entierement) la veille
            rc = proc.returncode; lw.tick(); beat(home)
            write_state(home, last_exit={"code": rc, "time": core.now_iso(), "ran_s": round(time.time() - started)}, worker_pid=None)
            if not (stopping["v"] or stop_req.exists() or (home.data / "STOPPED").exists()) and UG.pending(home.data) and rc != 75:
                # nouvel agent : bloque (tue ci-dessus), code 2 (« fatal »), ou trop de plantages -> l'ancien est restaure et relance TOUT DE SUITE
                why = guard_kill or (f"le nouvel agent s'est arrete en code {rc} ({'erreur fatale' if rc == 2 else 'fin normale'}) avant toute confirmation" if rc in (0, 2) else "")
                why = why or (f"{UG.launches(home.data)} lancements du nouvel agent sans confirmation (dernier code {rc})" if UG.launches(home.data) >= UG.MAX_LAUNCHES else "")
                if why and guard_rollback(home, why):
                    restarts += 1; time.sleep(1); continue
            if stopping["v"] or stop_req.exists(): break
            if (home.data / "STOPPED").exists(): mark_manual_stop(home, True); write_state(home, state="stopped", reason="arret demande au worker"); break
            if rc == 75:                                  # le worker demande a etre relance (redemarrage depuis l'interface, nouvel agent installe) : pas un crash
                restarts += 1; write_state(home, state="restarting", restarts=restarts, reason="redemarrage demande par le worker"); time.sleep(2); continue
            if rc == 0: write_state(home, state="stopped", reason="le worker s'est termine normalement"); break
            if rc == 2: write_state(home, state="fatal", reason="erreur fatale du worker (voir worker.log) : reparation necessaire, pas de relance"); code = 2; break
            if rc == 3:                                   # verrou pris : souvent une lecture d'etat simultanee (status) -> on reessaie avant de conclure
                lock3 += 1
                if lock3 <= 3: time.sleep(3); continue
                write_state(home, state="stopped", reason="un worker tourne deja avec ce dossier"); code = 3; break
            now = time.time(); crashes = [t for t in crashes if now - t < CRASHLOOP_WINDOW] + [now]
            if time.time() - started > 120: bo.reset()
            if len(crashes) >= CRASHLOOP_N:
                if crashloop_cooldown is None:
                    write_state(home, state="crashloop", reason=f"{CRASHLOOP_N} arrets anormaux en {CRASHLOOP_WINDOW // 60} min : relance interrompue (OFSI-Manager diagnose)"); code = 4; break
                write_state(home, state="crashloop", reason=f"{CRASHLOOP_N} arrets anormaux en {CRASHLOOP_WINDOW // 60} min : nouvel essai dans {crashloop_cooldown // 60} min (OFSI-Manager diagnose)")
                end = time.time() + crashloop_cooldown
                while time.time() < end and not stopping["v"] and not stop_req.exists(): sleep(min(0.5, crashloop_cooldown)); lw.tick()
                crashes = []; bo.reset()
                if max_runs and runs >= max_runs: break
                continue
            restarts += 1; d = bo.next()
            write_state(home, state="crashed", restarts=restarts, reason=f"worker arrete (code {rc}), relance dans {d:.0f} s")
            end = time.time() + d
            while time.time() < end and not stopping["v"] and not stop_req.exists(): sleep(min(0.5, d)); lw.tick()
            if max_runs and runs >= max_runs: break
        if code == 0 and read_state(home).get("state") not in ("fatal", "crashloop"): write_state(home, state="stopped", reason=read_state(home).get("reason") or "arret demande")
    finally:
        lw.stop(); stop_req.unlink(missing_ok=True); (home.supervisor_dir / "supervisor.pid").unlink(missing_ok=True)
        try: lock.close()
        except OSError: pass
    return code


def start_background(home):
    """Lance un superviseur detache (aucune fenetre) ; visible via `status` et dans la liste des processus."""
    mark_manual_stop(home, False)                         # demarrage explicite : la surveillance automatique reprend
    if status(home)["supervised"]: return {"ok": False, "error": "deja en cours", "pid": status(home)["supervisor_pid"]}
    exe = [core.self_exe(home), "supervise"] if core.FROZEN else [sys.executable, "-X", "utf8", "-m", "distributed.exe", "supervise"]
    cmd = exe + ["--home", str(home.root)]
    kw = {"cwd": str(home.root), "env": worker_env(home), "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if core.IS_WINDOWS: kw.update(hidden_kwargs(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP))
    else: kw["start_new_session"] = True
    home.ensure(); p = subprocess.Popen(cmd, **kw)
    for _ in range(50):
        time.sleep(0.2)
        st = status(home)
        if st["supervised"]: return {"ok": True, "pid": p.pid}
        if p.poll() is not None: return {"ok": False, "error": f"le superviseur s'est arrete (code {p.returncode}) : voir `status`/`logs`", "code": p.returncode}
    return {"ok": False, "error": "demarrage trop lent"}


def request_stop(home, wait=60):
    """Arret gracieux : demande au superviseur (stop.request) ; a defaut au worker seul (fichier STOP, lanceur .bat historique)."""
    mark_manual_stop(home, True)                          # arret voulu : la tache de surveillance ne relance pas (start l'efface)
    st = status(home)
    if not st["running"]: return {"ok": True, "already_stopped": True}
    if st["supervised"] and stale_reason(home):                # superviseur fige (ne lit plus stop.request) : arret force direct (constat 2026-12-17 : taskkill necessaire)
        r = force_stop(home); time.sleep(1); return {"ok": not status(home)["running"], "forced": True, "reason": stale_reason(home) or "superviseur fige", **r}
    if st["supervised"]: (home.supervisor_dir / "stop.request").write_text(core.now_iso())
    else: (home.data / "STOP").touch()
    t0 = time.time()
    while time.time() - t0 < wait:
        if not status(home)["running"]: return {"ok": True, "waited_s": round(time.time() - t0, 1)}
        time.sleep(0.5)
    return {"ok": False, "error": f"toujours en cours apres {wait} s (checkpoint en cours ? --wait plus long ou --force)"}


def stop_for_restart(home, wait=GRACE_S + 20):
    """Arret propre COMPLET avant relance (bascule GPU, nouvel EXE) : attend le checkpoint (GRACE_S), puis arret force si l'ancien superviseur survit ;
    sinon start_background repondait « deja en cours » et l'ancien s'arretait ensuite : plus aucun worker."""
    r = request_stop(home, wait)
    if status(home)["running"]: force_stop(home); time.sleep(1)
    return r


def force_stop(home):
    mark_manual_stop(home, True)
    st = status(home); killed = []
    for pid in (st.get("worker_pid"), st.get("supervisor_pid")):
        if pid and core.pid_alive(pid):
            if core.IS_WINDOWS: subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, **hidden_kwargs())
            else:
                try: os.killpg(os.getpgid(pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    try: os.kill(pid, signal.SIGKILL)
                    except OSError: pass
            killed.append(pid)
    return {"ok": True, "killed": killed}


def set_pause(home, paused):
    home.data.mkdir(parents=True, exist_ok=True)
    f = home.data / "PAUSE"
    if paused: f.touch()
    else: f.unlink(missing_ok=True)
    return {"ok": True, "paused": paused}


def tail(path, n=50):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 65536)); data = f.read().decode("utf-8", "replace")
        return data.splitlines()[-n:]
    except OSError: return []
