"""Diagnostic du LANCEMENT du worker : qui l'a lance, dans quelle session Windows, par quel mecanisme, et ce qui est installe pour CE compte et pour la
MACHINE entiere. Sert a comprendre « le worker ne demarre pas a l'ouverture de session » (PC partages : comptes eleves, session differente de celle qui
a installe).

- `record(home, how)` : une ligne JSON par lancement dans <dossier>/logs/launch.log (utilisateur, session, eleve/admin, PID, parent, EXE, mecanisme).
- `snapshot(home)`   : etat complet relu sur le systeme (rien n'est devine ; inaccessible = dit tel quel).
- `summary(home)`    : version courte, envoyee au tableau de bord (sans chemin complet).
Lecture seule (sauf le journal) ; aucun droit administrateur requis ; une erreur d'une sonde n'empeche jamais les autres."""
import getpass, json, os, pathlib, subprocess, sys, time
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core

MAX_LINES = 300
HOW_ENV = "OFSI_LAUNCH_HOW"                 # pose par celui qui lance (start_background, cle Run, setup, interface) ; absent = lancement direct


def _q(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **hidden_kwargs())
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e: return -1, f"{type(e).__name__}: {e}"


def _session_id():
    if not core.IS_WINDOWS: return os.environ.get("XDG_SESSION_ID", "")
    try:
        import ctypes
        sid = ctypes.c_uint32(); ok = ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid))
        return int(sid.value) if ok else ""
    except Exception: return ""


def _is_admin():
    try:
        from distributed.exe import autostart; return autostart.is_admin()
    except Exception: return False


def identity():
    """Compte, session et droits du processus courant."""
    try: user = getpass.getuser()
    except Exception: user = os.environ.get("USERNAME", "")
    sess = _session_id()
    return {"user": user, "domain": os.environ.get("USERDOMAIN", ""), "session": sess,
            "session_kind": ("services (session 0 : aucun bureau)" if sess == 0 else "session interactive") if core.IS_WINDOWS and sess != "" else "",
            "admin": _is_admin(), "pid": os.getpid(), "ppid": os.getppid() if hasattr(os, "getppid") else None,
            "exe": sys.executable, "frozen": core.FROZEN, "cwd": os.getcwd()}


def record(home, how=None, **extra):
    """Ajoute une ligne au journal des lancements (borne a MAX_LINES)."""
    how = how or os.environ.get(HOW_ENV) or "direct (double-clic, terminal ou tache planifiee)"
    row = {"t": core.now_iso(), "how": how, **identity(), **extra}
    from distributed.common import logpolicy
    if not logpolicy.enabled_home(home.root): return row                   # journaux desactives (defaut) : rien sur le disque
    f = pathlib.Path(home.root) / "logs" / "launch.log"
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()[-(MAX_LINES - 1):] if f.exists() else []
        lines.append(json.dumps(row, ensure_ascii=False)); f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError: pass
    return row


def history(home, n=10):
    f = pathlib.Path(home.root) / "logs" / "launch.log"
    out = []
    try:
        for l in f.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]:
            try: out.append(json.loads(l))
            except ValueError: pass
    except OSError: pass
    return out


def _profiles():
    """Comptes ayant un profil sur ce PC, et si OFSI y est installe (lisible ou non sans droits administrateur)."""
    if not core.IS_WINDOWS: return []
    root = pathlib.Path(os.environ.get("SystemDrive", "C:") + "\\Users"); out = []
    skip = {"public", "default", "default user", "all users", "defaultapppool"}
    try: dirs = sorted(d for d in root.iterdir() if d.is_dir() and d.name.lower() not in skip)
    except OSError: return []
    me = pathlib.Path(os.environ.get("USERPROFILE", "")).name.lower()
    for d in dirs:
        st = "inaccessible (autre compte, droits administrateur requis)"
        try:
            p = d / "AppData" / "Local" / "OFSI" / "worker.json"
            st = "OFSI installe" if p.exists() else "pas d'OFSI"
        except OSError: pass
        out.append({"account": d.name, "current": d.name.lower() == me, "ofsi": st})
    return out


def _sessions():
    """Sessions ouvertes sur le PC (query user ; absent sur certaines editions Famille)."""
    if not core.IS_WINDOWS: return ""
    rc, out = _q(["query", "user"])
    return out.strip()[:1500] if rc in (0, 1) and out.strip() else "indisponible (commande « query user » absente ou refusee)"


