"""E1/E3 — ETAPE HORS LIGNE (STR-088 §A.1) : comment les eleves choisissent leur apparition, SANS JOUER de partie.

Pour chaque graine d'un bloc : env2.Session.start (reinitialisation du moteur + 1 tick de phase d'apparition, AUCUNE decision jouee) -> observation d'apparition
EXACTE de l'evaluation ; puis, hors ligne :
  - scores masques du pointeur SPAWN de chaque checkpoint (passe gloutonne, aucun tirage) : argmax, probabilites, entropie, masse sur les ex aequo de masse
    maximale, quasi-ex aequo (ecart de score < 0,1 / 0,5), egalites exactes ;
  - choix reproduits de v5 (TeacherV5, rng = Random(_id)) et des modes tie_uniform / sample / geo_generic (u = spawn_decode.spawn_u) ;
  - VALIDATION (bloc sel78) : argmax hors ligne == tuile CHOISIE enregistree dans benchmarks/sel78_{it3,it2b}_n270.json, et v5 hors ligne == sel78_v5 ;
  - invariance a la PERMUTATION des candidats (scores permutes avec correspondance des indices ; meme tuile) ;
  - descripteurs geographiques (diag_na_geo : nat_r400, vor_terre, cout_moy, rivage) de la tuile choisie et ESPERANCE sous la distribution apprise / uniforme
    -> l'argmax est-il le probleme, ou la distribution apprise est-elle elle-meme concentree ?
Aucune issue de partie n'est lue (sauf les tuiles enregistrees de sel78, pour la validation). Usage (basse priorite, 1 processus) :
  PATH=$PWD/tools/node24/node_modules/.bin:$PATH nice -n 15 env PYTHONPATH=. python ofsi/rl2/e1_spawn_offline.py --block sel78 --out reports/e1e3/offline_sel78.json
  ... --block e1e3 --out reports/e1e3/offline_e1e3.json --forced-dir reports/e1e3/forced   (tuiles natives v5 / it3 pour l'echange symetrique d'E3)"""
import os, sys, json, math, pathlib, argparse, time, statistics as stt
for _k, _v in {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}.items(): os.environ.setdefault(_k, _v)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
CKPTS = {"it3": "runs/_snap/spawn_it3_last.pt", "it2b": "runs/_snap/spawn_it2b_last.pt", "u782": "runs/_snap/ppo_it2b_local_u782.pt"}
STRATES = (6, 21)          # tertiles nat_r400 des apparitions v5 NA-sel78 (DIAGNOSTIC_NORTHAMERICA §4) : <= 6 peu dense, 7-21, > 21 dense ; FIXES ici avant E1/E3


def block_specs(block):
    from ofsi.rl2 import eval_big as EB
    if block == "sel78": return EB.specs(["Europe", "NorthAmerica", "Asia"], [20, 100], ["Medium"], 45, 78000000)
    if block == "e1e3":
        out = []
        for st, (maps, games, s0) in {"NA1": (["NorthAmerica"], 75, 91000000), "NA2": (["NorthAmerica"], 75, 91000150), "CTRL": (["Europe", "Asia"], 45, 91001000)}.items():
            for s in EB.specs(maps, [20, 100], ["Medium"], games, s0): out.append({**s, "_stage": st})
        return out
    if block == "valid": return EB.specs(["Asia"], [20], ["Medium"], 3, 99900000)          # validation technique (6 parties max), jamais une mesure
    raise SystemExit(f"bloc inconnu {block}")


class Model:
    """Reseau charge comme league.NeuralAgent (meme construction), expose ce qu'il faut a spawn_decode.neural_spawn_scores."""
    def __init__(self, path):
        import torch
        from ofsi.rl2 import ckpt as C
        from ofsi.rl2.model import collate, infer_ctx
        self.m = C.build_model(C.load(path, "cpu"), "cpu"); self.m.eval(); self.collate, self.infer_ctx, self.dev = collate, infer_ctx, "cpu"


def permute_obs(obs, cands, perm):
    """Observation et candidats avec les emplacements SPAWN permutes : nouvel emplacement j <- ancien candidat perm[j]."""
    from ofsi.rl2 import space as S
    o0 = S.OFF["spawn"][0]; n = len(perm); src = o0 + np.asarray(perm); dst = o0 + np.arange(n)
    o = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in obs.items()}
    o["bank"][dst] = obs["bank"][src]; o["bmask"][dst] = obs["bmask"][src]; o["ptr_mask"][:, dst] = obs["ptr_mask"][:, src]
    return o, [cands[i] for i in perm]


