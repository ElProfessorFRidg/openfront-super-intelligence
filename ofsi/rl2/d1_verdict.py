"""Verdict D1 — distillation neuronale du professeur `sam_pression` complet (eleve it4 vs it3) : applique EXACTEMENT docs/PREREGISTRATION_D1.md (plan fige, empreinte PLAN_SHA256).

Bras : candidat = it4 (BC, recette it3, agregat it3 + DAgger etiquete par TeacherV5E2 `sam_pression` complet sur NorthAmerica) ; reference = it3 (`runs/_snap/spawn_it3_last.pt`).
Primaire : victoires it4 vs it3, McNemar exact BILATERAL, alpha 0,05, n = 1080 paires (NorthAmerica x 20, 100 bots x 540), une seule analyse.
Secondaire (Holm, alpha 0,05) : survie it4 vs it3.
REFUS (exit 7, aucun verdict) : agent/horizon/profil/drapeaux differents du plan, git_dirty vrai ou inconnu, identite moteur/adaptateur differente entre bras,
graine hors plan, doublon, paire absente, partie en erreur technique, n != 1080.
Identite technique (--ident A B) : un meme bras joue deux fois sur bg99900001-10 doit donner des issues identiques (sinon arret du pipeline, code 8).
Usage : python ofsi/rl2/d1_verdict.py --it4 benchmarks/d1_it4_n1080.json --it3 benchmarks/d1_it3_n1080.json --out reports/d1/verdict.json ; --ident A B ; --plan ; --selftest"""
import sys, json, hashlib, argparse, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

PLAN = {
    "schema": "ofsi-prereg-d1-1", "document": "docs/PREREGISTRATION_D1.md",
    "seed0": 99000000, "maps": ["NorthAmerica"], "bots": [20, 100], "difficulty": "Medium", "games": 540, "horizon": 2500, "n_paires": 1080, "alpha": 0.05,
    "profil": {"obs_profile": "v3", "spawnfeat": "share", "fracs": "fine"},
    "perf_requis": {"OFSI_DECODE_SEED": "hash", "OFSI_MASKSTOP": "1", "OFSI_PARAMMASK": "1", "OFSI_NSTART_FIX": "1"},
    "agents": {"it4": "spawngreedy:runs/_snap/spawn_it4_last.pt", "it3": "spawngreedy:runs/_snap/spawn_it3_last.pt"},
    "collecte": {"teacher": "e2", "teacher_params": {"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": True, "pression_rupture": True},
                 "student": "runs/_snap/spawn_it3_last.pt", "beta": 0.5, "maps": ["NorthAmerica"], "bots": [20, 100], "difficulty": "Medium", "decisions": 60000,
                 "max_steps": 2500, "overtime": True, "envs": 4, "shard": 2000, "seed": 715, "out": "data/dagger_e2na_it4"},
    "bc": {"data": ["data/demos_v5", "data/spawn_v5", "data/dagger_spawn_it2", "data/dagger_late_it3", "data/dagger_e2na_it4"], "epochs": 12, "loser_weight": 1.0, "ema": 0.999,
           "patience": 4, "checkpoint": "dernier epoque", "out": "runs/bc_e2na_it4"},
    "identite_technique": {"seed0": 99900000, "maps": ["NorthAmerica"], "bots": [20], "games": 10, "bras_rejoues": ["it4", "it3"]},
    "graines_techniques_exclues": [99950001, 99999999],
}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
IDENT_KEYS = ("end", "win", "survit", "steps", "tick", "tuiles_finales", "vivants_fin")


class Refus(Exception):
    pass


def plan_specs():
    out, k = {}, 0
    for m in PLAN["maps"]:
        for b in PLAN["bots"]:
            for _ in range(PLAN["games"]):
                k += 1; out[f"bg{PLAN['seed0'] + k:08d}"] = {"map": m, "bots": b, "difficulty": PLAN["difficulty"], "overtime": True, "_seed": f"bg{PLAN['seed0'] + k:08d}", "_id": k}
    return out


def _core(sp): return {k: sp.get(k) for k in ("map", "bots", "difficulty", "overtime", "_seed", "_id")}


