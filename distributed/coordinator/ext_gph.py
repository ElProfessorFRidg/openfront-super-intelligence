"""Debit de parties en direct par machine (parties par heure), calcule par le coordinateur a partir de COMPTES remontes par les workers.

Entree : chaque worker (agent >= 3.4) remonte pour chaque tache de jeu {done, total, running, t_last_game} (heartbeat de tache, fin de tache, ou
POST /api/v1/worker/games par le canal instantane). `done` est CUMULATIF par bail : le coordinateur n'ajoute que la difference (idempotent : un
renvoi, un heartbeat rejoue ou un redemarrage du coordinateur ne comptent jamais deux fois). Agents anciens : rien pendant la tache ; a la fin d'une
eval / paired_eval acceptee, le nombre de parties du resultat (n) est compte a l'heure de la fin.

Stockage (SQLite, survit aux redemarrages et aux changements de tache, borne) :
  games_min(worker_id, minute, n)  compteurs par minute, 25 h gardees (au plus ~1500 lignes par machine) ;
  games_lease(lease_id, ...)       dernier compte vu par bail (calcul de la difference), 26 h gardees.
Aucune issue de partie n'est jamais recue ni stockee : seulement des comptes.

Calcul pour chaque machine et pour l'ensemble :
  gph     parties terminees dans les 60 dernieres minutes (la minute la plus ancienne comptee au prorata de son recouvrement) ;
  gph15   parties des 15 dernieres minutes x 4 (meme regle) ;
  last_h  entier : parties des minutes entierement comprises dans la derniere heure ;
  today   depuis minuit, heure de Paris (zoneinfo Europe/Paris ; repli : regle europeenne de l'heure d'ete) ;
  running parties jouees en parallele en ce moment (somme des taches actives de la machine).

Adresse publique GET /api/v1/public/live (sans jeton) : seulement si OFSI_PUBLIC_LIVE=1 (sinon 404), reponse en cache 10 s, appels limites par IP et
globalement (429). Format EXACT et liste blanche stricte : ni issue de partie, ni IP, ni identifiant interne, ni jeton. Du materiel, seulement 4 mesures par PC (temperature,
processeur, RAM libre, disque libre ; ext_sensors) et la place libre du serveur, demandees par Aubin pour le widget (22/12) ; null sans mesure fraiche."""
import datetime, json, os, re, threading, time
from .store import L

KEEP_MIN = 25 * 60
KEEP_LEASE_S = 26 * 3600
MAX_DELTA = 5000                         # garde-fou : un compte aberrant ne peut pas inonder les statistiques
PUBLIC_MAX = 12
PUBLIC_CACHE_S = 10.0
TOTAL_KEYS = ("gph", "gph15", "last_h", "today", "online", "busy", "server_disk_gb")
MACHINE_KEYS = ("name", "online", "busy", "gph", "gph15", "last_h", "today", "running", "task", "exp", "last_game", "last_seen",
                "temp_c", "cpu_pct", "ram_free_gb", "disk_free_gb")
PUBLIC_KEYS = ("t", "total", "machines")


# ---------------------------------------------------------------------------- minuit a Paris
def _last_sunday(y, m):
    d = (datetime.date(y, m + 1, 1) - datetime.timedelta(days=1)) if m < 12 else datetime.date(y, 12, 31)
    return d - datetime.timedelta(days=(d.weekday() + 1) % 7)


def _paris_offset(ts):
    """Decalage UTC de Paris (s), regle europeenne : heure d'ete du dernier dimanche de mars 01:00 UTC au dernier dimanche d'octobre 01:00 UTC."""
    y = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).year
    a = datetime.datetime.combine(_last_sunday(y, 3), datetime.time(1), datetime.timezone.utc).timestamp()
    b = datetime.datetime.combine(_last_sunday(y, 10), datetime.time(1), datetime.timezone.utc).timestamp()
    return 7200 if a <= ts < b else 3600


def paris_midnight_fallback(now):
    local_mid = (int(now) + _paris_offset(now)) // 86400 * 86400
    return float(local_mid - _paris_offset(local_mid - 3600))          # a minuit local, le changement d'heure (01:00 UTC) n'a pas encore eu lieu


def paris_midnight(now, zi=True):
    """Epoch de minuit (heure de Paris) du jour de `now` : zoneinfo si la base des fuseaux est presente, sinon la regle europeenne."""
    if zi:
        try:
            from zoneinfo import ZoneInfo
            d = datetime.datetime.fromtimestamp(now, ZoneInfo("Europe/Paris"))
            return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        except Exception: pass
    return paris_midnight_fallback(now)


