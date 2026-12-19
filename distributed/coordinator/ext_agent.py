"""Extension « mise a jour des workers » : l'agent (worker.py, runners.py, common/...) se met a jour depuis une version du code SIGNEE et APPROUVEE.

- Agent disponible : lu dans le bundle signe de chaque version approuvee (distributed/worker/worker.py, AGENT_VERSION) ; la plus recente gagne.
- Agent >= 1.7 : le coordinateur ajoute `agent_update` {version, manifest} aux reponses claim/heartbeat d'une machine SANS tache ; le worker verifie la
  signature (comme pour une tache), valide le nouvel agent, le remplace, redemarre et rapporte (POST /api/v1/worker/agent/report).
- Agents plus anciens (1.4, 1.5, 1.6...) : une TACHE `script` (liste blanche) `distributed/worker/self_update.py`, reservee a la machine et epinglee sur la
  version source ; apres sa reussite la machine est mise en pause le temps de son redemarrage (elle ne prend pas de calcul qu'elle abandonnerait),
  puis reprise automatiquement des qu'elle se presente avec le nouvel agent.
- Automatique par defaut (reglage `auto`) ; « Mettre a jour » force une machine. Garde-fous : jamais pendant une tache, au plus 3 essais par version
  cible et par machine, 20 min entre deux essais ; un echec ou un retour arriere leve une intervention."""
import re, tarfile, time
from .store import J, L

UPDATE_CMD_MIN = (1, 7)                 # premiere version d'agent qui comprend la commande `agent_update`
TRY_GAP_S = 20 * 60; AUTOPAUSE_MAX_S = 10 * 60; MAX_TRIES = 3; TICK_S = 25; EXPERIMENT = "agent_updates"
SCRIPT = "distributed/worker/self_update.py"
_VER = re.compile(rb'^AGENT_VERSION\s*=\s*"([0-9]+(?:\.[0-9]+)*)"', re.M)
_last_tick = [0.0]


def vkey(v):
    try: return tuple(int(x) for x in str(v or "0").split("."))
    except ValueError: return (0,)


def settings(s): return {"auto": True, **(s.kv_get("agent.settings", {}) or {})}


def agent_of_version(app, vid, write_cache=True):
    """AGENT_VERSION contenu dans le bundle signe d'une version (lu une fois, mis en cache). '' si absent ou illisible.
    write_cache=False : lecture seule (appelable dans une transaction ouverte, ex. depuis le planificateur)."""
    s = app.store; k = f"agent.of.{vid}"; c = s.kv_get(k)
    if c is not None: return c
    p = s.dir / "bundles" / f"{vid}.tar.gz"; out = ""
    if p.is_file():
        try:
            with tarfile.open(p, "r:gz") as tf:
                for m in tf.getmembers():
                    if m.isfile() and m.name.rstrip("/").endswith("distributed/worker/worker.py"):
                        mm = _VER.search(tf.extractfile(m).read(400_000)); out = mm.group(1).decode() if mm else ""; break
        except (OSError, tarfile.TarError): out = ""
        if write_cache: s.kv_set(k, out)
    return out


def best(app, write_cache=True):
    """(version, agent) : version APPROUVEE qui contient l'agent le plus recent (a agent egal : la plus recente)."""
    top = None
    for v in app.store.q("SELECT id, created FROM versions WHERE status='approved' ORDER BY created DESC"):
        a = agent_of_version(app, v["id"], write_cache)
        if a and (top is None or vkey(a) > vkey(top[1])): top = (v["id"], a)
    return top or (None, "")


def _tries(s, wid): return s.kv_get(f"agent.try.{wid}", {}) or {}


def _may_try(s, wid, target, forced):
    t = _tries(s, wid)
    if t.get("target") != target: return True
    if forced and t.get("forced_at", 0) > t.get("t", 0): return True
    if t.get("n", 0) >= MAX_TRIES: return time.time() - t.get("t", 0) > 86400          # essais epuises : nouvelle serie chaque jour (sinon machine bloquee sur un vieil agent)
    return time.time() - t.get("t", 0) > TRY_GAP_S


