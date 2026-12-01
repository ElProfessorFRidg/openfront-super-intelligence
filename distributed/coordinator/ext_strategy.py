"""Strategy Studio (categorie 08) : variantes declaratives du professeur, scenarios, ablations A/B et factorielles -> taches paired_eval APPARIEES.

Aucun code n'est envoye aux workers : seulement des parametres plats valides par ofsi/rl2/studio.py (meme validation cote coordinateur et cote eval2).
Protocole impose a chaque plan (ecrit AVANT les resultats) : graines de developpement, graines de CONFIRMATION independantes et controle d'oubli/regression
sur le protocole de base d'eval2 ; test = McNemar exact bilateral sur les parties appariees ; une variante reste une HYPOTHESE tant que la confirmation
independante n'est pas significative. Les taches exigent un bundle dont runners.py transmet `agent_a_params`/`agent_b_params` : un resultat sans
l'echo `agent_params` (worker ancien qui aurait joue deux fois la base) est marque NON VALIDE."""
import itertools, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common import strategy_spec as SD   # partie declarative SANS numpy : l'image du coordinateur ne contient pas ofsi/                                   # noqa: E402

PAGE = {"key": "strategie", "label": "Stratégie", "icon": "flask", "module": "pages/strategy.js"}
FIXTURE = pathlib.Path(__file__).resolve().parents[1] / "tests/fixtures/strategy_real_eval.json"
DEFAULT_SEEDS = {"dev": 3_000_000, "confirmation": 5_000_000, "oubli": 7_000_000}
MAX_CELLS, MAX_TASKS = 12, 40
CRITERE = ("McNemar exact bilateral alpha=0.05 sur les parties appariees (memes cartes/graines/bots/difficultes). Un bras retenu en developpement doit etre "
           "CONFIRME sur des graines independantes, sans regression significative sur le protocole de base (controle d'oubli). Sinon : hypothese non confirmee.")


def _variant(vid):
    for v in SD.load_variants():
        if v["id"] == vid: return v
    raise ValueError(f"variante inconnue : {vid}")


def _clean(p): return {k: v for k, v in p.items() if k not in ("variant", "variant_version")}


def _n_games(p):
    nm = {"train+heldout": 12, "train": 8, "heldout": 4}.get(p["maps"]) or len(p["maps"].split(","))
    return nm * len(p["difficulties"].split(",")) * int(p["per"])


def _cells(base, factors):
    if not isinstance(factors, dict) or not 1 <= len(factors) <= 3: raise ValueError("facteurs : 1 a 3 parametres")
    names = sorted(factors)
    for k in names:
        lv = factors[k]
        if not isinstance(lv, list) or not 2 <= len(lv) <= 4 or len({json.dumps(x) for x in lv}) != len(lv): raise ValueError(f"facteur {k} : 2 a 4 niveaux distincts")
    combos = list(itertools.product(*[factors[k] for k in names]))
    if len(combos) > MAX_CELLS: raise ValueError(f"{len(combos)} cellules > {MAX_CELLS}")
    out = []
    for combo in combos:
        p = dict(base); p.update(zip(names, combo))
        if p.get("finish_small_tiles", 0) == 0: p.pop("finish_small_tiles", None); p.pop("finish_small_ratio", None)
        for k, default in (("spawn", "largest"), ("boat_target", "base")):          # niveau « defaut » explicite = absent (meme comportement, meme empreinte)
            if p.get(k) == default: p.pop(k)
        out.append((dict(zip(names, combo)), SD.validate_params(p)))
    return out


def _task(name, phase, a, b, proto, seed0, envs, prio, arm):
    n = _n_games(proto)
    return {"kind": "paired_eval", "name": name[:120], "description": f"Strategy Studio · phase {phase} · bras {json.dumps(arm, ensure_ascii=False)[:200]}",
            "params": {"agent_a": "teacher", "agent_b": "teacher", "agent_a_params": a, "agent_b_params": b, "seed0": seed0, "envs": envs, **proto},
            "req": {"ram_gb": int(3 + 0.45 * envs), "gpu": False}, "unit": "games", "est_cost": 2 * n, "priority": prio, "compat_need": "", "env": {}}


def _check_seeds(seeds, sizes):
    rng = []
    for ph, s in seeds.items():
        if type(s) is not int or not 0 <= s <= 90_000_000: raise ValueError(f"graine {ph} : entier 0..90 000 000")
        rng.append((s + 1, s + sizes[ph], ph))
    rng.sort()
    for (a0, a1, pa), (b0, b1, pb) in zip(rng, rng[1:]):
        if b0 <= a1: raise ValueError(f"graines {pa} et {pb} se chevauchent : validation non independante")


