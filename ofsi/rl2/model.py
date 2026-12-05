"""Reseau v2 : encodeur a jetons d'entites (joueurs, unites, attaques) + vue geographique convolutive -> transformer -> tete de valeur et decodeur
d'actions autoregressif (type -> pointeur vers un candidat legal -> parametre), jusqu'a M_SUB actions par decision. Masques exacts appliques partout."""
import torch
import torch.nn as nn
import torch.nn.functional as F
from ofsi.rl2 import space as S

NEG = -1e9
import os as _os, contextlib as _ctx
# --- Voie d'inference rapide (ingenierie de performance, resultats IDENTIQUES ; defaut = comportement historique) ---
# OFSI_FASTINF=1 : Categorical(validate_args=False) (la validation ne fait que lever des erreurs : memes logits, memes tirages RNG) + torch.inference_mode() au lieu de no_grad
#                  dans les chemins d'inference qui l'utilisent (infer_ctx). Identite bit a bit verifiee par ofsi/rl2/test_fastinf.py.
# OFSI_PACKENC=1 : en inference sans gradient, l'encodeur ne calcule plus les jetons de remplissage presents dans TOUTES les lignes du batch (masques par src_key_padding_mask :
#                  poids d'attention exactement nuls) ; mathematiquement identique, PAS bit a bit (ordre des sommes) : tolerance mesuree dans test_fastinf.py. NON active par defaut.
FASTINF = _os.environ.get("OFSI_FASTINF", "1") == "1"
PACKENC = _os.environ.get("OFSI_PACKENC", "1") in ("1", "2")
PACKENC_TRAIN = _os.environ.get("OFSI_PACKENC", "1") == "2"      # OFSI_PACKENC=2 : aussi avec gradients (apprentissage BC/PPO) ; gradients mathematiquement identiques (jetons retires : poids d'attention nuls, sortie non utilisee)


def _cat(logits):
    return torch.distributions.Categorical(logits=logits, validate_args=False) if FASTINF else torch.distributions.Categorical(logits=logits)


def infer_ctx():
    """Contexte d'inference : inference_mode (OFSI_FASTINF=1) ou no_grad (historique). Valeurs identiques ; inference_mode evite le suivi de version des tenseurs."""
    return torch.inference_mode() if FASTINF else torch.no_grad()


V4_VIEWS = ("g1x", "reg", "loc", "naval", "boatx")     # vues v4 « ouvrables » (buffer v4_gate, meme ordre) : canaux V1 supplementaires, V2, V3, jetons navals, colonnes `boat` enrichies


def v4_arch():
    """Champs `arch` propres au profil v4 (verifies au chargement, comme spawnfeat) : un checkpoint v3 n'est jamais charge comme v4 ni inversement."""
    return {"obs": "v4", "views": list(V4_VIEWS), "grid_ch": S.G1C, "nv": S.NV, "n_naval": S.N_NAV, "fn": S.FN, "boatx": [S.BOATX_OFF, S.BOATX]}


PARAMMASK = _os.environ.get("OFSI_PARAMMASK", "1") != "0"    # STR-082 : masque de parametres PAR TYPE (EMOJI : 5 indices valides sur 24). "0" = decodage legacy (rejeux)
MASKSTOP = _os.environ.get("OFSI_MASKSTOP", "1") != "0"      # defaut ON : OFSI_MASKSTOP=0 restitue l'ancien decodage (checkpoints/benchmarks existants)

