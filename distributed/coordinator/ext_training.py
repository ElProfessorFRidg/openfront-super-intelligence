"""Suivi visuel : entrainements en direct, machines lisibles, experiences et interventions. Lecture seule (roles admin et lecture), aucune donnee inventee :
tout vient des tables existantes (tasks, metrics, workers, events) ; la seule donnee NOUVELLE est l'historique materiel des machines (table hw_samples).

GET /api/v1/x/training[?days=7&limit=30]          taches ppo_train en cours ou recentes : progression vers max_decisions, debit mesure, temps restant estime,
                                                   machine et GPU, dernieres metriques. `recent200_winrate` = indicateur d'ENTRAINEMENT (adversaires du curriculum),
                                                   jamais une mesure de force (seule une evaluation appariee mesure la force).
GET /api/v1/x/training/<tache>/series[?n=3000&points=600]   courbes (colonnes) par update ; une reprise remplace les updates rejoues (la derniere valeur gagne).
GET /api/v1/x/machines/overview                    machines : en ligne / hors ligne DEPUIS quand (sessions), GPU et VRAM, charge, taches, quarantaine, echecs 24 h.
GET /api/v1/x/machines/<id>/hw-history[?hours=24]  historique materiel echantillonne par le coordinateur (1 point / SAMPLE_S au plus par machine, conserve KEEP_H h).
GET /api/v1/x/experiments/overview                 experiences (taches par statut), echecs avec leur classe d'erreur et la politique associee, interventions requises.

Stockage : table hw_samples creee a la demande (CREATE TABLE IF NOT EXISTS, comme ext_fleet) ; un coordinateur plus ancien l'ignore (retour arriere sans effet)."""
import json, time
from .store import J, L
from . import incidents

SCHEMA = "CREATE TABLE IF NOT EXISTS hw_samples(id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id TEXT, t REAL, row TEXT); CREATE INDEX IF NOT EXISTS hw_samples_w ON hw_samples(worker_id, t);"
SAMPLE_S = 60
KEEP_H = 48
ACTIVE = ("leased", "running", "suspending")
SERIES_KEYS = ("env_steps", "decisions_per_s", "recent200_winrate", "recent200_mean_return", "recent200_progress", "pg_loss", "v_loss", "entropy", "approx_kl",
               "grad_norm", "clipfrac", "kl_ref", "bc_aux", "stage", "wall_s", "collect_s", "train_s", "invalid_exec_frac", "episodes_finished")
WINRATE_NOTE = ("Taux de victoire interne (200 dernières parties d'entraînement, adversaires et cartes du curriculum) : indicateur d'entraînement, "
                "PAS une mesure de force. La force se mesure par une évaluation appariée (paired_eval) sur des parties tenues à l'écart.")
_last_sample = {}


def _db(app):
    if not getattr(app.store, "_ext_training_ready", False):
        with app.store.lock: app.store.db.executescript(SCHEMA)
        app.store._ext_training_ready = True
    return app.store


def _num(v): return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def _int_qs(req, k, d, lo, hi):
    try: return max(lo, min(hi, int((req["qs"].get(k) or [d])[0])))
    except (TypeError, ValueError): return d


# ---------------------------------------------------------------- historique materiel (echantillonne par le coordinateur)
def worker_response(app, worker_id, resp):
    """Appele apres chaque claim/heartbeat : au plus un echantillon par SAMPLE_S et par machine (lecture de workers.live, deja a jour)."""
    now = time.time()
    if now - _last_sample.get(worker_id, 0) < SAMPLE_S: return
    _last_sample[worker_id] = now; s = _db(app)
    w = s.q1("SELECT live FROM workers WHERE id=?", (worker_id,)); lv = L(w["live"], {}) if w else {}
    if not lv: return
    row = {k: _num(lv.get(k)) for k in ("load1", "ram_avail_gb", "disk_free_gb")}
    from . import ext_sensors as SN
    tc = SN.latest(app, worker_id, now).get("temp_c")
    if tc is not None: row["temp_c"] = tc
    for k in ("gpu_util", "vram_free_gb"):
        if isinstance(lv.get(k), list): row[k] = [_num(x) for x in lv[k][:8]]
    tasks = [r["id"] for r in s.q("SELECT id FROM tasks WHERE lease_worker=? AND status IN ('leased','running','suspending')", (worker_id,))]
    if tasks: row["tasks"] = tasks
    with s.tx() as db: db.execute("INSERT INTO hw_samples(worker_id,t,row) VALUES(?,?,?)", (worker_id, now, J(row)))


