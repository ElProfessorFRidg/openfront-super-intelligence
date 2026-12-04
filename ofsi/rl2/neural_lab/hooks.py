"""Hooks OPT-IN sur PolicyV2 : enregistrement et edition d'activations, SANS modifier model.py.

Sites (noms stables) :
  emb            entree du Transformer (jetons apres embeddings + kind + slot), [B,T,d]
  L{i}           sortie de la couche i du Transformer (flux residuel), [B,T,d]
  L{i}.attn      contribution attention de la couche i (si decompose=True) ; L{i}.mlp : contribution MLP ; L{i}.in : entree
  final          sortie de out_norm (tous jetons) ; ctx = final[:, 0] (jeton « self ») : SEUL canal par lequel le Transformer atteint le decodeur
  value          sortie de la tete de valeur ; q (q_in), type_logits (logits de type NON masques, un appel par sous-pas), param_logits, bank_k
Le decodeur lit ctx et la banque de candidats ; la banque (bank_emb) NE PASSE PAS par le Transformer (fait verifiable dans model.py::encode).

Disposition des jetons : PACKENC retire en inference sans gradient les jetons masques dans TOUTES les lignes du batch ; `layout()` reproduit exactement cette regle et
renvoie le role (kind, slot) de chaque jeton conserve (« self » est toujours l'indice 0 ; en v2/v3 les 64 jetons de grille sont toujours les 64 derniers).
Les slots de joueurs peuvent changer d'identite entre etats : pour aligner des joueurs, utiliser leur id moteur (enregistre par le Forge), jamais l'indice brut.

Identite : un Recorder sans edition ne consomme aucun RNG et ne change aucune sortie (verifie bit a bit par test_neural_lab.py, inference_mode et no_grad).
Attention (MESURE par test_neural_lab.py) : le chemin fusionne de nn.TransformerEncoderLayer (fast path) contourne les hooks des sous-modules (self_attn, linear1...)
ET se desactive des qu'un hook est pose sur la couche (ecarts ~1e-7 : identite bit a bit perdue). Le Recorder ne pose donc aucun hook sur les couches : il remplace
temporairement la boucle de TransformerEncoder.forward par une boucle equivalente ; la decomposition attention/MLP est RECALCULEE (decompose=True) avec erreur de
reconstruction rapportee (chemin non fusionne vs fusionne).
"""
import torch
from ofsi.rl2 import space as S
from ofsi.rl2 import model as Mo


def full_layout(m):
    """Roles de TOUS les jetons dans l'ordre de model.encode (avant retrait PACKENC)."""
    roles = [("self", 0)] + [("pl", i) for i in range(S.N_PLAYERS)] + [("un", i) for i in range(S.N_UNITS)] + [("at", i) for i in range(S.N_ATT)] + [("g", i) for i in range(64)]
    if getattr(m, "v4", False):
        gate = m.v4_open()
        if gate["reg"]: roles += [("reg", i) for i in range(64)]
        if gate["loc"]: roles += [("loc", i) for i in range(16)]
        if gate["naval"]: roles += [("nav", i) for i in range(S.N_NAV)]
    return roles


def valid_mask(m, o):
    B = o["self"].shape[0]; dev = o["self"].device; one = lambda n: torch.ones(B, n, dtype=torch.bool, device=dev)
    vs = [one(1), o["pmask"], o["umask"], o["amask"], one(64)]
    if getattr(m, "v4", False):
        gate = m.v4_open()
        if gate["reg"]: vs.append(one(64))
        if gate["loc"]: vs.append(one(16))
        if gate["naval"]: vs.append(o["nmask"])
    return torch.cat(vs, 1)


def layout(m, o, grad=None):
    """Liste des roles des jetons REELLEMENT presents dans le Transformer pour ce batch (regle PACKENC de model.encode reproduite)."""
    roles = full_layout(m); valid = valid_mask(m, o)
    grad = torch.is_grad_enabled() if grad is None else grad
    if Mo.PACKENC and (Mo.PACKENC_TRAIN or not grad):
        keep = valid.any(0).tolist()
        if not all(keep): roles = [r for r, k in zip(roles, keep) if k]
    return roles


def role_index(roles, role):
    try: return roles.index(tuple(role))
    except ValueError: return None


