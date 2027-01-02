"""Diagnostic RETROSPECTIF NorthAmerica (STR-087) a partir des JSON publies (aucune partie jouee ici).

Entrees : benchmarks/sel78_{v5,it2b,it3}_n270.json (270 parties appariees par graine moteur bg78000001-270) ; replication descriptive sur
benchmarks/sel74_v5_n108.json, sel75_{v5,it2,it2b,e08}_n108.json (graines deja consommees, hors reserve 82 M+).
Sorties : reports/diag_northamerica/{cellules.json, analyses.json, graines_na.csv, graines_na.md, selections.md}.

STATUT : diagnostic RETROSPECTIF et EXPLORATOIRE. Les graines 78 M ont deja servi au verdict H5 ; tout ce qui suit est descriptif, les p-values
(McNemar exact, Fisher exact) sont brutes, non corrigees, et ne constituent jamais une confirmation. Les seuils de strates (nations a < 400 tuiles :
<= 6, 7-21, > 21) sont les TERTILES de la distribution d'apparition de v5 sur NorthAmerica (choisis sur les positions, pas sur les issues) ; ils sont
neanmoins choisis apres inspection des donnees : a pre-enregistrer avant toute confirmation.
Usage : PYTHONPATH=. python ofsi/rl2/diag_na_tableau.py [--out reports/diag_northamerica]"""
import sys, os, json, math, csv, pathlib, argparse, random, statistics as st, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.power import mcnemar_p

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENTS = ("v5", "it2b", "it3")
MAPS = ("NorthAmerica", "Europe", "Asia")
STRATES = ((-1, 6, "<=6"), (6, 21, "7-21"), (21, 10 ** 9, ">21"))      # nations par defaut a < 400 tuiles de l'apparition (tertiles v5 NorthAmerica)
LEDGER_TYPES = ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "BUILD_City", "BUILD_Port", "BUILD_Factory", "BUILD_Defense Post", "BUILD_Missile Silo", "UPGRADE", "NUKE_Atom Bomb", "ALLY_REQUEST")
HIST_STEP = 25                                                        # tuiles_hist : une valeur toutes les 25 decisions (eval_big.play)


# ---------------------------------------------------------------- fonctions pures (testees)
def fisher_exact(a, b, c, d):
    """Test exact de Fisher bilateral sur [[a, b], [c, d]] (somme des probabilites hypergeometriques <= p observee)."""
    r1, r2, c1, n = a + b, c + d, a + c, a + b + c + d
    def pr(x): return math.comb(r1, x) * math.comb(r2, c1 - x) / math.comb(n, c1)
    p0 = pr(a); lo, hi = max(0, c1 - r2), min(r1, c1)
    return min(1.0, sum(pr(x) for x in range(lo, hi + 1) if pr(x) <= p0 * (1 + 1e-9)))


def wilson(k, n, z=1.959963984540054):
    if n == 0: return (None, None)
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def paired(xs, ys):
    """Table appariee [n11, x_seul, y_seul, n00] et p McNemar exact (bilateral) pour deux listes de booleens alignees."""
    n11 = sum(1 for x, y in zip(xs, ys) if x and y); b = sum(1 for x, y in zip(xs, ys) if x and not y); c = sum(1 for x, y in zip(xs, ys) if y and not x)
    return {"n": len(xs), "tableau_n11_x_seul_y_seul_n00": [n11, b, c, len(xs) - n11 - b - c], "x": sum(map(bool, xs)), "y": sum(map(bool, ys)), "p_mcnemar_exact": mcnemar_p(b, c)}