def tick(app):
    s = _db(app)
    with s.tx() as db: db.execute("DELETE FROM hw_samples WHERE t < ?", (time.time() - KEEP_H * 3600,))


def hw_history(app, req):
    wid = req["match"].group(1); hours = _int_qs(req, "hours", 24, 1, KEEP_H); s = _db(app)
    rows = s.q("SELECT t,row FROM hw_samples WHERE worker_id=? AND t>=? ORDER BY t", (wid, time.time() - hours * 3600))
    return 200, {"worker": wid, "hours": hours, "sample_s": SAMPLE_S, "keep_h": KEEP_H, "points": [{"t": r["t"], **L(r["row"], {})} for r in rows],
                 "note": "échantillons pris par le coordinateur à la réception des heartbeats (aucun point quand la machine est hors ligne)"}


# ---------------------------------------------------------------- entrainements
def _workers(app):
    out = {}
    for w in app.store.q("SELECT id,name,online,last_seen,hw,live FROM workers"):
        hw, lv = L(w["hw"], {}), L(w["live"], {}); g = (hw.get("gpus") or [None])[0] or {}
        out[w["id"]] = {"id": w["id"], "name": w["name"], "online": bool(w["online"]), "last_seen": w["last_seen"], "cuda": bool(hw.get("cuda")), "cores": hw.get("cores"),
                        "gpu": {"name": g.get("name"), "vram_gb": g.get("vram_gb")} if g else None,
                        "live": {"load1": _num(lv.get("load1")), "gpu_util": (lv.get("gpu_util") or [None])[0], "vram_free_gb": (lv.get("vram_free_gb") or [None])[0],
                                 "ram_avail_gb": _num(lv.get("ram_avail_gb"))}}
    return out


def _rate(rows):
    """Debit (decisions/s) MESURE sur les dernieres updates d'un meme segment d'execution (wall_s croissant), sinon moyenne de decisions_per_s."""
    pts = [r for r in rows if _num(r.get("env_steps")) is not None and _num(r.get("wall_s")) is not None]
    if len(pts) >= 2:
        i = len(pts) - 1
        while i > 0 and pts[i - 1]["wall_s"] < pts[i]["wall_s"] and pts[i - 1]["env_steps"] < pts[i]["env_steps"]: i -= 1     # meme segment (pas de reprise entre les deux)
        first, last = pts[i], pts[-1]
        if last["wall_s"] - first["wall_s"] > 0:
            return (last["env_steps"] - first["env_steps"]) / (last["wall_s"] - first["wall_s"]), f"mesuré sur {len(pts) - 1 - i} {'update' if len(pts) - 1 - i == 1 else 'updates'} (env_steps / wall_s)"
    d = [r["decisions_per_s"] for r in rows if _num(r.get("decisions_per_s"))]
    if d: return sum(d[-10:]) / len(d[-10:]), "moyenne de decisions_per_s (10 dernières updates)"
    return None, "aucune mesure de débit"