class Recorder:
    """Contexte : with Recorder(model, capture={...}, edits={site: fn}) as rec: model.act(o) ; rec.acts[site] = liste de tenseurs (un par appel du site).
    edits[site](tensor, rec) -> tensor : edition explicite (experience) ; rec.roles donne la disposition des jetons du dernier encodage."""
    SITES_DEFAULT = ("emb", "L0", "L1", "L2", "L3", "final", "value", "type_logits")

    def __init__(self, m, capture=SITES_DEFAULT, edits=None, decompose=False, to_cpu=True, obs=None):
        self.m = m; self.capture = set(capture or ()); self.edits = dict(edits or {}); self.decompose = decompose; self.to_cpu = to_cpu
        self.acts = {}; self.handles = []; self.roles = layout(m, obs) if obs is not None else None; self.recon_err = []; self._lin = {}
        self.n_layers = len(m.enc.layers)

    def _store(self, site, t):
        if site in self.capture:
            x = t.detach().clone()
            if self.to_cpu: x = x.float().cpu()
            self.acts.setdefault(site, []).append(x)

    def _edit(self, site, t):
        f = self.edits.get(site)
        return f(t, self) if f is not None else t

    def __enter__(self):
        m = self.m; enc = m.enc
        # IMPORTANT (constate par test_neural_lab.py) : un hook pose sur une TransformerEncoderLayer DESACTIVE son chemin fusionne (fast path) en inference,
        # ce qui change les sorties au niveau de l'arrondi (identite bit a bit perdue). On ne pose donc AUCUN hook sur les couches : la boucle de
        # TransformerEncoder.forward est remplacee le temps du contexte par une boucle equivalente (memes appels, memes arguments) qui lit/edite entre les couches.
        def enc_forward(src, mask=None, src_key_padding_mask=None, is_causal=None):
            assert mask is None and enc.norm is None, "boucle d'instrumentation : seul le cas de PolicyV2 (sans masque d'attention, sans norme finale) est supporte"
            kpm = torch.nn.functional._canonical_mask(mask=src_key_padding_mask, mask_name="src_key_padding_mask", other_type=None, other_name="mask", target_type=src.dtype)
            x = self._edit("emb", src); self._store("emb", x)
            for i, mod in enumerate(enc.layers):
                out = mod(x, src_mask=None, is_causal=False, src_key_padding_mask=kpm)
                if self.decompose:
                    a = mod._sa_block(mod.norm1(x), None, kpm, is_causal=False); x1 = x + a; f = mod._ff_block(mod.norm2(x1))
                    self.recon_err.append(float((x1 + f - out).abs().max())); self._store(f"L{i}.in", x); self._store(f"L{i}.attn", a); self._store(f"L{i}.mlp", f)
                x = self._edit(f"L{i}", out); self._store(f"L{i}", x)
            return x
        enc.forward = enc_forward; self._patched_enc = enc
        def simple(site):
            def h(mod, args, out):
                o2 = self._edit(site, out); self._store(site, o2)
                return o2 if o2 is not out else None
            return h
        for site, mod in (("final", m.out_norm), ("value", m.value), ("q", m.q_in), ("type_logits", m.type_head), ("param_logits", m.param_head), ("bank_k", m.ptr_k)):
            if site in self.capture or site in self.edits: self.handles.append(mod.register_forward_hook(simple(site)))
        return self

    def __exit__(self, *exc):
        for h in self.handles: h.remove()
        self.handles = []
        if getattr(self, "_patched_enc", None) is not None: del self._patched_enc.forward; self._patched_enc = None
        return False

    def token(self, site, role, call=0):
        """Activation d'un jeton (role = ('self',0), ('g',5), ('pl',3)...) au site donne, [B,d] ; None si le jeton n'est pas present (slot vide retire par PACKENC)."""
        j = role_index(self.roles, role) if self.roles is not None else (0 if tuple(role) == ("self", 0) else None)
        return None if j is None else self.acts[site][call][:, j]


# ---------- editions types (fabriques de fonctions d'edition) ----------
def set_token(role, vec):
    """Remplace l'activation du jeton `role` par `vec` ([d] ou [B,d])."""
    def f(t, rec):
        j = role_index(rec.roles, role); assert j is not None, f"jeton {role} absent de la disposition"
        t = t.clone(); t[:, j] = vec.to(t.dtype).to(t.device); return t
    return f


def add_to_token(role, vec, alpha=1.0):
    """Steering : ajoute alpha * vec au jeton `role`."""
    def f(t, rec):
        j = role_index(rec.roles, role); assert j is not None
        t = t.clone(); t[:, j] = t[:, j] + alpha * vec.to(t.dtype).to(t.device); return t
    return f


def project_token(role, basis, mean):
    """Ablation moyenne dans un sous-espace : la composante de (h - mean) sur `basis` ([k,d], lignes orthonormees) est retiree (remplacee par celle de la moyenne)."""
    def f(t, rec):
        j = role_index(rec.roles, role); assert j is not None
        t = t.clone(); h = t[:, j]; Bm = basis.to(h.dtype).to(h.device); mu = mean.to(h.dtype).to(h.device)
        t[:, j] = h - ((h - mu) @ Bm.T) @ Bm; return t
    return f


def identity_edit():
    """Edition SHAM : repasse par le mecanisme d'edition (clone + reecriture) sans changer la valeur."""
    def f(t, rec):
        t2 = t.clone(); t2[:] = t; return t2
    return f