# ---------------------------------------------------------------------------- entree
def _clean(item):
    if not isinstance(item, dict): return None
    def i(v, lo=0, hi=10**7):
        if isinstance(v, bool): return None
        try: x = int(v)
        except (TypeError, ValueError): return None
        return x if lo <= x <= hi else None
    done = i(item.get("done"))
    if done is None: return None
    return {"done": done, "total": i(item.get("total")), "running": i(item.get("running"), 0, 4096) or 0}


def _bump(db, worker_id, now, n):
    db.execute("INSERT INTO games_min(worker_id,minute,n) VALUES(?,?,?) ON CONFLICT(worker_id,minute) DO UPDATE SET n=n+excluded.n", (worker_id, int(now // 60), int(n)))


def ingest(app, worker_id, task_id, lease_id, item, now=None):
    """Compte cumulatif {done,total,running} pour (tache, bail) de cette machine ; ignore si ce n'est pas le bail courant de la tache sur cette machine.
    Retourne le nombre de parties NOUVELLES comptees (difference avec le dernier compte vu pour ce bail)."""
    g = _clean(item)
    if g is None or not task_id or not lease_id: return 0
    s = app.store; now = time.time() if now is None else now; lease_id = str(lease_id)[:64]
    with s.tx() as db:
        t = db.execute("SELECT lease_id, lease_worker FROM tasks WHERE id=?", (str(task_id)[:200],)).fetchone()
        if not t or t["lease_id"] != lease_id or t["lease_worker"] != worker_id: return 0
        prev = db.execute("SELECT done, worker_id FROM games_lease WHERE lease_id=?", (lease_id,)).fetchone()
        if prev and prev["worker_id"] != worker_id: return 0
        delta = max(0, min(MAX_DELTA, g["done"] - (prev["done"] if prev else 0)))
        if prev:
            db.execute("UPDATE games_lease SET done=MAX(done,?), total=?, running=?, t=?, t_game=CASE WHEN ?>0 THEN ? ELSE t_game END WHERE lease_id=?",
                       (g["done"], g["total"], g["running"], now, delta, now, lease_id))
        else:
            db.execute("INSERT INTO games_lease(lease_id,worker_id,task_id,done,total,running,t,t_game) VALUES(?,?,?,?,?,?,?,?)",
                       (lease_id, worker_id, str(task_id)[:200], g["done"], g["total"], g["running"], now, now if delta > 0 else None))
        if delta > 0: _bump(db, worker_id, now, delta)
    return delta


def ingest_body(app, worker_id, body, now=None):
    """Heartbeat / fin de tache : champ optionnel `games` (agent >= 3.4). Ne leve jamais (un compte n'empeche jamais un heartbeat)."""
    if not isinstance(body, dict) or not isinstance(body.get("games"), dict): return 0
    try: return ingest(app, worker_id, body.get("task_id"), body.get("lease_id"), body["games"], now)
    except Exception: return 0


def legacy_complete(app, worker_id, body, now=None):
    """Fin de tache ACCEPTEE pour un bail sans aucun compte remonte (agent < 3.4) : eval -> n parties, paired_eval -> 2 x n (comptes du resultat)."""
    try:
        s = app.store; now = time.time() if now is None else now
        if not isinstance(body, dict) or body.get("outcome") != "succeeded" or not body.get("lease_id"): return 0
        lid = str(body["lease_id"])[:64]
        if s.q1("SELECT 1 FROM games_lease WHERE lease_id=?", (lid,)): return 0
        t = s.q1("SELECT kind FROM tasks WHERE id=?", (str(body.get("task_id"))[:200],))
        if not t or t["kind"] not in ("eval", "paired_eval"): return 0
        n = (body.get("result") or {}).get("n")
        if not isinstance(n, int) or isinstance(n, bool) or n <= 0: return 0
        n = min(MAX_DELTA, n * (2 if t["kind"] == "paired_eval" else 1))
        with s.tx() as db:
            db.execute("INSERT OR IGNORE INTO games_lease(lease_id,worker_id,task_id,done,total,running,t,t_game) VALUES(?,?,?,?,?,0,?,?)",
                       (lid, worker_id, str(body.get("task_id"))[:200], n, n, now, now))
            _bump(db, worker_id, now, n)
        return n
    except Exception: return 0


def route_games(app, req):
    """POST /api/v1/worker/games {"games": [{task_id, lease_id, done, total, running, t_last_game}]} (canal instantane, au plus toutes les 15 s)."""
    items = (req["body"] or {}).get("games")
    if not isinstance(items, list): raise ValueError("games : liste attendue")
    n = 0
    for it in items[:16]:
        if isinstance(it, dict): n += ingest(app, req["worker"], it.get("task_id"), it.get("lease_id"), it)
    return 200, {"ok": True, "new": n}


WORKER_ROUTES = [("POST", r"/api/v1/worker/games", route_games)]


# ---------------------------------------------------------------------------- calcul
def window(rows, now, span):
    """(entier, flottant) : parties dans (now - span, now]. Entier = minutes entierement dans la fenetre ; flottant = + prorata de la minute a cheval."""
    lo = now - span; full = 0; frac = 0.0
    for m, n in rows:
        a = m * 60; b = a + 60
        if b <= lo or a > now: continue
        if a >= lo: full += n
        else: frac += n * (b - lo) / 60.0
    return full, full + frac


ZERO = {"gph": 0.0, "gph15": 0.0, "last_h": 0, "today": 0, "running": 0, "last_game": None}


def stats(app, now=None):
    """{worker_id: {gph, gph15, last_h, today, running, last_game}} et '*' = ensemble des machines. Sans partie : zeros (jamais null)."""
    s = app.store; now = time.time() if now is None else now
    mid = paris_midnight(now); since = int(min(now - 3600, mid) // 60) - 1
    per = {}
    for r in s.q("SELECT worker_id, minute, n FROM games_min WHERE minute>=?", (since,)): per.setdefault(r["worker_id"], []).append((r["minute"], r["n"]))
    active = {r["lease_id"]: r["lease_worker"] for r in s.q("SELECT lease_id, lease_worker FROM tasks WHERE status IN ('leased','running') AND lease_id IS NOT NULL")}
    run, last = {}, {}
    for r in s.q("SELECT lease_id, worker_id, running, t, t_game FROM games_lease WHERE t>?", (now - KEEP_LEASE_S,)):
        if active.get(r["lease_id"]) == r["worker_id"] and now - r["t"] < 300: run[r["worker_id"]] = run.get(r["worker_id"], 0) + int(r["running"] or 0)
        if r["t_game"]: last[r["worker_id"]] = max(last.get(r["worker_id"], 0), r["t_game"])
    out = {}; tot = {"gph": 0.0, "gph15": 0.0, "last_h": 0, "today": 0, "running": 0, "last_game": None}
    for wid in set(per) | set(run) | set(last):
        rows = per.get(wid, [])
        lh, g60 = window(rows, now, 3600); _, g15 = window(rows, now, 900)
        today = sum(n for m, n in rows if m * 60 >= mid)
        lg = last.get(wid) or ((max(m for m, _ in rows) * 60 + 59) if rows else None)
        out[wid] = {"gph": round(g60, 1), "gph15": round(g15 * 4, 1), "last_h": int(lh), "today": int(today), "running": int(run.get(wid, 0)), "last_game": int(lg) if lg else None}
        tot["gph"] += g60; tot["gph15"] += g15 * 4; tot["last_h"] += int(lh); tot["today"] += int(today); tot["running"] += int(run.get(wid, 0))
        if lg and (tot["last_game"] is None or lg > tot["last_game"]): tot["last_game"] = int(lg)
    tot["gph"] = round(tot["gph"], 1); tot["gph15"] = round(tot["gph15"], 1); out["*"] = tot
    return out


def decorate_workers(app, ws):
    """/api/v1/status : gph, gph15, last_h, today, running, last_game sur chaque machine (zeros sans partie, hors ligne compris)."""
    st = stats(app)
    for w in ws: w.update(st.get(w["id"]) or ZERO)


def total(app):
    """/api/v1/status : meme calcul pour l'ensemble des machines (+ online, busy)."""
    return dict(stats(app).get("*") or ZERO)


def tick(app):
    """Purge bornee (VPS 512 Mo : aucune structure qui grossit sans limite)."""
    s = app.store; now = time.time()
    with s.tx() as db:
        db.execute("DELETE FROM games_min WHERE minute<?", (int(now // 60) - KEEP_MIN,))
        db.execute("DELETE FROM games_lease WHERE t<?", (now - KEEP_LEASE_S,))


# ---------------------------------------------------------------------------- adresse publique
_SHORT = re.compile(r"[^A-Za-z0-9_.-]")


def short_task(kind, params):
    """Nom court : script sans dossier ni .py (eval_big, league...) ; sinon le type de tache (eval, paired_eval, ppo_train...)."""
    if kind == "script":
        sc = str((params or {}).get("script") or "").rsplit("/", 1)[-1]
        name = sc[:-3] if sc.endswith(".py") else sc
    else: name = str(kind or "")
    return _SHORT.sub("", name)[:40] or None


def public_payload(app, now=None):
    from . import ext_sensors as SN
    s = app.store; now = time.time() if now is None else now; st = stats(app, now)
    tasks = {}
    for t in s.q("SELECT lease_worker, kind, params, experiment_id FROM tasks WHERE status IN ('leased','running','suspending') ORDER BY started"):
        tasks.setdefault(t["lease_worker"], t)
    ms = []
    for w in s.q("SELECT id, name, online, last_seen FROM workers WHERE revoked=0"):
        g = st.get(w["id"]) or ZERO; t = tasks.get(w["id"]); m = SN.latest(app, w["id"], now)
        ms.append({"name": str(w["name"] or "?")[:40], "online": bool(w["online"]), "busy": t is not None, "gph": float(g["gph"]), "gph15": float(g["gph15"]),
                   "last_h": int(g["last_h"]), "today": int(g["today"]), "running": int(g["running"]),
                   "task": short_task(t["kind"], L(t["params"], {})) if t else None, "exp": (str(t["experiment_id"])[:64] if t and t["experiment_id"] else None),
                   "last_game": g["last_game"], "last_seen": int(w["last_seen"]) if w["last_seen"] else None,
                   "temp_c": m.get("temp_c"), "cpu_pct": m.get("cpu_pct"), "ram_free_gb": m.get("ram_avail_gb"), "disk_free_gb": m.get("disk_free_gb")})
    ms.sort(key=lambda m: (not m["online"], -m["gph"], m["name"]))
    tot = st["*"]
    return {"t": int(now), "total": {"gph": float(tot["gph"]), "gph15": float(tot["gph15"]), "last_h": int(tot["last_h"]), "today": int(tot["today"]),
                                     "online": sum(1 for m in ms if m["online"]), "busy": sum(1 for m in ms if m["busy"]), "server_disk_gb": SN.coordinator_disk_gb(app)},
            "machines": ms[:PUBLIC_MAX]}


def whitelist_violations(obj):
    """Champs hors de la liste blanche, recursivement ([] si conforme). Verifie par le serveur avant tout envoi ET par les tests."""
    if not isinstance(obj, dict): return ["<racine>"]
    bad = [k for k in obj if k not in PUBLIC_KEYS]
    tot = obj.get("total")
    if not isinstance(tot, dict): bad.append("total")
    else: bad += ["total." + str(k) for k, v in tot.items() if k not in TOTAL_KEYS or isinstance(v, (dict, list))]
    ms = obj.get("machines")
    if not isinstance(ms, list): bad.append("machines")
    else:
        for m in ms:
            if not isinstance(m, dict): bad.append("machines[]"); continue
            bad += ["machines[]." + str(k) for k, v in m.items() if k not in MACHINE_KEYS or isinstance(v, (dict, list))]
    if not isinstance(obj.get("t"), int): bad.append("t")
    return bad


class PublicLive:
    """Cache 10 s + limites d'appels (par IP et global, fenetre glissante d'une minute, memoire bornee)."""
    def __init__(self, per_ip=None, global_=None, cache_s=PUBLIC_CACHE_S, max_keys=4096):
        self.per_ip = int(per_ip or os.environ.get("OFSI_PUBLIC_LIVE_PER_IP", "30")); self.global_ = int(global_ or os.environ.get("OFSI_PUBLIC_LIVE_GLOBAL", "600"))
        self.cache_s = cache_s; self.max_keys = max_keys; self.lock = threading.Lock(); self.hits = {}; self.all = []; self.cached = (0.0, b"")

    @staticmethod
    def enabled(): return os.environ.get("OFSI_PUBLIC_LIVE", "") == "1"

    def allow(self, key, now=None):
        now = time.time() if now is None else now
        with self.lock:
            self.all = [t for t in self.all if t > now - 60]
            if len(self.all) >= self.global_: return False
            v = [t for t in self.hits.get(key, []) if t > now - 60]
            if len(v) >= self.per_ip: self.hits[key] = v; return False
            v.append(now); self.hits[key] = v; self.all.append(now)
            if len(self.hits) > self.max_keys:
                for k in [k for k, x in self.hits.items() if not x or x[-1] <= now - 60]: self.hits.pop(k, None)
                while len(self.hits) > self.max_keys: self.hits.pop(next(iter(self.hits)))
            return True

    def body(self, app, now=None):
        now = time.time() if now is None else now
        with self.lock:
            t, b = self.cached
            if b and 0 <= now - t < self.cache_s: return b
        obj = public_payload(app, now)
        bad = whitelist_violations(obj)
        if bad: raise RuntimeError("champ public hors liste blanche : " + ", ".join(bad))
        b = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        with self.lock: self.cached = (now, b)
        return b
