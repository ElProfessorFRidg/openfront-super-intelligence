"""Sessions SIMULTANEES d'une meme identite de worker et tracabilite des baux (STR-121).

Constat en production le 2026-12-17 : 4 workers lances par 4 OFSI-Setup.exe differents avec le meme worker.json, donc le meme jeton w_..., prenaient
des taches au hasard avec des agents differents (3.1 embarque, 3.3 superpose).

L'agent >= 3.4 tire au demarrage un identifiant de SESSION et le joint au hello, a chaque claim, heartbeat et resultat, avec `prev_session` (la
session precedente du MEME dossier, lue dans worker-data/session.json : un redemarrage est un RELAIS, jamais un doublon).
Le coordinateur retient en memoire, BORNE (au plus MAX_PER_WORKER sessions par machine, oubliees apres WINDOW_S sans nouvelles), quand chaque session
a ete vue :
  - le claim d'une DEUXIEME session vivante (une autre session, plus ancienne, vue depuis moins de WINDOW_S et non relayee) est REFUSE avec un motif
    explicite : la premiere garde la main, ses taches ne sont jamais interrompues ;
  - ce refus leve un incident visible (evenement `duplicate_worker_session`, attention), au plus une fois par ALERT_EVERY_S et par machine.
Un agent ancien (sans session) n'est jamais refuse ; ses baux sont marques « session inconnue ».

Tracabilite : chaque bail attribue et chaque resultat accepte sont enregistres avec agent, session, PID, empreinte d'installation et calcul (device,
dtype) dans la table lease_meta (additive ; 30 jours). GET /api/v1/x/sessions?task=<id> pour les consulter."""
import re, threading, time
from .store import J, L

WINDOW_S = 90
MAX_PER_WORKER = 16
ALERT_EVERY_S = 3600
KEEP_S = 30 * 86400
UNKNOWN = "session inconnue"
_RX = re.compile(r"[0-9a-f]{8,32}")


class Sessions:
    def __init__(self): self.lock = threading.Lock(); self.by = {}; self.alerted = {}


def _sid(body, key="session"):
    if not isinstance(body, dict): return None
    v = body.get(key)
    if v is None and key == "session": v = body.get("instance")
    return v if isinstance(v, str) and _RX.fullmatch(v) else None


def seen(app, worker_id, body, claim=False, now=None):
    """Note la session. Retourne un motif (non vide) si c'est le CLAIM d'une deuxieme session vivante (a refuser), '' sinon."""
    sid = _sid(body)
    if not sid: return ""
    S = getattr(app, "instances", None)
    if S is None: return ""
    now = time.time() if now is None else now; alert = None; prev = _sid(body, "prev_session")
    with S.lock:
        d = S.by.setdefault(worker_id, {})
        for k in [k for k, v in d.items() if now - v["last"] > WINDOW_S]: d.pop(k)
        if prev and prev != sid: d.pop(prev, None)                                 # relais : la session precedente de ce dossier est terminee
        e = d.get(sid)
        if e is None:
            e = d[sid] = {"first": now, "last": now, "agent": ""}
            while len(d) > MAX_PER_WORKER: d.pop(min(d, key=lambda k: d[k]["last"]))
        e["last"] = now
        if body.get("agent"): e["agent"] = str(body["agent"])[:12]
        older = [v for k, v in d.items() if k != sid and v["first"] <= e["first"]]
        refuse = bool(claim and older)
        if refuse and (worker_id not in S.alerted or now - S.alerted[worker_id] > ALERT_EVERY_S):
            S.alerted[worker_id] = now; alert = sorted([e["agent"] or "?"] + [v["agent"] or "?" for v in older])
    if alert:
        w = app.store.q1("SELECT name FROM workers WHERE id=?", (worker_id,))
        with app.store.tx() as db:
            app.store.event(db, "duplicate_worker_session", "error", worker=worker_id, attention=True, sessions=len(alert), agents=alert,
                            message=f"{(w or {}).get('name') or worker_id} : {len(alert)} workers tournent en même temps avec la même identité (agents {', '.join(alert)}) ; "
                                    "seule la première session reçoit des tâches. Arrêter les autres (OFSI-Setup stop dans chaque dossier, ou fermer les fenêtres)")
    return f"deuxième session vivante pour cette identité (session {sid[:8]} ; une autre session tourne déjà) : claim refusé" if refuse else ""


def meta(body):
    """Champs de tracabilite d'un claim / resultat (bornes, sans secret). Agent ancien : « session inconnue »."""
    b = body if isinstance(body, dict) else {}
    out = {"agent": str(b.get("agent") or "")[:12] or None, "session": _sid(b) or UNKNOWN, "prev_session": _sid(b, "prev_session"),
           "pid": b.get("pid") if isinstance(b.get("pid"), int) and not isinstance(b.get("pid"), bool) else None, "install": str(b.get("install") or "")[:32] or None}
    c = b.get("calcul")
    if isinstance(c, dict): out["calcul"] = {k: str(c[k])[:60] for k in ("device", "dtype") if c.get(k)}
    elif b.get("device"): out["calcul"] = {"device": str(b["device"])[:60]}
    return out


def record_claim(app, worker_id, body, resp, now=None):
    t = resp.get("task") if isinstance(resp, dict) else None
    if not isinstance(t, dict) or not t.get("lease_id"): return
    now = time.time() if now is None else now
    with app.store.tx() as db:
        db.execute("INSERT INTO lease_meta(lease_id,task_id,worker_id,t_claim,claim) VALUES(?,?,?,?,?) ON CONFLICT(lease_id) DO UPDATE SET claim=excluded.claim, t_claim=excluded.t_claim",
                   (str(t["lease_id"])[:64], str(t.get("id"))[:200], worker_id, now, J(meta(body))))


def record_result(app, worker_id, body, now=None):
    if not isinstance(body, dict) or not body.get("lease_id"): return
    now = time.time() if now is None else now; m = {**meta(body), "outcome": str(body.get("outcome") or "")[:20]}
    with app.store.tx() as db:
        db.execute("INSERT INTO lease_meta(lease_id,task_id,worker_id,t_result,result) VALUES(?,?,?,?,?) ON CONFLICT(lease_id) DO UPDATE SET result=excluded.result, t_result=excluded.t_result",
                   (str(body["lease_id"])[:64], str(body.get("task_id"))[:200], worker_id, now, J(m)))


def tick(app):
    with app.store.tx() as db: db.execute("DELETE FROM lease_meta WHERE COALESCE(t_result, t_claim, 0) < ?", (time.time() - KEEP_S,))


def list_sessions(app, qs):
    tid = (qs.get("task") or [""])[0]
    rows = (app.store.q("SELECT * FROM lease_meta WHERE task_id=? ORDER BY COALESCE(t_claim, t_result)", (tid,)) if tid else
            app.store.q("SELECT * FROM lease_meta ORDER BY COALESCE(t_result, t_claim) DESC LIMIT 200"))
    for r in rows: r["claim"] = L(r["claim"], None); r["result"] = L(r["result"], None)
    return {"leases": rows}
