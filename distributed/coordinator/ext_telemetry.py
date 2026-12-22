"""Telemetrie AUTOMATIQUE du coordinateur : un instantane par experience active, toutes les 5 minutes, publie seul, + l'endpoint public du widget.

Avant : `widget/build_status.py` lisait le dernier fichier `reports/*telemetrie*` (celui de D1, ecrit a la main le 17/12) ; personne n'ecrivait de telemetrie pour D2, D2bis ni les collectes.
Maintenant le coordinateur, qui connait deja chaque tache, chaque machine et chaque bail, ecrit lui-meme :
  reports/<experience>/telemetrie.json   machine-lisible (schema `ofsi-telemetrie/1`) — lu par widget/build_status.py
  reports/<experience>/telemetrie.md     le meme etat, lisible
  reports/coordinateur/telemetrie.json   toutes les experiences actives + l'etat global (machines, mode du pilote)
Contenu d'un instantane : taches pretes / en cours / reussies / echouees / annulees ; parties ou decisions faites sur le total ; debit sur 1 h et 6 h ; fin estimee (UTC) ; machines actives
avec leur tache (identifiant PSEUDONYME : aucun nom de machine dans GitHub) ; interruptions (depuis, jusqu'a, cause) ; heure de l'instantane.

COMPTEURS SEULEMENT. Le depot est public et les IA du projet doivent rester aveugles : aucune issue de partie (win, survit, end...) n'est lue, calculee, stockee ni publiee ici — ce module ne
lit que des statuts de taches, des durees et des comptes. Chaque document passe par `privacy.Gate` (secrets, chemins, adresses privees) ET `privacy.outcome_scan` AVANT d'etre mis en file ;
la file de publication le revérifie avant de pousser. Les cles « since / until » (et non start / end) evitent tout faux positif du detecteur d'issues.

GET /api/v1/public/widget (sans jeton, lecture seule, cache 10 s, limites par IP) : meme format que widget/status.json pour les champs vivants (at, state, now, run), + liste blanche de nombres.
Active par OFSI_PUBLIC_WIDGET=1 ou OFSI_PUBLIC_LIVE=1 (meme decision du proprietaire que /api/v1/public/live). Le widget lit CET endpoint d'abord, puis widget/status.json en repli."""
import json, os, re, threading, time
from . import privacy
from .store import L, J, dur_fr
from . import ext_gph as GPH

SCHEMA = "ofsi-telemetrie/1"
SNAP_EVERY_S = 300
ACTIVE_RECENT_S = 3 * 3600          # une experience finie depuis moins de 3 h reste dans l'instantane (dernier etat visible)
MAX_MACHINES = 12; MAX_INTERRUPTIONS = 10; INTERRUPT_WINDOW_S = 24 * 3600
LIVE = ("ready", "waiting"); RUN = ("leased", "running", "suspending")
CAUSES = {"lease_expired": "bail expiré (machine éteinte ou coupure réseau)", "task_requeued": "machine redémarrée"}
ERR_CLASS = re.compile(r"[a-z_]{1,24}")
MAPS_N = {"train": 8, "heldout": 4, "train+heldout": 12}


def iso(t): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


# ---------------------------------------------------------------------------- unites
def planned(t):
    """(unite, quantite prevue) d'une tache, deduite de ses PARAMETRES (jamais de ses resultats) : decisions (--decisions N), parties (per x cartes x difficultes), sinon 1 tache."""
    p = L(t["params"], {}) or {}; args = p.get("args") or []
    if t["kind"] == "script" and isinstance(args, list) and "--decisions" in args:
        try: return "decisions", int(args[args.index("--decisions") + 1])
        except (ValueError, IndexError): pass
    if t["kind"] in ("eval", "paired_eval") and all(k in p for k in ("per", "maps", "difficulties")):
        try: return "games", int(p["per"]) * len(str(p["difficulties"]).split(",")) * MAPS_N[str(p["maps"])]
        except (ValueError, KeyError, TypeError): pass
    return "tasks", 1


