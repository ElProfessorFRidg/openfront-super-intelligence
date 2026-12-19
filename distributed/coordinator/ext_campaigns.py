"""Campagnes scientifiques en DAG (roadmap 03C : CTRL-02 / CTRL-03 / CTRL-04). Point d'extension : voir extensions.py.

Une campagne est un modele declaratif valide AVANT lancement, puis traduit en VRAIES taches du planificateur (planner.submit) :
  smoke (selftest moteur) -> pilote PPO petit budget -> entrainement PPO depuis l'entree EXACTE (init_from sha) ;
  collecte = evaluations de la reference en shards a graines UNIQUES ; evaluations appariees (reference vs candidat) en shards ;
  agregations verifiees cote coordinateur (pas de runner « agregation ») ; confirmation independante sur des graines disjointes,
  lancee SEULEMENT si les criteres de promotion preenregistres sont atteints. Aucune promotion automatique : /api/v1/promote reste le seul chemin.
Refus explicite : une etape sans runner worker (BC, DAgger, ablation, benchmark...) est un « besoin d'implementation », jamais une commande improvisee.
Replanification bornee au tick : relance meme graine d'un shard echoue (plafond), verrou « une seule optimisation PPO par checkpoint d'entree »,
nombre de shards actifs borne par les PC libres (arrivee d'un PC = plus de shards), priorite d'evaluation reservee, vieillissement borne (anti-famine).
Tous les couts sont des ESTIMATIONS declaratives (unites du planificateur), aucun gain n'est suppose."""
import json, math, re, time
from ..common.protocol import COMPAT_FOR, fingerprint
from ..common import slots as SL
from .store import J, L
from .manual import PPO, EVAL, number

SUPPORTED_STAGES = ("smoke", "pilot", "collect", "train", "paired", "confirm")
STAGE_KIND = {"smoke": "selftest", "pilot": "ppo_train", "collect": "eval", "train": "ppo_train", "paired": "paired_eval", "confirm": "paired_eval"}
NEEDS_IMPL = {"bc": "clonage comportemental (BC)", "dagger": "DAgger", "ablation": "ablation", "scenario": "scénarios", "trace": "traces ciblées",
              "benchmark": "benchmark moteur", "aggregate": "agrégation par worker (l'agrégation est faite par le coordinateur)", "publish": "publication (déjà automatique par tâche)"}
CAPS = {"games": 50000, "decisions": 2_000_000_000, "seconds": 7200}      # plafonds globaux par campagne (budget preautorise maximal)
MAX_SHARDS = 64; MAX_SHARD_RETRIES = 2; MAX_PARALLEL = 16; EVAL_PRIORITY_BONUS = 5; AGING_MAX = 10; SEED_MAX = 99_999_999
MAPS_N = {"train": 8, "heldout": 4, "train+heldout": 12}
TERMINAL = ("succeeded", "failed", "cancelled")


def _ensure(s):
    if getattr(s, "_ext_campaigns_ready", False): return      # marque SUR l'objet : un id() peut etre reutilise par un autre store apres sa destruction
    with s.lock:
        s.db.execute("""CREATE TABLE IF NOT EXISTS campaigns(id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE, title TEXT, created REAL, updated REAL,
                        status TEXT, spec TEXT, plan TEXT, state TEXT DEFAULT '{}')""")
    s._ext_campaigns_ready = True


# =====================================================================  validation + plan (pur : ne cree rien)
def _kinds():
    try:
        from ..worker.runners import KINDS; return set(KINDS)
    except Exception: return {"synthetic", "selftest", "ppo_train", "eval", "paired_eval", "script"}


def _field(fields, key): return next(f for f in fields if f["key"] == key)


def _agent(s, v, label, errors, artifacts):
    if v in ("teacher", "random"): return v
    sha = v.get("sha") if isinstance(v, dict) else v
    if isinstance(sha, str) and re.fullmatch(r"[a-f0-9]{64}", sha):
        a = s.q1("SELECT kind, compat FROM artifacts WHERE sha=?", (sha,))
        if a and a["kind"] == "checkpoint": artifacts.append((label, sha, L(a["compat"], {}) or {})); return {"sha": sha}
        errors.append(f"{label} : checkpoint {sha[:12]} absent du coordinateur"); return None
    errors.append(f"{label} : 'teacher', 'random' ou {{\"sha\": <checkpoint>}} attendu"); return None


