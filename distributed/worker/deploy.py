"""Telemetrie de deploiement du worker (champ OPTIONNEL `deploy` du hello) : version des EXE, canal de mise a jour, dernier resultat d'update
(ok / rollback / erreur) et mode d'execution (service / tache / console / inconnu). Lecture seule des fichiers ecrits par distributed/exe/updater.py
(app-versions/current.json, supervisor/update-state.json) ; aucun import de distributed.exe (le worker doit rester autonome). Ne leve jamais."""
import json, os, pathlib, sys

MODES = ("service", "tache", "console", "inconnu")


def _read(p):
    try: return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError): return None


def find_home(base, env=None):
    env = os.environ if env is None else env
    if env.get("OFSI_HOME"): return pathlib.Path(env["OFSI_HOME"])
    b = pathlib.Path(base)
    return b.parent if (b.parent / "worker.json").exists() else None


def run_mode(env=None, tty=None, euid=None):
    """service : OFSI_RUN_MODE=service (SCM, pose par winservice) ou unite systemd systeme ; tache : unite systemd utilisateur ou OFSI_RUN_MODE=task ;
    console : terminal interactif ; sinon inconnu (jamais devine : une tache planifiee Windows n'est pas distinguable d'un lancement sans terminal)."""
    env = os.environ if env is None else env
    m = env.get("OFSI_RUN_MODE", "").strip().lower()
    m = {"task": "tache"}.get(m, m)
    if m in MODES: return m
    if env.get("INVOCATION_ID"):
        e = os.geteuid() if (euid is None and hasattr(os, "geteuid")) else euid
        return "service" if e == 0 else "tache"
    if tty is None:
        try: tty = sys.stdin.isatty()
        except Exception: tty = False
    return "console" if tty else "inconnu"


def collect(base, env=None, tty=None, euid=None):
    d = {"mode": run_mode(env, tty, euid)}
    home = find_home(base, env)
    if home:
        ptr = _read(home / "app-versions" / "current.json")
        if isinstance(ptr, dict):
            if ptr.get("current"): d["exe_version"] = str(ptr["current"])[:20]
            if ptr.get("channel"): d["channel"] = str(ptr["channel"])[:20]
            if ptr.get("rolled_back"): d["rolled_back"] = True
        st = _read(home / "supervisor" / "update-state.json")
        last = st.get("last") if isinstance(st, dict) else None
        if isinstance(last, dict) and last.get("status") in ("ok", "rollback", "erreur"):
            d["last_update"] = {k: (str(last.get(k))[:200] if last.get(k) is not None else None) for k in ("status", "version", "time", "why", "code")}
    return d
