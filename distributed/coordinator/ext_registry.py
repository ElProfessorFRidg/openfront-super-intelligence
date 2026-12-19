"""Categorie 05 : registre IMMUABLE des modeles/checkpoints/datasets, lignage, actions de recherche distinctes, Data Lab, export/import verifie.

Immuabilite : tables en ajout seul (declencheurs SQLite qui refusent UPDATE/DELETE). Le noyau d'une entree (hash, parents, tache, version, materiel) est fige a
l'insertion ; ce qui evolue (statut, exposition reelle, evaluations) est soit ajoute en journal (reg_status), soit recalcule en lecture depuis les taches reelles.
Tout ce qui est inconnu est dit « inconnu » (jamais devine). Les actions creent de vraies taches via planner.submit, avec provenance enregistree."""
import base64, hashlib, io, json, math, pathlib, re, time
from ..common.protocol import TERMINAL, COMPAT_FOR
from .store import J, L
from . import manual

SCHEMA = """
CREATE TABLE IF NOT EXISTS reg_entries(seq INTEGER PRIMARY KEY AUTOINCREMENT, sha TEXT UNIQUE NOT NULL, kind TEXT, name TEXT, parents TEXT, parent_state TEXT, task_id TEXT, created REAL, data TEXT);
CREATE TABLE IF NOT EXISTS reg_status(seq INTEGER PRIMARY KEY AUTOINCREMENT, sha TEXT, status TEXT, why TEXT, t REAL);
CREATE TABLE IF NOT EXISTS reg_actions(seq INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, action TEXT, source_task TEXT, source_sha TEXT, created_tasks TEXT, provenance TEXT);
CREATE TABLE IF NOT EXISTS reg_transforms(seq INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, source_sha TEXT, output_sha TEXT, transform TEXT, params TEXT);
CREATE TABLE IF NOT EXISTS reg_imports(seq INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, manifest_hash TEXT, sha TEXT, verdict TEXT, detail TEXT);
"""
for _t in ("reg_entries", "reg_status", "reg_actions", "reg_transforms", "reg_imports"):
    SCHEMA += (f"CREATE TRIGGER IF NOT EXISTS {_t}_no_upd BEFORE UPDATE ON {_t} BEGIN SELECT RAISE(ABORT,'registre immuable : modification interdite'); END;"
               f"CREATE TRIGGER IF NOT EXISTS {_t}_no_del BEFORE DELETE ON {_t} BEGIN SELECT RAISE(ABORT,'registre immuable : suppression interdite'); END;")
STATUSES = ("candidat", "valide", "archive", "rejete")
UNKNOWN = "inconnu"
MAP_GROUPS = {"train": 8, "heldout": 4, "train+heldout": 12}
ALL_DIFFS = ["Easy", "Medium", "Hard", "Impossible"]
TRANSFORM_VERSION = "subsample_lines@1"
MAX_TRANSFORM_BYTES = 64 << 20


def _db(app):
    if not getattr(app.store, "_ext_registry_ready", False):      # marque sur l'objet (un id() peut etre reutilise apres destruction)
        with app.store.lock: app.store.db.executescript(SCHEMA)
        app.store._ext_registry_ready = True
    return app.store


def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def hsha(o): return hashlib.sha256(canon(o).encode()).hexdigest()
def task_row(s, tid):
    t = s.q1("SELECT * FROM tasks WHERE id=?", (tid,))
    if not t: return None
    for k in ("params", "req", "init_from", "inputs", "env", "resolved", "result", "deps"): t[k] = L(t.get(k), None)
    return t


# ------------------------------------------------------------------ remplissage depuis artifacts/tasks
def _entry_core(s, a):
    t = task_row(s, a["task_id"]) if a["task_id"] else None
    parents, state = [], "racine (aucun parent déclaré)"
    if not t: state = "inconnu : tâche productrice introuvable"
    elif a["kind"] == "checkpoint":
        res = t["resolved"] or {}
        if res.get("init_sha"): parents = [res["init_sha"]]; state = "parent connu (init_from=%s)" % res.get("init_from", "sha")
        elif t["init_from"]: state = "inconnu : init_from déclaré mais non résolu"
        else: state = "racine (initialisation sans checkpoint)"
    else:
        parents = [i.get("sha") for i in (t["inputs"] or []) if isinstance(i, dict) and i.get("sha")]
        state = "parents connus (entrées de la tâche)" if parents else "racine (aucune entrée déclarée)"
    worker = s.q1("SELECT id,name,hw FROM workers WHERE id=?", (t["lease_worker"] if t and t.get("lease_worker") else a["worker"],)) if (t or a["worker"]) else None
    resolved = (t or {}).get("resolved") or {}
    ver = resolved.get("version"); vm = s.version_compat(ver) if ver else None
    vrow = s.q1("SELECT commit_sha,bundle_sha FROM versions WHERE id=?", (ver,)) if ver else None
    return parents, state, {
        "sha": a["sha"], "kind": a["kind"], "size": a["size"], "name": a["name"], "artifact_created": a["created"],
        "artifact_compat": L(a["compat"], {}) or UNKNOWN, "artifact_meta": L(a["meta"], {}),
        "task": ({"id": t["id"], "kind": t["kind"], "name": t["name"], "experiment": t["experiment_id"], "params": t["params"], "env": t["env"], "req": t["req"],
                  "init_from": t["init_from"], "inputs": t["inputs"], "attempts": t["attempts"], "unit": t["unit"]} if t else UNKNOWN),
        "code": ({"version": ver, "commit": vrow["commit_sha"], "bundle_sha": vrow["bundle_sha"], "compat": {k: v for k, v in (vm or {}).items() if k != "_equiv"}} if vrow else UNKNOWN),
        "hardware": ({"worker": worker["name"], "id": worker["id"], "hw": L(worker["hw"], {})} if worker else UNKNOWN)}


def sync(app):
    s = _db(app); n = 0
    for a in s.q("SELECT * FROM artifacts WHERE kind IN ('checkpoint','dataset') AND sha NOT IN (SELECT sha FROM reg_entries) ORDER BY created"):
        parents, state, core = _entry_core(s, a)
        with s.tx() as db:
            db.execute("INSERT OR IGNORE INTO reg_entries(sha,kind,name,parents,parent_state,task_id,created,data) VALUES(?,?,?,?,?,?,?,?)",
                       (a["sha"], a["kind"], a["name"], J(parents), state, a["task_id"], time.time(), J(core)))
        n += 1
    return n


def _status(s, sha):
    r = s.q1("SELECT status,why,t FROM reg_status WHERE sha=? ORDER BY seq DESC LIMIT 1", (sha,))
    return r or {"status": "candidat", "why": "statut initial (aucune décision enregistrée)", "t": None}


