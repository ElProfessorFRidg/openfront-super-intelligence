"""Test POST HOC (non pre-enregistre) de l'alignement du flux aleatoire de decodage entre parties (audit des EMBARGO_ALL_ON, docs/DIAGNOSTIC_RECUPERATION.md).
Code (FAIT) : eval_big cree l'agent par make_agent(agent) avec seed=0 -> torch.manual_seed(0) a chaque partie (RNG global, isolate_rng=False) ; model.act echantillonne
TOUJOURS M_SUB=3 sous-actions x (type [NT], pointeur [NB], parametre [len(FRACS)]), meme apres STOP ; Categorical.sample = argmax(p / E), E ~ Exp(1) par categorie
(verifie 200/200 sur torch 2.15 CPU). Si rien d'autre ne consomme le RNG, le vecteur E de la decision s est donc le MEME dans toutes les parties.
Test : on regenere les E de la 1re sous-action pour chaque decision (graine 0, avec un decalage de d decisions) et on predit le type emis = argmax(p_top8 / E) ;
on compte les accords avec le type reellement emis (1er ordre, STOP si aucun) dans les traces. Temoins : graines 1 et 2.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/diag_recup_rng.py --ids 1,8,15,21,58"""
import sys, json, pathlib, argparse
import torch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import space as S
OUT = pathlib.Path(__file__).resolve().parents[2] / "reports/diag_recuperation"


def stream(seed, n_dec):
    torch.manual_seed(seed); E = []
    for _ in range(n_dec):
        row = None
        for k in range(S.M_SUB):
            e = torch.empty(1, S.NT).exponential_(1)[0]
            torch.empty(1, S.NB).exponential_(1); torch.empty(1, len(S.FRACS)).exponential_(1)
            if k == 0: row = e
        E.append(row)
    return E


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ids", default="1,8,15,21,58"); ap.add_argument("--shifts", default="-2,-1,0,1,2"); a = ap.parse_args()
    data = {}
    for i in a.ids.split(","):
        d = json.loads((OUT / f"trace_{i}.json").read_text()); rows = []
        for r in d["trace"]:
            if not r["dist_agent"]: continue
            p = torch.zeros(S.NT)
            for t, q in r["dist_agent"][0]["types_top"]: p[S.T[t]] = q
            rows.append((r["s"], p, r["ordres"][0]["type"] if r["ordres"] else "STOP"))
        data[i] = rows
    nmax = max(s for rows in data.values() for s, _, _ in rows) + 5; res = {}
    for seed in (0, 1, 2):
        E = stream(seed, nmax + 5)
        for sh in [int(x) for x in a.shifts.split(",")]:
            for i, rows in data.items():
                ok = n = 0; hit345 = None
                for s, p, t in rows:
                    j = s + sh
                    if j < 0 or j >= len(E): continue
                    pred = S.TYPES[int(torch.argmax(p / E[j]))]; n += 1; ok += pred == t
                    if s == 345: hit345 = [pred, t]
                res[f"graine{seed}_decalage{sh}_id{i}"] = {"accords": ok, "n": n, "s345": hit345}
    (OUT / "rng_alignement.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for k, v in res.items(): print(k, v)


if __name__ == "__main__":
    main()
