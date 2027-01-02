"""Verificateur et analyse UNIQUE pre-enregistres d'E1/E3 (docs/PREREGISTRATION_E1E3.md, STR-088 §A). Ecrit AVANT toute partie E1/E3.

PLAN (fige ; son SHA-256 est publie dans chaque sortie) : checkpoint it3 fige ; blocs NA1 (91 000 001-150), NA2 (91 000 151-300), CTRL (91 001 001-180) ;
bras (specifications d'agent eval_e1e3) :
  A0 it3 argmax natif | A1 it3 @ P_c (tie_uniform) | A2 it3 sample | A3 it3 geo_generic (EXPLORATOIRE, facultatif)
  B0 v5 natif | B1 v5 @ P_c | B2 v5 @ tuile native d'it3 | B3 it3 @ tuile native de v5.
E1 (famille primaire, NA = NA1+NA2, 300 paires) : A2 vs A0 et A1 vs A0, victoires et survie -> 4 McNemar exacts bilateraux, Holm alpha 0,05 ;
   SUCCES d'un mode = rejet en sa faveur (victoires ou survie) ET autre critere NA >= -5 pts ET garde-fou CTRL (Europe+Asia, victoires ET survie : pas de degradation
   significative (McNemar exact brut p < 0,05 en defaveur du mode) ET difference >= -10 pts) ; sinon argmax conserve.
   Futilite NON CONTRAIGNANTE apres NA1 (150 paires) : si pour A1 ET A2 les differences NA1 victoires ET survie sont <= 0 -> arret d'E1 (NA2 non joue pour A2).
E3 (famille primaire separee, NA 300 paires) : A1 vs B1 (meme tuile P_c), victoires et survie, Holm 0,05, bilateral (ecart de competence apres apparition).
Secondaire (estimations, IC, AUCUNE confirmation) : benefice du choix (A0-A1 ; placebo A/A B0-B1), plan d'echange 2x2 (B0, B2, B3, A0) avec interaction,
croissance d50/d100/d200, part de territoire, rang, cout de terrain de la cellule et temps de calcul, couverture densite (strates nat_r400 <= 6 / 7-21 / > 21) et regions (3x3).
REFUS (code 7, aucun verdict) : agent/horizon/profil/drapeaux/identite moteur/modules spawndec differents, git sale, graine hors plan, doublon, paire absente,
partie en erreur, mode d'apparition non conforme, tuile incoherente entre bras qui doivent la partager (A1=B1, B2=A0, B3=B0), tuile jouee != tuile prevue
hors ligne AVANT le lancement (reports/e1e3/plan_tuiles.json, versionne avec ce plan).
Usage : python ofsi/rl2/e1e3_verdict.py --stage futilite|final [--dir benchmarks] [--out reports/e1e3/verdict.json]"""
import sys, json, math, hashlib, argparse, pathlib, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

ROOT = pathlib.Path(__file__).resolve().parents[2]

