"""Verdict E2 (STR-088 §B) — applique EXACTEMENT docs/PREREGISTRATION_E2.md (plan fige ci-dessous, empreinte PLAN_SHA256 citee dans le pre-enregistrement).

Entrees : bras temoin (v5 via TeacherV5E2 mode none, TOUTES les graines du plan) et bras E2 (graines declenchees + 20 graines de controle non declenchees).
Imputation PRE-ENREGISTREE : une graine NON declenchee dans le temoin est, par construction, jouee a l'identique par le bras (meme etat, meme regle non declenchee,
moteur deterministe) ; son issue est donc celle du temoin, A CONDITION que les 20 graines de controle rejouees soient IDENTIQUES au temoin sur
(fin, victoire, survie, tick, decisions, tuiles_hist, tuiles finales, rang, part). Une seule difference -> REFUS (toutes les graines doivent etre jouees).
Primaire : victoires hold vs temoin, McNemar exact bilateral, alpha 0,05, n = 360 paires (NorthAmerica, Europe x 20, 100 bots x 90).
Secondaires (famille Holm, alpha 0,05) : survie hold vs temoin ; victoires sam vs hold (budget egal) ; victoires cap vs temoin (si joue).
Descriptif : par cellule, Asia (controle negatif « sans menace mure »), MIRV recus / tuiles retirees / interceptions (evenements), or non depense, villes.
REFUS (exit 7) : plan, agent, horizon ou profil differents ; graine manquante ou en erreur ; controle de determinisme echoue.
Usage : python ofsi/rl2/e2_verdict.py --ctrl reports/e2/ctrl.partial.jsonl --hold reports/e2/hold.partial.jsonl [--sam ...] [--cap ...] [--out reports/e2/verdict.json] ; --plan pour afficher le plan."""
import sys, json, hashlib, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

