"""DIAGNOSTIC des fractions (STR-014) : sur des etats des demonstrations du professeur v5 (jeu de validation par episode), teacher-forcing du TYPE et du POINTEUR du professeur, puis distribution de fraction du reseau
(softmax de la tete de parametre) comparee a la fraction reelle du professeur : masse de probabilite au-dessus de 0,30, mediane/quantiles de la fraction ECHANTILLONNEE et MODALE, par type d'action. Mesure hors partie (pas de dynamique),
donc montre si la tete de parametre attribue trop de masse aux grandes fractions, independamment de la trajectoire. Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/diag_fractions.py --ckpt <ckpt> --data "data/demos_v5/shard_*.npz" --out traces/diag_fractions_xxx.json"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import space as S, ckpt as CK
from ofsi.rl2.pretrain import Data
from ofsi.rl2.model import PolicyV2


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ckpt", required=True); ap.add_argument("--data", required=True); ap.add_argument("--out", default=""); ap.add_argument("--max", type=int, default=3000); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--onpolicy", action="store_true", help="STR-015 : decisions REELLEMENT echantillonnees par le reseau (type, pointeur, fraction, TOUS les slots) sur les etats de validation, stratifiees par slot ; compare aux fractions du professeur sur les memes etats")
    a = ap.parse_args(); data = Data(a.data, seed=a.seed); pl = CK.load(a.ckpt, "cpu"); m = PolicyV2(**(pl.get("arch") or CK.arch_from_state(pl["model"]))); m.load_state_dict(pl["model"]); m.eval()
    T = data.D["types"][:, 0]; idx_all = data.va[np.isin(T[data.va], [S.T["ATTACK_NEUTRAL"], S.T["ATTACK_PLAYER"], S.T["BOAT"]])]; rng = np.random.default_rng(a.seed); idx_all = rng.permutation(idx_all)[:a.max]
    if a.onpolicy:
        torch.manual_seed(0); st = {}; teach = {}; fr = S.FRACS.astype(float)
        with torch.no_grad():
            for i in range(0, len(idx_all), 128):
                idx = np.sort(idx_all[i:i + 128]); o, act, _ = data.batch(idx, "cpu"); out = m.act(o)
                for j, ii in enumerate(idx):
                    for k in range(S.M_SUB):
                        t = int(out["types"][j, k])
                        if S.TYPES[t] in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT"): st.setdefault((S.TYPES[t], k), []).append(float(fr[int(out["params"][j, k])]))
                    for k in range(S.M_SUB):
                        t = int(data.D["types"][ii, k])
                        if S.TYPES[t] in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT"): teach.setdefault(S.TYPES[t], []).append(float(data.D["frac"][ii, k]) if "frac" in data.D else float(fr[int(data.D["params"][ii, k])]))
        summ = {"etats": int(len(idx_all)), "episodes_validation": int(data.eps_va), "reseau_par_type_et_slot": {f"{n}|slot{k}": {"n": len(v), "part_gt_0.3": round(float(np.mean(np.array(v) > 0.3)), 4), "mediane": round(float(np.median(v)), 5)} for (n, k), v in sorted(st.items())},
                "professeur_par_type": {n: {"n": len(v), "part_gt_0.3": round(float(np.mean(np.array(v) > 0.3)), 4), "mediane": round(float(np.median(v)), 5)} for n, v in sorted(teach.items())}, "avertissement": "incertitude PAR EPISODE (peu d'episodes de validation), pas par decision independante"}
        print(json.dumps(summ, indent=1)[:2500])
        if a.out: pathlib.Path(a.out).write_text(json.dumps({"ckpt": a.ckpt, "data": a.data, "onpolicy": summ}, indent=1), encoding="utf-8")
        return
    res = {}; fr = S.FRACS.astype(float); g = torch.Generator().manual_seed(0)
    with torch.no_grad():
        for i in range(0, len(idx_all), 128):
            idx = np.sort(idx_all[i:i + 128]); o, act, _ = data.batch(idx, "cpu"); out = m.act(o, actions=act); p = torch.softmax(out["param_logits"][:, 0], -1).numpy()
            for j, ii in enumerate(idx):
                name = S.TYPES[int(T[ii])]; d = res.setdefault(name, {"n": 0, "masse_gt03_reseau": [], "masse_gt03_prof": [], "frac_prof": [], "frac_mode": [], "frac_echant": []})
                d["n"] += 1; d["masse_gt03_reseau"].append(float(p[j][fr > 0.3].sum())); d["frac_prof"].append(float(data.D["frac"][ii, 0]) if "frac" in data.D else float(fr[int(data.D["params"][ii, 0])]))
                d["masse_gt03_prof"].append(float(d["frac_prof"][-1] > 0.3)); d["frac_mode"].append(float(fr[int(p[j].argmax())])); d["frac_echant"].append(float(fr[int(torch.multinomial(torch.tensor(p[j]), 1, generator=g))]))
    summ = {}
    for name, d in res.items():
        q = lambda v: [round(float(x), 4) for x in np.percentile(v, [10, 50, 90])]
        summ[name] = {"n": d["n"], "masse_moyenne_fraction_gt_0.3_reseau": round(float(np.mean(d["masse_gt03_reseau"])), 4), "part_gt_0.3_professeur": round(float(np.mean(d["masse_gt03_prof"])), 4), "part_gt_0.3_echantillon_reseau": round(float(np.mean(np.array(d["frac_echant"]) > 0.3)), 4),
                      "part_gt_0.3_mode_reseau": round(float(np.mean(np.array(d["frac_mode"]) > 0.3)), 4), "quantiles_10_50_90": {"professeur": q(d["frac_prof"]), "reseau_mode": q(d["frac_mode"]), "reseau_echantillon": q(d["frac_echant"])}}
        print(name, summ[name], flush=True)
    if a.out: pathlib.Path(a.out).write_text(json.dumps({"ckpt": a.ckpt, "data": a.data, "episodes_validation": int(data.eps_va), "resume": summ}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