CK = "runs/_snap/spawn_it3_last.pt"
FD = "reports/e1e3/forced"
PLAN = {
    "schema": "ofsi-prereg-e1e3-1", "document": "docs/PREREGISTRATION_E1E3.md", "checkpoint": CK, "checkpoint_sha256": "c36498f11fa20e06bbdd732fe3489c8bf2b5a39002b49c105221864ea1bbf9c6",
    "blocs": {"NA1": {"seed0": 91000000, "maps": ["NorthAmerica"], "bots": [20, 100], "games": 75},
              "NA2": {"seed0": 91000150, "maps": ["NorthAmerica"], "bots": [20, 100], "games": 75},
              "CTRL": {"seed0": 91001000, "maps": ["Europe", "Asia"], "bots": [20, 100], "games": 45}},
    "difficulty": "Medium", "horizon": 2500, "profil": {"obs_profile": "v3", "spawnfeat": "share", "fracs": "fine"},
    "perf_requis": {"OFSI_DECODE_SEED": "hash", "OFSI_MASKSTOP": "1", "OFSI_PARAMMASK": "1", "OFSI_NSTART_FIX": "1"},
    "bras": {"A0": f"spawndec:argmax:spawngreedy:{CK}", "A1": f"spawndec:tie_uniform:spawngreedy:{CK}", "A2": f"spawndec:sample:spawngreedy:{CK}",
             "A3": f"spawndec:geo_generic:spawngreedy:{CK}", "B0": "spawndec:native:teacher5", "B1": "spawndec:tie_uniform:teacher5",
             "B2": f"spawndec:forced:{FD}/it3_argmax_natif.json:teacher5", "B3": f"spawndec:forced:{FD}/v5_natif.json:spawngreedy:{CK}"},
    "blocs_par_bras": {"A0": ["NA1", "NA2", "CTRL"], "A1": ["NA1", "NA2", "CTRL"], "A2": ["NA1", "NA2", "CTRL"], "A3": ["NA1", "NA2"],
                       "B0": ["NA1", "NA2", "CTRL"], "B1": ["NA1", "NA2", "CTRL"], "B2": ["NA1", "NA2"], "B3": ["NA1", "NA2"]},
    "fichier": "benchmarks/e1e3_{bras}_{bloc}.json",
    "fichiers_plan_sha256": {"reports/e1e3/plan_tuiles.json": "77e5551a31911280efa58bca37e0ce3a86919d1e69e4f12ca9e4fcef3c510a19",
                             "reports/e1e3/forced/it3_argmax_natif.json": "e27e0e6417c81043a378b378b855a02ee6aa8c21e9d153846624647dea6a45da",
                             "reports/e1e3/forced/v5_natif.json": "433f7ad8bb38d104424431d337b25ce3ad3edde53e98c49c357d3bf0a1c29fd0"},
    "alpha_holm": 0.05, "garde_fou_pp": 0.05, "garde_fou_ctrl_pp": 0.10, "alpha_garde_fou_ctrl": 0.05, "strates_nat_r400": [6, 21], "bootstrap": 2000, "graine_bootstrap": 20261205,
}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Refus(Exception):
    code = 7


def bloc_specs(bloc):
    b = PLAN["blocs"][bloc]; out, k = {}, 0
    for m in b["maps"]:
        for nb in b["bots"]:
            for _ in range(b["games"]):
                k += 1; s = f"bg{b['seed0'] + k:08d}"; out[s] = {"map": m, "bots": nb, "difficulty": PLAN["difficulty"], "overtime": True, "_seed": s, "_id": k}
    return out


def _core(sp): return {k: sp.get(k) for k in ("map", "bots", "difficulty", "overtime", "_seed", "_id")}


def load_arm(bras, bloc, src):
    """Charge un bras sur un bloc ; REFUS au moindre ecart au plan. Retourne (parties {graine: partie}, identite)."""
    d = src if isinstance(src, dict) else json.loads(pathlib.Path(src).read_text()); name = f"{bras}/{bloc}"
    if d.get("agent") != PLAN["bras"][bras]: raise Refus(f"{name} : agent {d.get('agent')!r} != {PLAN['bras'][bras]!r}")
    if d.get("horizon") != PLAN["horizon"]: raise Refus(f"{name} : horizon {d.get('horizon')!r}")
    pf = {"obs_profile": d.get("obs_profile"), "spawnfeat": d.get("spawnfeat") or "legacy", "fracs": d.get("fracs")}
    if pf != PLAN["profil"]: raise Refus(f"{name} : profil {pf}")
    code = d.get("code") or {}; perf = (d.get("profil") or {}).get("perf") or {}
    if code.get("git_dirty") is not False: raise Refus(f"{name} : git_dirty = {code.get('git_dirty')!r}")
    for k, v in PLAN["perf_requis"].items():
        if perf.get(k) != v: raise Refus(f"{name} : drapeau {k} = {perf.get(k)!r}")
    specs, games = bloc_specs(bloc), {}
    mode = PLAN["bras"][bras].split(":")[1]
    for p in d.get("parties", []):
        sp = p.get("spec") or {}; sd = sp.get("_seed")
        if sd not in specs: raise Refus(f"{name} : graine {sd!r} HORS PLAN")
        if _core(sp) != _core(specs[sd]): raise Refus(f"{name} : spec de {sd} differente du plan")
        if sd in games: raise Refus(f"{name} : graine {sd} en double")
        if "error" in p or "win" not in p or "survit" not in p: raise Refus(f"{name} : partie {sd} en erreur technique non resolue")
        lg = p.get("spawn_decodage") or {}
        if lg.get("mode") != mode or "tuile_choisie" not in lg: raise Refus(f"{name} : spawn_decodage absent ou mode {lg.get('mode')!r} != {mode!r} ({sd})")
        if (p.get("integrite") or {}).get("agent") != PLAN["bras"][bras]: raise Refus(f"{name} : integrite.agent different ({sd})")
        games[sd] = p
    miss = sorted(set(specs) - set(games))
    if miss: raise Refus(f"{name} : {len(miss)} paires absentes (ex. {miss[:3]})")
    ident = {"engine_commit": code.get("engine_commit"), "adapter_sha256": code.get("adapter_sha256"), "perf": json.dumps(perf, sort_keys=True), "spawn_decode": json.dumps(d.get("spawn_decode"), sort_keys=True)}
    return games, ident