PLAN = {"schema": "ofsi-prereg-e2-1", "document": "docs/PREREGISTRATION_E2.md", "seed0": 92000000, "maps": ["NorthAmerica", "Europe"], "bots": [20, 100], "difficulty": "Medium", "games": 90,
        "horizon": 2500, "n_paires": 360, "alpha": 0.05, "controle_determinisme": 20,
        "agents": {"ctrl": 'e2:{"e2_mode": "none"}', "hold": 'e2:{"e2_mode": "hold", "trig_share": 0.25}', "sam": 'e2:{"e2_mode": "sam", "trig_share": 0.25}', "cap": 'e2:{"e2_mode": "cap", "trig_share": 0.25, "cap_pct": 63}'},
        "asia_controle_negatif": {"seed0": 92001000, "maps": ["Asia"], "bots": [20, 100], "games": 30},
        "profil": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
COMPARE = ("end", "win", "survit", "tick", "steps", "tuiles_hist", "tuiles_finales", "rang", "part_territoire")


class Refus(Exception):
    pass


def plan_seeds(block="main"):
    if block == "main": seed0, maps, bots, games = PLAN["seed0"], PLAN["maps"], PLAN["bots"], PLAN["games"]
    else: a = PLAN["asia_controle_negatif"]; seed0, maps, bots, games = a["seed0"], a["maps"], a["bots"], a["games"]
    out, k = [], 0
    for m in maps:
        for b in bots:
            for _ in range(games): k += 1; out.append((f"bg{seed0 + k:08d}", m, b))
    return out


def load(path, agent=None):
    """path : un fichier .partial.jsonl ou plusieurs separes par des virgules (amendement A2 : bras = selection initiale + graines restantes ; doublon -> REFUS)."""
    R = {}
    lines = [l for one in str(path).split(",") for l in pathlib.Path(one).read_text().splitlines()]
    for l in lines:
        if not l.strip(): continue
        r = json.loads(l)
        if "error" in r: raise Refus(f"{path} : partie en erreur {r['spec']['_seed']}")
        s = r["spec"]["_seed"]
        if s in R: raise Refus(f"{path} : doublon {s}")
        if agent is not None and (r.get("e2") or {}).get("agent_demande") != agent: raise Refus(f"{path} : agent {(r.get('e2') or {}).get('agent_demande')} != plan {agent}")
        if r.get("integrite", {}).get("horizon", PLAN["horizon"]) != PLAN["horizon"]: raise Refus(f"{path} : horizon")
        R[s] = r
    return R


def triggered(r): return bool((r.get("e2_agent") or {}).get("decisions_declenchees"))


def pair_arm(ctrl, arm, seeds, n_check=None):
    """Issues appariees (ctrl, arm) par graine, avec imputation des graines non declenchees apres controle de determinisme."""
    n_check = PLAN["controle_determinisme"] if n_check is None else n_check
    untrig = [s for s, _, _ in seeds if not triggered(ctrl[s])]; check = untrig[:n_check]
    bad = [s for s in check if s not in arm or any(arm[s].get(k) != ctrl[s].get(k) for k in COMPARE)]
    if bad: raise Refus(f"controle de determinisme ECHOUE ou incomplet sur {len(bad)} graine(s) non declenchee(s) (ex. {bad[:3]}) : jouer toutes les graines")
    out = {}
    for s, m, b in seeds:
        c = ctrl[s]
        if triggered(c):
            if s not in arm: raise Refus(f"graine declenchee {s} absente du bras")
            a = arm[s]
        else: a = arm.get(s, c)                                   # imputation pre-enregistree (identite verifiee sur les graines de controle)
        out[s] = (m, b, c, a)
    return out, {"non_declenchees": len(untrig), "controle_determinisme": len(check), "declenchees": len(seeds) - len(untrig)}


def pair_arm_complet(ctrl, arm, seeds):
    """Amendement A2 (docs/PREREGISTRATION_E2.md) : le temoin a ete joue avec le seuil fantome par defaut (0,40) au lieu de 0,25, donc
    « non declenchee dans le temoin » n'implique pas « non declenchee dans le bras ». Remede fige AVANT toute lecture d'issue : TOUTES les graines du plan
    sont jouees dans le bras (aucune imputation) ; controle de determinisme = TOUTES les graines non declenchees PAR LE BRAS LUI-MEME (seuil 0,25)
    doivent etre identiques au temoin ; et toute graine declenchee dans le temoin (0,40) doit l'etre dans le bras (0,25 <= 0,40). Un seul ecart -> REFUS."""
    miss = [s for s, _, _ in seeds if s not in arm]
    if miss: raise Refus(f"A2 : {len(miss)} graine(s) du plan absente(s) du bras (ex. {miss[:3]}) : toutes les graines doivent etre jouees")
    extra = set(arm) - {s for s, _, _ in seeds}
    if extra: raise Refus(f"A2 : graines hors plan dans le bras : {sorted(extra)[:3]}")
    untrig = [s for s, _, _ in seeds if not triggered(arm[s])]
    bad = [s for s in untrig if any(arm[s].get(k) != ctrl[s].get(k) for k in COMPARE)]
    if bad: raise Refus(f"A2 : controle de determinisme ECHOUE sur {len(bad)} graine(s) non declenchee(s) par le bras (ex. {bad[:3]})")
    incoh = [s for s, _, _ in seeds if triggered(ctrl[s]) and not triggered(arm[s])]
    if incoh: raise Refus(f"A2 : {len(incoh)} graine(s) declenchee(s) a 0,40 dans le temoin mais pas a 0,25 dans le bras (ex. {incoh[:3]})")
    out = {s: (m, b, ctrl[s], arm[s]) for s, m, b in seeds}
    return out, {"regle": "A2 (toutes les graines jouees, aucune imputation)", "non_declenchees_bras": len(untrig), "controle_determinisme": len(untrig), "declenchees_bras": len(seeds) - len(untrig),
                 "declenchees_temoin_seuil_040": sum(1 for s, _, _ in seeds if triggered(ctrl[s]))}


def mcnemar(pairs, key):
    n11 = n10 = n01 = n00 = 0
    for m, b, c, a in pairs.values():
        x, y = bool(a.get(key)), bool(c.get(key))
        if x and y: n11 += 1
        elif x: n10 += 1
        elif y: n01 += 1
        else: n00 += 1
    n = n11 + n10 + n01 + n00; p = P.mcnemar_exact_p(n10, n01); lo, hi = P.newcombe_paired(n11, n10, n01, n00)
    return {"n": n, "n11": n11, "bras_seul": n10, "temoin_seul": n01, "n00": n00, "diff_pts": round(100 * (n10 - n01) / max(1, n), 2), "ic95_pts": [round(100 * lo, 2), round(100 * hi, 2)], "p": p}


def describe(pairs):
    """Descriptif par cellule et indicateurs d'evenements (moyennes sur les graines declenchees)."""
    cells = {}
    for s, (m, b, c, a) in pairs.items():
        d = cells.setdefault(f"{m}-{b}", {"n": 0, "victoires_temoin": 0, "victoires_bras": 0, "survie_temoin": 0, "survie_bras": 0})
        d["n"] += 1; d["victoires_temoin"] += bool(c["win"]); d["victoires_bras"] += bool(a["win"]); d["survie_temoin"] += bool(c["survit"]); d["survie_bras"] += bool(a["survit"])
    trig = [(c, a) for (m, b, c, a) in pairs.values() if triggered(a)]          # A2 : declenchement du BRAS (seuil 0,25)
    ev = lambda r, k: (r.get("e2") or {}).get(k) or 0
    mean = lambda v: round(sum(v) / len(v), 2) if v else None
    return {"cellules": cells, "declenchees": {"n": len(trig),
            "mirv_sur_agent_moy": {"temoin": mean([ev(c, "mirv_sur_agent") for c, a in trig]), "bras": mean([ev(a, "mirv_sur_agent") for c, a in trig])},
            "tuiles_retirees_par_mirv_moy": {"temoin": mean([ev(c, "mirv_sur_agent_tuiles_retirees") for c, a in trig]), "bras": mean([ev(a, "mirv_sur_agent_tuiles_retirees") for c, a in trig])},
            "ogives_interceptees_moy": {"temoin": mean([ev(c, "mirv_sur_agent_interceptees") for c, a in trig]), "bras": mean([ev(a, "mirv_sur_agent_interceptees") for c, a in trig])},
            "part_finale_moy": {"temoin": mean([c.get("part_territoire") or 0 for c, a in trig]), "bras": mean([a.get("part_territoire") or 0 for c, a in trig])}}}


def verdict(ctrl_p, hold_p, sam_p=None, cap_p=None):
    seeds = plan_seeds(); ctrl = load(ctrl_p, PLAN["agents"]["ctrl"])
    miss = [s for s, _, _ in seeds if s not in ctrl]
    if miss: raise Refus(f"temoin incomplet : {len(miss)} graines manquantes")
    extra = set(ctrl) - {s for s, _, _ in seeds}
    if extra: raise Refus(f"graines hors plan dans le temoin : {sorted(extra)[:3]}")
    hold = load(hold_p, PLAN["agents"]["hold"]); ph, info_h = pair_arm_complet(ctrl, hold, seeds)
    prim = mcnemar(ph, "win"); rep = {"plan_sha256": PLAN_SHA256, "amendements": ["A1 (borne SAM)", "A2 (toutes les graines jouees ; determinisme sur les graines non declenchees par le bras)"], "primaire_victoires_hold_vs_temoin": prim, "selection_hold": info_h}
    sec = {"survie_hold_vs_temoin": mcnemar(ph, "survit")}
    if sam_p:
        sam = load(sam_p, PLAN["agents"]["sam"]); ps, info_s = pair_arm_complet(ctrl, sam, seeds); rep["selection_sam"] = info_s
        pair_sh = {s: (m, b, ph[s][3], ps[s][3]) for s, (m, b, c, a) in ps.items()}     # bras = sam, reference = hold (budget egal)
        sec["victoires_sam_vs_hold"] = mcnemar(pair_sh, "win"); rep["descriptif_sam"] = describe(ps)
    if cap_p:
        cap = load(cap_p, PLAN["agents"]["cap"]); pc, info_c = pair_arm_complet(ctrl, cap, seeds); rep["selection_cap"] = info_c
        sec["victoires_cap_vs_temoin"] = mcnemar(pc, "win"); rep["descriptif_cap"] = describe(pc)
    hl = P.holm([v["p"] for v in sec.values()], PLAN["alpha"])
    for (k, v), h in zip(sec.items(), hl): v["p_holm"] = h["p_ajuste"]; v["rejet_holm"] = h["rejet"]
    rep["secondaires"] = sec; rep["descriptif_hold"] = describe(ph)
    rej = prim["p"] <= PLAN["alpha"]
    rep["verdict"] = ("SUCCES : hold > temoin sur les victoires" if rej and prim["bras_seul"] > prim["temoin_seul"] else
                      "ECHEC (hold < temoin, resultat negatif a consigner)" if rej else "NON CONFIRME (incertain : un test non significatif n'est pas une egalite)")
    return rep


def selftest():
    """Donnees SYNTHETIQUES (aucune partie) : imputation, controle de determinisme, refus."""
    seeds = plan_seeds(); mk = lambda s, win, trig, agent, tick=1000: {"spec": {"_seed": s}, "win": win, "survit": True, "end": "win" if win else "loss_winner_other", "tick": tick, "steps": 10, "tuiles_hist": [1],
                                                                         "tuiles_finales": 5, "rang": 1, "part_territoire": .5, "e2": {"agent_demande": agent}, "e2_agent": {"decisions_declenchees": int(trig)}}
    ctrl = {s: mk(s, i % 3 == 0, i % 2 == 0, PLAN["agents"]["ctrl"]) for i, (s, _, _) in enumerate(seeds)}
    hold = {s: mk(s, (i % 3 == 0) or (i % 8 == 0), True, PLAN["agents"]["hold"]) for i, (s, _, _) in enumerate(seeds) if i % 2 == 0}
    untrig = [s for i, (s, _, _) in enumerate(seeds) if i % 2 == 1][:20]
    for s in untrig: hold[s] = dict(ctrl[s], e2={"agent_demande": PLAN["agents"]["hold"]})
    p, info = pair_arm(ctrl, hold, seeds); assert info["declenchees"] == 180 and info["controle_determinisme"] == 20
    m = mcnemar(p, "win"); assert m["n"] == 360 and m["temoin_seul"] == 0 and m["bras_seul"] > 0, m
    bad = dict(hold); bad[untrig[3]] = dict(hold[untrig[3]], tick=999)
    try: pair_arm(ctrl, bad, seeds); raise AssertionError("determinisme non verifie")
    except Refus: pass
    miss = {k: v for k, v in hold.items() if k != seeds[0][0]}
    try: pair_arm(ctrl, miss, seeds); raise AssertionError("graine declenchee manquante non refusee")
    except Refus: pass
    # ---- A2 : toutes les graines jouees ; une graine non declenchee a 0,40 dans le temoin peut l'etre a 0,25 dans le bras (et alors differer)
    full = {s: dict(ctrl[s], e2={"agent_demande": PLAN["agents"]["hold"]}) for s, _, _ in seeds}
    for i, (s, _, _) in enumerate(seeds):
        if i % 2 == 0: full[s] = hold[s]
    late = [s for i, (s, _, _) in enumerate(seeds) if i % 2 == 1][5:12]                       # declenchees seulement a 0,25 : issue differente, legitime
    for s in late: full[s] = dict(full[s], tick=1234, win=not full[s]["win"], e2_agent={"decisions_declenchees": 3})
    p2, i2 = pair_arm_complet(ctrl, full, seeds); assert i2["declenchees_bras"] == 187 and i2["controle_determinisme"] == 173, i2
    assert pair_arm_complet.__doc__ and len(p2) == 360
    for broken, why in ((dict(full, **{late[0] + "x": full[late[0]]}), "hors plan"), ({k: v for k, v in full.items() if k != seeds[1][0]}, "manquante"),
                        (dict(full, **{seeds[1][0]: dict(full[seeds[1][0]], tick=1)}), "determinisme"),
                        (dict(full, **{seeds[0][0]: dict(full[seeds[0][0]], e2_agent={"decisions_declenchees": 0})}), "incoherence 0,40/0,25")):
        try: pair_arm_complet(ctrl, broken, seeds); raise AssertionError(f"A2 non refuse : {why}")
        except Refus: pass
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ctrl"); ap.add_argument("--hold"); ap.add_argument("--sam"); ap.add_argument("--cap"); ap.add_argument("--out"); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1)); print("PLAN_SHA256", PLAN_SHA256); sys.exit(0)
    if a.selftest: print("selftest", selftest()); sys.exit(0)
    try: rep = verdict(a.ctrl, a.hold, a.sam, a.cap)
    except Refus as e: print("REFUS :", e); sys.exit(7)
    print(json.dumps({k: rep[k] for k in ("primaire_victoires_hold_vs_temoin", "secondaires", "verdict")}, indent=1))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, default=str))