def _note_try(s, wid, target, how, ref=""):
    t = _tries(s, wid); n = t.get("n", 0) + 1 if t.get("target") == target else 1
    s.kv_set(f"agent.try.{wid}", {**t, "target": target, "n": n, "t": time.time(), "how": how, "ref": ref})


def _wanted(app, w, target_agent):
    s = app.store
    if not target_agent or vkey(w["agent"]) >= vkey(target_agent): return False, False
    forced = bool(s.kv_get(f"agent.force.{w['id']}"))
    return (settings(s)["auto"] or forced), forced


def update_pending(app, w, min_agent):
    """Une mise a jour vers un agent >= `min_agent` sera-t-elle PROPOSEE a cette machine (agent >= 1.7, des qu'elle est sans tache) ? Vrai seulement si
    une version APPROUVEE contient un tel agent, si la mise a jour est automatique (ou forcee pour cette machine) et si les essais vers cette cible ne
    sont pas epuises. Sert au planificateur : on ne retient une tache a une machine trop ancienne QUE si la mise a jour lui arrive (jamais bloquee
    sans tache ni mise a jour)."""
    if vkey(w["agent"]) < UPDATE_CMD_MIN: return False
    vid, target = best(app, write_cache=False)                       # lecture seule : le planificateur appelle ceci dans sa transaction
    if not vid or vkey(target)[:len(min_agent)] < tuple(min_agent): return False
    want, forced = _wanted(app, w, target)
    if not want: return False
    t = _tries(app.store, w["id"])
    if t.get("target") == target and t.get("n", 0) >= MAX_TRIES and not (forced and t.get("forced_at", 0) > t.get("t", 0)): return False
    return True


def _busy(s, wid):
    return bool(s.q1("SELECT 1 FROM tasks WHERE lease_worker=? AND status IN ('leased','running','suspending')", (wid,)))


# ------------------------------------------------------------------ agents >= 1.7 : commande dans les reponses
def worker_response(app, worker_id, resp):
    s = app.store; w = s.q1("SELECT id, name, agent, paused FROM workers WHERE id=?", (worker_id,))
    if not w: return
    auto_paused = s.kv_get(f"agent.autopause.{worker_id}")
    if auto_paused and vkey(w["agent"]) >= vkey(auto_paused.get("to")):          # revenu avec le nouvel agent : reprise automatique
        with s.tx() as db:
            db.execute("UPDATE workers SET paused=0 WHERE id=?", (worker_id,))
            s.event(db, "agent_updated", "info", worker=worker_id, agent=w["agent"], via="tache", message=f"{w['name']} : agent {auto_paused.get('from')} -> {w['agent']}, machine reprise")
        s.kv_set(f"agent.autopause.{worker_id}", None); s.kv_set(f"agent.force.{worker_id}", None)
    elif auto_paused and time.time() - auto_paused.get("t", 0) > AUTOPAUSE_MAX_S:          # toujours l'ancien agent : pas de blocage, intervention
        with s.tx() as db:
            db.execute("UPDATE workers SET paused=0 WHERE id=?", (worker_id,))
            s.event(db, "agent_update_failed", "warning", worker=worker_id, attention=True, message=f"{w['name']} n'a pas redémarré avec le nouvel agent {auto_paused.get('to')} "
                    f"(toujours {w['agent']}) : lancé hors de son lanceur, ou retour arrière ? Machine reprise ; relancer le worker à la main pour finir la mise à jour")
        s.kv_set(f"agent.autopause.{worker_id}", None)
    if resp.get("task") or resp.get("task_id") or vkey(w["agent"]) < UPDATE_CMD_MIN: return
    if _busy(s, worker_id): return
    vid, target = best(app); want, forced = _wanted(app, w, target)
    if not want or not _may_try(s, worker_id, target, forced): return
    v = s.q1("SELECT manifest FROM versions WHERE id=? AND status='approved'", (vid,))
    if not v: return
    resp["agent_update"] = {"version": vid, "agent": target, "manifest": L(v["manifest"], {})}
    _note_try(s, worker_id, target, "commande", vid)
    with s.tx() as db: s.event(db, "agent_update_sent", "info", worker=worker_id, version=vid, agent_from=w["agent"], agent_to=target)


