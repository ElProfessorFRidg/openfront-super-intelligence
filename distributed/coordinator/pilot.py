"""Superviseur deterministe du coordinateur (CTRL-01 / CTRL-05 / CTRL-10). AUCUN modele de langage dans la boucle des baux : ce module n'utilise que l'etat
de la base et des regles ecrites ici ; Claude lit ses sorties (API) et peut ajouter des RECOMMANDATIONS, jamais des actions cachees.

Trois modes (stockes durablement, `kv`) :
  off  : aucune observation enregistree ;
  dry  : observe, propose, journalise « ce que j'aurais fait » ; n'applique RIEN (reste disponible : `POST /api/v1/pilot/control {"mode":"dry"}`) ;
  auto : (DEFAUT depuis feat/coord-autonome) applique SEULEMENT la liste fermee d'actions bornees ci-dessous, avec budget horaire, pause globale et annulation (undo).
Actions automatiques possibles (liste fermee) : `release_pin` / `steal_pin` / `release_group` (placement : voir sched.py et constraints.py ; epinglage nominatif expire apres 30 min de
machine perdue, paquet apparie jamais separe), `campaign_topup` (campagnes continues : ext_continuous.py), `retarget_version` (re-pointer une tache en attente dont la version est revoquee vers une version APPROUVEE de cles de
compatibilite EGALES, preuve = manifestes ; sans preuve : proposition seulement ; jamais pendant l'execution ; ancienne/nouvelle version tracees),
`lift_exclusion` (rendre une tache en attente a une machine en ligne exclue depuis 30 min pour une panne d'environnement ; borne par max_attempts),
`retry_transient` (une seule relance automatique d'une tache echouee pour cause reseau/timeout), `diag_chain` / `diag_repair` (CTRL-07 : lancer la chaine de diagnostic
de ext_diag sur un incident de classe machine, puis sa reparation bornee ; jamais deux chaines sur une meme machine). Tout le reste = proposition ou intervention humaine.
Le controle local et le retrait de consentement priment toujours : une machine en pause ou en quarantaine n'est jamais forcee."""
import json, time, traceback
from .store import J, L, dur_fr
from . import incidents, sched
from ..common.protocol import COMPAT_FOR
from ..common import slots as SL

STALE_S = 60                    # telemetrie plus vieille que 60 s : machine « perimee », jamais comptee comme capacite libre
COOLDOWN_S = 900                # une meme decision (genre, sujet) n'est enregistree qu'une fois par 15 min : pas de tempete
STUCK_S = 600                   # une tache prete sans machine eligible depuis 10 min est signalee
BACKLOG_PUBLISH_N = 50; BACKLOG_PUBLISH_AGE_S = 3600
AUTO_BUDGET_PER_H = 6; DEFAULT_MODE = "auto"            # autonome par defaut ; `dry` reste disponible (proposer sans appliquer), `off` aussi
PIN_TIMEOUT_S = 1800                                     # machine epinglee perdue depuis 30 min : epinglage leve (reglable par tache et ici)
ACTIONS_AUTO = ("retarget_version", "retry_transient", "diag_chain", "diag_repair", "release_pin", "steal_pin", "release_group", "campaign_topup", "lift_exclusion")
LIFT_EXCLUSION_S = 1800                                  # exclusion pour panne de la machine (classe env) : nouvel essai apres 30 min, borne par max_attempts
SCHED_ACTIONS = ("release_pin", "steal_pin", "release_group")
ALERT_KINDS = ("placement_unsatisfiable", "group_stranded", "idle_compatible", "pinned_elsewhere")      # alertes : decision + evenement d'attention (Interventions)


def get_config(s):
    c = s.kv_get("pilot.config", {}) or {}
    return {"mode": c.get("mode", DEFAULT_MODE), "paused": bool(c.get("paused", False)), "budget_per_h": int(c.get("budget_per_h", AUTO_BUDGET_PER_H)),
            "pin_timeout_s": int(c.get("pin_timeout_s", PIN_TIMEOUT_S))}