def _games_done(s, task_ids):
    if not task_ids: return 0
    q = ",".join("?" * len(task_ids))
    return sum(int(r["done"] or 0) for r in s.q(f"SELECT done FROM games_lease WHERE task_id IN ({q})", tuple(task_ids)))


def _experiment(app, e, now, names=False):
    s = app.store; eid = e["id"]
    rows = s.q("SELECT id,kind,params,status,started,finished,lease_worker FROM tasks WHERE experiment_id=?", (eid,))
    c = {k: 0 for k in ("ready", "running", "succeeded", "failed", "cancelled", "waiting", "other")}
    for t in rows:
        k = "ready" if t["status"] == "ready" else "running" if t["status"] in RUN else t["status"] if t["status"] in c else "other"
        c[k] += 1
    live_rows = [t for t in rows if t["status"] != "cancelled"]
    units = {planned(t)[0] for t in live_rows} or {"tasks"}
    unit = units.pop() if len(units) == 1 else "tasks"
    q = (lambda t: planned(t)[1] if unit != "tasks" else 1)
    camp = None
    try:
        from . import ext_continuous
        camp = ext_continuous.units(app, eid)
    except Exception: camp = None
    if camp and camp["unit"] == unit:
        # `total` = plafond de la campagne, SAUF si l'experience contient deja plus (taches soumises par un autre outil, ex. le cron keepbusy avec un plafond plus haut) :
        # jamais « fait > total » (constate en production le 22/12 : 1 310 000 / 300 000 decisions)
        done, committed = camp["done"], camp["committed"]; total = max(camp["total"], committed)
    else:
        done = sum(q(t) for t in rows if t["status"] == "succeeded"); total = sum(q(t) for t in live_rows); committed = total
    running_ids = [t["id"] for t in rows if t["status"] in RUN]
    if unit == "games": done += _games_done(s, running_ids)                      # parties deja jouees par les taches en cours (comptes remontes par les workers)
    remaining = max(0, sum(q(t) for t in rows if t["status"] in LIVE + RUN) - (_games_done(s, running_ids) if unit == "games" else 0))
    def per_h(win):
        n = sum(q(t) for t in rows if t["status"] == "succeeded" and (t["finished"] or 0) >= now - win)
        return round(n / (win / 3600), 2)
    h1, h6 = per_h(3600), per_h(6 * 3600); rate = h6 or h1
    eta = int(now + remaining / rate * 3600) if rate > 0 and remaining > 0 else None
    # machines actives avec leur tache
    ms = []
    for t in rows:
        if t["status"] not in RUN or not t["lease_worker"]: continue
        w = s.q1("SELECT name FROM workers WHERE id=?", (t["lease_worker"],))
        ms.append({"machine": (str(w["name"])[:40] if names and w else privacy.pseudonym(t["lease_worker"])), "task": t["id"][:64]})
    interruptions = []
    for ev in s.q("SELECT seq,t,type,task_id,data FROM events WHERE experiment_id=? AND type IN ('lease_expired','task_requeued','task_failed') AND t>? ORDER BY seq DESC LIMIT 60", (eid, now - INTERRUPT_WINDOW_S)):
        d = L(ev["data"], {}) or {}
        if ev["type"] == "task_failed":
            if not d.get("retry"): continue                                    # echec definitif : visible dans les compteurs « echouees », pas une interruption
            cls = str(d.get("error_class") or "")
            cause = f"échec {cls} (reprise automatique)" if ERR_CLASS.fullmatch(cls) else "échec (reprise automatique)"
        else: cause = CAUSES[ev["type"]]
        nxt = s.q1("SELECT t FROM events WHERE type='task_started' AND task_id=? AND t>? ORDER BY t LIMIT 1", (ev["task_id"], ev["t"]))
        interruptions.append({"since": iso(ev["t"]), "until": iso(nxt["t"]) if nxt else None, "cause": cause})
        if len(interruptions) >= MAX_INTERRUPTIONS: break
    state = "run" if c["running"] else "idle" if (c["ready"] or c["waiting"]) else "done"
    return {"experiment": eid, "title": str(e.get("title") or eid)[:120], "state": state,
            "tasks": {"ready": c["ready"], "running": c["running"], "succeeded": c["succeeded"], "failed": c["failed"], "cancelled": c["cancelled"], "waiting": c["waiting"], "other": c["other"], "total": len(rows)},
            "progress": {"unit": unit, "done": int(done), "total": int(total), "committed": int(committed)},
            "rate": {"unit": unit, "h1": h1, "h6": h6}, "eta_utc": iso(eta) if eta else None, "eta_t": eta,
            "machines": ms[:MAX_MACHINES], "interruptions": interruptions}