def _entry(s, e, full=False):
    d = L(e["data"], {}); out = {"sha": e["sha"], "kind": e["kind"], "name": e["name"], "parents": L(e["parents"], []), "parent_state": e["parent_state"], "task_id": e["task_id"],
                                 "registered": e["created"], "provenance": d.get("provenance"), "status": _status(s, e["sha"]), "size": d.get("size"), "code": d.get("code"), "hardware": d.get("hardware"),
                                 "task_kind": (d.get("task") or {}).get("kind") if isinstance(d.get("task"), dict) else UNKNOWN}
    if full: out["frozen"] = d; out["exposure"] = exposure(s, e["sha"]); out["children"] = [c["sha"] for c in s.q("SELECT sha,parents FROM reg_entries") if e["sha"] in L(c["parents"], [])]; out["status_history"] = s.q("SELECT status,why,t FROM reg_status WHERE sha=? ORDER BY seq", (e["sha"],))
    return out


# ------------------------------------------------------------------ exposition reelle
def _agent_sha(s, ref):
    if isinstance(ref, dict):
        if ref.get("sha"): return ref["sha"]
        if ref.get("from_task"):
            r = s.q1("SELECT checkpoint_sha FROM tasks WHERE id=?", (ref["from_task"],)); return (r or {}).get("checkpoint_sha") or None
    return ref if isinstance(ref, str) else None


def _eval_rows(s):
    return [t for t in (task_row(s, r["id"]) for r in s.q("SELECT id FROM tasks WHERE kind IN ('eval','paired_eval')"))]


def exposure(s, sha):
    """Exposition REELLE : parametres du ou des entrainements en amont + evaluations effectivement jouees (cartes, bots, difficultes, professeur). Absent = inconnu."""
    chain, seen, cur = [], set(), [sha]
    while cur:
        x = cur.pop(0)
        if x in seen: continue
        seen.add(x); e = s.q1("SELECT task_id,parents FROM reg_entries WHERE sha=?", (x,))
        if not e: continue
        t = task_row(s, e["task_id"]) if e["task_id"] else None
        if t and t["kind"] == "ppo_train":
            p = t["params"] or {}
            chain.append({"sha": x, "task": t["id"], "curriculum_stage0": p.get("stage0", UNKNOWN), "updates": p.get("updates", UNKNOWN), "seed": p.get("seed", UNKNOWN),
                          "cartes": p.get("maps", UNKNOWN + " (curriculum officiel, non journalisé par tâche)"), "bots": p.get("bots", UNKNOWN), "difficultes": p.get("difficulties", UNKNOWN),
                          "professeur": p.get("teacher") or ("ancrage KL sur le checkpoint source (kl_ref=%s)" % p.get("kl_ref") if t.get("init_from") else UNKNOWN),
                          "obs": (t["env"] or {}).get("OFSI_OBS", "v2 (défaut)")})
        cur += L(e["parents"], [])
    evs = []
    for t in _eval_rows(s):
        p = t["params"] or {}
        if sha in {_agent_sha(s, p.get(k)) for k in ("agent", "agent_a", "agent_b")}:
            r = t["result"] if isinstance(t["result"], dict) else {}
            evs.append({"task": t["id"], "kind": t["kind"], "status": t["status"], "cartes": p.get("maps"), "difficultes": p.get("difficulties"), "bots": p.get("bots"),
                        "seed0": p.get("seed0"), "per": p.get("per"), "n": r.get("n"), "wins": r.get("wins", r.get("b_wins"))})
    return {"entrainement_amont": chain or UNKNOWN, "evaluations": evs,
            "cartes_evaluees": sorted({e["cartes"] for e in evs if e["cartes"]}) or UNKNOWN,
            "difficultes_evaluees": sorted({d for e in evs for d in str(e["difficultes"] or "").split(",") if d}) or UNKNOWN,
            "bots_evalues": sorted({b for e in evs for b in str(e["bots"] or "").split(",") if b}) or UNKNOWN}


def lineage(s, sha, depth=12):
    nodes, edges, seen = {}, [], set()
    def add(x):
        e = s.q1("SELECT * FROM reg_entries WHERE sha=?", (x,))
        nodes[x] = {"sha": x, "kind": e["kind"], "name": e["name"], "status": _status(s, x)["status"], "parent_state": e["parent_state"]} if e else {"sha": x, "kind": UNKNOWN, "name": UNKNOWN, "absent": True}
        return e
    up = [(sha, 0)]
    while up:
        x, d = up.pop(0)
        if x in seen or d > depth: continue
        seen.add(x); e = add(x)
        for p in (L(e["parents"], []) if e else []): edges.append({"from": p, "to": x}); up.append((p, d + 1))
    allr = s.q("SELECT sha,parents FROM reg_entries"); down = [sha]; seen2 = {sha}
    while down:
        x = down.pop(0)
        for c in allr:
            if x in L(c["parents"], []) and (x, c["sha"]) not in {(e["from"], e["to"]) for e in edges}:
                add(c["sha"]); edges.append({"from": x, "to": c["sha"]})
                if c["sha"] not in seen2: seen2.add(c["sha"]); down.append(c["sha"])
    for tr in s.q("SELECT source_sha,output_sha,transform FROM reg_transforms"):
        if tr["source_sha"] in nodes or tr["output_sha"] in nodes: add(tr["output_sha"]); add(tr["source_sha"])
    return {"root": sha, "nodes": list(nodes.values()), "edges": edges}


# ------------------------------------------------------------------ graines / paires d'evaluation
def _nmaps(p): return MAP_GROUPS.get(p.get("maps"), 0)
def _span(p): return max(1, int(p.get("per", 1)) * max(1, len(str(p.get("difficulties", "Medium")).split(","))) * max(1, _nmaps(p)) * max(1, len(str(p.get("bots", "12")).split(","))))
def _range(p): return (int(p.get("seed0", 0)), int(p.get("seed0", 0)) + _span(p))
def _overlap(a, b): return a[0] < b[1] and b[0] < a[1]
def _cfg(p): return (p.get("maps"), p.get("difficulties"), str(p.get("bots")), p.get("per"))
def _agents(s, p): return tuple(sorted(str(_agent_sha(s, p.get(k)) or p.get(k)) for k in ("agent", "agent_a", "agent_b") if p.get(k) is not None))