def load_all(dirpath, bras_list, blocs_filter=None, loader=None):
    """{bras: {graine: partie}} sur les blocs du plan (filtres) ; identite commune exigee. `loader(bras, bloc)` -> dict (tests)."""
    out, ids = {}, {}
    for b in bras_list:
        out[b] = {}
        for bl in PLAN["blocs_par_bras"][b]:
            if blocs_filter and bl not in blocs_filter: continue
            src = loader(b, bl) if loader else pathlib.Path(dirpath) / pathlib.Path(PLAN["fichier"].format(bras=b, bloc=bl)).name
            if not isinstance(src, dict) and not pathlib.Path(src).exists(): raise Refus(f"fichier absent : {src}")
            g, ident = load_arm(b, bl, src); out[b].update(g); ids[(b, bl)] = ident
    vals = {json.dumps(v, sort_keys=True) for v in ids.values()}
    if len(vals) > 1: raise Refus(f"identites moteur/adaptateur/drapeaux/modules differentes entre bras : {sorted(ids)}")
    if ids and (next(iter(ids.values()))["engine_commit"] is None or next(iter(ids.values()))["adapter_sha256"] is None): raise Refus("identite moteur/adaptateur absente")
    return out


def tile(p): return p["spawn_decodage"]["tuile_choisie"]


def check_tiles(A, forced_dir=None, plan_file=None):
    """Coherence des tuiles entre bras qui doivent les partager (sinon REFUS) + tuiles natives = plan hors ligne (fichiers forces)."""
    pairs = [("A1", "B1", "P_c commune"), ("B2", "A0", "v5 sur la tuile native d'it3"), ("B3", "B0", "it3 sur la tuile native de v5")]
    for x, y, why in pairs:
        if x in A and y in A:
            for sd in set(A[x]) & set(A[y]):
                if tile(A[x][sd]) != tile(A[y][sd]): raise Refus(f"tuile {x} != {y} ({why}) pour {sd}")
    for f, h in PLAN["fichiers_plan_sha256"].items():               # fichiers pre-enregistres : jamais regeneres apres coup
        used = (plan_file and pathlib.Path(plan_file).resolve() == (ROOT / f).resolve()) or (forced_dir and (ROOT / f).parent.resolve() == pathlib.Path(forced_dir).resolve())
        if used and hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h: raise Refus(f"{f} : SHA-256 different du plan pre-enregistre")
    if plan_file:
        pl = json.loads(pathlib.Path(plan_file).read_text())["tuiles"]
        for arm, games in A.items():
            bad = [sd for sd in games if int(pl[sd][arm]) != tile(games[sd])]
            if bad: raise Refus(f"{arm} : tuile jouee != tuile prevue hors ligne (plan pre-enregistre) pour {len(bad)} graines (ex. {bad[:3]})")
    if forced_dir:
        for arm, f in (("A0", "it3_argmax_natif.json"), ("B0", "v5_natif.json")):
            if arm not in A: continue
            tl = json.loads((pathlib.Path(forced_dir) / f).read_text())["tiles"]
            bad = [sd for sd in A[arm] if int(tl[sd]) != tile(A[arm][sd])]
            if bad: raise Refus(f"{arm} : tuile native jouee != plan hors ligne pour {len(bad)} graines (ex. {bad[:3]})")


def sel(A, arm, pred): return {sd: p for sd, p in A[arm].items() if pred(p["spec"])}


def paired(cand, ref, key):
    sds = sorted(set(cand) & set(ref)); t = [0, 0, 0, 0]
    for sd in sds:
        a, b = bool(cand[sd][key]), bool(ref[sd][key]); t[0 if a and b else 1 if a else 2 if b else 3] += 1
    n = sum(t); b, c = t[1], t[2]
    if n == 0: return {"n": 0}
    return {"n": n, "tableau_n11_cand_seul_ref_seul_n00": t, "taux_cand": (t[0] + t[1]) / n, "taux_ref": (t[0] + t[2]) / n, "diff": (b - c) / n,
            "ic95_newcombe": list(P.newcombe_paired(*t)), "discordance": (b + c) / n, "p_exact": P.mcnemar_exact_p(b, c)}