def validate(s, spec, *, now=None):
    """Retourne {ok, errors, needs_implementation, warnings, plan}. Refuse tout ce qui n'est pas executable tel quel."""
    _ensure(s); errors, needs, warns = [], [], []
    if not isinstance(spec, dict): raise ValueError("modèle de campagne invalide")
    # deduplication d'abord : meme modele (titre/priorite exclus) ou meme identifiant -> la campagne existante est designee
    fp = fingerprint({k: v for k, v in spec.items() if k not in ("title", "id", "priority", "max_parallel")})
    cid = spec.get("id") or f"camp_{fp[:10]}"
    if not isinstance(cid, str) or not re.fullmatch(r"[\w-]{3,40}", cid): return {"ok": False, "errors": ["identifiant de campagne invalide"], "needs_implementation": [], "warnings": [], "plan": None}
    dup = s.q1("SELECT id, status FROM campaigns WHERE fingerprint=? OR id=?", (fp, cid))
    if dup: return {"ok": False, "errors": [f"campagne identique ou même identifiant déjà enregistrée : {dup['id']} ({dup['status']})"], "duplicate": dup["id"], "needs_implementation": [], "warnings": [], "plan": None}
    title = spec.get("title"); hyp = spec.get("hypothesis")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120: errors.append("titre obligatoire (1 à 120 caractères)")
    if not isinstance(hyp, str) or len(hyp.strip()) < 10: errors.append("hypothèse obligatoire (au moins 10 caractères, préenregistrée)")
    stages = spec.get("stages") or []
    if not isinstance(stages, list) or not stages: errors.append("étapes obligatoires"); stages = []
    for st in stages:
        if st not in SUPPORTED_STAGES:
            needs.append({"stage": st, "why": f"besoin d'implémentation : aucun runner worker pour « {NEEDS_IMPL.get(st, st)} »"})
    stages = [x for x in SUPPORTED_STAGES if x in stages]
    kinds = _kinds()
    for st in stages:
        if STAGE_KIND[st] not in kinds: needs.append({"stage": st, "why": f"runner {STAGE_KIND[st]} absent du worker"})
    if "paired" in stages and not ("train" in stages or isinstance(spec.get("candidate"), dict)):
        errors.append("évaluation appariée : étape « train » ou candidat {sha} requis")
    if "confirm" in stages and "paired" not in stages: errors.append("confirmation indépendante : étape « paired » requise")
    if "pilot" in stages and "train" not in stages: errors.append("pilote : étape « train » requise")
    if "smoke" not in stages: errors.append("smoke test moteur obligatoire avant toute campagne")
    if not any(x in stages for x in ("collect", "paired")): errors.append("au moins une étape de mesure (collect ou paired) requise")
    # --- versions : au moins une approuvee ; version imposee = approuvee
    approved = [r["id"] for r in s.q("SELECT id FROM versions WHERE status='approved' ORDER BY created DESC")]
    version = spec.get("version", "latest")
    if not approved: errors.append("aucune version approuvée disponible")
    elif version != "latest" and version not in approved: errors.append(f"version {version} non approuvée")
    # --- references (baseline, init exacte, candidat) + compatibilite checkpoint
    arts = []; baseline = _agent(s, spec.get("baseline"), "référence (baseline)", errors, arts) if spec.get("baseline") is not None else errors.append("référence (baseline) obligatoire")
    candidate = _agent(s, spec["candidate"], "candidat", errors, arts) if isinstance(spec.get("candidate"), dict) else None
    tr = spec.get("train") or {}; init = None
    if not isinstance(tr, dict): errors.append("train : objet attendu"); tr = {}
    if tr.get("init") is not None:
        init = _agent(s, tr["init"], "entrée exacte de l'entraînement (init)", errors, arts)
        if init in ("teacher", "random"): errors.append("init : un checkpoint {sha} est requis (entrée exacte)"); init = None
    keys = COMPAT_FOR["checkpoint"]; cands = approved if version == "latest" else [version]
    for label, sha, compat in arts:
        if not compat: warns.append(f"{label} : compatibilité du checkpoint {sha[:12]} inconnue (vérifiée à l'attribution)"); continue
        ok = False
        for vid in cands:
            vc = s.version_compat(vid) or {}; eq = vc.get("_equiv", {})
            if all(compat.get(k) == vc.get(k) or compat.get(k) in eq.get(k, []) for k in keys): ok = True; break
        if not ok: errors.append(f"{label} : aucune version approuvée compatible (clés {keys})")
    # --- parametres d'evaluation et d'entrainement (bornes de la console)
    ev = spec.get("eval") or {}; evp = {}
    if not isinstance(ev, dict): ev = {}; errors.append("eval : objet attendu")
    for f in EVAL:
        k = f["key"]
        if k in ("seed0", "trace"): continue
        v = ev.get(k, f.get("default"))
        try:
            if "options" in f:
                if v not in f["options"]: raise ValueError(f"{f['label']} : option inconnue")
            elif f.get("type") == "bots":
                if not isinstance(v, str) or not re.fullmatch(r"[0-9]{1,3}(?: *, *[0-9]{1,3}){0,7}", v): raise ValueError("bots : 1 à 8 valeurs")
                v = ",".join(str(int(x)) for x in v.split(","))
            else: v = number(v, f)
            evp[k] = v
        except ValueError as e: errors.append(str(e))
    games_per_shard = evp["per"] * len(evp["difficulties"].split(",")) * MAPS_N[evp["maps"]] if {"per", "maps", "difficulties"} <= set(evp) else 0
    trp = {}
    if "train" in stages:
        for k in ("updates", "envs", "T", "lr", "ent", "seed", "ckpt_every", "stage0"):
            f = _field(PPO, k)
            try: trp[k] = number(tr.get(k, f["default"]), f)
            except ValueError as e: errors.append(str(e))
        if tr.get("device", "prefer") not in ("prefer", "cpu", "cuda"): errors.append("train.device : prefer | cpu | cuda")
    obs = spec.get("obs", "v2")
    if obs not in ("v2", "v3"): errors.append("obs : v2 | v3")
    # --- graines : blocs disjoints par shard, et disjoints des autres campagnes
    seeds = spec.get("seeds") or {}; shards = {}
    if not isinstance(seeds, dict) or type(seeds.get("base")) is not int or seeds["base"] < 0: errors.append("seeds.base (entier >= 0) obligatoire"); seeds = {"base": 0}
    for st in ("collect", "paired", "confirm"):
        if st in stages:
            n = seeds.get(st, 2)
            if type(n) is not int or not 1 <= n <= MAX_SHARDS: errors.append(f"seeds.{st} : nombre de shards entre 1 et {MAX_SHARDS}"); n = 1
            shards[st] = n
    ranges = []; cur = seeds.get("base", 0)
    for st in ("collect", "paired", "confirm"):
        for i in range(shards.get(st, 0)):
            ranges.append({"stage": st, "shard": i, "seed0": cur, "lo": cur + 1, "hi": cur + games_per_shard}); cur += games_per_shard
    if ranges and ranges[-1]["hi"] > SEED_MAX: errors.append(f"graines au-delà de {SEED_MAX}")
    for c in s.q("SELECT id, plan FROM campaigns WHERE status NOT IN ('annulee')"):
        for r in (L(c["plan"], {}) or {}).get("seed_ranges", []):
            if any(r["lo"] <= x["hi"] and x["lo"] <= r["hi"] for x in ranges):
                errors.append(f"graines {r['lo']}-{r['hi']} déjà utilisées par la campagne {c['id']} : réutilisez ses résultats ou étendez sur de nouvelles graines"); break
    # --- criteres preenregistres
    stop = spec.get("stop"); promo = spec.get("promotion")
    if not isinstance(stop, dict) or type(stop.get("max_failed_shards")) is not int or stop["max_failed_shards"] < 0 or not isinstance(stop.get("max_hours"), (int, float)) or stop["max_hours"] <= 0:
        errors.append("critères d'arrêt obligatoires : stop = {max_failed_shards: entier >= 0, max_hours: > 0}")
    if not isinstance(promo, dict) or not isinstance(promo.get("alpha"), (int, float)) or not 0 < promo["alpha"] <= 0.2 or type(promo.get("min_net_wins")) is not int or promo["min_net_wins"] < 1:
        errors.append("critères de promotion obligatoires : promotion = {alpha: ]0 ; 0,2], min_net_wins: entier >= 1}")
    par = spec.get("max_parallel", 4)
    if type(par) is not int or not 1 <= par <= MAX_PARALLEL: errors.append(f"max_parallel entre 1 et {MAX_PARALLEL}"); par = 4
    prio = spec.get("priority", 0)
    if not isinstance(prio, (int, float)) or not -20 <= prio <= 50: errors.append("priorité entre -20 et 50"); prio = 0
    if errors or needs: return {"ok": False, "errors": errors, "needs_implementation": needs, "warnings": warns, "plan": None}
    # --- plan (DAG) + cout
    env = {"OFSI_OBS": obs}; ram = lambda envs: math.ceil(2 + 0.45 * envs)
    ev_params = {**{k: evp[k] for k in ("maps", "difficulties", "per", "bots", "envs", "max_steps")}, "sample": True}
    tasks = []; base_prio = float(prio)
    def T(stage, i, kind, params, unit, cost, deps, **kw):
        tid = f"{cid}.{stage}" + (f".{i:02d}" if i is not None else ""); tasks.append({"id": tid, "name": f"{title.strip()[:60]} · {stage}" + (f" {i + 1}" if i is not None else ""),
            "kind": kind, "params": params, "unit": unit, "est_cost": cost, "deps": deps, "version": version, "env": {} if kind == "selftest" else env,
            "priority": base_prio + (EVAL_PRIORITY_BONUS if kind in ("eval", "paired_eval") else 0), "held": kind != "selftest", "stage": stage, **kw}); return tid
    smoke = T("smoke", None, "selftest", {}, "seconds", 60, [])
    trq = {"gpu": {"prefer": "prefer", "cpu": False, "cuda": True}[tr.get("device", "prefer")], "ram_gb": ram(trp.get("envs", 1))}
    trparams = {**trp, "real": True, **({"device": tr["device"]} if tr.get("device") in ("cpu", "cuda") else {})}
    init_from = {"sha": init["sha"]} if init else None; cn = "checkpoint" if init else ""
    pilot = train = None
    if "pilot" in stages:
        pu = min(int(tr.get("pilot_updates", 2)), 5, trp["updates"])
        pilot = T("pilot", None, "ppo_train", {**trparams, "updates": pu}, "decisions", pu * trp["envs"] * trp["T"], [smoke], init_from=init_from, compat_need=cn, req=trq)
    if "train" in stages:
        train = T("train", None, "ppo_train", trparams, "decisions", trp["updates"] * trp["envs"] * trp["T"], [smoke] + ([pilot] if pilot else []), init_from=init_from, compat_need=cn, req=trq)
    cand = {"from_task": train} if train else candidate
    for r in ranges:
        p = {**ev_params, "seed0": r["seed0"]}
        if r["stage"] == "collect": tid = T("collect", r["shard"], "eval", {**p, "agent": baseline}, "games", games_per_shard, [smoke], compat_need="checkpoint", req={"gpu": False, "ram_gb": ram(evp["envs"])})
        else: tid = T(r["stage"], r["shard"], "paired_eval", {**p, "agent_a": baseline, "agent_b": cand}, "games", 2 * games_per_shard, [smoke], compat_need="checkpoint", req={"gpu": False, "ram_gb": ram(evp["envs"])})
        r["task"] = tid
    cost = {}
    for t in tasks: cost[t["unit"]] = cost.get(t["unit"], 0) + t["est_cost"]
    budget = spec.get("budget")
    if not isinstance(budget, dict): errors.append("budget obligatoire : {games, decisions, seconds} (unités estimées)")
    else:
        for u, c in cost.items():
            b = budget.get(u)
            if not isinstance(b, (int, float)) or b <= 0: errors.append(f"budget.{u} manquant (coût estimé {c:g})")
            elif c > b: errors.append(f"coût estimé {c:g} {u} > budget déclaré {b:g}")
            elif b > CAPS[u]: errors.append(f"budget.{u} {b:g} > plafond global {CAPS[u]:g}")
    # verrou PPO : une optimisation deja en cours sur le meme checkpoint d'entree (informatif ici, applique au tick)
    if init:
        busy = [r["id"] for r in s.q("SELECT id, init_from FROM tasks WHERE kind='ppo_train' AND status NOT IN ('succeeded','failed','cancelled','held')") if (L(r["init_from"], {}) or {}).get("sha") == init["sha"]]
        if busy: warns.append(f"optimisation PPO déjà active sur ce checkpoint ({', '.join(busy[:3])}) : l'entraînement attendra sa fin")
    online = s.q1("SELECT COUNT(*) n FROM workers WHERE revoked=0 AND online=1")["n"]
    if not online: warns.append("aucune machine en ligne : la campagne attendra l'arrivée d'un PC")
    nodes = [{"id": t["id"], "stage": t["stage"], "kind": t["kind"], "deps": t["deps"] + ([t["init_from"] and "sha:" + t["init_from"]["sha"][:12]] if t.get("init_from") else []), "unit": t["unit"], "est_cost": t["est_cost"]} for t in tasks]
    aggs = [{"id": f"{cid}.aggregate.{st}", "stage": "aggregate", "kind": "coordinateur", "deps": [r["task"] for r in ranges if r["stage"] == st]} for st in ("collect", "paired", "confirm") if st in shards]
    plan = {"id": cid, "fingerprint": fp, "tasks": tasks, "nodes": nodes + aggs, "cost": cost, "seed_ranges": ranges, "games_per_shard": games_per_shard,
            "stop": stop, "promotion": promo, "max_parallel": par, "base_priority": base_prio, "init_sha": init["sha"] if init else ""}
    return {"ok": not errors, "errors": errors, "needs_implementation": [], "warnings": warns, "plan": plan}


