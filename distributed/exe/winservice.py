"""Vrai service Windows (SCM) pour le demarrage AVANT ouverture de session, sans pywin32 (ctypes). Nom : OpenFrontSIWorker.
Le service execute le superviseur existant ; STOP/SHUTDOWN => arret gracieux (checkpoint) ; suspension (PBT_APMSUSPEND) => pause + checkpoint, reprise automatique au reveil.
Installation : administrateur + consentement (--yes). Le dossier des binaires est verrouille par ACL (ecriture : SYSTEM/Administrateurs seulement) pour qu'un utilisateur standard
ne puisse pas remplacer du code execute avec des privileges. Le compte de service a SES PROPRES reglages proxy/secrets : tester `connect` sous ce compte.
Sous Linux, l'equivalent est l'unite systemd (autostart.py) ; ce module n'y fait que produire le plan."""
import os, pathlib, subprocess, sys, threading, time
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core, supervisor

SERVICE_NAME = "OpenFrontSIWorker"
DISPLAY = "OpenFront SI Worker"
DESCRIPTION = "Noeud de calcul OpenFront SI (superviseur du worker). Arret propre avec checkpoint. Desinstallation : OFSI-Worker service uninstall."
MARKER = "PAUSE.by-service"


def stub_dir(home): return home.root / "service" / "OFSI-Worker"


def stub_exe(home): return stub_dir(home) / ("OFSI-Worker.exe" if core.IS_WINDOWS else "OFSI-Worker")


def find_worker_onedir():
    """Dossier onedir de OFSI-Worker (exe + _internal). Un service Windows exige un EXE onedir : avec onefile le SCM est attache au bootloader parent, pas au Python (erreur 1053)."""
    me = pathlib.Path(sys.executable).resolve()
    for c in (me.parent, me.parent / "OFSI-Worker", me.parent.parent / "OFSI-Worker"):
        if (c / "_internal").is_dir() and any((c / n).is_file() for n in ("OFSI-Worker.exe", "OFSI-Worker")): return c
    return None


def install_stub(home):
    """Copie l'EXE onedir dans <home>/service/ : chemin STABLE du service (non touche par les mises a jour des versions ; `service refresh` le renouvelle)."""
    src = find_worker_onedir()
    if not src: raise RuntimeError("EXE onedir OFSI-Worker introuvable : lancer cette commande depuis OFSI-Worker\\OFSI-Worker.exe (le service ne peut pas etre un EXE onefile)")
    import shutil
    d = stub_dir(home)
    if d.exists(): shutil.rmtree(d)
    d.parent.mkdir(parents=True, exist_ok=True); shutil.copytree(src, d); return stub_exe(home)


def service_command(home, exe=None):
    base = [exe or sys.executable] if core.FROZEN or exe else [sys.executable, "-X", "utf8", "-m", "distributed.exe"]
    return base + ["service", "run", "--home", str(home.root)]


def install_plan(home, account=None, password_env=None, exe=None):
    """Liste de commandes (pur, testable sous Linux). Compte par defaut : LocalSystem ; --account pour un compte dedie a moindres privileges (mot de passe via variable d'environnement, jamais en argument journalise)."""
    cmdline = subprocess.list2cmdline(service_command(home, exe))
    create = ["sc.exe", "create", SERVICE_NAME, "binPath=", cmdline, "start=", "delayed-auto", "DisplayName=", DISPLAY]
    if account: create += ["obj=", account] + (["password=", os.environ.get(password_env, "")] if password_env else [])
    plan = [create, ["sc.exe", "description", SERVICE_NAME, DESCRIPTION],
            ["sc.exe", "failure", SERVICE_NAME, "reset=", "3600", "actions=", "restart/30000/restart/60000/restart/300000"], ["sc.exe", "failureflag", SERVICE_NAME, "1"]]
    app = home.root
    for d in (home.versions, home.root / "bin", home.root / "service"):
        plan.append(["icacls.exe", str(d), "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX"])    # SYSTEM, Administrateurs : controle total ; Utilisateurs : lecture/execution
    return plan


def refresh(home):
    """Renouvelle le binaire du service apres une mise a jour (service arrete). Le service s'execute depuis <home>/service : les mises a jour des versions ne le remplacent pas seules."""
    if state() not in ("STOPPED", None): return {"ok": False, "error": "arreter le service d'abord (service stop)"}
    try: install_stub(home)
    except RuntimeError as e: return {"ok": False, "error": str(e)}
    return {"ok": True, "stub": str(stub_exe(home))}


def uninstall_plan(): return [["sc.exe", "stop", SERVICE_NAME], ["sc.exe", "delete", SERVICE_NAME]]


def _sc(args, check=False):
    r = subprocess.run(args, capture_output=True, text=True, **hidden_kwargs())
    if check and r.returncode != 0: raise RuntimeError(f"{args[0]} {' '.join(args[1:3])} : {(r.stdout + r.stderr).strip()[:300]}")
    return r


