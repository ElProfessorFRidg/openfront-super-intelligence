"""Concordance CIBLE / FRACTION avec le professeur a type egal (teacher forcing, chaque rang conditionne par le prefixe du professeur). Par type : n, top-1 et top-3 du pointeur, rang moyen du pointeur du professeur, concordance de fraction (indice exact et |ecart| moyen en indices de grille).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/diag_conc.py --data "data/agg_v5_it2/*.npz" --ckpt runs/bc_v5_dagger3/ckpt_latest.pt --out benchmarks/diag_conc_dagger3.json"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import ckpt as CK, space as S
from ofsi.rl2.pretrain import Data

ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", required=True); ap.add_argument("--out"); ap.add_argument("--max", type=int, default=5000); ap.add_argument("--ep-min", type=int, default=0); ap.add_argument("--ep-max", type=int, default=10**12); a = ap.parse_args()
d = Data(a.data); model = CK.build_model(CK.load(a.ckpt, "cpu"), "cpu"); model.eval(); vv = d.va[(d.D["ep"][d.va] >= a.ep_min) & (d.D["ep"][d.va] <= a.ep_max)]; idx = vv[:a.max]
SC, PL = [], []
with torch.no_grad():
    for i in range(0, len(idx), 256):
        o, act, _ = d.batch(idx[i:i + 256], "cpu"); out = model.act(o, actions=act); SC.append(out["ptr_scores"].numpy()); PL.append(out["param_logits"].numpy())
SC = np.concatenate(SC); PL = np.concatenate(PL); T = d.D["types"][idx]; P = d.D["ptrs"][idx]; Q = d.D["params"][idx]; stop = S.T["STOP"]
nop = model.no_ptr.cpu().numpy(); up = model.uses_param.cpu().numpy(); res = {}
alive = (np.concatenate([np.ones((len(idx), 1), bool), (T[:, :-1] != stop).cumprod(1).astype(bool)], 1)) & (T != stop)
for t in np.unique(T[alive]):
    m = alive & (T == t); r = {"n": int(m.sum())}
    if not nop[t]:
        sc = SC[m]; tgt = P[m]; order = np.argsort(-sc, axis=1); rk = (order == tgt[:, None]).argmax(1); ncand = (sc > -1e8).sum(1)
        r.update({"ptr_top1": round(float((rk == 0).mean()), 3), "ptr_top3": round(float((rk < 3).mean()), 3), "rang_moyen_prof": round(float(rk.mean()), 2), "candidats_moyens": round(float(ncand.mean()), 1), "ptr_hasard_top1": round(float((1.0 / np.maximum(ncand, 1)).mean()), 3)})
    if up[t]:
        pl = PL[m]; pa = pl.argmax(-1); q = Q[m]; r.update({"param_top1": round(float((pa == q).mean()), 3), "param_ecart_moyen_indices": round(float(np.abs(pa - q).mean()), 2)})
    res[S.TYPES[t]] = r
for k, v in sorted(res.items(), key=lambda kv: -kv[1]["n"]): print(f"{k:22s}", v)
res["_meta"] = {"ckpt": a.ckpt, "n_decisions": int(len(idx)), "ep_range": [a.ep_min, a.ep_max], "portee": "teacher forcing ; validation ; type conditionne par le professeur"}
if a.out: json.dump(res, open(a.out, "w"), indent=1)
