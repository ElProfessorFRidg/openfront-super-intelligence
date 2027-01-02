"""Couverture TECHNIQUE de la perception pre-apparition sv5 (aucune decision, aucune issue de partie, aucune politique) : que distingue sv5 parmi les candidats
d'apparition que la banque historique (x/W, y/H, part de masse) ne distingue pas ? Mesure au tick de decision actuel (tick 1) et apres 4 ticks d'attente.
Graines TECHNIQUES non numeriques « sv5-tech-<carte>-<i> » (disjointes de tous les blocs numeriques reserves) ; positions seulement.
Usage : PYTHONPATH=. OFSI_SPAWNVIEW=v5 python ofsi/rl2/sv5_coverage.py --maps NorthAmerica:100,Europe:100,World:100 --n 8 --out reports/programme_perception/couverture_sv5.json
Ce n'est PAS une mesure de competence : seulement la quantite d'information exposee (variabilite entre ex aequo de masse maximale)."""
import argparse, json, random, statistics as st
import numpy as np
from ofsi.client import OFEnvProc
from ofsi.rl2 import spawn_view as SV

F = {n: i for i, n in enumerate(SV.FEATS)}


def cands_like_env2(e, seed, W):
    """Meme tirage que env2.Session.start : 64 parmi spawn_candidates(stride=10, min_tiles=40), random.Random(seed), tries par indice."""
    c = e.spawn_candidates(stride=10, min_tiles=40); sizes, of = e.landmasses(c); rng = random.Random(seed)
    idx = list(range(len(c))); rng.shuffle(idx); idx = sorted(idx[:64])
    return [(c[i] % W, c[i] // W, sizes[of[i]], c[i]) for i in idx]


def summarize(X, ties):
    T = X[ties]
    def rng_(name): col = T[:, F[name]]; return [round(float(col.min()), 4), round(float(col.max()), 4)]
    distinct_dyn = len({tuple(np.round(r[F["own_nation_r25"]:F["unc_S"] + 1], 6)) for r in T})
    return {"n_ex_aequo_masse_max": int(len(ties)), "vecteurs_sv5_distincts_parmi_ex_aequo": len({tuple(np.round(r, 6)) for r in T}),
            "vecteurs_dynamiques_distincts": distinct_dyn,
            "plage_unc_g100": rng_("unc_g100"), "plage_acc_g100": rng_("acc_g100"), "plage_own_nation_r200": rng_("own_nation_r200"), "plage_nplay_nation_r200": rng_("nplay_nation_r200"),
            "plage_near_nation": rng_("near_nation"), "plage_coast_d": rng_("coast_d"), "plage_landfrac_r100": rng_("landfrac_r100"),
            "part_ex_aequo_cote": round(float(T[:, F["shore"]].mean()), 3), "part_ex_aequo_occupes": round(float(T[:, F["occupied"]].mean()), 3)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--maps", default="NorthAmerica:100,Europe:100,World:100"); ap.add_argument("--n", type=int, default=8); ap.add_argument("--wait", type=int, default=4); ap.add_argument("--out")
    a = ap.parse_args(); out = {"version": SV.VERSION, "wait": a.wait, "graines": "sv5-tech-<carte>-<i> (techniques, non numeriques)", "lignes": [], "resume": {}}
    for item in a.maps.split(","):
        m, b = item.split(":")
        for i in range(a.n):
            seed = f"sv5-tech-{m}-{i}"; e = OFEnvProc(); r = e.reset(map=m, seed=seed, agents=1, difficulty="Medium", nations="default", bots=int(b))
            cs = cands_like_env2(e, seed, r["mapW"]); mass = np.array([c[2] for c in cs]); ties = np.flatnonzero(mass == mass.max())
            e.step(1); row = {"carte": m, "bots": int(b), "graine": seed}
            for tag, extra in (("tick1", 0), (f"tick{1 + a.wait}", a.wait)):
                if extra: e.step(extra)
                v = SV.fetch(e, [c[3] for c in cs]); X = SV.build(v, len(cs))["sv5_cand"][:len(cs)]
                row[tag] = {"tick": v["tick"], "visible": v["visible"], **summarize(X, ties)}
            out["lignes"].append(row); e.close(); print(json.dumps(row, ensure_ascii=False)[:400], flush=True)
        R = [x for x in out["lignes"] if x["carte"] == m]
        out["resume"][item] = {tag: {"ex_aequo_mediane": st.median(x[tag]["n_ex_aequo_masse_max"] for x in R),
                                      "vecteurs_dynamiques_distincts_mediane": st.median(x[tag]["vecteurs_dynamiques_distincts"] for x in R),
                                      "unc_g100_plage_mediane": [st.median(x[tag]["plage_unc_g100"][0] for x in R), st.median(x[tag]["plage_unc_g100"][1] for x in R)],
                                      "nplay_nation_r200_plage_mediane": [st.median(x[tag]["plage_nplay_nation_r200"][0] for x in R), st.median(x[tag]["plage_nplay_nation_r200"][1] for x in R)]}
                               for tag in ("tick1", f"tick{1 + a.wait}")}
    print(json.dumps(out["resume"], ensure_ascii=False, indent=1))
    if a.out: open(a.out, "w").write(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