def load_arm(arm, src):
    d = src if isinstance(src, dict) else json.load(open(src))
    name = "<dict>" if isinstance(src, dict) else str(src)
    if d.get("agent") != PLAN["agents"][arm]: raise Refus(f"{arm} ({name}) : agent {d.get('agent')!r} != {PLAN['agents'][arm]!r}")
    if d.get("horizon") != PLAN["horizon"]: raise Refus(f"{arm} ({name}) : horizon {d.get('horizon')!r} != {PLAN['horizon']}")
    pf = {"obs_profile": d.get("obs_profile"), "spawnfeat": d.get("spawnfeat") or "legacy", "fracs": d.get("fracs")}
    if pf != PLAN["profil"]: raise Refus(f"{arm} ({name}) : profil {pf} != {PLAN['profil']}")
    code = d.get("code") or {}; perf = (d.get("profil") or {}).get("perf") or {}
    if code.get("git_dirty") is not False: raise Refus(f"{arm} ({name}) : git_dirty = {code.get('git_dirty')!r}")
    for k, v in PLAN["perf_requis"].items():
        if perf.get(k) != v: raise Refus(f"{arm} ({name}) : drapeau {k} = {perf.get(k)!r} (attendu {v!r})")
    specs, games = plan_specs(), {}
    for p in d.get("parties", []):
        sp = p.get("spec") or {}; sd = sp.get("_seed")
        if sd not in specs: raise Refus(f"{arm} ({name}) : graine {sd!r} HORS PLAN")
        if _core(sp) != _core(specs[sd]): raise Refus(f"{arm} ({name}) : spec de {sd} differente du plan")
        if sd in games: raise Refus(f"{arm} ({name}) : graine {sd} en double")
        if "error" in p or "win" not in p or "survit" not in p: raise Refus(f"{arm} ({name}) : partie {sd} en erreur technique non resolue")
        games[sd] = p
    missing = sorted(set(specs) - set(games))
    if missing: raise Refus(f"{arm} ({name}) : {len(missing)} paires absentes (ex. {missing[:3]})")
    if len(games) != PLAN["n_paires"]: raise Refus(f"{arm} ({name}) : n = {len(games)} != {PLAN['n_paires']}")
    ident = {k: code.get(k) for k in ("engine_commit", "adapter_sha256")}
    return games, ident, json.dumps(perf, sort_keys=True)


def test(cand, ref, key):
    t = [0, 0, 0, 0]
    for sd in cand:
        a, b = bool(cand[sd][key]), bool(ref[sd][key]); t[0 if a and b else 1 if a else 2 if b else 3] += 1
    n = sum(t); lo, hi = P.newcombe_paired(*t)
    return {"n": n, "n11": t[0], "it4_seul": t[1], "it3_seul": t[2], "n00": t[3], "taux_it4": round((t[0] + t[1]) / n, 4), "taux_it3": round((t[0] + t[2]) / n, 4),
            "diff_pts": round(100 * (t[1] - t[2]) / n, 2), "ic95_pts": [round(100 * lo, 2), round(100 * hi, 2)], "p": P.mcnemar_exact_p(t[1], t[2])}


def describe(cand, ref):
    out = {}
    for b in PLAN["bots"]:
        c = {s: g for s, g in cand.items() if g["spec"]["bots"] == b}; r = {s: ref[s] for s in c}
        out[f"NorthAmerica-{b}"] = {"n": len(c), "victoires_it4": sum(bool(g["win"]) for g in c.values()), "victoires_it3": sum(bool(g["win"]) for g in r.values()),
                                    "survie_it4": sum(bool(g["survit"]) for g in c.values()), "survie_it3": sum(bool(g["survit"]) for g in r.values())}
    return out


def verdict(it4_src, it3_src):
    it4, i4, p4 = load_arm("it4", it4_src); it3, i3, p3 = load_arm("it3", it3_src)
    if i4 != i3 or p4 != p3: raise Refus("identite moteur/adaptateur ou drapeaux de performance differents entre it4 et it3")
    if None in i4.values(): raise Refus("identite moteur/adaptateur absente")
    prim = test(it4, it3, "win"); sec = {"survie_it4_vs_it3": test(it4, it3, "survit")}
    for (k, v), h in zip(sec.items(), P.holm([v["p"] for v in sec.values()], PLAN["alpha"])): v["p_holm"] = h["p_ajuste"]; v["rejet_holm"] = bool(h["rejet"])
    rej = prim["p"] <= PLAN["alpha"]
    v = ("IT4_MEILLEUR : la distillation du professeur sam_pression augmente les victoires de l'eleve (NorthAmerica)" if rej and prim["it4_seul"] > prim["it3_seul"] else
         "IT4_PIRE : la distillation diminue les victoires de l'eleve (resultat a consigner)" if rej else
         "NON CONFIRME (incertain : un test non significatif n'est pas une egalite)")
    return {"plan_sha256": PLAN_SHA256, "code": i4, "primaire_victoires_it4_vs_it3": prim, "secondaires": sec, "descriptif": describe(it4, it3), "verdict": v}


