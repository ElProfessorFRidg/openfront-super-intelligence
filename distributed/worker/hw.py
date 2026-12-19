"""Detection materielle (bibliotheque standard, Linux et Windows) : CPU, coeurs, RAM, disque, GPU NVIDIA (nvidia-smi), PyTorch/CUDA, moteur OpenFront.
Aucune donnee personnelle (pas de nom d'utilisateur, pas d'adresse) : seulement des caracteristiques materielles."""
import glob, json, os, platform, shutil, struct, subprocess, sys, ctypes, pathlib, time
from distributed.common.protocol import hidden_kwargs


def ram_gb():
    """(total, disponible) en Go."""
    if sys.platform.startswith("win"):
        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS(); m.dwLength = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.ullTotalPhys / 2**30, 1), round(m.ullAvailPhys / 2**30, 1)
    try:
        info = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if l.split()}
        return round(info["MemTotal"] / 2**20, 1), round(info.get("MemAvailable", info["MemFree"]) / 2**20, 1)
    except Exception:
        try:
            tot = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, **hidden_kwargs()).stdout) / 2**30; return round(tot, 1), round(tot / 2, 1)
        except Exception: return 0.0, 0.0


def cpu_model():
    try:
        if sys.platform.startswith("linux"):
            for l in open("/proc/cpuinfo"):
                if l.startswith("model name"): return l.split(":", 1)[1].strip()
        if sys.platform.startswith("win"):
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"); name = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
            if name: return name
    except Exception: pass
    if sys.platform.startswith("win"):                                       # registre illisible : WMI (sans fenetre), puis la variable du systeme
        name = _ps_first("(Get-CimInstance Win32_Processor | Select-Object -First 1).Name")
        if name: return name
        if os.environ.get("PROCESSOR_IDENTIFIER"): return os.environ["PROCESSOR_IDENTIFIER"].strip()
    return platform.processor() or platform.machine() or None


def _ps_first(cmd, run=None):
    """Premiere ligne non vide d'une commande PowerShell (Windows), '' sinon. Lancee sans fenetre, 30 s au plus."""
    run = run or (lambda c: subprocess.run(c, capture_output=True, text=True, timeout=30, errors="replace", **hidden_kwargs()))
    try:
        r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd])
        return next((l.strip() for l in (r.stdout or "").splitlines() if l.strip()), "") if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError): return ""


def count_cores_ex(buf, size):
    """Coeurs PHYSIQUES dans le tampon de GetLogicalProcessorInformationEx(RelationProcessorCore) : suite d'enregistrements
    SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX {DWORD Relationship ; DWORD Size ; ...} ; un enregistrement Relationship=0 par coeur physique."""
    n = off = 0
    while off + 8 <= size:
        rel, sz = struct.unpack_from("<II", buf, off)
        if sz < 8: break                                                     # tampon incoherent : on s'arrete plutot que de boucler
        if rel == 0: n += 1
        off += sz
    return n or None


def _win_physical_cores():
    k32 = ctypes.windll.kernel32; n = ctypes.c_ulong(0)
    k32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(n))          # 1er appel : taille du tampon (ERROR_INSUFFICIENT_BUFFER attendu)
    if not n.value: return None
    buf = ctypes.create_string_buffer(n.value)
    if not k32.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(n)): return None
    return count_cores_ex(buf.raw, n.value)


def physical_cores():
    try:
        if sys.platform.startswith("linux"):
            pairs = set(); phys = core = None
            for l in open("/proc/cpuinfo"):
                if l.startswith("physical id"): phys = l.split(":")[1].strip()
                elif l.startswith("core id"): core = l.split(":")[1].strip(); pairs.add((phys, core))
            if pairs and None not in {p for p, _ in pairs}: return len(pairs)
            topo = set()                                                     # /proc/cpuinfo sans « physical id » (ARM, certaines VM) : topologie sysfs
            for d in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/topology"):
                try: topo.add((open(os.path.join(d, "physical_package_id")).read().strip(), open(os.path.join(d, "core_id")).read().strip()))
                except OSError: continue
            return len(topo) or len(pairs) or None
        if sys.platform.startswith("win"):
            n = _win_physical_cores()
            if n: return n
            v = _ps_first("(Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum")
            return int(v) if v.isdigit() and int(v) > 0 else None
        if sys.platform == "darwin":
            return int(subprocess.run(["sysctl", "-n", "hw.physicalcpu"], capture_output=True, text=True, timeout=10, **hidden_kwargs()).stdout.strip()) or None
    except Exception: pass
    return None


_GPU_CACHE = [0.0, []]


