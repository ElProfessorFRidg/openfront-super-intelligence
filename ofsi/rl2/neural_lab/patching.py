"""Interventions causales LOCALES sur PolicyV2 : patching A->B, ablation (moyenne / sous-espace), steering, avec controles sham, direction aleatoire de meme norme
et dose-reponse. Mesures sur le premier sous-pas (teacher-forced : meme etat, memes masques) ; un masque different entre A et B est un facteur confondant :
les KL sont calculees sur le support legal COMMUN et la difference de masques est rapportee."""
import numpy as np
import torch
from ofsi.rl2 import space as S
from ofsi.rl2.neural_lab import hooks as H, heads as HD

AGGR = ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT")


def measure(m, o, edits=None, ptr_for=None, capture=()):
    with torch.no_grad(), H.Recorder(m, capture=capture, edits=edits, obs=o) as rec: r = HD.run(m, o, ptr_for)
    r["_rec"] = rec; return r


def lo_group(lp, names=AGGR):
    """log P(au moins un type du groupe au 1er sous-pas) - log P(STOP)."""
    idx = [S.T[n] for n in names]; return torch.logsumexp(lp[:, idx], -1) - lp[:, S.T["STOP"]]


def summary(r):
    """Resume scalaire du 1er sous-pas (batch de 1)."""
    lp = r["lp_type"][0]; out = {"value": float(r["value"][0]), "lo_aggr_vs_stop": float(lo_group(r["lp_type"])[0]), "p_stop": float(lp[S.T["STOP"]].exp())}
    for n in AGGR + ("CANCEL_ATTACK", "BUILD_Defense Post", "BUILD_City"): out[f"p_{n}"] = float(lp[S.T[n]].exp())
    for n in HD.FRAC_TYPES: out[f"efrac_{n}"] = float(r[f"frac_{n}"][1][0]) if bool(r[f"legal_{n}"][0]) else None
    return out


def effect(rb, rn, common=None):
    """Effet d'une intervention : rb = reference, rn = intervention (batch de 1). KL des types (support commun), deltas des resumes."""
    sb, sn = summary(rb), summary(rn)
    d = {f"d_{k}": (sn[k] - sb[k]) if (sb[k] is not None and sn[k] is not None) else None for k in sb}
    d["kl_types"] = float(HD.kl_types(rb["lp_type"], rn["lp_type"], common)[0]); return d


def random_like(v, seed):
    g = torch.Generator().manual_seed(int(seed)); r = torch.randn(v.shape, generator=g, dtype=torch.float32); return r / r.norm() * v.float().norm()


def orth_basis(V):
    """Lignes orthonormees engendrant les lignes de V ([k,d])."""
    q, _ = torch.linalg.qr(V.T.float()); return q.T[:V.shape[0]]


def random_basis(k, d, seed):
    g = torch.Generator().manual_seed(int(seed)); return orth_basis(torch.randn(k, d, generator=g))
