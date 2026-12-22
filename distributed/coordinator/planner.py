"""Ordonnancement scientifique : graphe dynamique des taches, attribution, baux, idempotence, regles pilotees par les resultats.

Principes (voir distributed/README.md §4) :
- Une tache n'est PRETE que si ses dependances dures sont reussies ET son initialisation preferee (`init_from`) est resolue. Si le modele B dont PPO X
  doit partir est encore en cours, X ATTEND (statut `waiting`) : on ne le lance jamais depuis une ancienne version, sauf repli explicite (`fallback`
  + `max_wait_s`) declare par Claude. Pendant ce temps les autres machines recoivent les taches independantes pretes.
- Une dependance invalidee (echec/annulation) BLOQUE les taches dependantes (`blocked`) avec la raison, et cree un evenement « intervention requise ».
- Attribution = score explicite et journalise (decision + alternatives + raisons) : priorite x valeur scientifique / duree estimee SUR CETTE machine,
  corrige par l'adequation materielle (GPU reserve aux taches GPU), le risque d'obsolescence, les echecs precedents et l'anciennete.
- Baux temporaires + heartbeats : un worker qui disparait perd son bail a expiration ; la tache repart du DERNIER checkpoint remonte.
- Resultats idempotents (`result_id` choisi par le worker) ; un resultat tardif est accepte s'il arrive avant toute autre fin, sinon ignore (doublon)."""
import hashlib, json, time, secrets, math
from ..common.protocol import TERMINAL, COMPAT_FOR, fingerprint, check_task_env, PROFILE_KEYS
from .store import J, L, dur_fr
from .manual import placement

ENGINE_FREE_SCRIPTS = {"distributed/worker/self_update.py"}
from . import incidents, privacy
from . import constraints as C
from ..common import slots as SL
from ..common import device_mode as DM

LEASE_S = 120            # duree d'un bail ; prolongee a chaque heartbeat (toutes les ~15 s)
OFFLINE_S = 90           # sans nouvelles depuis 90 s -> machine hors ligne
DEFAULT_RATE = {"seconds": 1.0, "decisions": 4.0, "games": 0.004, "updates": 0.05}   # unites/s PAR COEUR quand rien n'est mesure (ESTIME, sert au classement)
WATCH_DEFAULT = {"patience": 30, "min_delta": 0.01, "mode": "max", "on_stagnation": "attention", "regression_drop": 0.15}


AFFINITY_S = 600            # apres une coupure (machine redemarree / bail expire), la tache reste reservee 10 min a sa machine : reprise sur place au retour
FREE_RESTARTS = 3           # redemarrages de machine non comptes comme tentatives (coupure de courant, veille) avant de compter


def _mode(t):
    """device_mode d'une ligne de tache (ou d'un brouillon) ; None = historique."""
    try: return (t["device_mode"] if not isinstance(t, dict) else t.get("device_mode")) or None
    except (KeyError, IndexError): return None


def _device_str(v):
    """Peripherique rapporte par le worker (non fiable) : chaine courte et imprimable seulement."""
    return "".join(c for c in str(v)[:80] if c.isprintable())


def _aff_key(task_id): return f"affinity.{task_id}"


def _kv_put(db, k, v): db.execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, J(v)))


def _kv_read(db, k, default=None):
    r = db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone(); return L(r[0], default) if r else default


def _reserved_for_other(db, task_id, worker_id, now):
    a = _kv_read(db, _aff_key(task_id))
    return bool(a and a.get("worker") and a["worker"] != worker_id and a.get("until", 0) > now)


