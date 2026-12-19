"""Strategy Studio (categorie 08) : variantes declaratives du professeur, scenarios, ablations A/B et factorielles -> taches paired_eval APPARIEES.

Aucun code n'est envoye aux workers : seulement des parametres plats valides par ofsi/rl2/studio.py (meme validation cote coordinateur et cote eval2).
Protocole impose a chaque plan (ecrit AVANT les resultats) : graines de developpement, graines de CONFIRMATION independantes et controle d'oubli/regression
sur le protocole de base d'eval2 ; test = McNemar exact bilateral sur les parties appariees ; une variante reste une HYPOTHESE tant que la confirmation
independante n'est pas significative. Les taches exigent un bundle dont runners.py transmet `agent_a_params`/`agent_b_params` : un resultat sans
l'echo `agent_params` (worker ancien qui aurait joue deux fois la base) est marque NON VALIDE.
Micro-entrainement cible (micro()) : ppo_train court depuis un checkpoint EXACT (init_from sha) sur la distribution du scenario (ppo2 --maps/--difficulties/
--bots/--nations/--max-steps), puis paired_eval source contre micro-entraine sur le scenario ET sur le protocole de base (oubli), graines disjointes ;
role='micro' : jamais promouvable (la promotion exige role='confirmation')."""
import itertools, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common import strategy_spec as SD   # partie declarative SANS numpy : l'image du coordinateur ne contient pas ofsi/                                   # noqa: E402

PAGE = {"key": "strategie", "label": "Stratégie", "icon": "flask", "module": "pages/strategy.js"}
FIXTURE = pathlib.Path(__file__).resolve().parents[1] / "tests/fixtures/strategy_real_eval.json"
DEFAULT_SEEDS = {"dev": 3_000_000, "confirmation": 5_000_000, "oubli": 7_000_000}
MAX_CELLS, MAX_TASKS = 12, 40
CRITERE = ("McNemar exact bilatéral alpha=0.05 sur les parties appariées (mêmes cartes/graines/bots/difficultés). Un bras retenu en développement doit être "
           "CONFIRMÉ sur des graines indépendantes, sans régression significative sur le protocole de base (contrôle d'oubli). Sinon : hypothèse non confirmée.")


def _variant(vid):
    for v in SD.load_variants():
        if v["id"] == vid: return v
    raise ValueError(f"variante inconnue : {vid}")


def _clean(p): return {k: v for k, v in p.items() if k not in ("variant", "variant_version")}


def _n_games(p):
    nm = {"train+heldout": 12, "train": 8, "heldout": 4}.get(p["maps"]) or len(p["maps"].split(","))
    return nm * len(p["difficulties"].split(",")) * int(p["per"])


def _cells(base, factors):
    if not isinstance(factors, dict) or not 1 <= len(factors) <= 3: raise ValueError("facteurs : 1 à 3 paramètres")
    names = sorted(factors)
    for k in names:
        lv = factors[k]
        if not isinstance(lv, list) or not 2 <= len(lv) <= 4 or len({json.dumps(x) for x in lv}) != len(lv): raise ValueError(f"facteur {k} : 2 à 4 niveaux distincts")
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
        if b0 <= a1: raise ValueError(f"graines {pa} et {pb} se chevauchent : validation non indépendante")


def _scenario(body):
    if body.get("scenario"): return SD.validate_scenario(body["scenario"])
    return {"params": dict(SD.BASE_PROTOCOL), "agent_extra": {}, "artificiel": [], "avertissements": ["protocole de base eval2 (8/12 bots, petites cartes) : non représentatif d'un lobby public"]}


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
    if set(extra) & set(arm): raise ValueError(f"conflit : le bras et le handicap du scénario fixent tous deux {sorted(set(extra) & set(arm))}")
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
        return {"n_dev": n, "delta": 0.10, "desaccord_suppose": 0.30, "puissance": round(power(n, 0.10, 0.30), 3), "note": "ESTIMÉ : taux de désaccord supposé, pas mesuré"}
    except Exception as e: return {"n_dev": n, "erreur": str(e)[:120]}


