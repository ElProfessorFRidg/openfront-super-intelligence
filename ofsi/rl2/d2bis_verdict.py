"""Verdict D2bis — eleve it5 contre la reference v5 (TeacherV5) : applique EXACTEMENT docs/PREREGISTRATION_D2BIS.md (plan fige, empreinte PLAN_SHA256).

Bras : A = it5 (`spawngreedy:runs/_snap/spawn_it5_last.pt`) ; B = `teacher5` (TeacherV5, reglages par defaut, via eval_big).
Primaire : victoires A vs B, McNemar exact BILATERAL, alpha 0,05, n = 1080 paires (NorthAmerica Medium, 540 x 20 bots + 540 x 100 bots, bloc 84 M), une seule analyse.
Secondaire (Holm, alpha 0,05) : survie A vs B.
Descriptif (sans test) : `end` en 4 modalites par bras + tableau apparie, meme case d'apparition / case differente, phi des victoires, cellules 20/100 bots, machine par graine.
REFUS (exit 7, aucun verdict) : agent/horizon/profil/drapeaux differents du plan, git_dirty vrai ou inconnu, identite moteur/adaptateur differente entre bras,
graine hors plan, doublon, paire absente, partie en erreur technique, `calcul` absent ou non cpu (fp32 pour A), n != 1080, paire jouee sur deux machines differentes
(si la table des machines est fournie).
Identite technique (--ident A B) : un meme bras joue sur deux machines (ou deux fois) doit donner des issues identiques sur les graines techniques (sinon code 8).
Usage : python ofsi/rl2/d2_verdict.py --a benchmarks/d2_it5_n1080.json --b benchmarks/d2_v5_n1080.json [--machines reports/d2/machine_par_graine.json] --out reports/d2/verdict.json
        python ofsi/rl2/d2_verdict.py --ident X.json Y.json ; --plan ; --selftest"""
import sys, json, hashlib, argparse, pathlib, math

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