def ident(a_src, b_src):
    """Identite technique : meme bras rejoue deux fois -> issues identiques sur toutes les graines (sinon code 8)."""
    A, B = (json.load(open(x)) if not isinstance(x, dict) else x for x in (a_src, b_src))
    ga = {p["spec"]["_seed"]: p for p in A.get("parties", [])}; gb = {p["spec"]["_seed"]: p for p in B.get("parties", [])}
    if set(ga) != set(gb) or len(ga) != PLAN["identite_technique"]["games"]: raise Refus(f"identite : graines differentes ou n != {PLAN['identite_technique']['games']}")
    if A.get("agent") != B.get("agent"): raise Refus("identite : agents differents")
    bad = [s for s in ga if any(ga[s].get(k) != gb[s].get(k) for k in IDENT_KEYS) or "error" in ga[s] or "error" in gb[s]]
    if bad: raise Refus(f"identite ECHOUEE sur {len(bad)} graine(s) (ex. {sorted(bad)[:3]})")
    return {"identite": "OK", "n": len(ga), "agent": A.get("agent")}


def selftest():
    import random, copy
    rnd = random.Random(0); specs = plan_specs(); ok = {}
    base = {"horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine", "code": {"git_dirty": False, "engine_commit": "e", "adapter_sha256": "a"},
            "profil": {"perf": dict(PLAN["perf_requis"])}}

    def arm(name, gain):
        parts = []
        for sd, sp in specs.items():
            r = random.Random(sd); w3 = r.random() < 0.15; w4 = (r.random() < 0.15 + gain) if r.random() < 0.6 else w3
            w = w4 if name == "it4" else w3
            parts.append({"spec": dict(sp), "win": w, "survit": w or r.random() < 0.8, "end": "win" if w else "x"})
        return {**copy.deepcopy(base), "agent": PLAN["agents"][name], "parties": parts}

    def run(a, b):
        try: return verdict(a, b)["verdict"]
        except Refus as e: return "REFUS " + str(e)
    ok["succes"] = run(arm("it4", 0.25), arm("it3", 0)).startswith("IT4_MEILLEUR")
    ok["nul_non_succes"] = not run(arm("it4", 0.0), arm("it3", 0)).startswith("IT4_MEILLEUR")
    a = arm("it4", .2); a["parties"] = a["parties"][:-1]; ok["refus_manquante"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["parties"].append(copy.deepcopy(a["parties"][0])); ok["refus_doublon"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["code"]["git_dirty"] = True; ok["refus_git_dirty"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["agent"] = "teacher5"; ok["refus_agent"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["code"]["adapter_sha256"] = "b"; ok["refus_adaptateur"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["profil"]["perf"]["OFSI_MASKSTOP"] = "0"; ok["refus_drapeau"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["parties"][5]["error"] = "x"; ok["refus_erreur"] = run(a, arm("it3", 0)).startswith("REFUS")
    a = arm("it4", .2); a["horizon"] = 600; ok["refus_horizon"] = run(a, arm("it3", 0)).startswith("REFUS")
    i = {"agent": "x", "parties": [{"spec": {"_seed": f"bg{99900000 + k}"}, "win": False, "survit": True, "end": "x", "steps": 1, "tick": 2, "tuiles_finales": 3, "vivants_fin": 4} for k in range(1, 11)]}
    try: ok["ident_ok"] = ident(i, copy.deepcopy(i))["identite"] == "OK"
    except Refus: ok["ident_ok"] = False
    j = copy.deepcopy(i); j["parties"][3]["tick"] = 9
    try: ident(i, j); ok["ident_refus"] = False
    except Refus: ok["ident_refus"] = True
    print(json.dumps(ok)); return all(ok.values())


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--it4"); ap.add_argument("--it3"); ap.add_argument("--out"); ap.add_argument("--ident", nargs=2)
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.plan: print(json.dumps({"plan_sha256": PLAN_SHA256, "plan": PLAN}, indent=1)); return 0
    if a.selftest: return 0 if selftest() else 1
    try:
        if a.ident: print(json.dumps(ident(*a.ident))); return 0
        res = verdict(a.it4, a.it3)
    except Refus as e:
        print("REFUS :", e); return 8 if a.ident else 7
    s = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out: pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(a.out).write_text(s)
    print(s); return 0


if __name__ == "__main__": sys.exit(main())