def gpus(max_age=0.0):
    """GPU NVIDIA via nvidia-smi (lance SANS fenetre). `max_age` : reutilise le dernier resultat s'il a moins de `max_age` secondes (live() est appele a chaque battement)."""
    if max_age and time.time() - _GPU_CACHE[0] < max_age: return _GPU_CACHE[1]
    res = _gpus(); _GPU_CACHE[0] = time.time(); _GPU_CACHE[1] = res; return res


def smi_candidates():
    """Emplacements de nvidia-smi : PATH, System32, NVSMI (anciens pilotes), magasin de pilotes DCH (DriverStore, pilotes recents : nvidia-smi n'y est
    parfois QUE la si System32 n'est pas dans le PATH du compte du service), Linux / WSL."""
    c = [shutil.which("nvidia-smi")]
    if sys.platform.startswith("win"):
        win = os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"
        c += [os.path.join(win, "System32", "nvidia-smi.exe"), os.path.join(os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or r"C:\Program Files", "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe")]
        try: c += sorted(glob.glob(os.path.join(win, "System32", "DriverStore", "FileRepository", "nv*", "nvidia-smi.exe")), key=lambda x: os.path.getmtime(x), reverse=True)
        except OSError: pass
    else: c += ["/usr/bin/nvidia-smi", "/usr/local/bin/nvidia-smi", "/usr/lib/wsl/lib/nvidia-smi", "/opt/nvidia/bin/nvidia-smi"]
    out = []
    for x in c:
        if x and x not in out and os.path.isfile(x): out.append(x)
    return out


def find_smi():
    c = smi_candidates(); return c[0] if c else None


# messages de nvidia-smi qui veulent dire « GPU present mais pas joignable MAINTENANT » (veille / economie d'energie, pilote en cours de chargement
# au demarrage avant l'ouverture de session, GPU perdu, mise a jour du pilote en cours) : on reessaie au lieu de conclure « pas de GPU »
_TRANSIENT = ("no devices were found", "couldn't communicate", "could not communicate", "gpu is lost", "unknown error", "driver/library version mismatch",
              "failed to initialize nvml", "nvml", "not loaded", "timed out", "insufficient permissions")


def smi_query(fields, retries=0, delay=4.0, sleep=time.sleep, run=None):
    """-> (lignes [[champs]], etat). etat : 'ok' | 'no_smi' (outil introuvable : pas de pilote NVIDIA) | 'transient' (GPU present mais injoignable :
    veille, pilote en chargement, GPU eteint) | 'error'. Chaque emplacement de nvidia-smi est essaye ; `retries` nouvelles tentatives espacees si transitoire."""
    run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=20, errors="replace", **hidden_kwargs()))
    exes = smi_candidates()
    if not exes: return [], "no_smi"
    state = "error"
    for attempt in range(retries + 1):
        if attempt: sleep(delay * attempt)
        for exe in exes:
            try: r = run([exe, f"--query-gpu={fields}", "--format=csv,noheader,nounits"])
            except subprocess.TimeoutExpired: state = "transient"; continue
            except (OSError, subprocess.SubprocessError): continue
            rows = [[x.strip() for x in l.split(",")] for l in (r.stdout or "").strip().splitlines() if l.strip() and "," in l]
            if r.returncode == 0 and rows: return rows, "ok"
            msg = ((r.stdout or "") + " " + (r.stderr or "")).lower()
            if r.returncode != 0 and any(t in msg for t in _TRANSIENT) or (r.returncode == 0 and not rows): state = "transient"
        if state != "transient": break
    return [], state