def set_config(s, mode=None, paused=None, budget_per_h=None, actor="admin", pin_timeout_s=None):
    c = get_config(s)
    if mode is not None:
        if mode not in ("off", "dry", "auto"): raise ValueError("mode inconnu (off | dry | auto)")
        c["mode"] = mode
    if paused is not None: c["paused"] = bool(paused)
    if budget_per_h is not None: c["budget_per_h"] = max(0, min(60, int(budget_per_h)))
    if pin_timeout_s is not None: c["pin_timeout_s"] = max(60, min(7 * 86400, int(pin_timeout_s)))
    s.kv_set("pilot.config", c)
    with s.tx() as db: s.event(db, "pilot_config", "warning" if c["mode"] == "auto" else "info", actor=actor, **c)
    return c


def _compat(manifest):
    m = L(manifest, {}) if manifest else {}; c = m.get("compat") if isinstance(m, dict) else None
    return {k: v for k, v in c.items() if isinstance(k, str) and not k.startswith("_")} if isinstance(c, dict) else {}


def retarget_proof(s, from_vid, need=""):
    """CTRL-08 : version APPROUVEE (la plus recente) dont les cles de compatibilite sont EGALES a celles de la version revoquee, preuve tiree des manifestes.
    Cles comparees : celles de `COMPAT_FOR[need]` si la tache en declare, sinon toutes celles du manifeste revoque ; toutes doivent etre presentes des deux cotes.
    Retourne {"to": id, "keys": {cle: valeur}} ou None (pas de preuve -> aucune action automatique)."""
    old = s.q1("SELECT manifest FROM versions WHERE id=?", (from_vid,))
    if not old: return None
    oc = _compat(old["manifest"]); keys = COMPAT_FOR.get(need) or sorted(oc)
    if not keys or any(oc.get(k) is None for k in keys): return None
    for v in s.q("SELECT id, manifest FROM versions WHERE status='approved' AND id<>? ORDER BY created DESC", (from_vid,)):
        nc = _compat(v["manifest"])
        if all(nc.get(k) is not None and nc.get(k) == oc[k] for k in keys): return {"to": v["id"], "keys": {k: oc[k] for k in keys}}
    return None


def worker_state(w, running, now):
    """offline | stale | paused | quarantined | stopping | busy | free | incompatible. Une telemetrie perimee n'est JAMAIS « libre »."""
    if w["command"] in ("stop", "restart"): return "stopping", "arrêt ou redémarrage demandé"
    if not w["online"]: return "offline", "pas de nouvelles depuis " + (dur_fr(now - (w['last_seen'] or now)) if w["last_seen"] else "toujours")
    if (w["last_seen"] or 0) < now - STALE_S: return "stale", f"télémétrie périmée ({dur_fr(now - w['last_seen'])}) : capacité libre inconnue"
    if (w["quarantine_until"] or 0) > now: return "quarantined", f"disjoncteur : encore {dur_fr(w['quarantine_until'] - now)}"
    if w["paused"]: return "paused", "pause locale ou distante (respectée)"
    act = running.get(w["id"]); act = [] if not act else ([act] if isinstance(act, str) else list(act)); n = machine_slots(w)
    if act and len(act) >= n: return "busy", f"tache {act[0]}" if n <= 1 else f"{len(act)}/{n} emplacements occupés ({', '.join(act[:3])})"
    if act: return "partial", f"{len(act)}/{n} emplacements occupés, {SL.free_slots(n, len(act))} {'libre' if SL.free_slots(n, len(act)) == 1 else 'libres'} : " + (w["idle_reason"] or "capacité restante disponible")   # jamais « occupee » tant qu'un emplacement est libre
    return "free", w["idle_reason"] or "libre"


def machine_slots(w):
    return SL.worker_slots(L(w["hw"], {}) or {}, L(w["limits"], {}) or {}, w["agent"])