NA = lambda s: s["map"] == "NorthAmerica"
CTRL = lambda s: s["map"] != "NorthAmerica"


def family(tests, alpha):
    hol = P.holm([t["p_exact"] for t in tests], alpha)
    for t, h in zip(tests, hol): t.update(p_holm=h["p_ajuste"], rejet_holm=bool(h["rejet"]))
    return tests


def e1_primary(A):
    """4 tests (A2, A1) x (victoires, survie) vs A0 sur NA, Holm ; regle de succes avec garde-fous NA et CTRL."""
    gf = PLAN["garde_fou_pp"]; tests = []; res = {}
    for m in ("A2", "A1"):
        for key, nom in (("win", "victoires"), ("survit", "survie")):
            t = paired(sel(A, m, NA), sel(A, "A0", NA), key); t.update(mode=m, critere=nom); tests.append(t)
    family(tests, PLAN["alpha_holm"])
    for m in ("A2", "A1"):
        tt = {t["critere"]: t for t in tests if t["mode"] == m}
        ctrl = {nom: paired(sel(A, m, CTRL), sel(A, "A0", CTRL), key) for key, nom in (("win", "victoires"), ("survit", "survie"))} if ("CTRL" in PLAN["blocs_par_bras"][m] and any(CTRL(p["spec"]) for p in A[m].values())) else None
        ok = False; motifs = []
        for k in ("victoires", "survie"):
            o = "survie" if k == "victoires" else "victoires"
            if tt[k]["rejet_holm"] and tt[k]["diff"] > 0:
                g_na = tt[o]["diff"] >= -gf - 1e-12; g_ct = ctrl is not None and all((ctrl[x]["diff"] >= 0 or ctrl[x]["p_exact"] >= PLAN["alpha_garde_fou_ctrl"]) and ctrl[x]["diff"] >= -PLAN["garde_fou_ctrl_pp"] - 1e-12 for x in ctrl)
                if g_na and g_ct: ok = True; motifs.append(f"{k} rejetee (Holm) en faveur de {m} ; garde-fous NA et CTRL respectes")
                else: motifs.append(f"{k} rejetee mais garde-fou {'NA' if not g_na else 'CTRL'} non respecte")
        res[m] = {"succes": ok, "motifs": motifs or ["aucun rejet Holm en faveur du mode"], "na": tt, "ctrl": ctrl}
    dmin = min(t["discordance"] for t in tests)
    concl = ("E1_" + "+".join(m for m in ("A2", "A1") if res[m]["succes"]) + "_SUPERIEUR") if any(res[m]["succes"] for m in res) else ("E1_NON_CONFIRME_INCERTAIN" if dmin < 0.32 else "E1_NON_CONFIRME")
    regle = "argmax CONSERVE ; diagnostiquer etiquettes/representation de la tete d'apparition ; PAS de reentrainement par reflexe" if not any(res[m]["succes"] for m in res) else "mode superieur : candidat par defaut POUR CE CHECKPOINT, a repliquer sur cartes/graines non vues avant toute generalisation"
    return {"conclusion": concl, "regle": regle, "tests": tests, "par_mode": res}


def futility(A):
    """Regle d'arret NON CONTRAIGNANTE apres NA1 : arret d'E1 si, pour A1 ET A2, diff NA1 victoires <= 0 ET survie <= 0."""
    out = {}
    for m in ("A2", "A1"):
        out[m] = {nom: paired(sel(A, m, NA), sel(A, "A0", NA), key) for key, nom in (("win", "victoires"), ("survit", "survie"))}
    stop = all(out[m][k]["diff"] <= 0 for m in out for k in out[m])
    return {"arret_futilite": stop, "detail": out, "note": "regle non contraignante (ne modifie pas l'erreur de type I) ; aucun test d'efficacite intermediaire"}


def e3_primary(A):
    tests = []
    for key, nom in (("win", "victoires"), ("survit", "survie")):
        t = paired(sel(A, "A1", NA), sel(A, "B1", NA), key); t.update(critere=nom, contraste="it3@P_c - v5@P_c"); tests.append(t)
    family(tests, PLAN["alpha_holm"])
    rej = [t for t in tests if t["rejet_holm"]]
    concl = "E3_ECART_POLITIQUE_" + ("V5_MEILLEUR" if all(t["diff"] < 0 for t in rej) else "IT3_MEILLEUR" if all(t["diff"] > 0 for t in rej) else "MIXTE") if rej else "E3_AUCUN_ECART_DEMONTRE_INCERTAIN"
    return {"conclusion": concl, "tests": tests}


