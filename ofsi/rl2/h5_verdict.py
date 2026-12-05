"""Verificateur INDEPENDANT du verdict H5 (it3 vs it2b, seeds 78 000 001+) — STR-086 A.

Applique EXACTEMENT la regle de docs/PREREGISTRATION_IT3.md, sans la modifier apres les donnees :
  - 270 paires exactement (Europe/NorthAmerica/Asia x bots 20,100 x 45), graines bg78000001..bg78000270, horizon 2500, Medium ;
  - co-primaires : victoire et survie ; McNemar exact bilateral ; Holm (alpha = 0,05) ;
  - SUCCES = au moins une co-primaire rejetee DANS LE SENS it3 > it2b ET l'autre differance >= -5 points (garde-fou PONCTUEL,
    PAS une non-inferiorite demontree) ; sinon "H5 non confirmee" ; si la discordance observee est faible : "incertain" (pas une egalite) ;
  - it3 vs v5 : EXPLORATOIRE (Newcombe/McNemar bruts, jamais un succes confirmatoire).
REFUS (exit 7, aucun verdict) : agent/horizon/profil/drapeaux/identite moteur differents, doublon, graine hors plan, paire absente,
partie en erreur technique non resolue, n != 270.  Aucun chiffre de ce module n'est une mesure de force par lui-meme.

Usage : python ofsi/rl2/h5_verdict.py --it3 benchmarks/sel78_it3_n270.json --it2b benchmarks/sel78_it2b_n270.json [--v5 benchmarks/sel78_v5_n270.json] [--out reports/h5_verdict.json]
        python ofsi/rl2/h5_verdict.py --power   # puissance exacte (somme binomiale) pour d = .20/.32/.45 (STR-086 B)"""
import sys, json, math, hashlib, argparse, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

PLAN = {
    "schema": "ofsi-prereg-it3-h5-1",
    "document": "docs/PREREGISTRATION_IT3.md",
    "seed0": 78000000, "maps": ["Europe", "NorthAmerica", "Asia"], "bots": [20, 100], "difficulty": "Medium", "games": 45, "horizon": 2500,
    "n_paires": 270, "alpha_holm": 0.05, "garde_fou_pp": 0.05,
    "profil": {"obs_profile": "v3", "spawnfeat": "share", "fracs": "fine"},
    "perf_requis": {"OFSI_DECODE_SEED": "hash", "OFSI_MASKSTOP": "1", "OFSI_PARAMMASK": "1", "OFSI_NSTART_FIX": "1"},
    "agents": {"it3": "spawngreedy:runs/_snap/spawn_it3_last.pt", "it2b": "spawngreedy:runs/_snap/spawn_it2b_last.pt", "v5": "teacher5"},
}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Refus(Exception):
    code = 7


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
    obs = d.get("obs_profile")
    pf = {"obs_profile": obs, "spawnfeat": d.get("spawnfeat") or "legacy", "fracs": d.get("fracs")}
    if pf != PLAN["profil"]: raise Refus(f"{arm} ({name}) : profil {pf} != {PLAN['profil']}")
    code = d.get("code") or {}; perf = (d.get("profil") or {}).get("perf") or {}
    if code.get("git_dirty") is not False: raise Refus(f"{arm} ({name}) : git_dirty = {code.get('git_dirty')!r}")
    for k, v in PLAN["perf_requis"].items():
        if perf.get(k) != v: raise Refus(f"{arm} ({name}) : drapeau {k} = {perf.get(k)!r} (attendu {v!r})")
    specs, games = plan_specs(), {}
    for p in d.get("parties", []):
        sp = p.get("spec") or {}; sd = sp.get("_seed")
        if sd not in specs: raise Refus(f"{arm} ({name}) : graine {sd!r} HORS PLAN (extension post hoc ou graine etrangere)")
        if _core(sp) != _core(specs[sd]): raise Refus(f"{arm} ({name}) : spec de {sd} differente du plan")
        if sd in games: raise Refus(f"{arm} ({name}) : graine {sd} en double")
        if "error" in p or "win" not in p or "survit" not in p: raise Refus(f"{arm} ({name}) : partie {sd} en erreur technique non resolue (relancer a l'identique via eval_resume)")
        games[sd] = p
    missing = sorted(set(specs) - set(games))
    if missing: raise Refus(f"{arm} ({name}) : {len(missing)} paires absentes (ex. {missing[:3]}) ; n={len(games)} != {PLAN['n_paires']}")
    if len(games) != PLAN["n_paires"]: raise Refus(f"{arm} ({name}) : n = {len(games)} != {PLAN['n_paires']}")
    ident = {k: code.get(k) for k in ("engine_commit", "adapter_sha256")}
    return games, ident, json.dumps(perf, sort_keys=True)


def table(cand, ref, key):
    """[n11, cand-seul, ref-seul, n00]."""
    t = [0, 0, 0, 0]
    for sd in cand:
        a, b = bool(cand[sd][key]), bool(ref[sd][key])
        t[0 if a and b else 1 if a else 2 if b else 3] += 1
    return t


