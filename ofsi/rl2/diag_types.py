"""Calibration par TYPE (premiere sous-action) aux etats du professeur : pour chaque type d'action du professeur, frequence, rappel (argmax == type du professeur) et probabilite moyenne du modele.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/diag_types.py --data "data/agg_v5_it1/*.npz" --ckpt runs/bc_v5_dagger2/ckpt_e05.pt [--out f.json]"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import ckpt as CK, space as S
from ofsi.rl2.pretrain import Data
from ofsi.rl2.model import PolicyV2

ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", required=True); ap.add_argument("--out"); ap.add_argument("--max", type=int, default=6000); a = ap.parse_args()
d = Data(a.data); model = CK.build_model(CK.load(a.ckpt, "cpu"), "cpu"); model.eval(); idx = d.va[:a.max]; P = []; 
with torch.no_grad():
    for i in range(0, len(idx), 256):
        o, act, _ = d.batch(idx[i:i + 256], "cpu"); P.append(model.act(o, actions=act)["type_probs0"].float().numpy())
P = np.concatenate(P); t0 = d.D["types"][idx, 0]; res = {}
for t in np.unique(t0):
    s = t0 == t; res[S.TYPES[t]] = {"n": int(s.sum()), "frac_prof": round(float(s.mean()), 4), "rappel_argmax": round(float((P[s].argmax(1) == t).mean()), 3), "proba_moy": round(float(P[s, t].mean()), 3), "frac_pred_argmax": round(float((P.argmax(1) == t).mean()), 4)}
for k, v in sorted(res.items(), key=lambda kv: -kv[1]["n"]): print(f"{k:22s}", v)
# STR-036 : sortie machine complete (tous les types) : marginales, Brier, NLL, fiabilite par bins, incertitude par episode (bootstrap)
ep = d.D["ep"][idx]; eps = np.unique(ep); inv = np.searchsorted(eps, ep); rng = np.random.default_rng(0); full = {}
for t in range(P.shape[1]):
    y = (t0 == t).astype(np.float64); pr = P[:, t].astype(np.float64)
    if y.sum() == 0 and pr.mean() < 1e-4: continue
    brier = (pr - y) ** 2; sb = np.bincount(inv, weights=brier, minlength=len(eps)); n = np.bincount(inv, minlength=len(eps)).astype(float)
    bs = [sb[k].sum() / n[k].sum() for k in (rng.integers(0, len(eps), len(eps)) for _ in range(300))]
    bins = np.linspace(0, 1, 6); b_i = np.clip(np.digitize(pr, bins) - 1, 0, 4)
    rel = [{"bin": [round(float(bins[i]), 1), round(float(bins[i + 1]), 1)], "n": int((b_i == i).sum()), "p_moy": round(float(pr[b_i == i].mean()), 4) if (b_i == i).any() else None, "freq_prof": round(float(y[b_i == i].mean()), 4) if (b_i == i).any() else None} for i in range(5)]
    full[S.TYPES[t]] = {"freq_prof": round(float(y.mean()), 4), "p_marginale_modele": round(float(pr.mean()), 4), "brier": round(float(brier.mean()), 5), "brier_ic95_episodes": [round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)], "fiabilite": rel}
res["_complet_marginal_brier_fiabilite"] = full; res["_meta"] = {"ckpt": a.ckpt, "n_decisions": int(len(idx)), "n_episodes": int(len(eps)), "portee": "1re sous-action, teacher forcing, etats de validation de l'agregat (pas de rollout libre, pas de rang >= 2, pas de phase)"}
if a.out: json.dump(res, open(a.out, "w"), indent=1)
print("\nCALIBRATION globale (premiere sous-action) : frequence professeur vs probabilite moyenne du modele (echantillonne)")
for t in np.argsort(-P.mean(0))[:8]: print(f"{S.TYPES[t]:22s} prof {float((t0 == t).mean()):.3f}  modele {float(P[:, t].mean()):.3f}")
