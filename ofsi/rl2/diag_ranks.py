"""Diagnostic de SEQUENCE (STR-036, partie « rangs >= 2 / omissions ») : aux etats de validation, compare les sequences d'actions ECHANTILLONNEES par le modele (une par etat, libre depuis l'observation) a celles du professeur :
presence de chaque type dans la decision (tous rangs), nombre d'actions par decision, repartition du type par rang. Teacher forcing impossible ici (le modele genere ses propres rangs suivants) -> mesure l'OMISSION/EXCES, pas la calibration conditionnelle.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/diag_ranks.py --data "data/agg_v5_it2/*.npz" --ckpt runs/bc_v5_dagger3/ckpt_latest.pt --out benchmarks/diag_ranks_dagger3.json"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import ckpt as CK, space as S
from ofsi.rl2.pretrain import Data

ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", required=True); ap.add_argument("--out"); ap.add_argument("--max", type=int, default=4000); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--ep-min", type=int, default=0); ap.add_argument("--ep-max", type=int, default=10**12); a = ap.parse_args()
d = Data(a.data); model = CK.build_model(CK.load(a.ckpt, "cpu"), "cpu"); model.eval(); vv = d.va[(d.D["ep"][d.va] >= a.ep_min) & (d.D["ep"][d.va] <= a.ep_max)]; idx = vv[:a.max]; torch.manual_seed(a.seed); ST = []
with torch.no_grad():
    for i in range(0, len(idx), 256):
        o, act, _ = d.batch(idx[i:i + 256], "cpu"); ST.append(model.act(o)["types"].cpu().numpy())
ST = np.concatenate(ST); TT = d.D["types"][idx]; stop = S.T["STOP"]
def n_act(x): return ((x != stop).cumprod(1)).sum(1)          # actions avant le premier STOP
res = {"n_decisions": int(len(idx)), "n_episodes": int(len(np.unique(d.D["ep"][idx]))), "ep_range": [a.ep_min, a.ep_max], "actions_par_decision": {"prof": round(float(n_act(TT).mean()), 3), "modele": round(float(n_act(ST).mean()), 3)}, "par_type": {}, "par_rang": {}}
def present(x, t): return ((x[:, :] == t) & ((x != stop).cumprod(1) > 0)).any(1)
for t in range(len(S.TYPES)):
    if t == stop: continue
    p, m = float(present(TT, t).mean()), float(present(ST, t).mean())
    if p > 0.001 or m > 0.001: res["par_type"][S.TYPES[t]] = {"prof_present": round(p, 4), "modele_present": round(m, 4)}
for r in range(TT.shape[1]):
    res["par_rang"][str(r)] = {"prof_stop": round(float((TT[:, r] == stop).mean()), 3), "modele_stop": round(float((ST[:, r] == stop).mean()), 3)}
print(json.dumps({k: v for k, v in res.items() if k != "par_type"}, indent=1)); print("type : presence dans la decision (prof / modele)")
for k, v in sorted(res["par_type"].items(), key=lambda kv: -kv[1]["prof_present"]): print(f"  {k:22s} {v['prof_present']:.3f} / {v['modele_present']:.3f}")
res["_meta"] = {"ckpt": a.ckpt, "portee": "sequence libre echantillonnee du modele aux etats de validation de l'agregat ; une seule echantillonnage par etat (graine %d)" % a.seed}
if a.out: json.dump(res, open(a.out, "w"), indent=1)