def state():
    """'RUNNING' | 'STOPPED' | 'START_PENDING' | ... | None si non installe."""
    if not core.IS_WINDOWS: return None
    r = _sc(["sc.exe", "query", SERVICE_NAME])
    if r.returncode != 0: return None
    for l in r.stdout.splitlines():
        if "STATE" in l: return l.split()[-1]
    return "UNKNOWN"


def install(home, account=None, password_env=None, dry_run=False, consent=False, exe=None):
    exe = exe or (str(stub_exe(home)) if core.FROZEN else None)
    plan = install_plan(home, account, password_env, exe)
    safe = [[("***" if i and c[i - 1] == "password=" else p) for i, p in enumerate(c)] for c in plan]
    if dry_run: return {"ok": True, "dry_run": True, "plan": safe}
    if not core.IS_WINDOWS: return {"ok": False, "error": "service Windows : utiliser `autostart boot` sous Linux (systemd)"}
    from distributed.exe import autostart
    if not consent: return {"ok": False, "error": "l'installation du service exige --yes (consentement explicite)", "plan": safe}
    if not autostart.is_admin(): return {"ok": False, "error": "droits administrateur requis (terminal en tant qu'administrateur)", "plan": safe}
    if state(): return {"ok": False, "error": f"le service {SERVICE_NAME} existe deja (uninstall d'abord)"}
    if not home.config.exists(): return {"ok": False, "error": "worker.json absent : lancer `setup --url ... --yes` d'abord"}
    home.versions.mkdir(parents=True, exist_ok=True); (home.root / "bin").mkdir(parents=True, exist_ok=True)
    if core.FROZEN:
        try: install_stub(home)
        except RuntimeError as e: return {"ok": False, "error": str(e)}
    done = []
    try:
        for c in plan:
            _sc(c, check=True); done.append(c[1] if c[0] == "sc.exe" else c[0])
    except RuntimeError as e:
        _sc(["sc.exe", "delete", SERVICE_NAME]); return {"ok": False, "error": str(e), "done": done}          # pas de service a moitie installe
    return {"ok": True, "installed": SERVICE_NAME, "start": "delayed-auto", "account": account or "LocalSystem"}


def uninstall(dry_run=False, home=None):
    if dry_run: return {"ok": True, "dry_run": True, "plan": uninstall_plan()}
    if not core.IS_WINDOWS: return {"ok": True, "note": "aucun service Windows"}
    if not state(): return {"ok": True, "already": True}
    _sc(["sc.exe", "stop", SERVICE_NAME])
    for _ in range(120):
        if state() in ("STOPPED", None): break
        time.sleep(1)
    r = _sc(["sc.exe", "delete", SERVICE_NAME])
    if r.returncode == 0:
        import shutil; shutil.rmtree(stub_dir(home or core.Home(core.default_home())).parent, ignore_errors=True)
    return {"ok": r.returncode == 0, "error": (r.stdout + r.stderr).strip()[:200] if r.returncode else ""}


def start(wait=60):
    _sc(["sc.exe", "start", SERVICE_NAME], check=True)
    for _ in range(wait * 2):
        if state() == "RUNNING": return {"ok": True}
        time.sleep(0.5)
    return {"ok": False, "error": f"etat {state()} apres {wait} s"}


def stop(wait=240):
    _sc(["sc.exe", "stop", SERVICE_NAME])
    for _ in range(wait * 2):
        if state() in ("STOPPED", None): return {"ok": True}
        time.sleep(0.5)
    return {"ok": False, "error": f"etat {state()} apres {wait} s"}


# ------------------------------------------------------------------ cote service (execute par le SCM)
def _slog(home, msg):
    """Journal du service (aucune console sous le SCM) : <home>/supervisor/service.log ; indispensable pour diagnostiquer un echec de demarrage."""
    try:
        home.supervisor_dir.mkdir(parents=True, exist_ok=True)
        with open(home.supervisor_dir / "service.log", "a", encoding="utf-8") as f: f.write(core.now_iso() + " " + msg + "\n")
    except OSError: pass


def run_service(home):
    _slog(home, f"demarrage pid={os.getpid()} exe={sys.executable} frozen={core.FROZEN}")
    try: return _run_service(home)
    except BaseException:
        import traceback; _slog(home, "ERREUR FATALE :\n" + traceback.format_exc()); raise