def training(app, req):
    days = _int_qs(req, "days", 7, 1, 90); lim = _int_qs(req, "limit", 30, 1, 200); s = app.store; now = time.time()
    rows = s.q("""SELECT id,name,status,experiment_id,params,progress,lease_worker,started,finished,updated,created,attempts,max_attempts,error_class,reason,checkpoint_sha,env,resolved,result
                  FROM tasks WHERE kind='ppo_train' AND (status IN ('leased','running','suspending','ready','waiting','suspended','held','blocked') OR COALESCE(updated,created) >= ?)
                  ORDER BY CASE WHEN status IN ('leased','running','suspending') THEN 0 ELSE 1 END, COALESCE(updated,created) DESC LIMIT ?""", (now - days * 86400, lim))
    W = _workers(app); out = []
    for t in rows:
        p, prog = L(t["params"], {}), L(t["progress"], {}) or {}
        mrows = [L(r["row"], {}) for r in reversed(s.q("SELECT row FROM metrics WHERE task_id=? ORDER BY id DESC LIMIT 40", (t["id"],)))]
        mrows = [r for r in mrows if r.get("source") != "coordinateur"]
        last_t = (s.q1("SELECT MAX(t) m, COUNT(*) n FROM metrics WHERE task_id=?", (t["id"],)) or {})
        last = mrows[-1] if mrows else {k: v for k, v in prog.items() if k != "source"}
        steps = _num(last.get("env_steps")); total = _num(p.get("max_decisions")); upd = _num(last.get("update"))
        if total is None and _num(p.get("updates")): total_kind, total, done = "updates", p["updates"], upd
        else: total_kind, done = "decisions", steps
        rate, basis = _rate(mrows)
        active = t["status"] in ACTIVE
        frac = min(1.0, done / total) if done is not None and total else None
        per_upd = steps / upd if steps and upd else None                  # decisions par update (pour une cible exprimee en updates)
        rate_units = rate if total_kind == "decisions" else (rate / per_upd if rate and per_upd else None)
        eta = max(0.0, (total - done) / rate_units) if active and total and done is not None and rate_units else None
        stale = bool(active and last_t.get("m") and now - last_t["m"] > 600)
        w = W.get(t["lease_worker"]) if t["lease_worker"] else None
        res = L(t["result"], {}) or {}
        out.append({"id": t["id"], "name": t["name"], "status": t["status"], "experiment_id": t["experiment_id"], "started": t["started"], "finished": t["finished"],
                    "updated": t["updated"], "attempts": t["attempts"], "max_attempts": t["max_attempts"], "error_class": t["error_class"], "reason": t["reason"],
                    "device": p.get("device", "auto"), "env": L(t["env"], {}), "version": (L(t["resolved"], {}) or {}).get("version"), "checkpoint_sha": t["checkpoint_sha"],
                    "update": upd, "env_steps": steps, "total": total, "total_kind": total_kind, "frac": frac, "rate": round(rate, 2) if rate else None, "rate_basis": basis,
                    "eta_s": round(eta) if eta is not None else None, "last_metric_t": last_t.get("m"), "points": last_t.get("n") or 0, "stale": stale,
                    "last": {k: _num(last.get(k)) for k in SERIES_KEYS + ("update",) if _num(last.get(k)) is not None},
                    "worker": w, "used_gpu": res.get("used_gpu") if isinstance(res, dict) else None, "summary": res.get("summary") if isinstance(res, dict) else None})
    return 200, {"t": now, "days": days, "tasks": out, "winrate_note": WINRATE_NOTE,
                 "eta_note": "Temps restant = (cible - avancement) / débit mesuré ; estimation linéaire, sans les pauses ni les reprises à venir."}


