"""Tete d'APPARITION sv5 (lot 2 du programme perception, STR-089/090, tache T1 en variante « tete separee ») : un module NEUF, au-dessus d'un reseau eleve GELE
(it2b par defaut), qui ne remplace QUE le pointeur SPAWN. Apres l'apparition, l'agent est exactement le reseau de base (memes poids, meme flux aleatoire).

Entrees (LISTE BLANCHE `INPUT_KEYS`, verifiee : aucune cle d'etiquette `cf_*` / `lab_*` / `v5_*` ne peut entrer) :
  - colonnes `spawn` de la banque (x/W, y/H, part de masse continentale) et masque SPAWN (`ptr_mask`) : ce que voit deja la tete historique ;
  - sv5 (OFSI_SPAWNVIEW=v5) : `sv5_cand` [64, 72], `sv5_cmask`, `sv5_map` [12, 32, 32], `sv5_glob` [14] (ofsi/rl2/spawn_view.py) ;
  - scores du pointeur SPAWN du reseau de base (calcules par une passe gloutonne, sans tirage).
Sorties : score par candidat = score_base + delta (couche finale de delta initialisee a ZERO : a l'initialisation, scores IDENTIQUES au reseau de base, teste) ;
valeur par candidat = prediction des etiquettes contrefactuelles (log10 de la part de terre possedee a plusieurs horizons, sv5_collect.py).
Equivariance : aucun plongement de position des candidats ; melange par attention masquee entre candidats -> permuter les candidats permute les sorties (teste).

Bras de controle « A » (use_sv5=False) : MEME architecture et meme nombre de parametres, entrees sv5 remplacees par des zeros (calcul de la tete sur la banque seule).
Ceci n'est PAS une preuve de competence : une meilleure prediction hors ligne est une couverture/usage (niveaux a/b), pas un gain en partie."""
import math
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from ofsi.rl2 import space as S
from ofsi.rl2 import spawn_view as SV

NEG = -1e9
SCHEMA = "ofsi-sv5head-1"
INPUT_KEYS = ("bank", "ptr_mask", "sv5_cand", "sv5_cmask", "sv5_map", "sv5_glob")       # seules cles lues par la tete (en plus des scores de base)
FORBIDDEN_PREFIX = ("cf_", "lab_", "v5_", "w5_", "cand_tile", "cand_mass", "land_total", "game")      # etiquettes, choix du professeur, vue FUTURE (tick 5), identifiants
FLOOR = 1e-5                                                                             # plancher de part (mort = 0 -> log10 = -5)


def value_target(share):
    """Etiquette de valeur : log10(max(part, 1e-5)) ; part < 0 = absente (remplissage) -> NaN."""
    s = np.asarray(share, np.float64); out = np.log10(np.maximum(s, FLOOR)); out[s < 0] = np.nan; return out.astype(np.float32)


def cand_cells(bank_sp, onmap):
    """Cellule (cy, cx) de la trame sv5 pour chaque candidat, a partir des seules entrees : x/W, y/H et l'etendue de la carte sur la trame (canal onmap).
    bank_sp [B, 64, 3], onmap [B, 32, 32] -> indices plats [B, 64] dans 32*32."""
    gw = (onmap.amax(1) > 0).sum(-1).clamp(min=1).float(); gh = (onmap.amax(2) > 0).sum(-1).clamp(min=1).float()          # colonnes / lignes de la trame couvertes par la carte
    cx = torch.minimum((bank_sp[..., 0] * gw[:, None]).floor(), gw[:, None] - 1).clamp(0, SV.G - 1)
    cy = torch.minimum((bank_sp[..., 1] * gh[:, None]).floor(), gh[:, None] - 1).clamp(0, SV.G - 1)
    return (cy * SV.G + cx).long()