def _run_service(home):
    """Point d'entree `service run`. Hors SCM (lancement en console) : erreur 1063 -> on explique et on rend EXIT_USAGE."""
    if not core.IS_WINDOWS: print("`service run` n'existe que sous Windows", file=sys.stderr); return core.EXIT_USAGE
    import ctypes
    from ctypes import wintypes
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    SVC_WIN32_OWN = 0x10; ST_START_PENDING, ST_STOP_PENDING, ST_RUNNING, ST_STOPPED = 2, 3, 4, 1
    ACCEPT_STOP, ACCEPT_SHUTDOWN, ACCEPT_POWER = 0x1, 0x4, 0x40
    CTRL_STOP, CTRL_SHUTDOWN, CTRL_POWER, CTRL_INTERROGATE = 1, 5, 0x0D, 4
    PBT_SUSPEND, PBT_RESUME_AUTO = 4, 18

    class STATUS(ctypes.Structure):
        _fields_ = [(n, wintypes.DWORD) for n in ("dwServiceType", "dwCurrentState", "dwControlsAccepted", "dwWin32ExitCode", "dwServiceSpecificExitCode", "dwCheckPoint", "dwWaitHint")]
    MAIN = ctypes.WINFUNCTYPE(None, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR))
    HANDLER = ctypes.WINFUNCTYPE(wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID)
    class ENTRY(ctypes.Structure): _fields_ = [("lpServiceName", wintypes.LPWSTR), ("lpServiceProc", MAIN)]
    adv.RegisterServiceCtrlHandlerExW.restype = wintypes.HANDLE
    adv.RegisterServiceCtrlHandlerExW.argtypes = [wintypes.LPCWSTR, HANDLER, wintypes.LPVOID]
    adv.SetServiceStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(STATUS)]
    adv.StartServiceCtrlDispatcherW.argtypes = [ctypes.POINTER(ENTRY)]
    ctx = {"h": None, "check": 0, "rc": 0, "thread": None}
    status = STATUS(SVC_WIN32_OWN, ST_START_PENDING, 0, 0, 0, 0, 3000)

    def report(state, accepted=0, wait=0, exit_code=0):
        status.dwCurrentState = state; status.dwControlsAccepted = accepted; status.dwWaitHint = wait; status.dwWin32ExitCode = exit_code
        status.dwCheckPoint = 0 if state in (ST_RUNNING, ST_STOPPED) else ctx["check"] + 1; ctx["check"] = status.dwCheckPoint
        adv.SetServiceStatus(ctx["h"], ctypes.byref(status))

    def request_stop():
        report(ST_STOP_PENDING, 0, 30000); (home.supervisor_dir / "stop.request").write_text(core.now_iso())

    def handler(control, event_type, data, context):
        if control in (CTRL_STOP, CTRL_SHUTDOWN): request_stop()
        elif control == CTRL_POWER:
            if event_type == PBT_SUSPEND: supervisor.set_pause(home, True); (home.supervisor_dir / MARKER).write_text("1")                # checkpoint avant veille
            elif event_type == PBT_RESUME_AUTO and (home.supervisor_dir / MARKER).exists(): (home.supervisor_dir / MARKER).unlink(); supervisor.set_pause(home, False)
        elif control == CTRL_INTERROGATE: adv.SetServiceStatus(ctx["h"], ctypes.byref(status))
        return 0

    h_ref = HANDLER(handler)

    def service_main(argc, argv):
        _slog(home, "service_main appele par le SCM")
        ctx["h"] = adv.RegisterServiceCtrlHandlerExW(SERVICE_NAME, h_ref, None)
        if not ctx["h"]: _slog(home, f"RegisterServiceCtrlHandlerExW a echoue : {ctypes.get_last_error()}"); return
        report(ST_START_PENDING, 0, 5000)
        def _sup():
            os.environ["OFSI_RUN_MODE"] = "service"          # telemetrie de deploiement (hello du worker)
            try: ctx.update(rc=supervisor.run_supervisor(home))
            except BaseException:
                import traceback; _slog(home, "ERREUR superviseur :\n" + traceback.format_exc()); ctx.update(rc=1)
        t = threading.Thread(target=_sup, daemon=True); t.start(); ctx["thread"] = t
        report(ST_RUNNING, ACCEPT_STOP | ACCEPT_SHUTDOWN | ACCEPT_POWER)
        while t.is_alive():
            t.join(5)
            if status.dwCurrentState == ST_STOP_PENDING: report(ST_STOP_PENDING, 0, 30000)       # signale la progression : le checkpoint peut durer
        report(ST_STOPPED, 0, 0, 0 if ctx["rc"] in (0, 3) else 1066)

    m_ref = MAIN(service_main)
    table = (ENTRY * 2)(ENTRY(SERVICE_NAME, m_ref), ENTRY(None, MAIN()))
    if not adv.StartServiceCtrlDispatcherW(table):
        err = ctypes.get_last_error(); _slog(home, f"StartServiceCtrlDispatcherW a echoue : erreur {err}")
        print("Ce mode est lance par le Gestionnaire de services Windows (erreur %d). Utiliser `service install` puis `service start`." % err, file=sys.stderr)
        return core.EXIT_USAGE
    return core.EXIT_OK
