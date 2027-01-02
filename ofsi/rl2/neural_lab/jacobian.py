"""OFSI « Action Jacobian Lens » (STR-072 A) — reimplementation propre (aucun code externe copie ; methode inspiree de la J-lens d'Anthropic, adaptee aux sorties du jeu).

Pour une couche l (site L{l} = sortie de la couche l ; l = -1 : entree du Transformer) et un role de jeton r (self, ou « grid_shift » = meme vecteur ajoute aux 64 jetons de grille),
on estime J_l,r(s) = dz/dh_l,r au point s par autograd (gradient en mode eval, PAS inference_mode ; parametres figes ; float32, reference float64 pour les tests),
puis la moyenne J̄_l,r sur un corpus d'etats. Sorties z (definies AVANT masquage, donc sans logits sentinelles) :
  z_t = logit(type t) - logit(STOP) au premier sous-pas, pour chaque type t != STOP (ligne comptee dans la moyenne SEULEMENT si t et STOP sont legaux dans l'etat) ;
  z_value = valeur predite.
Le Transformer n'atteint le decodeur que par ctx = jeton self final : tout transport passe par ce jeton.
Les gradients donnent une sensibilite LOCALE ; ils ne prouvent ni raisonnement multi-tick ni semantique."""
import numpy as np
import torch
from ofsi.rl2 import space as S
from ofsi.rl2.neural_lab import hooks as H

OUT_NAMES = [f"lo_{n}" for n in S.TYPES if n != "STOP"] + ["value"]
NO = len(OUT_NAMES)
_TIDX = [S.T[n] for n in S.TYPES if n != "STOP"]


def legal_rows(o):
    """[B,NO] booleens : ligne de sortie definie (type t legal ET STOP legal ; valeur toujours)."""
    tm = o["type_mask"]; st = tm[:, S.T["STOP"]:S.T["STOP"] + 1]
    return torch.cat([tm[:, _TIDX] & st, torch.ones(tm.shape[0], 1, dtype=torch.bool, device=tm.device)], 1)


def z_from_ctx(m, ctx):
    q = m.q_in(ctx); tl = m.type_head(q)
    return torch.cat([tl[:, _TIDX] - tl[:, S.T["STOP"]:S.T["STOP"] + 1], m.value(ctx)], 1)


def residual_at(m, o, layer):
    """Flux residuel (tous jetons, sans retrait PACKENC) au site L{layer} (layer=-1 : entree du Transformer), et masque de validite."""
    site = "emb" if layer < 0 else f"L{layer}"
    with torch.enable_grad(), H.Recorder(m, capture=(site,), to_cpu=False) as rec: m.encode(o)
    return rec.acts[site][0].detach(), H.valid_mask(m, o)


def tail(m, h, valid, layer):
    """Couches layer+1.. puis out_norm puis sorties z. Reproduit model.encode (verifie par finite_difference_check : z(h) == sorties directes)."""
    kpm = torch.nn.functional._canonical_mask(mask=~valid, mask_name="src_key_padding_mask", other_type=None, other_name="mask", target_type=h.dtype)    # comme TransformerEncoder.forward
    for j in range(layer + 1, len(m.enc.layers)): h = m.enc.layers[j](h, src_mask=None, is_causal=False, src_key_padding_mask=kpm)
    h = m.out_norm(h); return z_from_ctx(m, h[:, 0])


def _grid_slice(m):
    roles = H.full_layout(m); i0 = roles.index(("g", 0)); return slice(i0, i0 + 64)


def jac_state(m, o1, layer, role="self"):
    """Jacobien [NO, d] pour UN etat (batch de 1) ; role 'self' ou 'grid_shift'."""
    h, valid = residual_at(m, o1, layer); gs = _grid_slice(m)
    def f(v):
        hh = h.clone()
        if role == "self": hh[:, 0] = v
        else: hh[:, gs] = h[:, gs] + v
        return tail(m, hh, valid, layer)[0]
    v0 = h[0, 0].clone() if role == "self" else torch.zeros(h.shape[-1], dtype=h.dtype)
    with torch.enable_grad(): J = torch.autograd.functional.jacobian(f, v0, vectorize=True)
    return J, h