def classify(p):
    """Classe une issue : victoire | mort | survie_autre_vainqueur | horizon (censure) | echec_apparition. Sous-classe :
    mort -> precoce (< 300 decisions, ~tick 6 200) / tardive ; survie_autre_vainqueur -> declin (finales < 0,8 x max observe) / stagnation (finales <= 1,10 x tuiles
    aux 2/3 de l'historique) / croissance (encore > +10 % sur le dernier tiers)."""
    end = p.get("end")
    if p.get("win"): return "victoire", None
    if end == "dead": return "mort", ("precoce" if p.get("steps", 0) < 300 else "tardive")
    if end == "spawn_failed": return "echec_apparition", None
    if end == "horizon": return "horizon", None
    if end == "loss_winner_other":
        if not p.get("survit"): return "mort", "simultanee_fin"
        h = list(p.get("tuiles_hist") or []); f = p.get("tuiles_finales", 0); mx = max(h + [f]) if (h or f) else 0
        if mx and f < 0.8 * mx: return "survie_autre_vainqueur", "declin"
        ref = h[(2 * len(h)) // 3] if len(h) >= 3 else (h[0] if h else 0)
        return "survie_autre_vainqueur", ("stagnation" if ref and f <= 1.10 * ref else "croissance")
    return str(end), None


def padded_hist(p, n):
    """Trajectoire de tuiles prolongee a n points : 0 apres une mort ; valeur finale figee apres une fin par vainqueur declare."""
    h = list(p.get("tuiles_hist") or [])
    fill = 0 if p.get("end") == "dead" or not p.get("survit") else (p.get("tuiles_finales") or (h[-1] if h else 0))
    return (h + [fill] * max(0, n - len(h)))[:n]


def divergence(px, pr, factor=2.0, min_tiles=2000):
    """Premiere divergence SUBSTANTIELLE et PERSISTANTE entre deux trajectoires de tuiles (meme graine) : premier point k tel que le rapport des tuiles
    est >= `factor` (dans un sens fixe) en ce point ET en tous les points suivants, avec au moins `min_tiles` pour la plus grande. Retourne
    {"decision": 25*(k+1), "sens": "x>ref" | "ref>x"} ou None (aucune divergence persistante)."""
    n = max(len(px.get("tuiles_hist") or []), len(pr.get("tuiles_hist") or []))
    if n == 0: return None
    hx, hr = padded_hist(px, n), padded_hist(pr, n)
    def sens(a, b):
        if max(a, b) < min_tiles: return None
        if a >= factor * max(b, 1): return "x>ref"
        if b >= factor * max(a, 1): return "ref>x"
        return None
    s = [sens(a, b) for a, b in zip(hx, hr)]
    for k in range(n):
        if s[k] is not None and all(v == s[k] for v in s[k:]): return {"decision": HIST_STEP * (k + 1), "sens": s[k]}
    return None


def chutes_brutales(p, land, drop=0.20, min_share=0.25):
    """Signature d'effondrement d'un GROS joueur : intervalles de 25 decisions ou les tuiles baissent d'au moins `drop` alors que l'agent detenait au moins
    `min_share` de TOUTE la terre (manifeste). Compatible avec une frappe MIRV (verifiee dans le rejeu par le recensement) ou une invasion massive : non distinguable ici."""
    h = list(p.get("tuiles_hist") or []); out = []
    for k, (a, b) in enumerate(zip(h, h[1:])):
        if a >= min_share * land and b <= (1 - drop) * a: out.append(HIST_STEP * (k + 2))
    return out


def strate(n400):
    for lo, hi, lab in STRATES:
        if lo < n400 <= hi: return lab
    return None


def auc(pos, neg):
    if not pos or not neg: return None
    return sum((1.0 if a > b else 0.5 if a == b else 0.0) for a in pos for b in neg) / (len(pos) * len(neg))


def standardize(ref_rows, cand_rows, key="win", B=2000, seed=0):
    """Standardisation directe : victoires attendues du candidat s'il avait, DANS CHAQUE STRATE d'apparition, le taux de la reference, avec SA propre
    distribution d'apparitions. Decomposition descriptive : ref_obs - cand_obs = (ref_obs - attendu) [composante position] + (attendu - cand_obs)
    [composante a position comparable]. IC bootstrap percentile (reechantillonnage des parties dans chaque bras et chaque strate). Strate sans partie
    de reference : candidat compte au taux global de la reference (signale)."""
    def calc(R, C):
        g = sum(r[key] for r in R) / max(1, len(R)); rate = {}
        for _, _, lab in STRATES:
            rr = [r for r in R if r["strate"] == lab]; rate[lab] = (sum(r[key] for r in rr) / len(rr)) if rr else g
        exp = sum(rate[c["strate"]] for c in C); return {"ref_obs": sum(r[key] for r in R), "cand_obs": sum(c[key] for c in C), "attendu": exp,
                                                       "comp_position": sum(r[key] for r in R) - exp, "comp_politique": exp - sum(c[key] for c in C)}
    out = calc(ref_rows, cand_rows); rng = random.Random(seed); bs = {"attendu": [], "comp_position": [], "comp_politique": []}
    by = lambda rows: {lab: [r for r in rows if r["strate"] == lab] for _, _, lab in STRATES}
    R, C = by(ref_rows), by(cand_rows)
    for _ in range(B):
        r2 = [x for lab in R for x in ([rng.choice(R[lab]) for _ in R[lab]] if R[lab] else [])]; c2 = [x for lab in C for x in ([rng.choice(C[lab]) for _ in C[lab]] if C[lab] else [])]
        v = calc(r2, c2)
        for k in bs: bs[k].append(v[k])
    for k in bs:
        s = sorted(bs[k]); out[k + "_ic95"] = [s[int(0.025 * B)], s[int(0.975 * B) - 1]]
    out["strates_ref_vides"] = [lab for _, _, lab in STRATES if not R[lab] and C[lab]]
    return out


def ledger_rates(parts, types=LEDGER_TYPES):
    """Debits par type, NORMALISES par 100 decisions vivantes (somme des executions / somme des decisions), acceptation (acceptees / executees) et
    efficacite mesuree (efficaces / (efficaces + inefficaces)) quand le registre la definit. Ratios de sommes (pas de quotas)."""
    dec = sum(p.get("steps", 0) for p in parts); out = {"n_parties": len(parts), "decisions": dec}
    for t in types:
        ex = sum((p.get("ledger") or {}).get(t, {}).get("executees", 0) for p in parts); ac = sum((p.get("ledger") or {}).get(t, {}).get("acceptees", 0) for p in parts)
        ef = sum((p.get("ledger") or {}).get(t, {}).get("efficaces", 0) for p in parts); ie = sum((p.get("ledger") or {}).get(t, {}).get("inefficaces", 0) for p in parts)
        out[t] = {"par_100_dec": (100 * ex / dec) if dec else None, "acceptation": (ac / ex) if ex else None, "efficacite": (ef / (ef + ie)) if (ef + ie) else None, "executees": ex}
    return out


def death_profile(p):
    """Profil de la fenetre de fin (14 dernieres decisions journalisees par eval_big pour les morts) : premiere ligne de la fenetre et cumul des attaquants."""
    ft = p.get("fin_trace") or []
    if not ft: return None
    f0 = ft[0]; att = collections.Counter(x["type"] for f in ft for x in f.get("inc_from", []))
    inc_max = max((f.get("inc_troops", 0) for f in ft), default=0)
    return {"tuiles_debut_fenetre": f0.get("tiles"), "reserve_debut": (f0.get("troops", 0) / max(1, f0.get("maxTroops", 1))), "inc_max_sur_troupes": inc_max / max(1, f0.get("troops", 1)),
            "attaquants": dict(att), "attaque_visible": bool(att), "attaques_sortantes_debut": f0.get("out_n"), "unites_debut": f0.get("units")}


# ---------------------------------------------------------------- chargement et verification
def load_arm(path):
    d = json.loads(pathlib.Path(path).read_text()); P = {}
    for p in d["parties"]:
        if "error" in p: raise SystemExit(f"{path}: partie en erreur {p['spec']}")
        s = p["spec"]["_seed"]
        if s in P: raise SystemExit(f"{path}: graine en double {s}")
        P[s] = p
    return d, P


def check_aligned(arms):
    keys = None
    for a, (_, P) in arms.items():
        k = {s: {kk: p["spec"].get(kk) for kk in ("map", "bots", "difficulty", "overtime", "_id")} for s, p in P.items()}
        if keys is None: keys = k
        elif k != keys: raise SystemExit(f"specs non alignees pour {a}")
    return sorted(keys)


# ---------------------------------------------------------------- analyses
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="reports/diag_northamerica"); ap.add_argument("--bench", default="benchmarks"); a = ap.parse_args(argv)
    from ofsi.rl2.diag_na_geo import Geo
    out = ROOT / a.out; out.mkdir(parents=True, exist_ok=True); bench = ROOT / a.bench
    arms = {ag: load_arm(bench / f"sel78_{ag}_n270.json") for ag in AGENTS}; seeds = check_aligned(arms); P = {ag: arms[ag][1] for ag in AGENTS}
    if len(seeds) != 270: raise SystemExit(f"{len(seeds)} graines au lieu de 270")
    G = {m: Geo(m) for m in MAPS}
    meta = {"statut": "RETROSPECTIF / EXPLORATOIRE (graines 78 M deja utilisees pour H5 ; p brutes non corrigees ; aucune confirmation)",
            "sources": {ag: {"fichier": f"benchmarks/sel78_{ag}_n270.json", "agent": arms[ag][0]["agent"], "code": arms[ag][0]["code"], "horizon": arms[ag][0]["horizon"]} for ag in AGENTS},
            "strates_nat_r400": [s[2] for s in STRATES]}
    # enrichissement par partie
    R = {ag: {} for ag in AGENTS}
    for ag in AGENTS:
        for s in seeds:
            p = P[ag][s]; m = p["spec"]["map"]; f = G[m].features(p["spawn"]["x"], p["spawn"]["y"]); c, sc = classify(p)
            R[ag][s] = {"seed": s, "map": m, "bots": p["spec"]["bots"], "win": bool(p["win"]), "survit": bool(p["survit"]), "classe": c, "sous_classe": sc, "strate": strate(f["nat_r400"]), **f, "p": p}
    # 1. cellules recomptees + comptes apparies
    cells = []
    for m in MAPS:
        for b in (20, 100, None):
            S_ = [s for s in seeds if P["v5"][s]["spec"]["map"] == m and (b is None or P["v5"][s]["spec"]["bots"] == b)]
            row = {"carte": m, "bots": b or "20+100", "n": len(S_)}
            for ag in AGENTS:
                g = [P[ag][s] for s in S_]; cl = collections.Counter(classify(p)[0] for p in g); scl = collections.Counter(f"{classify(p)[0]}:{classify(p)[1]}" for p in g if classify(p)[1])
                row[ag] = {"victoires": sum(p["win"] for p in g), "survie": sum(p["survit"] for p in g), "classes": dict(cl), "sous_classes": dict(scl),
                           "part_territoire_moy": st.mean(p["part_territoire"] for p in g), "horizon_censure": sum(p["end"] == "horizon" for p in g),
                           "victoires_wilson95": wilson(sum(p["win"] for p in g), len(g)), "tick_fin_median": st.median(p["tick"] for p in g)}
            for x, y in (("it3", "v5"), ("it2b", "v5"), ("it3", "it2b")):
                row[f"{x}_vs_{y}"] = {"victoires": paired([P[x][s]["win"] for s in S_], [P[y][s]["win"] for s in S_]),
                                      "survie": paired([P[x][s]["survit"] for s in S_], [P[y][s]["survit"] for s in S_])}
            cells.append(row)
    (out / "cellules.json").write_text(json.dumps({"meta": meta, "cellules": cells}, indent=1, ensure_ascii=False))
    A = {"meta": meta}
    # 2. geographie d'apparition par agent et carte
    geo = {}
    for m in MAPS:
        for ag in AGENTS:
            rr = [R[ag][s] for s in seeds if R[ag][s]["map"] == m]
            geo[f"{m}|{ag}"] = {"nat_r400_med": st.median(r["nat_r400"] for r in rr), "nat_r200_med": st.median(r["nat_r200"] for r in rr), "vor_terre_med": st.median(r["vor_terre"] for r in rr),
                                "d_nation_med": st.median((r["d_nation"] or 0) for r in rr), "cout_moy_med": st.median((r["cout_moy"] or 0) for r in rr), "rivage_med": st.median((r["rivage"] or 0) for r in rr),
                                "spawn_identique_a_v5": sum(1 for r in rr if (r["p"]["spawn"]["x"], r["p"]["spawn"]["y"]) == (P["v5"][r["seed"]]["spawn"]["x"], P["v5"][r["seed"]]["spawn"]["y"])),
                                "positions_distinctes": len({(r["p"]["spawn"]["x"], r["p"]["spawn"]["y"]) for r in rr}), "masse_egale_max": sum(1 for r in rr if abs(r["p"]["spawn"]["masse"] - r["p"]["spawn"]["masse_max"]) < 1e-12),
                                "par_strate": {lab: {"n": sum(1 for r in rr if r["strate"] == lab), "victoires": sum(r["win"] for r in rr if r["strate"] == lab), "survie": sum(r["survit"] for r in rr if r["strate"] == lab)} for _, _, lab in STRATES}}
    A["geographie_apparition"] = geo
    # 3. experience naturelle v5 (tirage aleatoire parmi les candidats ex aequo) : strate dense vs autres, Fisher exact
    nat = {}
    for m in MAPS:
        rr = [R["v5"][s] for s in seeds if R["v5"][s]["map"] == m]; d = [r for r in rr if r["strate"] == ">21"]; o = [r for r in rr if r["strate"] != ">21"]
        for key in ("win", "survit"):
            k1, k0 = sum(r[key] for r in d), sum(r[key] for r in o)
            nat[f"{m}|{key}"] = {"dense_n": len(d), "dense_k": k1, "autres_n": len(o), "autres_k": k0, "p_fisher": fisher_exact(k1, len(d) - k1, k0, len(o) - k0) if d and o else None}
    A["v5_experience_naturelle_sel78"] = nat
    # 4. standardisation directe (NorthAmerica)
    stdz = {}
    for cand in ("it3", "it2b"):
        for b in (20, 100, None):
            ref = [R["v5"][s] for s in seeds if R["v5"][s]["map"] == "NorthAmerica" and (b is None or R["v5"][s]["bots"] == b)]
            cnd = [R[cand][s] for s in seeds if R[cand][s]["map"] == "NorthAmerica" and (b is None or R[cand][s]["bots"] == b)]
            stdz[f"{cand}|{b or '20+100'}"] = {"victoires": standardize(ref, cnd, "win"), "survie": standardize(ref, cnd, "survit", seed=1)}
    A["standardisation_NA"] = stdz
    # 5. trajectoires : medianes par issue et AUC (victoire vs survie-defaite)
    traj = {}
    for m in MAPS[:2]:
        for ag in AGENTS:
            rr = [R[ag][s] for s in seeds if R[ag][s]["map"] == m]; d = {}
            for dec in (50, 100, 200, 300, 400, 600, 800, 1000):
                k = dec // HIST_STEP - 1
                W = [r["p"]["tuiles_hist"][k] for r in rr if r["win"] and k < len(r["p"]["tuiles_hist"])]
                L = [r["p"]["tuiles_hist"][k] for r in rr if r["classe"] == "survie_autre_vainqueur" and k < len(r["p"]["tuiles_hist"])]
                D = [(r["p"]["tuiles_hist"][k] if k < len(r["p"]["tuiles_hist"]) else 0) for r in rr if r["classe"] == "mort"]
                d[dec] = {"med_victoire": st.median(W) if W else None, "med_survie_defaite": st.median(L) if L else None, "med_morts": st.median(D) if D else None, "auc_victoire_vs_survie_defaite": auc(W, L), "n": [len(W), len(L), len(D)]}
            traj[f"{m}|{ag}"] = d
    A["trajectoires"] = traj
    # 5b. a position comparable : trajectoires NA par strate (medianes, toutes issues, tuiles 0 apres mort)
    tstr = {}
    for ag in AGENTS:
        for _, _, lab in STRATES:
            rr = [R[ag][s] for s in seeds if R[ag][s]["map"] == "NorthAmerica" and R[ag][s]["strate"] == lab]
            if not rr: continue
            tstr[f"{ag}|{lab}"] = {dec: st.median(padded_hist(r["p"], dec // HIST_STEP)[dec // HIST_STEP - 1] for r in rr) for dec in (50, 100, 200, 400, 600, 800)} | {"n": len(rr)}
    A["trajectoires_NA_par_strate"] = tstr
    # 6. registre d'actions (debits normalises) : carte x agent x classe ; NA x agent x strate
    led = {}
    for m in MAPS:
        for ag in AGENTS:
            rr = [R[ag][s] for s in seeds if R[ag][s]["map"] == m]
            led[f"{m}|{ag}|tout"] = ledger_rates([r["p"] for r in rr])
            for c in ("victoire", "survie_autre_vainqueur", "mort"):
                led[f"{m}|{ag}|{c}"] = ledger_rates([r["p"] for r in rr if r["classe"] == c])
            if m == "NorthAmerica":
                for _, _, lab in STRATES: led[f"{m}|{ag}|strate {lab}"] = ledger_rates([r["p"] for r in rr if r["strate"] == lab])
    A["registre"] = led
    # 7. morts : profil de fin
    deaths = {}
    for m in MAPS:
        for ag in AGENTS:
            rr = [R[ag][s] for s in seeds if R[ag][s]["map"] == m and R[ag][s]["p"]["end"] == "dead"]; pr = [death_profile(r["p"]) for r in rr]; pr = [x for x in pr if x]
            att = collections.Counter()
            for x in pr: att.update(x["attaquants"])
            deaths[f"{m}|{ag}"] = {"n": len(rr), "precoces_<300dec": sum(1 for r in rr if r["p"]["steps"] < 300), "tick_med": st.median(r["p"]["tick"] for r in rr) if rr else None,
                                   "tuiles_max_med": st.median(r["p"]["tuiles_max_observees"] for r in rr) if rr else None, "attaque_visible_fenetre": sum(x["attaque_visible"] for x in pr),
                                   "reserve_debut_med": st.median(x["reserve_debut"] for x in pr) if pr else None, "attaquants_types": dict(att),
                                   "par_strate": {lab: sum(1 for r in rr if r["strate"] == lab) for _, _, lab in STRATES}}
    A["morts"] = deaths
    # 8. divergences appariees (NA)
    div = {}
    for x in ("it3", "it2b"):
        res = collections.Counter(); decs = []
        for s in seeds:
            if R[x][s]["map"] != "NorthAmerica": continue
            dv = divergence(P[x][s], P["v5"][s]); key = f"{'G' if P[x][s]['win'] else 'P'}{x}/{'G' if P['v5'][s]['win'] else 'P'}v5"
            res[(key, dv["sens"] if dv else "aucune")] += 1
            if dv: decs.append(dv["decision"])
        div[f"{x}_vs_v5"] = {"comptes": {f"{k[0]}|{k[1]}": v for k, v in sorted(res.items())}, "decision_divergence_med": st.median(decs) if decs else None,
                             "decision_divergence_quartiles": ([sorted(decs)[len(decs) // 4], sorted(decs)[(3 * len(decs)) // 4]] if decs else None)}
    A["divergences_NA"] = div
    # 9. replication descriptive (autres blocs de graines deja consommes)
    rep = {}
    for f in ("sel74_v5_n108", "sel75_v5_n108", "sel75_it2_n108", "sel75_it2b_n108", "sel75_e08_n108"):
        fp = bench / f"{f}.json"
        if not fp.exists(): rep[f] = "indisponible"; continue
        d = json.loads(fp.read_text())
        for m in MAPS:
            g = [p for p in d["parties"] if p["spec"]["map"] == m and isinstance(p.get("spawn"), dict) and "x" in p["spawn"]]
            fe = [(G[m].features(p["spawn"]["x"], p["spawn"]["y"]), p) for p in g]
            rep[f"{f}|{m}"] = {"n": len(g), "nat_r400_med": st.median(x["nat_r400"] for x, _ in fe) if fe else None,
                               "par_strate": {lab: {"n": sum(1 for x, _ in fe if strate(x["nat_r400"]) == lab), "victoires": sum(p["win"] for x, p in fe if strate(x["nat_r400"]) == lab),
                                                    "survie": sum(p["survit"] for x, p in fe if strate(x["nat_r400"]) == lab)} for _, _, lab in STRATES}}
    v5all = collections.Counter()
    for f in ("sel74_v5_n108", "sel75_v5_n108"):
        for lab, v in (rep.get(f"{f}|NorthAmerica") or {}).get("par_strate", {}).items(): v5all[(lab, "n")] += v["n"]; v5all[(lab, "w")] += v["victoires"]
    kd, nd = v5all[(">21", "w")], v5all[(">21", "n")]; ko = v5all[("<=6", "w")] + v5all[("7-21", "w")]; no = v5all[("<=6", "n")] + v5all[("7-21", "n")]
    rep["v5_sel74+75_NA_dense_vs_autres"] = {"dense": [kd, nd], "autres": [ko, no], "p_fisher": fisher_exact(kd, nd - kd, ko, no - ko) if nd and no else None}
    v78 = A["geographie_apparition"]["NorthAmerica|v5"]["par_strate"]; k78, n78 = v78[">21"]["victoires"], v78[">21"]["n"]; ko78 = v78["<=6"]["victoires"] + v78["7-21"]["victoires"]; no78 = v78["<=6"]["n"] + v78["7-21"]["n"]
    rep["v5_sel74+75+78_NA_dense_vs_autres"] = {"dense": [kd + k78, nd + n78], "autres": [ko + ko78, no + no78], "p_fisher": fisher_exact(kd + k78, nd + n78 - kd - k78, ko + ko78, no + no78 - ko - ko78),
                                                "avertissement": "heterogene entre blocs (sel75 en sens inverse) ; sel78 inclus a servi a formuler l'hypothese"}
    A["replication_autres_blocs"] = rep
    # 9b. comparaison a apparition IDENTIQUE : it2b et it3 ont parfois la meme tuile (argmax de pointeurs proches) -> contraste de politique a position egale
    same = {}
    for m in MAPS:
        S_ = [s for s in seeds if P["v5"][s]["spec"]["map"] == m and (P["it2b"][s]["spawn"]["x"], P["it2b"][s]["spawn"]["y"]) == (P["it3"][s]["spawn"]["x"], P["it3"][s]["spawn"]["y"])]
        same[m] = {"n": len(S_), "victoires_it3_vs_it2b": paired([P["it3"][s]["win"] for s in S_], [P["it2b"][s]["win"] for s in S_]),
                   "survie_it3_vs_it2b": paired([P["it3"][s]["survit"] for s in S_], [P["it2b"][s]["survit"] for s in S_])}
    A["meme_apparition_it3_it2b"] = same
    # 9c. domination perdue : max >= 40 % de la terre puis defaite ; chutes brutales (signature MIRV/invasion) par classe d'issue
    dom = {}
    for m in MAPS:
        land = G[m].m["num_land_full"]
        for ag in AGENTS:
            rr = [R[ag][s] for s in seeds if R[ag][s]["map"] == m]; d = {}
            for c in ("victoire", "survie_autre_vainqueur", "mort"):
                g = [r for r in rr if r["classe"] == c]
                d[c] = {"n": len(g), "max_>=40%_terre": sum(1 for r in g if r["p"]["tuiles_max_observees"] >= 0.4 * land),
                        "max_>=40%_et_final_<=60%_du_max": sum(1 for r in g if r["p"]["tuiles_max_observees"] >= 0.4 * land and r["p"]["tuiles_finales"] <= 0.6 * r["p"]["tuiles_max_observees"]),
                        "au_moins_une_chute_brutale": sum(1 for r in g if chutes_brutales(r["p"], land)), "chutes_total": sum(len(chutes_brutales(r["p"], land)) for r in g)}
            dom[f"{m}|{ag}"] = d
    A["domination_perdue"] = dom
    # 10. geographie des cartes (terre par nation)
    import numpy as np
    A["cartes"] = {}
    for m in MAPS:
        c, unr = G[m].nation_cells()
        A["cartes"][m] = {"nations": len(G[m].m["nations"]), "terre_pleine_res": G[m].m["num_land_full"], "cellule_nation_mediane": float(np.median(c)), "terre_sans_nation_terrestre": unr}
    (out / "analyses.json").write_text(json.dumps(A, indent=1, ensure_ascii=False, default=str))
    # 11. tableau par graine NA (CSV + MD) et selections
    fields = ["seed", "bots", "agent", "spawn_x", "spawn_y", "masse", "nat_r200", "nat_r400", "strate", "vor_terre", "d_nation", "cout_moy", "rivage", "end", "classe", "sous_classe",
              "win", "survit", "tick", "steps", "part_territoire", "rang", "joueurs_depart", "vivants_fin", "tuiles_max", "tuiles_finales", "div_vs_v5_decision", "div_vs_v5_sens", "tuiles_hist"]
    fields += [f"{t}|{k}" for t in LEDGER_TYPES for k in ("exe", "acc", "eff")]
    na = [s for s in seeds if P["v5"][s]["spec"]["map"] == "NorthAmerica"]
    with (out / "graines_na.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader()
        for s in na:
            for ag in AGENTS:
                r = R[ag][s]; p = r["p"]; dv = divergence(p, P["v5"][s]) if ag != "v5" else None
                row = {"seed": s, "bots": r["bots"], "agent": ag, "spawn_x": p["spawn"]["x"], "spawn_y": p["spawn"]["y"], "masse": round(p["spawn"]["masse"], 4), "nat_r200": r["nat_r200"], "nat_r400": r["nat_r400"],
                       "strate": r["strate"], "vor_terre": round(r["vor_terre"], 5), "d_nation": r["d_nation"], "cout_moy": round(r["cout_moy"] or 0, 2), "rivage": round(r["rivage"] or 0, 3), "end": p["end"],
                       "classe": r["classe"], "sous_classe": r["sous_classe"], "win": int(r["win"]), "survit": int(r["survit"]), "tick": p["tick"], "steps": p["steps"], "part_territoire": round(p["part_territoire"], 4),
                       "rang": p["rang"], "joueurs_depart": p["joueurs_depart"], "vivants_fin": p["vivants_fin"], "tuiles_max": p["tuiles_max_observees"], "tuiles_finales": p["tuiles_finales"],
                       "div_vs_v5_decision": dv["decision"] if dv else "", "div_vs_v5_sens": dv["sens"] if dv else "", "tuiles_hist": " ".join(map(str, p["tuiles_hist"]))}
                for t in LEDGER_TYPES:
                    L = (p.get("ledger") or {}).get(t, {}); row[f"{t}|exe"] = L.get("executees", 0); row[f"{t}|acc"] = L.get("acceptees", ""); row[f"{t}|eff"] = L.get("efficaces", "")
                w.writerow(row)
    lab = lambda r: {"victoire": "G", "mort": "M", "survie_autre_vainqueur": "S"}.get(r["classe"], "?") + (f"({r['sous_classe'][:4]})" if r["sous_classe"] else "")
    md = ["# Tableau par graine — NorthAmerica sel78 (RETROSPECTIF)", "", "Issue : G = victoire ; M = mort (prec = < 300 décisions, tard = tardive) ; S = survie, autre vainqueur (decl = déclin, stag = stagnation, croi = croissance). "
          "Spawn = (x, y) pleine résolution ; n400 = nations par défaut à < 400 tuiles ; vor = part de la terre de la cellule de Voronoï géodésique (‰). Rang par tuiles en fin de partie.", "",
          "| graine | bots | v5 spawn | n400 | vor‰ | issue | tick | part | rang | it2b spawn | n400 | issue | tick | part | rang | it3 spawn | n400 | vor‰ | issue | tick | part | rang | div. it3/v5 (déc., sens) |", "|" + "---|" * 23]
    for s in na:
        v, b2, i3 = R["v5"][s], R["it2b"][s], R["it3"][s]; dv = divergence(P["it3"][s], P["v5"][s])
        md.append(f"| {s} | {v['bots']} | {v['p']['spawn']['x']},{v['p']['spawn']['y']} | {v['nat_r400']} | {1000 * v['vor_terre']:.1f} | {lab(v)} | {v['p']['tick']} | {v['p']['part_territoire']:.3f} | {v['p']['rang']} | "
                  f"{b2['p']['spawn']['x']},{b2['p']['spawn']['y']} | {b2['nat_r400']} | {lab(b2)} | {b2['p']['tick']} | {b2['p']['part_territoire']:.3f} | {b2['p']['rang']} | "
                  f"{i3['p']['spawn']['x']},{i3['p']['spawn']['y']} | {i3['nat_r400']} | {1000 * i3['vor_terre']:.1f} | {lab(i3)} | {i3['p']['tick']} | {i3['p']['part_territoire']:.3f} | {i3['p']['rang']} | "
                  f"{(str(dv['decision']) + ' ' + dv['sens']) if dv else 'aucune'} |")
    (out / "graines_na.md").write_text("\n".join(md) + "\n")
    sel = {"v5_gagne_it3_perd": [s for s in na if P["v5"][s]["win"] and not P["it3"][s]["win"]], "it2b_gagne_it3_perd": [s for s in na if P["it2b"][s]["win"] and not P["it3"][s]["win"]],
           "v5_et_it3_perdent": [s for s in na if not P["v5"][s]["win"] and not P["it3"][s]["win"]], "it3_gagne": [s for s in na if P["it3"][s]["win"]]}
    sm = ["# Sélections de paires — NorthAmerica sel78 (RETROSPECTIF)", ""]
    for k, v in sel.items():
        sm += [f"## {k} ({len(v)} graines)", "", "| graine | bots | v5 | it2b | it3 | n400 v5/it2b/it3 | div. it3/v5 |", "|---|---|---|---|---|---|---|"]
        for s in v:
            dv = divergence(P["it3"][s], P["v5"][s])
            sm.append(f"| {s} | {R['v5'][s]['bots']} | {lab(R['v5'][s])} r{P['v5'][s]['rang']} | {lab(R['it2b'][s])} r{P['it2b'][s]['rang']} | {lab(R['it3'][s])} r{P['it3'][s]['rang']} | "
                      f"{R['v5'][s]['nat_r400']}/{R['it2b'][s]['nat_r400']}/{R['it3'][s]['nat_r400']} | {(str(dv['decision']) + ' ' + dv['sens']) if dv else 'aucune'} |")
        sm.append("")
    (out / "selections.md").write_text("\n".join(sm))
    (out / "selections.json").write_text(json.dumps(sel, indent=1))
    print(json.dumps({"cellules_NA": [{k: (v if not isinstance(v, dict) else {kk: v[kk] for kk in ("victoires", "survie", "classes", "part_territoire_moy")}) for k, v in c.items() if k in ("carte", "bots", "v5", "it2b", "it3")} for c in cells if c["carte"] == "NorthAmerica"]}, indent=1, default=str))
    return A


if __name__ == "__main__":
    main()
