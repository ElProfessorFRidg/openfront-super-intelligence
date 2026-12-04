"""Modes de demarrage : manual (rien d'automatique), login (ouverture de session, sans admin), boot (avant login, administrateur + consentement), off.
Windows : planificateur de taches (schtasks) ; Linux : unite systemd (--user pour login, systemd systeme pour boot). --dry-run affiche exactement ce qui serait fait.
Un service SCM natif n'est pas implemente : la tache planifiee SYSTEM est le repli documente par le plan ; le verrou superviseur evite tout doublon."""
import getpass, os, pathlib, shlex, subprocess, sys
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core

TASK = "OpenFrontSI-Supervisor"                # distinct de l'ancienne tache 'OpenFrontSI-Worker' (autostart.ps1) : pas d'ecrasement
LEGACY_TASK = "OpenFrontSI-Worker"
UNIT = "ofsi-worker.service"


def self_command(home):
    base = [core.self_exe(home)] if core.FROZEN else [sys.executable, "-X", "utf8", "-m", "distributed.exe"]
    return base + ["supervise", "--home", str(home.root)]


def is_admin():
    if core.IS_WINDOWS:
        import ctypes
        try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception: return False
    return os.geteuid() == 0


def systemd_unit(home, system):
    cmd = " ".join(shlex.quote(c) for c in self_command(home))
    user = "" if not system else f"User={os.environ.get('SUDO_USER') or getpass.getuser()}\n"
    env = "" if core.FROZEN else f"Environment=PYTHONPATH={shlex.quote(str(pathlib.Path(__file__).resolve().parents[2]))}\n"
    return (f"[Unit]\nDescription=OpenFront SI worker (superviseur)\nAfter=network-online.target\nWants=network-online.target\n\n"
            f"[Service]\n{user}{env}WorkingDirectory={home.root}\nExecStart={cmd}\nRestart=on-failure\nRestartSec=30\nSuccessExitStatus=0 2 3\nTimeoutStopSec=200\nKillMode=mixed\n\n"
            f"[Install]\nWantedBy={'multi-user.target' if system else 'default.target'}\n")


def plan(home, mode):
    """Retourne la liste des actions (commandes / fichiers) pour passer au mode demande. Pur : n'execute rien."""
    if mode not in ("manual", "login", "boot", "off"): raise ValueError("mode : manual|login|boot|off")
    acts = []
    if core.IS_WINDOWS:
        tr = subprocess.list2cmdline(self_command(home))
        if mode in ("manual", "off"): acts.append({"run": ["schtasks", "/Delete", "/TN", TASK, "/F"], "ignore_errors": True})
        elif mode == "login": acts.append({"run": ["schtasks", "/Create", "/TN", TASK, "/TR", tr, "/SC", "ONLOGON", "/RL", "LIMITED", "/F"]})
        else: acts.append({"run": ["schtasks", "/Create", "/TN", TASK, "/TR", tr, "/SC", "ONSTART", "/RU", "SYSTEM", "/RL", "HIGHEST", "/F"], "needs_admin": True})
        return acts
    if mode in ("manual", "off"):
        acts += [{"run": ["systemctl", "--user", "disable", "--now", UNIT], "ignore_errors": True}, {"remove": str(pathlib.Path.home() / ".config/systemd/user" / UNIT)},
                 {"run": ["systemctl", "disable", "--now", UNIT], "ignore_errors": True, "needs_admin": True, "only_if_exists": f"/etc/systemd/system/{UNIT}"},
                 {"remove": f"/etc/systemd/system/{UNIT}", "needs_admin": True, "only_if_exists": f"/etc/systemd/system/{UNIT}"}]
    elif mode == "login":
        p = pathlib.Path.home() / ".config/systemd/user" / UNIT
        acts += [{"write": str(p), "content": systemd_unit(home, False)}, {"run": ["systemctl", "--user", "daemon-reload"]}, {"run": ["systemctl", "--user", "enable", "--now", UNIT]}]
    else:
        p = f"/etc/systemd/system/{UNIT}"
        acts += [{"write": p, "content": systemd_unit(home, True), "needs_admin": True}, {"run": ["systemctl", "daemon-reload"], "needs_admin": True}, {"run": ["systemctl", "enable", "--now", UNIT], "needs_admin": True}]
    return acts


def apply(home, mode, dry_run=False, consent=False):
    acts = plan(home, mode); results = []
    if mode == "boot" and not dry_run:
        if not consent: return {"ok": False, "error": "le demarrage avant ouverture de session exige --yes (consentement explicite)", "plan": acts}
        if not is_admin(): return {"ok": False, "error": "droits administrateur requis (Windows : terminal administrateur ; Linux : sudo)", "plan": acts}
    if core.IS_WINDOWS and mode in ("login", "boot") and not dry_run and subprocess.run(["schtasks", "/Query", "/TN", LEGACY_TASK], capture_output=True, **hidden_kwargs()).returncode == 0:
        results.append({"warning": f"l'ancienne tache '{LEGACY_TASK}' (autostart.ps1) existe : un seul superviseur/worker demarrera (verrou), mais supprimez-en une"})
    for a in acts:
        if dry_run: results.append({"dry_run": a}); continue
        if a.get("only_if_exists") and not os.path.exists(a["only_if_exists"]): continue
        if a.get("needs_admin") and not is_admin(): results.append({"skipped": a, "reason": "droits administrateur requis"}); continue
        try:
            if "write" in a: p = pathlib.Path(a["write"]); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(a["content"], encoding="utf-8"); results.append({"wrote": a["write"]})
            elif "remove" in a:
                pathlib.Path(a["remove"]).unlink(missing_ok=True); results.append({"removed": a["remove"]})
            else:
                r = subprocess.run(a["run"], capture_output=True, text=True, **hidden_kwargs())
                if r.returncode != 0 and not a.get("ignore_errors"): return {"ok": False, "error": f"{' '.join(a['run'])} : {(r.stderr or r.stdout).strip()[:300]}", "results": results}
                results.append({"ran": a["run"], "rc": r.returncode})
        except FileNotFoundError as e: 
            if not a.get("ignore_errors"): return {"ok": False, "error": f"commande introuvable : {e}", "results": results}
    return {"ok": True, "mode": mode, "dry_run": dry_run, "results": results}


def current(home):
    if core.IS_WINDOWS:
        r = subprocess.run(["schtasks", "/Query", "/TN", TASK, "/FO", "LIST"], capture_output=True, text=True, **hidden_kwargs())
        if r.returncode != 0: return "manual"
        return "boot" if "SYSTEM" in r.stdout.upper() else "login"
    if os.path.exists(f"/etc/systemd/system/{UNIT}"): return "boot"
    if (pathlib.Path.home() / ".config/systemd/user" / UNIT).exists(): return "login"
    return "manual"