def _active(s, now):
    return s.q("""SELECT e.id, e.title, e.priority FROM experiments e WHERE e.status<>'archived' AND EXISTS(SELECT 1 FROM tasks t WHERE t.experiment_id=e.id AND
                  (t.status IN ('ready','waiting','leased','running','suspending','suspended','blocked','held') OR t.finished>?)) ORDER BY e.priority DESC, e.id""", (now - ACTIVE_RECENT_S,))


def snapshots(app, now=None, names=False):
    """Etat complet : {schema, at, t, coordinator:{...}, experiments:[...]}. Nombres, identifiants d'experience/tache et chaines de la liste ci-dessus : jamais d'issue de partie."""
    from . import pilot
    s = app.store; now = time.time() if now is None else now
    exps = [_experiment(app, e, now, names) for e in _active(s, now)]
    cfg = pilot.get_config(s); ws = s.q("SELECT id,online,last_seen,revoked FROM workers WHERE revoked=0")
    online = [w for w in ws if w["online"] and (w["last_seen"] or 0) >= now - 90]
    busy = {r["lease_worker"] for r in s.q("SELECT DISTINCT lease_worker FROM tasks WHERE status IN ('leased','running','suspending')")}
    ready_n = s.q1("SELECT COUNT(*) n FROM tasks WHERE status='ready'")["n"]
    idle_n = sum(1 for w in online if w["id"] not in busy)
    return {"schema": SCHEMA, "at": iso(now), "t": int(now),
            "coordinator": {"mode": cfg["mode"], "paused": cfg["paused"], "online": len(online), "busy": sum(1 for w in online if w["id"] in busy), "idle": idle_n, "ready": ready_n,
                            "idle_with_backlog": idle_n if ready_n else 0},
            "experiments": exps}


# ---------------------------------------------------------------------------- documents publies
def markdown(snap, ex):
    t, p, r = ex["tasks"], ex["progress"], ex["rate"]; un = {"decisions": "décisions", "games": "parties", "tasks": "tâches"}[p["unit"]]
    L_ = [f"<!-- {SCHEMA} -->", f"# Télémétrie du coordinateur — {ex['experiment']}", "", f"Instantané : {snap['at']} (UTC), écrit par le coordinateur, sans intervention humaine.", "",
          f"État : **{ {'run': 'en cours', 'idle': 'à l arrêt avec des tâches prêtes', 'done': 'terminé'}[ex['state']] }**", "",
          "| prêtes | en cours | réussies | échouées | annulées | en attente |", "|---|---|---|---|---|---|",
          f"| {t['ready']} | {t['running']} | {t['succeeded']} | {t['failed']} | {t['cancelled']} | {t['waiting']} |", "",
          f"Avancement : **{p['done']} / {p['total']} {un}** (engagé : {p['committed']}).", "",
          f"Débit : {r['h1']} {un}/h sur 1 h, {r['h6']} {un}/h sur 6 h. Fin estimée : {ex['eta_utc'] or 'inconnue (aucun débit mesuré)'}.", ""]
    if ex["machines"]: L_ += ["Machines actives :"] + [f"- `{m['machine']}` : {m['task']}" for m in ex["machines"]] + [""]
    else: L_ += ["Aucune machine active sur cette expérience.", ""]
    if ex["interruptions"]: L_ += ["Interruptions (24 h) :"] + [f"- depuis {i['since']} jusqu'à {i['until'] or 'maintenant (non reprise)'} : {i['cause']}" for i in ex["interruptions"]] + [""]
    L_ += ["Compteurs seulement : aucune issue de partie n'est lue ni publiée par le coordinateur.", ""]
    return "\n".join(L_)


