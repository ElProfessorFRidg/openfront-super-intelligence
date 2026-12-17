"""Extension « console a distance » : l'administrateur envoie une commande (PowerShell, cmd, sh, Python du runtime) a UN PC qui l'a autorisee LOCALEMENT
(worker.json allow_remote_commands, jamais modifiable a distance), et lit la sortie. Voir distributed/worker/remote_cmd.py pour les garde-fous cote PC.

POST /api/v1/x/rcmd/<pc>   {kind, code, timeout}  -> commande en file (kv rcmd.<id>), livree tout de suite par le canal instantane (POST /api/v1/worker/wait,
                           agent >= 3.3) ou, a defaut, avec la prochaine reponse claim/heartbeat
GET  /api/v1/x/rcmd/<pc>   historique des 20 dernieres commandes de ce PC (texte, statut, sortie)
Chaque envoi et chaque resultat creent un evenement (texte exact de la commande) : tout est trace. La sortie partielle d'une commande longue
(POST /api/v1/worker/rcmd/progress, statut « running ») ne cree pas d'evenement.
Toutes les lectures-modifications de l'historique passent par _LOCK : le heartbeat et /wait (threads differents) ne livrent jamais deux fois la meme commande."""
import hashlib, hmac, os, secrets, threading, time
from .store import L

KINDS = ("powershell", "cmd", "sh", "python")
MAX_CODE = 20000; KEEP = 20; EXPIRE_S = 1800; MIN_AGENT = (2, 7)


def _vk(v):
    try: return tuple(int(x) for x in str(v or "0").split("."))
    except ValueError: return (0,)


_LOCK = threading.RLock()
_WAIT_ENABLE_SENT = {}          # {pc: t de la demande d'activation deja livree par /wait} : livree UNE fois par ce canal (le heartbeat la repete comme avant)


def _ring(app, wid):
    b = getattr(app, "bell", None)
    if b is not None: b.ring(wid)


def _hist(s, wid): return s.kv_get("rcmd.w." + wid) or []


def _save(s, wid, h): s.kv_set("rcmd.w." + wid, h[-KEEP:])


PIN_FAILS_MAX = 5; PIN_WINDOW_S = 900; MIN_AGENT_ENABLE = (2, 8)


def remote_enable_available():
    """Activation depuis l'interface possible seulement si la PROD l'autorise : OFSI_RCMD_ENABLE=1 ET un code OFSI_RCMD_PIN (>= 8 caracteres)."""
    return os.environ.get("OFSI_RCMD_ENABLE") == "1" and len(os.environ.get("OFSI_RCMD_PIN", "")) >= 8


def _pin_ok(app, pin):
    s = app.store; now = time.time(); fails = [t for t in (s.kv_get("rcmd.pinfails") or []) if now - t < PIN_WINDOW_S]
    if len(fails) >= PIN_FAILS_MAX: return False, "trop de codes faux : activation bloquee 15 min"
    if hmac.compare_digest(str(pin or "").encode(), os.environ.get("OFSI_RCMD_PIN", "").encode()): s.kv_set("rcmd.pinfails", []); return True, ""
    s.kv_set("rcmd.pinfails", fails + [now]); return False, f"code faux ({len(fails) + 1}/{PIN_FAILS_MAX})"


def r_enable(app, req):
    """Active/desactive la console d'un PC DEPUIS L'INTERFACE. Desactiver : toujours permis. Activer : interrupteur de prod + code secret."""
    s = app.store; wid = req["match"].group(1); b = req["body"] or {}; on = bool(b.get("on"))
    w = s.q1("SELECT id,agent FROM workers WHERE id=? AND revoked=0", (wid,))
    if not w: return 404, {"error": "PC inconnu ou revoque"}
    if on:
        if not remote_enable_available(): return 403, {"error": "activation a distance interdite par le serveur (OFSI_RCMD_ENABLE / OFSI_RCMD_PIN absents de la configuration Coolify)"}
        ok, why = _pin_ok(app, b.get("pin"))
        if not ok:
            with s.tx() as db: s.event(db, "remote_command_enable_denied", "warning", worker=wid, attention=True, why=why)
            return 403, {"error": why}
        if _vk(w["agent"]) < MIN_AGENT_ENABLE: return 409, {"error": f"agent {w['agent'] or '?'} : l'activation a distance demande l'agent 2.8"}
    s.kv_set("rcmd.want." + wid, {"on": on, "t": time.time()})
    with s.tx() as db: s.event(db, "remote_command_enable", "warning" if on else "info", worker=wid, attention=on, on=on)
    _ring(app, wid)
    return 200, {**view(app, wid), "message": ("Activation" if on else "Desactivation") + " envoyee : appliquee en ~1 s (agent >= 3.3), sinon au prochain contact du PC (~20 s)."}


def view(app, wid):
    s = app.store; w = s.q1("SELECT id,name,online,agent FROM workers WHERE id=?", (wid,))
    if not w: return None
    sysd = (s.kv_get("rt.w." + wid, {}) or {}).get("system") or {}
    return {"worker": wid, "name": w["name"], "online": bool(w["online"]), "agent": w["agent"] or "", "supported": _vk(w["agent"]) >= MIN_AGENT,
            "enabled": bool(sysd.get("remote_commands")), "locked": bool(sysd.get("remote_commands_locked")), "kinds": KINDS,
            "remote_enable_available": remote_enable_available(), "pending": s.kv_get("rcmd.want." + wid), "history": list(reversed(_hist(s, wid)))}


