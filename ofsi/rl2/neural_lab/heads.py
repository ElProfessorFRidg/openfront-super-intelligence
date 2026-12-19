"""Decodeur du PREMIER sous-pas (k=0) recalcule depuis (ctx, banque) : memes operations que PolicyV2.act a k=0 (prev=0, aucun type deja utilise).
Sert aux mesures « teacher-forced » : log-probas de types sur le support legal, valeur, fraction conditionnelle a un type (et a un pointeur), distribution des pointeurs.
L'identite avec PolicyV2.act (type_probs0, param_logits[:,0], ptr_scores[:,0], value) est verifiee par test_neural_lab.py."""
import torch
from ofsi.rl2 import space as S

NEG = -1e9
FRAC_TYPES = ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT")


def first_step(m, o, ctx, bank, ptr_for=None):
    """Retourne un dict de tenseurs [B,...] :
      lp_type [B,NT] log-probas masquees (support legal) ; logit_type [B,NT] logits NON masques ; value [B]
      frac_<T> : (log-probas des fractions [B,NF], esperance de fraction [B]) pour T dans FRAC_TYPES, pointeur = ptr_for[T] ([B] indices banque) ou argmax du pointeur
      ptr_lp_<T> : log-probas du pointeur [B,NB] (masque legal), ptr_any_<T> [B]"""
    B = ctx.shape[0]; dev = ctx.device; ar = torch.arange(B, device=dev)
    q = m.q_in(ctx)
    tl = m.type_head(q).float(); mask = o["type_mask"]
    out = {"logit_type": tl, "lp_type": torch.log_softmax(tl.masked_fill(~mask, NEG), -1), "value": m.value(ctx).squeeze(-1).float()}
    bank_k = m.ptr_k(bank); fr = torch.as_tensor(S.FRACS, device=dev, dtype=torch.float32)
    for name in FRAC_TYPES:
        t = S.T[name]; temb = m.type_emb.weight[t].unsqueeze(0).expand(B, -1)
        if t in S.NO_PTR: p = torch.zeros(B, dtype=torch.long, device=dev); pm_any = torch.ones(B, dtype=torch.bool, device=dev)
        else:
            sc = ((m.ptr_q(q + temb).unsqueeze(1)) * bank_k).sum(-1).float() / (m.d ** 0.5)
            pm = o["ptr_mask"][:, t]; pm_any = pm.any(-1); sc = sc.masked_fill(~pm, NEG)
            sc = torch.where(pm_any.unsqueeze(-1), sc, torch.zeros_like(sc)); lpp = torch.log_softmax(sc, -1)
            out[f"ptr_lp_{name}"] = lpp; out[f"ptr_any_{name}"] = pm_any
            p = ptr_for[name] if (ptr_for and name in ptr_for) else lpp.argmax(-1)
        sel = bank[ar, p]
        pl = torch.log_softmax(m.param_head(torch.cat([q + temb, sel], -1)).float(), -1)
        out[f"frac_{name}"] = (pl, (pl.exp() * fr).sum(-1)); out[f"legal_{name}"] = mask[:, t] & pm_any
    return out


def run(m, o, ptr_for=None):
    """Encode puis decode k=0 (a appeler sous no_grad / inference_mode, ou avec gradient pour la lentille jacobienne)."""
    ctx, bank, h = m.encode(o)
    r = first_step(m, o, ctx, bank, ptr_for); r["ctx"] = ctx; r["bank"] = bank
    return r


def kl_types(lp_a, lp_b, common=None):
    """KL(a||b) des types sur le support ; `common` [B,NT] restreint et RENORMALISE au support legal commun (masques differents = facteur confondant)."""
    if common is not None:
        lp_a = torch.log_softmax(lp_a.masked_fill(~common, NEG), -1); lp_b = torch.log_softmax(lp_b.masked_fill(~common, NEG), -1)
    p = lp_a.exp(); return (p * (lp_a - lp_b)).masked_fill(p <= 0, 0).sum(-1)
