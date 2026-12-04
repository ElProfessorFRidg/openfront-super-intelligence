"""Demarrage automatique du worker : lecture/modification depuis l'interface (commande du coordinateur), via autostart.ps1 du paquet.
Windows uniquement. Les erreurs sont RAPPORTEES (jamais silencieuses) : sans droits administrateur, la tache planifiee ne peut ni etre creee ni supprimee."""
import os, subprocess, re
from ..common.protocol import hidden_kwargs

def _ps(pkg, *args, timeout=60):
    script = os.path.join(str(pkg), "autostart.ps1")
    if os.name != "nt" or not os.path.exists(script): return None
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", script, *args],
                          capture_output=True, text=True, timeout=timeout, cwd=str(pkg), **hidden_kwargs())

def status(pkg):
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
    if os.name != "nt": return status(pkg)
    try:
        r = _ps(pkg, "-NoStart") if want == "on" else _ps(pkg, "-Remove", "-KeepRunning")
    except (OSError, subprocess.SubprocessError) as e: return {"mode": "error", "detail": f"{type(e).__name__}: {e}"}
    st = status(pkg); on = st.get("mode") in ("task", "user")
    if r is not None and on != (want == "on"):          # l'etat relu ne correspond pas : on rapporte la raison (droits administrateur le plus souvent)
        st = {"mode": "error", "detail": ((r.stdout or "") + (r.stderr or "")).strip()[-250:] or f"code {r.returncode}", "admin": st.get("admin", False)}
    return st