def r_send(app, req):
    s = app.store; wid = req["match"].group(1); b = req["body"] or {}
    if not s.q1("SELECT id FROM workers WHERE id=? AND revoked=0", (wid,)): return 404, {"error": "PC inconnu ou revoque"}
    kind = b.get("kind"); code = str(b.get("code") or "")
    if kind not in KINDS: return 400, {"error": "type : " + ", ".join(KINDS)}
    if not code.strip() or len(code) > MAX_CODE: return 400, {"error": f"commande vide ou trop longue (max {MAX_CODE} car.)"}
    try: to = max(1, min(900, int(b.get("timeout") or 120)))
    except (TypeError, ValueError): return 400, {"error": "duree invalide"}
    cid = "rc_" + secrets.token_hex(6)
    with _LOCK:
        h = _hist(s, wid); h.append({"id": cid, "kind": kind, "code": code, "timeout": to, "status": "pending", "t": time.time(), "output": "", "sends": 0}); _save(s, wid, h)
    with s.tx() as db: s.event(db, "remote_command_sent", "warning", worker=wid, attention=False, id=cid, kind=kind, code=code[:2000], sha=hashlib.sha256(code.encode()).hexdigest()[:16])
    _ring(app, wid)
    return 200, {**view(app, wid), "message": "Commande envoyee : recue en ~1 s par un agent >= 3.3, sinon au prochain contact du PC (~20 s)."}


def r_get(app, req):
    v = view(app, req["match"].group(1)); return (200, v) if v else (404, {"error": "PC inconnu"})


def worker_response(app, worker_id, resp):
    with _LOCK: _deliver(app, worker_id, resp, via_wait=False)


def wait_payload(app, worker_id, resp):
    """Livraison par le canal instantane (/wait) : meme logique que le heartbeat ; l'activation n'y est livree qu'une fois par demande
    (sinon une activation refusee par le verrou local « never » ferait revenir /wait en boucle)."""
    with _LOCK: _deliver(app, worker_id, resp, via_wait=True)


def _deliver(app, worker_id, resp, via_wait):
    s = app.store; h = _hist(s, worker_id); now = time.time(); changed = False
    want = s.kv_get("rcmd.want." + worker_id)
    if want:
        sysd = (s.kv_get("rt.w." + worker_id, {}) or {}).get("system") or {}
        if bool(sysd.get("remote_commands")) == bool(want["on"]) or now - want.get("t", 0) > EXPIRE_S: s.kv_set("rcmd.want." + worker_id, None)   # applique (ou expire)
        elif not via_wait: resp["rcmd_enable"] = {"on": bool(want["on"])}
        elif _WAIT_ENABLE_SENT.get(worker_id) != want.get("t"): _WAIT_ENABLE_SENT[worker_id] = want.get("t"); resp["rcmd_enable"] = {"on": bool(want["on"])}
    for c in h:
        if c["status"] in ("pending", "sent", "running") and now - c["t"] > EXPIRE_S: c["status"] = "expired"; changed = True
    nxt = next((c for c in h if c["status"] == "pending" or (c["status"] == "sent" and now - c.get("sent_t", 0) > 60 and c["sends"] < 3)), None)
    if nxt:
        w = s.q1("SELECT agent FROM workers WHERE id=?", (worker_id,))
        if w and _vk(w["agent"]) >= MIN_AGENT:
            nxt["status"] = "sent"; nxt["sent_t"] = now; nxt["sends"] += 1; changed = True
            resp["remote_cmd"] = {"id": nxt["id"], "kind": nxt["kind"], "code": nxt["code"], "timeout": nxt["timeout"]}
    if changed: _save(s, worker_id, h)


def r_result(app, req):
    s = app.store; wid = req["worker"]; b = req["body"] or {}
    with _LOCK:
        h = _hist(s, wid); c = next((x for x in h if x["id"] == b.get("id")), None)
        if not c: return 404, {"error": "commande inconnue"}
        c.update(status=str(b.get("status", "done"))[:12], output=str(b.get("output", ""))[-65536:], exit_code=b.get("exit_code") if isinstance(b.get("exit_code"), int) else None,
                 seconds=b.get("seconds") if isinstance(b.get("seconds"), (int, float)) else None, done_t=time.time())
        _save(s, wid, h)
    with s.tx() as db: s.event(db, "remote_command_result", "info" if c["status"] == "done" else "warning", worker=wid, id=c["id"], status=c["status"], exit_code=c.get("exit_code"))
    return 200, {"ok": True}


def r_progress(app, req):
    """Sortie partielle d'une commande en cours (agent >= 3.3) : statut « running », sans evenement. Ignoree si la commande est deja terminee
    (un resultat final n'est jamais ecrase par une sortie partielle tardive)."""
    s = app.store; wid = req["worker"]; b = req["body"] or {}
    with _LOCK:
        h = _hist(s, wid); c = next((x for x in h if x["id"] == b.get("id")), None)
        if not c: return 404, {"error": "commande inconnue"}
        if c["status"] not in ("pending", "sent", "running"): return 200, {"ok": False, "status": c["status"]}
        c.update(status="running", output=str(b.get("output", ""))[-65536:], seconds=b.get("seconds") if isinstance(b.get("seconds"), (int, float)) else None)
        _save(s, wid, h)
    return 200, {"ok": True}


ROUTES = [("POST", r"/api/v1/x/rcmd/([\w-]+)", r_send), ("GET", r"/api/v1/x/rcmd/([\w-]+)", r_get), ("POST", r"/api/v1/x/rcmd/([\w-]+)/enable", r_enable)]
WORKER_ROUTES = [("POST", r"/api/v1/worker/rcmd/result", r_result), ("POST", r"/api/v1/worker/rcmd/progress", r_progress)]
