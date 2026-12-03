"""Regles de decision PRE-ENREGISTREES des evaluations it2 / it2b sur les blocs de graines 75 M / 76 M / 77 M (STR-078 ; docs/PREREGISTRATION_IT2.md).

Entree : sorties eval_big.py APPARIEES (un fichier par bras et par bloc de 108 parties) + numero du regard (1, 2, 3 = 108, 216, 324 paires).
Sortie : verdict par hypothese de la famille {H1 it2 vs v5 (NI), H2 it2b vs v5 (NI), H3 it2 vs e08 (SUP), H4 it2b vs e08 (SUP)} + D1 it2 vs it2b (DESCRIPTIF).
  - critere PRINCIPAL : victoire avant l'horizon 2500 (censure = non-victoire) ; GARDE-FOU : survie (veto seulement, ne cree jamais un succes) ;
  - NI (non-inferiorite, marge PREREG["marge_ni_victoire"]) : score de Tango sur la difference appariee, bornes sequentielles normales O'Brien-Fleming
    (power.gs_bounds_normal), IC repete par inversion du score ; SUP (superiorite) : McNemar exact sequentiel conditionnel (power.sequential_analyse) ;
  - multiplicite : Holm SEQUENTIEL (graphe de Holm, Maurer & Bretz 2013) sur les 4 hypotheses confirmatoires, alpha unilateral familial 0,025 ;
  - categories : SUCCES / NEGATIF / NON_CONCLUANT / CONTINUER / EN_ATTENTE / DESCRIPTIF ; REFUS (exception) si les donnees ne respectent pas le plan
    (graines non appariees, bloc incomplet, regard ou bloc hors plan = extension post hoc, identite differente, seuils modifies).
Aucun chiffre de ce module n'est une mesure de force ; `--plan` reproduit les calculs de planification cites dans la pre-registration.

Usage :
  python ofsi/rl2/decision_rules.py --look 1 --arm v5=benchmarks/sel75_v5_n108.json --arm e08=benchmarks/sel75_e08_n108.json --arm it2=benchmarks/sel75_it2_n108.json
  python ofsi/rl2/decision_rules.py --look 2 --arm v5=benchmarks/sel75_v5_n108.json,benchmarks/sel76_v5_n108.json --arm it2=...   # blocs dans n'importe quel ordre
  python ofsi/rl2/decision_rules.py --plan [--json]            # calculs de planification (puissance, marge, taille exacte)
Codes de sortie : 0 verdict produit ; 7 REFUS."""
import sys, json, math, hashlib, argparse, pathlib, collections

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

# ---------------------------------------------------------------- pre-registration figee (toute modification change PREREG_SHA256)

PREREG = {
    "schema": "ofsi-prereg-it2-1",
    "id": "CMP-2026-12-03-it2-it2b-sel75",
    "document": "docs/PREREGISTRATION_IT2.md",
    "alpha_unilateral_famille": 0.025,
    "depense": "obf",
    "regards_paires": [108, 216, 324],
    "blocs_seed0": [75000000, 76000000, 77000000],
    "suite": {"maps": ["Europe", "NorthAmerica", "Asia"], "bots": [20, 100], "difficulties": ["Medium"], "games": 18, "horizon": 2500},
    "profil": {"obs_profile": "v3", "spawnfeat": "share", "fracs": "fine"},
    "perf_requis": {"OFSI_DECODE_SEED": "hash", "OFSI_MASKSTOP": "1"},
    "agents": {"v5": "teacher5", "e08": "spawngreedy:runs/_snap/spawn_it1_e08.pt",
               "it2": "spawngreedy:runs/_snap/spawn_it2_last.pt", "it2b": "spawngreedy:runs/_snap/spawn_it2b_last.pt"},
    "marge_ni_victoire": 0.13,
    "regle_marge": {"discordance": 0.42, "niveau": "alpha/4", "puissance_visee": 0.80, "grille": [0.05, 0.20, 0.01], "vrai_ecart": 0.0},
    "ni_calibration": {"regle": "plus grand facteur f (pas 0,005) tel que la taille EXACTE du plan NI sequentiel a la frontiere <= niveau de Holm, pour toute discordance d des grilles [0,14 ; 1,00] pas 0,01 et [0,135 ; 0,995] pas 0,01",
                       "facteurs": {"4": 0.94, "3": 0.84, "2": 0.955, "1": 0.925}},
    "marge_garde_fou_survie": 0.10,
    "alpha_garde_fou_bilateral": 0.05,
    "alpha_negatif_bilateral": 0.0125,
    "futilite": {"ni": [2], "sup": [2]},
    "crash_max_fraction": 0.02,
    "censure_seuil": 0.20,
    "hypotheses": [
        {"id": "H1", "nom": "it2_vs_v5", "cand": "it2", "ref": "v5", "type": "ni"},
        {"id": "H2", "nom": "it2b_vs_v5", "cand": "it2b", "ref": "v5", "type": "ni"},
        {"id": "H3", "nom": "it2_vs_e08", "cand": "it2", "ref": "e08", "type": "sup"},
        {"id": "H4", "nom": "it2b_vs_e08", "cand": "it2b", "ref": "e08", "type": "sup"},
        {"id": "D1", "nom": "it2_vs_it2b", "cand": "it2b", "ref": "it2", "type": "descriptif"},
    ],
    "bootstrap_part_territoire": {"graine": 20261203, "tirages": 2000, "strates": "bloc"},
}