def fresh_seed0(s, p):
    top = max([_range(t["params"] or {})[1] for t in _eval_rows(s) if (t["params"] or {}).get("seed0") is not None] + [int(p.get("seed0", 0))])
    seed0 = ((top + 9999) // 10000) * 10000
    if seed0 + _span(p) > 99990000: raise ValueError("Plus de graines libres sous la limite de 99 990 000.")
    return seed0


def seed_conflicts(s, p, ignore=None):
    r = _range(p); ag = _agents(s, p)
    return [t["id"] for t in _eval_rows(s) if t["id"] != ignore and (t["params"] or {}).get("seed0") is not None and _agents(s, t["params"]) == ag
            and _cfg(t["params"]) == _cfg(p) and _overlap(r, _range(t["params"]))]


# ------------------------------------------------------------------ actions
def _copy(t, **over):
    spec = {k: t[k] for k in ("kind", "version", "compat_need", "description", "priority", "value", "est_cost", "unit", "max_attempts")}
    for k in ("params", "req", "inputs", "env"): spec[k] = json.loads(json.dumps(t[k])) if t[k] is not None else ({} if k != "inputs" else [])
    spec["init_from"] = t["init_from"]; spec["deps"] = list(t["deps"] or []); spec["name"] = t["name"]
    spec.update(over); return spec


def _check_compat(s, sha):
    """Refus si aucune version approuvee n'est compatible avec le checkpoint (memes cles que le planificateur)."""
    if not s.artifact_confirmed(sha): raise ValueError(f"Checkpoint {sha[:12]} non confirmé sur le coordinateur (fichier absent) : action refusée.")
    ref = L((s.q1("SELECT compat FROM artifacts WHERE sha=?", (sha,)) or {}).get("compat"), {})
    keys = COMPAT_FOR.get("checkpoint", [])
    if not ref: return "compatibilité du checkpoint inconnue : la version sera choisie au moment du bail"
    for v in s.q("SELECT id FROM versions WHERE status='approved'"):
        vc = s.version_compat(v["id"]); eq = vc.get("_equiv", {})
        if not [k for k in keys if ref.get(k) != vc.get(k) and ref.get(k) not in eq.get(k, [])]: return ""
    raise ValueError("Aucune version approuvée n'est compatible avec ce checkpoint : action refusée.")


def act(app, body):
    s = _db(app); sync(app)
    action = body.get("action"); tid = body.get("task")
    if action not in ("retry", "reproduction", "prolongation", "warm_start", "eval_extension"): raise ValueError("Action inconnue (retry, reproduction, prolongation, warm_start, eval_extension).")
    t = task_row(s, tid) if isinstance(tid, str) else None
    if not t: raise ValueError("Tâche source introuvable.")
    if t["status"] not in TERMINAL: raise ValueError("Attendez la fin de la tâche source.")
    kind, p, note, submit_over, extra = t["kind"], t["params"] or {}, "", {}, {}
    exp = {"id": t["experiment_id"]}
    if action == "retry":
        if t["status"] == "succeeded": raise ValueError("Cette tâche a réussi : un retry n'a pas de sens. Utilisez la reproduction (nouvelles graines) ou l'extension d'évaluation.")
        spec = _copy(t, replica="retry_" + hashlib.sha256(f"{tid}{time.time()}".encode()).hexdigest()[:10], name=t["name"] + " · retry")
    elif action == "reproduction":
        if t["status"] != "succeeded": raise ValueError("Reproduire suppose une tâche réussie (sinon : retry).")
        if kind == "ppo_train":
            seed = body.get("seed", max(int((x["params"] or {}).get("seed", 0)) for x in (task_row(s, r["id"]) for r in s.q("SELECT id FROM tasks WHERE kind='ppo_train' AND experiment_id=?", (t["experiment_id"],)))) + 1)
            if type(seed) is not int or not 0 <= seed <= 4294967295: raise ValueError("Graine invalide.")
            if seed == p.get("seed"): raise ValueError("Une reproduction exige une graine différente.")
            spec = _copy(t, name=t["name"] + " · reproduction"); spec["params"]["seed"] = seed; extra["seed"] = seed
        elif kind in ("eval", "paired_eval"):
            spec = _copy(t, name=t["name"] + " · reproduction"); spec["params"]["seed0"] = body.get("seed0", fresh_seed0(s, spec["params"])); extra["seed0"] = spec["params"]["seed0"]
            if seed_conflicts(s, spec["params"]): raise ValueError("Ces graines ont déjà servi à ces agents avec cette configuration.")
        else: raise ValueError("Ce type de tâche n'a pas de graine : reproduction impossible.")
        if kind == "ppo_train": spec["init_from"] = t["init_from"]
        extra["compare_with"] = tid
    elif action == "prolongation":
        if kind != "ppo_train" or t["status"] != "succeeded" or not t["checkpoint_sha"]: raise ValueError("Prolonger exige un entraînement PPO réussi qui a produit un checkpoint.")
        more = body.get("updates")
        if type(more) is not int or not 1 <= more <= 100000: raise ValueError("Indiquez le nombre de mises à jour supplémentaires (1 à 100000).")
        note = _check_compat(s, t["checkpoint_sha"])
        spec = _copy(t, name=t["name"] + f" · +{more} MAJ", init_from={"sha": t["checkpoint_sha"]}, compat_need="checkpoint", replica="prolong_" + t["checkpoint_sha"][:10])
        spec["params"]["updates"] = more; spec["params"]["value_warmup"] = 0; spec["env"] = t["env"] or {}; extra.update(init_sha=t["checkpoint_sha"], updates=more)
    elif action == "warm_start":
        sha = body.get("sha") or t["checkpoint_sha"]
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha): raise ValueError("Checkpoint source invalide.")
        params = body.get("params")
        if not isinstance(params, dict) or not params: raise ValueError("Un warm-start exige une NOUVELLE configuration (params) : sinon utilisez la prolongation.")
        note = _check_compat(s, sha)
        form = {"preset": "ppo_init", "name": body.get("name") or f"Warm-start depuis {sha[:8]}", "goal": body.get("goal", ""), "experiment": t["experiment_id"],
                "obs": (task_row(s, t["id"])["env"] or {}).get("OFSI_OBS", "v2") if kind == "ppo_train" else body.get("obs", "v2"), "params": {**params, "init": sha}}
        built = manual.task_from_form(form, s); spec = built["tasks"][0]; spec["replica"] = "warm_" + hashlib.sha256(canon(spec["params"]).encode()).hexdigest()[:10]; extra.update(init_sha=sha)
    else:  # eval_extension
        if kind not in ("eval", "paired_eval") or t["status"] != "succeeded": raise ValueError("L'extension d'évaluation part d'une évaluation réussie.")
        spec = _copy(t, name=t["name"] + " · extension"); spec["params"]["seed0"] = body.get("seed0", fresh_seed0(s, spec["params"]))
        conf = seed_conflicts(s, spec["params"])
        if conf: raise ValueError(f"Paires déjà jouées (graines déjà utilisées par {conf[:3]}) : seules de nouvelles graines sont autorisées.")
        extra.update(seed0=spec["params"]["seed0"], pairs_dedup="aucune graine déjà jouée pour ces agents et cette configuration")
    prov = {"action": action, "source_task": tid, "source_sha": t["checkpoint_sha"] or None, "by": "registre", "note": note, **extra, "t": time.time()}
    spec["description"] = f"[{action} de {tid}] " + (spec.get("description") or "")
    out = app.planner.submit({"experiment": exp, "tasks": [spec]}, check_placement=False)
    with s.tx() as db:
        db.execute("INSERT INTO reg_actions(t,action,source_task,source_sha,created_tasks,provenance) VALUES(?,?,?,?,?,?)", (time.time(), action, tid, t["checkpoint_sha"] or None, J(out["created"]), J(prov)))
        s.event(db, "registry_action", task=(out["created"] or [None])[0], experiment=t["experiment_id"], action=action, source=tid)
    return {"ok": True, "action": action, "created": out["created"], "duplicates": out["duplicates"], "provenance": prov,
            "warning": note, **({"compare": f"/api/v1/x/registry/compare?task={out['created'][0]}&with={tid}"} if extra.get("compare_with") and out["created"] else {})}


