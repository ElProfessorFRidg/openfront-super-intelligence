"""Socle commun des EXE OpenFront SI (Connect, Setup, Manager, Worker/superviseur, Updater) : bibliotheque standard uniquement, Windows ET Linux.
Codes de sortie documentes (stables), sortie JSON, expurgation des secrets, resolution du dossier d'installation."""
import json, os, pathlib, re, sys, time

EXE_VERSION = "2.0.0"
PROTOCOL = 1

# Codes de sortie (stables : documentes dans distributed/exe/README.md)
EXIT_OK = 0
EXIT_ERROR = 1          # erreur interne / inattendue
EXIT_USAGE = 2          # arguments invalides
EXIT_NETWORK = 10       # diagnostic reseau : au moins une etape bloquante
EXIT_PREREQ = 11        # prerequis manquant (setup --check)
EXIT_CONFIG = 12        # configuration absente ou invalide
EXIT_RUNNING = 13       # deja en cours / pas en cours selon la commande
EXIT_VERIFY = 14        # signature / empreinte invalide (updater)
EXIT_FATAL_WORKER = 2   # le worker lui-meme : erreur fatale, ne pas relancer (contrat de worker.py)

FROZEN = bool(getattr(sys, "frozen", False))
IS_WINDOWS = os.name == "nt"


def default_home(env=None):
    """Dossier d'installation. Priorite : OFSI_HOME ; dossier courant s'il contient deja worker.json (installation v1.4 reutilisee sur place) ;
    sinon emplacement utilisateur par defaut (Windows : %LOCALAPPDATA%\\OFSI ; Linux : $XDG_DATA_HOME/ofsi ou ~/.local/share/ofsi)."""
    env = os.environ if env is None else env
    if env.get("OFSI_HOME"): return pathlib.Path(env["OFSI_HOME"]).expanduser().resolve()
    cwd = pathlib.Path.cwd()
    if (cwd / "worker.json").exists(): return cwd.resolve()
    if IS_WINDOWS:
        base = env.get("LOCALAPPDATA") or str(pathlib.Path.home() / "AppData" / "Local")
        return pathlib.Path(base) / "OFSI"
    return pathlib.Path(env.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local" / "share") / "ofsi"


def launched_by_double_click():
    """Windows : vrai si la console a ete creee POUR ce processus (double-clic dans l'Explorateur) ; elle se fermerait alors des la fin du programme,
    sans laisser lire le message. Faux dans un terminal deja ouvert (cmd/PowerShell), hors Windows, ou pour un EXE non compile."""
    if not (IS_WINDOWS and FROZEN): return False
    try:                                                                  # sortie lue par un autre programme (updater, tests, --json) : jamais de pause
        if not (sys.stdin and sys.stdin.isatty() and sys.stdout and sys.stdout.isatty()): return False
    except (AttributeError, ValueError, OSError): return False
    try:
        import ctypes
        buf = (ctypes.c_uint32 * 4)(); n = ctypes.windll.kernel32.GetConsoleProcessList(buf, 4)
        return n <= 2          # EXE onefile : chargeur PyInstaller + processus Python partagent la console (n = 2 apres un double-clic, >= 3 dans un terminal)
    except Exception: return False


def pause_before_close(rc=0, force=False):
    """Garde la fenetre ouverte apres un double-clic : resume du resultat puis Entree. Ne fait rien dans un terminal deja ouvert."""
    if not (force or launched_by_double_click()): return
    try:
        print("\n" + ("Termine." if rc == 0 else f"Termine avec une erreur (code {rc}) : lisez le message ci-dessus."))
        input("Appuyez sur Entree pour fermer cette fenetre...")
    except (EOFError, KeyboardInterrupt, OSError): pass


def installed_exe(home):
    """Copie installee de l'EXE. Windows, dossier par defaut (%LOCALAPPDATA%\OFSI) : %LOCALAPPDATA%\Programs\OpenFrontSI\OFSI-Setup.exe,
    l'emplacement standard des applications par utilisateur (VS Code, Discord...). Un EXE qui se copie dans un dossier de DONNEES puis s'inscrit au
    demarrage est le schema type d'un cheval de Troie pour Defender (« Trojan:Win32/Bearfoos.A!ml » mesure le 2026-12-07). Sinon : <dossier>/bin."""
    name = "OFSI-Setup.exe" if IS_WINDOWS else "OFSI-Setup"; root = pathlib.Path(home.root)
    la = os.environ.get("LOCALAPPDATA", "")
    same = lambda a, b: os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))      # realpath : chemin court (RUNNER~1) = chemin long
    if IS_WINDOWS and la and same(str(root.parent), la):
        return pathlib.Path(os.path.realpath(la)) / "Programs" / "OpenFrontSI" / name
    return root / "bin" / name


def legacy_exe(home): return pathlib.Path(home.root) / "bin" / ("OFSI-Setup.exe" if IS_WINDOWS else "OFSI-Setup")


def self_exe(home=None):
    """Executable a utiliser pour se relancer (demarrage automatique, superviseur). Si une COPIE stable a ete installee dans le dossier (`bin/OFSI-Setup`),
    on l'utilise : l'EXE telecharge peut etre supprime ou deplace sans casser le demarrage automatique. Sinon : l'executable courant."""
    if FROZEN and home is not None:
        for p in (installed_exe(home), legacy_exe(home)):                  # nouvel emplacement, puis ancien (installations existantes)
            if p.is_file(): return str(p)
    return sys.executable