def create(app, spec):
    s = app.store; v = validate(s, spec)
    if not v["ok"]: return v
    p = v["plan"]; tasks = [{k: x for k, x in t.items() if k != "stage"} for t in p["tasks"]]
    with s.tx() as db:      # la campagne est enregistree AVANT les taches : la contrainte UNIQUE(fingerprint) empeche deux soumissions concurrentes
        db.execute("INSERT INTO campaigns(id,fingerprint,title,created,updated,status,spec,plan,state) VALUES(?,?,?,?,?,?,?,?,?)",
                   (p["id"], p["fingerprint"], spec["title"].strip(), time.time(), time.time(), "active", J(spec), J(p), J({"retries": {}, "aggregates": {}})))
        s.event(db, "campaign_created", experiment=p["id"], cost=p["cost"], tasks=len(tasks))
    out = app.planner.submit({"experiment": {"id": p["id"], "title": spec["title"].strip(), "hypothesis": spec["hypothesis"].strip(), "priority": 0,
                                             "meta": {"campaign": p["id"], "stop": p["stop"], "promotion": p["promotion"]}}, "tasks": tasks})
    tick_one(app, p["id"])
    return {**v, "created": out["created"], "duplicates": out["duplicates"], "id": p["id"]}


# =====================================================================  agregations (coordinateur) et statistiques
def mcnemar(b, c):
    n = b + c
    if n == 0: return 1.0
    k = min(b, c); return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def wilson(k, n, z=1.96):
    if not n: return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return [round(c - h, 4), round(c + h, 4)]