def compare(s, a, b):
    ta, tb = task_row(s, a), task_row(s, b)
    if not ta or not tb: raise ValueError("Tâche introuvable.")
    ra, rb = ta["result"] if isinstance(ta["result"], dict) else {}, tb["result"] if isinstance(tb["result"], dict) else {}
    diff = {k: {"a": ta["params"].get(k), "b": tb["params"].get(k)} for k in sorted(set(ta["params"]) | set(tb["params"])) if ta["params"].get(k) != tb["params"].get(k)}
    num = {k: {"a": ra[k], "b": rb[k], "delta": rb[k] - ra[k]} for k in sorted(set(ra) & set(rb)) if type(ra[k]) in (int, float) and type(rb[k]) in (int, float)}
    return {"a": {"task": a, "status": ta["status"]}, "b": {"task": b, "status": tb["status"]}, "params_diff": diff, "results": num,
            "note": "Une seule exécution par côté : un écart n'est pas une preuve (cf. promotion appariée) ; les paramètres différents ci-dessus sont les seuls changements."}


# ------------------------------------------------------------------ Data Lab
def quality(app, sha, teacher_min=0.2):
    s = _db(app); sync(app); e = s.q1("SELECT * FROM reg_entries WHERE sha=?", (sha,))
    if not e: raise ValueError("Entrée introuvable.")
    d = L(e["data"], {}); t = d.get("task") if isinstance(d.get("task"), dict) else None; checks = []
    def add(key, ok, detail): checks.append({"check": key, "state": "ok" if ok is True else ("inconnu" if ok is None else "alerte"), "detail": detail})
    add("provenance", None if not t else True, f"produit par la tâche {t['id']} ({t['kind']})" if t else "tâche productrice inconnue")
    path = s.artifact_path(sha)
    if path.is_file():
        h = hashlib.sha256(); n = 0
        with open(path, "rb") as f:
            for c in iter(lambda: f.read(1 << 20), b""): h.update(c); n += len(c)
        add("hash", h.hexdigest() == sha and n == d.get("size"), f"SHA-256 recalculé {'identique' if h.hexdigest() == sha else 'DIFFÉRENT'} ; taille {n} octets")
    else: add("hash", None, "fichier absent du coordinateur (nettoyé ou stocké en privé) : vérification impossible")
    meta = d.get("artifact_meta") or {}; sp = meta.get("splits")
    if isinstance(sp, dict) and sp: add("splits", True, {k: len(v) if isinstance(v, list) else v for k, v in sp.items()})
    else: add("splits", None, "aucun split déclaré dans les métadonnées de l'artefact")
    # fuite train/test : (1) intersection de hashes de parties declares, (2) recouvrement des graines dataset <-> evaluations de modeles entraines dessus
    leaks = []
    if isinstance(sp, dict) and isinstance(sp.get("train"), list) and isinstance(sp.get("test"), list):
        both = set(map(str, sp["train"])) & set(map(str, sp["test"]))
        if both: leaks.append({"type": "hash_de_parties", "n": len(both), "exemples": sorted(both)[:5]})
        add("fuite_hash_splits", not both, f"{len(both)} {'partie' if len(both) == 1 else 'parties'} à la fois en train et en test")
    else: add("fuite_hash_splits", None, "hashes de parties train/test non déclarés")
    seeds = None
    if t and (t["params"] or {}).get("seed0") is not None: seeds = _range({**t["params"], "maps": t["params"].get("maps", "heldout")}) ; seeds = (int(t["params"]["seed0"]), int(t["params"]["seed0"]) + _span({**t["params"], "maps": t["params"].get("maps", "train")}))
    if seeds:
        users = [c["sha"] for c in s.q("SELECT sha,task_id FROM reg_entries WHERE kind='checkpoint'") if (task_row(s, c["task_id"]) or {}).get("inputs") and sha in [i.get("sha") for i in task_row(s, c["task_id"])["inputs"] if isinstance(i, dict)]]
        for et in _eval_rows(s):
            if any(u in {_agent_sha(s, (et["params"] or {}).get(k)) for k in ("agent", "agent_a", "agent_b")} for u in users) and (et["params"] or {}).get("seed0") is not None and _overlap(seeds, _range(et["params"])):
                leaks.append({"type": "graines", "eval": et["id"], "dataset_seeds": list(seeds), "eval_seeds": list(_range(et["params"]))})
        add("fuite_graines", not [l for l in leaks if l["type"] == "graines"], f"graines de collecte {seeds[0]}..{seeds[1]} ; {len([l for l in leaks if l['type'] == 'graines'])} {'recouvrement' if len([l for l in leaks if l['type'] == 'graines']) == 1 else 'recouvrements'} avec des évaluations de modèles entraînés dessus")
    else: add("fuite_graines", None, "graines de collecte non déclarées (seed0 absent des paramètres de la tâche)")
    p = (t or {}).get("params") or {}
    maps, diffs = p.get("maps"), p.get("difficulties")
    add("couverture_cartes", None if not maps else True, f"groupes de cartes : {maps} ({MAP_GROUPS.get(maps, '?')} cartes)" if maps else "cartes non déclarées dans les paramètres")
    if diffs:
        got = [d_ for d_ in str(diffs).split(",") if d_]; miss = [d_ for d_ in ALL_DIFFS if d_ not in got]
        add("couverture_difficultes", not miss, f"couvertes : {got} ; absentes : {miss}")
    else: add("couverture_difficultes", None, "difficultés non déclarées")
    tw = [(task_row(s, r["id"])) for r in s.q("SELECT id FROM tasks WHERE kind='eval' AND status='succeeded'")]
    tw = [x for x in tw if (x["params"] or {}).get("agent") == "teacher" and isinstance(x["result"], dict) and x["result"].get("n")]
    if tw:
        n = sum(x["result"]["n"] for x in tw); w = sum(x["result"].get("wins", 0) for x in tw); rate = w / n
        add("mauvais_professeur", rate >= teacher_min, f"professeur mesuré : {w}/{n} victoires ({rate:.0%}) ; seuil d'alerte {teacher_min:.0%}. Un professeur faible produit un dataset faible.")
    else: add("mauvais_professeur", None, "aucune évaluation du professeur disponible : détecteur inactif")
    return {"sha": sha, "entry": e["name"], "checks": checks, "leaks": leaks, "alertes": sum(c["state"] == "alerte" for c in checks), "inconnus": sum(c["state"] == "inconnu" for c in checks),
            "lineage_transforms": s.q("SELECT t,output_sha,transform,params FROM reg_transforms WHERE source_sha=?", (sha,))}


