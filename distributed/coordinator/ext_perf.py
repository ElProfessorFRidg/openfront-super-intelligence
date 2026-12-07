"""Extension « mode et performances d'un PC » : le tableau de bord CHOISIT le mode d'execution (profil, emplacements, coeurs, RAM, GPU, plage de nuit)
et le PC l'APPLIQUE (agent >= 2.5 : fusion dans worker-data/limits.json, sans redemarrage) puis rapporte ce qu'il fait reellement.

- POST /api/v1/x/perf/<pc>          {profile, slots, max_cores, max_ram_gb, use_gpu, max_task_hours, night_hours, night_profile, day_profile, extreme_optin}
  -> demande enregistree (kv perf.want.<pc>), livree avec la prochaine reponse claim/heartbeat (`limits_want`) jusqu'a ce que le PC la confirme.
- POST /api/v1/x/perf/<pc>/cancel   annule une demande non appliquee.
- GET  /api/v1/x/perf/<pc>          demande en attente, limites rapportees par le PC, profil EFFECTIF (garde-fous batterie/temperature/charge compris).
Le PC reste maitre : un garde-fou mesure ne peut que REDUIRE le profil (distributed/worker/profiles.py) ; l'interface montre l'ecart et sa raison."""
import time
from .store import J, L

KEYS = {"profile": str, "slots": int, "max_cores": int, "max_ram_gb": float, "use_gpu": bool, "max_task_hours": float,
        "night_hours": str, "night_profile": str, "day_profile": str, "extreme_optin": bool, "logs": bool}
PROFILES = ("eco", "balanced", "high", "extreme", "night", "custom")
MIN_AGENT = (2, 5)


def _vk(v):
    try: return tuple(int(x) for x in str(v or "0").split("."))
    except ValueError: return (0,)


def validate(b):
    """Valeurs nettoyees ; None = retirer la cle (revenir au defaut du PC). Leve ValueError sur une valeur invalide."""
    out = {}
    for k, typ in KEYS.items():
        if k not in b: continue
        v = b[k]
        if v is None or v == "": out[k] = None; continue
        if typ is bool: v = bool(v)
        elif typ is int: v = int(v)
        elif typ is float: v = round(float(v), 1)
        else: v = str(v)[:20]
        if k in ("profile",) and v not in PROFILES: raise ValueError(f"profil inconnu : {v}")
        if k in ("night_profile", "day_profile") and v not in ("eco", "balanced", "high", "extreme"): raise ValueError(f"{k} inconnu : {v}")
        if k == "slots" and not 1 <= v <= 8: raise ValueError("emplacements : 1 a 8")
        if k == "max_cores" and not 1 <= v <= 512: raise ValueError("coeurs : 1 a 512")
        if k == "max_ram_gb" and not 0.5 <= v <= 4096: raise ValueError("RAM : 0,5 a 4096 Go")
        if k == "max_task_hours" and not 0.1 <= v <= 720: raise ValueError("duree : 0,1 a 720 h")
        if k == "night_hours":
            a, _, c = v.partition("-")
            if not (a.isdigit() and c.isdigit() and 0 <= int(a) < 24 and 0 <= int(c) < 24): raise ValueError("plage de nuit : HH-HH (ex. 22-7)")
        out[k] = v
    if not out: raise ValueError("aucun reglage")
    return out


def _w(s, wid): return s.q1("SELECT id,name,online,revoked,agent,limits FROM workers WHERE id=?", (wid,))


def _applied(want, reported):
    """Le PC a-t-il applique la demande ? (cles retirees = absentes ou None cote PC)"""
    return all((reported.get(k) is None) if v is None else reported.get(k) == v for k, v in want.items())


def view(app, wid):
    s = app.store; w = _w(s, wid)
    if not w: return None
    want = s.kv_get("perf.want." + wid) or None; rep = L(w["limits"], {}) or {}
    sysd = (s.kv_get("rt.w." + wid, {}) or {}).get("system") or {}
    return {"worker": wid, "name": w["name"], "online": bool(w["online"]), "agent": w["agent"] or "", "supported": _vk(w["agent"]) >= MIN_AGENT,
            "want": want, "reported": {k: rep.get(k) for k in KEYS if k in rep}, "effective": sysd.get("profile") or {}, "profiles": PROFILES}


def request(app, wid, body):
    s = app.store; w = _w(s, wid)
    if not w or w["revoked"]: raise LookupError("PC inconnu ou revoque")
    want = validate(body or {})
    s.kv_set("perf.want." + wid, {**want, "_t": time.time()})
    with s.tx() as db: s.event(db, "perf_requested", "info", worker=wid, want=want)
    return view(app, wid)


def worker_response(app, worker_id, resp):
    s = app.store; want = s.kv_get("perf.want." + worker_id)
    if not want: return
    w = _w(s, worker_id)
    if not w: return
    clean = {k: v for k, v in want.items() if not k.startswith("_")}
    if _applied(clean, L(w["limits"], {}) or {}):                         # confirme par le PC (limites rapportees) : demande terminee
        s.kv_set("perf.want." + worker_id, None)
        with s.tx() as db: s.event(db, "perf_applied", "success", worker=worker_id, applied=clean)
        return
    if _vk(w["agent"]) >= MIN_AGENT: resp["limits_want"] = clean


def r_get(app, req):
    v = view(app, req["match"].group(1)); return (200, v) if v else (404, {"error": "PC inconnu"})


def r_set(app, req):
    try: return 200, {**request(app, req["match"].group(1), req["body"]), "message": "Reglage envoye : applique au prochain contact du PC (~20 s s'il est en ligne)."}
    except LookupError as e: return 404, {"error": str(e)}
    except (ValueError, TypeError) as e: return 400, {"error": str(e)}


def r_cancel(app, req):
    wid = req["match"].group(1); app.store.kv_set("perf.want." + wid, None); return 200, view(app, wid) or {}


ROUTES = [("GET", r"/api/v1/x/perf/([\w-]+)", r_get), ("POST", r"/api/v1/x/perf/([\w-]+)", r_set), ("POST", r"/api/v1/x/perf/([\w-]+)/cancel", r_cancel)]