def _scenario(body):
    if body.get("scenario"): return SD.validate_scenario(body["scenario"])
    return {"params": dict(SD.BASE_PROTOCOL), "agent_extra": {}, "artificiel": [], "avertissements": ["protocole de base eval2 (8/12 bots, petites cartes) : non representatif d'un lobby public"]}


def _common(body):
    base_v = _variant(body.get("base", "base_v2")); sc = _scenario(body)
    seeds = {**DEFAULT_SEEDS, **(body.get("seeds") or {})}
    if set(seeds) != set(DEFAULT_SEEDS): raise ValueError(f"graines : {sorted(DEFAULT_SEEDS)}")
    envs = body.get("envs", 4)
    if type(envs) is not int or not 1 <= envs <= 16: raise ValueError("envs : entier 1..16")
    sizes = {"dev": _n_games(sc["params"]), "confirmation": _n_games(sc["params"]), "oubli": _n_games(SD.BASE_PROTOCOL)}
    _check_seeds(seeds, sizes)
    return base_v, sc, seeds, envs, float(body.get("priority", 0)), sizes


def _arm_tasks(base_v, arm, lab, sc, seeds, envs, prio, phases):
    """Taches appariees A = base, B = bras, pour chaque phase. Le handicap du scenario s'applique aux DEUX agents, jamais au controle d'oubli (protocole de base)."""
    extra = sc["agent_extra"]
    if set(extra) & set(arm): raise ValueError(f"conflit : le bras et le handicap du scenario fixent tous deux {sorted(set(extra) & set(arm))}")
    A = {**_clean(base_v["regles"]), "variant": base_v["id"], "variant_version": base_v["version"]}
    B = {**_clean(arm), **{k: v for k, v in lab.items() if k in ("variant", "variant_version")}}
    out = []
    for ph in phases:
        pr, ex = (SD.BASE_PROTOCOL, {}) if ph == "oubli" else (sc["params"], extra)
        nm = " ".join(f"{k}={x}" for k, x in lab.items() if k != "variant_version")
        out.append(_task(f"Studio {ph} · {nm}", ph, SD.validate_params({**A, **ex}), SD.validate_params({**B, **ex}), dict(pr), seeds[ph], envs, prio, lab))
    return out


def _power(n):
    try:
        from ofsi.power import power
        return {"n_dev": n, "delta": 0.10, "desaccord_suppose": 0.30, "puissance": round(power(n, 0.10, 0.30), 3), "note": "ESTIME : taux de desaccord suppose, pas mesure"}
    except Exception as e: return {"n_dev": n, "erreur": str(e)[:120]}


def _finish(body, base_v, sc, seeds, arms, tasks, phases, title, sizes, confirm_todo):
    if len(tasks) > MAX_TASKS: raise ValueError(f"{len(tasks)} taches > {MAX_TASKS}")
    for t in tasks:
        for side in ("agent_a_params", "agent_b_params"):
            if any(isinstance(x, str) and len(x) > 80 for x in t["params"][side].values()) or len(t["params"][side]) > 30: raise ValueError("parametres non transportables vers un worker")
    meta = {"strategy": {"design": body.get("design"), "base": f"{base_v['id']}@{base_v['version']}", "base_hash": base_v["hash"], "arms": arms, "phases": phases,
                         "seeds": seeds, "protocol": sc["params"], "scenario": body.get("scenario"), "artificiel": sc["artificiel"], "avertissements": sc["avertissements"],
                         "critere": CRITERE, "statut": "hypothese", "confirmation_a_faire": confirm_todo}}
    hyp = body.get("hypothesis") or "Hypothese : le(s) bras differe(nt) de la base en taux de victoire apparie. Aucun gain revendique avant confirmation independante."
    return {"experiment": {"title": title[:120], "hypothesis": str(hyp)[:2000], "meta": meta}, "tasks": tasks,
            "resume": {"taches": len(tasks), "parties_totales": sum(t["est_cost"] for t in tasks), "bras": len(arms), "phases": phases, "artificiel": sc["artificiel"],
                       "avertissements": sc["avertissements"], "puissance": _power(sizes[phases[0]])}}


def plan(body):
    """Corps -> spec planner.submit (experience + taches) + resume. Fonction pure (testable sans coordinateur).
    A/B (hypothese pre-enregistree, un seul bras) : dev + confirmation + oubli d'emblee. Factorielle : dev seulement ; la confirmation du bras retenu passe par confirm()."""
    design = body.get("design")
    if design not in ("ab", "factorial"): raise ValueError("design : 'ab' ou 'factorial'")
    phases = ["dev", "confirmation", "oubli"] if design == "ab" else ["dev"]
    base_v, sc, seeds, envs, prio, sizes = _common(body)
    if design == "ab":
        v = _variant(body.get("variant", ""))
        if v["id"] == base_v["id"]: raise ValueError("choisissez une variante differente de la base")
        arms = [({"variant": v["id"], "variant_version": v["version"]}, SD.validate_params(_clean(v["regles"])))]
        title = body.get("title") or f"A/B {v['id']}@{v['version']} vs {base_v['id']}"
    else:
        ref = SD.validate_params(_clean(base_v["regles"]))
        arms = [(lab, p) for lab, p in _cells(_clean(base_v["regles"]), body.get("factors")) if p != ref]
        if not arms: raise ValueError("aucune cellule differente de la base")
        title = body.get("title") or f"Factorielle {'×'.join(sorted(body['factors']))} sur {base_v['id']}"
    tasks = [t for lab, arm in arms for t in _arm_tasks(base_v, arm, lab, sc, seeds, envs, prio, phases)]
    return _finish(body, base_v, sc, seeds, [lab for lab, _ in arms], tasks, phases, title, sizes, design == "factorial")


