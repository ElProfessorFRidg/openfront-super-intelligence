"""Diagnostic de l'apparition : sur tous les etats d'apparition (premiere decision = SPAWN) de l'agregat, compare la part de masse terrestre (feature 2 de la banque 'spawn') du candidat choisi par le modele (argmax du pointeur, teacher forcing sur l'etat) a celle du professeur et au maximum disponible.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/diag_spawn.py --data "data/agg_v5_it2/*.npz" --ckpt runs/bc_v5_dagger3/ckpt_latest.pt --out benchmarks/diag_spawn_dagger3.json"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import ckpt as CK, space as S
from ofsi.rl2.pretrain import Data
ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", required=True); ap.add_argument("--out"); a = ap.parse_args()
d = Data(a.data); model = CK.build_model(CK.load(a.ckpt, "cpu"), "cpu"); model.eval()
idx = np.where(d.D["types"][:, 0] == S.T["SPAWN"])[0]; o0 = S.OFF["spawn"][0]; print("etats d'apparition :", len(idx))
R = {"modele": [], "prof": [], "max": [], "n_cand": [], "pmax": []}
with torch.no_grad():
    for i in range(0, len(idx), 256):
        b = idx[i:i + 256]; o, act, _ = d.batch(b, "cpu"); sc = model.act(o, actions=act)["ptr_scores"].numpy()[:, 0]
        bank = o["bank"].numpy(); P = d.D["ptrs"][b][:, 0]
        for j in range(len(b)):
            s = sc[j, o0:o0 + 64]; ok = o["bmask"].numpy()[j, o0:o0 + 64].astype(bool)
            if not ok.any(): continue
            lm = bank[j, o0:o0 + 64, 2]; z = np.where(ok, s[:64], -1e9); pr = np.exp(z - z.max()); pr /= pr.sum(); R["pmax"].append(float(pr[ok & (lm >= lm[ok].max() - 1e-12)].sum())); m = int(np.argmax(np.where(ok, s[:64], -1e9)))
            R["modele"].append(float(lm[m])); R["prof"].append(float(lm[P[j] - o0])); R["max"].append(float(lm[ok].max())); R["n_cand"].append(int(ok.sum()))
M, Pf, X = (np.array(R[k]) for k in ("modele", "prof", "max"))
res = {"n": int(len(M)), "candidats_moyens": float(np.mean(R["n_cand"])),
       "part_masse_moyenne": {"modele": float(M.mean()), "prof": float(Pf.mean()), "max_dispo": float(X.mean())},
       "frac_sur_la_masse_maximale": {"modele": float((M >= X - 1e-6).mean()), "prof": float((Pf >= X - 1e-6).mean())},
       "proba_echantillonnage_sur_masse_max": float(np.mean(R["pmax"])), "portee": "teacher forcing ; tous les etats d'apparition de l'agregat (entrainement ET validation) ; argmax du pointeur"}
print(json.dumps(res, indent=1))
if a.out: json.dump(res, open(a.out, "w"), indent=1)
