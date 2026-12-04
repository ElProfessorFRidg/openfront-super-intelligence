"""Extension « console a distance » : l'administrateur envoie une commande (PowerShell, cmd, sh, Python du runtime) a UN PC qui l'a autorisee LOCALEMENT
(worker.json allow_remote_commands, jamais modifiable a distance), et lit la sortie. Voir distributed/worker/remote_cmd.py pour les garde-fous cote PC.

POST /api/v1/x/rcmd/<pc>   {kind, code, timeout}  -> commande en file (kv rcmd.<id>), livree avec la prochaine reponse claim/heartbeat
GET  /api/v1/x/rcmd/<pc>   historique des 20 dernieres commandes de ce PC (texte, statut, sortie)
Chaque envoi et chaque resultat creent un evenement (texte exact de la commande) : tout est trace."""
import hashlib, secrets, time
from .store import L

KINDS = ("powershell", "cmd", "sh", "python")
MAX_CODE = 20000; KEEP = 20; EXPIRE_S = 1800; MIN_AGENT = (2, 7)


def _vk(v):
    try: return tuple(int(x) for x in str(v or "0").split("."))
    except ValueError: return (0,)


def _hist(s, wid): return s.kv_get("rcmd.w." + wid) or []


def _save(s, wid, h): s.kv_set("rcmd.w." + wid, h[-KEEP:])


def view(app, wid):
    s = app.store; w = s.q1("SELECT id,name,online,agent FROM workers WHERE id=?", (wid,))
    if not w: return None
    sysd = (s.kv_get("rt.w." + wid, {}) or {}).get("system") or {}
    return {"worker": wid, "name": w["name"], "online": bool(w["online"]), "agent": w["agent"] or "", "supported": _vk(w["agent"]) >= MIN_AGENT,
            "enabled": bool(sysd.get("remote_commands")), "kinds": KINDS, "history": list(reversed(_hist(s, wid)))}


def r_send(app, req):
    s = app.store; wid = req["match"].group(1); b = req["body"] or {}
    if not s.q1("SELECT id FROM workers WHERE id=? AND revoked=0", (wid,)): return 404, {"error": "PC inconnu ou revoque"}
    kind = b.get("kind"); code = str(b.get("code") or "")
    if kind not in KINDS: return 400, {"error": "type : " + ", ".join(KINDS)}
    if not code.strip() or len(code) > MAX_CODE: return 400, {"error": f"commande vide ou trop longue (max {MAX_CODE} car.)"}
    try: to = max(1, min(900, int(b.get("timeout") or 120)))
    except (TypeError, ValueError): return 400, {"error": "duree invalide"}
    cid = "rc_" + secrets.token_hex(6); h = _hist(s, wid)
    h.append({"id": cid, "kind": kind, "code": code, "timeout": to, "status": "pending", "t": time.time(), "output": "", "sends": 0})
    _save(s, wid, h)
    with s.tx() as db: s.event(db, "remote_command_sent", "warning", worker=wid, attention=False, id=cid, kind=kind, code=code[:2000], sha=hashlib.sha256(code.encode()).hexdigest()[:16])
    return 200, {**view(app, wid), "message": "Commande en file : envoyee au prochain contact du PC (~20 s)."}


def r_get(app, req):
    v = view(app, req["match"].group(1)); return (200, v) if v else (404, {"error": "PC inconnu"})


def worker_response(app, worker_id, resp):
    s = app.store; h = _hist(s, worker_id); now = time.time(); changed = False
    for c in h:
        if c["status"] in ("pending", "sent") and now - c["t"] > EXPIRE_S: c["status"] = "expired"; changed = True
    nxt = next((c for c in h if c["status"] == "pending" or (c["status"] == "sent" and now - c.get("sent_t", 0) > 60 and c["sends"] < 3)), None)
    if nxt:
        w = s.q1("SELECT agent FROM workers WHERE id=?", (worker_id,))
        if w and _vk(w["agent"]) >= MIN_AGENT:
            nxt["status"] = "sent"; nxt["sent_t"] = now; nxt["sends"] += 1; changed = True
            resp["remote_cmd"] = {"id": nxt["id"], "kind": nxt["kind"], "code": nxt["code"], "timeout": nxt["timeout"]}
    if changed: _save(s, worker_id, h)


def r_result(app, req):
    s = app.store; wid = req["worker"]; b = req["body"] or {}; h = _hist(s, wid)
    c = next((x for x in h if x["id"] == b.get("id")), None)
    if not c: return 404, {"error": "commande inconnue"}
    c.update(status=str(b.get("status", "done"))[:12], output=str(b.get("output", ""))[-65536:], exit_code=b.get("exit_code") if isinstance(b.get("exit_code"), int) else None,
             seconds=b.get("seconds") if isinstance(b.get("seconds"), (int, float)) else None, done_t=time.time())
    _save(s, wid, h)
    with s.tx() as db: s.event(db, "remote_command_result", "info" if c["status"] == "done" else "warning", worker=wid, id=c["id"], status=c["status"], exit_code=c.get("exit_code"))
    return 200, {"ok": True}


ROUTES = [("POST", r"/api/v1/x/rcmd/([\w-]+)", r_send), ("GET", r"/api/v1/x/rcmd/([\w-]+)", r_get)]
WORKER_ROUTES = [("POST", r"/api/v1/worker/rcmd/result", r_result)]
