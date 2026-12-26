"""Verdict UNIQUE et pre-enregistre de la comparaison avec la reference publique (docs/PREREGISTRATION_REF_PUBLIQUE.md, plan reports/plan_ref_publique.json).

REFUSE (code 3) tout ecart au plan : agent, horizon, profil, drapeaux de perf, arbre modifie, graine hors plan ou en double, spec differente,
partie manquante, partie en erreur non resolue, identite moteur/adaptateur differente entre les bras, carte ou bloc de graines interdit.
Les erreurs techniques de la REFERENCE sont comptees (garde-fou) au lieu d'etre refusees : une reimplementation defaillante doit produire
« NON INTERPRETABLE », pas un refus silencieux.

Usage : python ofsi/ext/ref_verdict.py --ref R.json --p1 V5.json --p2 IT2B.json --out reports/ref_publique_verdict.json
"""
import sys, json, hashlib, argparse, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P  # noqa: E402

PLAN_PATH = pathlib.Path(__file__).resolve().parents[2] / "reports" / "plan_ref_publique.json"


class Refus(Exception):
    pass


def load_plan(path=PLAN_PATH):
    raw = pathlib.Path(path).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def plan_specs(plan):
    """Meme ordre que eval_big.specs : cartes > bots > difficultes > parties, graines bg{seed0+k}, k >= 1, par strate."""
    out = {}
    for st in plan["strates"]:
        k = 0
        for m in st["maps"]:
            if m in plan["cartes_interdites"]: raise Refus(f"plan : carte interdite {m}")
            for b in st["bots"]:
                for d in st["difficulties"]:
                    for _ in range(st["games"]):
                        k += 1; sd = st["seed0"] + k
                        for lo, hi in plan["blocs_graines_interdits"]:
                            if lo <= sd <= hi: raise Refus(f"plan : graine {sd} dans un bloc interdit {lo}-{hi}")
                        key = f"bg{sd:08d}"
                        if key in out: raise Refus(f"plan : graine {key} en double entre strates")
                        out[key] = {"map": m, "bots": b, "difficulty": d, "overtime": True, "_seed": key, "_id": k, "_strate": st["nom"]}
                        if st.get("nations", "default") != "default": out[key]["nations"] = st["nations"]
    if len(out) != plan["n_paires"]: raise Refus(f"plan : {len(out)} paires != n_paires {plan['n_paires']}")
    return out


def _core(sp): return {k: sp.get(k) for k in ("map", "bots", "difficulty", "overtime", "_seed", "_id", "nations")}


def load_arm(plan, specs, agent, srcs, tolerate_errors=False):
    """srcs : un ou plusieurs JSON eval_big (une par strate). Retourne (parties par graine, identite, nb erreurs techniques)."""
    games, idents, n_err = {}, set(), 0
    for src in srcs:
        d = json.load(open(src))
        if d.get("agent") != agent: raise Refus(f"{src} : agent {d.get('agent')!r} != {agent!r}")
        if d.get("horizon") != plan["horizon"]: raise Refus(f"{src} : horizon {d.get('horizon')!r} != {plan['horizon']}")
        pf = {"obs_profile": d.get("obs_profile"), "spawnfeat": d.get("spawnfeat") or "legacy", "fracs": d.get("fracs")}
        if pf != plan["profil"]: raise Refus(f"{src} : profil {pf} != {plan['profil']}")
        code = d.get("code") or {}; perf = (d.get("profil") or {}).get("perf") or {}
        if code.get("git_dirty") is not False: raise Refus(f"{src} : git_dirty = {code.get('git_dirty')!r}")
        for k, v in plan["perf_requis"].items():
            if perf.get(k) != v: raise Refus(f"{src} : drapeau {k} = {perf.get(k)!r} (attendu {v!r})")
        idents.add((code.get("engine_commit"), code.get("adapter_sha256")))
        for p in d.get("parties", []):
            sp = p.get("spec") or {}; sd = sp.get("_seed")
            if sd not in specs: raise Refus(f"{src} : graine {sd!r} HORS PLAN")
            if _core(sp) != _core(specs[sd]): raise Refus(f"{src} : spec de {sd} differente du plan")
            if sd in games: raise Refus(f"{src} : graine {sd} en double")
            if "error" in p or "win" not in p or "survit" not in p:
                if not tolerate_errors: raise Refus(f"{src} : partie {sd} en erreur technique non resolue (relancer a l'identique via eval_resume)")
                n_err += 1; p = {"spec": sp, "win": False, "survit": False, "_erreur": True}
            games[sd] = p
    if len(idents) != 1: raise Refus(f"{agent} : identites moteur/adaptateur multiples {sorted(idents)}")
    missing = sorted(set(specs) - set(games))
    if missing: raise Refus(f"{agent} : {len(missing)} paires absentes (ex. {missing[:3]})")
    return games, idents.pop(), n_err


