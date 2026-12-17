"""Bridage d'energie Windows (EcoQoS / « mode efficacite ») : desactive pour le worker et l'arbre de processus de ses taches.

Constat (2026-12, Core Ultra 7 155H) : les moteurs node.exe lances en arriere-plan (worker sans fenetre, tache planifiee) etaient classes « arriere-plan »
par Windows 11 et places sur les coeurs basse consommation a frequence reduite : ~1/3 de coeur chacun, debit divise par 3 a 7.
`SetProcessInformation(ProcessPowerThrottling)` avec ControlMask = EXECUTION_SPEED (+ IGNORE_TIMER_RESOLUTION) et StateMask = 0 retire explicitement ce
bridage, processus par processus, SANS droits administrateur (pour les processus du meme compte). Le reglage n'est pas herite de facon fiable par les
enfants : on l'applique periodiquement a tous les descendants de la tache (instantane Toolhelp32). La priorite (profil eco du superviseur) n'est PAS
modifiee. Hors Windows, ou si l'API manque (Windows < 10 1709) : rien, sans erreur."""
import ctypes, os, sys

ProcessPowerThrottling = 4
PROCESS_POWER_THROTTLING_CURRENT_VERSION = 1
EXECUTION_SPEED = 0x1
IGNORE_TIMER_RESOLUTION = 0x4
PROCESS_SET_INFORMATION = 0x0200
TH32CS_SNAPPROCESS = 0x2
INVALID_HANDLE = ctypes.c_void_p(-1).value


class PROCESS_POWER_THROTTLING_STATE(ctypes.Structure):
    _fields_ = [("Version", ctypes.c_ulong), ("ControlMask", ctypes.c_ulong), ("StateMask", ctypes.c_ulong)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("th32ProcessID", ctypes.c_ulong), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong), ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", ctypes.c_ulong), ("szExeFile", ctypes.c_wchar * 260)]


def disabled_state():
    """Etat « pas de bridage » : on prend la main sur la vitesse d'execution (et la resolution du minuteur) et on la laisse a pleine vitesse."""
    return PROCESS_POWER_THROTTLING_STATE(PROCESS_POWER_THROTTLING_CURRENT_VERSION, EXECUTION_SPEED | IGNORE_TIMER_RESOLUTION, 0)


class WinBackend:
    """Acces kernel32 par ctypes. `k32` injectable (tests sur Linux)."""
    def __init__(self, k32=None):
        self.k = k32 if k32 is not None else ctypes.WinDLL("kernel32", use_last_error=True)
        if not hasattr(self.k, "SetProcessInformation"): raise OSError("SetProcessInformation absent (Windows < 8)")
        if k32 is None:                                  # HANDLE = pointeur : sans ces types, ctypes tronquerait a 32 bits (Windows 64 bits)
            H, k = ctypes.c_void_p, self.k
            k.GetCurrentProcess.restype = H; k.GetCurrentProcess.argtypes = []
            k.OpenProcess.restype = H; k.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            k.CloseHandle.argtypes = [H]; k.CreateToolhelp32Snapshot.restype = H; k.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
            k.SetProcessInformation.argtypes = [H, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
            k.Process32FirstW.argtypes = [H, ctypes.c_void_p]; k.Process32NextW.argtypes = [H, ctypes.c_void_p]

    def current(self): return self.k.GetCurrentProcess()

    def open(self, pid): return self.k.OpenProcess(PROCESS_SET_INFORMATION, False, int(pid))

    def close(self, h):
        try: self.k.CloseHandle(h)
        except Exception: pass

    def unthrottle(self, h):
        st = disabled_state()
        return bool(self.k.SetProcessInformation(h, ProcessPowerThrottling, ctypes.byref(st), ctypes.sizeof(st)))

    def processes(self):
        """[(pid, ppid, exe)] de tous les processus (instantane Toolhelp32)."""
        snap = self.k.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE: return []
        out = []
        try:
            e = PROCESSENTRY32W(); e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = self.k.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                out.append((int(e.th32ProcessID), int(e.th32ParentProcessID), e.szExeFile)); ok = self.k.Process32NextW(snap, ctypes.byref(e))
        finally: self.close(snap)
        return out


_BACKEND = {"b": None, "tried": False}


def backend(platform=None):
    """WinBackend sous Windows, None ailleurs (ou si l'API manque). Memorise."""
    if _BACKEND["tried"]: return _BACKEND["b"]
    _BACKEND["tried"] = True
    if (platform or sys.platform) != "win32": return None
    try: _BACKEND["b"] = WinBackend()
    except (OSError, AttributeError): _BACKEND["b"] = None
    return _BACKEND["b"]


def unthrottle_self(b=None):
    b = b if b is not None else backend()
    if b is None: return False
    try: return b.unthrottle(b.current())
    except Exception: return False


def descendants(procs, root):
    """Descendants de `root` (sans lui) dans [(pid, ppid, exe)]. Protege contre les cycles (reutilisation de pid sous Windows)."""
    kids = {}
    for pid, ppid, _ in procs:
        if pid != ppid: kids.setdefault(ppid, []).append(pid)
    out, seen, todo = [], {root}, list(kids.get(root, []))
    while todo:
        p = todo.pop()
        if p in seen: continue
        seen.add(p); out.append(p); todo.extend(kids.get(p, []))
    return out


def unthrottle_tree(root_pid, b=None):
    """Retire le bridage du processus de la tache et de tous ses descendants (python.exe -> node.exe...). Retourne le nombre de processus traites."""
    b = b if b is not None else backend()
    if b is None or not root_pid: return 0
    n = 0
    try: pids = [int(root_pid)] + descendants(b.processes(), int(root_pid))
    except Exception: pids = [int(root_pid)]
    for pid in pids:
        if pid == os.getpid(): continue
        h = None
        try:
            h = b.open(pid)
            if h and b.unthrottle(h): n += 1
        except Exception: pass
        finally:
            if h: b.close(h)
    return n
