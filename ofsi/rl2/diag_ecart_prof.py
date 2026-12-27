"""EXPLORATOIRE, hors ligne : ou it6 s'ecarte de son professeur E2, sur des collectes JAMAIS vues a l'entrainement (dagger_it6_s944-950). Aucune partie jouee.
Memes etats pour les deux : ordres du professeur (etiquettes) contre ordres tires par l'eleve (comme en jeu). Strates : attaque recue ou non, et 300 dernieres decisions des parties mortes ou non.
Rapport eleve / professeur = nombre de decisions contenant le type ; IC 95 % par bootstrap d'episodes.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/diag_ecart_prof.py --data DOSSIER --ckpt X.pt --out Y.json
Porte it7 (docs/PREREGISTRATION_IT7.md) : diag_ecart_prof.py --porte reference.json nouveau.json   ;   --selftest"""
import sys, glob, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import space as S, ckpt as C
from ofsi.rl2.collect_v2 import F16


def batch(D, i):
    o = {k: torch.from_numpy(D[k][i].astype(np.float32)) for k in F16}
    for k, n in (("pmask", S.N_PLAYERS), ("umask", S.N_UNITS), ("amask", S.N_ATT), ("bmask", S.NB), ("type_mask", S.NT)): o[k] = torch.from_numpy(np.unpackbits(D[k][i], axis=1)[:, :n].astype(bool))
    o["ptr_mask"] = torch.from_numpy(np.unpackbits(D["ptr_mask"][i], axis=1)[:, :S.NT * S.NB].reshape(len(i), S.NT, S.NB).astype(bool)); return o


def present(t):
    """[N,3] -> [N,NT] : types emis avant le premier STOP."""
    out = np.zeros((len(t), S.NT), bool); ok = np.ones(len(t), bool)
    for k in range(t.shape[1]): ok &= t[:, k] != S.T["STOP"]; out[np.flatnonzero(ok), t[ok, k]] = True
    return out


def ratio(ep, x, y, B=1000):
    u, inv = np.unique(ep, return_inverse=True); a, b = (np.bincount(inv, weights=v.astype(float), minlength=len(u)) for v in (x, y))
    if b.sum() == 0: return None
    ids = np.random.default_rng(0).integers(0, len(u), (B, len(u))); s, t = a[ids].sum(1), b[ids].sum(1); r = s[t > 0] / t[t > 0]
    return [round(float(a.sum() / b.sum()), 3), round(float(np.percentile(r, 2.5)), 3), round(float(np.percentile(r, 97.5)), 3)]


def porte(A, B, n=4000):
    """Surprise de l'eleve (-logp des ordres du professeur) : B / A, moyenne simple des strates 20 et 100 bots, IC 95 % par bootstrap d'episodes. Regle figee : >= 1,10 et borne basse > 1."""
    g = np.random.default_rng(0); m, t = [], []
    for D in (A, B):
        a, b = 0.0, 0.0
        for k in ("20", "100"):
            e = np.array([[x["nll"], x["n"]] for x in D["episodes"] if str(x["bots"]) == k], float)
            if len(e) < 10: raise SystemExit(f"REFUS : {len(e)} episodes a {k} bots (minimum 10)")
            i = g.integers(0, len(e), (n, len(e))); a = a + e[:, 0].sum() / e[:, 1].sum() / 2; b = b + e[i, 0].sum(1) / e[i, 1].sum(1) / 2
        m.append(a); t.append(b)
    q = t[1] / t[0]; lo, hi = np.percentile(q, [2.5, 97.5]); r = m[1] / m[0]
    return {"surprise_reference": round(m[0], 4), "surprise_nouveau": round(m[1], 4), "rapport": round(float(r), 4), "ic95": [round(float(lo), 4), round(float(hi), 4)], "decision": "ENTRAINER" if r >= 1.10 and lo > 1 else "NE_PAS_ENTRAINER"}