def prereg_sha256(p=None):
    return hashlib.sha256(json.dumps(PREREG if p is None else p, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


PREREG_SHA256 = prereg_sha256()


class Refus(Exception):
    """Donnees ou demande hors plan : aucune decision n'est produite."""
    code = 7


# ---------------------------------------------------------------- plan des graines

def block_specs(seed0, suite=None):
    """Specs d'un bloc, IDENTIQUES a eval_big.specs(maps, bots, diffs, games, seed0) (verifie dans les tests)."""
    s = suite or PREREG["suite"]; out, k = [], 0
    for m in s["maps"]:
        for b in s["bots"]:
            for d in s["difficulties"]:
                for _ in range(s["games"]): k += 1; out.append({"map": m, "bots": b, "difficulty": d, "overtime": True, "_seed": f"bg{seed0 + k:08d}", "_id": k})
    return out


def _plan_index(prereg):
    idx = {}
    for j, s0 in enumerate(prereg["blocs_seed0"]):
        for sp in block_specs(s0, prereg["suite"]): idx[sp["_seed"]] = (j + 1, sp)
    return idx


def _spec_core(sp): return {k: sp.get(k) for k in ("map", "bots", "difficulty", "overtime", "_seed", "_id")}


# ---------------------------------------------------------------- chargement et validation

def _load(x):
    if isinstance(x, dict): return x, "<dict>"
    with open(x) as f: return json.load(f), str(x)


def _profile(d):
    obs = d.get("obs_profile") or next((p.get("obs_profile") for p in d.get("parties", []) if isinstance(p, dict) and p.get("obs_profile")), None)
    return {"obs_profile": obs, "spawnfeat": d.get("spawnfeat") or "legacy", "fracs": d.get("fracs")}


def load_arm(arm, files, prereg, plan_idx):
    """Charge les fichiers d'un bras ; verifie agent, profil, horizon, drapeaux ; retourne {bloc: {graine: partie}} et les identites."""
    if not files: raise Refus(f"bras {arm} : aucun fichier")
    blocks = collections.defaultdict(dict); ids = []
    for x in files:
        d, name = _load(x)
        if d.get("agent") != prereg["agents"].get(arm): raise Refus(f"bras {arm} ({name}) : agent {d.get('agent')!r} different de l'agent pre-enregistre {prereg['agents'].get(arm)!r}")
        if d.get("horizon") != prereg["suite"]["horizon"]: raise Refus(f"bras {arm} ({name}) : horizon {d.get('horizon')!r} != {prereg['suite']['horizon']} (STR-073)")
        pf = _profile(d)
        if pf != prereg["profil"]: raise Refus(f"bras {arm} ({name}) : profil {pf} != {prereg['profil']}")
        code = d.get("code") or {}; perf = (d.get("profil") or {}).get("perf") or {}
        if code.get("git_dirty") is not False: raise Refus(f"bras {arm} ({name}) : git_dirty = {code.get('git_dirty')!r} (faux exige)")
        for k, v in prereg["perf_requis"].items():
            if perf.get(k) != v: raise Refus(f"bras {arm} ({name}) : drapeau {k} = {perf.get(k)!r}, pre-enregistre {v!r} (graine de decodage par graine moteur exigee)")
        ids.append({"fichier": name, "git_head": code.get("git_head"), "engine_commit": code.get("engine_commit"), "adapter_sha256": code.get("adapter_sha256"), "perf": perf})
        for p in d.get("parties", []):
            sp = p.get("spec") or {}; sd = sp.get("_seed")
            if sd not in plan_idx: raise Refus(f"bras {arm} ({name}) : graine {sd!r} HORS PLAN (blocs pre-enregistres {prereg['blocs_seed0']}) : extension post hoc ou mauvais bloc refusee")
            j, ps = plan_idx[sd]
            if _spec_core(sp) != _spec_core(ps): raise Refus(f"bras {arm} ({name}) : spec de {sd} differente du plan ({_spec_core(sp)} != {_spec_core(ps)})")
            if sd in blocks[j]: raise Refus(f"bras {arm} : graine {sd} presente deux fois")
            integ = p.get("integrite") or {}
            if integ and (integ.get("graine_moteur") != sd or integ.get("agent") not in (None, d.get("agent"))): raise Refus(f"bras {arm} ({name}) : bloc integrite incoherent pour {sd}")
            blocks[j][sd] = p
    return dict(blocks), ids


def check_identities(all_ids):
    """Moteur, adaptateur et drapeaux de performance IDENTIQUES pour tous les fichiers de tous les bras (sinon REFUS) ; git_head different = avertissement."""
    warn = []
    for k in ("engine_commit", "adapter_sha256"):
        vals = {i[k] for i in all_ids}
        if len(vals) != 1 or None in vals: raise Refus(f"identite : {k} differents ou absents entre fichiers : {sorted(map(str, vals))}")
    perfs = {json.dumps(i["perf"], sort_keys=True) for i in all_ids}
    if len(perfs) != 1: raise Refus("identite : drapeaux de performance differents entre fichiers : " + " | ".join(sorted(perfs)))
    heads = {i["git_head"] for i in all_ids}
    if len(heads) > 1: warn.append(f"git_head differents entre fichiers ({len(heads)} valeurs) : verifier `git diff --stat` vide sur ofsi/rl2/ et adapter/ entre ces commits (pre-registration §3)")
    return warn


def validate_look(blocks_by_arm, look, prereg, plan_idx):
    """Le regard j utilise EXACTEMENT les blocs 1..j, complets (108 graines chacun, resultat ou erreur), pour chaque bras."""
    K = len(prereg["regards_paires"])
    if not isinstance(look, int) or not 1 <= look <= K: raise Refus(f"regard {look!r} hors plan (1..{K}) : extension post hoc refusee")
    want = set(range(1, look + 1))
    for arm, bl in blocks_by_arm.items():
        have = set(bl)
        if have - want: raise Refus(f"bras {arm} : blocs {sorted(have - want)} fournis au regard {look} (le regard j utilise exactement les blocs 1..j ; un bloc au-dela du plan ou anticipe est refuse)")
        if want - have: raise Refus(f"bras {arm} : blocs {sorted(want - have)} manquants pour le regard {look} (regard non atteint)")
        for j in want:
            exp = {sd for sd, (jj, _) in plan_idx.items() if jj == j}
            miss = exp - set(bl[j])
            if miss: raise Refus(f"bras {arm} bloc {j} : {len(miss)} partie(s) MANQUANTE(S) (ex. {sorted(miss)[:3]}) : evaluation incomplete, regard non atteint (reprendre eval_big ; aucune analyse partielle)")


# ---------------------------------------------------------------- statistiques appariees

def _ok(p): return isinstance(p, dict) and "error" not in p and "win" in p and "survit" in p


def pair_stats(R, C, seeds, sensitivity=False):
    """Tableau 2x2 apparie (victoire et survie). Paires avec erreur : exclues (analyse principale) ou erreur = defaite du bras fautif (sensibilite)."""
    out = {"n": 0, "w": [0, 0, 0, 0], "s": [0, 0, 0, 0], "crash_ref": 0, "crash_cand": 0, "paires_crash": [], "censure_ref": 0, "censure_cand": 0, "dterr": []}
    for sd in seeds:
        r, c = R[sd], C[sd]; okr, okc = _ok(r), _ok(c)
        out["crash_ref"] += not okr; out["crash_cand"] += not okc
        if not (okr and okc):
            out["paires_crash"].append(sd)
            if not sensitivity: continue
        wr, wc = (bool(r["win"]) if okr else False), (bool(c["win"]) if okc else False)
        sr, sc = (bool(r["survit"]) if okr else False), (bool(c["survit"]) if okc else False)
        out["n"] += 1
        for key, a, b in (("w", wc, wr), ("s", sc, sr)): out[key][(0 if a and b else 1 if a else 2 if b else 3)] += 1    # [n11, cand-seul, ref-seul, n00]
        if okr and okc:
            out["censure_ref"] += r.get("end") == "horizon"; out["censure_cand"] += c.get("end") == "horizon"
            if r.get("part_territoire") is not None and c.get("part_territoire") is not None: out["dterr"].append(float(c["part_territoire"]) - float(r["part_territoire"]))
    return out


def _bc(st, key): return st[key][1], st[key][2]


def _t(prereg, upto): N = prereg["regards_paires"][-1]; return [n / N for n in prereg["regards_paires"][:upto]]


def ni_nominal(lev, prereg):
    """Niveau NOMINAL des bornes normales du test NI pour le niveau de Holm `lev` = alpha/k : lev * facteur_k (calibration exacte pre-enregistree, le score
    de Tango etant legerement liberal pour certaines discordances) ; niveau hors table (prereg modifie) : lev tel quel."""
    k = round(prereg["alpha_unilateral_famille"] / lev); f = (prereg["ni_calibration"].get("facteurs") or {}).get(str(k))
    return lev * f if (f is not None and abs(prereg["alpha_unilateral_famille"] / k - lev) < 1e-12) else lev


def ni_bounds(lev, prereg): return P.gs_bounds_normal(tuple(_t(prereg, len(prereg["regards_paires"]))), float(ni_nominal(lev, prereg)), prereg["depense"])


def ni_reject(stats_list, lev, prereg):
    """Premier regard ou H0 : Delta_victoire <= -marge est rejetee (score de Tango >= c_j, bornes au niveau nominal calibre de lev), ou None."""
    cs = ni_bounds(lev, prereg); m = prereg["marge_ni_victoire"]
    for j, st in enumerate(stats_list):
        b, c = _bc(st, "w")
        if st["n"] > 0 and float(P.tango_z(b, c, st["n"], -m)) >= cs[j]: return j + 1
    return None


def mc_seq(stats_list, key, alpha_two_sided, prereg, sense):
    """McNemar exact SEQUENTIEL (bornes conditionnelles aux D observes) : premier regard ou H0 est rejetee dans le sens `sense` (« cand » / « ref »), ou None."""
    bc = [_bc(st, key) for st in stats_list]
    r = P.sequential_analyse(bc, _t(prereg, len(prereg["regards_paires"])), alpha_two_sided, prereg["depense"])
    stop = next((L for L in r["regards"] if L["rejet"]), None)
    return stop["regard"] if (stop and stop["sens"] == sense) else None


def sup_reject(stats_list, lev, prereg): return mc_seq(stats_list, "w", 2 * lev, prereg, "cand")


def _reject(h, stats_list, lev, prereg): return (ni_reject if h["type"] == "ni" else sup_reject)(stats_list, lev, prereg)


def stop_look(h, stats_list, prereg):
    """Arret NON contraignant independant du niveau de Holm : regression significative (McNemar sequentiel au niveau bilateral fixe alpha_negatif, sens ref)
    ou futilite pre-enregistree (NI : Delta_chapeau <= -marge ; SUP : b <= c) aux regards prevus. Retourne (regard, motif) ou (None, None)."""
    neg = mc_seq(stats_list, "w", prereg["alpha_negatif_bilateral"], prereg, "ref")
    for j, st in enumerate(stats_list, start=1):
        if neg == j: return j, "regression"
        if j in prereg["futilite"][h["type"]]:
            b, c = _bc(st, "w")
            if (h["type"] == "ni" and st["n"] and (b - c) / st["n"] <= -prereg["marge_ni_victoire"]) or (h["type"] == "sup" and b <= c): return j, "futilite"
    return None, None


def _rates(st, key):
    n11, n10, n01, n00 = st[key]; n = st["n"]
    return {"n": n, "cand": n11 + n10, "ref": n11 + n01, "cand_seul": n10, "ref_seul": n01, "diff": (n10 - n01) / n if n else None,
            "wilson_cand": P.wilson(n11 + n10, n), "wilson_ref": P.wilson(n11 + n01, n), "newcombe95": P.newcombe_paired(n11, n10, n01, n00), "p_mcnemar_brut": P.mcnemar_exact_p(n10, n01)}


def paired_bootstrap(diffs_by_block, seed, reps):
    """Bootstrap APPARIE (par partie, strate = bloc) de la moyenne des differences de part de territoire : DESCRIPTIF seulement (IC percentile 95 %)."""
    import numpy as np
    rng = np.random.default_rng(seed); blocks = [np.asarray(v, float) for v in diffs_by_block if len(v)]
    if not blocks: return None
    tot = sum(len(v) for v in blocks); est = float(sum(v.sum() for v in blocks) / tot); bs = np.zeros(reps)
    for v in blocks: bs += v[rng.integers(0, len(v), size=(reps, len(v)))].sum(1)
    bs /= tot
    return {"moyenne": est, "ic95_percentile": (float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))), "tirages": reps, "graine": seed}