def route_report(app, req):
    """Rapport du worker (>= 1.7) apres une mise a jour : appliquee, deja a jour, echec, ou retour arriere au demarrage."""
    s = app.store; b = req["body"] or {}; wid = req["worker"]; w = s.q1("SELECT name, agent FROM workers WHERE id=?", (wid,))
    st = str(b.get("status", ""))[:20]; msg = str(b.get("message", ""))[:400]
    if st not in ("applied", "committed", "skipped", "failed", "rolled_back"): raise ValueError("statut inconnu")
    bad = st in ("failed", "rolled_back")
    with s.tx() as db:
        s.event(db, "agent_update_failed" if bad else "agent_updated" if st == "committed" else "agent_update_report", "warning" if bad else "info", worker=wid, attention=bad,
                status=st, agent_from=str(b.get("from", ""))[:12], agent_to=str(b.get("to", ""))[:12],
                message=f"{w['name'] if w else wid} : mise à jour de l'agent {st}" + (f" ({msg})" if msg else ""))
    if st == "committed": s.kv_set(f"agent.force.{wid}", None)
    if st == "applied": s.kv_set(f"agent.pending.{wid}", {"t": time.time(), "from": str(b.get("from", ""))[:12], "to": str(b.get("to", ""))[:12]})
    elif st in ("committed", "rolled_back", "failed"): s.kv_set(f"agent.pending.{wid}", None)
    return 200, {"ok": True}


STUCK_S = 10 * 60