def _finish(body, base_v, sc, seeds, arms, tasks, phases, title, sizes, confirm_todo):
    if len(tasks) > MAX_TASKS: raise ValueError(f"{len(tasks)} {'tâche' if len(tasks) == 1 else 'tâches'} > {MAX_TASKS}")
    for t in tasks:
        for side in ("agent_a_params", "agent_b_params"):
            if any(isinstance(x, str) and len(x) > 80 for x in t["params"][side].values()) or len(t["params"][side]) > 30: raise ValueError("paramètres non transportables vers un worker")
    meta = {"strategy": {"design": body.get("design"), "base": f"{base_v['id']}@{base_v['version']}", "base_hash": base_v["hash"], "arms": arms, "phases": phases,
                         "seeds": seeds, "protocol": sc["params"], "scenario": body.get("scenario"), "artificiel": sc["artificiel"], "avertissements": sc["avertissements"],
                         "critere": CRITERE, "statut": "hypothese", "confirmation_a_faire": confirm_todo}}
    hyp = body.get("hypothesis") or "Hypothèse : les bras diffèrent de la base en taux de victoire apparié. Aucun gain revendiqué avant confirmation indépendante."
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
        if v["id"] == base_v["id"]: raise ValueError("choisissez une variante différente de la base")
        arms = [({"variant": v["id"], "variant_version": v["version"]}, SD.validate_params(_clean(v["regles"])))]
        title = body.get("title") or f"A/B {v['id']}@{v['version']} vs {base_v['id']}"
    else:
        ref = SD.validate_params(_clean(base_v["regles"]))
        arms = [(lab, p) for lab, p in _cells(_clean(base_v["regles"]), body.get("factors")) if p != ref]
        if not arms: raise ValueError("aucune cellule différente de la base")
        title = body.get("title") or f"Factorielle {'×'.join(sorted(body['factors']))} sur {base_v['id']}"
    tasks = [t for lab, arm in arms for t in _arm_tasks(base_v, arm, lab, sc, seeds, envs, prio, phases)]
    return _finish(body, base_v, sc, seeds, [lab for lab, _ in arms], tasks, phases, title, sizes, design == "factorial")


def confirm(body):
    """Bras retenu (parametres complets) -> confirmation sur graines independantes + controle d'oubli. Les graines dev ne sont jamais reutilisees."""
    phases = ["confirmation", "oubli"]; base_v, sc, seeds, envs, prio, sizes = _common(body)
    arm = SD.validate_params({k: v for k, v in _clean(body.get("arm") or {}).items() if sc["agent_extra"].get(k) != v})     # le handicap du scenario n'appartient pas au bras
    if arm == SD.validate_params(_clean(base_v["regles"])): raise ValueError("le bras retenu est identique à la base")
    lab = {k: v for k, v in arm.items() if base_v["regles"].get(k) != v}
    tasks = _arm_tasks(base_v, arm, lab, sc, seeds, envs, prio, phases)
    return _finish(body, base_v, sc, seeds, [lab], tasks, phases, "Confirmation · " + " ".join(f"{k}={v}" for k, v in lab.items()), sizes, False)


# ----------------------------------------------------------------- micro-entrainement cible
EVAL_HELDOUT_MAPS = ("Africa", "Oceania", "MississippiRiver", "AmazonRiver")     # = eval2.HELDOUT_MAPS (cartes « jamais vues » du protocole de base)
MICRO_SEEDS = {"cible": 9_000_000, "oubli": 11_000_000}
MICRO_TRAIN = {"updates": (1, 200, 10), "envs": (1, 16, 2), "T": (8, 256, 32), "seed": (0, 2 ** 31 - 1, 0), "value_warmup": (0, 199, 0)}
MICRO_FLOAT = {"lr": (1e-6, 1e-2, 3e-5), "kl_ref": (0.0, 10.0, 1.0), "ent": (0.0, 0.1, 0.005)}
MICRO_CRITERE = ("Micro-entraînement = HYPOTHÈSE. B (checkpoint micro-entraîné) contre A (checkpoint source EXACT) en paired_eval CPU, McNemar exact bilatéral alpha=0.05 : "
                 "(1) scénario cible, graines 'cible' ; (2) contrôle d'oubli sur le protocole de base, graines 'oubli' disjointes. Graines d'entraînement 't...' "
                 "disjointes par construction des graines d'évaluation 'e...'. Gain cible non retenu si l'oubli montre une régression significative. "
                 "JAMAIS de promotion automatique : les tâches portent role='micro' (refusées par la promotion, qui exige role='confirmation' sur graines inédites).")


def _num(src, specs, cast):
    out = {}
    for k, (lo, hi, d) in specs.items():
        v = src.get(k, d)
        if type(v) is bool or not isinstance(v, (int, float)) or not lo <= v <= hi or (cast is int and not float(v).is_integer()): raise ValueError(f"train.{k} : nombre dans [{lo}, {hi}]")
        out[k] = cast(v)
    return out