def aggregate(plan, rows, stage):
    """Agregation VERIFIEE : tous les shards reussis, nombre de parties attendu, graines disjointes. Sinon None + raison."""
    rs = [r for r in plan["seed_ranges"] if r["stage"] == stage]; got = {t["id"]: t for t in rows}
    if any(got.get(r["task"], {}).get("status") != "succeeded" for r in rs): return None, "shards non tous réussis"
    seen = set()
    for r in rs:
        key = (r["lo"], r["hi"])
        if key in seen: return None, "graines dupliquées"
        seen.add(key)
    res = [L(got[r["task"]]["result"], {}) or {} for r in rs]
    if any(x.get("n") != plan["games_per_shard"] for x in res): return None, "nombre de parties différent de l'attendu (shard incomplet)"
    if stage == "collect":
        n = sum(x["n"] for x in res); k = sum(x.get("wins", 0) for x in res)
        return {"n": n, "wins": k, "winrate": round(k / n, 4) if n else None, "ci95": wilson(k, n), "shards": len(rs)}, ""
    b = sum(x.get("b_only", 0) for x in res); c = sum(x.get("a_only", 0) for x in res); n = sum(x["n"] for x in res)
    return {"n": n, "a_wins": sum(x.get("a_wins", 0) for x in res), "b_wins": sum(x.get("b_wins", 0) for x in res), "b_only": b, "a_only": c,
            "net_wins": b - c, "p": mcnemar(b, c), "shards": len(rs)}, ""