class PolicyV2(nn.Module):
    def __init__(self, d=128, layers=4, heads=4, ff=512, n_players=None, agg=None, n_fracs=None, spawnfeat=None, obs=None, views=None, grid_ch=None, nv=None, n_naval=None, fn=None, boatx=None, escort=None):
        # --- escorte navale (OPT-IN, OFSI_ESCORT=1, profil v4 seulement) : type MOVE_WARSHIPS_N + domaine warship_dst AJOUTES (sorties type_head/type_emb/dom_emb plus longues) ---
        if escort is not None and not S.ESCORT: raise AssertionError(f"checkpoint AVEC escorte navale (MOVE_WARSHIPS_N) : lancer avec OFSI_OBS=v4 OFSI_ESCORT=1 (processus : OFSI_OBS={S.OBS_PROFILE}, OFSI_ESCORT={int(S.ESCORT)})")
        if S.ESCORT and escort is None and n_players is not None and obs == "v4":
            raise AssertionError("checkpoint v4 SANS escorte dans un processus OFSI_ESCORT=1 : architecture incompatible ; demarrer depuis ce checkpoint avec ofsi/rl2/obs_v4.py warm (type ajoute ferme, identite des logits)")
        if escort is not None: assert dict(escort) == S.esc_arch(), f"arch escorte du checkpoint {escort} != processus {S.esc_arch()} (contrat space.py ESC_* modifie depuis l'entrainement)"
        # --- profil v4 (OPT-IN) : refus explicites AVANT toute construction (arch absent = reseau neuf ; arch d'un checkpoint = n_players renseigne) ---
        if obs == "v4" and not S.V4: raise AssertionError(f"checkpoint au profil d'observation v4 : lancer avec OFSI_OBS=v4 (processus : OFSI_OBS={S.OBS_PROFILE})")
        if S.V4 and obs != "v4" and n_players is not None:
            raise AssertionError("checkpoint v2/v3 dans un processus OFSI_OBS=v4 : architecture incompatible ; demarrer depuis ce checkpoint avec ofsi/rl2/obs_v4.py warm (poids nouveaux a zero + vues masquees)")
        if obs == "v4":
            want = v4_arch()
            for k, v in (("views", views), ("grid_ch", grid_ch), ("nv", nv), ("n_naval", n_naval), ("fn", fn), ("boatx", boatx)):
                same = v is None or (list(v) == list(want[k]) if isinstance(v, (list, tuple)) else v == want[k])
                assert same, f"arch v4 du checkpoint : {k}={v!r} != processus {want[k]!r} (contrat space.py V4 modifie depuis l'entrainement)"
        assert n_fracs in (None, len(S.FRACS)), f"grille de fractions du checkpoint ({n_fracs} niveaux) != processus ({len(S.FRACS)} : OFSI_FRACS={S.FRAC_PROFILE}) : lancer avec OFSI_FRACS={'fine' if n_fracs == 24 else 'v1'}"
        assert n_players in (None, S.N_PLAYERS) and agg in (None, bool(S.AGG)), f"profil d'observation du checkpoint (n_players={n_players}, agg={agg}) != profil du processus (n_players={S.N_PLAYERS}, agg={S.AGG}) : lancer avec OFSI_OBS={'v3' if (n_players or 0) > 24 else 'v2'}"
        assert spawnfeat in (None, S.SPAWNFEAT), f"checkpoint entraine avec OFSI_SPAWNFEAT={spawnfeat!r} != processus ({S.SPAWNFEAT!r}) : relancer avec OFSI_SPAWNFEAT={spawnfeat} (STR-047)"     # absent = checkpoint anterieur : pas de verification possible
        super().__init__()
        self.d = d; self.arch = {"d": d, "layers": layers, "heads": heads, "ff": ff, "n_players": S.N_PLAYERS, "agg": bool(S.AGG), "n_fracs": len(S.FRACS), "spawnfeat": S.SPAWNFEAT}      # recopie dans chaque checkpoint (portabilite : un reseau plus gros doit se recharger partout)
        mlp = lambda i: nn.Sequential(nn.Linear(i, d), nn.GELU(), nn.Linear(d, d))
        self.e_self, self.e_pl, self.e_un, self.e_at = mlp(S.S_DIM), mlp(S.FP), mlp(S.FU), mlp(S.FA)
        self.kind = nn.Embedding(5, d)                                  # self / joueur / unite / attaque / grille
        self.slot_pl, self.slot_un, self.slot_at = nn.Embedding(S.N_PLAYERS, d), nn.Embedding(S.N_UNITS, d), nn.Embedding(S.N_ATT, d)
        self.conv = nn.Sequential(nn.Conv2d(4, 32, 3, padding=1), nn.GELU(), nn.Conv2d(32, 64, 3, stride=2, padding=1), nn.GELU(), nn.Conv2d(64, d, 3, stride=2, padding=1))   # 32 -> 8x8
        self.slot_g = nn.Embedding(64, d)
        layer = nn.TransformerEncoderLayer(d, heads, ff, batch_first=True, norm_first=True, dropout=0.0)
        self.enc = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.out_norm = nn.LayerNorm(d)
        self.value = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))
        # --- decodeur d'actions ---
        self.type_emb = nn.Embedding(S.NT, d)
        self.q_in = nn.Linear(d, d)
        self.type_head = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, S.NT))
        self.bank_emb = nn.ModuleList([nn.Sequential(nn.Linear(S.FC, d), nn.GELU(), nn.Linear(d, d)) for _ in S.DOM])
        self.register_buffer("dom_id", torch.as_tensor(S.DOM_ID))
        self.dom_emb = nn.Embedding(len(S.DOM), d)
        self.ptr_q, self.ptr_k = nn.Linear(d, d), nn.Linear(d, d)
        self.param_head = nn.Sequential(nn.Linear(2 * d, d), nn.GELU(), nn.Linear(d, len(S.FRACS)))
        self.register_buffer("uses_param", torch.as_tensor(S.USES_PARAM))
        self.register_buffer("param_valid", torch.as_tensor(S.param_valid_table()), persistent=False)     # [NT, len(FRACS)] domaine legal du parametre par type
        no_ptr = torch.zeros(S.NT, dtype=torch.bool); no_ptr[list(S.NO_PTR)] = True
        self.register_buffer("no_ptr", no_ptr)
        # --- PROFIL v4 (OPT-IN) : modules AJOUTES (aucun module v3 renomme ni redimensionne -> les poids v3 se copient tels quels, voir obs_v4.warm_start) ---
        self.v4 = bool(S.V4)
        if self.v4:
            self.arch.update(v4_arch())
            if S.ESCORT: self.arch["escort"] = S.esc_arch()
            self.conv_x = nn.Conv2d(S.NV, 32, 3, padding=1, bias=False)                           # canaux V1 supplementaires, ajoutes a la sortie de conv[0] (grille v3)
            self.conv_reg = nn.Sequential(nn.Conv2d(S.NV, 32, 3, padding=1), nn.GELU(), nn.Conv2d(32, 64, 3, stride=2, padding=1), nn.GELU(), nn.Conv2d(64, d, 3, stride=2, padding=1))   # V2 -> 8x8
            self.conv_loc = nn.Sequential(nn.Conv2d(S.NV, 32, 3, stride=2, padding=1), nn.GELU(), nn.Conv2d(32, 64, 3, stride=2, padding=1), nn.GELU(), nn.Conv2d(64, d, 3, stride=2, padding=1))   # V3 -> 4x4
            self.slot_reg, self.slot_loc, self.slot_nav = nn.Embedding(64, d), nn.Embedding(16, d), nn.Embedding(S.N_NAV, d)
            self.e_nav = mlp(S.FN); self.kind4 = nn.Embedding(3, d)                                 # types de jetons regional / local / naval (separes de `kind` pour garder sa forme v3)
            self.register_buffer("v4_gate", torch.ones(len(V4_VIEWS)))                             # 1 = vue donnee au reseau ; 0 = vue ABSENTE (calcul exactement v3), voir obs_v4.warm_start

    def v4_open(self):
        """Vues v4 ouvertes (dict nom -> bool), lu une fois par encodage."""
        return dict(zip(V4_VIEWS, (bool(x) for x in self.v4_gate.tolist())))

    def set_views(self, **kw):
        """Ouvre / ferme des vues v4 : m.set_views(reg=True, loc=True, naval=True)."""
        for k, v in kw.items(): self.v4_gate[V4_VIEWS.index(k)] = 1.0 if v else 0.0

    # ---------- encodage ----------
    def encode(self, o):
        B = o["self"].shape[0]; dev = o["self"].device
        tok_s = self.e_self(o["self"]).unsqueeze(1) + self.kind.weight[0]
        tok_p = self.e_pl(o["players"]) + self.kind.weight[1] + self.slot_pl.weight
        tok_u = self.e_un(o["units"]) + self.kind.weight[2] + self.slot_un.weight
        tok_a = self.e_at(o["atts"]) + self.kind.weight[3] + self.slot_at.weight
        if not self.v4:
            g = self.conv(o["grid"]).flatten(2).transpose(1, 2) + self.kind.weight[4] + self.slot_g.weight          # [B,64,d]
            x = torch.cat([tok_s, tok_p, tok_u, tok_a, g], 1)
            valid = torch.cat([torch.ones(B, 1, dtype=torch.bool, device=dev), o["pmask"], o["umask"], o["amask"], torch.ones(B, 64, dtype=torch.bool, device=dev)], 1)
        else:                                                                                                     # v4 : vue fermee = calcul v3 EXACT (memes operations, aucun jeton ajoute)
            gate = self.v4_open(); h0 = self.conv[0](o["grid"][:, :4])
            if gate["g1x"]: h0 = h0 + self.conv_x(o["grid"][:, 4:])
            g = self.conv[1:](h0).flatten(2).transpose(1, 2) + self.kind.weight[4] + self.slot_g.weight
            xs = [tok_s, tok_p, tok_u, tok_a, g]; one = lambda n: torch.ones(B, n, dtype=torch.bool, device=dev)
            vs = [one(1), o["pmask"], o["umask"], o["amask"], one(64)]
            if gate["reg"]: xs.append(self.conv_reg(o["grid_reg"]).flatten(2).transpose(1, 2) + self.kind4.weight[0] + self.slot_reg.weight); vs.append(one(64))
            if gate["loc"]: xs.append(self.conv_loc(o["grid_loc"]).flatten(2).transpose(1, 2) + self.kind4.weight[1] + self.slot_loc.weight); vs.append(one(16))
            if gate["naval"]: xs.append(self.e_nav(o["naval"]) + self.kind4.weight[2] + self.slot_nav.weight); vs.append(o["nmask"])
            x = torch.cat(xs, 1); valid = torch.cat(vs, 1)
            if not gate["boatx"]:                                                                                 # colonnes enrichies remises a zero (leur valeur en v3)
                a, sz = S.OFF["boat"]; bk = o["bank"].clone(); bk[:, a:a + sz, S.BOATX_OFF:S.BOATX_OFF + S.BOATX] = 0; o = {**o, "bank": bk}
        if PACKENC and (PACKENC_TRAIN or not torch.is_grad_enabled()):                                                          # voir en-tete : jetons masques dans TOUTES les lignes retires (jeton 0 = soi, toujours present)
            keep = valid.any(0)
            if not bool(keep.all()): x = x[:, keep]; valid = valid[:, keep]
        h = self.enc(x, src_key_padding_mask=~valid)
        h = self.out_norm(h)
        ctx = h[:, 0]
        bank = torch.stack([self.bank_emb[i](o["bank"][:, o_:o_ + sz]) for i, (n, sz) in enumerate(S.DOM) for o_ in [S.OFF[n][0]]], 0) if False else None
        parts = []
        for i, (n, sz) in enumerate(S.DOM):
            a = S.OFF[n][0]; parts.append(self.bank_emb[i](o["bank"][:, a:a + sz]))
        bank = torch.cat(parts, 1) + self.dom_emb(self.dom_id)                                                # [B,NB,d]
        return ctx, bank, h

    def value_of(self, o):
        ctx, _, _ = self.encode(o)
        return self.value(ctx).squeeze(-1).float()

    # ---------- decodage autoregressif ----------
    def act(self, o, actions=None, greedy=False, greedy_params=False):
        """o : dict de tenseurs (batch). actions=None -> echantillonne ; sinon teacher forcing sur (types, ptrs, params) [B,M].
        Retourne dict : types, ptrs, params [B,M], logp [B] (somme), entropy [B], value [B]."""
        ctx, bank, _ = self.encode(o)
        B, M = ctx.shape[0], S.M_SUB; dev = ctx.device
        used = torch.zeros(B, S.NT, dtype=torch.bool, device=dev); alive = torch.ones(B, dtype=torch.bool, device=dev)
        prev = torch.zeros(B, self.d, device=dev, dtype=ctx.dtype)
        bank_k = self.ptr_k(bank)                                                                             # [B,NB,d]
        types, ptrs, params, par_logits, ptr_scores = [], [], [], [], []; logp = torch.zeros(B, device=dev); ent = torch.zeros(B, device=dev)
        for k in range(M):
            q = self.q_in(ctx + prev)
            tl = self.type_head(q).float()
            m = o["type_mask"] & ~used
            m[:, S.T["STOP"]] = m[:, S.T["STOP"]] | (o["type_mask"][:, S.T["STOP"]])
            if MASKSTOP: m[:, S.T["STOP"]] = m[:, S.T["STOP"]] | ~m.any(-1)             # aucun type valide (ex. phase d'apparition apres SPAWN) -> STOP FORCE ; sinon tl entierement masque = tirage UNIFORME d'un type parasite (EMBARGO_ALL_ON a l'apparition, 90/90 : docs/DIAGNOSTIC_REVENUS.md)
            tl = tl.masked_fill(~m, NEG)
            if k == 0: tp0 = torch.softmax(tl, -1)                                  # distribution des TYPES au premier pas (diagnostic : confiance/hesitation ; gratuit)
            if actions is None:
                dist = _cat(tl); t = tl.argmax(-1) if greedy else dist.sample()
            else:
                t = actions["types"][:, k]; dist = _cat(tl)
            t = torch.where(alive, t, torch.full_like(t, S.T["STOP"]))
            lp = dist.log_prob(t); en = dist.entropy()
            temb = self.type_emb(t)
            # pointeur
            has_ptr = alive & ~self.no_ptr[t]
            qq = self.ptr_q(q + temb).unsqueeze(1)                                                            # [B,1,d]
            sc = (qq * bank_k).sum(-1).float() / (self.d ** 0.5)                                              # [B,NB]
            pm = o["ptr_mask"][torch.arange(B, device=dev), t]                                                # [B,NB]
            sc = sc.masked_fill(~pm, NEG); pm_any = pm.any(-1)
            sc = torch.where(pm_any.unsqueeze(-1), sc, torch.zeros_like(sc))                                  # evite NaN si aucun candidat
            pd = _cat(sc); ptr_scores.append(sc)
            if actions is None: p = sc.argmax(-1) if greedy else pd.sample()
            else: p = actions["ptrs"][:, k]
            p = torch.where(has_ptr, p, torch.zeros_like(p))        # sans pointeur : indice 0 FORCE avant tout usage (sinon echantillonnage != reevaluation)
            lpp = pd.log_prob(p); enp = pd.entropy()
            sel = bank[torch.arange(B, device=dev), p]
            par_l = self.param_head(torch.cat([q + temb, sel], -1)).float()
            if PARAMMASK: par_l = par_l.masked_fill(~self.param_valid[t], NEG)        # meme domaine pour echantillonnage, glouton, forcage par l'enseignant, logp/entropie
            prd = _cat(par_l)
            if actions is None: pr = par_l.argmax(-1) if (greedy or greedy_params) else prd.sample()
            else: pr = actions["params"][:, k]
            lpr = prd.log_prob(pr); enr = prd.entropy(); has_par = alive & self.uses_param[t]
            logp = logp + torch.where(alive, lp, 0 * lp) + torch.where(has_ptr, lpp, 0 * lpp) + torch.where(has_par, lpr, 0 * lpr)
            ent = ent + torch.where(alive, en, 0 * en) + torch.where(has_ptr, enp, 0 * enp) + torch.where(has_par, enr, 0 * enr)
            types.append(t); ptrs.append(p); params.append(torch.where(has_par, pr, torch.zeros_like(pr))); par_logits.append(par_l)
            used = used | F.one_hot(t, S.NT).bool(); used[:, S.T["STOP"]] = False
            prev = prev + temb * alive.unsqueeze(-1)
            alive = alive & (t != S.T["STOP"])
        return {"types": torch.stack(types, 1), "ptrs": torch.stack(ptrs, 1), "params": torch.stack(params, 1), "logp": logp, "entropy": ent, "value": self.value(ctx).squeeze(-1).float(), "type_probs0": tp0, "param_logits": torch.stack(par_logits, 1), "ptr_scores": torch.stack(ptr_scores, 1)}


def collate(obs_list, device):
    """Liste de dicts numpy -> dict de tenseurs sur `device`."""
    import numpy as np
    out = {}
    for k in obs_list[0]:
        arr = np.stack([o[k] for o in obs_list]); t = torch.from_numpy(arr)
        out[k] = t.to(device, non_blocking=True)
    return out