def series(app, req):
    tid = req["match"].group(1); s = app.store; n = _int_qs(req, "n", 3000, 10, 5000); maxp = _int_qs(req, "points", 600, 20, 3000)
    t = s.q1("SELECT id,kind,status,params FROM tasks WHERE id=?", (tid,))
    if not t: return 404, {"error": "tâche inconnue"}
    rows = [(r["t"], L(r["row"], {})) for r in reversed(s.q("SELECT t,row FROM metrics WHERE task_id=? ORDER BY id DESC LIMIT ?", (tid, n)))]
    real = [(tt, r) for tt, r in rows if r.get("source") != "coordinateur"]
    src = "worker" if real else ("coordinateur" if rows else "aucune")
    by = {}
    for tt, r in (real or rows):
        x = _num(r.get("update", r.get("step")))
        if x is not None: by[x] = (tt, r)                      # reprise : l'update rejouee remplace l'ancienne (derniere valeur gagne)
    xs = sorted(by); replaced = len(real or rows) - len(xs)
    if len(xs) > maxp:
        stride = len(xs) / maxp; keep = sorted({xs[int(i * stride)] for i in range(maxp)} | {xs[-1]}); xs = keep
    keys = sorted({k for x in xs for k, v in by[x][1].items() if _num(v) is not None and k not in ("update", "step")})
    return 200, {"task": tid, "kind": t["kind"], "status": t["status"], "source": src, "n_rows": len(rows), "replaced_by_resume": replaced, "x": xs,
                 "t": [by[x][0] for x in xs], "series": {k: [_num(by[x][1].get(k)) for x in xs] for k in keys},
                 "max_decisions": _num(L(t["params"], {}).get("max_decisions")), "winrate_note": WINRATE_NOTE}


# ---------------------------------------------------------------- machines
def machines(app, req):
    s = app.store; now = time.time(); st = app.status()["workers"]
    extra = {r["id"]: r for r in s.q("SELECT id,sessions,quarantine_until,trips,created,command FROM workers WHERE revoked=0")}
    fails = {}
    for e in s.q("SELECT worker_id, data FROM events WHERE type='task_failed' AND t>=?", (now - 86400,)):
        d = L(e["data"], {}) or {}; fails.setdefault(e["worker_id"], {}).setdefault(d.get("error_class") or "inconnue", 0); fails[e["worker_id"]][d.get("error_class") or "inconnue"] += 1
    out = []
    for w in st:
        x = extra.get(w["id"], {}); sess = L(x.get("sessions"), []) or []; hw, lv = w["hw"] or {}, w["live"] or {}
        since = (sess[-1][0] if sess and w["online"] else w["last_seen"])
        q_until = x.get("quarantine_until") or 0
        gpus = []
        for i, g in enumerate(hw.get("gpus") or []):
            gu = (lv.get("gpu_util") or [])[i] if i < len(lv.get("gpu_util") or []) else None
            vf = (lv.get("vram_free_gb") or [])[i] if i < len(lv.get("vram_free_gb") or []) else None
            gpus.append({"name": g.get("name"), "vram_gb": g.get("vram_gb"), "util": gu, "vram_free_gb": vf})
        tasks = w.get("tasks") or ([w["task"]] if w["task"] else [])
        state = ("arret" if w["stopping"] else "hors_ligne" if not w["online"] else "quarantaine" if q_until > now else "pause" if w["paused"]
                 else "occupe" if tasks else "libre")
        out.append({"id": w["id"], "name": w["name"], "state": state, "online": w["online"], "since": since, "since_s": round(now - since) if since else None,
                    "last_seen": w["last_seen"], "paused": w["paused"], "canary": w["canary"], "agent": w["agent"], "idle_reason": w["idle_reason"],
                    "quarantine_until": q_until if q_until > now else None, "quarantine_left_s": round(q_until - now) if q_until > now else None, "trips": x.get("trips") or 0,
                    "cpu": hw.get("cpu_model"), "cores": hw.get("cores"), "ram_gb": hw.get("ram_gb"), "os": hw.get("os"), "cuda": bool(hw.get("cuda")), "engine": bool(hw.get("engine")),
                    "load1": _num(lv.get("load1")), "load_frac": (min(1.0, lv["load1"] / hw["cores"]) if _num(lv.get("load1")) is not None and hw.get("cores") else None),
                    "ram_avail_gb": _num(lv.get("ram_avail_gb")), "disk_free_gb": _num(lv.get("disk_free_gb")), "gpus": gpus,
                    "slots": w.get("slots"), "free_slots": w.get("free_slots"), "tasks": tasks, "failures_24h": fails.get(w["id"], {})})
    order = {"occupe": 0, "libre": 1, "quarantaine": 2, "pause": 3, "arret": 4, "hors_ligne": 5}
    out.sort(key=lambda m: (order.get(m["state"], 9), m["name"] or ""))
    return 200, {"t": now, "machines": out, "revoked": len(app.status()["revoked_workers"])}


