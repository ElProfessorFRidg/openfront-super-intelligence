"""Preentrainement v2 : 3 methodes comparables a budget identique.
  bc   : imitation FILTREE (episodes gagnants uniquement, poids configurable pour les perdants)
  ssl  : auto-supervise 'modele du monde leger' sur TOUTES les trajectoires (gagnantes ET perdantes) : predit les consequences des actions
  both : multi-tache bc + ssl
Split train/validation PAR EPISODE (aucune fuite entre pas d'une meme partie)."""
import sys, os, glob, json, time, pathlib, argparse, fnmatch, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from ofsi.rl2 import space as S, ckpt
from ofsi.rl2.model import PolicyV2
from ofsi.rl2.collect_v2 import F16, unpack

SELF_IDX = [0, 1, 2, 3, 4, 5, 16, 17, 18]            # gold, troupes, troupes/max, part de terre, progres victoire, frontiere, attaque entrante, sortante, joueurs restants
HORIZONS = (1, 5, 20)


def _matches(path, pats):
    """Motif fnmatch teste sur le nom de fichier, le chemin donne et le chemin REEL (liens symboliques resolus)."""
    cand = (os.path.basename(path), str(path), os.path.realpath(path))
    return next((p for p in pats if any(fnmatch.fnmatch(c, p) for c in cand)), None)


def parse_oversample(specs):
    """--oversample MOTIF=X (repetable) -> liste [(motif, X)] ; X > 0 (facteur d'ECHANTILLONNAGE en entrainement uniquement)."""
    out = []
    for s in specs or ():
        if "=" not in s: raise SystemExit(f"--oversample {s!r} : format attendu MOTIF=FACTEUR (ex. 'spawn_*=5')")
        p, x = s.rsplit("=", 1)
        try: x = float(x)
        except ValueError: raise SystemExit(f"--oversample {s!r} : facteur non numerique")
        if not (x > 0 and np.isfinite(x)): raise SystemExit(f"--oversample {s!r} : facteur doit etre > 0")
        out.append((p, x))
    return out


def _spawn_like(sh):
    """Shard ressemblant a une sortie de collect_spawn SANS champ outcome_unknown (anciennes collectes) : 1 decision SPAWN par episode, aucune issue jouee."""
    try: return bool(len(sh["ep"]) and (sh["step"] == 0).all() and (sh["last"] == 1).all() and (sh["types"][:, 0] == S.T["SPAWN"]).all() and (sh["reward"] == 0).all() and (sh["win"] == 0).all())
    except KeyError: return False


def check_episode_ids(paths, eps_list):
    """STR-048 : un identifiant d'episode ne doit JAMAIS apparaitre dans deux fichiers DISTINCTS (collect_v2 n'ecrit jamais un episode a cheval sur deux shards ;
    une collision = deux collectes d'origines differentes avec la meme formule d'ids, ou une copie : le decoupage train/val par episode et les cibles futures du modele du monde seraient faux).
    Le MEME fichier charge plusieurs fois (liens symboliques, ancienne recette x5) est tolere (comportement historique) mais retourne pour avertissement.
    Retourne la liste des chemins qui sont des doublons d'un fichier deja charge ; leve SystemExit en cas de collision."""
    seen, dup, files, eps_u = {}, [], [], []
    for p, e in zip(paths, eps_list):
        r = os.path.realpath(p)
        if r in seen: dup.append((p, seen[r])); continue
        seen[r] = p; files.append(p); eps_u.append(np.unique(e))
    if len(files) > 1:
        allv = np.concatenate(eps_u); fid = np.concatenate([np.full(len(u), i) for i, u in enumerate(eps_u)])
        order = np.argsort(allv, kind="stable"); sv = allv[order]; clash = np.flatnonzero(sv[1:] == sv[:-1])
        if len(clash):
            bad = np.unique(sv[clash]); e0 = bad[0]; where = sorted({files[i] for i in fid[allv == e0]})
            raise SystemExit(f"STR-048 : identifiants d'episodes en COLLISION entre shards DISTINCTS : {len(bad)} ep (ex. ep={int(e0)} dans {where}). "
                             "Deux collectes d'origines differentes (ex. collect_spawn et collect_v2, ou deux seed identiques) partagent des ids : le split train/val et les cibles futures seraient faux. "
                             "Recollecter avec des ids uniques ou retirer l'un des shards (python ofsi/rl2/dataset_check.py pour le detail).")
    return dup


BIG_FIELDS = ("bank", "grid", "players", "units", "ptr_mask", "atts")      # ~99 % de la memoire (32 ko sur 33 par decision) : laisses sur disque par --stream-rows