def documents(snap, widget=None):
    """[(chemin, contenu)] : un JSON + un markdown par experience, plus le global et, si fourni, `reports/coordinateur/widget.json` (corps identique a /api/v1/public/widget :
    c'est ce que lit widget/build_status.py quand l'endpoint est injoignable). Contenu deterministe (sans horloge cachee) hors `at`/`t`."""
    docs = []
    for ex in snap["experiments"]:
        one = {"schema": SCHEMA, "at": snap["at"], "t": snap["t"], "coordinator": snap["coordinator"], **ex}
        docs.append((f"reports/{ex['experiment']}/telemetrie.json", json.dumps(one, indent=1, ensure_ascii=False, sort_keys=True)))
        docs.append((f"reports/{ex['experiment']}/telemetrie.md", markdown(snap, ex)))
    docs.append(("reports/coordinateur/telemetrie.json", json.dumps(snap, indent=1, ensure_ascii=False, sort_keys=True)))
    if widget is not None: docs.append(("reports/coordinateur/widget.json", json.dumps(widget, indent=1, ensure_ascii=False, sort_keys=True)))
    return docs


def is_released(s, experiment_id):
    e = s.q1("SELECT meta FROM experiments WHERE id=?", (experiment_id,)); return bool(e and (L(e["meta"], {}) or {}).get("public_outcomes"))


def publish(app, now=None):
    """Construit l'instantane, verifie chaque document (Gate + issues), met en file (remplacement) puis declenche la publication. -> resume."""
    s = app.store; now = time.time() if now is None else now; snap = snapshots(app, now); gate = privacy.Gate(); queued = blocked = 0
    widget = widget_payload(app, now, snap)
    bad = widget_violations(widget) + [f["where"] for f in privacy.outcome_scan(widget)]
    for path, content in documents(snap, None if bad else widget):
        g = gate.check(path, content)
        if g["verdict"] != "ok":
            blocked += 1
            with s.tx() as db: s.event(db, "telemetry_blocked", "error", attention=True, path=path, rules=sorted({f["rule"] for f in g["findings"]}), where=[f["where"] for f in g["findings"]][:5])
            continue
        with s.tx() as db: s.enqueue_publish(db, path, content, replace=True)
        queued += 1
    s.kv_set("telemetry.state", {"t": now, "queued": queued, "blocked": blocked, "experiments": [e["experiment"] for e in snap["experiments"]]})
    pub = getattr(app, "publisher", None)
    if pub and queued: threading.Thread(target=pub.flush, daemon=True, name="telemetry-flush").start()
    return {"queued": queued, "blocked": blocked, "experiments": len(snap["experiments"])}


def tick(app):
    s = app.store; st = s.kv_get("telemetry.state", {}) or {}
    if time.time() - st.get("t", 0) < SNAP_EVERY_S: return
    publish(app)