# ---------------------------------------------------------------- famille et verdicts

def family(arms, look, prereg=None):
    """Verdicts de la famille au regard `look`. arms = {nom_bras: [fichiers ou dicts eval_big, un par bloc]} (bras absent = hypotheses EN_ATTENTE).
    Leve Refus si les donnees ne respectent pas le plan. prereg different de PREREG (seuils modifies) => tout est EXPLORATOIRE, aucun SUCCES."""
    pr = PREREG if prereg is None else prereg; confirm = prereg_sha256(pr) == PREREG_SHA256
    idx = _plan_index(pr); blocks, ids = {}, []
    unknown = set(arms) - set(pr["agents"])
    if unknown: raise Refus(f"bras non pre-enregistres : {sorted(unknown)}")
    for arm, files in arms.items(): blocks[arm], i = load_arm(arm, list(files), pr, idx); ids += i
    validate_look(blocks, look, pr, idx); warns = check_identities(ids)
    alpha = pr["alpha_unilateral_famille"]; hyps = pr["hypotheses"]; conf = [h for h in hyps if h["type"] in ("ni", "sup")]
    seeds_by_block = {j: sorted(sd for sd, (jj, _) in idx.items() if jj == j) for j in range(1, look + 1)}
    S, Ssens, per_block = {}, {}, {}
    for h in hyps:
        if h["cand"] not in blocks or h["ref"] not in blocks: continue
        R = {sd: p for j in blocks[h["ref"]] for sd, p in blocks[h["ref"]][j].items()}; C = {sd: p for j in blocks[h["cand"]] for sd, p in blocks[h["cand"]][j].items()}
        cum = lambda j: [sd for jj in range(1, j + 1) for sd in seeds_by_block[jj]]
        S[h["id"]] = [pair_stats(R, C, cum(j)) for j in range(1, look + 1)]
        Ssens[h["id"]] = [pair_stats(R, C, cum(j), sensitivity=True) for j in range(1, look + 1)]
        per_block[h["id"]] = [pair_stats(R, C, seeds_by_block[j]) for j in range(1, look + 1)]
    stops = {h["id"]: stop_look(h, S[h["id"]], pr) for h in conf if h["id"] in S}
    used = lambda hid: S[hid][:(stops[hid][0] or look)]                       # regards effectivement disponibles pour l'hypothese (arret non contraignant)
    # Holm sequentiel (graphe de Holm, Maurer & Bretz 2013) : niveau alpha / (hypotheses non rejetees, EN_ATTENTE comprises) ; recyclage sur les regards deja observes
    active = [h for h in conf]; rejected = {}
    while True:
        lev = alpha / len(active) if active else None; new = []
        for h in active:
            if h["id"] in S:
                j = _reject(h, used(h["id"]), lev, pr)
                if j: new.append((h, j))
        if not new: break
        for h, j in new: rejected[h["id"]] = {"niveau_unilateral": lev, "regard": j}; active.remove(h)
    lev_cur = alpha / len(active) if active else None
    res = {"prereg_id": pr["id"], "prereg_sha256": prereg_sha256(pr), "confirmatoire": confirm, "regard": look, "paires_prevues": pr["regards_paires"][look - 1],
           "avertissements": list(warns), "hypotheses": []}
    if not confirm: res["avertissements"].append("SEUILS NON PRE-ENREGISTRES (prereg modifie) : analyse EXPLORATOIRE, aucun SUCCES possible ; changement de seuil apres resultat interdit")
    cs_all = lambda lev: P.gs_bounds_normal(tuple(_t(pr, len(pr["regards_paires"]))), float(lev), pr["depense"])
    for h in hyps:
        hid = h["id"]; row = {"id": hid, "nom": h["nom"], "cand": h["cand"], "ref": h["ref"], "type": h["type"]}
        if hid not in S: row.update(verdict="EN_ATTENTE", motif="bras absent (evaluation non disponible)"); res["hypotheses"].append(row); continue
        st = S[hid][-1]; row["victoire"] = _rates(st, "w"); row["survie"] = _rates(st, "s")
        row["crash"] = {"ref": st["crash_ref"], "cand": st["crash_cand"], "paires_exclues": st["paires_crash"]}
        row["censure"] = {"ref": st["censure_ref"] / st["n"] if st["n"] else None, "cand": st["censure_cand"] / st["n"] if st["n"] else None}
        row["par_bloc"] = [{"bloc": j + 1, "seed0": pr["blocs_seed0"][j], "victoires_ref": b["w"][0] + b["w"][2], "victoires_cand": b["w"][0] + b["w"][1], "n": b["n"]} for j, b in enumerate(per_block[hid])]
        row["part_territoire_bootstrap"] = paired_bootstrap([b["dterr"] for b in per_block[hid]], pr["bootstrap_part_territoire"]["graine"], pr["bootstrap_part_territoire"]["tirages"])
        cens = [v for v in row["censure"].values() if v is not None]
        if cens and max(cens) > pr["censure_seuil"]: row["note_censure"] = f"censure > {pr['censure_seuil']:.0%} dans un bras : « victoire en partie complete » NON interpretable (critere principal inchange : victoire avant horizon)"
        if h["type"] == "descriptif":
            row.update(verdict="DESCRIPTIF", motif="recettes ET jeux de donnees differents (volume, composition, pas SGD) : aucune conclusion causale ni confirmatoire")
            res["hypotheses"].append(row); continue
        sl, why = stops[hid]; n_used = rejected[hid]["regard"] if hid in rejected else len(used(hid))
        lev_h = rejected[hid]["niveau_unilateral"] if hid in rejected else lev_cur
        cj = (ni_bounds(lev_h, pr) if h["type"] == "ni" else cs_all(lev_h))[n_used - 1]; stu = S[hid][n_used - 1]; b, c = _bc(stu, "w")
        row["test"] = {"niveau_unilateral_holm": lev_h, "regard_analyse": n_used, "c_j": cj,
                       "ic_repete_diff_victoire": P.score_rci(b, c, stu["n"], cj) if stu["n"] else None}
        if h["type"] == "ni":
            row["test"].update(marge=pr["marge_ni_victoire"], z_tango=float(P.tango_z(b, c, stu["n"], -pr["marge_ni_victoire"])) if stu["n"] else None,
                               note="superiorite sur v5 : NON testee confirmatoirement (p McNemar brut exploratoire seulement)")
        if hid in rejected:
            jr = rejected[hid]["regard"]; lev = rejected[hid]["niveau_unilateral"]; sj = S[hid][jr - 1]
            gf_reg = mc_seq(S[hid][:jr], "s", pr["alpha_garde_fou_bilateral"], pr, "ref")
            ds = (sj["s"][1] - sj["s"][2]) / sj["n"] if sj["n"] else 0.0
            crash_pairs = len(sj["paires_crash"]); crash_ok = crash_pairs <= math.floor(pr["crash_max_fraction"] * pr["regards_paires"][jr - 1])
            sens_ok = _reject(h, Ssens[hid][:jr], lev, pr) is not None
            row["garde_fou_survie"] = {"regression_significative": gf_reg is not None, "diff_survie": ds, "marge": pr["marge_garde_fou_survie"]}
            row["robustesse"] = {"paires_crash": crash_pairs, "seuil": math.floor(pr["crash_max_fraction"] * pr["regards_paires"][jr - 1]), "sensibilite_crash_defaite_rejette": sens_ok}
            if why == "regression" and sl <= jr: row.update(verdict="NEGATIF", motif=f"regression significative des victoires au regard {sl} (prioritaire sur tout rejet)")
            elif gf_reg is not None: row.update(verdict="NEGATIF", motif=f"critere principal rejete au regard {jr} mais REGRESSION SIGNIFICATIVE DE SURVIE (garde-fou)")
            elif ds < -pr["marge_garde_fou_survie"]: row.update(verdict="NON_CONCLUANT", motif=f"garde-fou survie : perte ponctuelle {100 * ds:+.1f} pts < -{100 * pr['marge_garde_fou_survie']:.0f} pts")
            elif not crash_ok or not sens_ok: row.update(verdict="NON_CONCLUANT", motif="robustesse : " + ("crashs au-dela du seuil" if not crash_ok else "le rejet ne tient pas si crash = defaite"))
            elif not confirm: row.update(verdict="EXPLORATOIRE", motif="rejet obtenu avec des seuils NON pre-enregistres : sans valeur confirmatoire")
            else: row.update(verdict="SUCCES", motif=(f"{'non-inferiorite (marge ' + format(100 * pr['marge_ni_victoire'], '.0f') + ' pts)' if h['type'] == 'ni' else 'superiorite'} en victoires "
                                                     f"etablie au regard {jr} (Holm sequentiel, niveau unilateral {lev:.5f}) sur graines de SELECTION 75-77 M ; confirmation unique 82 M requise avant toute revendication"))
        elif why == "regression": row.update(verdict="NEGATIF", motif=f"regression significative des victoires (McNemar exact sequentiel, bilateral {pr['alpha_negatif_bilateral']}) au regard {sl}")
        elif why == "futilite": row.update(verdict="NON_CONCLUANT", motif=f"futilite pre-enregistree au regard {sl} : aucun gain/parite demontre (PAS une egalite)")
        elif look == len(pr["regards_paires"]): row.update(verdict="NON_CONCLUANT", motif="fin du plan (324 paires) sans rejet : non concluant, PAS une egalite ; aucune extension")
        else: row.update(verdict="CONTINUER", motif=f"aucune borne franchie au regard {look} : evaluer le bloc suivant ({pr['blocs_seed0'][look]})")
        res["hypotheses"].append(row)
    return res


