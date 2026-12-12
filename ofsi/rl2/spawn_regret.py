"""Regret d'apparition HORS MOTEUR (STR-045/051, lecture seule) : pour un checkpoint et un jeu d'etats d'apparition (teacher forcing sur l'etat, aucun moteur lance),
rapporte par etat SPAWN au descripteur 'share' : part de masse choisie (argmax), masse maximale disponible, regret de masse (max - choisie ; esperance sous echantillonnage),
probabilite cumulee sur la masse maximale et sur le groupe equivalent de l'etiquette du professeur, et la CALIBRATION (histogramme de la probabilite sur la masse max).
Separe entrainement / validation (split par episode identique a pretrain.py SEULEMENT si --data et --seed sont ceux de l'entrainement). Les etats au descripteur legacy (masses ~0) sont comptes puis exclus.
Limite : la « bonne option » = masse maximale (critere du professeur v5) ; ne mesure PAS la qualite locale de la tuile dans la masse (STR-051 : a evaluer a continuation fixe dans le moteur).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/spawn_regret.py --data "data/spawn_v5/*.npz" --ckpt runs/bc_v5_spawn/ckpt_latest.pt --out rapport.json"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import space as S

BINS = np.linspace(0.0, 1.0, 11)


def spawn_metrics(scores, legal, mass, label, tol=0.0, min_mass=1e-4):
    """scores/legal/mass [n, 64] (domaine spawn), label [n] (indice dans le domaine). Retourne un dict de tableaux par etat (etats legacy/sans candidat marques invalides)."""
    scores = np.asarray(scores, np.float64); legal = np.asarray(legal, bool); mass = np.asarray(mass, np.float64); label = np.asarray(label, np.int64)
    z = np.where(legal, scores, -np.inf); mx = z.max(1, keepdims=True); mx = np.where(np.isfinite(mx), mx, 0.0); p = np.where(legal, np.exp(z - mx), 0.0); p /= np.maximum(p.sum(1, keepdims=True), 1e-300)
    mmax = np.where(legal, mass, -1.0).max(1); valid = legal.any(1) & (mmax >= min_mass)
    ch = np.argmax(np.where(legal, scores, -np.inf), 1); r = np.arange(len(label)); mch = mass[r, ch]; mlab = mass[r, np.clip(label, 0, mass.shape[1] - 1)]
    on_max = legal & (mass >= mmax[:, None] - tol); grp = legal & (np.abs(mass - mlab[:, None]) <= tol)
    return {"valid": valid, "masse_choisie": mch, "masse_max": mmax, "masse_etiquette": mlab, "regret_argmax": mmax - mch, "regret_esperance": mmax - (p * mass).sum(1),
            "p_masse_max": (p * on_max).sum(1), "p_groupe_etiquette": (p * grp).sum(1), "argmax_sur_masse_max": on_max[r, ch], "n_candidats": legal.sum(1), "n_masse_max": on_max.sum(1)}


def summarize(m, sel):
    v = sel & m["valid"]; n = int(v.sum())
    if n == 0: return {"n": 0}
    pm = m["p_masse_max"][v]; am = m["argmax_sur_masse_max"][v]; h, _ = np.histogram(pm, BINS); cls = np.clip(np.digitize(pm, BINS[1:-1]), 0, len(BINS) - 2)      # memes classes que np.histogram (derniere fermee a droite)
    acc = [float(am[cls == j].mean()) if (cls == j).any() else None for j in range(len(BINS) - 1)]
    f = lambda k: float(np.mean(m[k][v]))
    return {"n": n, "masse_choisie_moy": f("masse_choisie"), "masse_max_moy": f("masse_max"), "masse_etiquette_moy": f("masse_etiquette"), "regret_argmax_moy": f("regret_argmax"), "regret_esperance_moy": f("regret_esperance"),
            "frac_argmax_sur_masse_max": f("argmax_sur_masse_max"), "p_masse_max_moy": f("p_masse_max"), "p_groupe_etiquette_moy": f("p_groupe_etiquette"), "candidats_moy": f("n_candidats"), "candidats_masse_max_moy": f("n_masse_max"),
            "calibration": {"bornes": [round(float(b), 2) for b in BINS], "effectif_p_masse_max": h.tolist(), "frac_argmax_sur_masse_max_par_classe": acc}}


def run(data, ckpt, seed=0, val_frac=0.15, bs=256, tol=0.0):
    from ofsi.rl2 import ckpt as CK
    from ofsi.rl2.pretrain import Data
    d = Data(data, seed=seed, val_frac=val_frac); pl = CK.load(ckpt, "cpu"); model = CK.build_model(pl, "cpu").eval()
    idx = np.flatnonzero(d.D["types"][:, 0] == S.T["SPAWN"]); o0, sz = S.OFF["spawn"]; parts = []
    with torch.no_grad():
        for i in range(0, len(idx), bs):
            b = idx[i:i + bs]; o, act, _ = d.batch(b, "cpu"); sc = model.act(o, actions=act)["ptr_scores"][:, 0, o0:o0 + sz].float().numpy()
            parts.append((sc, o["ptr_mask"][:, S.T["SPAWN"], o0:o0 + sz].numpy(), o["bank"][:, o0:o0 + sz, 2].numpy(), d.D["ptrs"][b, 0] - o0))
    if not parts: return {"n_spawn": 0, "data": data, "ckpt": ckpt}
    m = spawn_metrics(*(np.concatenate([p[k] for p in parts]) for k in range(4)), tol=tol); isval = np.isin(idx, d.va)
    return {"data": data, "ckpt": ckpt, "spawnfeat_processus": S.SPAWNFEAT, "spawnfeat_ckpt": (pl.get("arch") or {}).get("spawnfeat"), "n_spawn": int(len(idx)), "n_exclus_legacy_ou_sans_candidat": int((~m["valid"]).sum()),
            "tous": summarize(m, np.ones(len(idx), bool)), "entrainement": summarize(m, ~isval), "validation": summarize(m, isval),
            "portee": "teacher forcing sur l'etat, argmax du pointeur et probabilites du pointeur ; aucun moteur ; 'bonne option' = masse maximale (pas la qualite locale de la tuile) ; split train/val = celui de pretrain.py seulement si --data/--seed identiques"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--ckpt", required=True); ap.add_argument("--out"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--val-frac", type=float, default=0.15); ap.add_argument("--tol", type=float, default=0.0); a = ap.parse_args()
    if S.SPAWNFEAT != "share": raise SystemExit(f"OFSI_SPAWNFEAT={S.SPAWNFEAT!r} : les parts de masse sont invisibles en legacy ; relancer avec OFSI_SPAWNFEAT=share")
    res = run(a.data, a.ckpt, a.seed, a.val_frac, tol=a.tol); print(json.dumps(res, indent=1))
    if a.out: json.dump(res, open(a.out, "w"), indent=1)