def load_shards(pattern, oversample=(), outcome_unknown=(), verbose=True, skip=()):
    """Charge les shards et retourne (D, info). info : paths, row_shard (indice du fichier de chaque ligne), row_oversample (facteur d'echantillonnage d'ENTRAINEMENT par ligne), duplicates.
    `outcome_unknown` (colonne int8 ajoutee a D) : champ du shard s'il existe ; sinon 1 si le shard correspond a un motif `outcome_unknown` ou ressemble a une sortie de collect_spawn ; sinon 0."""
    paths = sorted(glob.glob(pattern))
    if not paths: raise SystemExit(f"aucun shard ne correspond a {pattern!r}")
    shards = [np.load(p) for p in paths]
    for pth, sh in zip(paths, shards):                                   # JAMAIS melanger deux profils d'observation (dimensions differentes)
        if sh["players"].shape[1] != S.N_PLAYERS or sh["self"].shape[1] != S.S_DIM: raise SystemExit(f"{pth} : profil d'observation incompatible (players {sh['players'].shape[1]}, self {sh['self'].shape[1]} ; processus : {S.N_PLAYERS}, {S.S_DIM}) : OFSI_OBS={S.OBS_PROFILE}")
    keys = [k for k in shards[0].files if k != "outcome_unknown" and all(k in s.files for s in shards)]     # champs communs a TOUS les shards (avant : ceux du 1er shard, KeyError si un autre en manquait)
    dropped = sorted({k for s in shards for k in s.files} - set(keys) - {"outcome_unknown"})
    if dropped and verbose: print(f"champs absents d'au moins un shard, ignores : {dropped}", flush=True)
    eps = [s["ep"] for s in shards]; dup = check_episode_ids(paths, eps)
    if dup and verbose:
        for p, q in dup: print(f"ATTENTION : {p} est le MEME fichier que {q} (lien/doublon) : ses lignes sont dupliquees en entrainement ET en validation (validation gonflee) ; preferer --oversample", flush=True)
    # Remplissage d'un tableau pre-alloue par champ : resultat IDENTIQUE a np.concatenate (meme ordre, meme dtype), sans le pic memoire x2
    # (la liste des morceaux + la copie concatenee) qui depassait la RAM sur les gros agregats (it5, 19/12).
    lens = [len(s["ep"]) for s in shards]; N = sum(lens); D = {}
    for k in keys:
        if k in skip: continue
        a0 = shards[0][k]; out = np.empty((N,) + a0.shape[1:], a0.dtype); o = 0
        for s, n in zip(shards, lens):
            a = s[k]
            if a.dtype != out.dtype or a.shape[1:] != out.shape[1:]: out = None; break   # forme/dtype heterogene : repli exact sur np.concatenate
            out[o:o + n] = a; o += n; del a
        D[k] = out if out is not None else np.concatenate([s[k] for s in shards])
    ou, ros, rsh = [], [], []
    for i, (p, s) in enumerate(zip(paths, shards)):
        n = len(s["ep"])
        if "outcome_unknown" in s.files: v = s["outcome_unknown"].astype(np.int8).reshape(n)
        elif _matches(p, outcome_unknown) or _spawn_like(s):
            v = np.ones(n, np.int8)
            if verbose: print(f"{p} : issue INCONNUE (outcome_unknown=1, {'motif --outcome-unknown-shards' if _matches(p, outcome_unknown) else 'shard de type collect_spawn detecte'}) : exclu des pertes victoire/retour/SSL", flush=True)
        else: v = np.zeros(n, np.int8)
        m = _matches(p, [q for q, _ in oversample]); x = dict(oversample)[m] if m else 1.0
        ou.append(v); ros.append(np.full(n, x, np.float32)); rsh.append(np.full(n, i, np.int32))
    D["outcome_unknown"] = np.concatenate(ou)
    return D, {"paths": paths, "row_oversample": np.concatenate(ros), "row_shard": np.concatenate(rsh), "duplicates": dup}


def load_all(pattern):
    return load_shards(pattern)[0]


def train_epoch_indices(tr, row_os, rng=None):
    """Indices d'une epoque d'entrainement. Sans sur-echantillonnage (tous les facteurs = 1) : EXACTEMENT l'ancien `np.random.permutation(tr)`.
    Sinon chaque ligne est repetee floor(x) fois + 1 fois avec probabilite frac(x) (arrondi stochastique), puis melangee. La validation n'utilise JAMAIS ces facteurs."""
    w = row_os[tr]
    if np.all(w == 1.0): return np.random.permutation(tr)
    rng = rng or np.random
    k = np.floor(w).astype(np.int64) + (rng.random_sample(len(w)) < (w - np.floor(w))).astype(np.int64)
    return np.random.permutation(np.repeat(tr, k))


SPAWN_MIN_MASS = 1e-4                       # en dessous : etat d'apparition au descripteur legacy (masse/land ~1e-7, nulle en float16) : groupe non defini -> perte standard


def spawn_group_delta(scores0, bank, types0, ptrs0, tol=0.0, min_mass=SPAWN_MIN_MASS):
    """STR-048 : perte de GROUPE pour l'apparition. Pour une decision SPAWN, le professeur v5 choisit une tuile arbitraire dans la masse retenue ;
    les candidats EQUIVALENTS = candidats legaux dont la part de masse (banque spawn, 3e descripteur, OFSI_SPAWNFEAT=share) egale celle de l'etiquette (|ecart| <= tol).
    Retourne (delta [B], groupe [B] bool, taille [B]) avec delta = log sum_{equivalents} p - log p(etiquette) (>= 0), a AJOUTER au logp du modele ; 0 hors SPAWN et sur les etats legacy."""
    o0, sz = S.OFF["spawn"]; B = scores0.shape[0]; dev = scores0.device
    sc = scores0.float(); logZ = torch.logsumexp(sc, -1)                                          # le pointeur est une categorielle sur TOUTE la banque (illegaux a -1e9)
    sp = sc[:, o0:o0 + sz]; legal = sp > -1e8; mass = bank[:, o0:o0 + sz, 2].float()
    lab = (ptrs0.long() - o0).clamp(0, sz - 1); in_dom = (ptrs0.long() >= o0) & (ptrs0.long() < o0 + sz)
    mlab = mass.gather(1, lab[:, None]); eq = legal & ((mass - mlab).abs() <= tol)
    mmax = mass.masked_fill(~legal, -1.0).max(1).values
    ok = (types0.long() == S.T["SPAWN"]) & in_dom & legal.gather(1, lab[:, None]).squeeze(1) & (mmax >= min_mass)
    lp_lab = sc.gather(1, ptrs0.long().clamp(0, sc.shape[1] - 1)[:, None]).squeeze(1) - logZ
    lp_grp = torch.logsumexp(sp.masked_fill(~eq, float("-inf")), -1) - logZ
    delta = torch.where(ok, lp_grp - lp_lab, torch.zeros(B, device=dev))
    return delta, ok, torch.where(ok, eq.sum(1), torch.zeros(B, dtype=torch.long, device=dev))