CKPT_A_SHA256 = "d0533cf1fa4c663ba898d20e894fdebd3a5e9d232fd38affa6371fde820454fa"          # SHA-256 de runs/_snap/spawn_it5_last.pt, ecrit au gel (avant toute partie du bloc 84 M)
PLAN = {
    "schema": "ofsi-prereg-d2bis-1", "document": "docs/PREREGISTRATION_D2BIS.md",
    "seed0": 84000000, "maps": ["NorthAmerica"], "bots": [20, 100], "difficulty": "Medium", "games": 540, "horizon": 2500, "n_paires": 1080, "alpha": 0.05,
    "profil": {"obs_profile": "v3", "spawnfeat": "share", "fracs": "fine"},
    "perf_requis": {"OFSI_DECODE_SEED": "hash", "OFSI_MASKSTOP": "1", "OFSI_PARAMMASK": "1", "OFSI_NSTART_FIX": "1"},
    "agents": {"A": "spawngreedy:runs/_snap/spawn_it5_last.pt", "B": "teacher5"},
    "calcul": {"A": {"device": "cpu", "dtype": "fp32"}, "B": {"device": "cpu", "dtype": None}},
    "device_mode": "cpu", "meme_machine_par_paire": True,
    "version_code": "0fabd38ff740", "checkpoint_A_sha256": CKPT_A_SHA256,
    "paquets": {"taille": 20, "n": 54, "machine": "fixee par paquet a la soumission et ecrite dans la spec ; defaut w_b820a1a1 (cloud, MSI hors ligne au gel) ; si MSI en ligne au gel : p % 3 == 2 -> cloud, sinon MSI", "outil": "ops/d2/d2coord.py",
                "relance": "reprises automatiques du coordinateur (max 3) sur la machine imposee ; machine perdue -> paquet ENTIER (A et B) resoumis sur l'autre machine (_rN)"},
    "copie_canonique": "ops/d2/d2coord.py merge : code = identite du depot local propre (moteur db8bf7c4, test d'identite du 18/12), code_workers garde ; integrite.machine = lease_worker",
    "identite_technique": {"graines": ["bg99990001", "bg99990002"], "maps": ["NorthAmerica"], "bots": [20], "graines_100_bots": ["bg99990003", "bg99990004"], "bras": ["A", "B"], "machines": ["w_b820a1a1", "pipeline_local_db8bf7c4"]},
    "end_modalites": ["win", "loss_winner_other", "dead", "horizon"],
}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
# Amendement 1 (18/12, execution commencee, AUCUNE issue lue ; STR-125/126/127) : le PLAN gele ci-dessus est inchange ; seule l'INTERPRETATION est precisee.
AMEND1 = {
    "date": "2026-12-19", "notes": ["integre d emblee : amendement 1 de D2 (STR-125/126/127)", "spawn_failed : sensibilite publiee (contradicteur D2)"],
    "equivalence_victoires": {"marge_pts": 5.0, "ic": 0.90, "methode": "Newcombe apparie (TOST par IC 90 %), seulement si le McNemar bilateral n'est pas significatif"},
    "survie_decision": "survie A_PIRE (Holm) => it5 ne bat pas v5, quel que soit le resultat des victoires",
    "horizon": "2500 garde comme exception ecrite (comparabilite D1, identite jouee a 2500) ; fins `horizon` publiees a part",
    "machines": "table obligatoire, format {graine: {A: worker, B: worker}} seulement",
    "identite_100_bots": {"graines": ["bg99990003", "bg99990004"], "bots": 100},
}
AMEND1_SHA256 = hashlib.sha256(json.dumps(AMEND1, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
IDENT_KEYS = ("end", "win", "survit", "steps", "tick", "tuiles_finales", "vivants_fin")


class Refus(Exception):
    pass


def plan_specs():
    out, k = {}, 0
    for m in PLAN["maps"]:
        for b in PLAN["bots"]:
            for _ in range(PLAN["games"]):
                k += 1; sd = f"bg{PLAN['seed0'] + k:08d}"
                out[sd] = {"map": m, "bots": b, "difficulty": PLAN["difficulty"], "overtime": True, "_seed": sd, "_id": k}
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
    specs, games, want = plan_specs(), {}, PLAN["calcul"][arm]
    for p in d.get("parties", []):
        sp = p.get("spec") or {}; sd = sp.get("_seed")
        if sd not in specs: raise Refus(f"{arm} ({name}) : graine {sd!r} HORS PLAN")
        if _core(sp) != _core(specs[sd]): raise Refus(f"{arm} ({name}) : spec de {sd} differente du plan")
        if sd in games: raise Refus(f"{arm} ({name}) : graine {sd} en double")
        if "error" in p or "win" not in p or "survit" not in p: raise Refus(f"{arm} ({name}) : partie {sd} en erreur technique non resolue")
        c = p.get("calcul")
        if not isinstance(c, dict) or c.get("device") != want["device"] or c.get("dtype") != want["dtype"]:
            raise Refus(f"{arm} ({name}) : partie {sd} calcul {c!r} != {want} (a relancer, pas a exclure)")
        pa = ((p.get("integrite") or {}).get("code") or {}).get("adapter_sha256")
        if pa != code.get("adapter_sha256"): raise Refus(f"{arm} ({name}) : partie {sd} adaptateur {pa!r} != celui du fichier final")
        games[sd] = p
    missing = sorted(set(specs) - set(games))
    if missing: raise Refus(f"{arm} ({name}) : {len(missing)} paires absentes (ex. {missing[:3]})")
    if len(games) != PLAN["n_paires"]: raise Refus(f"{arm} ({name}) : n = {len(games)} != {PLAN['n_paires']}")
    ident = {k: code.get(k) for k in ("engine_commit", "adapter_sha256")}
    return games, ident, json.dumps(perf, sort_keys=True)


def test(a, b, key):
    t = [0, 0, 0, 0]
    for sd in a:
        x, y = bool(a[sd][key]), bool(b[sd][key]); t[0 if x and y else 1 if x else 2 if y else 3] += 1
    n = sum(t); lo, hi = P.newcombe_paired(*t)
    return {"n": n, "n11": t[0], "A_seul": t[1], "B_seul": t[2], "n00": t[3], "taux_A": round((t[0] + t[1]) / n, 4), "taux_B": round((t[0] + t[2]) / n, 4),
            "diff_pts": round(100 * (t[1] - t[2]) / n, 2), "ic95_pts": [round(100 * lo, 2), round(100 * hi, 2)], "p": P.mcnemar_exact_p(t[1], t[2])}


def _end(g):
    e = g.get("end")
    return e if e in PLAN["end_modalites"] else "autre"


def _spawn(g):
    s = (g.get("integrite") or {}).get("spawn_acceptee")
    return s.get("tile") if isinstance(s, dict) else None


def phi(a, b, key):
    t = [0, 0, 0, 0]
    for sd in a:
        x, y = bool(a[sd][key]), bool(b[sd][key]); t[0 if x and y else 1 if x else 2 if y else 3] += 1
    n11, n10, n01, n00 = t; r1, r0, c1, c0 = n11 + n10, n01 + n00, n11 + n01, n10 + n00
    den = math.sqrt(r1 * r0 * c1 * c0)
    return round((n11 * n00 - n10 * n01) / den, 4) if den else None


def describe(a, b, machines=None):
    mods = PLAN["end_modalites"] + ["autre"]
    out = {"end_A": {m: 0 for m in mods}, "end_B": {m: 0 for m in mods}, "end_apparie": {f"{x}|{y}": 0 for x in mods for y in mods}}
    for sd in a:
        ea, eb = _end(a[sd]), _end(b[sd]); out["end_A"][ea] += 1; out["end_B"][eb] += 1; out["end_apparie"][f"{ea}|{eb}"] += 1
    out["end_apparie"] = {k: v for k, v in out["end_apparie"].items() if v}
    grp = {"meme_case": [], "case_differente": [], "inconnue": []}
    for sd in a:
        sa, sb = _spawn(a[sd]), _spawn(b[sd])
        grp["inconnue" if sa is None or sb is None else "meme_case" if sa == sb else "case_differente"].append(sd)
    out["apparition"] = {k: ({"n": len(v), "victoires_A": sum(bool(a[s]["win"]) for s in v), "victoires_B": sum(bool(b[s]["win"]) for s in v)} if v else {"n": 0}) for k, v in grp.items()}
    out["phi_victoires"] = phi(a, b, "win")
    out["cellules"] = {}
    for bots in PLAN["bots"]:
        c = [s for s in a if a[s]["spec"]["bots"] == bots]
        out["cellules"][f"NorthAmerica-{bots}"] = {"n": len(c), "victoires_A": sum(bool(a[s]["win"]) for s in c), "victoires_B": sum(bool(b[s]["win"]) for s in c),
                                                   "survie_A": sum(bool(a[s]["survit"]) for s in c), "survie_B": sum(bool(b[s]["survit"]) for s in c)}
    if machines:
        by = {}
        for s in a:
            m = machines[s]; r = by.setdefault(m, {"n": 0, "victoires_A": 0, "victoires_B": 0})
            r["n"] += 1; r["victoires_A"] += bool(a[s]["win"]); r["victoires_B"] += bool(b[s]["win"])
        out["machines"] = by
    return out


def check_machines(machines):
    """machines : {graine: worker} ou {graine: {"A": worker, "B": worker}} ; les deux bras d'une graine doivent etre sur la meme machine."""
    if machines is None: raise Refus("machines : table obligatoire (amendement 1)")
    specs, flat = plan_specs(), {}
    for sd in specs:
        m = machines.get(sd)
        if m is None: raise Refus(f"machines : graine {sd} sans machine")
        if not isinstance(m, dict) or not m.get("A") or not m.get("B"): raise Refus(f"machines : graine {sd} : format {{A: worker, B: worker}} exige (amendement 1)")
        if m.get("A") != m.get("B"): raise Refus(f"machines : graine {sd} jouee sur deux machines ({m.get('A')} / {m.get('B')})")
        m = m.get("A")
        flat[sd] = m
    return flat


def verdict(a_src, b_src, machines=None):
    A, ia, pa = load_arm("A", a_src); B, ib, pb = load_arm("B", b_src)
    if ia != ib or pa != pb: raise Refus("identite moteur/adaptateur ou drapeaux de performance differents entre A et B")
    if None in ia.values(): raise Refus("identite moteur/adaptateur absente")
    mflat = check_machines(machines if not isinstance(machines, (str, pathlib.Path)) else json.load(open(machines)))
    prim = test(A, B, "win"); sec = {"survie_A_vs_B": test(A, B, "survit")}
    for (k, v), h in zip(sec.items(), P.holm([v["p"] for v in sec.values()], PLAN["alpha"])): v["p_holm"] = h["p_ajuste"]; v["rejet_holm"] = bool(h["rejet"])
    rej = prim["p"] <= PLAN["alpha"]
    t = [prim["n11"], prim["A_seul"], prim["B_seul"], prim["n00"]]; lo90, hi90 = P.newcombe_paired(*t, conf=AMEND1["equivalence_victoires"]["ic"])
    m = AMEND1["equivalence_victoires"]["marge_pts"]; prim["ic90_pts"] = [round(100 * lo90, 2), round(100 * hi90, 2)]
    prim["equivalent_marge"] = bool(-m < 100 * lo90 and 100 * hi90 < m)
    sv = sec["survie_A_vs_B"]; surv_pire = sv["rejet_holm"] and sv["A_seul"] < sv["B_seul"]; surv_mieux = sv["rejet_holm"] and sv["A_seul"] > sv["B_seul"]
    vic = ("A_MEILLEUR" if rej and prim["A_seul"] > prim["B_seul"] else "A_PIRE" if rej else "EQUIVALENT_5PTS" if prim["equivalent_marge"] else "NON_CONCLUANT")
    if vic == "A_MEILLEUR" and not surv_pire:
        v = "A_MEILLEUR : it5 gagne plus souvent que v5 sans mourir plus (NorthAmerica Medium ; « battre les references » : partiel, contre v5 seulement, une carte)"
    elif vic == "A_MEILLEUR":
        v = "A_MEILLEUR_VICTOIRES_MAIS_SURVIE_PIRE : it5 gagne plus mais meurt plus que v5 ; ne compte PAS comme battre v5 (amendement 1)"
    elif vic == "A_PIRE":
        v = "A_PIRE : it5 gagne moins que v5 (la distillation continue ; la distillation continue)"
    elif vic == "EQUIVALENT_5PTS":
        v = ("EQUIVALENT_5PTS : victoires it5 et v5 equivalentes a +/-5 pts (IC 90 %)" + (" ; survie it5 PIRE (Holm) : it5 ne bat pas v5" if surv_pire else " ; survie it5 MEILLEURE (Holm)" if surv_mieux else " ; survie non tranchee"))
    else:
        v = "NON_CONCLUANT : ni difference ni equivalence a +/-5 pts sur les victoires" + (" ; survie it5 PIRE (Holm)" if surv_pire else "")
    sf = sorted(s for s in A if A[s].get("end") == "spawn_failed" or B[s].get("end") == "spawn_failed")       # sensibilite (descriptive, ne change pas la decision)
    sens = test({s: g for s, g in A.items() if s not in sf}, {s: g for s, g in B.items() if s not in sf}, "win") if sf else None
    out_sf = {"paires_spawn_failed": sf, "n_A": sum(A[s].get("end") == "spawn_failed" for s in A), "n_B": sum(B[s].get("end") == "spawn_failed" for s in B), "primaire_sans_ces_paires": sens}
    return {"plan_sha256": PLAN_SHA256, "amendement1_sha256": AMEND1_SHA256, "sensibilite_spawn_failed": out_sf, "classe_victoires": vic, "survie_pire": surv_pire, "bras": PLAN["agents"], "code": ia, "primaire_victoires_A_vs_B": prim, "secondaires": sec, "descriptif": describe(A, B, mflat), "verdict": v}


def ident(x_src, y_src):
    """Identite technique : meme bras sur deux machines (ou deux fois) -> issues identiques sur les graines techniques (sinon code 8)."""
    X, Y = (json.load(open(s)) if not isinstance(s, dict) else s for s in (x_src, y_src))
    gx0 = {p["spec"]["_seed"] for p in X.get("parties", [])}
    want = set(AMEND1["identite_100_bots"]["graines"]) if gx0 & set(AMEND1["identite_100_bots"]["graines"]) else set(PLAN["identite_technique"]["graines"])
    gx = {p["spec"]["_seed"]: p for p in X.get("parties", [])}; gy = {p["spec"]["_seed"]: p for p in Y.get("parties", [])}
    if set(gx) != want or set(gy) != want: raise Refus(f"identite : graines {sorted(gx)} / {sorted(gy)} != {sorted(want)}")
    if X.get("agent") != Y.get("agent"): raise Refus("identite : agents differents")
    if X.get("horizon") != PLAN["horizon"] or Y.get("horizon") != PLAN["horizon"]: raise Refus("identite : horizon different du plan")
    for s in want:
        for g in (gx[s], gy[s]):
            if "error" in g: raise Refus(f"identite : partie {s} en erreur")
            c = g.get("calcul") or {}
            if c.get("device") != "cpu": raise Refus(f"identite : partie {s} calcul {c!r} (cpu attendu)")
    bad = [s for s in want if any(gx[s].get(k) != gy[s].get(k) for k in IDENT_KEYS)]
    if bad: raise Refus(f"identite ECHOUEE sur {len(bad)} graine(s) (ex. {sorted(bad)[:3]})")
    return {"identite": "OK", "n": len(want), "agent": X.get("agent")}


def selftest():
    import random, copy
    specs = plan_specs(); ok = {}
    base = {"horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine", "code": {"git_dirty": False, "engine_commit": "e", "adapter_sha256": "a"},
            "profil": {"perf": dict(PLAN["perf_requis"])}}

    def arm(name, gain, surv=0.8):
        parts = []
        for sd, sp in specs.items():
            r = random.Random(sd); wb = r.random() < 0.3; wa = (r.random() < 0.3 + gain) if r.random() < 0.6 else wb
            w = wa if name == "A" else wb; tile = r.randrange(5) if name == "A" else r.randrange(5)
            parts.append({"spec": dict(sp), "win": w, "survit": w or r.random() < (surv if name == "A" else 0.8), "end": "win" if w else r.choice(["dead", "loss_winner_other", "horizon"]),
                          "calcul": dict(PLAN["calcul"][name]), "integrite": {"spawn_acceptee": {"tile": tile}, "code": {"adapter_sha256": "a"}}})
        return {**copy.deepcopy(base), "agent": PLAN["agents"][name], "parties": parts}

    MOK = {sd: {"A": "w1", "B": "w1"} for sd in specs}

    def run(a, b, m=MOK):
        try: return verdict(a, b, m)["verdict"]
        except Refus as e: return "REFUS " + str(e)
    ok["succes"] = run(arm("A", 0.2), arm("B", 0)).startswith("A_MEILLEUR")
    ok["pire"] = run(arm("A", -0.25), arm("B", 0)).startswith("A_PIRE")
    ok["nul_non_succes"] = not run(arm("A", 0.0), arm("B", 0)).startswith("A_MEILLEUR")
    a = arm("A", .2); a["parties"] = a["parties"][:-1]; ok["refus_manquante"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["parties"].append(copy.deepcopy(a["parties"][0])); ok["refus_doublon"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["code"]["git_dirty"] = True; ok["refus_git_dirty"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["agent"] = "teacher5"; ok["refus_agent"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["code"]["adapter_sha256"] = "b"; ok["refus_adaptateur"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["profil"]["perf"]["OFSI_MASKSTOP"] = "0"; ok["refus_drapeau"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["parties"][5]["error"] = "x"; ok["refus_erreur"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["horizon"] = 6000; ok["refus_horizon"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["parties"][7]["calcul"] = {"device": "cuda:0", "dtype": "fp32"}; ok["refus_calcul_cuda"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["parties"][8]["calcul"] = {"device": "cpu", "dtype": "bf16"}; ok["refus_calcul_bf16"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); del a["parties"][9]["calcul"]; ok["refus_calcul_absent"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["parties"][11]["integrite"]["code"]["adapter_sha256"] = "z"; ok["refus_adaptateur_partie"] = run(a, arm("B", 0)).startswith("REFUS")
    a = arm("A", .2); a["parties"][10]["spec"]["_seed"] = "bg99000001"; ok["refus_hors_plan"] = run(a, arm("B", 0)).startswith("REFUS")
    m = {sd: {"A": "w1", "B": "w1"} for sd in specs}; ok["machines_ok"] = run(arm("A", .2), arm("B", 0), m).startswith("A_MEILLEUR")
    m2 = copy.deepcopy(m); m2["bg84000005"]["B"] = "w2"; ok["refus_deux_machines"] = run(arm("A", .2), arm("B", 0), m2).startswith("REFUS")
    m3 = dict(m); del m3["bg84000006"]; ok["refus_machine_absente"] = run(arm("A", .2), arm("B", 0), m3).startswith("REFUS")
    ok["refus_machines_absentes"] = run(arm("A", .2), arm("B", 0), None).startswith("REFUS")
    ok["refus_machines_format_plat"] = run(arm("A", .2), arm("B", 0), {sd: "w1" for sd in specs}).startswith("REFUS")
    ok["equivalent"] = run(arm("A", 0.0), arm("B", 0)).startswith("EQUIVALENT_5PTS")
    ok["equivalent_survie_pire"] = "survie it5 PIRE" in run(arm("A", 0.0, surv=0.4), arm("B", 0))
    ok["meilleur_mais_survie_pire"] = run(arm("A", 0.2, surv=0.1), arm("B", 0)).startswith("A_MEILLEUR_VICTOIRES_MAIS_SURVIE_PIRE")
    r = verdict(arm("A", .2), arm("B", 0), MOK)["descriptif"]
    ok["descriptif_complet"] = (sum(r["end_A"].values()) == 1080 and sum(r["end_apparie"].values()) == 1080 and sum(v["n"] for v in r["apparition"].values()) == 1080
                                and r["phi_victoires"] is not None and r["machines"]["w1"]["n"] == 1080 and sum(c["n"] for c in r["cellules"].values()) == 1080)
    i = {"agent": "teacher5", "horizon": 2500, "parties": [{"spec": {"_seed": s}, "win": False, "survit": True, "end": "dead", "steps": 1, "tick": 2, "tuiles_finales": 3,
                                                            "vivants_fin": 4, "calcul": {"device": "cpu", "dtype": None}} for s in PLAN["identite_technique"]["graines"]]}
    try: ok["ident_ok"] = ident(i, copy.deepcopy(i))["identite"] == "OK"
    except Refus: ok["ident_ok"] = False
    j = copy.deepcopy(i); j["parties"][1]["tick"] = 9
    try: ident(i, j); ok["ident_refus"] = False
    except Refus: ok["ident_refus"] = True
    i100 = copy.deepcopy(i)
    for g, sd in zip(i100["parties"], AMEND1["identite_100_bots"]["graines"]): g["spec"]["_seed"] = sd
    try: ok["ident_100_ok"] = ident(i100, copy.deepcopy(i100))["identite"] == "OK"
    except Refus: ok["ident_100_ok"] = False
    j = copy.deepcopy(i); j["parties"][0]["calcul"] = {"device": "cuda:0"}
    try: ident(i, j); ok["ident_refus_cuda"] = False
    except Refus: ok["ident_refus_cuda"] = True
    print(json.dumps(ok)); return all(ok.values())


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--a"); ap.add_argument("--b"); ap.add_argument("--machines"); ap.add_argument("--out"); ap.add_argument("--ident", nargs=2)
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.plan: print(json.dumps({"plan_sha256": PLAN_SHA256, "plan": PLAN}, indent=1)); return 0
    if a.selftest: return 0 if selftest() else 1
    try:
        if a.ident: print(json.dumps(ident(*a.ident))); return 0
        res = verdict(a.a, a.b, a.machines)
    except Refus as e:
        print("REFUS :", e); return 8 if a.ident else 7
    s = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out: pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(a.out).write_text(s)
    print(s); return 0


if __name__ == "__main__": sys.exit(main())
