"""Capteurs des PC en direct : temperature, processeur, RAM, memoire engagee, disque, envoyes toutes les ~5 s par un petit script du PC (distributed/tools/capteurs.ps1).

Pourquoi a part du heartbeat : l'agent n'envoie pas la temperature et un heartbeat arrive toutes les ~15 s ; ce canal n'oblige pas a mettre a jour ni a redemarrer le worker.
POST /api/v1/worker/sensors (jeton du worker) {temp_c, cpu_pct, ghz, ram_avail_gb, commit_pct, disk_free_gb} : nombres bornes, le reste est refuse ou ignore.
Garde en MEMOIRE seulement (derniere mesure par machine) : aucune ecriture disque toutes les 5 s ; vide apres un redemarrage, rempli au message suivant.
Une mesure de plus de FRESH_S secondes n'est JAMAIS montree comme actuelle : elle disparait (pas de temperature figee)."""
import math, shutil, threading, time

FRESH_S = 30.0
RANGES = {"temp_c": (-20.0, 130.0), "cpu_pct": (0.0, 100.0), "ghz": (0.0, 1000.0), "ram_avail_gb": (0.0, 4096.0), "commit_pct": (0.0, 100.0), "disk_free_gb": (0.0, 1e6)}
_LAST, _LOCK = {}, threading.Lock()          # (id de l'app, worker_id) -> (t, mesures)


def clean(body):
    """Nombres finis et plausibles seulement ; ValueError si rien d'utilisable."""
    out = {}
    for k, (lo, hi) in RANGES.items():
        v = (body or {}).get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi: continue
        out[k] = round(float(v), 1)
    if not out: raise ValueError("aucune mesure valide")
    return out


def receive(app, req):
    m = clean(req["body"] if isinstance(req["body"], dict) else {})
    with _LOCK: _LAST[(id(app), req["worker"])] = (time.time(), m)
    return 200, {"ok": True}


def latest(app, worker_id, now=None):
    """-> {mesures..., sensors_t} si la derniere mesure est fraiche, sinon {}."""
    now = time.time() if now is None else now
    with _LOCK: r = _LAST.get((id(app), worker_id))
    return {**r[1], "sensors_t": round(r[0], 1)} if r and now - r[0] <= FRESH_S else {}


def coordinator_disk_gb(app):
    """Place libre sur le disque du coordinateur (VPS) : sous 8 Go, il refuse les resultats."""
    try: return round(shutil.disk_usage(app.store.dir).free / 2**30, 1)
    except OSError: return None


def decorate_workers(app, ws):
    now = time.time()
    for w in ws:
        m = latest(app, w["id"], now)
        if m: w["live"] = {**(w.get("live") or {}), **m}


WORKER_ROUTES = [("POST", r"/api/v1/worker/sensors", receive)]
