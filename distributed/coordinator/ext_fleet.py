"""Categorie 01 : telemetrie de deploiement de la flotte. Chaque worker rapporte (champ OPTIONNEL `deploy` du hello) la version de ses EXE, son canal de mise a jour,
le dernier resultat d'update (ok / rollback / erreur) et son mode d'execution (service / tache / console / inconnu). On ne stocke que le dernier etat par machine.
Un ancien worker (sans `deploy`) apparait comme « non rapporte » : rien n'est devine. GET /api/v1/x/fleet : repartition des versions et des canaux, rollbacks / erreurs
recents, machines en retard sur la version la plus recente RAPPORTEE (pas sur une version « attendue » inventee)."""
import re, time
from .store import J, L

SCHEMA = "CREATE TABLE IF NOT EXISTS fleet_deploy(worker_id TEXT PRIMARY KEY, t REAL, data TEXT);"
STATUS = ("ok", "rollback", "erreur")
MODES = ("service", "tache", "console", "inconnu")
RECENT_DAYS = 14


def _db(app):
    if not getattr(app.store, "_ext_fleet_ready", False):
        with app.store.lock: app.store.db.executescript(SCHEMA)
        app.store._ext_fleet_ready = True
    return app.store


def _s(v, n=200): return None if v is None else str(v)[:n]


def clean(d):
    """Valide le champ `deploy` d'un hello (entree non fiable) : seuls des champs connus, tronques, de type attendu."""
    if not isinstance(d, dict): return None
    out = {}
    if d.get("mode") in MODES: out["mode"] = d["mode"]
    for k in ("exe_version", "channel"):
        if isinstance(d.get(k), (str, int, float)) and re.fullmatch(r"[A-Za-z0-9._+-]{1,20}", str(d[k])): out[k] = str(d[k])
    if d.get("rolled_back") is True: out["rolled_back"] = True
    lu = d.get("last_update")
    if isinstance(lu, dict) and lu.get("status") in STATUS:
        out["last_update"] = {k: _s(lu.get(k), 20 if k == "version" else 200) for k in ("status", "version", "time", "why", "code")}
    return out or None


def worker_hello(app, worker_id, body):
    d = clean((body or {}).get("deploy"))
    if d is None: return                      # ancien worker : on ne touche a rien
    s = _db(app)
    with s.tx() as db: db.execute("INSERT OR REPLACE INTO fleet_deploy(worker_id,t,data) VALUES(?,?,?)", (worker_id, time.time(), J(d)))


def vkey(v):
    try: return tuple(int(x) for x in str(v).split("."))
    except ValueError: return None


def _when(lu, fallback):
    try: return time.mktime(time.strptime(lu["time"][:19], "%Y-%m-%dT%H:%M:%S"))
    except Exception: return fallback


def fleet(app, days=RECENT_DAYS, now=None):
    s = _db(app); now = now or time.time()
    rows = s.q("SELECT w.id,w.name,w.online,w.revoked,w.agent,w.last_seen,f.t AS ft,f.data FROM workers w LEFT JOIN fleet_deploy f ON f.worker_id=w.id WHERE w.revoked=0 ORDER BY w.name")
    machines, versions, channels, modes = [], {}, {}, {}
    for r in rows:
        d = L(r["data"], None) if r["data"] else None
        m = {"id": r["id"], "name": r["name"], "online": bool(r["online"]), "agent": r["agent"] or None, "reported": d is not None, "reported_at": r["ft"],
             "exe_version": (d or {}).get("exe_version"), "channel": (d or {}).get("channel"), "mode": (d or {}).get("mode"), "last_update": (d or {}).get("last_update"),
             "rolled_back": bool((d or {}).get("rolled_back"))}
        machines.append(m)
        versions[m["exe_version"] or "non rapportee"] = versions.get(m["exe_version"] or "non rapportee", 0) + 1
        channels[m["channel"] or "non rapporte"] = channels.get(m["channel"] or "non rapporte", 0) + 1
        modes[m["mode"] or "non rapporte"] = modes.get(m["mode"] or "non rapporte", 0) + 1
    known = [(vkey(m["exe_version"]), m["exe_version"]) for m in machines if m["exe_version"] and vkey(m["exe_version"])]
    newest = max(known)[1] if known else None
    behind = [{"id": m["id"], "name": m["name"], "online": m["online"], "exe_version": m["exe_version"], "channel": m["channel"]} for m in machines
              if newest and m["exe_version"] and vkey(m["exe_version"]) and vkey(m["exe_version"]) < vkey(newest)]
    recent = []
    for m in machines:
        lu = m["last_update"]
        if lu and lu.get("status") in ("rollback", "erreur") and now - _when(lu, m["reported_at"] or now) <= days * 86400:
            recent.append({"id": m["id"], "name": m["name"], "status": lu["status"], "version": lu.get("version"), "time": lu.get("time"), "why": lu.get("why"), "code": lu.get("code")})
    recent.sort(key=lambda x: x.get("time") or "", reverse=True)
    return {"n": len(machines), "reported": sum(1 for m in machines if m["reported"]), "newest": newest, "versions": versions, "channels": channels, "modes": modes,
            "rollbacks": recent, "behind": behind, "machines": machines, "window_days": days,
            "note": "Les machines sans telemetrie (anciens workers) sont comptees « non rapportee » ; « en retard » = version rapportee inferieure a la plus recente rapportee."}


def _get(app, req):
    try: days = max(1, min(365, int((req["qs"].get("days") or [RECENT_DAYS])[0])))
    except (TypeError, ValueError): days = RECENT_DAYS
    return 200, fleet(app, days)


ROUTES = [("GET", r"/api/v1/x/fleet", _get)]
