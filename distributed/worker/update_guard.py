"""Garde de mise a jour de l'agent INDEPENDANTE du code du nouvel agent (incident du 2026-12-17 : PC Windows passe de 3.1 a 3.3, `applied` rapporte,
plus jamais reconnecte, aucun retour arriere).

Le retour arriere historique (agent_update.on_start) est execute PAR le nouvel agent : il ne joue pas si ce nouvel agent ne s'importe pas, plante
avant on_start, bloque avant `hello`, ou sort en code 2 (le superviseur et START_WORKER.bat passent alors en « fatal » et ne relancent plus).
Ce module ajoute deux gardes qui n'executent AUCUN code du nouvel agent :

1. Le superviseur (OFSI-Worker / OFSI-Setup, code EMBARQUE dans l'EXE, jamais remplace par une mise a jour d'agent ; importe au demarrage du
   superviseur, donc deja en memoire avant toute mise a jour) : avant chaque lancement, pendant l'execution et a chaque sortie du worker, il verifie
   `worker-data/agent_update.json`. Sans confirmation (`committed` = le fichier en attente a disparu) au bout de DEADLINE_S, apres MAX_LAUNCHES
   lancements, ou sur une sortie en code 2 : il restaure lui-meme la sauvegarde, puis relance (jamais d'etat « fatal » pendant une mise a jour).
2. Un processus GARDIEN detache, lance par l'agent qui APPLIQUE la mise a jour (code eprouve : c'est lui qui tournait) juste avant son redemarrage,
   pour toutes les installations (EXE ancien sans la garde 1, paquet ZIP + START_WORKER.bat, start_worker.sh) : ce fichier est COPIE tel quel dans
   worker-data/agent_guard/ et execute par `python -I -B` (isole : aucun import du dossier courant ni du nouvel agent). Il attend la confirmation ;
   au-dela de DEADLINE_S il arrete le worker bloque, restaure l'ancien agent et, si plus aucun lanceur ne tourne (code 2 / fatal), relance le
   lanceur (sauf arret voulu : STOPPED / manual_stop).

Une coupure reseau ne declenche pas de faux retour arriere : tant que le nouvel agent signale « reseau » (coordinateur injoignable, sonde fraiche),
le delai est prolonge jusqu'a NET_GRACE_MAX_S. Les trois acteurs (nouvel agent, superviseur, gardien) se coordonnent par un renommage atomique
(agent_update.json -> agent_update.rollback.json) : un seul retour arriere, reprenable s'il est interrompu.

BIBLIOTHEQUE STANDARD SEULEMENT et AUCUN import de `distributed` (fichier autonome, copie et execute seul)."""
import json, os, pathlib, shutil, signal, subprocess, sys, time

PENDING = "agent_update.json"
CLAIM = "agent_update.rollback.json"
LAST = "agent_update_last.json"
PROBE = "agent_update_probe.json"
GUARD = "agent_update_guard.json"
GUARD_DIR = "agent_guard"
DEADLINE_S = float(os.environ.get("OFSI_AGENT_GUARD_S", "300"))       # 5 min sans confirmation apres la mise a jour -> retour arriere
NET_GRACE_MAX_S = 1800                                                # coordinateur injoignable (signale par le nouvel agent) : delai prolonge, 30 min au plus
PROBE_FRESH_S = 90
MAX_LAUNCHES = 3                                                      # lancements du nouvel agent sans confirmation (le 4e lance l'ancien)
RELAUNCH_WAIT_S = float(os.environ.get("OFSI_AGENT_GUARD_RELAUNCH_S", "360"))   # gardien : delai laisse au lanceur pour relancer avant de le relancer soi-meme


def _read(p):
    try: return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return None


def _write(p, obj):
    p = pathlib.Path(p); tmp = p.with_name(p.name + ".tmp"); tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8"); os.replace(tmp, p)


def pending(base):
    """Etat de la mise a jour en attente (ou du retour arriere interrompu), sinon None."""
    base = pathlib.Path(base)
    for name in (CLAIM, PENDING):
        st = _read(base / name)
        if isinstance(st, dict): return st
    return None