# ---------------------------------------------------------------------------- widget
WIDGET_TOP = ("at", "t", "state", "now", "run", "tasks", "machines", "experiments", "interruptions_24h", "autonomy")
WIDGET_RUN = ("name", "done", "total", "rate", "unit", "per", "eta", "end")
WIDGET_TASKS = ("ready", "running", "succeeded", "failed", "cancelled")
WIDGET_MACH = ("online", "busy", "idle")
WIDGET_EXP = ("id", "state", "ready", "running", "done", "total", "unit", "rate", "eta")
UNITS = {"décisions", "parties", "tâches"}; STATES = {"run", "idle", "done"}; MODES = {"auto", "dry", "off"}
_ISO = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00"); _LABEL = re.compile(r"[\w .·:/+()-]{1,80}")
UNIT_FR = {"decisions": "décisions", "games": "parties", "tasks": "tâches"}


def widget_payload(app, now=None, snap=None):
    """Meme forme que widget/status.json pour les champs VIVANTS (at, state, now, run{name,done,total,rate,unit,per,eta,end}) + nombres du coordinateur. Aucune issue de partie."""
    now = time.time() if now is None else now; snap = snap or snapshots(app, now, names=False); co = snap["coordinator"]; exps = snap["experiments"]
    live = [e for e in exps if e["state"] == "run"] or [e for e in exps if e["state"] == "idle"]
    pick = live[0] if live else (exps[0] if exps else None); run = None; label = "aucune expérience active"
    if pick:
        p = pick["progress"]; unit = UNIT_FR[p["unit"]]; rate = pick["rate"]["h6"] or pick["rate"]["h1"]
        run = {"name": pick["experiment"][:48], "done": p["done"], "total": p["total"], "rate": round(rate), "unit": unit, "per": "/h"}
        if pick["eta_t"]: run["eta"] = run["end"] = pick["eta_t"] * 1000
        label = f"{pick['experiment']} · {p['done']}/{p['total']} {unit}"[:80]
    tot = {k: sum(e["tasks"][k] for e in exps) for k in WIDGET_TASKS}
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(now)), "t": int(now), "state": "run" if any(e["state"] == "run" for e in exps) else "idle", "now": label, "run": run,
            "tasks": tot, "machines": {"online": co["online"], "busy": co["busy"], "idle": co["idle"]},
            "experiments": [{"id": e["experiment"][:48], "state": e["state"], "ready": e["tasks"]["ready"], "running": e["tasks"]["running"], "done": e["progress"]["done"], "total": e["progress"]["total"],
                             "unit": UNIT_FR[e["progress"]["unit"]], "rate": round(e["rate"]["h6"] or e["rate"]["h1"]), "eta": (e["eta_t"] * 1000) if e["eta_t"] else None} for e in exps[:12]],
            "interruptions_24h": sum(len(e["interruptions"]) for e in exps), "autonomy": {"mode": co["mode"] if co["mode"] in MODES else "off", "paused": int(bool(co["paused"]))}}


def widget_violations(obj):
    """Champs hors liste blanche, recursivement ([] si conforme). Verifie avant tout envoi ET par les tests : nombres, enumerations, identifiants d'experience, horodatage."""
    bad = []; num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if not isinstance(obj, dict): return ["<racine>"]
    bad += [k for k in obj if k not in WIDGET_TOP]
    if not _ISO.fullmatch(str(obj.get("at", ""))): bad.append("at")
    if not isinstance(obj.get("t"), int): bad.append("t")
    if obj.get("state") not in STATES: bad.append("state")
    if not isinstance(obj.get("now"), str) or not _LABEL.fullmatch(obj["now"]): bad.append("now")
    r = obj.get("run")
    if r is not None:
        if not isinstance(r, dict): bad.append("run")
        else:
            bad += ["run." + k for k in r if k not in WIDGET_RUN]
            bad += [f"run.{k}" for k in ("done", "total", "rate", "eta", "end") if k in r and not num(r[k])]
            if not _LABEL.fullmatch(str(r.get("name", ""))): bad.append("run.name")
            if r.get("unit") not in UNITS or r.get("per") != "/h": bad.append("run.unit")
    for key, allowed in (("tasks", WIDGET_TASKS), ("machines", WIDGET_MACH)):
        v = obj.get(key)
        if not isinstance(v, dict): bad.append(key); continue
        bad += [f"{key}.{k}" for k, x in v.items() if k not in allowed or not num(x)]
    ex = obj.get("experiments")
    if not isinstance(ex, list): bad.append("experiments")
    else:
        for e in ex:
            if not isinstance(e, dict): bad.append("experiments[]"); continue
            bad += ["experiments[]." + k for k in e if k not in WIDGET_EXP]
            bad += [f"experiments[].{k}" for k in ("ready", "running", "done", "total", "rate") if not num(e.get(k))]
            if e.get("unit") not in UNITS or e.get("state") not in STATES or not _LABEL.fullmatch(str(e.get("id", ""))) or (e.get("eta") is not None and not num(e["eta"])): bad.append("experiments[].id/unit/state/eta")
    if not num(obj.get("interruptions_24h")): bad.append("interruptions_24h")
    a = obj.get("autonomy")
    if not isinstance(a, dict) or set(a) - {"mode", "paused"} or a.get("mode") not in MODES or a.get("paused") not in (0, 1): bad.append("autonomy")
    return bad