def confirm(body):
    """Bras retenu (parametres complets) -> confirmation sur graines independantes + controle d'oubli. Les graines dev ne sont jamais reutilisees."""
    phases = ["confirmation", "oubli"]; base_v, sc, seeds, envs, prio, sizes = _common(body)
    arm = SD.validate_params({k: v for k, v in _clean(body.get("arm") or {}).items() if sc["agent_extra"].get(k) != v})     # le handicap du scenario n'appartient pas au bras
    if arm == SD.validate_params(_clean(base_v["regles"])): raise ValueError("le bras retenu est identique a la base")
    lab = {k: v for k, v in arm.items() if base_v["regles"].get(k) != v}
    tasks = _arm_tasks(base_v, arm, lab, sc, seeds, envs, prio, phases)
    return _finish(body, base_v, sc, seeds, [lab], tasks, phases, "Confirmation · " + " ".join(f"{k}={v}" for k, v in lab.items()), sizes, False)


# ----------------------------------------------------------------- routes
def _state(app, req):
    vs = SD.load_variants(); maps, src = SD.engine_maps(); raw = json.loads(SD.VARIANTS_FILE.read_text(encoding="utf-8")); exps = []
    for e in app.store.q("SELECT id,title,hypothesis,created,meta FROM experiments ORDER BY created DESC LIMIT 200"):
        meta = json.loads(e["meta"] or "{}").get("strategy")
        if not meta: continue
        rows = []
        for t in app.store.q("SELECT id,name,status,params,result FROM tasks WHERE experiment_id=? ORDER BY created", (e["id"],)):
            r = json.loads(t["result"] or "null") or {}; p = json.loads(t["params"] or "{}"); ap = r.get("agent_params") or {}
            valid = None if not r else bool(ap.get("A") == p.get("agent_a_params") and ap.get("B") == p.get("agent_b_params"))
            rows.append({"id": t["id"], "name": t["name"], "status": t["status"], "valide": valid, "arm": p.get("agent_b_params"), **{k: r.get(k) for k in ("n", "a_wins", "b_wins", "a_only", "b_only", "p")}})
        exps.append({"id": e["id"], "title": e["title"], "hypothesis": e["hypothesis"], "created": e["created"], "meta": meta, "tasks": rows})
    fx = json.loads(FIXTURE.read_text(encoding="utf-8")) if FIXTURE.exists() else None
    return 200, {"variants": vs, "non_supporte": raw.get("non_supporte", {}), "schema": {b: {k: list(v) for k, v in s.items()} for b, s in SD.SCHEMA.items()},
                 "extras": {k: list(v) for k, v in SD.EXTRAS.items()}, "maps": list(maps), "maps_source": src, "priority_maps": list(SD.PRIORITY_MAPS), "difficulties": list(SD.DIFFS),
                 "base_protocol": SD.BASE_PROTOCOL, "default_seeds": DEFAULT_SEEDS, "critere": CRITERE, "fixture": fx, "experiments": exps}


def _validate(app, req):
    b = req["body"] or {}
    if "variant" in b: return 200, {"ok": True, "variant": SD.validate_variant(b["variant"])}
    if "params" in b: p = SD.validate_params(b["params"]); return 200, {"ok": True, "params": p, "artificiel": SD.artificial(p)}
    if "scenario" in b: return 200, {"ok": True, **SD.validate_scenario(b["scenario"])}
    raise ValueError("fournir variant, params ou scenario")


def _plan(app, req):
    b = req["body"] or {}; spec = (confirm if req["match"].group(1) == "confirm" else plan)(b)
    if not b.get("submit"): return 200, {"preview": True, **spec}
    out = app.planner.submit({"experiment": spec["experiment"], "tasks": [{**t, "held": bool(b.get("held"))} for t in spec["tasks"]]})
    return 201, {**out, "resume": spec["resume"]}


ROUTES = [("GET", r"/api/v1/x/strategy", _state), ("POST", r"/api/v1/x/strategy/validate", _validate), ("POST", r"/api/v1/x/strategy/(plan|confirm)", _plan)]