def probe(base, phase):
    """Appele par l'agent (nouveau) : ou en est son demarrage ('demarrage', 'hello', 'reseau'). Sans effet sans mise a jour en attente."""
    base = pathlib.Path(base)
    if not (base / PENDING).exists(): return
    try: _write(base / PROBE, {"phase": phase, "t": time.time(), "pid": os.getpid()})
    except OSError: pass


def note_launch(base):
    """Superviseur : un lancement du worker alors qu'une mise a jour attend sa confirmation. Retourne le nombre de lancements (0 sans attente)."""
    base = pathlib.Path(base); st = pending(base)
    if not st: return 0
    g = _read(base / GUARD) or {}
    if g.get("t") != st.get("t"): g = {"t": st.get("t"), "launches": 0}             # compteur propre a CETTE mise a jour
    g["launches"] = int(g.get("launches", 0)) + 1; g["last"] = time.time()
    try: _write(base / GUARD, g)
    except OSError: pass
    return g["launches"]


def launches(base):
    st = pending(base); g = _read(pathlib.Path(base) / GUARD) or {}
    return int(g.get("launches", 0)) if st and g.get("t") == st.get("t") else 0


def overdue(base, now=None, deadline=None):
    """Raison du retour arriere si la mise a jour n'est pas confirmee a temps, '' sinon."""
    base = pathlib.Path(base); st = pending(base)
    if not st: return ""
    if (base / CLAIM).exists(): return "retour arriere interrompu : reprise"
    now = time.time() if now is None else now; deadline = DEADLINE_S if deadline is None else deadline
    age = now - float(st.get("t") or now)
    if age <= deadline: return ""
    pr = _read(base / PROBE) or {}
    if pr.get("phase") == "reseau" and now - float(pr.get("t") or 0) < PROBE_FRESH_S and float(pr.get("t") or 0) >= float(st.get("t") or 0) and age < NET_GRACE_MAX_S:
        return ""                                                     # le nouvel agent tourne et attend le coordinateur : pas sa faute
    return f"aucune confirmation du nouvel agent {st.get('to', '?')} {int(age)} s apres la mise a jour (delai {int(deadline)} s)"


def _replace(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True); tmp = dst.with_name(dst.name + ".ofsi_rb"); shutil.copy2(src, tmp)
    for i in range(40):
        try: os.replace(tmp, dst); return
        except PermissionError:                                       # Windows : fichier encore ouvert par un processus qui se termine
            if i == 39: raise
            time.sleep(0.25)


def rollback(base, root=None, why="", by="garde"):
    """Restaure l'ancien agent depuis la sauvegarde. Un seul acteur gagne (renommage atomique) ; un retour arriere interrompu est repris.
    Retourne l'etat restaure (dict) ou None si rien a faire (deja confirme ou deja restaure)."""
    base = pathlib.Path(base); claim = base / CLAIM
    if not claim.exists():
        try: os.replace(base / PENDING, claim)
        except OSError: return None                                   # confirmee (commit) ou restauree par un autre acteur entre-temps
    st = _read(claim)
    if not isinstance(st, dict): claim.unlink(missing_ok=True); return None
    root = pathlib.Path(st.get("root") or root or "")
    if not str(root) or not root.is_dir(): raise RuntimeError("dossier de l'agent inconnu : retour arriere impossible")
    bk = pathlib.Path(st.get("backup", ""))
    for rel in st.get("changed", []):
        if (bk / rel).is_file(): _replace(bk / rel, root / rel)
    for rel in st.get("added", []):
        try: (root / rel).unlink()
        except OSError: pass
    st.update(rolled_back=time.time(), why=why or st.get("why", ""), by=by)
    _write(base / LAST, st)                                           # relu par l'ancien agent au hello : rapport « rolled_back » au coordinateur
    for f in (claim, base / GUARD, base / PROBE): f.unlink(missing_ok=True)
    return st


# ---------------------------------------------------------------------------- processus gardien detache
def lock_held(path):
    """True si un autre processus tient ce verrou (worker.lock du worker)."""
    p = pathlib.Path(path)
    if not p.exists(): return False
    try: f = open(p, "a+")
    except OSError: return False
    try:
        if os.name == "nt":
            import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(f, fcntl.LOCK_UN)
        return False
    except OSError: return True
    finally: f.close()