def verdict(ref_files, cand_files, look, hyp):
    """Verdict d'UNE hypothese a partir de deux bras apparies (les autres hypotheses restent EN_ATTENTE : niveau de Holm initial alpha/4, prudent)."""
    h = next((x for x in PREREG["hypotheses"] if x["nom"] == hyp or x["id"] == hyp), None)
    if h is None: raise Refus(f"hypothese {hyp!r} non pre-enregistree ({[x['nom'] for x in PREREG['hypotheses']]})")
    r = family({h["ref"]: list(ref_files), h["cand"]: list(cand_files)}, look)
    return next(x for x in r["hypotheses"] if x["id"] == h["id"]), r


def format_report(res):
    L = [f"REGLES DE DECISION {res['prereg_id']} (sha {res['prereg_sha256'][:12]}) — regard {res['regard']} ({res['paires_prevues']} paires prevues)" + ("" if res["confirmatoire"] else " — EXPLORATOIRE")]
    L += ["  ATTENTION : " + w for w in res["avertissements"]]
    for h in res["hypotheses"]:
        s = f"  {h['id']} {h['nom']} [{h['type']}] : {h['verdict']} — {h['motif']}"
        if "victoire" in h:
            v = h["victoire"]; s += (f"\n      victoires ref {v['ref']}/{v['n']} cand {v['cand']}/{v['n']} (cand-seul {v['cand_seul']}, ref-seul {v['ref_seul']}, diff {100 * v['diff']:+.1f} pts, "
                                     f"Newcombe 95 % [{100 * v['newcombe95'][0]:+.1f}, {100 * v['newcombe95'][1]:+.1f}], p McNemar brut {v['p_mcnemar_brut']:.4f})")
            sv = h["survie"]; s += f"\n      survie ref {sv['ref']}/{sv['n']} cand {sv['cand']}/{sv['n']} (diff {100 * sv['diff']:+.1f} pts) ; crashs ref {h['crash']['ref']} cand {h['crash']['cand']}"
            s += "\n      par bloc (victoires ref/cand) : " + ", ".join(f"{b['seed0']} {b['victoires_ref']}/{b['victoires_cand']}" for b in h["par_bloc"])
        if "test" in h and h["test"].get("ic_repete_diff_victoire"):
            t = h["test"]; lo, hi = t["ic_repete_diff_victoire"]; s += f"\n      IC repete (niveau unilateral {t['niveau_unilateral_holm']:.5f}, regard {t['regard_analyse']}, c_j {t['c_j']:.3f}) : [{100 * lo:+.1f}, {100 * hi:+.1f}] pts"
        L.append(s)
    return "\n".join(L)