def selftest():
    g = np.random.default_rng(1); mk = lambda f, k=40: {"episodes": [{"bots": b, "n": 100, "nll": float(100 * f * g.uniform(.9, 1.1))} for b in (20, 100) for _ in range(k)]}
    ok = {"egal": porte(mk(1), mk(1))["decision"] == "NE_PAS_ENTRAINER", "hausse": porte(mk(1), mk(1.3))["decision"] == "ENTRAINER", "hausse_faible": porte(mk(1), mk(1.05))["decision"] == "NE_PAS_ENTRAINER"}
    try: porte(mk(1), mk(1, 5)); ok["refus"] = False
    except SystemExit: ok["refus"] = True
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    if "--selftest" in sys.argv: sys.exit(selftest())
    if "--porte" in sys.argv: i = sys.argv.index("--porte"); print(json.dumps(porte(*(json.loads(pathlib.Path(x).read_text()) for x in sys.argv[i + 1:i + 3])), indent=1)); return
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", required=True); ap.add_argument("--out", required=True); ap.add_argument("--n", type=int, default=4000, help="decisions tirees par collecte"); a = ap.parse_args()
    torch.set_num_threads(2); torch.manual_seed(0); rng = np.random.default_rng(0); m = C.build_model(C.load(a.ckpt, "cpu"), "cpu"); m.eval(); d = pathlib.Path(a.data); R = {k: [] for k in ("ep", "step", "att", "dead", "bots", "left", "P", "E", "fp", "fe", "same", "nll")}
    for mf in sorted(d.glob("meta_*.json")):
        s = mf.stem.split("_")[1]; M = {e["ep"]: e for e in json.loads(mf.read_text())["episodes"]}; Z = [np.load(f) for f in sorted(d.glob(f"shard_{s}_*.npz"))]
        keys = (*F16, "pmask", "umask", "amask", "bmask", "type_mask", "ptr_mask", "types", "ptrs", "params", "ep", "step"); D = {k: np.concatenate([z[k] for z in Z]) for k in keys}
        idx = np.sort(rng.permutation(np.flatnonzero(D["step"] > 0))[:a.n])
        for j in range(0, len(idx), 128):
            i = idx[j:j + 128]; o = batch(D, i)
            with torch.inference_mode(): r = m.act(o, greedy=False); f = m.act(o, actions={k: torch.from_numpy(D[k][i].astype(np.int64)) for k in ("types", "ptrs", "params")})
            R["nll"].append(-f["logp"].float().numpy())
            ty, pt, pa = (r[k].numpy() for k in ("types", "ptrs", "params")); P, E = present(D["types"][i]), present(ty); ap_ = S.T["ATTACK_PLAYER"]
            def fr(t, q):                                                  # fraction de troupes de l'ordre ATTACK_PLAYER (nan sinon)
                h = t == ap_; return np.where(h.any(1), S.FRACS[q[np.arange(len(t)), h.argmax(1)]], np.nan)
            def tg(t, q): h = t == ap_; return np.where(h.any(1), q[np.arange(len(t)), h.argmax(1)], -1)
            R["P"].append(P); R["E"].append(E); R["fp"].append(fr(D["types"][i], D["params"][i])); R["fe"].append(fr(ty, pa)); x, y = tg(D["types"][i], D["ptrs"][i]), tg(ty, pt); R["same"].append(np.where((x >= 0) & (y >= 0), (x == y).astype(float), np.nan))
            R["ep"].append(D["ep"][i]); R["step"].append(D["step"][i]); R["att"].append(D["atts"][i][:, 8:, 1].astype(np.float32).sum(1)); e = [M[int(q)] for q in D["ep"][i]]
            R["dead"].append(np.array([q["end"] == "dead" for q in e])); R["bots"].append(np.array([q["bots"] for q in e])); R["left"].append(np.array([q["steps"] for q in e]) - D["step"][i])
        print(s, len(idx), flush=True)
    R = {k: np.concatenate(v) for k, v in R.items()}; fin = R["dead"] & (R["left"] <= 300)
    G = {"tout": np.ones(len(fin), bool), "sans_attaque": R["att"] <= 0, "attaque_faible": (R["att"] > 0) & (R["att"] <= .3), "attaque_forte": R["att"] > .3, "300_avant_mort": fin, "hors_mort": ~R["dead"], "20": R["bots"] == 20, "100": R["bots"] == 100}; out = {}
    for g, k in G.items():
        q = {"n": int(k.sum()), "episodes": int(len(np.unique(R["ep"][k]))), "types": {}}
        for t, nom in enumerate(S.TYPES):
            np_, ne = int(R["P"][k, t].sum()), int(R["E"][k, t].sum())
            if np_ + ne >= 20: q["types"][nom] = {"prof_pour_1000": round(1000 * np_ / k.sum(), 1), "eleve_pour_1000": round(1000 * ne / k.sum(), 1), "rapport_ic95": ratio(R["ep"][k], R["E"][k, t], R["P"][k, t]), "rappel": round(float((R["P"] & R["E"])[k, t].sum() / max(np_, 1)), 3)}
        q["attaque_joueur"] = {"fraction_prof": round(float(np.nanmean(R["fp"][k])), 3), "fraction_eleve": round(float(np.nanmean(R["fe"][k])), 3), "meme_cible": round(float(np.nanmean(R["same"][k])), 3)}; out[g] = q
    out["episodes"] = [{"ep": int(e), "bots": int(R["bots"][k][0]), "mort": bool(R["dead"][k][0]), "n": int(k.sum()), "nll": round(float(R["nll"][k].sum()), 4)} for e in np.unique(R["ep"]) for k in (R["ep"] == e,)]
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1))
    for g, q in out.items():
        if g == "episodes": continue
        print("\n==", g, q["n"], "decisions", q["episodes"], "episodes", q["attaque_joueur"])
        for t, v in q["types"].items(): print(f"  {t:22s} prof {v['prof_pour_1000']:6} eleve {v['eleve_pour_1000']:6} rapport {v['rapport_ic95']} rappel {v['rappel']}")


if __name__ == "__main__": main()
