"""Metrique de validation COMMUNE (MISSION §47, correction de l'audit du 2026-11-30).
Probleme corrige : la perte `val_bc` de pretrain.py est une moyenne PAR LOT de rapports ponderes ; avec loser-weight=0 les lots sans decision gagnante valent 0 : la valeur (0,06) n'est PAS comparable a 0,64.
De plus chaque pretrain tire SA validation (graine/ensemble differents) : v3b et v3c n'avaient pas le meme jeu de validation, et la validation de l'un recoupait l'entrainement de l'autre.
Ici : un jeu FIXE (jamais utilise pour entrainer ni selectionner aucun modele), NLL non ponderee par decision = somme / N, bootstrap par EPISODE, ventilation (toutes / decisions hors no-op / par tiers de partie).
Usage : OFSI_OBS=v3 python ofsi/rl2/val_common.py --data "data/val_common_v3/shard_*.npz" --ckpt runs/bc_real_v3b/ckpt_latest.pt runs/bc_real_v3c/ckpt_latest.pt --out benchmarks/val_common.json"""
import sys, os, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import ckpt as CK
from ofsi.rl2.pretrain import Data
from ofsi.rl2.model import PolicyV2


def nll_per_decision(model, data, dev="cpu", bs=256):
    out = np.zeros(data.n, np.float32); idx_all = np.arange(data.n); model.eval()
    with torch.no_grad():
        for i in range(0, data.n, bs):
            idx = idx_all[i:i + bs]; o, act, _ = data.batch(idx, dev); out[idx] = (-model.act(o, actions=act)["logp"].float()).cpu().numpy()
    return out


def summarize(nll, data, rng, B=1000):
    ep = data.D["ep"]; st = data.D["step"].astype(float); typ0 = data.D["types"][:, 0]; eps = np.unique(ep); inv = np.searchsorted(eps, ep)
    def stat(mask):
        s = np.bincount(inv[mask], weights=nll[mask], minlength=len(eps)); n = np.bincount(inv[mask], minlength=len(eps)).astype(float)
        full = s.sum() / max(1.0, n.sum()); bs = []
        for _ in range(B):
            k = rng.integers(0, len(eps), len(eps)); bs.append(s[k].sum() / max(1.0, n[k].sum()))
        return {"nll": float(full), "ic95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "n_decisions": int(n.sum())}
    q = np.percentile(st, [33.3, 66.7])
    return {"toutes": stat(np.ones(len(ep), bool)), "hors_type0": stat(typ0 != 0), "debut": stat(st <= q[0]), "milieu": stat((st > q[0]) & (st <= q[1])), "fin": stat(st > q[1]), "episodes": int(len(eps))}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", nargs="+", required=True); ap.add_argument("--out", default=""); ap.add_argument("--device", default="cpu")
    a = ap.parse_args(); data = Data(a.data, val_frac=0.0001); rng = np.random.default_rng(0); res = {"data": a.data, "n_decisions": int(data.n), "modeles": {}}
    for c in a.ckpt:
        pl = CK.load(c, "cpu"); arch = pl.get("arch") or CK.arch_from_state(pl["model"]); m = PolicyV2(**arch).to(a.device); m.load_state_dict(pl["model"])
        res["modeles"][c] = summarize(nll_per_decision(m, data, a.device), data, rng); r = res["modeles"][c]["toutes"]; print(f"{c}: NLL {r['nll']:.4f} IC95 {r['ic95'][0]:.4f}-{r['ic95'][1]:.4f} (n={r['n_decisions']})", flush=True)
    if a.out: pathlib.Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