def micro(body):
    """Micro-entrainement cible : ppo_train COURT depuis un checkpoint EXACT (init_from sha) sur la distribution du scenario, puis paired_eval
    source (A) contre micro-entraine (B) sur le scenario cible ET sur le protocole de base (controle d'oubli), graines disjointes. Fonction pure."""
    init = body.get("init")
    if not (isinstance(init, str) and re.fullmatch(r"[a-f0-9]{64}", init)): raise ValueError("init : SHA-256 (64 hexadécimaux) d'un checkpoint du coordinateur (départ EXACT obligatoire)")
    if not body.get("scenario"): raise ValueError("scénario obligatoire pour un micro-entraînement ciblé")
    sc = SD.validate_scenario(body["scenario"])
    if sc["agent_extra"]: raise ValueError("handicap de spawn : règle du PROFESSEUR, sans effet sur un agent neuronal -> refusé pour un micro-entraînement")
    tr = body.get("train") or {}
    if not isinstance(tr, dict) or set(tr) - set(MICRO_TRAIN) - set(MICRO_FLOAT) - {"device", "max_decisions"}: raise ValueError(f"train : clés permises {sorted(set(MICRO_TRAIN) | set(MICRO_FLOAT) | {'device', 'max_decisions'})}")
    tp = {**_num(tr, MICRO_TRAIN, int), **_num(tr, MICRO_FLOAT, float)}
    if tp["value_warmup"] >= tp["updates"]: raise ValueError("train.value_warmup doit être < train.updates")
    dev = tr.get("device", "cpu")
    if dev not in ("cpu", "cuda", "prefer"): raise ValueError("train.device : cpu, cuda ou prefer")
    budget = tp["updates"] * tp["envs"] * tp["T"]; md = tr.get("max_decisions", 0)
    if type(md) is not int or not 0 <= md <= budget: raise ValueError(f"train.max_decisions : entier 0..{budget} (0 = updates x envs x T)")
    obs = body.get("obs")
    if obs not in (None, "v2", "v3"): raise ValueError("obs : v2 ou v3 (profil du checkpoint source)")
    env = {"OFSI_OBS": obs} if obs else {}
    seeds = {**MICRO_SEEDS, **(body.get("seeds") or {})}
    if set(seeds) != set(MICRO_SEEDS): raise ValueError(f"graines : {sorted(MICRO_SEEDS)}")
    sizes = {"cible": _n_games(sc["params"]), "oubli": _n_games(SD.BASE_PROTOCOL)}; _check_seeds(seeds, sizes)
    envs = body.get("envs", 4)
    if type(envs) is not int or not 1 <= envs <= 16: raise ValueError("envs : entier 1..16")
    prio = float(body.get("priority", 0)); sp = sc["params"]
    trp = {k: tp[k] for k in ("updates", "envs", "T", "seed", "lr", "ent")} | {"ckpt_every": min(5, tp["updates"]), "max_steps": sp["max_steps"], "maps": sp["maps"],
                                                                                "difficulties": sp["difficulties"], "bots": sp["bots"]}
    if tp["kl_ref"] > 0: trp["kl_ref"] = tp["kl_ref"]
    if tp["value_warmup"]: trp["value_warmup"] = tp["value_warmup"]
    if md: trp["max_decisions"] = md
    if sp.get("nations"): trp["nations"] = sp["nations"]
    if dev != "prefer": trp["device"] = dev
    tid = "micro_" + SD.canon_hash({"init": init, "train": trp, "seeds": seeds, "env": env, "envs": envs})
    train = {"id": tid + ".train", "kind": "ppo_train", "name": f"Micro-entrainement · {sp['maps']} · {init[:12]}"[:120], "params": trp, "init_from": {"sha": init}, "compat_need": "checkpoint",
             "description": "Strategy Studio · micro-entraînement ciblé (ppo_train court, départ EXACT)", "req": {"ram_gb": int(3 + 0.45 * tp["envs"]), "gpu": {"cpu": False, "cuda": True, "prefer": "prefer"}[dev]},
             "unit": "decisions", "est_cost": md or budget, "priority": prio, "env": env}
    tasks = [train]
    for ph, pr in (("cible", sp), ("oubli", SD.BASE_PROTOCOL)):
        n = _n_games(pr)
        tasks.append({"id": f"{tid}.{ph}", "kind": "paired_eval", "name": f"Micro {ph} · {init[:12]}", "description": "Strategy Studio · micro-entraînement · " + ("scénario cible" if ph == "cible" else "contrôle d'oubli (protocole de base)"),
                      "params": {"agent_a": {"sha": init}, "agent_b": {"from_task": train["id"]}, "seed0": seeds[ph], "envs": envs, "sample": True, "role": "micro", "compare_key": f"micro_{ph}", **pr},
                      "req": {"ram_gb": int(3 + 0.45 * envs), "gpu": False}, "unit": "games", "est_cost": 2 * n, "priority": prio, "compat_need": "checkpoint", "env": env, "deps": [train["id"]]})
    warn = list(sc["avertissements"])
    leak = sorted(set(sp["maps"].split(",")) & set(EVAL_HELDOUT_MAPS))
    if leak: warn.append(f"cartes {leak} entraînées ici mais JAMAIS VUES du protocole de base : le contrôle d'oubli n'est plus « hors distribution » sur ces cartes")
    warn.append(f"micro-entraînement de {md or budget} décisions : effet attendu faible, puissance non estimée (non concluant par défaut)")
    meta = {"strategy": {"design": "micro", "init_sha": init, "train": trp, "scenario": body.get("scenario"), "protocol": sp, "seeds": seeds, "phases": ["train", "cible", "oubli"],
                         "artificiel": sc["artificiel"], "avertissements": warn, "critere": MICRO_CRITERE, "statut": "hypothese", "promotion": "jamais automatique", "env": env}}
    hyp = body.get("hypothesis") or "Hypothèse : un micro-entraînement ciblé améliore le taux de victoire apparié sur le scénario sans régression sur le protocole de base. Aucun gain revendiqué."
    title = body.get("title") or f"Micro-entraînement {sp['maps']} depuis {init[:12]}"
    return {"experiment": {"title": str(title)[:120], "hypothesis": str(hyp)[:2000], "meta": meta}, "tasks": tasks,
            "resume": {"taches": len(tasks), "decisions_entrainement": md or budget, "parties_totales": sum(t["est_cost"] for t in tasks[1:]), "phases": ["train", "cible", "oubli"],
                       "artificiel": sc["artificiel"], "avertissements": warn, "puissance": _power(sizes["cible"])}}