def spawn_group_stats(D, tol=0.0, min_mass=SPAWN_MIN_MASS):
    """Statistiques numpy (sans modele) sur les decisions SPAWN : nombre, etats legacy (groupe non defini), taille moyenne du groupe equivalent, part ou l'etiquette est sur la masse max."""
    o0, sz = S.OFF["spawn"]; idx = np.flatnonzero(D["types"][:, 0] == S.T["SPAWN"]); r = {"n_spawn": int(len(idx)), "n_legacy": 0, "taille_groupe_moy": None, "etiquette_sur_masse_max": None}
    if not len(idx): return r
    bm = np.unpackbits(D["bmask"][idx], axis=1)[:, o0:o0 + sz].astype(bool); ms = D["bank"][idx, o0:o0 + sz, 2].astype(np.float32); lab = np.clip(D["ptrs"][idx, 0] - o0, 0, sz - 1)
    mmax = np.where(bm, ms, -1).max(1); leg = mmax < min_mass; ml = ms[np.arange(len(idx)), lab]
    g = (bm & (np.abs(ms - ml[:, None]) <= tol)).sum(1)
    r.update(n_legacy=int(leg.sum()), taille_groupe_moy=(float(g[~leg].mean()) if (~leg).any() else None), etiquette_sur_masse_max=(float((ml[~leg] >= mmax[~leg]).mean()) if (~leg).any() else None))
    return r


class Data:
    def __init__(self, pattern, val_frac=0.15, seed=0, oversample=(), outcome_unknown=(), skip=()):
        self.D, self.info = load_shards(pattern, oversample=oversample, outcome_unknown=outcome_unknown, skip=skip); self.row_os = self.info["row_oversample"]
        if "frac" in self.D and S.FRAC_PROFILE != "v1":           # fractions CONTINUES du professeur v5 -> indice le plus proche de la grille du processus (jamais d'imitation d'une fraction que la grille ne peut pas representer)
            fr = self.D["frac"]; pt = np.isin(self.D["types"], list(S.PARAM_TYPES)); idx = np.abs(S.FRACS[None, None, :] - fr[..., None]).argmin(-1); self.D["params"] = np.where(pt, idx, self.D["params"]).astype(self.D["params"].dtype)
        n = len(self.D["ep"]); eps = np.unique(self.D["ep"]); rng = np.random.default_rng(seed); rng.shuffle(eps)
        nv = max(1, int(len(eps) * val_frac)); self.val_eps = set(eps[:nv].tolist()); isval = np.array([e in self.val_eps for e in self.D["ep"]])
        self.tr, self.va = np.flatnonzero(~isval), np.flatnonzero(isval); self.n = n
        # cibles du modele du monde : etat futur a h pas dans le MEME episode
        ep, selfv = self.D["ep"], self.D["self"].astype(np.float32)[:, SELF_IDX]; self.fut = np.zeros((n, len(HORIZONS), len(SELF_IDX)), np.float32); self.fmask = np.zeros((n, len(HORIZONS)), bool)
        for hi, h in enumerate(HORIZONS):
            ok = np.zeros(n, bool); ok[:-h] = ep[:-h] == ep[h:]; self.fmask[:, hi] = ok
            self.fut[:-h, hi] = np.where(ok[:-h, None], selfv[h:] - selfv[:-h], 0.0)
        ou = self.D["outcome_unknown"] != 0
        if ou.any(): self.fmask[ou] = False; self.fut[ou] = 0.0                                   # STR-048 : jamais de cible SSL sur une ligne a issue inconnue
        self.eps_tr = len(eps) - nv; self.eps_va = nv
        self.val_eps_sha256 = hashlib.sha256(np.sort(np.array(sorted(self.val_eps), np.int64)).tobytes()).hexdigest()      # empreinte de la validation (fixe : ne depend ni de --oversample ni des facteurs)

    def batch(self, idx, dev):
        o = {k: torch.from_numpy(self.D[k][idx].astype(np.float32)).to(dev) for k in F16}
        for k, n in (("pmask", S.N_PLAYERS), ("umask", S.N_UNITS), ("amask", S.N_ATT), ("bmask", S.NB), ("type_mask", S.NT)) + ((("nmask", S.N_NAV),) if S.V4 else ()): o[k] = torch.from_numpy(np.unpackbits(self.D[k][idx], axis=1)[:, :n].astype(bool)).to(dev)
        o["ptr_mask"] = torch.from_numpy(np.unpackbits(self.D["ptr_mask"][idx], axis=1)[:, :S.NT * S.NB].reshape(len(idx), S.NT, S.NB).astype(bool)).to(dev)
        act = {k: torch.from_numpy(self.D[k][idx].astype(np.int64)).to(dev) for k in ("types", "ptrs", "params")}
        if "x_types" in self.D: act["btypes"] = torch.from_numpy(self.D["x_types"][idx].astype(np.int64)).to(dev)          # STR-024 : types REELLEMENT soumis (schema >= 2) pour le modele du monde ; sinon `types` (labels)
        extra = {"fut": torch.from_numpy(self.fut[idx]).to(dev), "fmask": torch.from_numpy(self.fmask[idx]).to(dev), "ret": torch.from_numpy(self.D["ret"][idx]).to(dev), "win": torch.from_numpy(self.D["win"][idx].astype(np.float32)).to(dev), "known": torch.from_numpy((self.D["outcome_unknown"][idx] == 0).astype(np.float32)).to(dev)}     # STR-048 : 0 = issue inconnue (collect_spawn)
        return o, act, extra


