"""Profils d'execution du worker (categorie 04) : eco | balanced | high | extreme (opt-in explicite) | custom | night (plage horaire).
Les trois premiers REUTILISENT distributed.exe.supervisor.PROFILES (fraction de coeurs, reserve, priorite) : aucune duplication.
Le controle local prime : les plafonds explicites de limits.json (max_cores, max_ram_gb, use_gpu) ne sont jamais depasses, et un garde-fou mesure
(batterie, temperature, RAM disponible, charge de l'utilisateur) ne peut que REDUIRE le profil demande, jamais l'augmenter.
Fonctions pures et testables : resolve() recoit les mesures (sensors) en parametre."""
import os, sys, time, glob, pathlib

try: from distributed.exe.supervisor import PROFILES as _EXE
except Exception: _EXE = {"eco": {"nice": 10, "frac": 0.25, "reserve": 0}, "balanced": {"nice": 0, "frac": 1.0, "reserve": 2}, "high": {"nice": 0, "frac": 1.0, "reserve": 0}}

ORDER = ["eco", "balanced", "high", "extreme"]
# Parametres propres a la categorie 04 (coeurs/priorites : EXE). extreme = tous les threads logiques, RAM max, priorite normale (jamais temps reel).
EXTRA = {"eco": {"ram_frac": 0.35, "gpu": False}, "balanced": {"ram_frac": 0.6, "gpu": True}, "high": {"ram_frac": 0.8, "gpu": True}, "extreme": {"ram_frac": 0.9, "gpu": True}}
TEMP_WARN, TEMP_HOT = 80.0, 90.0          # degres C : >= WARN un cran en dessous, >= HOT eco
LOAD_BUSY = 0.7                           # charge 1 min / coeurs logiques : l'utilisateur travaille -> un cran en dessous
BATT_MIN_PCT = 20


def sensors():
    """Mesures locales ; None quand indisponible (jamais inventee)."""
    from distributed.worker import hw as HW
    s = {"battery_discharging": None, "battery_pct": None, "temp_c": None, "ram_avail_gb": HW.ram_gb()[1], "load_ratio": None}
    try: s["load_ratio"] = round(os.getloadavg()[0] / (os.cpu_count() or 1), 3)
    except (AttributeError, OSError): pass
    try:
        if sys.platform.startswith("linux"):
            for b in glob.glob("/sys/class/power_supply/BAT*"):
                s["battery_discharging"] = pathlib.Path(b, "status").read_text().strip().lower() == "discharging"
                try: s["battery_pct"] = int(pathlib.Path(b, "capacity").read_text())
                except Exception: pass
                break
            t = []
            for z in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
                try: t.append(int(pathlib.Path(z).read_text()) / 1000.0)
                except Exception: pass
            t = [x for x in t if 0 < x < 130]
            if t: s["temp_c"] = max(t)
        elif sys.platform.startswith("win"):
            import ctypes
            class SPS(ctypes.Structure): _fields_ = [("AC", ctypes.c_ubyte), ("Flag", ctypes.c_ubyte), ("Pct", ctypes.c_ubyte), ("Res", ctypes.c_ubyte), ("Life", ctypes.c_ulong), ("Full", ctypes.c_ulong)]
            p = SPS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)) and p.Flag != 128:           # 128 = pas de batterie
                s["battery_discharging"] = p.AC == 0
                if p.Pct <= 100: s["battery_pct"] = int(p.Pct)
    except Exception: pass
    return s


def in_window(spec, hour):
    """« 22-7 » : vrai si `hour` est dans la plage (passe minuit acceptee). Plage vide ou invalide -> False."""
    try: a, b = [int(x) for x in str(spec).split("-")]
    except Exception: return False
    if a == b: return False
    return (a <= hour < b) if a < b else (hour >= a or hour < b)