# ----------------------------------------------------------------- routes
def _state(app, req):
    vs = SD.load_variants(); maps, src = SD.engine_maps(); raw = json.loads(SD.VARIANTS_FILE.read_text(encoding="utf-8")); exps = []
    for e in app.store.q("SELECT id,title,hypothesis,created,meta FROM experiments ORDER BY created DESC LIMIT 200"):
        meta = json.loads(e["meta"] or "{}").get("strategy")
        if not meta: continue
        rows = []
        for t in app.store.q("SELECT id,name,status,params,result FROM tasks WHERE experiment_id=? ORDER BY created", (e["id"],)):
            r = json.loads(t["result"] or "null") or {}; p = json.loads(t["params"] or "{}"); ap = r.get("agent_params") or {}
            if not r: valid = None
            elif "agent_a_params" in p or "agent_b_params" in p: valid = bool(ap.get("A") == p.get("agent_a_params") and ap.get("B") == p.get("agent_b_params"))
            else: valid = True                                   # micro-entrainement : agents neuronaux sans parametres de professeur (rien a verifier en echo)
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
    raise ValueError("fournir variant, params ou scénario")


def _micro_checks(app, b):
    """Cote coordinateur : le checkpoint source existe (artefact checkpoint) et son profil d'observation est coherent avec `obs`."""
    sha = b.get("init")
    if not isinstance(sha, str) or not app.store.q1("SELECT 1 FROM artifacts WHERE sha=? AND kind='checkpoint'", (sha,)): raise ValueError("init : checkpoint inconnu du coordinateur")
    row = app.store.q1("SELECT env FROM tasks WHERE checkpoint_sha=? AND kind='ppo_train' ORDER BY finished DESC LIMIT 1", (sha,))
    known = json.loads(row["env"] or "{}").get("OFSI_OBS", "v2") if row else None
    if known and b.get("obs") and b["obs"] != known: raise ValueError(f"le checkpoint source utilise le profil {known}, pas {b['obs']}")
    return {**b, "obs": b.get("obs") or known}


def _plan(app, req):
    b = req["body"] or {}; kind = req["match"].group(1)
    if kind == "micro": b = _micro_checks(app, b)
    spec = {"confirm": confirm, "micro": micro}.get(kind, plan)(b)
    if not b.get("submit"): return 200, {"preview": True, **spec}
    out = app.planner.submit({"experiment": spec["experiment"], "tasks": [{**t, "held": bool(b.get("held"))} for t in spec["tasks"]]})
    return 201, {**out, "resume": spec["resume"]}


ROUTES = [("GET", r"/api/v1/x/strategy", _state), ("POST", r"/api/v1/x/strategy/validate", _validate), ("POST", r"/api/v1/x/strategy/(plan|confirm|micro)", _plan)]