def transform(app, body):
    s = _db(app); sync(app); sha = body.get("sha"); tr = body.get("transform", "subsample_lines"); prm = body.get("params") or {}
    e = s.q1("SELECT * FROM reg_entries WHERE sha=?", (sha,)) if isinstance(sha, str) else None
    if not e or e["kind"] != "dataset": raise ValueError("Dataset source introuvable.")
    if tr != "subsample_lines": raise ValueError("Transformation inconnue (disponible : subsample_lines = 1 ligne sur k, ou N premières lignes, pour les datasets en lignes de texte).")
    every, first = prm.get("every"), prm.get("first")
    if (every is None) == (first is None) or (every is not None and (type(every) is not int or every < 1)) or (first is not None and (type(first) is not int or first < 1)):
        raise ValueError("Indiquez soit every (entier >= 1), soit first (entier >= 1).")
    path = s.artifact_path(sha)
    if not path.is_file(): raise ValueError("Fichier source absent du coordinateur.")
    if path.stat().st_size > MAX_TRANSFORM_BYTES: raise ValueError("Dataset trop gros pour une transformation sur le coordinateur.")
    try: lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError: raise ValueError("Le dataset n'est pas un fichier texte en lignes : transformation refusée.")
    keep = lines[::every] if every else lines[:first]
    data = "".join(keep).encode(); out_sha = hashlib.sha256(data).hexdigest()
    if out_sha == sha: raise ValueError("La transformation ne change rien : aucun nouvel artefact.")
    meta = {"transform": TRANSFORM_VERSION, "params": prm, "source_sha": sha, "lines_in": len(lines), "lines_out": len(keep)}
    code, msg = s.put_artifact(out_sha, io.BytesIO(data), len(data), "dataset", f"{e['name']}.{TRANSFORM_VERSION}", "registre", e["task_id"], meta=meta)
    if code not in (200, 201): raise ValueError(msg)
    with s.tx() as db:
        db.execute("INSERT OR IGNORE INTO reg_entries(sha,kind,name,parents,parent_state,task_id,created,data) VALUES(?,?,?,?,?,?,?,?)",
                   (out_sha, "dataset", f"{e['name']}.{TRANSFORM_VERSION}", J([sha]), f"transformation {TRANSFORM_VERSION} de {sha[:12]}", e["task_id"], time.time(),
                    J({**L(e["data"], {}), "sha": out_sha, "size": len(data), "name": f"{e['name']}.{TRANSFORM_VERSION}", "artifact_meta": meta, "artifact_created": time.time()})))
        db.execute("INSERT INTO reg_transforms(t,source_sha,output_sha,transform,params) VALUES(?,?,?,?,?)", (time.time(), sha, out_sha, TRANSFORM_VERSION, J(prm)))
    return {"ok": True, "source": sha, "output": out_sha, "transform": TRANSFORM_VERSION, "lines_in": len(lines), "lines_out": len(keep), "note": "la source est intacte ; la sortie est un nouvel artefact"}


# ------------------------------------------------------------------ export / import
def export_manifest(app, sha):
    s = _db(app); sync(app); e = s.q1("SELECT * FROM reg_entries WHERE sha=?", (sha,))
    if not e: raise ValueError("Entrée introuvable.")
    chain, seen, cur = [], set(), [sha]
    while cur:
        x = cur.pop(0)
        r = s.q1("SELECT * FROM reg_entries WHERE sha=?", (x,))
        if x in seen: continue
        seen.add(x)
        if r: chain.append({"sha": x, "kind": r["kind"], "parents": L(r["parents"], []), "parent_state": r["parent_state"], "frozen": L(r["data"], {})}); cur += L(r["parents"], [])
        else: chain.append({"sha": x, "absent": True})
    steps = [{"order": i, "task": c["frozen"]["task"], "code": c["frozen"].get("code"), "produces": c["sha"]} for i, c in enumerate(reversed(chain)) if c.get("frozen") and isinstance(c["frozen"].get("task"), dict)]
    m = {"format": "ofsi-registry-manifest/1", "model": {"sha": sha, "kind": e["kind"], "name": e["name"], "size": L(e["data"], {}).get("size")}, "lineage": chain,
         "recreate": {"steps": steps, "unknown": [c["sha"] for c in chain if c.get("absent")] + [c["sha"] for c in chain if c.get("frozen") and c["frozen"].get("code") == UNKNOWN],
                      "how": "Rejouer chaque étape (paramètres, graines, env, version de code) dans l'ordre ; chaque sortie doit avoir le SHA-256 indiqué."},
         "exposure": exposure(s, sha), "evaluations": exposure(s, sha)["evaluations"], "exported": time.time()}
    m["manifest_hash"] = hsha({k: v for k, v in m.items() if k not in ("manifest_hash", "exported")}); return m