def ckpt_metrics(sc, cands, valid, u, u_s):
    from ofsi.rl2 import spawn_decode as D
    n = len(cands); s = np.asarray(sc[:n], np.float64); p = D.softmax_valid(s, valid); T = D.tie_set(cands, valid)
    am = int(np.argmax(sc[:n])); sv = np.sort(s[valid])[::-1]; H = float(-(p[p > 0] * np.log(p[p > 0])).sum())
    pt = p[T] / p[T].sum() if p[T].sum() > 0 else None; Ht = float(-(pt[pt > 0] * np.log(pt[pt > 0])).sum()) if pt is not None else None
    return {"argmax": am, "argmax_dans_ex_aequo": am in T, "p_argmax": float(p[am]), "p_max": float(p.max()), "masse_ex_aequo": float(p[T].sum()), "n_ex_aequo": len(T),
            "entropie": H, "entropie_ex_aequo_cond": Ht, "entropie_norm_ex_aequo": (Ht / math.log(len(T)) if (Ht is not None and len(T) > 1) else None), "n_effectif": math.exp(H),
            "ecart_top1_top2": float(sv[0] - sv[1]) if len(sv) > 1 else None, "n_quasi_0p1": int((sv[1:] >= sv[0] - 0.1).sum()), "n_quasi_0p5": int((sv[1:] >= sv[0] - 0.5).sum()),
            "egalites_exactes_max": int((np.asarray(sc[:n])[valid] == np.asarray(sc[:n])[am]).sum() - 1), "sample": D.choose("sample", cands, valid, u_s, scores=sc)[0], "sample_u_commun": D.choose("sample", cands, valid, u, scores=sc)[0], "p": p}


def run(a):
    from ofsi.rl2.env2 import Session
    from ofsi.rl2 import spawn_decode as D, space as S, diag_na_geo as G
    from ofsi.rl2.league import TeacherAgent
    from ofsi.rl2.teacher_v5 import TeacherV5
    import torch; torch.set_num_threads(1)                                  # basse priorite : un seul fil (une evaluation tourne en parallele)
    specs = block_specs(a.block)
    if a.limit: specs = specs[:a.limit]
    models = {k: Model(str(ROOT / v)) for k, v in CKPTS.items() if k in a.ckpts.split(",")}
    rec = {}
    if a.block == "sel78":
        for ag in ("v5", "it3", "it2b"):
            d = json.loads((ROOT / f"benchmarks/sel78_{ag}_n270.json").read_text()); rec[ag] = {p["spec"]["_seed"]: p["integrite"]["spawn_choisie"]["tile"] for p in d["parties"]}
    geos = {}; rows = []; sess = Session(20, 2550); t0 = time.time(); rng = np.random.default_rng(12345); obs_ref = {}
    try:
        for sp in specs:
            cfg = {"map": sp["map"], "bots": sp["bots"], "difficulty": sp["difficulty"], "overtime": True}
            obs = sess.start(cfg, sp["_seed"]); st, costs, cands = sess.cur; o0 = S.OFF["spawn"][0]; n = len(cands["spawn"]); sp_c = cands["spawn"]
            valid = np.asarray(obs["ptr_mask"][S.T["SPAWN"], o0:o0 + n], bool); u = D.spawn_u(sp["_seed"]); T = D.tie_set(sp_c, valid)
            # observation hors candidats : identique entre graines et cartes ? (le contexte de la tete d'apparition ne depend alors QUE des candidats)
            sig = {k: obs[k].tobytes() for k in ("self", "players", "pmask", "units", "umask", "atts", "amask", "grid", "type_mask")}
            if not obs_ref: obs_ref.update(sig)
            same_ctx = all(sig[k] == obs_ref[k] for k in sig)
            v5 = TeacherAgent(TeacherV5, sp["_id"]).act(obs, st, costs, cands); v5i = int(v5[0][1]) - o0
            if sp["map"] not in geos: geos[sp["map"]] = D.fast_geo(sp["map"])
            gg = geos[sp["map"]]; feat = [gg.features(c[0], c[1]) for c in sp_c]
            geo_i = D.choose("geo_generic", sp_c, valid, u, geo={i: feat[i]["vor_terre"] for i in T})[0]
            row = {"seed": sp["_seed"], "_id": sp["_id"], "map": sp["map"], "bots": sp["bots"], "stage": sp.get("_stage"), "n_cand": n, "n_valides": int(valid.sum()), "n_ex_aequo": len(T), "u": u,
                   "ordre_trie_par_tuile": all(sp_c[i][3] < sp_c[i + 1][3] for i in range(n - 1)), "contexte_identique": same_ctx,
                   "v5": v5i, "tie_uniform": D.choose("tie_uniform", sp_c, valid, u)[0], "geo_generic": geo_i, "tuiles": [int(c[3]) for c in sp_c], "xy": [[c[0], c[1]] for c in sp_c], "masse": [c[2] for c in sp_c],
                   "feat": [{k: f[k] for k in ("nat_r400", "vor_terre", "cout_moy", "rivage", "d_nation")} for f in feat], "ex_aequo": T, "ckpt": {}}
            if rec: row["valide_v5"] = (int(sp_c[v5i][3]) == rec["v5"][sp["_seed"]])
            for k, mdl in models.items():
                sc = D.neural_spawn_scores(mdl, obs); m = ckpt_metrics(sc, sp_c, valid, u, D.spawn_u(sp["_seed"], D.SALT_SAMPLE)); p = m.pop("p")
                m["esperance_nat_r400_p"] = float(sum(p[i] * feat[i]["nat_r400"] for i in range(n))); m["esperance_vor_terre_p"] = float(sum(p[i] * feat[i]["vor_terre"] for i in range(n)))
                m["esperance_part_dense_p"] = float(sum(p[i] for i in range(n) if feat[i]["nat_r400"] > STRATES[1]))
                if k in rec: m["valide_argmax_sel78"] = (int(sp_c[m["argmax"]][3]) == rec[k][sp["_seed"]])
                if len(rows) < a.perm_checks or sp["_id"] % 45 == 1:            # invariance a la permutation (quelques graines par carte)
                    perm = rng.permutation(n); op, cp = permute_obs(obs, sp_c, perm); sc2 = D.neural_spawn_scores(mdl, op)
                    inv = np.empty(n, int); inv[perm] = np.arange(n)           # ancien i -> nouvel emplacement inv[i]
                    m["permutation"] = {"ecart_max_scores": float(np.abs(np.asarray(sc2[:n])[inv] - np.asarray(sc[:n])).max()), "meme_tuile_argmax": int(cp[int(np.argmax(sc2[:n]))][3]) == int(sp_c[m["argmax"]][3])}
                row["ckpt"][k] = m
            rows.append(row)
            if len(rows) % 30 == 0: print(f"{len(rows)}/{len(specs)} {time.time() - t0:.0f}s", flush=True)
    finally:
        sess.close()
    return rows