def boot_ci(diffs, B, seed):
    """IC 95 % percentile du MOYEN d'une liste de differences appariees (reechantillonnage des graines)."""
    if not diffs: return None
    r = random.Random(seed); n = len(diffs); m = [sum(diffs[r.randrange(n)] for _ in range(n)) / n for _ in range(B)]; m.sort()
    return [m[int(0.025 * B)], m[int(0.975 * B) - 1]]


def swap_2x2(A, pred=NA):
    """Plan d'echange : y(agent, position) ; effet position, effet agent, interaction = (v5@Pv5 - v5@Pit3) - (it3@Pv5 - it3@Pit3) ; IC bootstrap par graine."""
    need = ("B0", "B2", "B3", "A0")
    if not all(x in A for x in need): return None
    S = sorted(set.intersection(*[set(sel(A, x, pred)) for x in need])); out = {"n": len(S)}
    for key, nom in (("win", "victoires"), ("survit", "survie")):
        y = {x: [float(bool(A[x][sd][key])) for sd in S] for x in need}
        pos = [(a - b + c - d) / 2 for a, b, c, d in zip(y["B0"], y["B2"], y["B3"], y["A0"])]
        ag = [(a - c + b - d) / 2 for a, b, c, d in zip(y["B0"], y["B2"], y["B3"], y["A0"])]
        inter = [(a - b) - (c - d) for a, b, c, d in zip(y["B0"], y["B2"], y["B3"], y["A0"])]
        f = lambda v: {"moyenne": sum(v) / len(v) if v else None, "ic95_bootstrap": boot_ci(v, PLAN["bootstrap"], PLAN["graine_bootstrap"])}
        out[nom] = {"taux": {x: sum(y[x]) / len(S) for x in need}, "effet_position_Pv5_moins_Pit3": f(pos), "effet_agent_v5_moins_it3": f(ag), "interaction": f(inter)}
    return out


def growth(p, k):
    h = p.get("tuiles_hist") or []; return h[k] if k < len(h) else (0 if p.get("end") == "dead" else None)


def continuous(cand, ref):
    """Croissance d50/d100/d200 (tuiles_hist indices 1/3/7, pas de 25 decisions), part de territoire, rang, temps : moyenne des differences appariees + IC bootstrap."""
    S = sorted(set(cand) & set(ref)); out = {}
    for nom, fn in (("log1p_tuiles_d50", lambda p: growth(p, 1)), ("log1p_tuiles_d100", lambda p: growth(p, 3)), ("log1p_tuiles_d200", lambda p: growth(p, 7)),
                    ("part_territoire", lambda p: p.get("part_territoire")), ("rang", lambda p: p.get("rang")), ("secondes", lambda p: p.get("secondes"))):
        d = []
        for sd in S:
            a, b = fn(cand[sd]), fn(ref[sd])
            if a is None or b is None: continue
            d.append((math.log1p(a) - math.log1p(b)) if nom.startswith("log1p") else (a - b))
        out[nom] = {"n": len(d), "moyenne_diff": (sum(d) / len(d) if d else None), "ic95_bootstrap": boot_ci(d, PLAN["bootstrap"], PLAN["graine_bootstrap"])}
    return out


def coverage(A, geo_factory=None):
    """Couverture des positions jouees : strates de densite (nat_r400, seuils FIXES) et regions 3x3 (coordonnees normalisees), par bras et carte, + cout moyen de terrain."""
    if geo_factory is None:
        from ofsi.rl2.spawn_decode import fast_geo as geo_factory
    lo, hi = PLAN["strates_nat_r400"]; out = {}
    for arm, games in A.items():
        for sd, p in games.items():
            m = p["spec"]["map"]; c = (p.get("integrite") or {}).get("spawn_choisie") or {}; g = geo_factory(m)
            if c.get("x") is None: continue
            f = g.features(c["x"], c["y"]); W, H = g.m["W_full"], g.m["H_full"]
            s = "peu_dense" if f["nat_r400"] <= lo else ("intermediaire" if f["nat_r400"] <= hi else "dense"); reg = f"r{min(2, 3 * c['y'] // H)}{min(2, 3 * c['x'] // W)}"
            o = out.setdefault(arm, {}).setdefault(m, {"n": 0, "strates": {}, "regions": {}, "cout": []})
            o["n"] += 1; o["strates"][s] = o["strates"].get(s, 0) + 1; o["regions"][reg] = o["regions"].get(reg, 0) + 1
            if f["cout_moy"] is not None: o["cout"].append(f["cout_moy"])
    for arm in out:
        for m in out[arm]: c = out[arm][m].pop("cout"); out[arm][m]["cout_terrain_moyen"] = (sum(c) / len(c) if c else None)
    return out