def inspect(s, now=None):
    now = now or time.time()
    running = {}
    for r in s.q("SELECT id, lease_worker FROM tasks WHERE status IN ('leased','running','suspending')"): running.setdefault(r["lease_worker"], []).append(r["id"])
    ws = []
    for w in s.q("SELECT * FROM workers WHERE revoked=0"):
        st, why = worker_state(w, running, now); live = L(w["live"], {}) or {}; n_slots = machine_slots(w); limits = L(w["limits"], {}) or {}
        ws.append({"id": w["id"], "name": w["name"], "state": st, "why": why, "task": (running.get(w["id"]) or [None])[0], "tasks": running.get(w["id"]) or [], "slots": n_slots,
                   "free_slots": SL.free_slots(n_slots, len(running.get(w["id"]) or [])) if st in ("busy", "partial", "free") else 0, "last_seen_s": int(now - w["last_seen"]) if w["last_seen"] else None,
                   "cpu": live.get("cpu_pct"), "ram_free_gb": live.get("ram_free_gb"), "gpu": bool((L(w["hw"], {}) or {}).get("gpus")), "limits": limits, "trips": w["trips"]})
    counts = {r["status"]: r["n"] for r in s.q("SELECT status, COUNT(*) n FROM tasks GROUP BY status")}
    ready = s.q("SELECT id,name,kind,experiment_id,waiting_since,updated,not_before,error_class,version,est_cost,unit,req FROM tasks WHERE status='ready'")
    stuck = [{"id": t["id"], "name": t["name"], "since_s": int(now - (t["updated"] or now)), "backoff_s": max(0, int((t["not_before"] or 0) - now)), "error_class": t["error_class"]}
             for t in ready if now - (t["updated"] or now) > STUCK_S and (t["not_before"] or 0) <= now]
    done1h = s.q("SELECT kind, COUNT(*) n FROM tasks WHERE status='succeeded' AND finished>? GROUP BY kind", (now - 3600,))
    pub = {r["status"]: r["n"] for r in s.q("SELECT status, COUNT(*) n FROM publish GROUP BY status")}
    oldest = s.q1("SELECT MIN(created) c FROM publish WHERE status='pending'")
    priv = {r["state"]: r["n"] for r in s.q("SELECT state, COUNT(*) n FROM private_refs GROUP BY state")}
    return {"t": now, "workers": ws, "tasks": counts, "ready": len(ready), "stuck": stuck, "throughput_1h": {r["kind"]: r["n"] for r in done1h},
            "publish": {**pub, "oldest_pending_s": int(now - oldest["c"]) if oldest and oldest["c"] else 0}, "private": priv, "eta": eta(s, ws, now)}


def eta(s, ws, now):
    """Estimation du reste a calculer AVEC son incertitude, uniquement sur des debits MESURES (perf des machines). Sans mesure : inconnue, pas inventee."""
    rows = s.q("SELECT kind, unit, est_cost FROM tasks WHERE status IN ('ready','waiting','leased','running')")
    by = {}
    for r in rows: by.setdefault((r["kind"], r["unit"]), 0.0); by[(r["kind"], r["unit"])] += float(r["est_cost"] or 0)
    perf = {}
    for w in s.q("SELECT id, perf FROM workers WHERE revoked=0 AND online=1"):
        for k, v in (L(w["perf"], {}) or {}).items(): perf.setdefault(k, []).append(float(v))
    out = []; total_lo = total_hi = 0.0; known = True
    sl = [w for w in ws if w["state"] in ("free", "partial", "busy")]
    for (kind, unit), cost in by.items():
        rates = perf.get(f"{kind}:{unit}") or []
        if not rates or cost <= 0: out.append({"kind": kind, "unit": unit, "remaining": cost, "eta_s": None, "basis": "inconnu : aucune mesure de débit"}); known = known and cost <= 0; continue
        lo, hi = cost / sum(rates), cost / max(1e-9, min(rates)); total_lo += lo; total_hi += hi
        out.append({"kind": kind, "unit": unit, "remaining": cost, "eta_s": round((lo + hi) / 2), "range_s": [round(lo), round(hi)], "basis": f"{len(rates)} {'machine mesurée' if len(rates) == 1 else 'machines mesurées'}"})
    return {"items": out, "total_range_s": [round(total_lo), round(total_hi)] if known and out else None,
            "slots": {"total": sum(w["slots"] for w in sl), "free": sum(w["free_slots"] for w in sl), "multi_slot_machines": sum(1 for w in sl if w["slots"] > 1)},
            "note": "fourchette = toutes les machines mesurées en parallèle (borne basse) / la plus lente seule (borne haute) ; le débit mesuré est celui d'UNE tâche : les emplacements supplémentaires ne sont PAS comptés comme gain de débit tant qu'il n'est pas mesuré"}