# ---------------------------------------------------------------- experiences, echecs, interventions
def experiments(app, req):
    s = app.store; now = time.time()
    counts = {}
    for r in s.q("SELECT experiment_id e, status, COUNT(*) n FROM tasks GROUP BY experiment_id, status"): counts.setdefault(r["e"], {})[r["status"]] = r["n"]
    classes = {}
    for r in s.q("SELECT experiment_id e, error_class c, COUNT(*) n FROM tasks WHERE status='failed' GROUP BY experiment_id, error_class"): classes.setdefault(r["e"], {})[r["c"] or "inconnue"] = r["n"]
    exps = [{"id": e["id"], "title": e["title"], "status": e["status"], "priority": e["priority"], "hypothesis": e["hypothesis"], "created": e["created"],
             "tasks": counts.get(e["id"], {}), "n": sum(counts.get(e["id"], {}).values()), "failed_by_class": classes.get(e["id"], {})}
            for e in s.q("SELECT id,title,status,priority,hypothesis,created FROM experiments ORDER BY created DESC LIMIT 200")]
    failures = [{**{k: r[k] for k in ("id", "name", "kind", "experiment_id", "attempts", "max_attempts", "finished", "updated")}, "error_class": r["error_class"] or "inconnue",
                 "reason": (r["reason"] or "")[:400], "advice": incidents.POLICY.get(r["error_class"] or "crash", incidents.POLICY["crash"])["note"],
                 "human": incidents.POLICY.get(r["error_class"] or "crash", incidents.POLICY["crash"])["human"]}
                for r in s.q("SELECT id,name,kind,experiment_id,attempts,max_attempts,finished,updated,error_class,reason FROM tasks WHERE status='failed' ORDER BY COALESCE(finished,updated) DESC LIMIT 100")]
    retrying = [{**{k: r[k] for k in ("id", "name", "kind", "experiment_id", "attempts", "max_attempts")}, "error_class": r["error_class"], "not_before": r["not_before"],
                 "retry_in_s": max(0, round((r["not_before"] or 0) - now))}
                for r in s.q("SELECT id,name,kind,experiment_id,attempts,max_attempts,error_class,not_before FROM tasks WHERE status='ready' AND attempts>0 AND error_class<>'' ORDER BY updated DESC LIMIT 50")]
    blocked = s.q("SELECT id,name,kind,experiment_id,reason,updated FROM tasks WHERE status IN ('blocked','held') ORDER BY updated DESC LIMIT 100")
    att = []
    for e in s.q("SELECT seq,t,type,severity,task_id,worker_id,experiment_id,data FROM events WHERE attention=1 AND acked=0 ORDER BY seq DESC LIMIT 100"):
        d = L(e["data"], {}) or {}
        att.append({**{k: e[k] for k in ("seq", "t", "type", "severity", "task_id", "worker_id", "experiment_id")},
                    "summary": {k: (str(d[k])[:300] if not isinstance(d[k], (int, float, bool)) else d[k]) for k in ("error_class", "reason", "advice", "why", "human_needed", "retry", "version", "detail", "error") if k in d}})
    by_class = {}
    for f in failures: by_class[f["error_class"]] = by_class.get(f["error_class"], 0) + 1
    return 200, {"t": now, "experiments": exps, "failures": failures, "failures_by_class": by_class, "retrying": retrying, "blocked": blocked, "attention": att,
                 "policy": {k: {"retry": v["retry"], "human": v["human"], "note": v["note"]} for k, v in incidents.POLICY.items()}}


ROUTES = [("GET", r"/api/v1/x/training", training), ("GET", r"/api/v1/x/training/([A-Za-z0-9_.:-]+)/series", series),
          ("GET", r"/api/v1/x/machines/overview", machines), ("GET", r"/api/v1/x/machines/([A-Za-z0-9_.-]+)/hw-history", hw_history),
          ("GET", r"/api/v1/x/experiments/overview", experiments)]