def table(cand, ref, key, seeds):
    t = [0, 0, 0, 0]
    for sd in seeds:
        a, b = bool(cand[sd][key]), bool(ref[sd][key])
        t[0 if a and b else 1 if a else 2 if b else 3] += 1
    return t


def stats(t):
    n = sum(t); b, c = t[1], t[2]
    return {"n": n, "tableau_n11_cand_seul_ref_seul_n00": t, "taux_cand": (t[0] + t[1]) / n, "taux_ref": (t[0] + t[2]) / n,
            "diff": (b - c) / n, "discordance": (b + c) / n, "p_exact": P.mcnemar_exact_p(b, c)}


def ref_null_rate(ref_games):
    dec = nul = 0
    for g in ref_games.values():
        dg = g.get("agent_diag") or {}
        dec += int(dg.get("decisions", 0)); nul += int(dg.get("null_action", 0))
    return (nul / dec) if dec else None, dec, nul


def verdict(plan, specs, ref, cands, n_err_ref):
    seeds = sorted(specs); out = {"comparaisons": {}, "par_strate": {}}
    gf = plan["garde_fou"]; err_rate = n_err_ref / len(seeds); null_rate, dec, nul = ref_null_rate(ref)
    out["garde_fou"] = {"erreurs_techniques_reference": n_err_ref, "taux": err_rate, "decisions_reference": dec, "actions_nulles": nul, "taux_actions_nulles": null_rate,
                        "ref_allowed_ours_not": sum(int((g.get("agent_diag") or {}).get("ref_allowed_ours_not", 0)) for g in ref.values())}
    motifs = []
    if err_rate > gf["erreurs_techniques_max"]: motifs.append(f"erreurs techniques de la reference {err_rate:.3f} > {gf['erreurs_techniques_max']}")
    if null_rate is None: motifs.append("compteur d'actions nulles de la reference absent (agent_diag manquant) : garde-fou non verifiable")
    elif null_rate > gf["actions_nulles_max"]: motifs.append(f"actions nulles de la reference {null_rate:.3f} > {gf['actions_nulles_max']}")
    for pk, cg in cands.items():
        out["comparaisons"][pk] = {"victoires": stats(table(cg, ref, "win", seeds)), "survie_descriptif": stats(table(cg, ref, "survit", seeds))}
        for st in plan["strates"]:
            ss = [s for s in seeds if specs[s]["_strate"] == st["nom"]]
            out["par_strate"].setdefault(pk, {})[st["nom"]] = {"victoires": stats(table(cg, ref, "win", ss)), "survie": stats(table(cg, ref, "survit", ss))}
    keys = sorted(cands); hol = P.holm([out["comparaisons"][k]["victoires"]["p_exact"] for k in keys], plan["alpha_holm"])
    res = {}
    for k, h in zip(keys, hol):
        v = out["comparaisons"][k]["victoires"]; v.update(p_holm=h["p_ajuste"], rejet_holm=bool(h["rejet"]))
        if motifs: res[k] = "NON_INTERPRETABLE"
        elif h["rejet"] and v["diff"] > 0: res[k] = f"{k}_CONFIRMEE"
        elif h["rejet"] and v["diff"] < 0: res[k] = f"{k}_SENS_CONTRAIRE"
        else: res[k] = f"{k}_NON_CONFIRMEE"
    out["verdicts"] = res; out["motifs_non_interpretable"] = motifs
    return out


def run(a):
    plan, plan_sha = load_plan(a.plan or PLAN_PATH); specs = plan_specs(plan)
    ref, id_ref, n_err = load_arm(plan, specs, plan["reference"], a.ref, tolerate_errors=True)
    cands, ids = {}, {id_ref}
    for pk, srcs in (("P1", a.p1), ("P2", a.p2)):
        g, idc, _ = load_arm(plan, specs, plan["candidats"][pk], srcs); cands[pk] = g; ids.add(idc)
    if len(ids) != 1: raise Refus(f"identites moteur/adaptateur differentes entre les bras : {sorted(ids)}")
    out = verdict(plan, specs, ref, cands, n_err); out.update(plan_sha256=plan_sha, plan=plan["id"], identite={"engine_commit": id_ref[0], "adapter_sha256": id_ref[1]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", nargs="+", required=True); ap.add_argument("--p1", nargs="+", required=True); ap.add_argument("--p2", nargs="+", required=True)
    ap.add_argument("--out"); ap.add_argument("--plan")
    a = ap.parse_args(argv)
    try: out = run(a)
    except Refus as e: print("REFUS : " + str(e), flush=True); return 3
    s = json.dumps(out, indent=1, ensure_ascii=False)
    if a.out: pathlib.Path(a.out).write_text(s, encoding="utf-8")
    print(json.dumps({"verdicts": out["verdicts"], "motifs_non_interpretable": out["motifs_non_interpretable"], "plan_sha256": out["plan_sha256"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