def _planner(s, app):
    if app is not None: return app.planner
    from .planner import Planner                              # appel sans application (outils, tests) : planificateur lecture seule sur la meme base
    if getattr(s, "_pilot_planner", None) is None: s._pilot_planner = Planner(s)
    return s._pilot_planner


def observe(s, snap=None, now=None, app=None, cfg=None):
    """Propositions deterministes (genre, sujet, raison, detail, action_possible). Pure : ne modifie rien."""
    now = now or time.time(); snap = snap or inspect(s, now); out = []; cfg = cfg or get_config(s)
    free = [w for w in snap["workers"] if w["state"] in ("free", "partial")]
    for w in free:
        if snap["ready"] and w["why"] not in ("libre", ""):         # une machine qui vient de s'annoncer n'est pas « en echec » : on attend sa raison d'inactivite reelle
            out.append({"kind": "idle_with_backlog", "subject": w["id"], "reason": f"{w['name']} {'est libre' if w['state'] == 'free' else 'a ' + str(w['free_slots']) + (' emplacement libre' if w['free_slots'] == 1 else ' emplacements libres')} alors que {snap['ready']} {'tâche est prête' if snap['ready'] == 1 else 'tâches sont prêtes'} : {w['why']}", "detail": {"idle_reason": w["why"]}, "action": None})
    for w in snap["workers"]:
        if w["state"] == "stale": out.append({"kind": "stale_telemetry", "subject": w["id"], "reason": f"{w['name']} : {w['why']}", "detail": {}, "action": None})
        if w["state"] == "quarantined": out.append({"kind": "quarantine", "subject": w["id"], "reason": f"{w['name']} en quarantaine : {w['why']}", "detail": {"trips": w["trips"]}, "action": None})
    for t in snap["stuck"]:                                    # « prête sans machine » : SEULEMENT si aucune machine en ligne ne respecte ses contraintes (sinon : file normale, machines occupées)
        row = s.q1("SELECT * FROM tasks WHERE id=?", (t["id"],))
        ok = _planner(s, app).eligible_machines(row, now)[0] if row else []
        if not ok: out.append({"kind": "stuck_ready", "subject": t["id"], "reason": f"{t['name']} prête depuis {dur_fr(t['since_s'])} sans machine éligible", "detail": t, "action": None})
    if app is not None:
        try: out += sched.observe(app, snap, cfg, now)
        except Exception: traceback.print_exc()
        try:
            from . import ext_continuous
            out += ext_continuous.observe(app, snap, cfg, now)
        except Exception: traceback.print_exc()
    # versions revoquees referencees par des taches non terminees -> re-pointage vers une version approuvee de compatibilite EGALE prouvee (jamais pendant une execution)
    for t in s.q("SELECT t.id, t.name, t.version, t.status, t.compat_need FROM tasks t JOIN versions v ON v.id=t.version WHERE v.status='revoked' AND t.status IN ('ready','waiting','suspended','blocked')"):
        pr = retarget_proof(s, t["version"], t["compat_need"] or "")
        if pr: out.append({"kind": "retarget_version", "subject": t["id"], "reason": f"{t['name']} cible la version révoquée {t['version']} : {pr['to']} a des clés de compatibilité égales (preuve : manifestes)",
                           "detail": {"from": t["version"], "to": pr["to"], "proof": pr["keys"]}, "action": {"type": "retarget_version", "task": t["id"], "value": pr["to"], "from": t["version"], "proof": pr["keys"]}})
        else: out.append({"kind": "retarget_version", "subject": t["id"], "reason": f"{t['name']} cible la version révoquée {t['version']} : aucune version approuvée de compatibilité égale prouvée (décision humaine)",
                          "detail": {"from": t["version"], "to": None}, "action": None})
    alive = {w["id"]: w["name"] for w in snap["workers"] if w["state"] in ("free", "partial", "busy")}
    for t in s.q("SELECT id, name, excluded, attempts, max_attempts, updated FROM tasks WHERE status IN ('ready','waiting') AND error_class='env' AND excluded<>'[]' AND attempts<max_attempts AND updated<?", (now - LIFT_EXCLUSION_S,)):
        back = [w for w in L(t["excluded"], []) if w in alive]
        if back: out.append({"kind": "lift_exclusion", "subject": t["id"], "reason": f"{t['name']} : nouvel essai permis sur {', '.join(alive[w] for w in back)} (exclusion pour panne d'environnement depuis {dur_fr(now - t['updated'])}, essai {t['attempts'] + 1}/{t['max_attempts']})",
                             "detail": {"excluded": L(t["excluded"], []), "attempts": t["attempts"]}, "action": {"type": "lift_exclusion", "task": t["id"]}})
    for t in s.q("SELECT id, name, error_class, attempts, reason FROM tasks WHERE status='failed' AND error_class IN ('network','timeout')"):
        done = s.q1("SELECT 1 FROM decisions WHERE kind='retry_transient' AND subject=? AND applied=1", (t["id"],))
        if not done: out.append({"kind": "retry_transient", "subject": t["id"], "reason": f"{t['name']} a échoué pour cause {t['error_class']} (transitoire)", "detail": {"attempts": t["attempts"]},
                                 "action": {"type": "retry_transient", "task": t["id"]}})
    for t in s.q("SELECT id, name, error_class, reason FROM tasks WHERE status='failed' AND attention=1 AND error_class NOT IN ('network','timeout','')"):
        pol = incidents.POLICY.get(t["error_class"], {})
        out.append({"kind": "human_needed" if pol.get("human") else "failed", "subject": t["id"], "reason": f"{t['name']} : {t['error_class']} : {pol.get('note', '')}", "detail": {"reason": t["reason"][:200]}, "action": None})
    try:                                                       # CTRL-07 : chaines de diagnostic/reparation sur incidents de classe machine (lecture seule ici)
        from . import ext_diag
        out += ext_diag.observe_chains(s, now)
    except Exception: traceback.print_exc()
    p = snap["publish"]
    if p.get("pending", 0) >= BACKLOG_PUBLISH_N or p.get("oldest_pending_s", 0) >= BACKLOG_PUBLISH_AGE_S:
        out.append({"kind": "publish_backlog", "subject": "publish", "reason": f"{p.get('pending', 0)} {'publication en attente' if p.get('pending', 0) == 1 else 'publications en attente'} (la plus ancienne : {dur_fr(p.get('oldest_pending_s', 0))})", "detail": p, "action": None})
    for k in ("quarantined", "conflict", "unverified", "failed"):
        if p.get(k): out.append({"kind": "publish_" + k, "subject": "publish", "reason": f"{p[k]} {'publication' if p[k] == 1 else 'publications'} en {k} : vérification humaine requise", "detail": {}, "action": None})
    if snap["private"].get("error"): out.append({"kind": "private_store_errors", "subject": "private", "reason": f"{snap['private']['error']} {'artefact non confirmé' if snap['private']['error'] == 1 else 'artefacts non confirmés'} dans le stockage privé", "detail": snap["private"], "action": None})
    return out