class _Disk:
    """Champ volumineux lu dans le tampon courant de StreamData : meme indexation (indices GLOBAUX) que le tableau complet ; IndexError si une ligne n'est pas chargee."""
    def __init__(self, owner, k): self.o, self.k = owner, k
    def __getitem__(self, idx):
        q = self.o.pos[idx]
        if (q < 0).any(): raise IndexError(f"{self.k} : ligne hors du tampon charge")
        return self.o.buf[self.k][q]


class StreamData(Data):
    """Donnees plus grandes que la RAM : petits champs en memoire, BIG_FIELDS lus par groupes de shards ENTIERS tires au hasard (au plus `rows` lignes, au moins un shard).
    Melange : ordre des shards tire a chaque passage, puis permutation des lignes dans le groupe (melange LOCAL, pas global). File des shards restants = `queue` (sauvee dans resume.pt).
    Si tout tient dans un groupe : memes tirages et memes lots que Data (test_pretrain_stream.py)."""
    def __init__(self, pattern, rows, **kw):
        super().__init__(pattern, skip=BIG_FIELDS, **kw); self.rows, self.buf, self.queue = int(rows), {}, []; self.pos = np.full(self.n, -1, np.int32)
        if self.info["duplicates"]: raise SystemExit("--stream-rows : shards dupliques refuses")
        rs = self.info["row_shard"]; self.lens = np.bincount(rs, minlength=len(self.info["paths"])); self.off = np.concatenate([[0], np.cumsum(self.lens)])
        self.files = [np.load(p) for p in self.info["paths"]]
        for k in BIG_FIELDS: self.D[k] = _Disk(self, k)

    def load(self, ids):
        self.buf = {}; self.pos.fill(-1); n = int(self.lens[ids].sum()); o = 0; a0 = self.files[ids[0]]
        for i in ids: self.pos[self.off[i]:self.off[i + 1]] = np.arange(o, o + self.lens[i]); o += self.lens[i]
        for k in BIG_FIELDS:
            out = None; o = 0
            for i in ids:
                a = self.files[i][k]; out = np.empty((n,) + a.shape[1:], a.dtype) if out is None else out
                if a.dtype != out.dtype or a.shape[1:] != out.shape[1:]: raise SystemExit(f"--stream-rows : champ {k} heterogene ({self.info['paths'][i]})")
                out[o:o + len(a)] = a; o += len(a); del a
            self.buf[k] = out

    def take(self, q):
        """Retire de la file q un groupe d'au plus `rows` lignes (au moins un shard)."""
        g, n = [], 0
        while q and (not g or n + self.lens[q[0]] <= self.rows): i = q.pop(0); g.append(int(i)); n += self.lens[i]
        return sorted(g)

    def train_batches(self, tr, bs, groups=0):
        """Lots d'une epoque : tous les shards, ou `groups` groupes seulement (la file continue a l'epoque suivante)."""
        intr = np.zeros(self.n, bool); intr[tr] = True; done = 0
        while True:
            if not self.queue: self.queue = list(range(len(self.lens))) if self.lens.sum() <= self.rows else np.random.permutation(len(self.lens)).tolist()
            g = self.take(self.queue); self.load(g); rows = np.concatenate([np.arange(self.off[i], self.off[i + 1]) for i in g]); perm = train_epoch_indices(rows[intr[rows]], self.row_os)
            for i in range(0, len(perm), bs): yield perm[i:i + bs]
            done += 1
            if (groups and done >= groups) or (not groups and not self.queue): return

    def val_batches(self, bs):
        """Validation COMPLETE, dans l'ordre des shards (l'agregat global ne depend pas du decoupage en lots)."""
        q = list(range(len(self.lens)))
        while q:
            g = self.take(q); v = self.va[np.isin(self.info["row_shard"][self.va], g)]
            if len(v): self.load(g)
            for i in range(0, len(v), bs): yield v[i:i + bs]


class WorldHead(nn.Module):
    """Predit, a partir du contexte et des actions executees : variation des grandeurs cles a 1/5/20 decisions, probabilite de victoire de la partie, retour actualise."""
    def __init__(self, d):
        super().__init__(); self.net = nn.Sequential(nn.Linear(2 * d, 2 * d), nn.GELU(), nn.Linear(2 * d, 2 * d), nn.GELU()); self.fut = nn.Linear(2 * d, len(HORIZONS) * len(SELF_IDX)); self.win = nn.Linear(2 * d, 1); self.ret = nn.Linear(2 * d, 1)

    def forward(self, ctx, act_emb): h = self.net(torch.cat([ctx, act_emb], -1)); return self.fut(h).view(-1, len(HORIZONS), len(SELF_IDX)), self.win(h).squeeze(-1), self.ret(h).squeeze(-1)