def _passes(agg, promo): return agg["net_wins"] >= promo["min_net_wins"] and agg["p"] < promo["alpha"]


# =====================================================================  replanification bornee
def _free_workers(s, now):
    """Capacite libre en TACHES (emplacements restants) : une machine a N emplacements dont k sont pris compte N-k (jamais 0 tant qu'un emplacement est libre)."""
    act = {}
    for r in s.q("SELECT lease_worker FROM tasks WHERE status IN ('leased','running','suspending')"): act[r["lease_worker"]] = act.get(r["lease_worker"], 0) + 1
    return sum(SL.free_slots(SL.worker_slots(L(w["hw"], {}) or {}, L(w["limits"], {}) or {}, w["agent"]), act.get(w["id"], 0))
               for w in s.q("SELECT id, paused, quarantine_until, last_seen, online, command, hw, limits, agent FROM workers WHERE revoked=0")
               if w["online"] and (w["last_seen"] or 0) > now - 90 and not w["paused"] and (w["quarantine_until"] or 0) <= now and not w["command"])


def _set(s, cid, status=None, state=None, ev=None, **data):
    with s.tx() as db:
        if status: db.execute("UPDATE campaigns SET status=? WHERE id=?", (status, cid))
        if state is not None: db.execute("UPDATE campaigns SET state=?, updated=? WHERE id=?", (J(state), time.time(), cid))
        if ev: s.event(db, ev, "warning" if ev in ("campaign_stopped",) else "info", experiment=cid, **data)