def import_manifest(app, body):
    s = _db(app); sync(app); m = body.get("manifest")
    if not isinstance(m, dict) or m.get("format") != "ofsi-registry-manifest/1": raise ValueError("Manifeste invalide.")
    sha = (m.get("model") or {}).get("sha"); problems = []
    if hsha({k: v for k, v in m.items() if k not in ("manifest_hash", "exported")}) != m.get("manifest_hash"): problems.append("manifest_hash incorrect : manifeste modifié ou corrompu")
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha): problems.append("SHA du modèle invalide"); sha = sha if isinstance(sha, str) else ""
    b64 = body.get("file_b64")
    if b64 and sha and not problems:
        try: raw = base64.b64decode(b64, validate=True)
        except Exception: raw = None; problems.append("file_b64 invalide")
        if raw is not None:
            if hashlib.sha256(raw).hexdigest() != sha: problems.append("le fichier fourni ne correspond pas au SHA-256 du manifeste")
            elif not s.artifact_confirmed(sha):
                code, msg = s.put_artifact(sha, io.BytesIO(raw), len(raw), m["model"].get("kind", "checkpoint"), m["model"].get("name", "importe"), "import", None, meta={"imported": True})
                if code not in (200, 201): problems.append(msg)
    if sha and not problems:
        if not s.artifact_confirmed(sha): problems.append("fichier du modèle absent du coordinateur (fournir file_b64)")
        else:
            h = hashlib.sha256()
            with open(s.artifact_path(sha), "rb") as f:
                for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
            if h.hexdigest() != sha: problems.append("le fichier stocké ne correspond pas au SHA-256")
    verdict = "verifie" if not problems else "refuse"
    if not problems and not s.q1("SELECT 1 FROM reg_entries WHERE sha=?", (sha,)):
        a = s.q1("SELECT * FROM artifacts WHERE sha=?", (sha,))
        with s.tx() as db:
            db.execute("INSERT OR IGNORE INTO reg_entries(sha,kind,name,parents,parent_state,task_id,created,data) VALUES(?,?,?,?,?,?,?,?)",
                       (sha, a["kind"], a["name"], J((m["lineage"][0] if m.get("lineage") else {}).get("parents", [])), "importé (lignage déclaré par le manifeste, non vérifié)", None, time.time(),
                        J({"sha": sha, "kind": a["kind"], "size": a["size"], "name": a["name"], "imported_manifest": m["manifest_hash"], "task": UNKNOWN, "code": UNKNOWN, "hardware": UNKNOWN, "artifact_meta": {}})))
    with s.tx() as db: db.execute("INSERT INTO reg_imports(t,manifest_hash,sha,verdict,detail) VALUES(?,?,?,?,?)", (time.time(), m.get("manifest_hash"), sha, verdict, J(problems)))
    return {"ok": not problems, "verdict": verdict, "problems": problems, "sha": sha}


# ------------------------------------------------------------------ import historique des resultats PUBLIES (branche de resultats)
PUB_PATH = re.compile(r"results/([A-Za-z0-9._-]{1,120})/([A-Za-z0-9._-]{1,120})/(succeeded|failed|cancelled)_([A-Za-z0-9._-]{1,120})\.json")
HEX64, HEX40 = re.compile(r"[a-f0-9]{64}"), re.compile(r"[a-f0-9]{40}")
MAX_PUB_FILE = 2 << 20
MAX_PUB_FILES = 5000
PARTIAL = "importé, provenance partielle"


def _check_published(rel, raw):
    """Valide un fichier publie (`results/<exp>/<tache>/<issue>_<result_id>.json`). Retourne (doc, [problemes]). Aucune hypothese favorable."""
    pr = []; m = PUB_PATH.fullmatch(rel)
    if not m: return None, ["chemin non conforme (attendu results/<experience>/<tache>/<issue>_<result_id>.json)"]
    if len(raw) > MAX_PUB_FILE: return None, ["fichier trop volumineux"]
    try: doc = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError): return None, ["JSON invalide"]
    if not isinstance(doc, dict): return None, ["le document n'est pas un objet JSON"]
    exp, task, outcome, rid = m.groups()
    for k, v in (("experiment", exp), ("task", task), ("outcome", outcome)):
        if doc.get(k) != v: pr.append(f"champ {k} incohérent avec le chemin")
    if str(doc.get("result_id")) != rid: pr.append("result_id incohérent avec le nom du fichier")
    ck = (doc.get("checkpoint") or {}).get("sha256") if isinstance(doc.get("checkpoint"), dict) else None
    if ck not in (None, "") and not (isinstance(ck, str) and HEX64.fullmatch(ck)): pr.append("checkpoint.sha256 invalide")
    rep = doc.get("reproducibility")
    if rep is not None and not isinstance(rep, dict): pr.append("reproducibility invalide")
    elif isinstance(rep, dict):
        cc, ic = rep.get("code_commit"), rep.get("init_checkpoint_sha256")
        if cc not in (None, "") and not (isinstance(cc, str) and HEX40.fullmatch(cc)): pr.append("code_commit invalide")
        if ic not in (None, "") and not (isinstance(ic, str) and HEX64.fullmatch(ic)): pr.append("init_checkpoint_sha256 invalide")
    return (doc if not pr else None), pr