def _record(s, kind, mode, subject, reason, detail, applied=False, before=None, after=None, actor="superviseur"):
    with s.tx() as db:
        db.execute("INSERT INTO decisions(t,kind,mode,actor,subject,reason,detail,applied,before,after) VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (time.time(), kind, mode, actor, subject, reason, J(detail, ensure_ascii=False), 1 if applied else 0, J(before), J(after)))
        return db.execute("SELECT last_insert_rowid() i").fetchone()["i"]


def tick(app, now=None):
    """Un passage : observe -> journalise (anti-tempete) -> applique en mode auto (liste fermee, budget). Retourne le resume."""
    s, planner = app.store, app.planner; now = now or time.time(); cfg = get_config(s)
    if cfg["mode"] == "off": return {"mode": "off", "observations": 0}
    snap = inspect(s, now); obs = observe(s, snap, now, app=app, cfg=cfg); recorded = applied = 0
    budget = cfg["budget_per_h"] - s.q1("SELECT COUNT(*) n FROM decisions WHERE applied=1 AND mode='auto' AND kind<>'campaign_topup' AND t>?", (now - 3600,))["n"]
    for o in obs:
        recent = s.q1("SELECT applied, detail FROM decisions WHERE kind=? AND subject=? AND t>? ORDER BY id DESC LIMIT 1", (o["kind"], o["subject"], now - COOLDOWN_S))
        failed_before = bool(recent and not recent["applied"] and '"auto_error"' in (recent["detail"] or ""))        # une action qui a ECHOUE attend la fin du delai (pas de tempete de decisions)
        act = o["action"]; unmetered = bool(act) and act["type"] == "campaign_topup"       # les campagnes ont leur propre borne (plafond, max_per_tick), pas le budget horaire
        can = bool(act) and cfg["mode"] == "auto" and not cfg["paused"] and act["type"] in ACTIONS_AUTO and (budget > 0 or unmetered)
        if recent and (failed_before or not (can and (unmetered or not recent["applied"]))): continue      # anti-tempete ; sauf action maintenant possible alors que la derniere decision (pause, budget, dry) n'a rien applique
        before = after = None; did = False
        if can:
            try:
                if act["type"] == "retarget_version":
                    t = s.q1("SELECT version FROM tasks WHERE id=?", (act["task"],)); before = {"version": t["version"]}
                    if t["version"] != act.get("from", t["version"]): raise ValueError("la version de la tâche a changé depuis l'observation")
                    planner.control_task(act["task"], "version", act["value"], why=f"superviseur : version révoquée {t['version']} -> {act['value']} (clés de compatibilité égales : {', '.join(sorted(act.get('proof', {})))})")
                    after = {"version": act["value"], "proof": act.get("proof")}; did = True
                elif act["type"] in ("diag_chain", "diag_repair"):
                    from . import ext_diag
                    v = ext_diag.chain_start(app, act["seq"], actor="superviseur") if act["type"] == "diag_chain" else ext_diag.chain_repair(app, act["seq"], actor="superviseur")
                    after = {"seq": act["seq"], "state": v["state"], "requests": [r["cid"] for r in v["requests"]]}; did = True
                elif act["type"] == "retry_transient":
                    planner.control_task(act["task"], "resume", why="superviseur : relance unique après panne transitoire"); did = True; before = {"status": "failed"}; after = {"status": "waiting"}
                elif act["type"] == "lift_exclusion":
                    planner.control_task(act["task"], "unexclude", why="superviseur : nouvel essai après panne d'environnement"); did = True; before = {"excluded": o["detail"]["excluded"]}; after = {"excluded": []}
                elif act["type"] in SCHED_ACTIONS:
                    before, after = sched.apply(app, act, now); did = True
                elif act["type"] == "campaign_topup":
                    from . import ext_continuous
                    before, after = ext_continuous.apply(app, act, now); did = True
            except Exception as e: o["detail"] = {**o["detail"], "auto_error": str(e)[:200]}
            if did: budget -= 0 if unmetered else 1; applied += 1
        mode = "auto" if did else cfg["mode"]
        _record(s, o["kind"], mode, o["subject"], o["reason"] + ("" if did or not act else (" [dry-run : non appliqué]" if cfg["mode"] != "auto" else f" [auto : échec — {o['detail']['auto_error']}]" if o["detail"].get("auto_error") else " [auto en pause/budget épuisé]")), o["detail"], did, before, after)
        if o["kind"] in ALERT_KINDS and not o["detail"].get("benign"):      # alerte levee (sauf cause locale normale, ex. garde memoire du PC : visible dans les decisions, sans intervention) : visible dans Interventions (une fois par delai anti-tempete)
            with s.tx() as db: s.event(db, o["kind"], "warning", attention=True, subject=o["subject"], message=o["reason"][:400])
        recorded += 1
    return {"mode": cfg["mode"], "paused": cfg["paused"], "observations": len(obs), "recorded": recorded, "applied": applied}


def undo(app, decision_id, actor="admin"):
    s = app.store; d = s.q1("SELECT * FROM decisions WHERE id=?", (decision_id,))
    if not d: raise ValueError("décision inconnue")
    if not d["applied"] or d["undone"]: raise ValueError("décision non appliquée ou déjà annulée")
    before = L(d["before"], None)
    if d["kind"] == "retarget_version" and before:
        t = s.q1("SELECT status FROM tasks WHERE id=?", (d["subject"],))
        if t and t["status"] in ("leased", "running", "suspending"): raise ValueError("tâche déjà en exécution : impossible de restaurer l'ancienne version")
        app.planner.control_task(d["subject"], "version", before["version"], why=f"annulation de la décision #{decision_id}")
    elif d["kind"] in ("diag_chain", "diag_repair"):
        from . import ext_diag
        ext_diag.cancel(app, (L(d["after"], {}) or {}).get("seq"), "repair" if d["kind"] == "diag_repair" else "all", actor=actor)
    elif d["kind"] in SCHED_ACTIONS: sched.undo(app, d, before)
    elif d["kind"] == "campaign_topup":
        from . import ext_continuous
        ext_continuous.undo(app, d, before)
    elif d["kind"] == "retry_transient":
        raise ValueError("une relance déjà effectuée ne s'annule pas : annulez la tâche depuis l'interface")
    else: raise ValueError("cette décision n'est pas annulable")
    with s.tx() as db:
        db.execute("UPDATE decisions SET undone=1 WHERE id=?", (decision_id,)); s.event(db, "pilot_undo", "warning", actor=actor, decision=decision_id, kind=d["kind"])
    return {"ok": True}


def incident_list(s, limit=50, now=None):
    """Incidents (CTRL-10) : chaque echec avec son diagnostic, et l'etat « repare verifie » SEULEMENT si une tache de meme genre a REUSSI ensuite sur la meme machine."""
    now = now or time.time(); out = []
    for e in s.q("SELECT seq,t,task_id,worker_id,experiment_id,data FROM events WHERE type='task_failed' ORDER BY seq DESC LIMIT ?", (limit,)):
        d = L(e["data"], {}) or {}; t = s.q1("SELECT kind,status FROM tasks WHERE id=?", (e["task_id"],))
        kind = t["kind"] if t else None
        fixed = bool(kind and e["worker_id"] and s.q1("SELECT 1 FROM tasks WHERE kind=? AND lease_worker IS NOT NULL AND status='succeeded' AND finished>? AND id IN "
                                                       "(SELECT task_id FROM events WHERE type='task_succeeded' AND worker_id=? AND t>?)", (kind, e["t"], e["worker_id"], e["t"])))
        out.append({"seq": e["seq"], "t": e["t"], "task": e["task_id"], "worker": e["worker_id"], "class": d.get("error_class"), "scope": d.get("scope"), "attempt": d.get("attempt"),
                    "retry": d.get("retry"), "retry_in_s": d.get("retry_in_s"), "human_needed": d.get("human_needed"), "advice": d.get("advice"), "error": (d.get("error") or "")[-400:],
                    "task_status": t["status"] if t else None, "state": "repare verifie" if fixed else ("echec definitif" if t and t["status"] == "failed" else "en cours de reprise" if d.get("retry") else "ouvert")})
    n = len(out); ok = sum(1 for i in out if i["state"] == "repare verifie")
    return {"incidents": out, "stats": {"total": n, "repares_verifies": ok, "echecs_definitifs": sum(1 for i in out if i["state"] == "echec definitif"),
                                        "note": "« réparé vérifié » = une tâche de même genre a réussi ensuite sur la même machine ; jamais déduit d'un simple redémarrage"}}


def snapshot(app, now=None):
    s = app.store; snap = inspect(s, now)
    return {"config": get_config(s), "state": snap, "proposals": observe(s, snap, now, app=app),
            "decisions": s.q("SELECT id,t,kind,mode,actor,subject,reason,applied,undone,before,after FROM decisions ORDER BY id DESC LIMIT 100")}