# ---------------------------------------------------------------- calculs de planification (reproductibles)

def choose_margin(prereg=None):
    """Regle pre-enregistree de la marge : plus petite marge de la grille dont la puissance du plan NI sequentiel (vrai ecart 0, futilite au regard 2)
    au niveau de Holm le plus severe (alpha/4) atteint la cible, a la discordance de planification (sel74 v5 vs e08 : 45/108)."""
    pr = PREREG if prereg is None else prereg; r = pr["regle_marge"]; lo, hi, step = r["grille"]; lev = pr["alpha_unilateral_famille"] / 4
    m = lo
    while m <= hi + 1e-9:
        if P.ni_sequential(pr["regards_paires"], round(m, 4), r["discordance"], r["vrai_ecart"], lev, pr["depense"], tuple(pr["futilite"]["ni"]))["puissance"] >= r["puissance_visee"]: return round(m, 4)
        m += step
    return None


def ni_size_max(lev_nominal, prereg=None, grids=None):
    """Taille EXACTE maximale (sur les grilles de discordance) du plan NI sequentiel a la frontiere Delta = -marge, bornes au niveau nominal donne."""
    pr = PREREG if prereg is None else prereg; m = pr["marge_ni_victoire"]
    grids = grids or [[round(0.14 + 0.01 * i, 4) for i in range(87)], [round(0.135 + 0.01 * i, 4) for i in range(87)]]
    return max((P.ni_sequential(pr["regards_paires"], m, d, -m, lev_nominal, pr["depense"])["puissance"], d) for g in grids for d in g if m <= d <= 1)