def import_published(app, body):
    """Importe dans le registre les checkpoints decrits par les resultats PUBLIES (dossier local ou clone de la branche de resultats : `dir`, qui contient `results/`).
    Verifications : chemin/identifiants coherents, SHA-256 bien formes, hash du fichier JSON enregistre ; si `files_dir` fournit le fichier du checkpoint (nomme <sha> ou <sha>.*),
    son SHA-256 est recalcule et doit correspondre (sinon refus). Sans fichier : entree acceptee mais marquee « importe, provenance partielle » (lignage, code et materiel
    declares par le fichier public, non verifiables). Les fichiers non conformes sont refuses, jamais corriges. `dry_run` : rien n'est ecrit."""
    s = _db(app); sync(app)
    root = pathlib.Path(str(body.get("dir") or "")).expanduser()
    if not body.get("dir") or not (root / "results").is_dir(): raise ValueError("`dir` doit être un dossier contenant results/ (clone de la branche des résultats).")
    fdir = pathlib.Path(str(body["files_dir"])).expanduser() if body.get("files_dir") else None
    if fdir is not None and not fdir.is_dir(): raise ValueError("`files_dir` n'est pas un dossier.")
    dry = bool(body.get("dry_run")); out = {"imported": [], "refused": [], "already": [], "skipped": []}
    files = sorted(p for p in (root / "results").rglob("*.json") if not p.is_symlink() and p.is_file())
    if len(files) > MAX_PUB_FILES: raise ValueError(f"trop de fichiers ({len(files)} > {MAX_PUB_FILES}) : importer par sous-dossier.")
    for f in files:
        rel = f.relative_to(root).as_posix()
        try: raw = f.read_bytes()
        except OSError: out["refused"].append({"path": rel, "problems": ["fichier illisible"]}); continue
        fsha = hashlib.sha256(raw).hexdigest(); doc, pr = _check_published(rel, raw); ck = ""
        if doc is not None:
            ck = ((doc.get("checkpoint") or {}).get("sha256") or "") if isinstance(doc.get("checkpoint"), dict) else ""
            if doc.get("outcome") != "succeeded" or not ck: out["skipped"].append({"path": rel, "why": "aucun checkpoint à enregistrer (issue non réussie ou sans checkpoint)"}); continue
            cand = [p for p in fdir.iterdir() if p.is_file() and not p.is_symlink() and (p.name == ck or p.name.startswith(ck + "."))] if fdir else []
            if cand:
                h = hashlib.sha256()
                with open(cand[0], "rb") as fh:
                    for c in iter(lambda: fh.read(1 << 20), b""): h.update(c)
                if h.hexdigest() != ck: pr.append("le fichier du checkpoint ne correspond pas au SHA-256 publié")
        if pr:
            out["refused"].append({"path": rel, "problems": pr})
            if not dry:
                with s.tx() as db: db.execute("INSERT INTO reg_imports(t,manifest_hash,sha,verdict,detail) VALUES(?,?,?,?,?)", (time.time(), fsha, ck or None, "refuse", J(pr)))
            continue
        if s.q1("SELECT 1 FROM reg_entries WHERE sha=?", (ck,)): out["already"].append({"path": rel, "sha": ck}); continue
        rep = doc.get("reproducibility") or {}; mach = rep.get("machine") or {}; verified = bool(cand)
        data = {"sha": ck, "kind": "checkpoint", "size": UNKNOWN, "name": doc.get("name") or doc["task"], "artifact_created": UNKNOWN, "artifact_meta": {}, "provenance": PARTIAL,
                "imported": {"source": rel, "file_sha256": fsha, "checkpoint_file_verified": verified, "published": doc.get("published")},
                "task": {"id": doc["task"], "kind": doc.get("kind"), "name": doc.get("name"), "experiment": doc["experiment"], "params": doc.get("params"), "env": UNKNOWN,
                         "req": doc.get("req"), "init_from": rep.get("init_from") or None, "inputs": rep.get("inputs") or [], "attempts": doc.get("attempts"), "unit": UNKNOWN},
                "code": ({"version": rep.get("version"), "commit": rep.get("code_commit"), "bundle_sha": UNKNOWN, "compat": rep.get("compat") or UNKNOWN} if rep.get("code_commit") or rep.get("version") else UNKNOWN),
                "hardware": ({"worker": UNKNOWN, "id": mach.get("worker") or UNKNOWN, "hw": {k: mach.get(k) for k in ("cpu", "cores", "ram_gb", "os", "gpu", "torch")}} if mach else UNKNOWN)}
        parents = [rep["init_checkpoint_sha256"]] if rep.get("init_checkpoint_sha256") else []
        state = f"{PARTIAL} : parent déclaré par le fichier public, non vérifié" if parents else f"{PARTIAL} : aucun parent déclaré"
        if not dry:
            with s.tx() as db:
                db.execute("INSERT OR IGNORE INTO reg_entries(sha,kind,name,parents,parent_state,task_id,created,data) VALUES(?,?,?,?,?,?,?,?)",
                           (ck, "checkpoint", data["name"], J(parents), state, None, time.time(), J(data)))
                db.execute("INSERT INTO reg_imports(t,manifest_hash,sha,verdict,detail) VALUES(?,?,?,?,?)", (time.time(), fsha, ck, "importe_partiel", J({"source": rel, "checkpoint_file_verified": verified})))
        out["imported"].append({"path": rel, "sha": ck, "checkpoint_file_verified": verified})
    return {"ok": not out["refused"], "dry_run": dry, "counts": {k: len(v) for k, v in out.items()}, **out,
            "note": "Les entrées importées portent « " + PARTIAL + " » : lignage, code et matériel sont ceux DÉCLARÉS par le fichier public, sans fichier de checkpoint le contenu n'est pas vérifié."}


# ------------------------------------------------------------------ presets de pipeline (reutilisent ext_campaigns : apercu valide, puis soumission validee)
PRESETS = {
    "prolonger_evaluer_confirmer": {"label": "Prolonger + évaluer apparié + confirmer", "needs": "checkpoint",
        "stages": ["smoke", "pilot", "train", "paired", "confirm"],
        "about": "Reprend le checkpoint EXACT, ajoute des mises à jour PPO, compare le résultat à l'original sur des graines neuves, puis confirme sur des graines disjointes (seulement si les critères préenregistrés sont atteints)."},
    "reproduire_nouvelles_seeds": {"label": "Reproduire sur de nouvelles seeds", "needs": "checkpoint",
        "stages": ["smoke", "paired", "confirm"],
        "about": "Rejoue le checkpoint candidat contre une référence (teacher par défaut) sur des graines jamais utilisées, puis confirmation indépendante. Aucun entraînement."},
}
BUDGET_MARGIN = 1.2


def preset_spec(s, body):
    """Construit le modele de campagne d'un preset (pur : ne cree rien) ; leve ValueError si la source est inconnue. Le budget = cout estime x 1,2 (arrondi), calcule apres un premier plan."""
    from . import ext_campaigns as C
    body = body or {}; name = body.get("preset"); p = PRESETS.get(name)
    if not p: raise ValueError("preset inconnu : " + ", ".join(PRESETS))
    sha = body.get("sha")
    e = s.q1("SELECT sha, kind, name FROM reg_entries WHERE sha=?", (sha,)) if isinstance(sha, str) else None
    if not e or e["kind"] != "checkpoint": raise ValueError("source : un checkpoint du registre est requis")
    def num(k, d, lo, hi):
        v = body.get(k, d)
        if type(v) is not int or not lo <= v <= hi: raise ValueError(f"{k} : entier entre {lo} et {hi}")
        return v
    shards, confirm = num("shards", 2, 1, 16), num("confirm_shards", 1, 1, 8); per = num("per", 2, 1, 50)
    seeds = {"base": num("seed_base", C.next_free_seed(s), 0, 99_000_000), "paired": shards, "confirm": confirm}
    base = body.get("baseline", "teacher" if name == "reproduire_nouvelles_seeds" else {"sha": sha})
    spec = {"title": f"{p['label']} · {e['name'] or sha[:12]}"[:120], "hypothesis": f"Préenregistré ({name}) : le checkpoint {sha[:12]} dépasse la référence sur des graines neuves ; sinon l'écart n'est pas établi.",
            "baseline": base, "stages": p["stages"], "eval": {"maps": "heldout", "difficulties": "Medium", "per": per, "bots": "12", "envs": 2}, "seeds": seeds,
            "stop": {"max_failed_shards": 1, "max_hours": 48}, "promotion": {"alpha": 0.05, "min_net_wins": num("min_net_wins", 3, 1, 1000)}, "max_parallel": 4}
    if "train" in p["stages"]: spec["train"] = {"init": {"sha": sha}, "updates": num("updates", 20, 1, 100000), "envs": 2, "T": 64, "pilot_updates": 1}
    else: spec["candidate"] = {"sha": sha}
    probe = C.validate(s, {**spec, "budget": dict(C.CAPS)})                       # 1er plan : cout estime (le budget declare est requis par la validation)
    cost = (probe.get("plan") or {}).get("cost")
    if cost: spec["budget"] = {u: min(C.CAPS[u], math.ceil(c * BUDGET_MARGIN)) for u, c in cost.items()}
    else: spec["budget"] = dict(C.CAPS)
    return spec, e


