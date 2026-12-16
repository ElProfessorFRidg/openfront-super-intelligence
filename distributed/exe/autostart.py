"""Modes de demarrage : manual (rien d'automatique), login (ouverture de session, sans admin), boot (avant login, administrateur + consentement), off.
Windows : planificateur de taches (schtasks) ; Linux : unite systemd (--user pour login, systemd systeme pour boot). --dry-run affiche exactement ce qui serait fait.
Un service SCM natif n'est pas implemente : la tache planifiee SYSTEM est le repli documente par le plan ; le verrou superviseur evite tout doublon."""
import getpass, os, pathlib, shlex, subprocess, sys
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core

TASK = "OpenFrontSI-Supervisor"                # distinct de l'ancienne tache 'OpenFrontSI-Worker' (autostart.ps1) : pas d'ecrasement
LEGACY_TASK = "OpenFrontSI-Worker"
WATCH_TASK = "OpenFrontSI-Watchdog"            # toutes les WATCH_MIN minutes : relance le superviseur s'il est mort (verrou = aucun doublon ; arret voulu respecte)
WATCH_MIN = 5
RUN_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run"; RUN_VALUE = "OpenFrontSI"   # repli quand le planificateur est interdit (PC d'entreprise : « Acces refuse »)
UNIT = "ofsi-worker.service"


def self_command(home, by="tache"):
    base = [core.self_exe(home)] if core.FROZEN else [sys.executable, "-X", "utf8", "-m", "distributed.exe"]
    return base + ["supervise", "--home", str(home.root), "--launched-by", by]


def run_key_command(home):
    """Commande de la cle Run : `start --autostart` lance le superviseur DETACHE puis se termine aussitot (aucune pause, aucune question)."""
    base = [core.self_exe(home)] if core.FROZEN else [sys.executable, "-X", "utf8", "-m", "distributed.exe"]
    return subprocess.list2cmdline(base + ["start", "--autostart", "--home", str(home.root)])


def _run_key(op, home=None):
    """op = query|add|delete sur HKCU\\...\\Run (aucun droit administrateur requis). Retourne (ok, sortie)."""
    cmd = {"query": ["reg", "query", RUN_KEY, "/v", RUN_VALUE],
           "add": ["reg", "add", RUN_KEY, "/v", RUN_VALUE, "/t", "REG_SZ", "/d", run_key_command(home) if home else "", "/f"],
           "delete": ["reg", "delete", RUN_KEY, "/v", RUN_VALUE, "/f"]}[op]
    try: r = subprocess.run(cmd, capture_output=True, text=True, **hidden_kwargs()); return r.returncode == 0, (r.stdout or "") + (r.stderr or "")
    except OSError as e: return False, str(e)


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
        tr = subprocess.list2cmdline(self_command(home)); wtr = subprocess.list2cmdline(self_command(home, "watchdog"))
        if mode in ("manual", "off"):
            acts.append({"run": ["schtasks", "/Delete", "/TN", TASK, "/F"], "ignore_errors": True})
            acts.append({"run": ["schtasks", "/Delete", "/TN", WATCH_TASK, "/F"], "ignore_errors": True})
        elif mode == "login":
            acts.append({"run": ["schtasks", "/Create", "/TN", TASK, "/TR", tr, "/SC", "ONLOGON", "/RL", "LIMITED", "/F"]})
            acts.append({"run": ["schtasks", "/Create", "/TN", WATCH_TASK, "/TR", wtr, "/SC", "MINUTE", "/MO", str(WATCH_MIN), "/RL", "LIMITED", "/F"], "ignore_errors": True})
        else:
            acts.append({"run": ["schtasks", "/Create", "/TN", TASK, "/TR", tr, "/SC", "ONSTART", "/RU", "SYSTEM", "/RL", "HIGHEST", "/F"], "needs_admin": True})
            acts.append({"run": ["schtasks", "/Create", "/TN", WATCH_TASK, "/TR", wtr, "/SC", "MINUTE", "/MO", str(WATCH_MIN), "/RU", "SYSTEM", "/RL", "HIGHEST", "/F"], "needs_admin": True, "ignore_errors": True})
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
    if core.IS_WINDOWS and not dry_run and mode in ("manual", "off", "boot"): _run_key("delete")      # un seul mecanisme actif a la fois
    fell_back = False
    for a in acts:
        if dry_run: results.append({"dry_run": a}); continue
        if fell_back and WATCH_TASK in a.get("run", []): continue          # planificateur interdit : pas de tache de surveillance possible (cle Run seule)
        if a.get("only_if_exists") and not os.path.exists(a["only_if_exists"]): continue
        if a.get("needs_admin") and not is_admin(): results.append({"skipped": a, "reason": "droits administrateur requis"}); continue
        try:
            if "write" in a: p = pathlib.Path(a["write"]); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(a["content"], encoding="utf-8"); results.append({"wrote": a["write"]})
            elif "remove" in a:
                pathlib.Path(a["remove"]).unlink(missing_ok=True); results.append({"removed": a["remove"]})
            else:
                r = subprocess.run(a["run"], capture_output=True, text=True, **hidden_kwargs())
                if r.returncode != 0 and core.IS_WINDOWS and mode == "login" and a["run"][:4] == ["schtasks", "/Create", "/TN", TASK]:
                    ok, out = _run_key("add", home)              # planificateur interdit (strategie d'entreprise) : cle Run de l'utilisateur, sans droits admin
                    if ok: fell_back = True; results.append({"fallback": "run_key", "schtasks_error": (r.stderr or r.stdout).strip()[:200]}); continue
                    return {"ok": False, "error": f"planificateur : {(r.stderr or r.stdout).strip()[:200]} ; cle Run : {out.strip()[:200]}", "results": results}
                if r.returncode != 0 and not a.get("ignore_errors"): return {"ok": False, "error": f"{' '.join(a['run'])} : {(r.stderr or r.stdout).strip()[:300]}", "results": results}
                results.append({"ran": a["run"], "rc": r.returncode})
        except FileNotFoundError as e: 
            if not a.get("ignore_errors"): return {"ok": False, "error": f"commande introuvable : {e}", "results": results}
    return {"ok": True, "mode": mode, "dry_run": dry_run, "results": results}