def install_self(home):
    """Copie l'EXE en cours d'execution vers `<dossier>/bin/OFSI-Setup(.exe)` (nom stable, sans le code de connexion). Sans effet hors EXE compile."""
    if not FROZEN: return None
    import shutil
    dst = installed_exe(home); dst.parent.mkdir(parents=True, exist_ok=True)
    src = pathlib.Path(sys.executable).resolve()
    if src == dst.resolve(): return str(dst)
    for old in dst.parent.glob(dst.name + ".old-*"):                     # anciennes copies mises de cote (plus utilisees apres redemarrage)
        try: old.unlink()
        except OSError: pass
    try: (pathlib.Path(home.root) / "app-versions" / "current.json").unlink(missing_ok=True)   # copie installee = reference : plus de relance de l'ancienne version A/B (maybe_reexec)
    except OSError: pass
    tmp = dst.with_name(dst.name + ".part"); shutil.copy2(src, tmp)
    try: os.replace(tmp, dst)
    except PermissionError:
        # Windows : un EXE EN COURS D'EXECUTION (superviseur, etape GPU detachee...) ne peut pas etre ecrase, mais il peut etre RENOMME :
        # l'ancien est mis de cote (supprime au prochain lancement), le nouveau prend sa place ; les processus deja lances gardent l'ancien.
        dst.replace(dst.with_name(f"{dst.name}.old-{os.getpid()}")); os.replace(tmp, dst)
    try: write_json_atomic(dst.with_name("OFSI-Setup.build.json"), {"agent": _embedded_agent(), "installed": now_iso()})
    except Exception: pass
    return str(dst)


def _embedded_agent():
    try:
        from distributed.worker.worker import AGENT_VERSION
        return AGENT_VERSION
    except Exception: return ""


def _vk(v):
    try: return tuple(int(x) for x in str(v).split("."))
    except ValueError: return (0,)


def installed_copy_outdated(home):
    """True si l'EXE lance (nouvelle version telechargee) differe de la copie installee `bin/OFSI-Setup` : le worker (inclus dans l'EXE) doit etre
    remplace puis redemarre. False hors EXE compile, ou quand l'EXE lance EST la copie installee."""
    if not FROZEN: return False
    import hashlib
    dst = installed_exe(home); src = pathlib.Path(sys.executable).resolve()
    if not dst.is_file(): return True
    if src == dst.resolve(): return False
    inst = (read_json(dst.with_name("OFSI-Setup.build.json"), {}) or {}).get("agent", "")
    if inst and _embedded_agent() and _vk(_embedded_agent()) < _vk(inst): return False   # EXE plus ANCIEN que la copie installee (vieux telechargement) : jamais de retour en arriere
    if src.stat().st_size != dst.stat().st_size: return True
    h = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
    return h(src) != h(dst)


class Home:
    """Disposition d'une installation : config, donnees du worker, versions A/B, sauvegardes. Les checkpoints/jetons ne sont jamais ecrases."""
    def __init__(self, root):
        self.root = pathlib.Path(root).resolve()
        self.config = self.root / "worker.json"
        self.data = self.root / "worker-data"
        self.supervisor_dir = self.root / "supervisor"
        self.versions = self.root / "app-versions"
        self.backups = self.root / "backups"
    def ensure(self):
        for d in (self.root, self.data, self.supervisor_dir): d.mkdir(parents=True, exist_ok=True)
        return self


SECRET_KEYS = re.compile(r"(token|secret|password|passwd|authorization|api[_-]?key|private)", re.I)


def redact_url(u):
    """Retire user:motdepasse@ d'une URL (proxy)."""
    return re.sub(r"(://)[^/@\s]*@", r"\1***@", u) if isinstance(u, str) else u


def redact(obj):
    """Copie profonde sans secrets : cles sensibles -> '***', URL sans identifiants. Utilisee par les journaux, diagnostics et export-support."""
    if isinstance(obj, dict): return {k: ("***" if SECRET_KEYS.search(str(k)) and v not in (None, "", False) else redact(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [redact(x) for x in obj]
    return redact_url(obj)


def emit(obj, as_json, human=None, out=None):
    out = out or sys.stdout
    if as_json: out.write(json.dumps(redact(obj), indent=1, ensure_ascii=False) + "\n")
    elif human: out.write(human + "\n")
    else: out.write(json.dumps(redact(obj), indent=1, ensure_ascii=False) + "\n")
    out.flush()


def read_json(path, default=None):
    try: return json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError): return default


_SECRET_FIELDS = ("enroll_token", "token", "worker_token", "admin_token")     # champs qui rendent un fichier JSON confidentiel (0600)


def write_json_atomic(path, obj):
    """Ecriture atomique (fichier temporaire + os.replace) : une coupure ne laisse jamais un JSON tronque.
    Un fichier qui contient un secret (jeton) est cree 0600 des le depart puis restreint (ACL Windows) : os.replace remettait les droits par defaut
    et rendait le jeton d'enrolement lisible par tout compte local (audit)."""
    p = pathlib.Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    secret = isinstance(obj, dict) and any(obj.get(k) for k in _SECRET_FIELDS)
    tmp = p.with_name(p.name + ".tmp")
    data = json.dumps(obj, indent=1, ensure_ascii=False).encode("utf-8")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600 if secret else 0o644)
    with os.fdopen(fd, "wb") as f: f.write(data)
    if secret and not IS_WINDOWS: os.chmod(tmp, 0o600)
    os.replace(tmp, p)
    if secret:
        try:
            from distributed.exe import secrets as _sec
            _sec.restrict_file(p)
        except Exception: pass


def now_iso(): return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def pid_alive(pid):
    try: pid = int(pid)
    except (TypeError, ValueError): return False
    if pid <= 0: return False
    if IS_WINDOWS:
        import ctypes
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h: return False
        code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
        return bool(ok) and code.value == 259                                  # STILL_ACTIVE
    try: os.kill(pid, 0)
    except ProcessLookupError: return False
    except PermissionError: return True
    return True