def calibrate_ni(prereg=None):
    """Regle de calibration pre-enregistree (PREREG['ni_calibration']['regle']) : pour chaque niveau de Holm alpha/k, plus grand facteur f (pas 0,005, depuis 1)
    tel que ni_size_max(f alpha/k) <= alpha/k. Calcul deterministe (~1 min de CPU par niveau) ; resultat fige dans PREREG."""
    pr = PREREG if prereg is None else prereg; a = pr["alpha_unilateral_famille"]; out = {}
    for k in range(len([h for h in pr["hypotheses"] if h["type"] in ("ni", "sup")]), 0, -1):
        L = a / k; f = 1.0
        while ni_size_max(L * f, pr)[0] > L: f = round(f - 0.005, 3)
        out[str(k)] = f
    return out


def plan(sel74_dir=None):
    pr = PREREG; a = pr["alpha_unilateral_famille"]; looks = pr["regards_paires"]; out = {"prereg_sha256": PREREG_SHA256}
    if sel74_dir:
        base = pathlib.Path(sel74_dir); f = {"v5": "sel74_v5_n108.json", "e08": "sel74_e08_maskstop1_n108.json"}
        if all((base / x).exists() for x in f.values()):
            D = {k: {p["spec"]["_seed"]: p for p in json.load(open(base / x))["parties"]} for k, x in f.items()}; ids = sorted(set(D["v5"]) & set(D["e08"]))
            sel = {}
            for key in ("win", "survit"):
                b = sum(1 for i in ids if D["e08"][i][key] and not D["v5"][i][key]); c = sum(1 for i in ids if D["v5"][i][key] and not D["e08"][i][key])
                sel[key] = {"n": len(ids), "e08_seul": b, "v5_seul": c, "D": b + c, "discordance": (b + c) / len(ids), "wilson95_discordance": P.wilson(b + c, len(ids))}
            out["sel74_v5_vs_e08"] = sel
    out["bornes_ni_normales"] = {f"{k}": list(P.gs_bounds_normal(tuple(n / looks[-1] for n in looks), a / k, pr["depense"])) for k in (4, 3, 2, 1)}
    out["marge_choisie"] = choose_margin(); grid = []
    for d in (0.30, 0.42, 0.50):
        for k in (4, 2, 1):
            for m in (0.10, 0.11, 0.12, 0.13, 0.14, 0.15):
                r = P.ni_sequential(looks, m, d, 0.0, a / k, pr["depense"], tuple(pr["futilite"]["ni"]))
                grid.append({"discordance": d, "niveau": f"alpha/{k}", "marge": m, "puissance": r["puissance"], "effectif_moyen": r["effectif_moyen"]})
    out["puissance_ni"] = grid
    m = pr["marge_ni_victoire"]
    out["ni_calibration_facteurs"] = pr["ni_calibration"]["facteurs"]
    out["bornes_ni_calibrees"] = {f"{k}": list(ni_bounds(a / k, pr)) for k in (4, 3, 2, 1)}
    out["puissance_ni_marge_vrai_ecart"] = [{"discordance": d, "vrai_ecart": g, "niveau": f"alpha/{k}",
                                             "puissance": P.ni_sequential(looks, m, d, g, ni_nominal(a / k, pr), pr["depense"], tuple(pr["futilite"]["ni"]))["puissance"],
                                             "puissance_sans_futilite": P.ni_sequential(looks, m, d, g, ni_nominal(a / k, pr), pr["depense"])["puissance"]}
                                            for d in (0.30, 0.42, 0.50) for g in (-0.05, 0.0, 0.05) for k in (4, 1)]
    sizes = []
    for k in (4, 1):
        for d in (0.13, 0.2, 0.3, 0.42, 0.5, 0.6, 0.8, 1.0):
            sizes.append({"niveau": a / k, "discordance": d, "taille_exacte_non_calibree": P.ni_sequential(looks, m, d, -m, a / k, pr["depense"])["puissance"],
                          "taille_exacte_calibree": P.ni_sequential(looks, m, d, -m, ni_nominal(a / k, pr), pr["depense"])["puissance"]})
    out["taille_exacte_ni_frontiere"] = sizes
    sup = []
    for d in (0.30, 0.42):
        for g in (0.10, 0.15, 0.20):
            for k in (4, 1):
                r = P.sequential_plan(looks[-1], [n / looks[-1] for n in looks], g, d, 2 * a / k, pr["depense"], "cand")
                sup.append({"discordance": d, "gain": g, "niveau_unilateral": a / k, "puissance_plan_previsionnel": r["puissance"], "effectif_moyen_H1": r["effectif_moyen_H1"],
                            "bornes_k": [L["k"] for L in r["regards"]], "D_attendus": [L["D"] for L in r["regards"]]})
    out["puissance_sup_mcnemar_sequentiel"] = sup
    import numpy as np
    gf = []
    for n in looks:
        T = P._trinomial(n, 0.15, 0.15); b = np.arange(n + 1)[:, None]; c = np.arange(n + 1)[None, :]
        gf.append({"n": n, "P_veto_ponctuel_survie_si_ecart_nul_d030": float(T[((b + c) <= n) & ((b - c) / n < -pr["marge_garde_fou_survie"])].sum())})
    out["garde_fou_faux_veto"] = gf
    return out