APPROVED_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"     # onglet « Demarrage » du Gestionnaire des taches


def _q(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", **hidden_kwargs()); return r.returncode, (r.stdout or "") + (r.stderr or "")
    except OSError as e: return 1, str(e)


def _task_xml_state(name=TASK):
    """Etat de la tache planifiee depuis sa definition XML (independante de la langue de Windows) : {enabled, system} ou None si absente.
    La sortie /V /FO LIST contient toujours des « Disabled » sans rapport (inactivite, suppression...) : elle faisait croire a une tache desactivee."""
    rc, out = _q(["schtasks", "/Query", "/TN", name, "/XML"])
    if rc != 0: return None
    x = out.replace("\x00", ""); import re as _re
    sett = _re.search(r"<Settings>(.*?)</Settings>", x, _re.S); en = _re.search(r"<Enabled>\s*(true|false)\s*</Enabled>", sett.group(1) if sett else "", _re.I)
    system = bool(_re.search(r"<UserId>\s*(S-1-5-18|SYSTEM|NT AUTHORITY\\SYSTEM)\s*</UserId>", x, _re.I))
    return {"enabled": not (en and en.group(1).lower() == "false"), "system": system}


def describe(home):
    """Etat REEL relu sur le systeme : {mode: login|boot|manual, via: [...], detail, problems: [...]}. Windows : tache planifiee (et si elle est
    DESACTIVEE), cle Run (et si elle est desactivee dans le Gestionnaire des taches ou pointe vers un EXE absent), ancienne tache, dossier Demarrage."""
    if not core.IS_WINDOWS:
        m = current(home); return {"mode": m, "via": [] if m == "manual" else ["systemd"], "detail": "", "problems": []}
    via, problems, mode = [], [], "manual"
    st = _task_xml_state()
    if st:
        if not st["enabled"]: problems.append("tache planifiee presente mais DESACTIVEE")
        else: via.append("tache planifiee"); mode = "boot" if st["system"] else "login"
    rc, out = _q(["reg", "query", RUN_KEY, "/v", RUN_VALUE])
    if rc == 0:
        rc2, out2 = _q(["reg", "query", APPROVED_KEY, "/v", RUN_VALUE])
        disabled = False
        if rc2 == 0:
            import re as _re
            m = _re.search(r"REG_BINARY\s+([0-9A-Fa-f]{2})", out2); disabled = bool(m and int(m.group(1), 16) & 1)
        exe = core.self_exe(home)
        if disabled: problems.append("cle Run DESACTIVEE dans le Gestionnaire des taches (onglet Demarrage)")
        elif exe and core.FROZEN and exe.lower() not in out.lower(): problems.append("cle Run pointant vers un autre EXE")
        else:
            via.append("cle Run (ouverture de session)")
            if mode == "manual": mode = "login"
    if _q(["schtasks", "/Query", "/TN", LEGACY_TASK])[0] == 0: via.append("ancienne tache OpenFrontSI-Worker")
    try:
        sf = pathlib.Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup"
        if any(("ofsi" in f.name.lower() or "openfront" in f.name.lower()) for f in sf.iterdir()): via.append("raccourci du dossier Demarrage")
    except OSError: pass
    return {"mode": mode, "via": via, "detail": ", ".join(via) if via else "aucun mecanisme actif", "problems": problems}


def current(home):
    if core.IS_WINDOWS:
        st = _task_xml_state()
        if not st or not st["enabled"]: return "login" if _run_key("query")[0] else "manual"      # cle Run = ouverture de session (repli sans planificateur)
        return "boot" if st["system"] else "login"
    if os.path.exists(f"/etc/systemd/system/{UNIT}"): return "boot"
    if (pathlib.Path.home() / ".config/systemd/user" / UNIT).exists(): return "login"
    return "manual"