def resolve(lim, hw, sens, now=None):
    """-> {requested, profile, cores, torch_threads, max_ram_gb, use_gpu, nice, reasons, reduced}. Ne modifie rien."""
    now = now or time.time(); hour = time.localtime(now).tm_hour
    if not lim.get("profile"):                                 # aucun profil choisi : comportement historique inchange (pas de changement silencieux)
        c = max(1, int(lim.get("max_cores") or hw.get("cores") or os.cpu_count() or 1))
        return {"requested": None, "profile": "legacy", "cores": c, "torch_threads": c, "max_ram_gb": lim.get("max_ram_gb"), "use_gpu": bool(lim.get("use_gpu", True)), "nice": 0,
                "reasons": ["aucun profil choisi : comportement historique (choisir un profil dans limits.json)"], "reduced": False}
    req = lim["profile"]
    if req not in ORDER + ["custom", "night"]: req = "balanced"
    reasons = []; logical = int(hw.get("cores") or os.cpu_count() or 1); phys = int(hw.get("physical_cores") or logical)
    prof = "balanced" if req == "custom" else req
    if prof == "night":
        nh = lim.get("night_hours", "22-7")
        prof = lim.get("night_profile", "high") if in_window(nh, hour) else lim.get("day_profile", "eco")
        if prof not in ORDER: prof = "eco"
        reasons.append(f"nuit ({nh}) : profil {prof}")
    if prof == "extreme" and not lim.get("extreme_optin"): prof = "high"; reasons.append("extreme sans opt-in explicite (extreme_optin) : ramene a high")
    reduced = False

    def down(to, msg):
        nonlocal prof, reduced
        if ORDER.index(to) < ORDER.index(prof): prof = to; reduced = True; reasons.append(msg)
    step = lambda: ORDER[max(0, ORDER.index(prof) - 1)]
    if sens.get("battery_discharging"): down("eco", "sur batterie : eco")
    t = sens.get("temp_c")
    if t is not None:
        if t >= TEMP_HOT: down("eco", f"temperature {t:.0f} C >= {TEMP_HOT:.0f} : eco")
        elif t >= TEMP_WARN: down(step(), f"temperature {t:.0f} C >= {TEMP_WARN:.0f} : un cran en dessous")
    ml = sens.get("load_ratio")
    if ml is not None and ml >= LOAD_BUSY: down(step(), f"machine deja chargee ({ml:.2f}/coeur) : un cran en dessous")
    ex = EXTRA[prof]; p = _EXE[prof if prof in _EXE else "high"]
    cores = logical if prof == "extreme" else int(phys * p["frac"]) if p["frac"] < 1 else phys - p["reserve"]
    ram_tot = float(hw.get("ram_gb") or 0); ram = round(ram_tot * ex["ram_frac"], 1) if ram_tot else None; gpu = ex["gpu"]
    if req == "custom":                                       # custom : limits.json DEFINIT le profil ; les garde-fous ci-dessus et ci-dessous s'appliquent encore
        cores = lim.get("max_cores") or cores; ram = lim.get("max_ram_gb") or ram; gpu = bool(lim.get("use_gpu", True)) and not reduced
    cores = max(1, min(logical, int(cores)))
    if lim.get("max_cores"): cores = max(1, min(cores, int(lim["max_cores"])))          # le plafond local prime
    if lim.get("max_ram_gb"): ram = min(ram, float(lim["max_ram_gb"])) if ram else float(lim["max_ram_gb"])
    if lim.get("use_gpu") is False: gpu = False
    av = sens.get("ram_avail_gb"); mf = float(lim.get("min_free_ram_gb", 1.0))
    if av and ram and ram > av - mf: ram = round(max(0.5, av - mf), 1); reduced = True; reasons.append(f"RAM disponible {av} Go : plafond abaisse a {ram} Go")
    return {"requested": req, "profile": prof, "cores": cores, "torch_threads": cores, "max_ram_gb": ram, "use_gpu": bool(gpu), "nice": p.get("nice", 0), "reasons": reasons, "reduced": reduced}