def strate(x): return "peu_dense" if x <= STRATES[0] else ("intermediaire" if x <= STRATES[1] else "dense")


def summarize(rows, ckpts):
    """Resume par carte (et NA-20/100) : validations, concentration de l'argmax vs distribution apprise vs uniforme ex aequo vs v5 (nat_r400, strates)."""
    out = {"n": len(rows), "ordre_trie": all(r["ordre_trie_par_tuile"] for r in rows), "contexte_identique_toutes_graines": all(r["contexte_identique"] for r in rows)}
    if "valide_v5" in rows[0]: out["valide_v5"] = f"{sum(r['valide_v5'] for r in rows)}/{len(rows)}"
    groups = {}
    for r in rows: groups.setdefault(r["map"], []).append(r); groups.setdefault(f"{r['map']}-{r['bots']}", []).append(r)
    med = lambda v: (stt.median(v) if v else None)
    for g, rs in sorted(groups.items()):
        G = {"n": len(rs), "n_ex_aequo_med": med([r["n_ex_aequo"] for r in rs])}
        def pos(key_fn):
            nat = [r["feat"][key_fn(r)]["nat_r400"] for r in rs]; vt = [r["feat"][key_fn(r)]["vor_terre"] for r in rs]; tiles = [r["tuiles"][key_fn(r)] for r in rs]
            S3 = {s: sum(strate(x) == s for x in nat) for s in ("peu_dense", "intermediaire", "dense")}
            return {"nat_r400_med": med(nat), "vor_terre_med": med(vt), "strates": S3, "tuiles_distinctes": len(set(tiles))}
        G["v5"] = pos(lambda r: r["v5"]); G["tie_uniform"] = pos(lambda r: r["tie_uniform"]); G["geo_generic"] = pos(lambda r: r["geo_generic"])
        G["uniforme_ex_aequo_esperance_nat_r400_med"] = med([stt.mean(r["feat"][i]["nat_r400"] for i in r["ex_aequo"]) for r in rs])
        G["uniforme_ex_aequo_part_dense_moy"] = stt.mean(stt.mean(strate(r["feat"][i]["nat_r400"]) == "dense" for i in r["ex_aequo"]) for r in rs)
        for k in ckpts:
            cm = [r["ckpt"][k] for r in rs if k in r["ckpt"]]
            if not cm: continue
            A = {"argmax": pos(lambda r: r["ckpt"][k]["argmax"]), "sample": pos(lambda r: r["ckpt"][k]["sample"]),
                 "argmax_dans_ex_aequo": f"{sum(c['argmax_dans_ex_aequo'] for c in cm)}/{len(cm)}", "p_argmax_med": med([c["p_argmax"] for c in cm]), "masse_ex_aequo_med": med([c["masse_ex_aequo"] for c in cm]),
                 "entropie_norm_ex_aequo_med": med([c["entropie_norm_ex_aequo"] for c in cm if c["entropie_norm_ex_aequo"] is not None]), "n_effectif_med": med([c["n_effectif"] for c in cm]),
                 "ecart_top1_top2_med": med([c["ecart_top1_top2"] for c in cm]), "part_quasi_ex_aequo_0p1": stt.mean(c["n_quasi_0p1"] > 0 for c in cm), "part_quasi_ex_aequo_0p5": stt.mean(c["n_quasi_0p5"] > 0 for c in cm),
                 "egalites_exactes": sum(c["egalites_exactes_max"] > 0 for c in cm), "esperance_nat_r400_p_med": med([c["esperance_nat_r400_p"] for c in cm]),
                 "esperance_part_dense_p_moy": stt.mean(c["esperance_part_dense_p"] for c in cm),
                 "argmax_identique_sample": f"{sum(c['argmax'] == c['sample'] for c in cm)}/{len(cm)}", "sample_u_commun_identique_tie_uniform": f"{sum(r['ckpt'][k]['sample_u_commun'] == r['tie_uniform'] for r in rs)}/{len(rs)}", "argmax_identique_tie_uniform": f"{sum(r['ckpt'][k]['argmax'] == r['tie_uniform'] for r in rs)}/{len(rs)}",
                 "argmax_identique_v5": f"{sum(r['ckpt'][k]['argmax'] == r['v5'] for r in rs)}/{len(rs)}"}
            if "valide_argmax_sel78" in cm[0]: A["valide_argmax_sel78"] = f"{sum(c['valide_argmax_sel78'] for c in cm)}/{len(cm)}"
            pc = [c["permutation"] for c in cm if "permutation" in c]
            if pc: A["permutation"] = {"n": len(pc), "ecart_max_scores": max(x["ecart_max_scores"] for x in pc), "meme_tuile": f"{sum(x['meme_tuile_argmax'] for x in pc)}/{len(pc)}"}
            G[k] = {kk: v for kk, v in A.items() if v is not None}
        out[g] = G
    return out