def world_losses(fut, wl, rt, ex, wm_win_weight=1.0):
    """Pertes du modele du monde. STR-048 : les lignes a issue INCONNUE (ex['known'] == 0, collect_spawn) n'alimentent NI la victoire, NI le retour, NI les cibles futures.
    Sans ligne inconnue : formules historiques a l'identique."""
    m = ex["fmask"].float().unsqueeze(-1); kn = ex.get("known")
    if kn is None or not bool((kn < 1).any()):
        return {"wm_fut": (F.smooth_l1_loss(fut.float(), ex["fut"], reduction="none") * m).sum() / (m.sum() * len(SELF_IDX)).clamp(min=1),
                "wm_win": wm_win_weight * F.binary_cross_entropy_with_logits(wl.float(), ex["win"]), "wm_ret": F.smooth_l1_loss(rt.float(), ex["ret"])}
    m = m * kn[:, None, None]; den = kn.sum().clamp(min=1)
    return {"wm_fut": (F.smooth_l1_loss(fut.float(), ex["fut"], reduction="none") * m).sum() / (m.sum() * len(SELF_IDX)).clamp(min=1),
            "wm_win": wm_win_weight * (F.binary_cross_entropy_with_logits(wl.float(), ex["win"], reduction="none") * kn).sum() / den,
            "wm_ret": (F.smooth_l1_loss(rt.float(), ex["ret"], reduction="none") * kn).sum() / den}


def patience_stop(ep, best_epoch, patience):
    """Arret anticipe : a tester APRES la validation et la sauvegarde de l'epoque `ep` (STR-003 : l'ancien code testait avant, et une epoque deja entrainee pouvait n'etre ni evaluee ni sauvegardee)."""
    return bool(patience) and ep - best_epoch >= patience