class SV5SpawnHead(nn.Module):
    def __init__(self, d=64, layers=2, heads=4, n_val=4, use_sv5=True, cmap=32):
        super().__init__()
        self.arch = {"schema": SCHEMA, "d": d, "layers": layers, "heads": heads, "n_val": n_val, "use_sv5": bool(use_sv5), "cmap": cmap, "fv": SV.FV, "nch": SV.NCH, "ng": SV.NG, "sv5_version": SV.VERSION}
        self.use_sv5 = bool(use_sv5)
        self.map_conv = nn.Sequential(nn.Conv2d(SV.NCH, cmap, 3, padding=1), nn.GELU(), nn.Conv2d(cmap, cmap, 3, padding=1), nn.GELU())
        self.cand_in = nn.Sequential(nn.Linear(3 + SV.FV + cmap + 1, d), nn.GELU(), nn.Linear(d, d))      # +1 : score de base normalise (information du reseau eleve)
        self.glob_in = nn.Sequential(nn.Linear(SV.NG + cmap, d), nn.GELU(), nn.Linear(d, d))
        layer = nn.TransformerEncoderLayer(d, heads, 2 * d, batch_first=True, norm_first=True, dropout=0.0)
        self.mix = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d)
        self.delta = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))
        nn.init.zeros_(self.delta[2].weight); nn.init.zeros_(self.delta[2].bias)                       # delta = 0 a l'initialisation : scores = reseau de base
        self.value = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, n_val))

    def forward(self, o, base_scores):
        """o : dict de tenseurs (batch) ne contenant que INPUT_KEYS ; base_scores [B, 64] (scores masques du pointeur SPAWN du reseau de base).
        Retourne (scores [B, 64] masques a -1e9 hors candidats legaux, valeur [B, 64, n_val])."""
        bad = [k for k in o if k not in INPUT_KEYS]
        if bad: raise KeyError(f"cles non autorisees en entree de la tete sv5 : {bad}")
        o0, sz = S.OFF["spawn"]; B = o["bank"].shape[0]
        legal = o["ptr_mask"][:, S.T["SPAWN"], o0:o0 + sz].bool()
        bsp = o["bank"][:, o0:o0 + sz, :3].float()
        z = torch.zeros(B, sz, SV.FV, device=bsp.device)
        if self.use_sv5:
            cand = o["sv5_cand"].float(); mp = o["sv5_map"].float(); gl = o["sv5_glob"].float()
        else:                                                                                               # bras A : entrees sv5 absentes (zeros), meme calcul
            cand = z; mp = torch.zeros(B, SV.NCH, SV.G, SV.G, device=bsp.device); gl = torch.zeros(B, SV.NG, device=bsp.device)
        fm = self.map_conv(mp)                                                                              # [B, c, 32, 32]
        onmap = (o["sv5_map"][:, 0] > 0).float() if self.use_sv5 else torch.ones(B, SV.G, SV.G, device=bsp.device)
        cell = cand_cells(bsp, onmap); flat = fm.flatten(2).transpose(1, 2)                                 # [B, 1024, c]
        loc = torch.gather(flat, 1, cell.unsqueeze(-1).expand(-1, -1, flat.shape[-1]))                       # [B, 64, c] contexte de la trame a la cellule du candidat
        w = onmap.flatten(1).unsqueeze(-1); pooled = (flat * w).sum(1) / w.sum(1).clamp(min=1.0)
        bs = base_scores.float(); bsm = bs.masked_fill(~legal, 0.0); mu = bsm.sum(1, keepdim=True) / legal.sum(1, keepdim=True).clamp(min=1)
        bz = torch.where(legal, bs - mu, torch.zeros_like(bs)).unsqueeze(-1)
        h = self.cand_in(torch.cat([bsp, cand, loc, bz], -1)) + self.glob_in(torch.cat([gl, pooled], -1)).unsqueeze(1)
        anyl = legal.any(1, keepdim=True); kpm = ~(legal | ~anyl)                                           # aucune ligne entierement masquee (evite NaN)
        h = self.norm(self.mix(h, src_key_padding_mask=kpm))
        sc = (bs + self.delta(h).squeeze(-1)).masked_fill(~legal, NEG)
        return sc, self.value(h)


def head_inputs(obs_batch):
    """Sous-dictionnaire LISTE BLANCHE d'un batch d'observations."""
    return {k: obs_batch[k] for k in INPUT_KEYS}


def base_spawn_scores(base, o):
    """Scores masques du pointeur SPAWN du reseau de base (PolicyV2) sur un batch d'etats d'apparition, passe GLOUTONNE sans tirage (RNG torch verifie inchange)."""
    st0 = torch.get_rng_state()
    with torch.no_grad(): out = base.act(o, greedy=True)
    if not torch.equal(st0, torch.get_rng_state()): raise RuntimeError("passe de scores : RNG torch consomme (interdit)")
    o0, sz = S.OFF["spawn"]; return out["ptr_scores"][:, 0, o0:o0 + sz].float()


def save_head(path, head, base_ckpt, base_sha, extra=None):
    from ofsi.rl2 import ckpt as C
    payload = {"head": head.state_dict(), "head_arch": head.arch, "base_ckpt": str(base_ckpt), "base_sha256": base_sha, **(extra or {})}
    # ckpt.save exige un dict ; pas de cle `model` (ce n'est pas un PolicyV2) -> controle de finitude fait ici
    bad = [k for k, v in payload["head"].items() if v.is_floating_point() and not torch.isfinite(v).all()]
    if bad: raise RuntimeError(f"poids non finis dans la tete ({bad[0]}) : checkpoint refuse")
    C.save(path, payload, keep=0)