def _take_lock(path):
    f = open(path, "a+")
    try:
        if os.name == "nt":
            import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError: f.close(); return None


def kill_worker(base):
    """Arrete le worker bloque (PID de worker.pid, seulement s'il tient son verrou : jamais un PID reutilise)."""
    base = pathlib.Path(base)
    if not lock_held(base / "worker.lock"): return False
    try: pid = int((base / "worker.pid").read_text().strip())
    except (OSError, ValueError): return False
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=60, **hidden_kwargs())
        else:
            os.kill(pid, signal.SIGTERM); t0 = time.time()
            while time.time() - t0 < 10 and lock_held(base / "worker.lock"): time.sleep(0.2)
            if lock_held(base / "worker.lock"): os.kill(pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError): return False
    t0 = time.time()
    while time.time() - t0 < 20 and lock_held(base / "worker.lock"): time.sleep(0.2)
    return True


def hidden_kwargs(extra=0):
    """Meme role que distributed.common.protocol.hidden_kwargs (aucune fenetre sous Windows), recopie ici : ce fichier ne depend de rien."""
    if os.name != "nt": return {}
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | extra}


DETACH = (getattr(subprocess, "DETACHED_PROCESS", 0x8) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)) if os.name == "nt" else 0
SESSION = {} if os.name == "nt" else {"start_new_session": True}          # processus detache : survit a l'arret du worker et de son groupe


def _kill_pid(pid):
    try:
        if os.name == "nt": subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=60, **hidden_kwargs())
        else: os.kill(int(pid), signal.SIGKILL)
    except (OSError, subprocess.SubprocessError, ValueError): pass


def relaunch_launcher(relaunch, cwd=None, supervisor_dir=None, log=None):
    """Relance le lanceur. Superviseur qui tient encore son verrou alors qu'aucun worker ne tourne (FIGE : constat du 2026-12-17, etat « ready »
    14 h, rien relance apres la sortie 75) : il est d'abord arrete, sinon `start` repondrait « deja en cours »."""
    log = log or (lambda m: None)
    if supervisor_dir and lock_held(pathlib.Path(supervisor_dir) / "supervisor.lock"):
        try: pid = int((pathlib.Path(supervisor_dir) / "supervisor.pid").read_text().strip())
        except (OSError, ValueError): pid = None
        if pid and pid != os.getpid(): log(f"gardien : superviseur fige (PID {pid}, aucun worker) : arret force"); _kill_pid(pid); time.sleep(2)
    log("gardien : relance de " + " ".join(relaunch))
    try:
        subprocess.Popen(relaunch, cwd=cwd or None, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env={**os.environ, "OFSI_NONINTERACTIVE": "1"}, **SESSION, **hidden_kwargs(DETACH))
        return True
    except OSError as e: log(f"gardien : relance impossible ({e})"); return False


def watch(base, root, deadline=None, relaunch=None, relaunch_cwd=None, stop_markers=(), poll=2.0, log=None, supervisor_dir=None):
    """Boucle du gardien. Retourne 'committed' | 'rolled_back' | 'gone' | 'busy'.
    Delai depasse alors que le nouvel agent n'a JAMAIS demarre (aucune sonde) et qu'aucun worker ne tourne : le lanceur est en cause (superviseur
    fige, lanceur arrete), pas l'agent -> une relance d'abord, et un second delai ; ensuite seulement le retour arriere."""
    base = pathlib.Path(base); gd = base / GUARD_DIR; gd.mkdir(parents=True, exist_ok=True)
    lk = _take_lock(gd / "guard.lock")
    if lk is None: return "busy"                                      # un gardien surveille deja cette mise a jour
    log = log or (lambda m: None); t_end = time.time() + NET_GRACE_MAX_S + 600
    st0 = pending(base) or {}; log(f"gardien : attente de la confirmation de l'agent {st0.get('to', '?')} (delai {int(deadline or DEADLINE_S)} s)")
    extra = 0.0; tried = False; dl = DEADLINE_S if deadline is None else deadline
    stopped = lambda: any(pathlib.Path(m).exists() for m in stop_markers)
    try:
        while time.time() < t_end:
            if pending(base) is None:
                last = _read(base / LAST) or {}
                r = "committed" if last.get("committed") and last.get("t") == st0.get("t") else "gone"; log(f"gardien : fin ({r})"); return r
            why = overdue(base, now=time.time() - extra, deadline=deadline)
            if why and not tried and relaunch and not (base / PROBE).exists() and not (base / CLAIM).exists() and not lock_held(base / "worker.lock") and not stopped():
                tried = True; extra = dl; log(f"gardien : {why} ; le nouvel agent n'a jamais demarre (aucun worker) : relance du lanceur avant tout retour arriere")
                relaunch_launcher(relaunch, relaunch_cwd, supervisor_dir, log); time.sleep(poll); continue
            if why:
                log(f"gardien : {why} ; arret du worker et retour arriere")
                kill_worker(base)
                st = rollback(base, root, why, by="gardien")
                if st is None: continue
                log(f"gardien : agent {st.get('from')} restaure")
                t0 = time.time()
                while time.time() - t0 < RELAUNCH_WAIT_S and not lock_held(base / "worker.lock"): time.sleep(poll)
                if not lock_held(base / "worker.lock") and relaunch and not stopped():
                    log("gardien : aucun lanceur n'a relance le worker"); relaunch_launcher(relaunch, relaunch_cwd, supervisor_dir, log)
                return "rolled_back"
            time.sleep(poll)
        return "gone"
    finally:
        try: lk.close()
        except OSError: pass