def pci_nvidia(run=None):
    """Cartes NVIDIA VUES PAR LE SYSTEME, meme sans pilote, desactivees ou en erreur : [{'name', 'status', 'ok'}]. Windows : peripheriques PnP
    (PCI\\VEN_10DE, classe Display) ; Linux : /sys/bus/pci (fabricant 0x10de, classe 0x03 affichage / 0x0302 calcul). [] = aucune ; None = inconnu."""
    if sys.platform.startswith("win"):
        ps = ("Get-CimInstance Win32_PnPEntity -Filter \"PNPDeviceID LIKE 'PCI\\\\VEN_10DE%'\" | Where-Object { $_.PNPClass -eq 'Display' -or $_.Service -match 'nvlddmkm' } | "
              "ForEach-Object { $_.Name + '|' + $_.Status + '|' + $_.ConfigManagerErrorCode }")
        run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=30, errors="replace", **hidden_kwargs()))
        try: r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps])
        except (OSError, subprocess.SubprocessError): return None
        if r.returncode != 0: return None
        out = []
        for l in (r.stdout or "").splitlines():
            p = l.strip().split("|")
            if len(p) >= 3 and p[0]:
                code = p[2].strip()
                out.append({"name": p[0].strip(), "status": {"0": "ok", "22": "desactive", "28": "pilote absent", "43": "arrete par Windows (erreur 43)", "45": "non connecte",
                                                              "24": "absent ou eteint"}.get(code, f"code {code}" if code else p[1].strip().lower()), "ok": code == "0"})
        return out
    if not os.path.isdir("/sys/bus/pci/devices"): return None
    out = []
    for d in glob.glob("/sys/bus/pci/devices/*"):
        try:
            if open(os.path.join(d, "vendor")).read().strip().lower() != "0x10de": continue
            cls = open(os.path.join(d, "class")).read().strip().lower()
            if not (cls.startswith("0x03")): continue
            drv = os.path.basename(os.path.realpath(os.path.join(d, "driver"))) if os.path.exists(os.path.join(d, "driver")) else ""
            out.append({"name": "NVIDIA " + os.path.basename(d), "status": "ok" if drv == "nvidia" else (f"pilote {drv}" if drv else "pilote absent"), "ok": drv == "nvidia"})
        except OSError: continue
    return out


def gpu_state(retries=2, delay=4.0, sleep=time.sleep, smi=None, pci=None):
    """Diagnostic COMPLET (installation, surveillance du worker) : {'gpus': [...], 'state', 'message'}. state :
    'ok' (nvidia-smi repond) | 'absent' (aucune carte NVIDIA) | 'sleeping' (carte vue, nvidia-smi injoignable : veille, pilote en chargement, GPU eteint
    -> a reverifier plus tard) | 'no_driver' (carte vue, pas de pilote NVIDIA utilisable) | 'disabled' (carte desactivee / en erreur dans Windows)."""
    rows, st = smi_query("name,driver_version,compute_cap,memory.total", retries=retries, delay=delay, sleep=sleep) if smi is None else smi()
    if st == "ok":
        g = []
        for p in rows:
            try: vram = round(float(p[3]) / 1024, 1) if len(p) > 3 else None
            except ValueError: vram = None
            g.append({"name": p[0], "driver": p[1] if len(p) > 1 else "", "cc": p[2] if len(p) > 2 else "", "vram_gb": vram})
        return {"gpus": g, "state": "ok", "message": ", ".join(x["name"] for x in g)}
    cards = pci() if pci else pci_nvidia()
    if not cards:
        if cards == [] or st in ("no_smi", "error"): return {"gpus": [], "state": "absent", "message": "aucune carte NVIDIA"}
        return {"gpus": [], "state": "sleeping", "message": "nvidia-smi ne repond pas (GPU en veille ou pilote en chargement) ; nouvelle verification automatique"}
    names = ", ".join(f"{c['name']} ({c['status']})" for c in cards)
    if any(not c["ok"] and ("desactive" in c["status"] or "43" in c["status"]) for c in cards) and not any(c["ok"] for c in cards):
        return {"gpus": [], "state": "disabled", "cards": cards, "message": f"carte NVIDIA desactivee ou en erreur dans Windows : {names} (Gestionnaire de peripheriques)"}
    if st == "no_smi" or all("pilote" in c["status"] for c in cards):
        return {"gpus": [], "state": "no_driver", "cards": cards, "message": f"carte NVIDIA presente sans pilote NVIDIA utilisable : {names} -> installer le pilote NVIDIA ; le worker basculera seul sur le GPU"}
    return {"gpus": [], "state": "sleeping", "cards": cards, "message": f"carte NVIDIA presente mais injoignable pour l'instant (veille / economie d'energie / pilote en chargement) : {names} ; nouvelle verification automatique"}


def _gpus(retries=0):
    rows, st = smi_query("name,memory.total,memory.free,utilization.gpu,driver_version", retries=retries)
    res = []
    for p in rows:
        try:
            n, tot, free, util, drv = p[:5]
            res.append({"name": n, "vram_gb": round(float(tot) / 1024, 1), "vram_free_gb": round(float(free) / 1024, 1), "util": float(util) if util.replace(".", "", 1).isdigit() else 0.0, "driver": drv})
        except (ValueError, IndexError): continue
    return res


