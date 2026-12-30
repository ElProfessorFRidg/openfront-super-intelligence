"""Ordonnancement : lecture de l'etat des contraintes de placement + etiquettes de classe des machines. Point d'extension : voir extensions.py.

GET  /api/v1/x/sched        delai d'expiration des epinglages, classes de chaque machine (detectees + etiquettes), paquets apparies lies (machine, version, depuis quand),
                            taches epinglees en attente (epinglage actif / leve / expire, depuis combien de temps la machine est perdue)
POST /api/v1/x/sched/tags   {"worker": "<id>", "tags": ["cloud", ...]} (admin) : etiquettes de classe, utilisables dans `placement.classes` ; [] les retire"""
import re, time
from . import constraints as C, pilot
from .store import L

TAG = re.compile(r"[a-z][a-z0-9_-]{0,31}")


def route_get(app, req):
    s = app.store; now = time.time(); cfg = pilot.get_config(s); tags = s.kv_get("worker.tags", {}) or {}
    ws = {w["id"]: w for w in s.q("SELECT id,name,online,last_seen,revoked,hw,limits FROM workers")}
    classes = {}
    for wid, w in ws.items():
        if w["revoked"]: continue
        cap = app.planner._capacity(w); classes[wid] = {"name": w["name"], "classes": sorted(C.machine_classes(cap, tags.get(wid, []))), "tags": tags.get(wid, [])}
    groups = []
    for r in s.q("SELECT k, v FROM kv WHERE k LIKE 'grp.%'"):
        b = L(r["v"], {}) or {}; groups.append({"experiment": b.get("experiment"), "group": r["k"][len(f"grp.{b.get('experiment')}."):], "worker": b.get("worker"), "version": b.get("version"), "since": b.get("t")})
    pinned = []
    for t in s.q("SELECT id,experiment_id,status,placement FROM tasks WHERE status IN ('ready','waiting','held','suspended','blocked') AND placement LIKE '%\"workers\": [\"%' LIMIT 200"):
        pol = L(t["placement"], {}) or {}; st = C.pin_state(pol, ws, now, cfg["pin_timeout_s"])
        if st["pinned"] or pol.get("pin_released"):
            pinned.append({"task": t["id"], "experiment": t["experiment_id"], "status": t["status"], "workers": pol.get("workers"), "released": bool(pol.get("pin_released")), "machine_alive": st["alive"],
                           "lost_s": None if st["lost_s"] in (None, float("inf")) else round(st["lost_s"]), "timeout_s": st["timeout_s"], "expired": st["expired"]})
    return 200, {"pin_timeout_s": cfg["pin_timeout_s"], "mode": cfg["mode"], "paused": cfg["paused"], "machines": classes, "groups": groups[:200], "pinned": pinned}


def route_tags(app, req):
    b = req["body"] or {}; wid = str(b.get("worker") or ""); tg = b.get("tags", [])
    if not app.store.q1("SELECT 1 FROM workers WHERE id=? AND revoked=0", (wid,)): return 404, {"error": "machine inconnue"}
    if not isinstance(tg, list) or len(tg) > 8 or any(not isinstance(x, str) or not TAG.fullmatch(x) for x in tg): raise ValueError("tags : 8 étiquettes au plus, minuscules/chiffres/tiret (ex. cloud, laptop)")
    s = app.store; allt = s.kv_get("worker.tags", {}) or {}
    if tg: allt[wid] = list(dict.fromkeys(tg))
    else: allt.pop(wid, None)
    s.kv_set("worker.tags", allt)
    with s.tx() as db: s.event(db, "worker_tags", "info", worker=wid, tags=allt.get(wid, []))
    return 200, {"worker": wid, "tags": allt.get(wid, [])}


ROUTES = [("GET", r"/api/v1/x/sched", route_get), ("POST", r"/api/v1/x/sched/tags", route_tags)]