def preset_preview(app, body):
    from . import ext_campaigns as C
    s = _db(app); sync(app); spec, e = preset_spec(s, body); v = C.validate(s, spec)
    plan = v.get("plan"); nodes = plan["nodes"] if plan else []
    if not plan:                                                                  # plan absent (erreurs) : DAG tout de meme calcule pour la lecture, a partir du plan de sondage
        probe = C.validate(s, {**spec, "budget": dict(C.CAPS)}); nodes = (probe.get("plan") or {}).get("nodes", [])
    return {"preset": body.get("preset"), "source": e, "ok": v["ok"], "errors": v["errors"], "warnings": v["warnings"], "needs_implementation": v["needs_implementation"],
            "duplicate": v.get("duplicate"), "budget": spec["budget"], "cost": plan["cost"] if plan else None, "margin": BUDGET_MARGIN, "seed_ranges": plan["seed_ranges"] if plan else [],
            "nodes": nodes, "spec": spec, "estimation": "Coûts = ESTIMATIONS déclaratives du planificateur (jeux, décisions, secondes), jamais des mesures ; budget = estimation x " + str(BUDGET_MARGIN) + "."}


def preset_submit(app, body):
    from . import ext_campaigns as C
    s = _db(app); sync(app); spec, e = preset_spec(s, body); v = C.create(app, spec)
    if not v["ok"]: raise ValueError("campagne refusée : " + "; ".join(v["errors"] + [n["why"] for n in v["needs_implementation"]]))
    with s.tx() as db:
        db.execute("INSERT INTO reg_actions(t,action,source_task,source_sha,created_tasks,provenance) VALUES(?,?,?,?,?,?)",
                   (time.time(), "preset:" + body["preset"], e and (s.q1("SELECT task_id FROM reg_entries WHERE sha=?", (e["sha"],)) or {}).get("task_id") or "", e["sha"], J(v["created"]), J({"campaign": v["id"], "preset": body["preset"], "budget": spec["budget"], "seeds": spec["seeds"]})))
    return {"ok": True, "campaign": v["id"], "created": v["created"], "duplicates": v["duplicates"], "warnings": v["warnings"], "budget": spec["budget"]}


# ------------------------------------------------------------------ routes
def _q(req, k, d=""): return (req["qs"].get(k) or [d])[0]
def _list(app, req):
    s = _db(app); sync(app); kind = _q(req, "kind"); needle = _q(req, "q").lower()
    rows = [_entry(s, e) for e in s.q("SELECT * FROM reg_entries ORDER BY seq DESC LIMIT 1000") if (not kind or e["kind"] == kind)]
    rows = [r for r in rows if not needle or needle in (r["sha"] + (r["name"] or "") + (r["task_id"] or "")).lower()]
    return 200, {"entries": rows, "n": len(rows), "immutable": True, "note": "Registre en ajout seul : le noyau d'une entrée ne change jamais ; statuts en journal ; inconnu = jamais deviné."}
def _one(app, req):
    s = _db(app); sync(app); e = s.q1("SELECT * FROM reg_entries WHERE sha=?", (_q(req, "sha"),))
    return (200, _entry(s, e, True)) if e else (404, {"error": "inconnu"})
def _lineage(app, req): s = _db(app); sync(app); return 200, lineage(s, _q(req, "sha"))
def _actions(app, req): s = _db(app); return 200, {"actions": [{**a, "created_tasks": L(a["created_tasks"], []), "provenance": L(a["provenance"], {})} for a in s.q("SELECT * FROM reg_actions ORDER BY seq DESC LIMIT 200")]}
def _status_set(app, req):
    s = _db(app); sync(app); b = req["body"]; sha, st, why = b.get("sha"), b.get("status"), str(b.get("why", ""))[:500]
    if st not in STATUSES or not s.q1("SELECT 1 FROM reg_entries WHERE sha=?", (sha,)): raise ValueError("Statut ou entrée invalide.")
    if not why.strip(): raise ValueError("Une raison est obligatoire.")
    with s.tx() as db: db.execute("INSERT INTO reg_status(sha,status,why,t) VALUES(?,?,?,?)", (sha, st, why, time.time()))
    return 200, {"ok": True, "status": _status(s, sha)}
def _wrap(fn): return lambda app, req: (200, fn(app, req))
ROUTES = [("GET", r"/api/v1/x/registry", _list), ("GET", r"/api/v1/x/registry/entry", _one), ("GET", r"/api/v1/x/registry/lineage", _lineage),
          ("GET", r"/api/v1/x/registry/actions", _actions),
          ("GET", r"/api/v1/x/registry/compare", lambda app, req: (200, compare(_db(app), _q(req, "task"), _q(req, "with")))),
          ("GET", r"/api/v1/x/registry/quality", lambda app, req: (200, quality(app, _q(req, "sha")))),
          ("GET", r"/api/v1/x/registry/export", lambda app, req: (200, export_manifest(app, _q(req, "sha")))),
          ("POST", r"/api/v1/x/registry/action", lambda app, req: (200, act(app, req["body"]))),
          ("POST", r"/api/v1/x/registry/status", _status_set),
          ("GET", r"/api/v1/x/registry/presets", lambda app, req: (200, {"presets": [{"key": k, **v} for k, v in PRESETS.items()], "budget_margin": BUDGET_MARGIN})),
          ("POST", r"/api/v1/x/registry/preset/preview", lambda app, req: (200, preset_preview(app, req["body"]))),
          ("POST", r"/api/v1/x/registry/preset/submit", lambda app, req: (200, preset_submit(app, req["body"]))),
          ("POST", r"/api/v1/x/registry/transform", lambda app, req: (200, transform(app, req["body"]))),
          ("POST", r"/api/v1/x/registry/import", lambda app, req: (200, import_manifest(app, req["body"]))),
          ("POST", r"/api/v1/x/registry/import-published", lambda app, req: (200, import_published(app, req["body"])))]
PAGE = {"key": "studio", "label": "Studio", "icon": "box", "module": "pages/studio.js", "short": "g s"}


def tick(app): sync(app)
def on_complete(app, task_id, body): sync(app)