def own_source():
    """Texte de CE module (code de l'agent qui applique la mise a jour), ou None si indisponible (EXE gele sans sources : la garde du superviseur
    embarque couvre alors ce cas)."""
    try:
        p = pathlib.Path(__file__)
        if p.suffix == ".py" and p.is_file(): return p.read_text(encoding="utf-8")
    except (OSError, NameError): pass
    try:
        import inspect; return inspect.getsource(sys.modules[__name__])
    except Exception: return None


def spawn_watchdog(base, root, python, relaunch=None, relaunch_cwd=None, stop_markers=(), deadline=None, popen=None, supervisor_dir=None):
    """Copie ce fichier dans worker-data/agent_guard/ et lance le gardien detache. Retourne le Popen (ou None si impossible : jamais bloquant)."""
    src = own_source()
    if not src or not python: return None
    base = pathlib.Path(base); gd = base / GUARD_DIR; gd.mkdir(parents=True, exist_ok=True); script = gd / "update_guard.py"
    tmp = script.with_name("update_guard.py.tmp"); tmp.write_text(src, encoding="utf-8"); os.replace(tmp, script)
    cmd = [str(python), "-I", "-B", str(script), "watch", "--base", str(base), "--root", str(root), "--deadline", str(float(deadline or DEADLINE_S))]
    if relaunch: cmd += ["--relaunch", json.dumps([str(x) for x in relaunch]), "--relaunch-cwd", str(relaunch_cwd or "")]
    for m in stop_markers: cmd += ["--stop-marker", str(m)]
    if supervisor_dir: cmd += ["--supervisor-dir", str(supervisor_dir)]
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    if getattr(sys, "frozen", False): env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    try:
        out = open(gd / "guard.log", "a", encoding="utf-8")
        return (popen or subprocess.Popen)(cmd, cwd=str(gd), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env, **SESSION, **hidden_kwargs(DETACH))
    except OSError: return None


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd")
    w = sub.add_parser("watch"); w.add_argument("--base", required=True); w.add_argument("--root", required=True); w.add_argument("--deadline", type=float, default=None)
    w.add_argument("--relaunch", default=""); w.add_argument("--relaunch-cwd", default=""); w.add_argument("--stop-marker", action="append", default=[]); w.add_argument("--supervisor-dir", default="")
    a = ap.parse_args(argv)
    if a.cmd != "watch": ap.print_help(); return 1
    def log(m): print(time.strftime("%Y-%m-%d %H:%M:%S"), m, flush=True)
    r = watch(a.base, a.root, a.deadline, json.loads(a.relaunch) if a.relaunch else None, a.relaunch_cwd or None, a.stop_marker, log=log, supervisor_dir=a.supervisor_dir or None)
    return 0 if r in ("committed", "gone", "rolled_back", "busy") else 1


if __name__ == "__main__":
    sys.exit(main())
