"""Verdict E6 — ablation pre-enregistree de la rupture d'alliance dans `sam_pression` : applique EXACTEMENT docs/PREREGISTRATION_E6.md (plan fige ci-dessous, empreinte PLAN_SHA256).

Bras : temoin = `sam_pression` complet (professeur adopte en NorthAmerica apres E5 : attaque + bateau + rupture) ; bras = `sam_pression` SANS rupture d'alliance (attaque + bateau).
TOUTES les graines du plan sont jouees dans les deux bras (aucune imputation).
Primaire : victoires sans_rupture vs complet, McNemar exact BILATERAL, alpha 0,05, n = 1080 paires (NorthAmerica x 20, 100 bots x 540), une seule analyse.
Secondaire (Holm, alpha 0,05) : survie sans_rupture vs complet.
Controles (REFUS, exit 7) : ceux d'E5 (graine manquante, en erreur, hors plan ou en double ; agent, horizon ou profil differents du plan ; git_dirty vrai ou inconnu ;
adaptateur ou moteur differents ; ofsi/ ou adapter/ differents entre HEAD enregistres ; declenchement different entre bras ; graine non declenchee differente ;
demon EXECUTE, adaptateur et moteur propre identiques dans les metadonnees des deux bras).
Usage : python ofsi/rl2/e6_verdict.py --ctrl reports/e6/complet.json.partial.jsonl --sam reports/e6/sans_rupture.json.partial.jsonl --out reports/e6/verdict.json ; --plan ; --selftest"""
import sys, json, hashlib, argparse, pathlib, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ofsi.rl2 import power as P
from ofsi.rl2.e2_verdict import COMPARE, triggered, mcnemar, describe