class PublicWidget(GPH.PublicLive):
    """Memes limites et cache (10 s) que /api/v1/public/live ; corps = widget_payload verifie contre la liste blanche ET le detecteur d'issues."""
    @staticmethod
    def enabled(): return os.environ.get("OFSI_PUBLIC_WIDGET", "") == "1" or os.environ.get("OFSI_PUBLIC_LIVE", "") == "1"

    def body(self, app, now=None):
        now = time.time() if now is None else now
        with self.lock:
            t, b = self.cached
            if b and 0 <= now - t < self.cache_s: return b
        obj = widget_payload(app, now)
        bad = widget_violations(obj) + [f["where"] for f in privacy.outcome_scan(obj)] + [f["rule"] for f in privacy.scan(obj)]
        if bad: raise RuntimeError("champ public hors liste blanche : " + ", ".join(map(str, bad)))
        b = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        with self.lock: self.cached = (now, b)
        return b


# ---------------------------------------------------------------------------- routes
def route_get(app, req):
    s = app.store; st = s.kv_get("telemetry.state", {}) or {}; pub = s.q("SELECT path,status,mode,created,commit_sha,error FROM publish WHERE path LIKE 'reports/%' AND (path LIKE '%/telemetrie.%' OR path LIKE '%/widget.json') ORDER BY created DESC LIMIT 40")
    return 200, {"state": st, "publication": pub, "publisher_configured": bool(getattr(app, "publisher", None)), "snapshot": snapshots(app)}


def route_publish_now(app, req): return 200, publish(app)


def route_release(app, req):
    """Libere (ou reverrouille) les ISSUES d'une experience pour la publication des resultats de taches (verdict publie par le proprietaire). Jamais la telemetrie."""
    b = req["body"] or {}; eid = str(b.get("experiment") or ""); on = bool(b.get("released")); s = app.store
    e = s.q1("SELECT meta FROM experiments WHERE id=?", (eid,))
    if not e: return 404, {"error": "expérience inconnue"}
    meta = L(e["meta"], {}) or {}
    if on: meta["public_outcomes"] = True
    else: meta.pop("public_outcomes", None)
    with s.tx() as db:
        db.execute("UPDATE experiments SET meta=? WHERE id=?", (J(meta), eid)); s.event(db, "outcomes_release", "warning", experiment=eid, attention=True, released=on)
        n = db.execute("UPDATE publish SET status='pending', error=NULL, verdict='' WHERE status='withheld' AND path LIKE ?", (f"results/{eid}/%",)).rowcount if on else 0
    return 200, {"experiment": eid, "released": on, "requeued": n}


ROUTES = [("GET", r"/api/v1/x/telemetry", route_get), ("POST", r"/api/v1/x/telemetry/publish", route_publish_now), ("POST", r"/api/v1/x/telemetry/release-outcomes", route_release)]