def compare(cand, ref, label):
    out = {}
    for key, nom in (("win", "victoires"), ("survit", "survie")):
        t = table(cand, ref, key); n = sum(t); b, c = t[1], t[2]
        out[nom] = {"n": n, "tableau_n11_cand_seul_ref_seul_n00": t, "taux_cand": (t[0] + t[1]) / n, "taux_ref": (t[0] + t[2]) / n,
                    "diff": (b - c) / n, "discordance": (b + c) / n, "p_exact": P.mcnemar_exact_p(b, c)}
    return out


def verdict(h5):
    nom = ("victoires", "survie"); p = [h5[k]["p_exact"] for k in nom]
    hol = P.holm(p, PLAN["alpha_holm"])
    for k, h in zip(nom, hol): h5[k].update(p_holm=h["p_ajuste"], rejet_holm=bool(h["rejet"]), sens_cand_meilleur=h5[k]["diff"] > 0)
    gf = PLAN["garde_fou_pp"]
    succes = False; motifs = []
    for i, k in enumerate(nom):
        other = nom[1 - i]
        if h5[k]["rejet_holm"] and h5[k]["sens_cand_meilleur"]:
            if h5[other]["diff"] >= -gf - 1e-12: succes = True; motifs.append(f"{k} rejetee (Holm) dans le sens it3>it2b ; {other} diff {h5[other]['diff']*100:+.1f} pp >= -{gf*100:.0f} pp")
            else: motifs.append(f"{k} rejetee mais {other} degradee de {h5[other]['diff']*100:+.1f} pp < -{gf*100:.0f} pp -> echec du garde-fou")
    hid = PLAN.get("id", "H5")
    if succes: v = f"{hid}_CONFIRMEE"
    else:
        dmin = min(h5[k]["discordance"] for k in nom)
        v = f"{hid}_NON_CONFIRMEE_INCERTAIN" if dmin < 0.32 else f"{hid}_NON_CONFIRMEE"
        if not motifs: motifs.append("aucune co-primaire rejetee dans le sens it3>it2b apres Holm" + (" ; discordance observee < 0,32 : resultat INCERTAIN, pas une egalite" if v.endswith("INCERTAIN") else ""))
    return v, motifs


def power_exact(n, d, gain, alpha):
    """Puissance exacte McNemar bilateral, bon sens : D~Bin(n,d), b|D ~ Bin(D, (d+gain)/(2d)) (STR-086 B ; ne tient PAS compte des co-primaires ni du garde-fou)."""
    q = (d + gain) / (2 * d); tot = 0.0
    for D in range(0, n + 1):
        pd = math.comb(n, D) * d ** D * (1 - d) ** (n - D)
        if pd < 1e-14: continue
        s = 0.0
        for b in range(0, D + 1):
            if b > D - b and P.mcnemar_exact_p(b, D - b) <= alpha: s += math.comb(D, b) * q ** b * (1 - q) ** (D - b)
        tot += pd * s
    return tot


def run(a):
    it3, i3, p3 = load_arm("it3", a["it3"]); it2b, i2, p2 = load_arm("it2b", a["it2b"])
    if i3 != i2 or p3 != p2: raise Refus("identite moteur/adaptateur ou drapeaux de performance differents entre it3 et it2b")
    if i3.get("engine_commit") is None or i3.get("adapter_sha256") is None: raise Refus("identite moteur/adaptateur absente")
    h5 = compare(it3, it2b, "it3_vs_it2b"); v, motifs = verdict(h5)
    res = {"plan_sha256": PLAN_SHA256, "plan": PLAN, "verdict": v, "motifs": motifs, "it3_vs_it2b": h5,
           "avertissement": "garde-fou -5 pp = seuil ponctuel, PAS une non-inferiorite statistiquement demontree ; un succes valide la RECETTE entiere (volume, distribution, pas SGD), pas l'effet causal des seuls etats tardifs"}
    if a.get("v5"):
        v5, i5, p5 = load_arm("v5", a["v5"])
        if i5 != i3 or p5 != p3: raise Refus("identite/drapeaux de v5 differents de it3")
        res["exploratoire_it3_vs_v5"] = {"statut": "EXPLORATOIRE (McNemar brut, aucune correction ; jamais un succes confirmatoire)", **compare(it3, v5, "it3_vs_v5")}
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--it3"); ap.add_argument("--it2b"); ap.add_argument("--v5"); ap.add_argument("--out"); ap.add_argument("--power", action="store_true")
    ap.add_argument("--plan-json", help="surcharge du plan (graine, agents, id) pour une autre hypothese pre-enregistree (ex. H6) ; le SHA du plan change")
    a = ap.parse_args(argv)
    if a.plan_json:
        ov = json.load(open(a.plan_json)); global PLAN_SHA256
        for k, v in ov.items():
            if isinstance(v, dict) and isinstance(PLAN.get(k), dict): PLAN[k] = {**PLAN[k], **v}
            else: PLAN[k] = v
        PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if a.power:
        for d in (0.20, 0.32, 0.45): print(f"d={d:.2f} : alpha .05 -> {power_exact(270, d, .10, .05):.4f} ; alpha .025 -> {power_exact(270, d, .10, .025):.4f}")
        return 0
    try: res = run(vars(a))
    except Refus as e: print("REFUS :", e); return 7
    s = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out: pathlib.Path(a.out).write_text(s)
    print(s); return 0


if __name__ == "__main__": sys.exit(main())