PLAN = {"schema": "ofsi-prereg-e6-1", "document": "docs/PREREGISTRATION_E6.md", "seed0": 98000000, "maps": ["NorthAmerica"], "bots": [20, 100], "difficulty": "Medium",
        "games": 540, "horizon": 2500, "n_paires": 1080, "alpha": 0.05,
        "agents": {"ctrl": 'e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": true}',
                   "sam": 'e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": false}'},
        "identite_technique": {"seed0": 98900000, "maps": ["NorthAmerica"], "bots": [20], "games": 10, "bras_rejoues": ["ctrl", "sam"]},
        "graines_techniques_exclues": [98950001, 98999999],
        "profil": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Refus(Exception):
    pass


def plan_seeds(p=None):
    p = p or PLAN; out, k = [], 0
    for m in p["maps"]:
        for b in p["bots"]:
            for _ in range(p["games"]): k += 1; out.append((f"bg{p['seed0'] + k:08d}", m, b))
    return out


def load(path, agent):
    R = {}
    for l in pathlib.Path(path).read_text().splitlines():
        if not l.strip(): continue
        r = json.loads(l)
        if "error" in r: raise Refus(f"{path} : partie en erreur {r.get('spec', {}).get('_seed')}")
        s = r["spec"]["_seed"]
        if s in R: raise Refus(f"{path} : doublon {s}")
        if (r.get("e2") or {}).get("agent_demande") != agent: raise Refus(f"{path} : agent {(r.get('e2') or {}).get('agent_demande')} != plan {agent}")
        if (r.get("integrite") or {}).get("horizon") != PLAN["horizon"]: raise Refus(f"{path} : horizon {(r.get('integrite') or {}).get('horizon')}")
        pr = (r.get("integrite") or {}).get("profil") or {}
        if (pr.get("obs"), pr.get("fracs"), pr.get("spawnfeat")) != ("v3", "fine", "share"): raise Refus(f"{path} : profil {pr.get('obs'), pr.get('fracs'), pr.get('spawnfeat')}")
        R[s] = r
    return R


def check_code(arms, git=True):
    """git_dirty faux partout ; un seul (adaptateur, moteur) ; ofsi/ et adapter/ identiques entre tous les HEAD enregistres."""
    code = [(r.get("integrite") or {}).get("code") or {} for R in arms for r in R.values()]
    if any(k.get("git_dirty") is not False for k in code): raise Refus(f"git_dirty vrai ou inconnu sur {sum(k.get('git_dirty') is not False for k in code)} partie(s)")
    ae = {(k.get("adapter_sha256"), k.get("engine_commit")) for k in code}
    if len(ae) != 1 or None in next(iter(ae)): raise Refus(f"adaptateur/moteur differents ou inconnus : {sorted(map(str, ae))[:3]}")
    heads = sorted({k.get("git_head") for k in code})
    if git:
        for h in heads[1:]:
            if subprocess.run(["git", "diff", "--quiet", heads[0], h, "--", "ofsi", "adapter"], cwd=ROOT).returncode != 0: raise Refus(f"ofsi/ ou adapter/ differents entre {heads[0][:8]} et {h[:8]}")
    return {"adaptateur": next(iter(ae))[0], "moteur": next(iter(ae))[1], "heads": len(heads)}


def pair(ctrl, sam, seeds):
    plan = {s for s, _, _ in seeds}
    for nom, R in (("temoin", ctrl), ("sam", sam)):
        miss = plan - set(R)
        if miss: raise Refus(f"{nom} : {len(miss)} graine(s) du plan manquante(s) (ex. {sorted(miss)[:3]})")
        extra = set(R) - plan
        if extra: raise Refus(f"{nom} : graines hors plan {sorted(extra)[:3]}")
    diff_trig = [s for s in plan if triggered(ctrl[s]) != triggered(sam[s])]
    if diff_trig: raise Refus(f"declenchement different entre bras sur {len(diff_trig)} graine(s) (ex. {sorted(diff_trig)[:3]}) : seuils ou etat initial differents")
    untrig = [s for s in plan if not triggered(sam[s])]
    bad = [s for s in untrig if any(sam[s].get(k) != ctrl[s].get(k) for k in COMPARE)]
    if bad: raise Refus(f"controle de determinisme ECHOUE sur {len(bad)} graine(s) non declenchee(s) (ex. {sorted(bad)[:3]})")
    return {s: (m, b, ctrl[s], sam[s]) for s, m, b in seeds}, {"declenchees": len(plan) - len(untrig), "non_declenchees_identiques": len(untrig)}


def check_meta(paths):
    """Contestation d'E4 : le demon EXECUTE, l'adaptateur et le moteur propre doivent etre identiques dans les metadonnees des deux bras."""
    vals = set()
    for p in paths:
        mp = pathlib.Path(str(p).replace(".partial.jsonl", ".partial.meta.json"))
        if not mp.exists(): raise Refus(f"metadonnees absentes : {mp}")
        pf = (json.loads(mp.read_text()).get("perf") or {})
        if pf.get("engine_dirty") is not False: raise Refus(f"{mp} : moteur modifie ou inconnu")
        vals.add((pf.get("executed_daemon_sha256"), pf.get("adapter_sha256"), pf.get("engine_commit")))
    if len(vals) != 1 or None in next(iter(vals)): raise Refus(f"demon execute / adaptateur / moteur differents ou inconnus entre bras : {sorted(map(str, vals))[:2]}")
    return next(iter(vals))[0]


def verdict(ctrl_p, sam_p, git=True, meta=True):
    seeds = plan_seeds(); ctrl = load(ctrl_p, PLAN["agents"]["ctrl"]); sam = load(sam_p, PLAN["agents"]["sam"])
    code = check_code([ctrl, sam], git=git); pairs, sel = pair(ctrl, sam, seeds)
    if meta: code["demon_execute"] = check_meta([ctrl_p, sam_p])
    prim = mcnemar(pairs, "win"); sec = {"survie_sans_rupture_vs_complet": mcnemar(pairs, "survit")}
    hl = P.holm([v["p"] for v in sec.values()], PLAN["alpha"])
    for (k, v), h in zip(sec.items(), hl): v["p_holm"] = h["p_ajuste"]; v["rejet_holm"] = h["rejet"]
    rej = prim["p"] <= PLAN["alpha"]
    v = ("SANS_RUPTURE_MEILLEUR : retirer la rupture augmente les victoires (NorthAmerica)" if rej and prim["bras_seul"] > prim["temoin_seul"] else
         "RUPTURE_UTILE : retirer la rupture diminue les victoires (resultat a consigner)" if rej else "NON CONFIRME (incertain : un test non significatif n'est pas une egalite)")
    return {"plan_sha256": PLAN_SHA256, "code": code, "selection": sel, "primaire_victoires_sans_rupture_vs_complet": prim, "secondaires": sec, "descriptif": describe(pairs), "verdict": v}


def selftest():
    import tempfile, random
    rnd = random.Random(0); seeds = plan_seeds()
    code = {"git_head": "x", "git_dirty": False, "adapter_sha256": "a", "engine_commit": "e"}

    def rec(s, m, b, agent, win, surv, trig, tick=5000):
        return {"spec": {"_seed": s, "map": m, "bots": b}, "win": win, "survit": surv, "end": "fin", "tick": tick, "steps": 10, "tuiles_hist": [1], "tuiles_finales": 3, "rang": 1, "part_territoire": 0.5,
                "e2": {"agent_demande": agent}, "e2_agent": {"decisions_declenchees": int(trig)}, "integrite": {"horizon": 2500, "profil": {"obs": "v3", "fracs": "fine", "spawnfeat": "share"}, "code": dict(code)}}

    def make(gain):
        C, S = [], []
        for s, m, b in seeds:
            trig = rnd.random() < 0.78; wc = rnd.random() < 0.32; sc = rnd.random() < 0.9
            ws = (rnd.random() < 0.32 + gain) if trig else wc; ss = sc
            C.append(rec(s, m, b, PLAN["agents"]["ctrl"], wc, sc, trig)); S.append(rec(s, m, b, PLAN["agents"]["sam"], ws, ss, trig, tick=5000 + (1 if trig else 0)))
        return C, S

    def run(C, S):
        d = pathlib.Path(tempfile.mkdtemp()); (d / "c").write_text("\n".join(map(json.dumps, C))); (d / "s").write_text("\n".join(map(json.dumps, S)))
        try: return verdict(d / "c", d / "s", git=False, meta=False)["verdict"]
        except Refus as e: return "REFUS " + str(e)
    ok = {}
    C, S = make(0.20); ok["succes"] = run(C, S).startswith("SANS_RUPTURE_MEILLEUR")
    C, S = make(0.0); ok["non_confirme_ou_echec"] = not run(C, S).startswith("SANS_RUPTURE_MEILLEUR")
    C, S = make(0.1); S2 = [dict(r) for r in S]; i = next(k for k, r in enumerate(S2) if not r["e2_agent"]["decisions_declenchees"]); S2[i] = dict(S2[i], tick=1); ok["refus_determinisme"] = run(C, S2).startswith("REFUS")
    ok["refus_manquante"] = run(C, S[:-1]).startswith("REFUS")
    S3 = [json.loads(json.dumps(r)) for r in S]; S3[0]["integrite"]["code"]["git_dirty"] = True; ok["refus_git_dirty"] = run(C, S3).startswith("REFUS")
    S4 = [json.loads(json.dumps(r)) for r in S]; S4[0]["e2"]["agent_demande"] = 'e2:{"e2_mode": "sam"}'; ok["refus_agent"] = run(C, S4).startswith("REFUS")
    C5 = [json.loads(json.dumps(r)) for r in C]; j = next(k for k, r in enumerate(C5) if r["e2_agent"]["decisions_declenchees"]); C5[j]["e2_agent"]["decisions_declenchees"] = 0; C5[j]["tick"] = 5001; ok["refus_declenchement"] = run(C5, S).startswith("REFUS")
    S6 = [json.loads(json.dumps(r)) for r in S]; S6[0]["integrite"]["code"]["adapter_sha256"] = "b"; ok["refus_adaptateur"] = run(C, S6).startswith("REFUS")
    S7 = S + [S[0]]; ok["refus_doublon"] = run(C, S7).startswith("REFUS")
    d = pathlib.Path(tempfile.mkdtemp()); (d / "c.partial.jsonl").write_text("x"); (d / "s.partial.jsonl").write_text("x")
    mk = lambda f, h: (d / f).write_text(json.dumps({"perf": {"engine_dirty": False, "executed_daemon_sha256": h, "adapter_sha256": "a", "engine_commit": "e"}}))
    mk("c.partial.meta.json", "h1"); mk("s.partial.meta.json", "h1")
    try: ok["meta_identiques_ok"] = check_meta([d / "c.partial.jsonl", d / "s.partial.jsonl"]) == "h1"
    except Refus: ok["meta_identiques_ok"] = False
    mk("s.partial.meta.json", "h2")
    try: check_meta([d / "c.partial.jsonl", d / "s.partial.jsonl"]); ok["refus_demon_different"] = False
    except Refus: ok["refus_demon_different"] = True
    print(json.dumps(ok)); return all(ok.values())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ctrl"); ap.add_argument("--sam"); ap.add_argument("--out"); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, sort_keys=True)); print("PLAN_SHA256", PLAN_SHA256); sys.exit(0)
    if a.selftest: ok = selftest(); print("selftest E6", ok); sys.exit(0 if ok else 1)
    try: rep = verdict(a.ctrl, a.sam)
    except Refus as e: print("REFUS :", e, flush=True); sys.exit(7)
    if a.out: pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps({k: rep[k] for k in ("plan_sha256", "selection", "verdict")}, ensure_ascii=False)); print("decision ecrite :", a.out)
