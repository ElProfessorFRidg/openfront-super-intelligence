"""Demarrage automatique du worker : lecture/modification depuis l'interface (commande du coordinateur), via autostart.ps1 du paquet.
Windows uniquement. Les erreurs sont RAPPORTEES (jamais silencieuses) : sans droits administrateur, la tache planifiee ne peut ni etre creee ni supprimee."""
import os, subprocess, re
from ..common.protocol import hidden_kwargs

def _ps(pkg, *args, timeout=60):
    script = os.path.join(str(pkg), "autostart.ps1")
    if os.name != "nt" or not os.path.exists(script): return None
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", script, *args],
                          capture_output=True, text=True, timeout=timeout, cwd=str(pkg), **hidden_kwargs())

def _exe_home(pkg):
    """Installation par OFSI-Setup (EXE) : le demarrage automatique est gere par distributed.exe.autostart (tache planifiee, ou cle Run quand le
    planificateur est interdit), pas par autostart.ps1 (absent de ce type d'installation : l'interface affichait « non pris en charge »)."""
    import sys, pathlib
    root = pathlib.Path(str(pkg))
    if not (getattr(sys, "frozen", False) or (root / "bin" / "OFSI-Setup.exe").exists()) or (root / "autostart.ps1").exists(): return None
    try:
        from distributed.exe import core
        return core.Home(root)
    except Exception: return None


_EXE_MODE = {"login": "user", "boot": "task", "manual": "none", "off": "none"}


def _exe_status(home):
    try:
        from distributed.exe import autostart as EA
        d = EA.describe(home) if hasattr(EA, "describe") else {"mode": EA.current(home), "detail": "", "problems": []}
        detail = d.get("detail", "") + (" ; " + " ; ".join(d["problems"]) if d.get("problems") else "")
        return {"mode": _EXE_MODE.get(d["mode"], "error"), "admin": False, "detail": detail[:240], "via": d.get("via", [])}
    except Exception as e: return {"mode": "error", "detail": f"{type(e).__name__}: {e}"[:200]}


def status(pkg):
    if _exe_home(pkg) is not None: return _exe_status(_exe_home(pkg))          # EXE : Windows (tache/cle Run) et Linux (systemd)
    if os.name != "nt": return {"mode": "unsupported", "detail": "Windows uniquement (sous Linux : service systemd a configurer sur la machine)"}
    try:
        r = _ps(pkg, "-Status")
        if r is None: return {"mode": "unsupported", "detail": "autostart.ps1 absent du paquet"}
        m = re.search(r"OFSI_AUTOSTART=(\w+) admin=(\w+)", r.stdout or "")
        if not m: return {"mode": "error", "detail": ((r.stderr or r.stdout or "")[-200:]).strip() or f"code {r.returncode}"}
        return {"mode": m.group(1), "admin": m.group(2).lower() == "true", "detail": ""}
    except (OSError, subprocess.SubprocessError) as e: return {"mode": "error", "detail": f"{type(e).__name__}: {e}"}

def apply(pkg, want):
    """want = 'on' | 'off'. Retourne l'etat relu apres l'operation."""
    home = _exe_home(pkg)
    if home is None and os.name != "nt": return status(pkg)
    if home is not None:
        try:
            from distributed.exe import autostart as EA
            r = EA.apply(home, "login" if want == "on" else "manual", False, True)
        except Exception as e: return {"mode": "error", "detail": f"{type(e).__name__}: {e}"[:200]}
        st = _exe_status(home)
        if not r.get("ok"): st = {"mode": "error", "detail": str(r.get("error", ""))[-250:], "admin": False}
        return st
    try:
        r = _ps(pkg, "-NoStart") if want == "on" else _ps(pkg, "-Remove", "-KeepRunning")
    except (OSError, subprocess.SubprocessError) as e: return {"mode": "error", "detail": f"{type(e).__name__}: {e}"}
    st = status(pkg); on = st.get("mode") in ("task", "user")
    if r is not None and on != (want == "on"):          # l'etat relu ne correspond pas : on rapporte la raison (droits administrateur le plus souvent)
        st = {"mode": "error", "detail": ((r.stdout or "") + (r.stderr or "")).strip()[-250:] or f"code {r.returncode}", "admin": st.get("admin", False)}
    return st
