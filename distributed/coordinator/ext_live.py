"""Spectateur en direct : la DERNIERE image de replay d'une evaluation tracee EN COURS, sans historique.

POST /api/v1/x/live/<tache>/start   (admin)  demande « regarder en direct » : tache en cours et tracee (params.trace > 0) exigees
POST /api/v1/x/live/<tache>/stop    (admin)  arrete la demande et oublie l'image
GET  /api/v1/x/live/<tache>                  {active, requested, frame, age_s, received, ...} : la page l'interroge toutes les ~5 s (cela maintient la demande)
GET  /api/v1/x/live                          demandes actives
Cote worker : la reponse du heartbeat porte `live_view: {task_id}` tant qu'une demande est active pour la tache de CETTE machine (le heartbeat ne grossit
d'aucune image) ; le worker depose alors le fichier LIVE, eval2 ecrit live.json (derniere image deja compacte) et le worker l'envoie SEPAREMENT via
POST /api/v1/worker/live/frame (au plus 1 / 10 s, <= 16 Ko). Sans demande : aucun fichier, aucun envoi, aucun surcout.
Garde-fous : demande expiree sans spectateur (HOLD_S), au plus MAX_ACTIVE demandes, une seule image par tache (cle kv), image supprimee a la fin de la tache."""
import json, time

HOLD_S = 90                    # la demande expire si plus personne ne l'interroge (la page sonde toutes les ~5 s)
MIN_GAP_S = 5                  # le coordinateur ignore une image arrivee moins de 5 s apres la precedente
MAX_BYTES = 16384
MAX_ACTIVE = 8
STALE_S = 40                   # au-dela, la page signale que l'image n'est plus fraiche


def _task(app, tid): return app.store.q1("SELECT id,kind,status,params,lease_worker,lease_id FROM tasks WHERE id=?", (tid,))


def _req(s): return s.kv_get("live.req", {})


def start(app, req):
    tid = req["match"].group(1); t = _task(app, tid)
    if not t: return 404, {"error": "tâche introuvable"}
    p = json.loads(t["params"] or "{}")
    if t["status"] not in ("leased", "running"): return 409, {"error": "La tâche n'est pas en cours : le direct n'existe que pendant l'exécution."}
    if t["kind"] not in ("eval", "paired_eval") or int(p.get("trace") or 0) <= 0:
        return 409, {"error": "Cette tâche n'enregistre pas de parties (paramètre « parties tracées » à 0) : rien à montrer en direct."}
    s = app.store; r = _req(s)
    if tid not in r and len(r) >= MAX_ACTIVE: return 429, {"error": f"{MAX_ACTIVE} directs déjà actifs."}
    r[tid] = time.time() + HOLD_S; s.kv_set("live.req", r)
    return 200, {"task": tid, "requested": True, "hold_s": HOLD_S}


def stop(app, req):
    tid = req["match"].group(1); s = app.store; r = _req(s); r.pop(tid, None); s.kv_set("live.req", r); _drop(s, tid)
    return 200, {"task": tid, "requested": False}


def _drop(s, tid):
    with s.tx() as db: db.execute("DELETE FROM kv WHERE k=?", ("live.frame." + tid,))


def get(app, req):
    tid = req["match"].group(1); s = app.store; r = _req(s); until = r.get(tid); now = time.time(); t = _task(app, tid)
    running = bool(t and t["status"] in ("leased", "running"))
    if until and until > now and running: r[tid] = now + HOLD_S; s.kv_set("live.req", r)         # un spectateur present maintient la demande
    f = s.kv_get("live.frame." + tid)
    out = {"task": tid, "running": running, "requested": bool(until and until > now and running), "hold_s": HOLD_S, "stale_after_s": STALE_S, "frame": None, "age_s": None, "received": None}
    if f: out.update(received=f["received"], age_s=round(now - f["received"], 1), frame=f["live"])
    return 200, out


def listing(app, req):
    r = _req(app.store); now = time.time()
    return 200, {"active": [{"task": k, "expires_in_s": round(v - now)} for k, v in r.items() if v > now]}


def worker_response(app, worker_id, resp):
    """Heartbeat/claim : `live_view` = tache de CETTE machine pour laquelle un direct est demande (aucune image dans la reponse)."""
    r = _req(app.store); now = time.time()
    if not r: return
    for tid, until in r.items():
        if until <= now: continue
        t = _task(app, tid)
        if t and t["lease_worker"] == worker_id and t["status"] in ("leased", "running"): resp["live_view"] = {"task_id": tid}; return


def route_frame(app, req):
    b = req["body"] or {}; tid = str(b.get("task_id") or ""); fr = b.get("live"); s = app.store
    t = _task(app, tid)
    if not t or t["lease_worker"] != req["worker"] or t["lease_id"] != b.get("lease_id") or t["status"] not in ("leased", "running"): return 409, {"error": "bail inconnu"}
    now = time.time(); until = _req(s).get(tid)
    if not until or until <= now: return 200, {"stored": False, "why": "aucune demande active"}
    if not isinstance(fr, dict): raise ValueError("image invalide")
    if len(json.dumps(fr, separators=(",", ":"))) > MAX_BYTES: return 413, {"error": "image trop volumineuse"}
    old = s.kv_get("live.frame." + tid)
    if old and now - old["received"] < MIN_GAP_S: return 200, {"stored": False, "why": "trop rapproche"}
    s.kv_set("live.frame." + tid, {"received": now, "live": fr})
    return 200, {"stored": True}


def on_complete(app, task_id, body):
    s = app.store; r = _req(s)
    if task_id in r: r.pop(task_id); s.kv_set("live.req", r)
    _drop(s, task_id)


def tick(app):
    s = app.store; r = _req(s); now = time.time(); keep = {k: v for k, v in r.items() if v > now}
    for k in set(r) - set(keep): _drop(s, k)
    if len(keep) != len(r): s.kv_set("live.req", keep)


ROUTES = [("POST", r"/api/v1/x/live/([A-Za-z0-9_.-]+)/start", start), ("POST", r"/api/v1/x/live/([A-Za-z0-9_.-]+)/stop", stop),
          ("GET", r"/api/v1/x/live/([A-Za-z0-9_.-]+)", get), ("GET", r"/api/v1/x/live", listing)]
WORKER_ROUTES = [("POST", r"/api/v1/worker/live/frame", route_frame)]
