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
if a.out: json.dump(res, open(a.out, "w"), indent=1)
print("\nCALIBRATION globale (premiere sous-action) : frequence professeur vs probabilite moyenne du modele (echantillonne)")
for t in np.argsort(-P.mean(0))[:8]: print(f"{S.TYPES[t]:22s} prof {float((t0 == t).mean()):.3f}  modele {float(P[:, t].mean()):.3f}")