def _print_plan(o):
    print(f"PLAN (pre-registration sha {o['prereg_sha256'][:12]})")
    if "sel74_v5_vs_e08" in o:
        for k, v in o["sel74_v5_vs_e08"].items(): print(f"  sel74 v5 vs e08 {k}: D={v['D']}/{v['n']} discordance {v['discordance']:.3f} Wilson95 [{v['wilson95_discordance'][0]:.3f}, {v['wilson95_discordance'][1]:.3f}] (e08-seul {v['e08_seul']}, v5-seul {v['v5_seul']})")
    for k, v in o["bornes_ni_normales"].items(): print(f"  bornes NI (O'Brien-Fleming, niveau unilateral alpha/{k}) : " + " / ".join(f"{x:.3f}" for x in v))
    print(f"  marge choisie par la regle : {o['marge_choisie']}")
    for r in o["puissance_ni"]: print(f"  NI d={r['discordance']:.2f} {r['niveau']:8s} marge {r['marge']:.2f} : puissance {r['puissance']:.3f} effectif moyen {r['effectif_moyen']:.0f}")
    print(f"  calibration NI (facteurs du niveau nominal par nombre k d'hypotheses actives) : {o['ni_calibration_facteurs']}")
    for k, v in o["bornes_ni_calibrees"].items(): print(f"  bornes NI CALIBREES (alpha/{k}) : " + " / ".join(f"{x:.3f}" for x in v))
    for r in o["puissance_ni_marge_vrai_ecart"]: print(f"  NI marge retenue (calibree), d={r['discordance']:.2f}, vrai ecart {100 * r['vrai_ecart']:+.0f} pts, {r['niveau']} : puissance {r['puissance']:.3f} (sans futilite {r['puissance_sans_futilite']:.3f})")
    for s in o["taille_exacte_ni_frontiere"]: print(f"  taille exacte NI a la frontiere, niveau {s['niveau']:.5f}, d {s['discordance']:.2f} : non calibree {s['taille_exacte_non_calibree']:.5f}, calibree {s['taille_exacte_calibree']:.5f}")
    for r in o["puissance_sup_mcnemar_sequentiel"]: print(f"  SUP d={r['discordance']:.2f} gain +{100 * r['gain']:.0f} pts niveau {r['niveau_unilateral']:.5f} : puissance (plan previsionnel) {r['puissance_plan_previsionnel']:.3f}, effectif moyen H1 {r['effectif_moyen_H1']:.0f}, bornes k {r['bornes_k']} sur D attendus {r['D_attendus']}")
    for r in o["garde_fou_faux_veto"]: print(f"  garde-fou : P(veto ponctuel | ecart de survie nul, d=0,30) a n={r['n']} : {r['P_veto_ponctuel_survie_si_ecart_nul_d030']:.4f}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Regles de decision pre-enregistrees it2/it2b (docs/PREREGISTRATION_IT2.md)")
    ap.add_argument("--look", type=int); ap.add_argument("--arm", action="append", default=[], help="nom=fichier1[,fichier2,...] (un fichier eval_big par bloc)")
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--sel74-dir", default=str(pathlib.Path(__file__).resolve().parents[2] / "benchmarks"))
    ap.add_argument("--calibrate", action="store_true", help="recalcule la calibration NI pre-enregistree (~4 min CPU) et la compare a PREREG")
    ap.add_argument("--json", action="store_true"); a = ap.parse_args(argv)
    if a.calibrate:
        c = calibrate_ni(); print(json.dumps({"calcule": c, "prereg": PREREG["ni_calibration"]["facteurs"], "identique": c == PREREG["ni_calibration"]["facteurs"]})); return 0
    if a.plan:
        o = plan(a.sel74_dir); print(json.dumps(o, indent=1, default=float)) if a.json else _print_plan(o); return 0
    if a.look is None or not a.arm: ap.error("--look et au moins deux --arm requis (ou --plan)")
    arms = {}
    for x in a.arm:
        k, _, v = x.partition("="); arms[k] = [f for f in v.split(",") if f]
    try: r = family(arms, a.look)
    except Refus as e:
        print(f"REFUS : {e}", flush=True); return Refus.code
    print(json.dumps(r, indent=1, default=float) if a.json else format_report(r)); return 0


if __name__ == "__main__":
    sys.exit(main())