class Planner:
    def __init__(self, store):
        self.s = store

    # =====================================================================  soumission
    def submit(self, spec, *, check_placement=False):
        """spec = {experiment:{id,title,hypothesis,priority,rules}, tasks:[{id?,name,kind,params,req,version,compat_need,priority,value,est_cost,unit,
        deps:[id],init_from:{task,fallback,max_wait_s},inputs:[{sha,path}],watch,obsolete_if:[id],max_attempts,held}]}
        Deduplication : une tache identique (meme type, parametres, version, entrees, init) deja connue n'est pas recreee (calcul redondant evite)."""
        ex = spec.get("experiment") or {}; eid = ex.get("id") or ("exp_" + secrets.token_hex(4)); out = {"experiment": eid, "created": [], "duplicates": []}
        with self.s.tx() as db:
            if not db.execute("SELECT 1 FROM experiments WHERE id=?", (eid,)).fetchone():
                db.execute("INSERT INTO experiments(id,title,hypothesis,created,priority,rules,meta) VALUES(?,?,?,?,?,?,?)",
                           (eid, ex.get("title", eid), ex.get("hypothesis", ""), time.time(), float(ex.get("priority", 0)), J(ex.get("rules", [])), J(ex.get("meta", {}))))
                self.s.event(db, "experiment_created", experiment=eid, title=ex.get("title", eid), hypothesis=ex.get("hypothesis", ""))
            elif ex.get("rules") is not None:
                db.execute("UPDATE experiments SET rules=? WHERE id=?", (J(ex["rules"]), eid))
            for t in spec.get("tasks", []):
                if t.get("kind") not in ("synthetic", "selftest", "ppo_train", "eval", "paired_eval", "script"): raise ValueError(f"type de tâche inconnu : {t.get('kind')}")
                t = {**t, "env": check_task_env(t.get("env"))}
                mode = DM.check_task(t) or DM.default_for(t)               # device_mode : valeur inconnue ou contradictoire -> ValueError (HTTP 400) ; eval script -> cpu
                policy = self._placement(db, t.get("placement"))
                pw = sorted(str(x) for x in ((t.get("placement") or {}).get("workers") or [])) if isinstance(t.get("placement"), dict) else []
                fp = fingerprint({k: t.get(k) for k in ("kind", "params", "version", "inputs", "init_from", "deps", "replica", "env")} | {"exp": eid if t.get("unique_per_experiment", True) else ""}
                                 | ({"workers": pw} if pw else {}) | ({"device_mode": mode} if mode else {}) | ({"constraints": C.fingerprint_part(policy)} if C.fingerprint_part(policy) else {}))      # meme tache pour deux PC differents : deux taches ; sans device_mode : empreinte historique
                dup = db.execute("SELECT id FROM tasks WHERE (fingerprint=? AND status NOT IN ('failed','cancelled')) OR id=?", (fp, t.get("id") or "")).fetchone()   # renvoyer une tache echouee la relance
                if dup: out["duplicates"].append(dup["id"]); continue
                tid = t.get("id") or ("t_" + secrets.token_hex(5)); deps = list(t.get("deps", []))
                for k in ("agent", "agent_a", "agent_b"):        # agent produit par une autre tache -> dependance dure ajoutee automatiquement
                    src = (t.get("params") or {}).get(k)
                    if isinstance(src, dict) and src.get("from_task") and src["from_task"] not in deps: deps.append(src["from_task"])
                t = {**t, "deps": deps}
                if check_placement and policy["workers"]:
                    candidates = self.placement_options(draft={**t, "placement": policy})
                    machines = [w for w in candidates["workers"] if w["id"] in policy["workers"]]
                    if machines and all(not w["eligible"] for w in machines):
                        raise ValueError("Aucun PC sélectionné n’est compatible : " +
                                         "; ".join(f"{w['name']} · {w['reason']}" for w in machines))
                db.execute("""INSERT INTO tasks(id,experiment_id,name,kind,params,req,version,compat_need,priority,value,est_cost,unit,deps,init_from,inputs,watch,obsolete_if,
                              status,max_attempts,fingerprint,created,updated,waiting_since,env) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                           (tid, eid, t.get("name", tid), t["kind"], J(t.get("params", {})), J(t.get("req", {})), t.get("version", "latest"), t.get("compat_need", ""),
                            float(t.get("priority", 0)), float(t.get("value", 1)), float(t.get("est_cost", 60)), t.get("unit", "seconds"), J(t.get("deps", [])),
                            J(t.get("init_from")), J(t.get("inputs", [])), J(t.get("watch")), J(t.get("obsolete_if", [])), "held" if t.get("held") else "waiting",
                            int(t.get("max_attempts", 3)), fp, time.time(), time.time(), time.time(), J(t["env"])))
                db.execute("UPDATE tasks SET placement=?, description=?, device_mode=? WHERE id=?", (J(policy), t.get("description") or "", mode or "", tid))
                self.s.event(db, "task_created", task=tid, experiment=eid, kind=t["kind"], name=t.get("name", tid), held=bool(t.get("held")))
                out["created"].append(tid)
            self._refresh(db)
        return out

    # =====================================================================  graphe des dependances
    def _refresh(self, db):
        """Recalcule waiting/ready/blocked pour toutes les taches non demarrees. Appele apres CHAQUE changement d'etat (cout negligeable a cette echelle)."""
        tasks = {r["id"]: dict(r) for r in db.execute("SELECT id,status,checkpoint_sha,result,env FROM tasks")}
        for t in db.execute("SELECT * FROM tasks WHERE status IN ('waiting','ready','blocked')").fetchall():
            t = dict(t); state, reason, resolved = "ready", "", L(t["resolved"], {})
            for d in L(t["deps"], []):
                did = d if isinstance(d, str) else d.get("task"); dt = tasks.get(did)
                if dt is None: state, reason = "blocked", f"dépendance inconnue {did}"; break
                if dt["status"] in ("failed", "cancelled"): state, reason = "blocked", f"dependance {did} : {dt['status']}"; break
                if dt["status"] != "succeeded": state, reason = "waiting", f"attend {did} ({dt['status']})"
            init = L(t["init_from"])
            if state != "blocked" and init:
                src = tasks.get(init.get("task")) if init.get("task") else None
                if init.get("sha") and not init.get("task"): resolved["init_sha"] = init["sha"]; resolved["init_from"] = "sha"
                elif src is None: state, reason = "blocked", f"init_from inconnue {init.get('task')}"
                elif src["status"] == "succeeded" and src["checkpoint_sha"]:
                    resolved["init_sha"] = src["checkpoint_sha"]; resolved["init_from"] = init["task"]
                elif src["status"] in ("failed", "cancelled") or (src["status"] == "succeeded" and not src["checkpoint_sha"]):
                    if init.get("fallback"): resolved["init_sha"] = init["fallback"]; resolved["init_from"] = "fallback"
                    else: state, reason = "blocked", f"le modèle source {init['task']} n'est pas disponible ({src['status']}) et aucun repli n'est autorisé"
                else:
                    waited = time.time() - (t["waiting_since"] or time.time())
                    if init.get("fallback") and init.get("max_wait_s") is not None and waited > float(init["max_wait_s"]):
                        resolved["init_sha"] = init["fallback"]; resolved["init_from"] = "fallback_timeout"
                    else:
                        state = "waiting"; reason = f"attend le modèle de {init['task']} ({src['status']}) au lieu de partir d'une version antérieure"
            if state != "blocked" and init and init.get("task") in tasks:          # profil d'observation/recompense du modele source
                mine, src_env = L(t["env"], {}), L(tasks[init["task"]]["env"], {})
                diff = [k for k in PROFILE_KEYS if k in src_env and k in mine and src_env[k] != mine[k]]
                if diff: state, reason = "blocked", f"profil différent du modèle source {init['task']} : {', '.join(f'{k}={mine[k]} contre {src_env[k]}' for k in diff)}"
                else: resolved["env"] = {**{k: v for k, v in src_env.items() if k in PROFILE_KEYS}, **mine}
            if state != t["status"] or reason != t["reason"] or resolved != L(t["resolved"], {}):
                db.execute("UPDATE tasks SET status=?, reason=?, resolved=?, updated=? WHERE id=?", (state, reason, J(resolved), time.time(), t["id"]))
                if state == "blocked" and t["status"] != "blocked":
                    db.execute("UPDATE tasks SET attention=1 WHERE id=?", (t["id"],))
                    self.s.event(db, "dependency_invalidated", "warning", task=t["id"], experiment=t["experiment_id"], attention=True, reason=reason)
                elif state == "ready" and t["status"] != "ready":
                    self.s.event(db, "task_ready", task=t["id"], experiment=t["experiment_id"], init=resolved.get("init_from", ""))
                    if resolved.get("init_from", "").startswith("fallback"):
                        self.s.event(db, "init_fallback_used", "warning", task=t["id"], experiment=t["experiment_id"], attention=True, why=resolved["init_from"])

    def refresh(self):
        with self.s.tx() as db: self._refresh(db)

    # =====================================================================  versions
    def _resolve_version(self, db, t, worker):
        """Version a executer. 'latest' = la plus recente APPROUVEE compatible avec le checkpoint d'entree (cles COMPAT_FOR[compat_need]).
        Une version `canary` n'est donnee qu'aux machines canari. Retourne (version_id, raison_refus)."""
        need_keys = COMPAT_FOR.get(t["compat_need"] or "", [])
        resolved = L(t["resolved"], {}); ref_sha = t["checkpoint_sha"] or resolved.get("init_sha")
        refs = [ref_sha] if ref_sha else []
        if need_keys and t["kind"] in ("eval", "paired_eval"):
            for key in ("agent", "agent_a", "agent_b"):
                model_ref = L(t["params"], {}).get(key)
                if not isinstance(model_ref, dict):
                    continue
                sha = model_ref.get("sha")
                if not sha and model_ref.get("from_task"):
                    source = db.execute("SELECT status,checkpoint_sha FROM tasks WHERE id=?", (model_ref["from_task"],)).fetchone()
                    if source and source["status"] == "succeeded" and not source["checkpoint_sha"]:
                        return None, f"aucun checkpoint produit par {model_ref['from_task']}"
                    sha = source["checkpoint_sha"] if source and source["status"] == "succeeded" else None
                if sha:
                    refs.append(sha)
        ref_compats = []
        for sha in refs if need_keys else []:
            artifact = db.execute("SELECT compat FROM artifacts WHERE sha=?", (sha,)).fetchone()
            if not artifact:
                return None, f"checkpoint {sha[:12]} absent du coordinateur"
            if ref_compat := L(artifact["compat"], {}):
                ref_compats.append(ref_compat)
        if t["checkpoint_sha"] and resolved.get("version"):            # reprise : on reste sur la version deja utilisee si elle est toujours valide
            v = db.execute("SELECT id,status FROM versions WHERE id=?", (resolved["version"],)).fetchone()
            if v and (v["status"] == "approved" or (v["status"] == "canary" and worker["canary"])): return v["id"], ""
        allowed = ("approved", "canary") if worker["canary"] else ("approved",)
        if t["version"] and t["version"] != "latest":
            v = db.execute("SELECT id,status FROM versions WHERE id=?", (t["version"],)).fetchone()
            if not v: return None, f"version {t['version']} inconnue"
            if v["status"] == "revoked": return None, f"version {t['version']} revoquee"
            if v["status"] not in allowed and t["kind"] != "selftest": return None, f"version {t['version']} en canari (machine non canari)"
            cands = [v["id"]]
        else:
            cands = [r["id"] for r in db.execute(f"SELECT id FROM versions WHERE status IN ({','.join('?' * len(allowed))}) ORDER BY created DESC", allowed)]
            if not cands: return None, "aucune version approuvée"
        for vid in cands:
            if not ref_compats: return vid, ""
            vc = self.s.version_compat(vid); eq = vc.get("_equiv", {})
            bad = [k for ref in ref_compats for k in need_keys if ref.get(k) != vc.get(k) and ref.get(k) not in eq.get(k, [])]
            if not bad: return vid, ""
        return None, f"aucune version approuvée compatible avec le checkpoint d'entrée (clés {need_keys})"

    # =====================================================================  attribution
    def _placement(self, db, value):
        policy = placement(value)
        for wid in list(policy["workers"]) + list(policy.get("allow") or []):
            if not db.execute("SELECT 1 FROM workers WHERE id=? AND revoked=0", (wid,)).fetchone():
                raise ValueError(f"PC indisponible ou révoqué : {wid}.")
        return policy

    def _candidate(self, db, t, w, cap, exp_prio, gpu_backlog, running_ids, now, *, respect_placement=True):
        nb = (t.get("not_before") if isinstance(t, dict) else t["not_before"]) or 0          # un brouillon de tache (apercu de placement) n'a pas ce champ
        if nb > now: return None, None, f"reprise différée (backoff {dur_fr(nb - now)}, dernière erreur : {(t.get('error_class') if isinstance(t, dict) else t['error_class']) or 'inconnue'})"
        policy = L(t["placement"], {})
        if respect_placement:
            ok, reason = C.eligible(policy, w["id"], cap, self._tags(db, w["id"]))
            if not ok: return None, None, reason
            bound = self._bound(db, t, policy)
            if bound and bound.get("worker") and bound["worker"] != w["id"]:
                return None, None, f"{'paquet apparié ' + policy['group'] if policy.get('group') else 'tâche déjà commencée'} : lié à la machine {self._worker_name(db, bound['worker'])} (jamais séparé pour remplir une machine)"
        ok, reason = self._fit(t, cap, w)
        if not ok:
            return None, None, reason
        bound_version = (bound or {}).get("version") if respect_placement and policy.get("group") and policy.get("same_version", True) else None
        vid, reason = self._resolve_version(db, {**t, "version": bound_version} if bound_version else t, w)
        if not vid:
            return None, None, (f"paquet apparié : version {bound_version} du paquet indisponible sur cette machine ({reason})" if bound_version else reason)
        score, reason = self._score(db, t, w, cap, exp_prio, gpu_backlog, running_ids, now)
        return score, vid, reason

    # ---------------------------------------------------------------------  contraintes : etiquettes de machine, liens de paquet (constraints.py)
    def _tags(self, db, worker_id):
        """Etiquettes de classe posees par l'administrateur (kv `worker.tags`), en plus des classes detectees (gpu/cpu, systeme)."""
        return (_kv_read(db, "worker.tags", {}) or {}).get(worker_id, [])

    def _worker_name(self, db, worker_id):
        r = db.execute("SELECT name FROM workers WHERE id=?", (worker_id,)).fetchone()
        return (r["name"] if r else None) or worker_id

    def _bound(self, db, t, policy):
        """Lien en vigueur : paquet apparie (meme experience + meme `group`) ou tache `sticky` deja commencee. -> {"worker", "version", ...} ou None."""
        if policy.get("group"):
            b = _kv_read(db, C.group_key(t["experiment_id"], policy["group"]))
            if not b: return None
            return {**b, "worker": b.get("worker") if policy.get("same_machine", True) else None}
        if policy.get("sticky"):
            b = _kv_read(db, C.sticky_key(t["id"]))
            return b or None
        return None

    def _bind(self, db, t, w, vid, now):
        """Au premier claim d'un membre : le paquet (ou la tache sticky) est LIE a cette machine et a cette version, jusqu'a la fin ou a une liberation tracee du pilote."""
        policy = L(t["placement"], {})
        if policy.get("group"):
            k = C.group_key(t["experiment_id"], policy["group"])
            if not _kv_read(db, k):
                _kv_put(db, k, {"worker": w["id"], "version": vid, "t": now, "first_task": t["id"], "experiment": t["experiment_id"]})
                self.s.event(db, "group_bound", task=t["id"], worker=w["id"], experiment=t["experiment_id"], group=policy["group"], version=vid)
        if policy.get("sticky") and not _kv_read(db, C.sticky_key(t["id"])): _kv_put(db, C.sticky_key(t["id"]), {"worker": w["id"], "version": vid, "t": now})

    def _availability(self, w, busy, now):
        """`busy` : {worker: nombre de taches actives}. Multi-slots : une machine n'est « busy » que si tous ses emplacements sont pris."""
        if w["command"] in ("stop", "restart"):
            return "stopping"
        if not w["online"] or w["last_seen"] < now - OFFLINE_S:
            return "offline"
        if w["paused"]:
            return "paused"
        n = busy.get(w["id"], 0) if isinstance(busy, dict) else int(w["id"] in busy)
        return "busy" if n and n >= self._slots(w, self._capacity(w)) else "free"

    def placement_options(self, tid=None, draft=None, retry=False, copy=False):
        """Read-only preview. The scheduler still decides at claim time under the write lock."""
        with self.s.lock:
            db = self.s.db
            if tid:
                row = db.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
                if not row:
                    raise ValueError("Tâche introuvable.")
                t = dict(row)
            else:
                t = dict(draft, req=J(draft["req"]), params=J(draft["params"]), placement=J(draft["placement"]),
                         resolved=J({"init_sha": (draft.get("init_from") or {}).get("sha")}),
                         version="latest", checkpoint_sha="", excluded="[]", attempts=0, value=1,
                         obsolete_if="[]", created=time.time(), status="draft", experiment_id=None)
            if retry and t["status"] in ("failed", "succeeded", "cancelled"):
                t["excluded"] = "[]"
            if copy:
                t.update(checkpoint_sha="", attempts=0)
            policy = L(t["placement"], {})
            running = {r["id"]: r["lease_worker"] for r in db.execute(
                "SELECT id,lease_worker FROM tasks WHERE status IN ('leased','running','suspending')")}
            busy = {}
            for holder in running.values(): busy[holder] = busy.get(holder, 0) + 1
            priority = db.execute("SELECT priority FROM experiments WHERE id=?", (t["experiment_id"],)).fetchone()
            now = time.time()
            rows = []
            for w in db.execute("SELECT * FROM workers WHERE revoked=0"):
                cap = self._capacity(w)
                score, vid, why = self._candidate(db, t, w, cap, priority[0] if priority else 0, False, running, now,
                                                 respect_placement=False)
                state = self._availability(w, busy, now)
                rate, source = self._rate(w, t, cap)
                rows.append({"id": w["id"], "name": w["name"], "state": state, "eligible": score is not None,
                             "score": score, "reason": why, "version": vid, "cuda": cap["cuda"], "cores": cap["cores"],
                             "ram_gb": cap["ram"], "vram_gb": cap["vram"], "rate_source": source,
                             "estimated_seconds": round(t["est_cost"] / rate) if score is not None else None})
            order = {"free": 0, "busy": 1, "paused": 2, "offline": 3, "stopping": 4}
            rows.sort(key=lambda w: (not w["eligible"], order[w["state"]], -(w["score"] or 0),
                                     w["estimated_seconds"] or 0, w["id"]))
            return {"workers": rows, "placement": policy}

    def eligible_machines(self, t, now=None, ignore_pin=False):
        """Machines EN LIGNE (ni perdues, ni en pause, ni en quarantaine, sans arret demande) qui satisferaient TOUTES les contraintes de la tache (placement, paquet,
        materiel, version). `ignore_pin=True` : hypothese « epinglage leve » (les autres contraintes restent). -> (ids, {id: raison du refus}). Lecture seule."""
        now = now or time.time(); policy = L(t["placement"], {}) if isinstance(t["placement"], str) else dict(t["placement"] or {})
        if ignore_pin and policy.get("workers") and not policy.get("pin_released"): policy = C.release(policy, now, policy["workers"], "hypothèse")
        tt = {**t, "placement": J(policy)}
        with self.s.lock:
            db = self.s.db; ok, why = [], {}
            exp = db.execute("SELECT priority FROM experiments WHERE id=?", (t["experiment_id"],)).fetchone()
            for w in db.execute("SELECT * FROM workers WHERE revoked=0"):
                w = dict(w)
                if C.worker_lost(w, now): why[w["id"]] = "hors ligne"; continue
                if w["paused"]: why[w["id"]] = "en pause"; continue
                if (w["quarantine_until"] or 0) > now: why[w["id"]] = "en quarantaine"; continue
                if w["command"] in ("stop", "restart"): why[w["id"]] = "arrêt demandé"; continue
                score, _, reason = self._candidate(db, tt, w, self._capacity(w), exp[0] if exp else 0, False, set(), now)
                if score is None: why[w["id"]] = reason
                else: ok.append(w["id"])
            return ok, why

    # ---------------------------------------------------------------------  actions du pilote sur le placement (tracees par pilot.py, annulables)
    def release_pins(self, task_ids, why, now=None):
        """Leve l'epinglage nominatif de ces taches NON demarrees (les autres contraintes restent). -> {tache: ancienne politique} pour l'annulation."""
        now = now or time.time(); before = {}
        with self.s.tx() as db:
            for tid in task_ids:
                t = db.execute("SELECT placement,status,experiment_id FROM tasks WHERE id=?", (tid,)).fetchone()
                if not t or t["status"] not in ("ready", "waiting", "held", "suspended", "blocked"): continue
                pol = L(t["placement"], {})
                if not C.pins(pol): continue
                before[tid] = pol
                db.execute("UPDATE tasks SET placement=?, updated=? WHERE id=?", (J(C.release(pol, now, pol["workers"], why)), now, tid))
            if before: self.s.event(db, "pin_released", "warning", attention=False, tasks=sorted(before), why=why[:200], **{"from": sorted({w for p in before.values() for w in p["workers"]})})
            self._refresh(db)
        return before

    def restore_placements(self, before):
        """Annulation : remet l'ancienne politique des taches qui n'ont pas demarre depuis. -> liste des taches restaurees."""
        done = []
        with self.s.tx() as db:
            for tid, pol in (before or {}).items():
                t = db.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()
                if not t or t["status"] not in ("ready", "waiting", "held", "suspended", "blocked"): continue
                db.execute("UPDATE tasks SET placement=?, updated=? WHERE id=?", (J(pol), time.time(), tid)); done.append(tid)
            if done: self.s.event(db, "pin_restored", "info", tasks=sorted(done))
        return done

    def release_group(self, experiment_id, group, why):
        """Delie un paquet apparie (la machine liee est perdue et AUCUN membre n'a commence) : le prochain claim relie le paquet a une autre machine. -> ancien lien ou None."""
        with self.s.tx() as db:
            k = C.group_key(experiment_id, group); old = _kv_read(db, k)
            if not old: return None
            started = db.execute("SELECT COUNT(*) n FROM tasks WHERE experiment_id=? AND (started IS NOT NULL OR status='succeeded') AND placement LIKE ?", (experiment_id, f'%"group": "{group}"%')).fetchone()["n"]
            if started: raise ValueError("un membre du paquet a déjà commencé : le paquet ne peut pas être délié automatiquement")
            db.execute("DELETE FROM kv WHERE k=?", (k,))
            self.s.event(db, "group_released", "warning", experiment=experiment_id, group=group, why=why[:200], **{"from": old.get("worker")})
            return old

    def restore_group(self, experiment_id, group, old):
        with self.s.tx() as db:
            k = C.group_key(experiment_id, group)
            if _kv_read(db, k): return False                                                  # deja relie ailleurs : on ne touche plus
            _kv_put(db, k, old); self.s.event(db, "group_restored", "info", experiment=experiment_id, group=group); return True

    def _capacity(self, w):
        hw, lim = L(w["hw"], {}), L(w["limits"], {})
        cores = min(hw.get("cores", 1), lim.get("max_cores") or 10**6); ram = min(hw.get("ram_gb", 1), lim.get("max_ram_gb") or 10**6)
        gpus = [g for g in hw.get("gpus", []) if lim.get("use_gpu", True)]
        return {"cores": cores, "ram": ram, "gpu": bool(gpus), "vram": max([g.get("vram_gb", 0) for g in gpus] or [0]), "vrams": [g.get("vram_gb", 0) for g in gpus], "n_gpus": len(gpus), "engine": hw.get("engine", False),
                "torch": hw.get("torch", False), "cuda": hw.get("cuda", False) and bool(gpus), "disk": hw.get("disk_free_gb", 0), "kinds": lim.get("allowed_kinds"),
                "max_h": lim.get("max_task_hours"), "os": hw.get("os", "")}

    def _fit(self, t, cap, w):
        req = L(t["req"], {})
        if cap["kinds"] and t["kind"] not in cap["kinds"]: return False, f"type {t['kind']} refusé par la machine"
        if w["id"] in L(t["excluded"], []): return False, "a déjà échoué sur cette machine"
        if req.get("cores", 1) > cap["cores"]: return False, f"{req.get('cores')} cœurs requis > {cap['cores']}"
        if req.get("ram_gb", 0) > cap["ram"]: return False, f"{req.get('ram_gb')} Go RAM requis > {cap['ram']}"
        if req.get("disk_gb", 0) > cap["disk"]: return False, f"{req.get('disk_gb')} Go disque requis"
        mode = _mode(t)
        if mode:                                                                     # device_mode explicite : eligibilite selon le materiel (req.gpu ignore)
            ok, why = DM.eligible(mode, cap["cuda"])
            if not ok: return False, why
            needs_cuda = mode == "gpu"
        else: needs_cuda = req.get("gpu") is True or (t["kind"] == "ppo_train" and L(t["params"], {}).get("device") == "cuda")
        if needs_cuda and not cap["cuda"]: return False, "PyTorch CUDA requis"
        if req.get("vram_gb", 0) > cap["vram"] and needs_cuda: return False, f"{req['vram_gb']} Go VRAM requis"
        engine_free = t["kind"] == "script" and L(t["params"], {}).get("script") in ENGINE_FREE_SCRIPTS      # maintenance (mise a jour de l'agent) : sans moteur
        if t["kind"] in ("ppo_train", "eval", "paired_eval", "selftest", "script") and not cap["engine"] and not engine_free: return False, "moteur OpenFront absent sur la machine"
        if t["kind"] in ("ppo_train", "eval", "paired_eval") and not cap["torch"]: return False, "PyTorch absent sur la machine"
        need = (1, 4) if "agent_params" in L(t["params"], {}) else (1, 0)          # agent 1.4 : parametres JSON (agent_params), moteur en chemin court
        have = tuple(int(x) if x.isdigit() else 0 for x in ((w["agent"] or "1.0").split(".") + ["0", "0"])[:2])
        if have < need: return False, f"agent worker {need[0]}.{need[1]} requis (cette machine : {w['agent'] or '1.0'}) : retéléchargez le paquet worker"
        if mode and have < DM.MIN_AGENT:                                          # un agent plus ancien ignorerait device_mode (GPU non masque, pas de verification)
            return False, f"agent worker {DM.MIN_AGENT[0]}.{DM.MIN_AGENT[1]} requis pour device_mode (cette machine : {w['agent'] or '1.0'})"
        if not mode and have < DM.MIN_AGENT and self._old_windows_gpu_leak(t, w):
            return False, (f"agent worker {DM.MIN_AGENT[0]}.{DM.MIN_AGENT[1]} requis pour un calcul CPU sur ce PC Windows à GPU (cette machine : {w['agent'] or '1.0'}, "
                           "masquage du GPU sans effet) : mise à jour de l'agent proposée automatiquement")
        if req.get("min_agent"):                                                     # ex. auto-test canari : jamais sur un agent qui fausserait le verdict
            want = tuple(int(x) if x.isdigit() else 0 for x in (str(req["min_agent"]).split(".") + ["0", "0"])[:2])
            if have < want: return False, f"agent {req['min_agent']} requis (cette machine : {w['agent'] or '1.0'}) : relancer OFSI-Setup sur le PC"
        if req.get("os") and not cap["os"].lower().startswith(req["os"].lower()): return False, f"OS {req['os']} requis"
        return True, ""

    LEAK_KINDS = ("eval", "paired_eval", "ppo_train")       # taches dont le processus charge un reseau PyTorch (NeuralAgent prend CUDA s'il le voit)

    def _old_windows_gpu_leak(self, t, w):
        """Tache historique (sans device_mode) que le worker devrait executer GPU MASQUE (evaluation, ou params.device=cpu, ou GPU coupe par les
        limites), sur un PC Windows a CUDA dont l'agent (< 3.3) masque par une valeur VIDE, sans effet sous Windows : le calcul « CPU » y tournerait
        en bf16 sur le GPU. On ne retient la tache QUE si une mise a jour vers un agent >= 3.3 est effectivement proposee a cette machine
        (ext_agent.update_pending) : sans version approuvee contenant cet agent, ou essais epuises, le comportement historique est conserve
        (jamais de machine bloquee sans tache ni mise a jour)."""
        if t["kind"] not in self.LEAK_KINDS: return False
        hw, lim, p = L(w["hw"], {}), L(w["limits"], {}), L(t["params"], {})
        if not hw.get("cuda") or not str(hw.get("os", "")).lower().startswith("windows"): return False
        dev = p.get("device", "cpu" if t["kind"] in ("eval", "paired_eval") else "auto")
        if dev != "cpu" and lim.get("use_gpu", True) is not False: return False
        cache = self.__dict__.setdefault("_upd_cache", {}); now = time.time(); c = cache.get(w["id"])
        if c is None or now - c[0] > 10 or c[2] != w["agent"]:
            from . import ext_agent
            import types
            try: pending = ext_agent.update_pending(types.SimpleNamespace(store=self.s), w, DM.MIN_AGENT)
            except Exception: pending = False                                    # doute : comportement historique (jamais de blocage)
            c = cache[w["id"]] = (now, pending, w["agent"])
        return c[1]

    # ---------------------------------------------------------------------  multi-slots (opt-in, categorie 04)
    def _slots(self, w, cap):
        """Emplacements autorises pour cette machine : 1 par defaut (comportement historique) ; > 1 seulement si limits.json le demande ET si l'agent
        worker sait executer plusieurs taches (>= 1.6), plafonne par coeurs, RAM et profil (common/slots.py, meme regle que le worker)."""
        return SL.worker_slots(L(w["hw"], {}), L(w["limits"], {}), w["agent"])

    @staticmethod
    def _uses_gpu(t, cap):
        """La tache occuperait-elle le GPU de cette machine ? (necessaire : gpu=True / device cuda ; opportuniste : gpu=prefer ou PPO en device auto)."""
        if not cap["cuda"]: return None
        req, p = L(t["req"], {}), L(t["params"], {})
        if req.get("gpu") is True or p.get("device") == "cuda": return "required"
        if req.get("gpu") == "prefer" or (t["kind"] == "ppo_train" and p.get("device", "auto") != "cpu"): return "prefer"
        return None

    def _admit(self, t, cap, active):
        """Admission multi-slots : la somme des ressources DEMANDEES (coeurs, RAM) des taches actives + la nouvelle reste <= capacite ; une seule tache GPU
        par GPU (indice attribue). Retourne (ok, raison, indice_gpu|None)."""
        req = L(t["req"], {}); reqs = [L(a["req"], {}) for a in active]
        cores = sum(float(r.get("cores", 1) or 1) for r in reqs) + float(req.get("cores", 1) or 1)
        if cores > cap["cores"]: return False, f"admission : {cores:g} cœurs demandés au total > {cap['cores']} autorisés", None
        ram = sum(float(r.get("ram_gb", 0) or 0) for r in reqs) + float(req.get("ram_gb", 0) or 0)
        if ram > cap["ram"]: return False, f"admission : {ram:g} Go de RAM demandés au total > {cap['ram']} autorisés", None
        need = self._uses_gpu(t, cap)
        if not need: return True, "", None
        # une tache sans vram_gb declaree occupe le GPU en exclusivite (comportement historique) ; des taches qui DECLARENT leur VRAM peuvent partager un GPU
        # tant que la somme des VRAM demandees reste <= la VRAM detectee de CE GPU
        vram = float(req.get("vram_gb", 0) or 0); vrams = cap.get("vrams") or [0] * max(1, cap.get("n_gpus", 1)); why = "admission : GPU déjà occupé par une autre tâche (une seule tâche GPU par GPU)"
        for i in range(max(1, cap.get("n_gpus", 1))):
            occ = [a for a in active if L(a["resolved"], {}).get("gpu_index") == i]
            if not occ:
                if vram and i < len(vrams) and vram > vrams[i]: why = f"admission : {vram:g} Go de VRAM demandés > {vrams[i]:g} Go du GPU {i}"; continue
                return True, "", i
            used = sum(float(L(a["req"], {}).get("vram_gb", 0) or 0) for a in occ)
            if vram and all(float(L(a["req"], {}).get("vram_gb", 0) or 0) for a in occ):
                if used + vram <= (vrams[i] if i < len(vrams) else 0): return True, "", i
                why = f"admission : VRAM demandée {used + vram:g} Go au total > {(vrams[i] if i < len(vrams) else 0):g} Go du GPU {i}"
        if need == "required": return False, why, None
        return True, "", None                                                    # GPU seulement prefere : execution sur CPU (CUDA masque cote worker)

    def _admit_mode(self, t, cap, active):
        """Admission d'une tache a device_mode explicite (multi-emplacements). Deux pools :
        - CPU : coeurs + RAM demandes. Comptent : les taches historiques (toutes, comme `_admit`), les taches placees sur CPU, et les taches `les_deux`
          placees sur GPU (hybrides : carte + coeurs) ; une tache placee sur GPU dans un autre mode ne consomme pas de coeurs ;
        - GPU : une tache par GPU (ou partage si TOUTES declarent vram_gb, meme regle que `_admit`), RAM comptee aussi (memoire physique partagee).
        Retourne (ok, raison, indice_gpu|None, 'cpu'|'gpu'|None)."""
        mode = _mode(t); req = L(t["req"], {})
        def counts_cores(a):
            m = _mode(a)
            if not m: return True
            r = L(a["resolved"], {})
            return r.get("device") != "gpu" or DM.gpu_counts_cores(m)
        cores_used = sum(float(L(a["req"], {}).get("cores", 1) or 1) for a in active if counts_cores(a))
        ram_used = sum(float(L(a["req"], {}).get("ram_gb", 0) or 0) for a in active)
        need_c, need_r = float(req.get("cores", 1) or 1), float(req.get("ram_gb", 0) or 0)
        ram_ok = ram_used + need_r <= cap["ram"]; why_ram = f"admission : {ram_used + need_r:g} Go de RAM demandés au total > {cap['ram']} autorisés"
        cores_ok = cores_used + need_c <= cap["cores"]; why_cores = f"admission : {cores_used + need_c:g} cœurs demandés au total > {cap['cores']} autorisés"
        cpu_free = ram_ok and cores_ok
        gidx, why_gpu = None, "admission : aucun GPU CUDA utilisable sur cette machine"
        if cap["cuda"] and ram_ok and (cores_ok or not DM.gpu_counts_cores(mode)):
            vram = float(req.get("vram_gb", 0) or 0); vrams = cap.get("vrams") or [0] * max(1, cap.get("n_gpus", 1))
            why_gpu = "admission : GPU déjà occupé par une autre tâche (une seule tâche GPU par GPU)"
            for i in range(max(1, cap.get("n_gpus", 1))):
                occ = [a for a in active if L(a["resolved"], {}).get("gpu_index") == i]
                cap_i = vrams[i] if i < len(vrams) else 0
                if not occ:
                    if vram and vram > cap_i: why_gpu = f"admission : {vram:g} Go de VRAM demandés > {cap_i:g} Go du GPU {i}"; continue
                    gidx = i; break
                used = sum(float(L(a["req"], {}).get("vram_gb", 0) or 0) for a in occ)
                if vram and all(float(L(a["req"], {}).get("vram_gb", 0) or 0) for a in occ):
                    if used + vram <= cap_i: gidx = i; break
                    why_gpu = f"admission : VRAM demandée {used + vram:g} Go au total > {cap_i:g} Go du GPU {i}"
        elif cap["cuda"]: why_gpu = why_ram if not ram_ok else why_cores
        dev = DM.choose(mode, cap["cuda"], gidx is not None, cpu_free)
        if dev == "gpu": return True, "", gidx, "gpu"
        if dev == "cpu": return True, "", None, "cpu"
        why_cpu = why_ram if not ram_ok else why_cores
        return False, f"device_mode={mode} : " + (why_gpu if mode == "gpu" else why_cpu if mode == "cpu" else f"{why_cpu} ; {why_gpu}"), None, None

    def _rate(self, w, t, cap):
        perf = L(w["perf"], {}).get(f"{t['kind']}:{t['unit']}")
        if perf: return perf, "mesure"
        required = L(t["req"], {}).get("cores", 1)
        parallel = L(t["params"], {}).get("envs", required)
        if not isinstance(parallel, (int, float)):
            parallel = int(parallel) if isinstance(parallel, str) and parallel.isdecimal() else required
        cores = max(1, min(cap["cores"], max(required, parallel))) if t["unit"] != "seconds" else 1
        return DEFAULT_RATE.get(t["unit"], 1.0) * cores, "estime"

    def _score(self, db, t, w, cap, exp_prio, gpu_backlog, running_ids, now):
        rate, src = self._rate(w, t, cap); hours = max(t["est_cost"] / max(rate, 1e-9) / 3600, 1 / 120)
        if cap["max_h"] and hours > cap["max_h"]: return None, f"durée estimée {hours:.1f} h > limite {cap['max_h']} h"
        prio = exp_prio + t["priority"]; s = (2 ** (prio / 10)) * t["value"] / hours; why = [f"prio {prio:g}", f"valeur {t['value']:g}", f"~{hours:.2f} h ({'mesuré' if src == 'mesure' else 'estimé'})"]
        req = L(t["req"], {})
        mode = _mode(t)
        if mode:                                                                     # device_mode explicite : preference GPU / CPU selon le mode
            if mode in ("gpu_puis_cpu", "les_deux") and cap["cuda"]: s *= 3; why.append(f"GPU utile ({mode}) x3")
            if mode in ("cpu", "cpu_puis_gpu") and cap["cuda"] and gpu_backlog: s *= 0.1; why.append("GPU réservé aux tâches GPU en attente x0,1")
        else:
            if req.get("gpu") == "prefer" and cap["cuda"]: s *= 3; why.append("GPU utile x3")
            if not req.get("gpu") and cap["cuda"] and gpu_backlog: s *= 0.1; why.append("GPU réservé aux tâches GPU en attente x0,1")
        obs = [o for o in L(t["obsolete_if"], []) if o in running_ids]
        if obs: s *= 0.2; why.append(f"risque d'obsolescence ({','.join(obs)} en cours) x0,2")
        if t["attempts"]: s *= 0.7 ** t["attempts"]; why.append(f"{t['attempts']} {'échec' if t['attempts'] == 1 else 'échecs'} x0,7^n")
        age_h = (now - t["created"]) / 3600; s *= 1 + min(age_h, 48) / 24
        closed = [e - b for b, e in L(w["sessions"], [])[:-1]]
        if len(closed) >= 3:
            avg = sum(closed[-10:]) / len(closed[-10:]) / 3600
            if hours > 2 * avg: s *= 0.5; why.append(f"machine disponible ~{avg:.1f} h en moyenne x0,5")
        return s, ", ".join(why)

    def autostart_sync(self, worker_id, reported=None):
        """Demarrage automatique : etat rapporte par le worker, et etat VOULU depuis l'interface (durable : reapplique tant que l'ecart existe, meme si le PC etait hors ligne).
        Retourne l'etat voulu a appliquer ('on'/'off') ou ''. Un echec ou une plateforme non prise en charge annule la demande (pas de boucle) et leve une alerte."""
        with self.s.tx() as db:
            w = db.execute("SELECT autostart, autostart_want, name FROM workers WHERE id=?", (worker_id,)).fetchone()
            if not w: return ""
            want = w["autostart_want"]
            if isinstance(reported, dict) and reported.get("mode"):
                reported = {"mode": str(reported["mode"])[:12], "detail": str(reported.get("detail", ""))[:300], "admin": bool(reported.get("admin")), "t": time.time()}
                db.execute("UPDATE workers SET autostart=? WHERE id=?", (J(reported), worker_id))
                on = reported["mode"] in ("task", "user")
                if want and reported["mode"] in ("error", "unsupported"):
                    self.s.event(db, "autostart_failed", "warning", worker=worker_id, attention=True, want=want, mode=reported["mode"], detail=reported["detail"],
                                 message=f"{w['name']} : démarrage automatique {want} impossible ({reported['detail'] or reported['mode']}) : à faire sur le PC (administrateur requis ?)")
                    want = ""; db.execute("UPDATE workers SET autostart_want='' WHERE id=?", (worker_id,))
                elif want and on == (want == "on"):
                    self.s.event(db, "autostart_changed", "info", worker=worker_id, mode=reported["mode"], message=f"{w['name']} : démarrage automatique {'activé' if on else 'désactivé'}")
                    want = ""; db.execute("UPDATE workers SET autostart_want='' WHERE id=?", (worker_id,))
            return want

    def claim(self, worker_id, live=None):
        with self.s.tx() as db:
            w = dict(db.execute("SELECT * FROM workers WHERE id=?", (worker_id,)).fetchone())
            self._touch(db, w, live)
            if w["command"] in ("stop", "restart"):      # arret demande depuis l'interface : aucune tache n'est attribuee, la commande est livree une seule fois
                cmd = w["command"]; db.execute("UPDATE workers SET command='', idle_reason=? WHERE id=?", ("redemarrage demande" if cmd == "restart" else "arret demande", worker_id)); return {"task": None, "reason": "arret demande", "command": cmd}
            if w["paused"]: db.execute("UPDATE workers SET idle_reason=? WHERE id=?", ("en pause", worker_id)); return {"task": None, "reason": "machine en pause"}
            if (w["quarantine_until"] or 0) > time.time():     # disjoncteur : la machine reste visible, mais ne recoit rien (cause affichee)
                why = f"quarantaine temporaire ({dur_fr(w['quarantine_until'] - time.time())}) après échecs répétés"
                db.execute("UPDATE workers SET idle_reason=? WHERE id=?", (why, worker_id)); return {"task": None, "reason": why}
            cap = self._capacity(w); slots = self._slots(w, cap)
            mine = db.execute("SELECT id,req,params,kind,resolved,device_mode FROM tasks WHERE lease_worker=? AND status IN ('leased','running','suspending')", (worker_id,)).fetchall()
            if mine and slots <= 1: return {"task": None, "reason": f"tâche {mine[0]['id']} déjà en cours sur cette machine"}
            if len(mine) >= slots: return {"task": None, "reason": f"{len(mine)}/{slots} emplacements occupés sur cette machine"}
            self._refresh(db)
            ready = [dict(r) for r in db.execute("SELECT * FROM tasks WHERE status='ready'")]
            exps = {r["id"]: dict(r) for r in db.execute("SELECT id,priority,status FROM experiments")}
            active = db.execute("SELECT id,lease_worker FROM tasks WHERE status IN ('leased','running','suspending')").fetchall()
            running_ids = {r["id"] for r in active}
            busy_workers = {}
            for r in active: busy_workers[r["lease_worker"]] = busy_workers.get(r["lease_worker"], 0) + 1
            competitors = None
            now = time.time()
            gpu_backlog = any(L(t["req"], {}).get("gpu") is True or t.get("device_mode") == "gpu" for t in ready)
            scored, rejected = [], {}
            for t in ready:
                if _reserved_for_other(db, t["id"], worker_id, now): rejected.setdefault("réservée à sa machine d'origine (reprise après coupure)", []).append(t["id"]); continue
                if exps.get(t["experiment_id"], {}).get("status") == "paused": rejected.setdefault("expérience en pause", []).append(t["id"]); continue
                priority = exps.get(t["experiment_id"], {}).get("priority", 0)
                s, vid, swhy = self._candidate(db, t, w, cap, priority, gpu_backlog, running_ids, now)
                if s is None: rejected.setdefault(swhy, []).append(t["id"]); continue
                if slots > 1:
                    if _mode(t): ok, awhy, gidx, t["_device"] = self._admit_mode(t, cap, mine)
                    else: ok, awhy, gidx = self._admit(t, cap, mine)
                    if not ok: rejected.setdefault(awhy, []).append(t["id"]); continue
                    t["_gpu_index"] = gidx
                elif _mode(t): t["_device"] = DM.choose(_mode(t), cap["cuda"], True, True)     # mono-emplacement : machine libre, CPU et GPU disponibles
                if L(t["placement"], {}).get("best"):
                    if competitors is None:
                        competitors = [(other, self._capacity(other)) for other in db.execute(
                            "SELECT * FROM workers WHERE revoked=0 AND id<>?", (w["id"],))
                            if self._availability(other, busy_workers, now) == "free"]
                    rate = self._rate(w, t, cap)[0]
                    for other, other_cap in competitors:
                        other_score, _, _ = self._candidate(db, t, other, other_cap, priority, gpu_backlog, running_ids, now)
                        other_rate = self._rate(other, t, other_cap)[0]
                        if other_score is not None and (-other_score, -other_rate, other["id"]) < (-s, -rate, w["id"]):
                            rejected.setdefault("PC libre mieux classé", []).append(t["id"])
                            break
                    else:
                        scored.append((s, t, vid, swhy))
                    continue
                scored.append((s, t, vid, swhy))
            if not scored:
                waiting = db.execute("SELECT COUNT(*) n FROM tasks WHERE status='waiting'").fetchone()["n"]
                reason = "; ".join(f"{k} ({len(v)})" for k, v in rejected.items()) or ("aucune tâche prête" + (f", {waiting} en attente de dépendances" if waiting else ""))
                db.execute("UPDATE workers SET idle_reason=? WHERE id=?", (reason[:500], worker_id)); return {"task": None, "reason": reason}
            scored.sort(key=lambda x: -x[0]); s, t, vid, why = scored[0]
            lease = "l_" + secrets.token_hex(8); resolved = L(t["resolved"], {}); resolved["version"] = vid; resolved.pop("gpu_index", None)
            if slots > 1: resolved["gpu_index"] = t.get("_gpu_index")
            resolved.pop("device", None)
            if _mode(t): resolved["device"] = t.get("_device")                  # 'cpu' | 'gpu' : decide ICI, applique par le worker (masquage / indice GPU)
            db.execute("UPDATE tasks SET status='leased', lease_id=?, lease_worker=?, lease_expires=?, resolved=?, updated=?, control='' WHERE id=?",
                       (lease, worker_id, time.time() + LEASE_S, J(resolved), time.time(), t["id"]))
            db.execute("UPDATE workers SET idle_reason='' WHERE id=?", (worker_id,))
            self._bind(db, t, w, vid, now)
            self.s.event(db, "decision", task=t["id"], worker=worker_id, experiment=t["experiment_id"], score=round(s, 4), why=why, version=vid,
                         alternatives=[{"task": x[1]["id"], "score": round(x[0], 4), "why": x[3]} for x in scored[1:4]],
                         not_eligible={k: v[:5] for k, v in rejected.items()})
            v = db.execute("SELECT manifest FROM versions WHERE id=?", (vid,)).fetchone()
            params = L(t["params"], {})
            for k in ("agent", "agent_a", "agent_b"):
                if isinstance(params.get(k), dict) and params[k].get("from_task"):
                    src = db.execute("SELECT checkpoint_sha FROM tasks WHERE id=?", (params[k]["from_task"],)).fetchone()
                    params[k] = {"sha": src["checkpoint_sha"], "from_task": params[k]["from_task"]}
            task = {k: t[k] for k in ("id", "experiment_id", "name", "kind", "unit")}
            task.update(env={**L(t["env"], {}), **resolved.get("env", {})}, params=params, req=L(t["req"], {}), inputs=L(t["inputs"], []), init_sha=resolved.get("init_sha", ""), resume_sha=t["checkpoint_sha"],
                        watch=L(t["watch"]), lease_id=lease, lease_s=LEASE_S, attempt=t["attempts"] + 1)
            if slots > 1: task.update(slots=slots, gpu_index=resolved["gpu_index"])     # absent en mono-slot : reponse identique a l'historique
            if _mode(t): task.update(device_mode=_mode(t), device=resolved["device"])     # absents sans device_mode : reponse identique a l'historique
            return {"task": task, "version": L(v["manifest"]), "decision": why}

    # =====================================================================  suivi d'execution
    def _touch(self, db, w, live=None):
        """Derniere activite + sessions [debut, fin] (disponibilite moyenne mesuree de la machine, utilisee par l'attribution)."""
        now = time.time(); sess = L(w["sessions"], [])
        if not w["online"]:
            db.execute("UPDATE workers SET online=1 WHERE id=?", (w["id"],)); self.s.event(db, "worker_online", worker=w["id"], name=w["name"]); sess.append([now, now])
        elif sess: sess[-1][1] = now
        else: sess = [[now, now]]
        db.execute("UPDATE workers SET last_seen=?, sessions=?, live=COALESCE(?, live) WHERE id=?", (now, J(sess[-20:]), J(live) if live else None, w["id"]))

    def _lease_ok(self, db, task_id, lease_id, worker_id):
        t = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return (dict(t) if t else None), bool(t and t["lease_id"] == lease_id and t["lease_worker"] == worker_id and t["status"] in ("leased", "running", "suspending"))

    def heartbeat(self, worker_id, body):
        with self.s.tx() as db:
            w = dict(db.execute("SELECT * FROM workers WHERE id=?", (worker_id,)).fetchone()); self._touch(db, w, body.get("live"))
            resp = {"command": w["command"] or ("pause" if w["paused"] else ""), "limits": L(w["limits"], {})}
            if w["command"]:
                db.execute("UPDATE workers SET command='',idle_reason=CASE WHEN command='stop' THEN 'arret demande' WHEN command='restart' THEN 'redemarrage demande' ELSE idle_reason END WHERE id=?", (worker_id,))
            tid = body.get("task_id")
            if not tid: return resp
            t, ok = self._lease_ok(db, tid, body.get("lease_id"), worker_id)
            if not ok:
                resp["task_command"] = "abort"; resp["reason"] = "bail perdu (tache reattribuee ou terminee ailleurs)"; return resp
            if t["status"] == "leased":
                db.execute("UPDATE tasks SET status='running', started=COALESCE(started, ?) WHERE id=?", (time.time(), tid))
                self.s.event(db, "task_started", task=tid, worker=worker_id, experiment=t["experiment_id"], version=L(t["resolved"], {}).get("version"), attempt=t["attempts"] + 1)
            prog = body.get("progress") or {}
            if body.get("device"): db.execute("UPDATE tasks SET device_used=? WHERE id=?", (_device_str(body["device"]), tid))
            if body.get("checkpoint_sha"):
                if self.s.artifact_confirmed(body["checkpoint_sha"]): db.execute("UPDATE tasks SET checkpoint_sha=? WHERE id=?", (body["checkpoint_sha"], tid))
                else: self.s.event(db, "checkpoint_unconfirmed", "warning", task=tid, worker=worker_id, experiment=t["experiment_id"], sha=str(body["checkpoint_sha"])[:64],
                                   why="checkpoint déclaré mais absent/incomplet côté coordinateur : non retenu comme point de reprise")
            if prog: self._watch(db, t, prog, worker_id)
            for row in (body.get("metrics") or [])[-200:]:
                db.execute("INSERT INTO metrics(task_id,step,t,row) VALUES(?,?,?,?)", (tid, row.get("update", row.get("step")), time.time(), J(row)))
            if not prog and not body.get("metrics"): self._pulse(db, t, tid, body.get("live") or {})
            db.execute("UPDATE tasks SET lease_expires=?, progress=CASE WHEN ?='{}' THEN progress ELSE ? END, updated=? WHERE id=?",
                       (time.time() + LEASE_S, J(prog), J(prog), time.time(), tid))
            ctl = db.execute("SELECT control FROM tasks WHERE id=?", (tid,)).fetchone()["control"]
            if ctl: resp["task_command"] = ctl
            return resp

    PULSE_EVERY_S = 60

    def _pulse(self, db, t, tid, live):
        """Les taches sans fichier de metriques (eval, paired_eval, script, selftest : seuls synthetic et ppo_train en ecrivent) n'avaient AUCUNE courbe.
        Le coordinateur enregistre alors lui-meme, au plus une fois par PULSE_EVERY_S, un point « pouls » mesure par lui (temps ecoule depuis le debut de la tache) et
        rapporte par le worker (charge, RAM, GPU). Ce n'est PAS l'avancement du calcul (inconnu du coordinateur) : la source est marquee `coordinateur`."""
        now = time.time(); last = db.execute("SELECT MAX(t) m, COUNT(*) n FROM metrics WHERE task_id=? AND json_extract(row,'$.source')='coordinateur'", (tid,)).fetchone()
        if last["m"] and now - last["m"] < self.PULSE_EVERY_S: return
        row = {"update": int(last["n"] or 0) + 1, "source": "coordinateur", "elapsed_s": round(now - (t.get("started") or now), 1)}
        for k in ("load1", "cpu_pct", "ram_avail_gb", "disk_free_gb"):
            if isinstance(live.get(k), (int, float)) and not isinstance(live.get(k), bool): row[k] = live[k]
        for k in ("gpu_util", "vram_free_gb"):
            v = live.get(k)
            if isinstance(v, list) and v and isinstance(v[0], (int, float)): row[k + "_0"] = v[0]
        db.execute("INSERT INTO metrics(task_id,step,t,row) VALUES(?,?,?,?)", (tid, row["update"], now, J(row)))
        db.execute("UPDATE tasks SET progress=CASE WHEN progress IN ('','{}') OR progress IS NULL THEN ? ELSE progress END WHERE id=?", (J({"step": row["update"], "elapsed_s": row["elapsed_s"], "source": "coordinateur"}), tid))

    def _watch(self, db, t, prog, worker_id):
        """Surveillance des metriques intermediaires : nouveau meilleur, stagnation (patience), regression (chute depuis le meilleur)."""
        watch = L(t["watch"])
        if not watch or not isinstance(prog.get(watch.get("metric")), (int, float)) or isinstance(prog.get(watch.get("metric")), bool): return
        cfg = {**WATCH_DEFAULT, **watch}; val = float(prog[cfg["metric"]])
        if val != val: return                                                    # NaN : ignore
        step = prog.get("step", prog.get("update", 0)) or 0; best = L(t["best"], {})
        better = best.get("value") is None or (val > best["value"] + cfg["min_delta"] if cfg["mode"] == "max" else val < best["value"] - cfg["min_delta"])
        if better:
            best = {"value": val, "step": step, "t": time.time(), "flags": best.get("flags", [])}
            if "stagnation" in best["flags"]: best["flags"].remove("stagnation")
            self.s.event(db, "new_best_metric", task=t["id"], worker=worker_id, experiment=t["experiment_id"], metric=cfg["metric"], value=val, step=step)
        else:
            flags = best.setdefault("flags", [])
            if step - best.get("step", 0) >= cfg["patience"] and "stagnation" not in flags:
                flags.append("stagnation")
                act = cfg["on_stagnation"]
                self.s.event(db, "stagnation", "warning", task=t["id"], worker=worker_id, experiment=t["experiment_id"], attention=(act == "attention"),
                             metric=cfg["metric"], best=best["value"], since_step=best.get("step"), step=step, action=act)
                if act in ("suspend", "cancel"): db.execute("UPDATE tasks SET control=? WHERE id=?", (act, t["id"]))
            drop = (best["value"] - val) if cfg["mode"] == "max" else (val - best["value"])
            if cfg.get("regression_drop") and drop >= cfg["regression_drop"] and "regression" not in flags:
                flags.append("regression")
                self.s.event(db, "regression", "warning", task=t["id"], worker=worker_id, experiment=t["experiment_id"], attention=True, metric=cfg["metric"], best=best["value"], value=val, step=step)
        db.execute("UPDATE tasks SET best=? WHERE id=?", (J(best), t["id"]))

    # =====================================================================  fin de tache (idempotente)
    def complete(self, worker_id, body):
        rid = body.get("result_id") or ""
        if not rid: raise ValueError("result_id obligatoire (idempotence)")
        dg = _body_digest(body)
        with self.s.tx() as db:
            prev = db.execute("SELECT task_id, lease_id, digest, response FROM results WHERE result_id=?", (rid,)).fetchone()
            if prev:
                # STR-077C (B6) : l'idempotence porte sur (result_id, tache, bail, contenu) ; un result_id reutilise pour AUTRE CHOSE n'est jamais acquitte
                if prev["task_id"] != body.get("task_id") or (prev["lease_id"] or "") != (body.get("lease_id") or "") or (prev["digest"] and prev["digest"] != dg):
                    raise ValueError(f"result_id {rid} déjà utilisé pour un autre résultat (tâche, bail ou contenu différents) : refusé")
                return {**L(prev["response"]), "idempotent_replay": True}
            w = dict(db.execute("SELECT * FROM workers WHERE id=?", (worker_id,)).fetchone()); self._touch(db, w)
            tid, outcome = body["task_id"], body["outcome"]; t, ok = self._lease_ok(db, tid, body.get("lease_id"), worker_id)
            if t is None: raise ValueError("tâche inconnue")
            if outcome not in ("succeeded", "failed", "suspended", "cancelled"): raise ValueError(f"issue inconnue : {outcome!r}")
            body = self._validate_result(db, t, worker_id, body)
            if ok and body.get("device"): db.execute("UPDATE tasks SET device_used=? WHERE id=?", (_device_str(body["device"]), tid))
            blockers = self._success_blockers(t, body) if outcome == "succeeded" else []
            if not ok:
                if t["status"] in TERMINAL or t["fenced"] or outcome != "succeeded":
                    resp = {"accepted": False, "reason": f"resultat tardif ignore (tache {t['status']})"}
                    self.s.event(db, "late_result_ignored", task=tid, worker=worker_id, experiment=t["experiment_id"], outcome=outcome, status=t["status"])
                elif t["status"] in ("leased", "running", "suspending") and t["lease_worker"]:
                    # un bail valide est detenu - par un AUTRE worker, ou par CETTE machine sous un bail plus recent (STR-077C, B1) : un seul resultat
                    # canonique, celui de la tentative active. Le resultat perime est ecarte (artefacts stockes, jamais lies) ; l'execution en cours continue.
                    same = t["lease_worker"] == worker_id
                    resp = {"accepted": False, "stale_attempt": True,
                            "reason": "resultat tardif ecarte : " + ("cette machine execute deja une tentative plus recente (nouveau bail)" if same else "la tache a ete reattribuee et un autre worker l'execute")}
                    self.s.event(db, "late_result_ignored", "warning", task=tid, worker=worker_id, experiment=t["experiment_id"], outcome=outcome, status=t["status"], current_holder=t["lease_worker"],
                                 stale_attempt=True, same_worker=same, stale_lease=str(body.get("lease_id"))[:40])
                elif blockers:   # tardif ET incomplet : jamais un succes
                    resp = {"accepted": False, "reason": "resultat tardif invalide : " + "; ".join(blockers)}
                    self.s.event(db, "late_result_ignored", "warning", task=tid, worker=worker_id, experiment=t["experiment_id"], outcome=outcome, status=t["status"], invalid=blockers)
                else:   # personne ne detient la tache (bail expire, remise en file) : le resultat tardif ne duplique rien, on le garde (calcul deja paye)
                    self._finish_success(db, t, worker_id, body); resp = {"accepted": True, "late": True}
                    self.s.event(db, "late_result_accepted", task=tid, worker=worker_id, experiment=t["experiment_id"], other_holder=None)
            elif blockers:
                # STR-077C (B2/B3/B4) : SUCCESS seulement si le resultat est complet et verifiable ; sinon echec de validation (classe `data` : pas de reprise
                # aveugle, decision humaine), sauf arret demande (annulation/suspension) qui prime
                outcome = "failed"; body = {**body, "error": "donnees invalides (validation du resultat) : " + "; ".join(blockers), "error_class": "", "exit_code": None}
                resp = self._finish_stop_or_failure(db, t, worker_id, body)
            elif outcome == "succeeded": self._finish_success(db, t, worker_id, body); resp = {"accepted": True}
            elif outcome == "suspended":
                db.execute("UPDATE tasks SET status=?, control='', lease_id=NULL, lease_worker=NULL, checkpoint_sha=COALESCE(NULLIF(?,''),checkpoint_sha), progress=?, updated=? WHERE id=?",
                           ("ready" if (t["control"] == "requeue" or body.get("requeue")) else "suspended", body.get("checkpoint_sha", ""), J(body.get("progress") or L(t["progress"], {})), time.time(), tid))
                self._account(db, t, body); self.s.event(db, "task_suspended", task=tid, worker=worker_id, experiment=t["experiment_id"], checkpoint=body.get("checkpoint_sha", ""), requeued=t["control"] == "requeue" or bool(body.get("requeue")), why=body.get("error", ""))
                resp = {"accepted": True}
            elif outcome == "cancelled":
                db.execute("UPDATE tasks SET status='cancelled', control='', lease_id=NULL, finished=?, updated=?, checkpoint_sha=COALESCE(NULLIF(?,''),checkpoint_sha) WHERE id=?", (time.time(), time.time(), body.get("checkpoint_sha", ""), tid))
                self._account(db, t, body); self.s.event(db, "task_cancelled", task=tid, worker=worker_id, experiment=t["experiment_id"], reason=body.get("error", "")); resp = {"accepted": True}
            else: resp = self._finish_stop_or_failure(db, t, worker_id, body)
            db.execute("INSERT INTO results(result_id,task_id,lease_id,worker_id,t,outcome,accepted,response,digest) VALUES(?,?,?,?,?,?,?,?,?)",
                       (rid, tid, body.get("lease_id"), worker_id, time.time(), outcome, J(resp.get("accepted")), J(resp), dg))
            self._refresh(db)
            return resp

    def _success_blockers(self, t, body):
        """Raisons qui interdisent `succeeded` (STR-077C) : resultat tronque ou invalide (NaN/Infini, non serialisable), artefacts obligatoires
        (req.required_artifacts = [{kind, min_count}], opt-in) absents ou non confirmes par le coordinateur."""
        out = []; res = body.get("result")
        if isinstance(res, dict) and res.get("truncated"): out.append(f"résultat tronqué ({res.get('bytes')} octets > {self.MAX_RESULT_BYTES})")
        if isinstance(res, dict) and res.get("invalid_result"): out.append("résultat non sérialisable ou valeur non finie")
        arts = [a for a in (body.get("artifacts") or []) if isinstance(a, dict)]
        for need in (L(t["req"], {}) or {}).get("required_artifacts") or []:
            kind = need.get("kind") if isinstance(need, dict) else need; k = int(need.get("min_count", 1)) if isinstance(need, dict) else 1
            have = sum(1 for a in arts if a.get("kind") == kind and a.get("confirmed"))
            if have < k: out.append(f"artefact obligatoire {kind} : {have}/{k} {'confirmé' if have == 1 else 'confirmés'}")
        return out

    def _finish_stop_or_failure(self, db, t, worker_id, body):
        """Echec rapporte alors qu'un arret etait DEMANDE (annulation / suspension) : l'intention du proprietaire prime sur la reprise automatique
        (STR-077C, B7 : ne pas confondre annulation, pause et panne). Sinon : politique d'echec habituelle."""
        if t["control"] not in ("cancel", "suspend"): return self._finish_failure(db, t, worker_id, body)
        state = "cancelled" if t["control"] == "cancel" else "suspended"; now = time.time()
        db.execute("UPDATE tasks SET status=?, control='', lease_id=NULL, lease_worker=NULL, updated=?, finished=CASE WHEN ?='cancelled' THEN ? ELSE finished END, "
                   "checkpoint_sha=COALESCE(NULLIF(?,''),checkpoint_sha), reason=? WHERE id=?",
                   (state, now, state, now, body.get("checkpoint_sha", ""), f"{state} (échec rapporté pendant l'arrêt demandé : {(body.get('error') or '')[-200:]})", t["id"]))
        self._account(db, t, body)
        self.s.event(db, "task_cancelled" if state == "cancelled" else "task_suspended", "warning", task=t["id"], worker=worker_id, experiment=t["experiment_id"],
                     failed_during_stop=True, error=(body.get("error") or "")[-1500:])
        return {"accepted": True, "honored_control": state}

    MAX_RESULT_BYTES = 512 * 1024

    def _validate_result(self, db, t, worker_id, body):
        """Contrat de fin : un checkpoint n'est retenu que s'il est CONFIRME (present et complet sur le coordinateur) ; les artefacts sont marques confirmes ou non ;
        le resultat ne contient ni NaN/Infini (JSON invalide pour les lecteurs stricts) ni plus de 512 Ko."""
        body = dict(body); ck = body.get("checkpoint_sha")
        if ck and not self.s.artifact_confirmed(ck):
            self.s.event(db, "checkpoint_unconfirmed", "warning", task=t["id"], worker=worker_id, experiment=t["experiment_id"], sha=str(ck)[:64],
                         why="checkpoint déclaré à la fin mais non confirmé : conserve l'ancien point de reprise"); body["checkpoint_sha"] = ""
        if isinstance(body.get("artifacts"), list):
            body["artifacts"] = [{**a, "confirmed": self.s.artifact_confirmed(a.get("sha"))} if isinstance(a, dict) else a for a in body["artifacts"]][:200]
        res = body.get("result")
        if res is not None:
            try: raw = json.dumps(res, allow_nan=False)
            except (TypeError, ValueError): body["result"] = {"invalid_result": "résultat non sérialisable ou contenant NaN/Infini", "summary": str(res)[:200]}; raw = ""
            if len(raw) > self.MAX_RESULT_BYTES:
                body["result"] = {"truncated": True, "bytes": len(raw), "summary": (res.get("summary", "") if isinstance(res, dict) else "")[:300]}
                self.s.event(db, "result_truncated", "warning", task=t["id"], worker=worker_id, bytes=len(raw))
        return body

    def _account(self, db, t, body):
        el = float(body.get("elapsed_s", 0)); col = "gpu_seconds" if body.get("used_gpu") else "cpu_seconds"
        db.execute(f"UPDATE tasks SET {col}={col}+? WHERE id=?", (el, t["id"]))

    def _finish_success(self, db, t, worker_id, body):
        tid = t["id"]; res = dict(body.get("result") or {})
        if body.get("artifacts"): res["artifacts"] = body["artifacts"]
        claimed = bool(res.pop("champion", None))
        db.execute("UPDATE tasks SET status='succeeded', result=?, finished=?, updated=?, control='', lease_id=NULL, checkpoint_sha=COALESCE(NULLIF(?,''),checkpoint_sha), progress=COALESCE(?,progress) WHERE id=?",
                   (J(res), time.time(), time.time(), body.get("checkpoint_sha", ""), J(body["progress"]) if body.get("progress") else None, tid))
        self._account(db, t, body)
        if body.get("checkpoint_sha"):
            db.execute("UPDATE artifacts SET compat=? WHERE sha=? AND compat='{}'", (J(self.s.version_compat(L(t["resolved"], {}).get("version")) or {}), body["checkpoint_sha"]))
        # debit mesure (unites/s) -> attribution future plus juste sur CETTE machine
        units, el = res.get("units_done"), float(body.get("elapsed_s", 0))
        if units and el > 0:
            w = db.execute("SELECT perf FROM workers WHERE id=?", (worker_id,)).fetchone(); perf = L(w["perf"], {}); key = f"{t['kind']}:{t['unit']}"; r = units / el
            perf[key] = round(r if key not in perf else 0.7 * perf[key] + 0.3 * r, 6); db.execute("UPDATE workers SET perf=? WHERE id=?", (J(perf), worker_id))
        self.s.event(db, "task_succeeded", task=tid, worker=worker_id, experiment=t["experiment_id"], summary=res.get("summary", ""), elapsed_s=body.get("elapsed_s"))
        if claimed: self.s.event(db, "champion_claim_ignored", task=tid, worker=worker_id, experiment=t["experiment_id"],
                                                   why="un worker ne peut pas déclarer de champion : promotion uniquement par /api/v1/promote (évaluation appariée)")
        if res.get("discovery"): self.s.event(db, "discovery", "success", task=tid, worker=worker_id, experiment=t["experiment_id"], attention=True, detail=res["discovery"])
        self._publish_task(db, t, worker_id, body, "succeeded")
        self._rules(db, t["experiment_id"], tid, "task_succeeded", res)

    def _finish_failure(self, db, t, worker_id, body):
        tid = t["id"]; err = (body.get("error") or "")[-4000:]; code = body.get("exit_code"); attempts = t["attempts"] + 1
        cls, scope = incidents.classify(err, code, body.get("error_class")); pol = incidents.POLICY[cls]
        excluded = L(t["excluded"], []); req = L(t["req"], {})
        if pol["exclude"] and worker_id not in excluded: excluded.append(worker_id)                       # probleme propre a la machine : ne pas y retourner
        pl = L(t["placement"], {}) if "placement" in t.keys() else {}
        stuck = bool(pl.get("workers")) and set(map(str, pl["workers"])) <= set(map(str, excluded))       # reservee a des PC tous exclus : ne partirait jamais
        if cls == "oom": req["ram_gb"] = round(max(req.get("ram_gb", 2), 2) * 1.5, 1)
        retry = pol["retry"] and attempts < t["max_attempts"]
        delay = incidents.backoff_s(cls, attempts) if retry else 0.0
        db.execute("UPDATE tasks SET status=?, attempts=?, excluded=?, req=?, reason=?, lease_id=NULL, lease_worker=NULL, control='', updated=?, finished=CASE WHEN ? THEN NULL ELSE ? END, checkpoint_sha=COALESCE(NULLIF(?,''),checkpoint_sha), attention=?, not_before=?, error_class=? WHERE id=?",
                   ("ready" if retry else "failed", attempts, J(excluded), J(req), (f"aucun PC autorisé restant (tous ont échoué : {cls}) ; " if retry and stuck else "") + f"{cls}: {err[-300:]}", time.time(), retry, time.time(), body.get("checkpoint_sha", ""),
                    0 if retry and not stuck else 1, time.time() + delay if retry else 0, cls, tid))
        self._account(db, t, body)
        self.s.event(db, "task_failed", "warning" if retry else "error", task=tid, worker=worker_id, experiment=t["experiment_id"], attention=not retry,
                     error_class=cls, scope=scope, exit_code=code, attempt=attempts, retry=retry, retry_in_s=round(delay), human_needed=pol["human"] and not retry, advice=pol["note"],
                     error=err[-1500:], checkpoint_kept=body.get("checkpoint_sha") or t["checkpoint_sha"])
        self._breaker(db, worker_id)
        if not retry:
            self._publish_task(db, {**t, "attempts": attempts}, worker_id, body, "failed"); self._rules(db, t["experiment_id"], tid, "task_failed", {"error_class": cls})
        return {"accepted": True, "retry": retry, "error_class": cls}

    def clear_exclusions(self, db, worker_id, why=""): return clear_exclusions_db(db, worker_id, why, self.s)

    def _breaker(self, db, worker_id):
        """Disjoncteur par machine (CTRL-09) : trop d'echecs de classe machine dans l'heure -> quarantaine temporaire, evenement visible, jamais de blocage definitif."""
        w = db.execute("SELECT trips, quarantine_until FROM workers WHERE id=?", (worker_id,)).fetchone()
        if not w or (w["quarantine_until"] or 0) > time.time(): return
        if w["trips"] and (w["quarantine_until"] or 0) < time.time() - 24 * 3600:             # 24 h sans quarantaine : l'escalade repart de zero
            db.execute("UPDATE workers SET trips=0 WHERE id=?", (worker_id,)); w = {"trips": 0, "quarantine_until": w["quarantine_until"]}
        since = max(time.time() - incidents.BREAKER_WINDOW_S, w["quarantine_until"] or 0); recent = []   # les echecs deja « punis » ne recomptent pas
        for r in db.execute("SELECT data FROM events WHERE type='task_failed' AND worker_id=? AND t>? ORDER BY seq DESC LIMIT 20", (worker_id, since)).fetchall():
            recent.append((L(r["data"], {}) or {}).get("error_class", "crash"))
        dur = incidents.breaker_quarantine(recent, w["trips"] or 0)
        if dur:
            db.execute("UPDATE workers SET quarantine_until=?, trips=trips+1 WHERE id=?", (time.time() + dur, worker_id))
            self.s.event(db, "worker_quarantined", "warning", worker=worker_id, attention=True, seconds=dur, recent=recent[:6], why="échecs répétés de classe machine ; la machine reste visible et se réessaie seule")

    def _publish_task(self, db, t, worker_id, body, outcome):
        """Resultat positif OU negatif publie sur GitHub (chemin unique : experience / tache / resultat)."""
        w = db.execute("SELECT hw FROM workers WHERE id=?", (worker_id,)).fetchone(); hw = L(w["hw"], {}) if w else {}
        resolved = L(t["resolved"], {}); vc = self.s.version_compat(resolved.get("version")) or {}
        v = db.execute("SELECT commit_sha FROM versions WHERE id=?", (resolved.get("version"),)).fetchone()
        doc = {"experiment": t["experiment_id"], "task": t["id"], "name": t["name"], "kind": t["kind"], "outcome": outcome, "result_id": body.get("result_id"),
               "params": L(t["params"], {}), "req": L(t["req"], {}), "attempts": t["attempts"] + (1 if outcome == "succeeded" else 0),
               "reproducibility": {"code_commit": v["commit_sha"] if v else None, "version": resolved.get("version"), "compat": {k: x for k, x in vc.items() if not k.startswith("_")},
                                   "init_checkpoint_sha256": resolved.get("init_sha", ""), "init_from": resolved.get("init_from", ""), "inputs": L(t["inputs"], []),
                                   "machine": {"worker": worker_id, "cpu": hw.get("cpu_model"), "cores": hw.get("cores"), "ram_gb": hw.get("ram_gb"), "os": hw.get("os"),
                                               "gpu": [g.get("name") for g in hw.get("gpus", [])], "torch": hw.get("torch_version"), "device_used": body.get("device", "")}},
               "result": body.get("result"), "error": (body.get("error") or "")[-3000:] or None, "elapsed_s": body.get("elapsed_s"),
               "checkpoint": {"sha256": body.get("checkpoint_sha") or t["checkpoint_sha"] or None, "stored_on": "coordinateur (adressé par contenu)"},
               "artifacts": body.get("artifacts", []), "metrics_tail": (body.get("metrics_tail") or [])[-20:], "published": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self.s.enqueue_publish(db, f"results/{t['experiment_id']}/{t['id']}/{outcome}_{body.get('result_id')}.json", privacy.public_view(doc))   # GitHub PUBLIC : projection allowlist
        self.s.enqueue_private(db, f"results/{t['experiment_id']}/{t['id']}/{outcome}_{body.get('result_id')}.json", doc)

    # =====================================================================  regles pilotees par les resultats
    def _rules(self, db, eid, tid, on, result):
        """Regles declaratives de l'experience (aucun code execute) : {on, task, if:[{path,op,value}], then:[{action,target,value}]}.
        Actions : set_priority, enable (tache 'held' -> waiting), cancel, suspend, attention, set_value."""
        e = db.execute("SELECT rules FROM experiments WHERE id=?", (eid,)).fetchone()
        for i, r in enumerate(L(e["rules"], []) if e else []):
            if r.get("on") != on or r.get("task", "*") not in ("*", tid) or r.get("fired"): continue
            if not all(_cond(result, c) for c in r.get("if", [])): continue
            for a in r.get("then", []):
                tgt = a.get("target")
                if a["action"] == "set_priority": db.execute("UPDATE tasks SET priority=? WHERE id=?", (float(a["value"]), tgt))
                elif a["action"] == "set_value": db.execute("UPDATE tasks SET value=? WHERE id=?", (float(a["value"]), tgt))
                elif a["action"] == "enable": db.execute("UPDATE tasks SET status='waiting', waiting_since=? WHERE id=? AND status='held'", (time.time(), tgt))
                elif a["action"] == "cancel": self._cancel(db, tgt, f"regle {i} ({on} {tid})")
                elif a["action"] == "suspend": db.execute("UPDATE tasks SET control='suspend' WHERE id=? AND status IN ('leased','running')", (tgt,))
                elif a["action"] == "attention": self.s.event(db, "rule_attention", "warning", task=tid, experiment=eid, attention=True, message=a.get("value", ""))
            self.s.event(db, "rule_fired", task=tid, experiment=eid, rule=i, actions=r.get("then", []))
            if r.get("once", True):
                rules = L(e["rules"], []); rules[i]["fired"] = True; db.execute("UPDATE experiments SET rules=? WHERE id=?", (J(rules), eid))

    # =====================================================================  controles (Claude / dashboard)
    def _cancel(self, db, tid, why):
        t = db.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()
        if not t or t["status"] in TERMINAL: return False
        if t["status"] in ("leased", "running", "suspending"): db.execute("UPDATE tasks SET control='cancel', reason=? WHERE id=?", (why, tid))
        else: db.execute("UPDATE tasks SET status='cancelled', reason=?, finished=? WHERE id=?", (why, time.time(), tid))
        self.s.event(db, "task_cancel_requested", task=tid, reason=why); return True

    def control_task(self, tid, action, value=None, why=""):
        with self.s.tx() as db:
            t = db.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
            if not t: raise ValueError("tâche inconnue")
            if action == "placement":
                policy = self._placement(db, value)
                state = t["status"]
                if state in ("succeeded", "cancelled"):
                    raise ValueError("Cette tâche est terminée. Relancez une copie.")
                if policy["workers"]:
                    available = self.placement_options(tid, retry=True)["workers"]
                    allowed = [w for w in available if w["id"] in policy["workers"]]
                    if not any(w["eligible"] for w in allowed):
                        raise ValueError("Aucun PC sélectionné n’est compatible : " +
                                         "; ".join(f"{w['name']} · {w['reason']}" for w in allowed))
                if state in ("leased", "running", "suspending"):
                    if t["control"] == "cancel":
                        raise ValueError("Une annulation est déjà demandée.")
                    db.execute("UPDATE tasks SET control='requeue',status='suspending' WHERE id=?", (tid,))
                elif state in ("held", "failed", "suspended"):
                    db.execute("""UPDATE tasks SET status='waiting',attention=0,finished=NULL, waiting_since=?,
                                  attempts=CASE WHEN status='failed' THEN 0 ELSE attempts END,
                                  excluded=CASE WHEN status='failed' THEN '[]' ELSE excluded END WHERE id=?""", (time.time(), tid))
                db.execute("UPDATE tasks SET placement=?, fenced=1, updated=? WHERE id=?", (J(policy), time.time(), tid))
            elif action == "cancel": self._cancel(db, tid, why or "demande")
            elif action == "suspend":
                if t["status"] in ("leased", "running"): db.execute("UPDATE tasks SET control='suspend', status='suspending',fenced=1 WHERE id=?", (tid,))
                elif t["status"] in ("ready", "waiting"): db.execute("UPDATE tasks SET status='suspended' WHERE id=?", (tid,))
            elif action == "requeue":   # liberer la machine mais laisser la tache continuer ailleurs depuis son checkpoint
                if t["status"] in ("leased", "running"): db.execute("UPDATE tasks SET control='requeue', status='suspending' WHERE id=?", (tid,))
            elif action == "resume":
                if t["status"] in ("suspended", "blocked", "failed", "held"): db.execute("UPDATE tasks SET status='waiting', attention=0, attempts=CASE WHEN status='failed' THEN 0 ELSE attempts END, excluded=CASE WHEN status='failed' THEN '[]' ELSE excluded END, finished=NULL, waiting_since=? WHERE id=?", (time.time(), tid))
            elif action == "priority": db.execute("UPDATE tasks SET priority=? WHERE id=?", (float(value), tid))
            elif action == "value": db.execute("UPDATE tasks SET value=? WHERE id=?", (float(value), tid))
            elif action == "init_from": db.execute("UPDATE tasks SET init_from=?, resolved='{}' WHERE id=?", (J(value), tid))
            elif action == "unexclude": db.execute("UPDATE tasks SET excluded='[]' WHERE id=?", (tid,))
            elif action == "version":       # re-pointage apres correctif : 'latest' ou l'identifiant d'une version existante ; interdit pendant l'execution
                if t["status"] in ("leased", "running", "suspending"): raise ValueError("tâche en cours d'exécution : suspendre ou attendre sa fin avant de changer sa version")
                if value != "latest" and not db.execute("SELECT 1 FROM versions WHERE id=?", (value,)).fetchone(): raise ValueError(f"version inconnue : {value}")
                res = L(t["resolved"], {}); res.pop("version", None)
                db.execute("UPDATE tasks SET version=?, resolved=? WHERE id=?", (value, J(res), tid))
            else: raise ValueError(f"action inconnue {action}")
            self.s.event(db, "task_control", task=tid, action=action, value=value, why=why)
            self._refresh(db)

    def copy_task(self, tid, value):
        t = self.s.q1("SELECT * FROM tasks WHERE id=?", (tid,))
        if not t:
            raise ValueError("Tâche introuvable.")
        if t["status"] not in TERMINAL:
            raise ValueError("Attendez la fin de la tâche avant de relancer une copie.")
        copy = {k: t[k] for k in ("kind", "version", "compat_need", "description", "priority", "value",
                                   "est_cost", "unit", "max_attempts")}
        for k in ("params", "req", "deps", "init_from", "inputs", "watch", "obsolete_if", "env"):
            copy[k] = L(t[k])
        copy.update(name=t["name"] + " · relance", placement=placement(value), replica=secrets.token_hex(8))
        if t["device_mode"]: copy["device_mode"] = t["device_mode"]
        return self.submit({"experiment": {"id": t["experiment_id"]}, "tasks": [copy]}, check_placement=True)

    # =====================================================================  balayage periodique (baux expires, machines hors ligne)
    def sweep(self):
        now = time.time(); out = {"expired": [], "offline": []}
        with self.s.tx() as db:
            for t in db.execute("SELECT * FROM tasks WHERE status IN ('leased','running','suspending') AND lease_expires < ?", (now,)).fetchall():
                t = dict(t); attempts = t["attempts"] + 1; retry = attempts < t["max_attempts"] + 2      # une coupure reseau n'est pas un bug : marge de 2
                state = {"cancel": "cancelled", "suspend": "suspended"}.get(t["control"], "ready" if retry else "failed")
                db.execute("UPDATE tasks SET status=?, attempts=?, lease_id=NULL, lease_worker=NULL, control='', reason=?, attention=? WHERE id=?",
                           (state, attempts, "bail expiré (machine éteinte ou coupure réseau)", int(state == "failed"), t["id"]))
                if t["lease_id"]: _kv_put(db, f"lastlease.{t['id']}", {"lease_id": t["lease_id"], "worker": t["lease_worker"]})   # checkpoint local recuperable au retour
                self.s.event(db, "lease_expired", "warning", task=t["id"], worker=t["lease_worker"], experiment=t["experiment_id"], attention=state == "failed",
                             resume_from=t["checkpoint_sha"] or "debut", retry=state == "ready")
                out["expired"].append(t["id"])
            for w in db.execute("SELECT * FROM workers WHERE online=1 AND last_seen < ?", (now - OFFLINE_S,)).fetchall():
                db.execute("UPDATE workers SET online=0 WHERE id=?", (w["id"],))
                self.s.event(db, "worker_offline", "warning", worker=w["id"], name=w["name"]); out["offline"].append(w["id"])
            self._refresh(db)
        return out

    def worker_restarted(self, worker_id, rescued=None):
        """Le worker redemarre (extinction brutale) : on libere tout de suite ses baux au lieu d'attendre leur expiration.
        rescued = checkpoints locaux sauves par le worker (artefacts deja confirmes) : adoptes seulement si la tache n'est pas repartie ailleurs."""
        by_lease = {str(r["lease_id"]): str(r["checkpoint_sha"]) for r in (rescued or []) if r.get("lease_id") and r.get("checkpoint_sha")}
        with self.s.tx() as db:
            for r in rescued or []:                                                               # bail deja expire (PC eteint longtemps) mais tache pas reprise
                t = db.execute("SELECT id,status,experiment_id FROM tasks WHERE id=?", (str(r.get("task_id", "")),)).fetchone()
                last = _kv_read(db, f"lastlease.{t['id']}") if t else None
                if t and t["status"] == "ready" and last and last.get("lease_id") == r.get("lease_id") and last.get("worker") == worker_id:
                    db.execute("UPDATE tasks SET checkpoint_sha=? WHERE id=?", (by_lease[str(r["lease_id"])], t["id"]))
                    _kv_put(db, _aff_key(t["id"]), {"worker": worker_id, "until": time.time() + AFFINITY_S})
                    self.s.event(db, "checkpoint_rescued", "info", task=t["id"], worker=worker_id, experiment=t["experiment_id"], sha=by_lease[str(r["lease_id"])])
            for t in db.execute("SELECT * FROM tasks WHERE lease_worker=? AND status IN ('leased','running','suspending')", (worker_id,)).fetchall():
                rk = f"restarts.{t['id']}"; n = _kv_read(db, rk, 0) + 1; _kv_put(db, rk, n)
                free = n <= FREE_RESTARTS                                                         # coupure de courant / veille : pas une tentative ratee
                attempts = t["attempts"] + (0 if free else 1); retry = attempts < t["max_attempts"] + 2          # STR-077C (B5) : meme plafond que sweep (marge de 2 pour les coupures)
                state = {"cancel": "cancelled", "suspend": "suspended"}.get(t["control"], "ready" if retry else "failed")
                why = "machine redémarrée" if state != "failed" else "machine redémarrée : limite de tentatives atteinte (la tâche fait-elle redémarrer la machine ?)"
                db.execute("UPDATE tasks SET status=?, lease_id=NULL, lease_worker=NULL, control='', attempts=?, reason=?, attention=? WHERE id=?", (state, attempts, why, int(state == "failed"), t["id"]))
                if state == "ready": _kv_put(db, _aff_key(t["id"]), {"worker": worker_id, "until": time.time() + AFFINITY_S})   # reprise immediate sur cette machine
                if state in ("ready", "suspended") and by_lease.get(str(t["lease_id"])):
                    db.execute("UPDATE tasks SET checkpoint_sha=? WHERE id=?", (by_lease[str(t["lease_id"])], t["id"]))
                    self.s.event(db, "checkpoint_rescued", "info", task=t["id"], worker=worker_id, experiment=t["experiment_id"], sha=by_lease[str(t["lease_id"])])
                self.s.event(db, "task_requeued" if state != "failed" else "task_failed", "warning" if state != "failed" else "error", task=t["id"], worker=worker_id, experiment=t["experiment_id"],
                             reason="redémarrage de la machine", resume_from=t["checkpoint_sha"] or "debut", attempt=attempts, attention=state == "failed")
            self._refresh(db)


def _body_digest(body):
    """Empreinte du CONTENU d'un rapport de fin (idempotence liee au contenu, pas seulement au result_id)."""
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def _get(d, path):
    for k in path.split("."):
        if isinstance(d, dict) and k in d: d = d[k]
        else: return None
    return d


def _cond(result, c):
    v = _get({"result": result}, c["path"]) if c["path"].startswith("result.") else _get(result, c["path"])
    op, x = c.get("op", "=="), c.get("value")
    try:
        return {"<": lambda: v < x, "<=": lambda: v <= x, ">": lambda: v > x, ">=": lambda: v >= x, "==": lambda: v == x, "!=": lambda: v != x, "exists": lambda: v is not None}[op]()
    except TypeError: return False


def clear_exclusions_db(db, worker_id, why="", store=None):
    """La machine a change (nouvel agent, runtime repare) : elle redevient eligible pour les taches NON terminees qui l'avaient exclue."""
    n = 0
    for r in db.execute("SELECT id, excluded FROM tasks WHERE status NOT IN ('succeeded','failed','cancelled') AND excluded LIKE ?", (f'%"{worker_id}"%',)).fetchall():
        ex = [x for x in (L(r["excluded"], []) or []) if x != worker_id]
        db.execute("UPDATE tasks SET excluded=?, attention=0 WHERE id=?", (J(ex), r["id"])); n += 1
    if n and store is not None: store.event(db, "exclusions_cleared", "info", worker=worker_id, count=n, why=why[:120])
    return n