def _machine_wide():
    """Mecanismes valables pour TOUS les comptes (exigent l'administrateur pour etre crees)."""
    if not core.IS_WINDOWS: return []
    found = []
    rc, out = _q(["reg", "query", r"HKLM\Software\Microsoft\Windows\CurrentVersion\Run", "/v", "OpenFrontSI"])
    if rc == 0: found.append("cle Run de la MACHINE (tous les comptes)")
    common = pathlib.Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft/Windows/Start Menu/Programs/StartUp"
    try:
        if any(("ofsi" in f.name.lower() or "openfront" in f.name.lower()) for f in common.iterdir()): found.append("raccourci du dossier Demarrage COMMUN")
    except OSError: pass
    rc, out = _q(["schtasks", "/Query", "/FO", "CSV", "/NH"], timeout=30)
    if rc == 0:
        names = sorted({l.split(",")[0].strip('"') for l in out.splitlines() if "openfront" in l.lower() or "ofsi" in l.lower()})
        for n in names: found.append(f"tache planifiee {n}")
    return found


def snapshot(home):
    """Etat complet, lisible par une personne (OFSI-Setup diag-launch) et par le support."""
    from distributed.exe import autostart, supervisor
    try: au = autostart.describe(home)
    except Exception as e: au = {"mode": "erreur", "via": [], "detail": f"{type(e).__name__}: {e}", "problems": []}
    try: st = supervisor.status(home)
    except Exception as e: st = {"running": None, "state": f"inconnu ({e})"}
    cfg = core.read_json(home.config, {}) or {}
    inst_user = pathlib.Path(home.root).parts[2] if core.IS_WINDOWS and len(pathlib.Path(home.root).parts) > 2 and pathlib.Path(home.root).parts[1].lower() == "users" else ""
    return {"now": core.now_iso(), "identity": identity(), "install": {"home": str(home.root), "installed_for_account": inst_user, "per_user": "appdata" in str(home.root).lower(),
                                                                      "configured": bool(cfg.get("coordinator")), "name": cfg.get("name", "")},
            "worker": {"running": st.get("running"), "state": st.get("state"), "supervised": st.get("supervised"), "last_exit": st.get("last_exit"), "reason": st.get("reason", "")},
            "autostart_this_account": au, "autostart_machine_wide": _machine_wide(), "profiles": _profiles(), "sessions": _sessions(), "launches": history(home, 15)}


def summary(home):
    """Version courte pour le tableau de bord : aucun chemin, aucun nom d'autre compte (seulement des nombres)."""
    try:
        idt = identity(); last = (history(home, 1) or [{}])[-1]; prof = _profiles(); mw = _machine_wide()
        others = [p for p in prof if not p["current"]]
        return {"user": idt["user"][:32], "session": idt["session"], "admin": bool(idt["admin"]), "last_launch": {"t": last.get("t", ""), "how": str(last.get("how", ""))[:60],
                "user": str(last.get("user", ""))[:32], "session": last.get("session", "")},
                "per_user_install": "appdata" in str(home.root).lower(), "other_accounts": len(others),
                "other_accounts_with_ofsi": sum(1 for p in others if p["ofsi"] == "OFSI installe"), "machine_wide": mw[:5]}
    except Exception as e: return {"error": f"{type(e).__name__}: {e}"[:160]}


def render(snap):
    """Texte pour la console."""
    i, ins, w, au = snap["identity"], snap["install"], snap["worker"], snap["autostart_this_account"]
    L = ["=== Diagnostic du lancement OFSI ===",
         f"Compte courant      : {i['domain']}\\{i['user']} | session {i['session']} {i['session_kind']} | {'ADMINISTRATEUR' if i['admin'] else 'utilisateur standard'}",
         f"Installation        : {ins['home']} ({'propre au compte ' + ins['installed_for_account'] if ins['per_user'] else 'commune'})",
         f"Worker              : {'EN MARCHE' if w['running'] else 'ARRETE'} ({w.get('state')}) {w.get('reason') or ''}",
         f"Demarrage auto (ce compte) : {au.get('mode')} - {au.get('detail') or ''}"]
    for pb in au.get("problems", []): L.append(f"   ATTENTION : {pb}")
    L.append("Demarrage auto (tous les comptes) : " + (", ".join(snap["autostart_machine_wide"]) or "AUCUN (le worker ne demarrera pas pour les autres comptes)"))
    if snap["profiles"]:
        L.append("Comptes de ce PC :")
        for p in snap["profiles"]: L.append(f"   {'*' if p['current'] else ' '} {p['account']:24} {p['ofsi']}")
    if ins["per_user"] and any(not p["current"] for p in snap["profiles"]):
        L.append("=> Installation PAR COMPTE : quand un AUTRE compte ouvre sa session, rien ne demarre. Solutions : installer aussi sous ce compte, "
                 "ou (administrateur) `OFSI-Setup autostart boot --yes` pour un demarrage au boot pour tous.")
    L.append("Sessions ouvertes :\n   " + snap["sessions"].replace("\n", "\n   "))
    L.append("Derniers lancements (le plus recent en bas) :")
    for r in snap["launches"]: L.append(f"   {r.get('t')} | {r.get('how')} | {r.get('user')} | session {r.get('session')} | {'admin' if r.get('admin') else 'standard'} | pid {r.get('pid')}")
    if not snap["launches"]: L.append("   (aucun lancement enregistre : versions anterieures du Setup)")
    return "\n".join(L)