def load_head(path, device="cpu"):
    from ofsi.rl2 import ckpt as C
    pl = C.load(path, device); a = dict(pl["head_arch"])
    assert a.get("schema") == SCHEMA, f"schema de tete {a.get('schema')} != {SCHEMA}"
    assert a["fv"] == SV.FV and a["nch"] == SV.NCH and a["ng"] == SV.NG and a["sv5_version"] == SV.VERSION, f"contrat sv5 du checkpoint {a} != processus (FV={SV.FV}, version {SV.VERSION})"
    h = SV5SpawnHead(d=a["d"], layers=a["layers"], heads=a["heads"], n_val=a["n_val"], use_sv5=a["use_sv5"], cmap=a["cmap"]).to(device); h.load_state_dict(pl["head"]); h.eval()
    return h, pl


class SV5HeadAgent:
    """Agent de partie : reseau de base (league.NeuralAgent, echantillonne, `spawngreedy` si spawn_mode=argmax) + tete sv5 pour le SEUL pointeur SPAWN.
    La base est TOUJOURS appelee normalement (meme consommation de son flux aleatoire) ; seul l'indice du premier ordre SPAWN est remplace (comme spawn_decode).
    spawn_mode : 'argmax' (score de la tete) | 'value' (argmax de la valeur predite a l'horizon `vh`) ; exige OFSI_SPAWNVIEW=v5 (sinon refus explicite)."""
    def __init__(self, head_path, seed=0, device="cpu", isolate=False, spawn_mode="argmax", vh=-1):
        if not SV.ON: raise RuntimeError("agent sv5head : lancer avec OFSI_SPAWNVIEW=v5 (les entrees sv5 sont absentes sinon)")
        from ofsi.rl2.league import NeuralAgent
        from ofsi.rl2 import ckpt as C
        self.h, pl = load_head(head_path, device); self.spawn_mode, self.vh = spawn_mode, vh
        if C.sha(pl["base_ckpt"]) != pl["base_sha256"]: raise RuntimeError(f"reseau de base {pl['base_ckpt']} modifie depuis l'entrainement de la tete (SHA-256)")
        self.b = NeuralAgent(pl["base_ckpt"], device=device, seed=seed, isolate_rng=isolate, spawn_greedy=True); self.log = None; self.head_path = head_path

    def act(self, obs, st, costs, cands):
        acts = self.b.act(obs, st, costs, cands)
        if not st.get("spawnPhase") or self.log is not None: return acts
        k = next((j for j, a in enumerate(acts) if a[0] == S.T["SPAWN"]), None)
        if k is None: self.log = {"statut": "aucun_ordre_spawn"}; return acts
        from ofsi.rl2.model import collate
        o = collate([{kk: obs[kk] for kk in INPUT_KEYS + ("self", "players", "pmask", "units", "umask", "atts", "amask", "bmask", "type_mask", "grid")}], self.b.dev)
        st0 = torch.get_rng_state()
        with torch.no_grad():
            bs = base_spawn_scores(self.b.m, o); sc, val = self.h(head_inputs(o), bs)
        if not torch.equal(st0, torch.get_rng_state()): raise RuntimeError("tete sv5 : RNG torch consomme (interdit)")
        n = len(cands.get("spawn") or []); o0 = S.OFF["spawn"][0]
        legal = o["ptr_mask"][0, S.T["SPAWN"], o0:o0 + n].bool()
        if self.spawn_mode == "value": v = val[0, :n, self.vh].masked_fill(~legal, NEG); i = int(torch.argmax(v))
        else: i = int(torch.argmax(sc[0, :n]))
        native = int(acts[k][1]) - o0; acts = list(acts); acts[k] = (acts[k][0], o0 + i, acts[k][2])
        self.log = {"schema": "ofsi-sv5head-log-1", "mode": self.spawn_mode, "indice_choisi": i, "indice_base_argmax": native, "tuile_choisie": int(cands["spawn"][i][3]), "masse_choisie": float(cands["spawn"][i][2]),
                    "masse_max": float(max(cands["spawn"][j][2] for j in range(n) if bool(legal[j]))), "valeur_predite": [float(x) for x in val[0, i]], "tete": self.head_path}
        return acts

    def __getattr__(self, k):
        if k == "b": raise AttributeError(k)
        return getattr(self.b, k)