def run(a):
    dev = "cuda" if torch.cuda.is_available() else "cpu"; torch.manual_seed(a.seed); np.random.seed(a.seed); t0 = time.time()
    for k, v in (("spawn_group_loss", False), ("spawn_group_tol", 0.0), ("oversample", []), ("outcome_unknown_shards", []), ("outcome_unknown_weight", None)):
        if not hasattr(a, k): setattr(a, k, v)                                                     # appelants programmatiques anterieurs : options nouvelles = comportement historique
    if getattr(a, "spawn_group_loss", False) and S.SPAWNFEAT != "share":
        raise SystemExit(f"--spawn-group-loss REFUSE : OFSI_SPAWNFEAT={S.SPAWNFEAT!r} ; les candidats equivalents sont definis par la part de masse (3e descripteur de la banque spawn), invisible en 'legacy' (~1e-7, nulle en float16) : relancer avec OFSI_SPAWNFEAT=share")
    oversample = parse_oversample(getattr(a, "oversample", None))
    stream = int(getattr(a, "stream_rows", 0) or 0); kw = dict(seed=a.seed, oversample=oversample, outcome_unknown=getattr(a, "outcome_unknown_shards", None) or (), val_frac=getattr(a, "val_frac", 0.15))
    if stream and getattr(a, "spawn_group_loss", False): raise SystemExit("--stream-rows et --spawn-group-loss : combinaison non prise en charge")
    if getattr(a, "stream_groups", 0) and not stream: raise SystemExit("--stream-groups exige --stream-rows")
    data = StreamData(a.data, stream, **kw) if stream else Data(a.data, **kw); _lk = (data.D['last'] == 1) & (data.D["outcome_unknown"] == 0); _nu = int((data.D["outcome_unknown"] != 0).sum())
    print(f"donnees: {data.n} decisions, episodes train/val = {data.eps_tr}/{data.eps_va} ; victoires dans l'ensemble: {int(data.D['win'][_lk].sum())} / {int(_lk.sum())} episodes a issue connue" + (f" ; {_nu} decisions a issue INCONNUE (exclues des pertes victoire/retour/SSL)" if _nu else ""), flush=True)
    for p, x in oversample:
        hit = [i for i, q in enumerate(data.info["paths"]) if _matches(q, [p])]; nm = int(np.isin(data.info["row_shard"], hit).sum()); print(f"sur-echantillonnage ENTRAINEMENT {p!r} x{x} : {nm} decisions (validation NON dupliquee)", flush=True)
        if nm == 0: raise SystemExit(f"--oversample {p}={x} : aucun shard ne correspond")
    if data.info["duplicates"] and oversample: raise SystemExit("--oversample et fichiers dupliques (liens symboliques vers le meme shard) melanges : retirer les liens dupliques (la validation serait gonflee)")
    if getattr(a, "spawn_group_loss", False):
        gs = spawn_group_stats(data.D, a.spawn_group_tol); print(f"perte de GROUPE spawn : {gs}", flush=True)
        if gs["n_spawn"] == gs["n_legacy"]: raise SystemExit("--spawn-group-loss : aucune decision SPAWN au descripteur 'share' dans ces shards (toutes legacy ou absentes) : option sans objet")
    arch = {k: v for k, v in (('d', a.d_model), ('layers', a.layers), ('heads', a.heads), ('ff', a.ff)) if v}; model = PolicyV2(**arch).to(dev); wh = WorldHead(model.d).to(dev); params = list(model.parameters()) + (list(wh.parameters()) if a.method in ("ssl", "both") else [])
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=1e-4); amp = dict(device_type="cuda", dtype=torch.bfloat16, enabled=(dev == "cuda"))
    if a.method in ("ssl", "both") and ("src" not in data.D or "x_types" not in data.D) and not a.allow_unknown_provenance:
        raise SystemExit("STR-024 : SSL/both REFUSE : ces shards n'ont pas `src`/`x_*` (schema 2) ; les labels du professeur ne sont pas les actions soumises (DAgger, bruit eps). Recolter en schema 2, ou --allow-unknown-provenance (BC pur sur donnees de professeur sans DAgger uniquement, a vos risques, a documenter).")
    w_ep = np.where(data.D["win"] == 1, 1.0, a.loser_weight).astype(np.float32)               # poids par decision (filtrage)
    if a.dagger_uniform:
        if "src" not in data.D: raise SystemExit("--dagger-uniform exige le champ `src` (collectes avec schema >= 2) : les anciens shards DAgger ne distinguent pas actions etudiant/professeur")
        w_ep = np.where(data.D["src"][:, 0] > 0, 1.0, w_ep).astype(np.float32)
    if getattr(a, "outcome_unknown_weight", None) is not None: w_ep = np.where(data.D["outcome_unknown"] != 0, a.outcome_unknown_weight, w_ep).astype(np.float32)      # STR-048 : poids BC EXPLICITE des lignes a issue inconnue (defaut : inchange = poids perdants, car win=0)
    elif _nu and a.method in ("bc", "both"): print(f"note : les {_nu} decisions a issue inconnue recoivent le poids BC des perdants ({a.loser_weight}) car win=0 ; --outcome-unknown-weight pour le fixer explicitement", flush=True)
    tr = data.tr if a.method in ("ssl", "both") else data.tr[w_ep[data.tr] > 0]             # bc seul : on retire les decisions de poids nul ; "both" : TOUTES les trajectoires (le terme BC est pondere par w, le modele du monde apprend aussi des defaites)
    print(f"methode={a.method} decisions d'entrainement utilisees={len(tr)} (poids perdants={a.loser_weight})", flush=True); hist = []

    def losses(idx, train):
        o, act, ex = data.batch(idx, dev); w = torch.from_numpy(w_ep[idx]).to(dev); out = {}
        with torch.autocast(**amp):
            r = model.act(o, actions=act); ctx = model.encode(o)[0] if a.method in ("ssl", "both") else None      # STR-023 : le 2e encodage n'est utile qu'au modele du monde (BC pur : calcul inutile, gradients inchanges)
            if a.method in ("bc", "both"):
                lp = r["logp"].float()
                if a.spawn_group_loss: lp = lp + spawn_group_delta(r["ptr_scores"][:, 0], o["bank"], act["types"][:, 0], act["ptrs"][:, 0], a.spawn_group_tol)[0]      # STR-048 : -log somme p(candidats equivalents) au lieu de -log p(tuile arbitraire)
                out["bc"] = -(lp * w).sum() / w.sum().clamp(min=1e-6)
                if not train: losses.stash = (float((lp * w).sum()), float(w.sum()), float(r["logp"].float().sum()), int(len(idx)))      # validation GLOBALE : somme ponderee / somme des poids sur TOUT le jeu (objectif d'entrainement, groupe si l'option est active) ; NLL STANDARD non ponderee en plus (toujours la tuile etiquetee : comparable entre recettes)
            if a.method in ("ssl", "both"):
                emb = sum(model.type_emb(act.get("btypes", act["types"])[:, k]) for k in range(S.M_SUB)); fut, wl, rt = wh(ctx, emb)
                out.update(world_losses(fut, wl, rt, ex, a.wm_win_weight))
        return out

    ema = {k: v.detach().clone() for k, v in model.state_dict().items()} if a.ema else None
    steps_done = 0; n_ep = a.epochs if not a.steps else 10**6; best = {"val": float("inf"), "epoch": -1, "state": None, "wh": None}
    start_ep = 0; _rp = pathlib.Path(a.out) / "resume.pt"
    if getattr(a, "resume", False) and _rp.exists():                                  # reprise EXACTE a la frontiere d'epoque (etat brut, EMA, optimiseur, RNG numpy/torch)
        R = torch.load(_rp, map_location=dev, weights_only=False)
        model.load_state_dict(R["model"]); opt.load_state_dict(R["opt"]); wh.load_state_dict(R["wh"])
        if ema is not None: ema = {k: v.to(dev) for k, v in R["ema"].items()}
        best, hist, steps_done, start_ep = R["best"], R["hist"], R["steps_done"], R["epoch"] + 1
        if stream: data.queue = list(R["stream_queue"])
        np.random.set_state(R["np_rng"]); torch.set_rng_state(R["torch_rng"])
        print(f"REPRISE depuis {_rp} : epoques 0..{R['epoch']} deja faites (meilleure {best['epoch']}), reprise a l'epoque {start_ep}", flush=True)
    for ep in range(start_ep, n_ep):
        model.train(); acc = {}
        if stream: batches = data.train_batches(tr, a.bs, int(getattr(a, "stream_groups", 0) or 0))
        else: perm = train_epoch_indices(tr, data.row_os); batches = (perm[i:i + a.bs] for i in range(0, len(perm), a.bs))      # sans --oversample : exactement np.random.permutation(tr) (comportement historique)
        for idx in batches:
            idx = np.sort(idx); L = losses(idx, True); loss = sum(v for v in L.values()); opt.zero_grad(set_to_none=True); loss.backward(); nn.utils.clip_grad_norm_(params, 1.0); opt.step(); steps_done += 1
            if ema is not None:
                with torch.no_grad():
                    for k, v in model.state_dict().items():
                        if v.is_floating_point(): ema[k].mul_(a.ema).add_(v.detach(), alpha=1 - a.ema)
                        else: ema[k].copy_(v)
            for k, v in L.items(): acc.setdefault(k, []).append(v.item())
            if a.steps and steps_done >= a.steps: break
        raw = None
        if ema is not None: raw = {k: v.detach().clone() for k, v in model.state_dict().items()}; model.load_state_dict(ema)       # validation/sauvegarde sur les poids MOYENNES
        model.eval(); vacc = {}; vg = []
        with torch.no_grad():
            for idx in (data.val_batches(a.bs) if stream else (data.va[i:i + a.bs] for i in range(0, len(data.va), a.bs))):
                L = losses(np.sort(idx), False)
                for k, v in L.items(): vacc.setdefault(k, []).append(v.item())
                if getattr(losses, "stash", None): g = losses.stash; vg = [x + y for x, y in zip(vg, g)] if vg else list(g); losses.stash = None
        vglob = (-vg[0] / vg[1]) if (vg and vg[1] > 1e-9) else None; vunif = (-vg[2] / max(vg[3], 1)) if vg else None            # STR-025 : denominateur nul => perte ponderee INDISPONIBLE (jamais 0)                # perte GLOBALE ponderee et NLL non ponderee (comparables entre ponderations)
        if vg and vglob is None: print(f"ATTENTION epoque {ep} : aucun poids de validation > 0 : perte ponderee indisponible ; selection sur la NLL uniforme {vunif:.4f}", flush=True)
        _bc = float(vglob if vglob is not None else (vunif if vunif is not None else np.mean(vacc.get("bc", [0.0]))))
        if a.select == "bc": vtot = _bc                          # objectif de politique : perte GLOBALE (STR-018), plus la moyenne naive des lots
        elif a.select == "dyn": vtot = float(np.mean(vacc["wm_fut"])) + float(np.mean(vacc["wm_ret"]))                  # dynamique (hors tete victoire)
        else: vtot = sum((_bc if k == "bc" else float(np.mean(v))) for k, v in vacc.items())          # `total` : le terme BC utilise l'agregat GLOBAL (plus la moyenne naive des lots)
        if vtot < best["val"]: best.update(val=vtot, epoch=ep, state={k: v.detach().cpu().clone() for k, v in model.state_dict().items()}, wh=({k: v.detach().cpu().clone() for k, v in wh.state_dict().items()} if a.method in ("ssl", "both") else None))
        if vtot <= best["val"] and best["epoch"] == ep:                              # SAUVEGARDE a chaque amelioration (un redemarrage de la session ne perd plus la meilleure epoque)
            _o = pathlib.Path(a.out); _o.mkdir(parents=True, exist_ok=True); ckpt.save(str(_o / "ckpt_latest.pt"), {"model": model.state_dict(), "arch": model.arch, "update": 0, "env_steps": 0, "t_total": time.time() - t0, "stage": 0, "cur_log": [], "pretrain": {"partial": True, "best_epoch": ep, "val": vtot}, **({"wh": wh.state_dict()} if a.method in ("ssl", "both") else {})}, keep=0)
        if a.save_every_epoch:
            _o = pathlib.Path(a.out); _o.mkdir(parents=True, exist_ok=True); ckpt.save(str(_o / f"ckpt_e{ep:02d}.pt"), {"model": model.state_dict(), "arch": model.arch, "update": 0, "env_steps": 0, "t_total": time.time() - t0, "stage": 0, "cur_log": [], "pretrain": {"epoch": ep, "val": vtot, "wh_encodeur_ema": bool(a.ema)}, **({"wh": wh.state_dict()} if a.method in ("ssl", "both") else {})}, keep=0)
        if raw is not None: model.load_state_dict(raw); model.train()
        rec = {"epoch": ep, "steps": steps_done, "val_total": vtot, **{"train_" + k: float(np.mean(v)) for k, v in acc.items()}, **{"val_" + k: float(np.mean(v)) for k, v in vacc.items()}, "val_bc_global": vglob, "val_nll_uniforme": vunif}; hist.append(rec); print({k: (round(v, 4) if isinstance(v, (int, float)) else v) for k, v in rec.items()}, flush=True)
        if getattr(a, "resume", False):                                                # point de reprise (ecriture atomique) : un redemarrage du conteneur ne perd plus que l'epoque en cours
            _rp.parent.mkdir(parents=True, exist_ok=True); _tmp = _rp.with_suffix(".tmp")
            torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "wh": wh.state_dict(), "ema": ema, "best": best, "hist": hist, "steps_done": steps_done, "epoch": ep,
                        "stream_queue": data.queue if stream else None, "np_rng": np.random.get_state(), "torch_rng": torch.get_rng_state()}, _tmp); os.replace(_tmp, _rp)
        if a.steps and steps_done >= a.steps: break
        if patience_stop(ep, best["epoch"], a.patience): print(f"arret anticipe : pas d'amelioration de la validation depuis {a.patience} epoques (meilleure : epoque {best['epoch']})", flush=True); break
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if best["state"] is not None: model.load_state_dict(best["state"]); print(f"checkpoint retenu = MEILLEURE validation : epoque {best['epoch']} (val_total={best['val']:.4f}) ; derniere epoque={ep}", flush=True)
    ckpt.save(str(out / "ckpt_latest.pt"), {"model": model.state_dict(), "arch": model.arch, "update": 0, "env_steps": 0, "t_total": time.time() - t0, "stage": 0, "cur_log": [], "pretrain": {"method": a.method, "best_epoch": best["epoch"], "best_val": best["val"], "hist": hist, "n_train": int(len(tr)), "loser_weight": a.loser_weight}, **({"wh": best["wh"]} if best.get("wh") else ({"wh": wh.state_dict()} if a.method in ("ssl", "both") else {}))}, keep=0)
    json.dump({"method": a.method, "hist": hist, "seconds": round(time.time() - t0), "data": a.data, "n_train_decisions": int(len(tr)), "val_eps_sha256": data.val_eps_sha256, "n_val_decisions": int(len(data.va)), "oversample": oversample, "spawn_group_loss": bool(a.spawn_group_loss), "spawn_group_tol": a.spawn_group_tol, "n_outcome_unknown": _nu, "shards_dupliques": [p for p, _ in data.info["duplicates"]]}, open(out / "pretrain_report.json", "w"), indent=1); print("checkpoint:", out / "ckpt_latest.pt")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--method", choices=["bc", "ssl", "both"], required=True); ap.add_argument("--data", default="data/demos_v2/shard_*.npz"); ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=8); ap.add_argument("--bs", type=int, default=256); ap.add_argument("--lr", type=float, default=3e-4); ap.add_argument("--loser-weight", type=float, default=0.0); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--select", choices=["total", "bc", "dyn"], default="total"); ap.add_argument("--d-model", type=int, default=0); ap.add_argument("--layers", type=int, default=0); ap.add_argument("--heads", type=int, default=0); ap.add_argument("--ff", type=int, default=0); ap.add_argument("--wm-win-weight", type=float, default=1.0); ap.add_argument("--allow-unknown-provenance", action="store_true", help="STR-024 : autorise SSL/both sur des shards sans schema 2 (provenance comportementale inconnue)"); ap.add_argument("--dagger-uniform", action="store_true", help="STR-017 : les decisions dont l'action EXECUTEE venait de l'eleve/du bruit (champ `src` > 0 des collectes recentes) ne sont PAS ponderees par l'issue de la partie (elles portent des labels experts sur des etats de recuperation)"); ap.add_argument("--ema", type=float, default=0.0, help="moyenne exponentielle des POIDS (ex. 0,999) : stabilise les checkpoints (variabilite constatee entre epoques voisines) ; la validation et les sauvegardes utilisent les poids moyennes"); ap.add_argument("--save-every-epoch", action="store_true", help="sauvegarde ckpt_eNN.pt a CHAQUE epoque (selection ulterieure par la force de jeu)"); ap.add_argument("--resume", action="store_true", help="reprise exacte a la frontiere d epoque depuis <out>/resume.pt (ecrit a chaque fin d epoque)"); ap.add_argument("--patience", type=int, default=0, help="arret anticipe : N epoques sans amelioration de la validation (0 = desactive)"); ap.add_argument("--steps", type=int, default=0, help="nombre TOTAL de pas d'optimisation (comparaison a budget identique)")
    ap.add_argument("--val-frac", type=float, default=0.15, help="part des EPISODES en validation (historique : 0,15)")
    ap.add_argument("--stream-rows", type=int, default=0, help="donnees plus grandes que la RAM : lignes chargees a la fois (~33 ko par ligne) ; 0 = tout en memoire (historique)"); ap.add_argument("--stream-groups", type=int, default=0, help="avec --stream-rows : groupes par epoque (validation, sauvegarde et reprise a chaque epoque) ; 0 = passage complet")
    ap.add_argument("--spawn-group-loss", action="store_true", help="STR-048 : pour les decisions SPAWN, -log somme des probabilites des candidats de MEME part de masse que l'etiquette (au lieu de -log p de la tuile arbitraire du professeur v5) ; exige OFSI_SPAWNFEAT=share ; etats legacy : perte standard")
    ap.add_argument("--spawn-group-tol", type=float, default=0.0, help="tolerance |ecart de part de masse| pour l'equivalence (defaut 0 : egalite des valeurs float16 stockees)")
    ap.add_argument("--oversample", action="append", default=[], metavar="MOTIF=X", help="facteur d'ECHANTILLONNAGE en ENTRAINEMENT des shards dont le nom/chemin correspond au motif fnmatch (ex. 'spawn_*=5') ; la validation n'est jamais dupliquee (remplace les liens symboliques x5)")
    ap.add_argument("--outcome-unknown-shards", action="append", default=[], metavar="MOTIF", help="STR-048 : declare a issue INCONNUE les shards correspondants sans champ outcome_unknown (exclus des pertes victoire/retour/SSL) ; les shards de type collect_spawn sont detectes automatiquement")
    ap.add_argument("--outcome-unknown-weight", type=float, default=None, help="poids BC des decisions a issue inconnue (defaut : inchange, poids perdants car win=0)")
    run(ap.parse_args())