def collect(m, o, layers=(-1, 0, 1, 2, 3), roles=("self", "grid_shift")):
    """Pour chaque etat du batch : jacobiens par (couche, role), activation du jeton self par couche, sorties z finales, lignes legales.
    Retourne dict numpy : J[(l,r)] [N,NO,d], hself[l] [N,d], z [N,NO], legal [N,NO]."""
    N = o["self"].shape[0]; out = {"J": {(l, r): [] for l in layers for r in roles}, "hself": {l: [] for l in layers}, "z": [], "legal": legal_rows(o).numpy()}
    for i in range(N):
        o1 = {k: v[i:i + 1] for k, v in o.items()}
        for l in layers:
            for r in roles:
                J, h = jac_state(m, o1, l, r); out["J"][(l, r)].append(J.numpy())
            out["hself"][l].append(h[0, 0].numpy())
        with torch.no_grad(): ctx, _, _ = m.encode(o1); out["z"].append(z_from_ctx(m, ctx)[0].numpy())
    out["J"] = {k: np.stack(v) for k, v in out["J"].items()}; out["hself"] = {k: np.stack(v) for k, v in out["hself"].items()}; out["z"] = np.stack(out["z"])
    return out


def mean_jac(J, legal):
    """Moyenne par ligne de sortie sur les etats ou la ligne est definie. J [N,NO,d], legal [N,NO] -> (J̄ [NO,d], n [NO])."""
    w = legal.astype(np.float64)[:, :, None]; n = w.sum(0)[:, 0]
    return (J * w).sum(0) / np.maximum(1, n)[:, None], n


def finite_difference_check(m, o, layers=(0, 2), n_dirs=3, seed=0, eps=1e-4):
    """Compare J·v (autograd) a (z(h+eps v) - z(h-eps v)) / 2eps, en float64 (copie du modele). Retourne l'erreur relative max et l'ecart tail-vs-forward."""
    import copy
    m64 = copy.deepcopy(m).double(); o64 = {k: (v.double() if v.is_floating_point() else v) for k, v in o.items()}
    g = torch.Generator().manual_seed(seed); errs = []; fwd = []
    for i in range(o["self"].shape[0]):
        o1 = {k: v[i:i + 1] for k, v in o64.items()}
        with torch.no_grad(): ctx, _, _ = m64.encode(o1); zref = z_from_ctx(m64, ctx)[0]
        for l in layers:
            J, h = jac_state(m64, o1, l, "self"); valid = H.valid_mask(m64, o1)
            with torch.no_grad(): fwd.append(float((tail(m64, h, valid, l)[0] - zref).abs().max()))
            for _ in range(n_dirs):
                v = torch.randn(h.shape[-1], generator=g, dtype=torch.float64); v = v / v.norm()
                with torch.no_grad():
                    hp = h.clone(); hp[:, 0] += eps * v; hm = h.clone(); hm[:, 0] -= eps * v
                    fd = (tail(m64, hp, valid, l)[0] - tail(m64, hm, valid, l)[0]) / (2 * eps)
                an = J @ v; errs.append(float((fd - an).norm() / max(1e-12, float(an.norm()))))
    return {"max_rel_err": max(errs), "median_rel_err": float(np.median(errs)), "n": len(errs), "tail_vs_forward_max_abs": max(fwd), "eps": eps, "precision": "float64"}


def cos_rows(A, B):
    na = np.linalg.norm(A, axis=1); nb = np.linalg.norm(B, axis=1)
    c = (A * B).sum(1) / np.maximum(1e-12, na * nb); c[(na < 1e-10) | (nb < 1e-10)] = np.nan       # jacobien nul (structurel, ex. grille apres la derniere couche) : non defini
    return c


def split_half(J, legal, seed=0, n_rep=20):
    """Stabilite split-half de J̄ : cosinus par ligne entre moitie 1 et moitie 2 (n_rep tirages) ; controle = cosinus entre lignes de sorties DIFFERENTES."""
    rng = np.random.default_rng(seed); N = J.shape[0]; cs = []; cross = []
    for _ in range(n_rep):
        p = rng.permutation(N); a, b = p[:N // 2], p[N // 2:]
        Ja, na = mean_jac(J[a], legal[a]); Jb, nb = mean_jac(J[b], legal[b])
        c = cos_rows(Ja, Jb); c[(na < 5) | (nb < 5)] = np.nan; cs.append(c)
        perm = rng.permutation(NO); cc = cos_rows(Ja, Jb[perm]); cc[(na < 5) | (nb[perm] < 5) | (perm == np.arange(NO))] = np.nan; cross.append(cc)
    return np.nanmean(np.stack(cs), 0), float(np.nanmean(np.stack(cross)))


def pearson(x, y):
    x = x - x.mean(); y = y - y.mean(); d = np.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / d) if d > 0 else float("nan")


def boot_ci(f, groups, B=500, seed=0):
    """IC bootstrap 95 % par GROUPES (episodes/instances) d'une statistique f(indices)."""
    rng = np.random.default_rng(seed); ug = np.unique(groups); by = {g: np.flatnonzero(groups == g) for g in ug}; vals = []
    for _ in range(B):
        idx = np.concatenate([by[g] for g in rng.choice(ug, len(ug), replace=True)]); v = f(idx)
        if np.isfinite(v): vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if len(vals) > 20 else (None, None)