def _cancel_rest(app, rows, why):
    for t in rows:
        if t["status"] not in TERMINAL: app.planner.control_task(t["id"], "cancel", why=why)


def tick_one(app, cid, now=None):
    s, pl = app.store, app.planner; now = now or time.time(); _ensure(s)
    c = s.q1("SELECT * FROM campaigns WHERE id=?", (cid,))
    if not c or c["status"] != "active": return {"id": cid, "skipped": True}
    plan, st = L(c["plan"], {}), L(c["state"], {}) or {}; st.setdefault("retries", {}); st.setdefault("aggregates", {}); acts = []
    rows = lambda: s.q("SELECT id,kind,status,result,init_from,created,updated,priority,attempts FROM tasks WHERE experiment_id=?", (cid,))
    stage = lambda tid: tid[len(cid) + 1:].split(".")[0]
    R = rows()
    # 1. criteres d'arret preenregistres
    shard_failed = [t for t in R if stage(t["id"]) in ("collect", "paired", "confirm") and t["status"] == "failed" and st["retries"].get(t["id"], 0) >= MAX_SHARD_RETRIES]
    core_failed = [t for t in R if stage(t["id"]) in ("smoke", "pilot", "train") and t["status"] in ("failed", "cancelled")]
    why = None
    if len(shard_failed) > plan["stop"]["max_failed_shards"]: why = f"{len(shard_failed)} {'shard' if len(shard_failed) == 1 else 'shards'} en échec définitif > {plan['stop']['max_failed_shards']}"
    elif now - c["created"] > plan["stop"]["max_hours"] * 3600: why = f"durée maximale {plan['stop']['max_hours']} h dépassée"
    elif core_failed: why = f"étape {stage(core_failed[0]['id'])} en échec ({core_failed[0]['status']}) : intervention requise"
    if why:
        _cancel_rest(app, R, f"campagne arrêtée : {why}"); st["stopped"] = why; _set(s, cid, "arretee", st, "campaign_stopped", why=why); return {"id": cid, "stopped": why}
    # 2. shard echoue : nouvelle tentative, MEME tache donc MEME graine (plafonnee)
    for t in R:
        if stage(t["id"]) in ("collect", "paired", "confirm") and t["status"] == "failed" and st["retries"].get(t["id"], 0) < MAX_SHARD_RETRIES:
            pl.control_task(t["id"], "resume", why="campagne : nouvelle tentative du shard (même graine)"); st["retries"][t["id"]] = st["retries"].get(t["id"], 0) + 1; acts.append(("retry", t["id"]))
    R = rows(); by = {t["id"]: t for t in R}
    # 3. verrou PPO : une seule optimisation non terminee par checkpoint d'entree (toutes campagnes et taches manuelles confondues)
    for name in ("pilot", "train"):
        tid = f"{cid}.{name}"; t = by.get(tid)
        if not t or t["status"] != "held": continue
        if name == "train" and f"{cid}.pilot" in by and by[f"{cid}.pilot"]["status"] != "succeeded": continue
        key = (L(t["init_from"], {}) or {}).get("sha")
        if key and any((L(o["init_from"], {}) or {}).get("sha") == key for o in s.q("SELECT id, init_from FROM tasks WHERE kind='ppo_train' AND id<>? AND status NOT IN ('succeeded','failed','cancelled','held')", (tid,))):
            acts.append(("ppo_lock_wait", tid)); continue
        pl.control_task(tid, "resume", why="campagne : optimisation PPO libérée (aucune autre sur ce checkpoint)"); acts.append(("release", tid)); break
    # 4. agregations verifiees + porte de confirmation (criteres preenregistres)
    R = rows(); by = {t["id"]: t for t in R}
    for sg in ("collect", "paired", "confirm"):
        if sg in st["aggregates"] or not any(r["stage"] == sg for r in plan["seed_ranges"]): continue
        agg, _ = aggregate(plan, R, sg)
        if agg: st["aggregates"][sg] = agg; acts.append(("aggregate", sg)); _set(s, cid, ev="campaign_aggregate", stage=sg, result=agg)
    has_conf = any(r["stage"] == "confirm" for r in plan["seed_ranges"])
    if "paired" in st["aggregates"] and "gate" not in st:
        st["gate"] = "ouverte" if _passes(st["aggregates"]["paired"], plan["promotion"]) else "fermee"
        if st["gate"] == "fermee":
            _cancel_rest(app, [t for t in R if stage(t["id"]) == "confirm"], "critères de promotion non atteints")
    # 5. shards : liberation bornee par les PC libres (arrivee d'un PC -> plus de shards) et max_parallel
    active = sum(1 for t in R if stage(t["id"]) in ("collect", "paired", "confirm") and t["status"] in ("waiting", "ready", "leased", "running", "suspending"))
    cap = min(plan["max_parallel"], max(1, _free_workers(s, now) + active))
    trained = f"{cid}.train" not in by or by[f"{cid}.train"]["status"] == "succeeded"
    for r in plan["seed_ranges"]:
        if active >= cap: break
        t = by.get(r["task"])
        if not t or t["status"] != "held": continue
        if r["stage"] in ("paired", "confirm") and not trained: continue
        if r["stage"] == "confirm" and st.get("gate") != "ouverte": continue
        pl.control_task(r["task"], "resume", why=f"campagne : shard libéré ({active + 1}/{cap})"); active += 1; acts.append(("release", r["task"]))
    # 6. anti-famine bornee : +1 de priorite par heure d'attente en file prete, plafonne
    for t in s.q("SELECT id, kind, updated, priority FROM tasks WHERE experiment_id=? AND status='ready'", (cid,)):
        base = plan["base_priority"] + (EVAL_PRIORITY_BONUS if t["kind"] in ("eval", "paired_eval") else 0)
        want = base + min(AGING_MAX, int((now - (t["updated"] or now)) // 3600))
        if want > t["priority"]: pl.control_task(t["id"], "priority", want, why="campagne : anti-famine"); acts.append(("aging", t["id"]))
    # 7. fin de campagne
    R = rows(); status = None
    if all(t["status"] in TERMINAL for t in R):
        if has_conf and st.get("gate") == "ouverte":
            st["verdict"] = "confirmation incomplète (shards manquants) : non promouvable"
            if "confirm" in st["aggregates"]: st["verdict"] = "confirmée : candidate à la promotion manuelle (/api/v1/promote)" if _passes(st["aggregates"]["confirm"], plan["promotion"]) else "non confirmée sur graines indépendantes"
        elif st.get("gate") == "fermee": st["verdict"] = "critères de promotion non atteints (résultat négatif conservé)"
        elif "paired" in st["aggregates"]: st["verdict"] = "critères atteints, sans confirmation indépendante prévue : non promouvable en l'état"
        else: st["verdict"] = "mesures terminées" if st["aggregates"] else "terminée sans agrégation valide"
        status = "terminee"
    st["last_tick"] = now; st["last_actions"] = acts[-20:]
    _set(s, cid, status, st, "campaign_finished" if status else None, verdict=st.get("verdict"))
    return {"id": cid, "actions": acts, "status": status or "active"}


def tick(app):
    _ensure(app.store)
    return [tick_one(app, c["id"]) for c in app.store.q("SELECT id FROM campaigns WHERE status='active' ORDER BY created")]


def on_complete(app, task_id, body):
    _ensure(app.store); cid = (task_id or "").split(".")[0]
    if cid.startswith("camp_") or app.store.q1("SELECT 1 FROM campaigns WHERE id=?", (cid,)): tick_one(app, cid)


# =====================================================================  lecture
def detail(s, cid):
    _ensure(s); c = s.q1("SELECT * FROM campaigns WHERE id=?", (cid,))
    if not c: raise ValueError("campagne inconnue")
    plan = L(c["plan"], {}); rows = {t["id"]: t for t in s.q("SELECT id,name,kind,status,reason,attempts,priority,result FROM tasks WHERE experiment_id=?", (cid,))}
    stages = {}
    for n in plan["nodes"]:
        t = rows.get(n["id"]); sg = stages.setdefault(n["stage"], {"stage": n["stage"], "tasks": [], "counts": {}})
        stt = t["status"] if t else ("calculee" if n["stage"] == "aggregate" else "absente")
        sg["counts"][stt] = sg["counts"].get(stt, 0) + 1
        sg["tasks"].append({**n, "status": stt, "reason": t["reason"] if t else "", "attempts": t["attempts"] if t else 0, "summary": (L(t["result"], {}) or {}).get("summary", "") if t else ""})
    return {"id": cid, "title": c["title"], "status": c["status"], "created": c["created"], "updated": c["updated"], "spec": L(c["spec"], {}),
            "cost": plan["cost"], "stop": plan["stop"], "promotion": plan["promotion"], "seed_ranges": plan["seed_ranges"], "stages": list(stages.values()), "state": L(c["state"], {})}


def listing(s):
    _ensure(s); out = []
    for c in s.q("SELECT id,title,status,created,updated,plan,state FROM campaigns ORDER BY created DESC LIMIT 200"):
        plan = L(c["plan"], {}); n = s.q("SELECT status, COUNT(*) n FROM tasks WHERE experiment_id=? GROUP BY status", (c["id"],))
        out.append({"id": c["id"], "title": c["title"], "status": c["status"], "created": c["created"], "updated": c["updated"], "cost": plan.get("cost"),
                    "tasks": {r["status"]: r["n"] for r in n}, "verdict": (L(c["state"], {}) or {}).get("verdict")})
    return out


def next_free_seed(s):
    _ensure(s); hi = 0
    for c in s.q("SELECT plan FROM campaigns WHERE status<>'annulee'"):
        for r in (L(c["plan"], {}) or {}).get("seed_ranges", []): hi = max(hi, r["hi"])
    return max(3_000_000, hi + 1)


# =====================================================================  routes
def _r_list(app, req): return 200, {"campaigns": listing(app.store)}
def _r_model(app, req):
    return 200, {"stages": list(SUPPORTED_STAGES), "kinds": STAGE_KIND, "needs_implementation": NEEDS_IMPL, "caps": CAPS, "max_shards": MAX_SHARDS,
                 "max_parallel": MAX_PARALLEL, "next_free_seed": next_free_seed(app.store), "eval_fields": EVAL, "train_fields": PPO,
                 "checkpoints": app.store.q("SELECT sha,name,task_id FROM artifacts WHERE kind='checkpoint' ORDER BY created DESC LIMIT 50")}
def _r_get(app, req): return 200, detail(app.store, req["match"].group(1))
def _r_preview(app, req):
    v = validate(app.store, req["body"])
    if v["plan"]: v["plan"] = {k: x for k, x in v["plan"].items() if k != "tasks"}
    return 200, v
def _r_create(app, req):
    v = create(app, req["body"])
    if not v["ok"]: return (409 if v.get("duplicate") else 400), {"error": "; ".join(v["errors"] + [n["why"] for n in v["needs_implementation"]]), **v}
    return 200, {"id": v["id"], "created": v["created"], "duplicates": v["duplicates"], "warnings": v["warnings"]}
def _r_cancel(app, req):
    cid = req["match"].group(1); c = app.store.q1("SELECT status FROM campaigns WHERE id=?", (cid,))
    if not c: raise ValueError("campagne inconnue")
    _cancel_rest(app, app.store.q("SELECT id,status FROM tasks WHERE experiment_id=?", (cid,)), "campagne annulée")
    _set(app.store, cid, "annulee", None, "campaign_cancelled"); return 200, {"ok": True}
def _r_tick(app, req): return 200, {"campaigns": tick(app)}


ROUTES = [("GET", r"/api/v1/x/campaigns", _r_list), ("GET", r"/api/v1/x/campaigns/model", _r_model), ("GET", r"/api/v1/x/campaigns/([\w-]+)", _r_get),
          ("POST", r"/api/v1/x/campaigns/preview", _r_preview), ("POST", r"/api/v1/x/campaigns/tick", _r_tick),
          ("POST", r"/api/v1/x/campaigns/([\w-]+)/cancel", _r_cancel), ("POST", r"/api/v1/x/campaigns", _r_create)]
PAGE = {"key": "campagnes", "label": "Campagnes", "icon": "flask", "module": "pages/campaigns.js", "short": "g c"}