def check_stuck(app, now=None):
    """`applied` sans `committed` et machine muette depuis plus de 10 min : incident visible (une fois par mise a jour). Constat du 2026-12-17 : PC
    passe en 3.3 a 17:23:46, plus jamais reconnecte, rien de signale. Revenue avec le nouvel agent (sans rapport) ou l'ancien : attente levee."""
    s = app.store; now = time.time() if now is None else now; out = []
    for r in s.q("SELECT k, v FROM kv WHERE k LIKE 'agent.pending.%'"):
        p = L(r["v"], None); wid = r["k"][len("agent.pending."):]
        if not isinstance(p, dict): continue
        w = s.q1("SELECT name, agent, online, last_seen, revoked FROM workers WHERE id=?", (wid,))
        if not w or w["revoked"]: s.kv_set(r["k"], None); continue
        if p.get("to") and vkey(w["agent"]) >= vkey(p["to"]) and (w["last_seen"] or 0) > p["t"] + 5: s.kv_set(r["k"], None); continue   # revenue a jour
        silent = now - max(float(p.get("t") or 0), float(w["last_seen"] or 0))
        if silent > STUCK_S and not p.get("alerted"):
            with s.tx() as db:
                s.event(db, "agent_update_stuck", "error", worker=wid, attention=True, agent_from=p.get("from"), agent_to=p.get("to"), silent_min=int(silent // 60),
                        message=f"{w['name']} : mise à jour de l'agent {p.get('from')} -> {p.get('to')} appliquée, puis plus aucune nouvelle depuis {int(silent // 60)} min "
                                "(jamais confirmée). Vérifier le PC : OFSI-Setup status, worker-data/agent_update.json ; le gardien restaure l'ancien agent après 5 min (agent >= 3.4)")
            s.kv_set(r["k"], {**p, "alerted": now}); out.append(wid)
    return out


# ------------------------------------------------------------------ agents anciens : tache script
def _open_task(s, wid):
    tid = (s.kv_get(f"agent.task.{wid}") or {}).get("task")
    if not tid: return None
    t = s.q1("SELECT id, status FROM tasks WHERE id=?", (tid,))
    return t if t and t["status"] not in ("succeeded", "failed", "cancelled") else None


def create_update_task(app, w, vid, target, why):
    s = app.store; n = _tries(s, w["id"]).get("n", 0) + 1 if _tries(s, w["id"]).get("target") == target else 1
    tid = f"agent_update_{w['id']}_{target.replace('.', '_')}_{n}_{int(time.time())}"
    spec = {"experiment": {"id": EXPERIMENT, "title": "Mises à jour de l'agent des workers", "hypothesis": "maintenance : aucune mesure scientifique"},
            "tasks": [{"id": tid, "name": f"Mise à jour de l'agent ({w['agent'] or '?'} -> {target}) · {w['name']}", "kind": "script", "version": vid,
                       "params": {"script": SCRIPT, "args": ["--machine", w["id"]], "nonce": f"{target}-{n}-{int(time.time())}"}, "req": {"cores": 1}, "priority": 1000, "value": 1, "est_cost": 60, "max_attempts": 1,
                       "placement": {"workers": [w["id"]], "best": False},
                       "description": f"Met à jour l'agent du worker depuis la version signée {vid} (sauvegarde + retour arrière automatique) ; {why}"}]}
    r = app.planner.submit(spec)
    created = (r.get("created") or [None])[0]
    if not created: return None
    s.kv_set(f"agent.task.{w['id']}", {"task": created, "target": target, "from": w["agent"], "version": vid}); _note_try(s, w["id"], target, "tache", created)
    with s.tx() as db: s.event(db, "agent_update_task", "info", task=created, worker=w["id"], version=vid, agent_from=w["agent"], agent_to=target)
    return created


def tick(app):
    if time.time() - _last_tick[0] < TICK_S: return
    _last_tick[0] = time.time(); s = app.store
    try: check_stuck(app)
    except Exception: pass
    vid, target = best(app)
    if not vid: return
    for w in s.q("SELECT id, name, agent, online, revoked, last_seen FROM workers WHERE revoked=0 AND online=1"):
        if vkey(w["agent"]) >= UPDATE_CMD_MIN or not w["agent"]: continue          # agents recents : commande ; agent inconnu : rien
        want, forced = _wanted(app, w, target)
        if not want or _open_task(s, w["id"]) or _busy(s, w["id"]) or s.kv_get(f"agent.autopause.{w['id']}"): continue
        if not _may_try(s, w["id"], target, forced): continue
        create_update_task(app, w, vid, target, "automatique" if not forced else "demandée depuis l'interface")


def on_complete(app, task_id, body):
    if not str(task_id or "").startswith("agent_update_"): return
    s = app.store; t = s.q1("SELECT id, status, lease_worker, placement FROM tasks WHERE id=?", (task_id,))
    if not t: return
    wid = (L(t["placement"], {}).get("workers") or [None])[0] or t["lease_worker"]; meta = s.kv_get(f"agent.task.{wid}") or {}
    if body.get("outcome") == "succeeded":
        # le script a remplace l'agent et programme l'arret du worker (relance par son lanceur) : pause le temps du redemarrage
        ag = (s.q1("SELECT agent FROM workers WHERE id=?", (wid,)) or {}).get("agent", "")
        with s.tx() as db:
            db.execute("UPDATE workers SET paused=1, idle_reason='redémarrage pour mise à jour de l''agent' WHERE id=?", (wid,))
            if vkey(ag) >= UPDATE_CMD_MIN: db.execute("UPDATE workers SET command='restart' WHERE id=?", (wid,))     # le script ne tue pas un agent recent
        s.kv_set(f"agent.autopause.{wid}", {"to": meta.get("target"), "from": meta.get("from"), "t": time.time()})
    elif body.get("outcome") == "failed":
        with s.tx() as db: s.event(db, "agent_update_failed", "warning", task=task_id, worker=wid, attention=True, message=f"mise à jour de l'agent en échec : {str(body.get('error', ''))[-300:]}")


# ------------------------------------------------------------------ API d'administration
def _status(app, req):
    s = app.store; vid, target = best(app); st = settings(s); rows = []
    for w in s.q("SELECT id, name, agent, online, paused, revoked FROM workers WHERE revoked=0 ORDER BY name"):
        tr = _tries(s, w["id"]); task = _open_task(s, w["id"]); ap = s.kv_get(f"agent.autopause.{w['id']}")
        state = ("a_jour" if not target or vkey(w["agent"]) >= vkey(target) else "redemarrage" if ap else "en_cours" if task else
                 "abandon" if tr.get("target") == target and tr.get("n", 0) >= MAX_TRIES else "en_attente")
        rows.append({"id": w["id"], "name": w["name"], "agent": w["agent"], "online": bool(w["online"]), "state": state, "via": "commande" if vkey(w["agent"]) >= UPDATE_CMD_MIN else "tache",
                     "task": task["id"] if task else None, "tries": tr if tr.get("target") == target else {}, "forced": bool(s.kv_get(f"agent.force.{w['id']}"))})
    versions = {v["id"]: agent_of_version(app, v["id"]) for v in s.q("SELECT id FROM versions WHERE status IN ('approved','canary') ORDER BY created DESC LIMIT 20")}
    return 200, {"auto": st["auto"], "latest": {"version": vid, "agent": target}, "versions": versions, "workers": rows,
                 "rules": {"max_tries": MAX_TRIES, "gap_min": TRY_GAP_S // 60, "command_min_agent": ".".join(map(str, UPDATE_CMD_MIN))}}


def _settings(app, req):
    b = req["body"] or {}
    if not isinstance(b.get("auto"), bool): raise ValueError("auto (booleen) attendu")
    app.store.kv_set("agent.settings", {**settings(app.store), "auto": b["auto"]})
    with app.store.tx() as db: app.store.event(db, "agent_update_settings", "info", auto=b["auto"])
    return 200, {"ok": True, "auto": b["auto"]}


def _force(app, req):
    s = app.store; wid = str((req["body"] or {}).get("worker", ""))
    w = s.q1("SELECT id, name, agent, online FROM workers WHERE id=? AND revoked=0", (wid,))
    if not w: raise ValueError("machine inconnue")
    vid, target = best(app)
    if not vid: raise ValueError("aucune version approuvée ne contient d'agent")
    if vkey(w["agent"]) >= vkey(target): return 200, {"ok": True, "message": f"{w['name']} est déjà à jour (agent {w['agent']})"}
    s.kv_set(f"agent.force.{wid}", True); t = _tries(s, wid); s.kv_set(f"agent.try.{wid}", {**t, "forced_at": time.time()})
    if vkey(w["agent"]) < UPDATE_CMD_MIN:
        if _open_task(s, wid): return 200, {"ok": True, "message": "une tâche de mise à jour est déjà en file pour cette machine"}
        tid = create_update_task(app, w, vid, target, "demandée depuis l'interface")
        return 200, {"ok": True, "task": tid, "message": f"tâche de mise à jour créée ({w['agent'] or '?'} -> {target}) ; elle démarre dès que la machine est libre"}
    return 200, {"ok": True, "message": f"mise à jour {w['agent']} -> {target} envoyée à la prochaine connexion de {w['name']} (sans tâche en cours)"}


ROUTES = [("GET", r"/api/v1/x/agent", _status), ("POST", r"/api/v1/x/agent/settings", _settings), ("POST", r"/api/v1/x/agent/update", _force)]
WORKER_ROUTES = [("POST", r"/api/v1/worker/agent/report", route_report)]