def write_forced(rows, outdir, ckpt="it3"):
    """Fichiers de tuiles imposees pour l'echange symetrique d'E3 (calcules HORS LIGNE : choix deterministes de v5 natif et de l'argmax de l'eleve natif)."""
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True); files = {}
    for name, fn in (("v5_natif", lambda r: r["v5"]), (f"{ckpt}_argmax_natif", lambda r: r["ckpt"][ckpt]["argmax"])):
        d = {"schema": "ofsi-forced-spawn-1", "source": name, "calcul": "hors ligne, ofsi/rl2/e1_spawn_offline.py (Session.start, aucune partie)", "tiles": {r["seed"]: r["tuiles"][fn(r)] for r in rows}}
        p = outdir / f"{name}.json"; p.write_text(json.dumps(d, indent=0)); files[name] = str(p)
    return files


def plan_tiles(rows, ckpt="it3"):
    """Tuiles PREVUES hors ligne par bras E1/E3 (verifiees ensuite par e1e3_verdict : tuile jouee != prevue -> REFUS)."""
    P = {}
    for r in rows:
        c = r["ckpt"][ckpt]; t = r["tuiles"]
        P[r["seed"]] = {"A0": t[c["argmax"]], "A1": t[r["tie_uniform"]], "A2": t[c["sample"]], "A3": t[r["geo_generic"]], "B0": t[r["v5"]], "B1": t[r["tie_uniform"]], "B2": t[c["argmax"]], "B3": t[r["v5"]]}
    return {"schema": "ofsi-plan-tuiles-e1e3-1", "checkpoint": CKPTS[ckpt], "calcul": "hors ligne (Session.start, aucune partie), ofsi/rl2/e1_spawn_offline.py", "tuiles": P}


def main(argv=None):
    if argv is None and "--rows-to-plan" in sys.argv:                    # python e1_spawn_offline.py --rows-to-plan <rows.jsonl> <sortie.json>
        i = sys.argv.index("--rows-to-plan"); rows = [json.loads(l) for l in open(sys.argv[i + 1])]
        pathlib.Path(sys.argv[i + 2]).write_text(json.dumps(plan_tiles(rows), indent=0)); print(f"{len(rows)} graines -> {sys.argv[i + 2]}"); return
    ap = argparse.ArgumentParser(); ap.add_argument("--block", required=True, choices=("sel78", "e1e3", "valid")); ap.add_argument("--ckpts", default="it3,it2b,u782")
    ap.add_argument("--out", required=True); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--perm-checks", type=int, default=6); ap.add_argument("--forced-dir", default="")
    a = ap.parse_args(argv); rows = run(a); ck = a.ckpts.split(",")
    summ = summarize(rows, ck); out = ROOT / a.out; out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows)); out.write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    if a.forced_dir: summ["fichiers_forces"] = write_forced(rows, ROOT / a.forced_dir); out.write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    print(json.dumps(summ, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