def run(a, loader=None, geo_factory=None):
    if a["stage"] == "futilite":
        A = load_all(a.get("dir", "benchmarks"), ["A0", "A1", "A2"], blocs_filter=["NA1"], loader=loader); check_tiles(A, a.get("forced_dir"), a.get("plan_tuiles"))
        return {"plan_sha256": PLAN_SHA256, "etape": "futilite_NA1", **futility(A)}
    arms = [b for b in PLAN["bras"] if (b != "A3" or a.get("avec_A3")) and (b != "A2" or not a.get("e1_arrete"))]
    A = load_all(a.get("dir", "benchmarks"), arms, loader=loader); check_tiles(A, a.get("forced_dir"), a.get("plan_tuiles"))
    e1 = {"conclusion": "E1_ARRETE_FUTILITE_NON_CONFIRMATOIRE", "regle": "argmax CONSERVE ; diagnostiquer etiquettes/representation ; PAS de reentrainement par reflexe"} if a.get("e1_arrete") else e1_primary(A)
    res = {"plan_sha256": PLAN_SHA256, "plan": PLAN, "E1": e1, "E3": e3_primary(A)}
    sec = {"statut": "SECONDAIRE / DESCRIPTIF (aucune confirmation)",
           "benefice_choix_it3_A0_moins_A1": {nom: paired(sel(A, "A0", NA), sel(A, "A1", NA), k) for k, nom in (("win", "victoires"), ("survit", "survie"))},
           "placebo_AA_v5_B0_moins_B1": {nom: paired(sel(A, "B0", NA), sel(A, "B1", NA), k) for k, nom in (("win", "victoires"), ("survit", "survie"))},
           "echange_2x2_NA": swap_2x2(A), "par_carte_bots": {}, "continu": {}}
    cells = sorted({(p["spec"]["map"], p["spec"]["bots"]) for p in A["A0"].values()})
    for cmp_, (x, y) in {**({"A2-A0": ("A2", "A0")} if "A2" in A else {}), "A1-A0": ("A1", "A0"), "A1-B1": ("A1", "B1"), "B0-B1": ("B0", "B1")}.items():
        for (m, nb) in cells:
            pr = lambda s, m=m, nb=nb: s["map"] == m and s["bots"] == nb
            cx, cy = sel(A, x, pr), sel(A, y, pr)
            if cx and cy: sec["par_carte_bots"].setdefault(cmp_, {})[f"{m}-{nb}"] = {nom: paired(cx, cy, k) for k, nom in (("win", "victoires"), ("survit", "survie"))}
        sec["continu"][cmp_] = {"NA": continuous(sel(A, x, NA), sel(A, y, NA)), "CTRL": continuous(sel(A, x, CTRL), sel(A, y, CTRL))}
    if "A3" in A: sec["A3_geo_generic_EXPLORATOIRE"] = {nom: paired(sel(A, "A3", NA), sel(A, "A0", NA), k) for k, nom in (("win", "victoires"), ("survit", "survie"))}
    sec["couverture"] = coverage(A, geo_factory); res["secondaire"] = sec
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", required=True, choices=("futilite", "final")); ap.add_argument("--dir", default="benchmarks")
    ap.add_argument("--forced-dir", default=FD); ap.add_argument("--plan-tuiles", default="reports/e1e3/plan_tuiles.json"); ap.add_argument("--avec-A3", action="store_true"); ap.add_argument("--e1-arrete", action="store_true", help="E1 arrete pour futilite apres NA1 (A2 non joue sur NA2)"); ap.add_argument("--out"); ap.add_argument("--plan-sha", action="store_true")
    a = ap.parse_args(argv)
    if a.plan_sha: print(PLAN_SHA256); return 0
    try: res = run({"stage": a.stage, "dir": a.dir, "forced_dir": a.forced_dir, "plan_tuiles": a.plan_tuiles, "avec_A3": a.avec_A3, "e1_arrete": a.e1_arrete})
    except Refus as e: print("REFUS :", e); return 7
    s = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out: pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(a.out).write_text(s)
    print(s); return 0


if __name__ == "__main__": sys.exit(main())