def probe_python(python, cwd=None):
    """Interroge le Python d'execution (celui du runtime du projet) : PyTorch, CUDA, threads. Peut prendre quelques secondes (import torch)."""
    code = ("import json,sys\ntry:\n import torch\n d={'torch':True,'torch_version':torch.__version__,'cuda':bool(torch.cuda.is_available()),'cuda_devices':[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())] if torch.cuda.is_available() else []}\n"
            "except Exception as e:\n d={'torch':False,'torch_error':str(e)[:200]}\ntry:\n import numpy; d['numpy']=True\nexcept Exception: d['numpy']=False\nd['python']=sys.version.split()[0]\nprint(json.dumps(d))")
    try:
        r = subprocess.run([python, "-c", code], capture_output=True, text=True, timeout=180, cwd=cwd, **hidden_kwargs())
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e: return {"torch": False, "torch_error": f"python d'execution inutilisable : {e}"[:200]}


def engine_ok(runtime_root):
    if not runtime_root: return False, "runtime absent"
    e = pathlib.Path(runtime_root) / "vendor" / "openfront-engine"
    if not (e / "node_modules").is_dir() or not (e / "src").is_dir(): return False, f"moteur absent dans {e}"
    return True, ""


def find_node(runtime_root):
    if os.environ.get("OFSI_NODE"): return os.environ["OFSI_NODE"]
    if runtime_root:
        r = pathlib.Path(runtime_root).resolve()
        for c in (r / "node/node.exe", r / "node/bin/node", r / "tools/node24/node-v24.22.3-win-x64/node.exe", r / "tools/node24/node_modules/node/bin/node"):   # node/ = distribution portable Windows
            if c.exists(): return str(c)
    return shutil.which("node") or ""


def find_python(runtime_root, configured=""):
    if configured: return str(pathlib.Path(configured).resolve()) if os.sep in configured or "/" in configured else (shutil.which(configured) or configured)
    if runtime_root:
        r = pathlib.Path(runtime_root).resolve()
        for c in (r / ".venv/bin/python", r / ".venv/Scripts/python.exe", r / ".venv-gpu/Scripts/python.exe", r / ".venv-gpu/bin/python", r / "python/python.exe"):
            if c.exists(): return str(c)
    if getattr(sys, "frozen", False):                       # EXE gele : sys.executable est l'EXE lui-meme, pas un interpreteur
        return shutil.which("python3") or shutil.which("python") or (shutil.which("py") and "py") or "python"
    return sys.executable


def detect(work_dir, runtime_root="", python="", probe=True):
    tot, avail = ram_gb(); du = shutil.disk_usage(work_dir); ok, why = engine_ok(runtime_root)
    model = cpu_model()
    hw = {"os": f"{platform.system()} {platform.release()}", "arch": platform.machine(), "cpu_model": model, "cpu": model, "cores": os.cpu_count() or 1,
          "logical_cores": os.cpu_count() or 1, "physical_cores": physical_cores(), "ram_gb": tot, "ram_avail_gb": avail, "disk_free_gb": round(du.free / 2**30, 1), "gpus": _gpus(retries=2),
          "engine": ok, "engine_error": why, "node": bool(find_node(runtime_root)) if ok else False}
    if probe:
        py = find_python(runtime_root, python); hw.update(probe_python(py)); hw["python_exe"] = os.path.basename(py)
    return hw


_CPU_PREV = [None]


def cpu_percent():
    """Utilisation processeur (%) depuis l'appel precedent. Windows : GetSystemTimes (os.getloadavg n'existe pas : la jauge affichait « n/d ») ;
    Linux : /proc/stat. None au premier appel ou si indisponible."""
    try:
        if sys.platform.startswith("win"):
            import ctypes
            from ctypes import wintypes
            i, k, u = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)): return None
            v = lambda f: (f.dwHighDateTime << 32) | f.dwLowDateTime
            idle, total = v(i), v(k) + v(u)                      # kernel inclut idle
        else:
            with open("/proc/stat") as f: parts = [int(x) for x in f.readline().split()[1:]]
            idle, total = parts[3] + (parts[4] if len(parts) > 4 else 0), sum(parts)
    except Exception: return None
    prev = _CPU_PREV[0]; _CPU_PREV[0] = (idle, total)
    if not prev or total <= prev[1]: return None
    return round(max(0.0, min(100.0, 100.0 * (1 - (idle - prev[0]) / (total - prev[1])))), 1)


def live(work_dir):
    tot, avail = ram_gb(); g = gpus(max_age=45)
    try: load = os.getloadavg()[0]
    except (AttributeError, OSError): load = None
    pct = cpu_percent()
    if load is None and pct is not None: load = round(pct / 100 * (os.cpu_count() or 1), 2)      # Windows : equivalent « charge » pour la jauge
    return {"ram_avail_gb": avail, "disk_free_gb": round(shutil.disk_usage(work_dir).free / 2**30, 1), "load1": load, "cpu_pct": pct,
            "gpu_util": [x["util"] for x in g], "vram_free_gb": [x["vram_free_gb"] for x in g]}
