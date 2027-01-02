"""Chargement LECTURE SEULE d'etats enregistres (shards npz de collecte, ex. data/val_common_v3) et conversion en batch de tenseurs PolicyV2.
Labels derives uniquement de quantites enregistrees (meta des episodes : issue, nombre de decisions) ; aucune heuristique de professeur n'est presentee comme verite."""
import glob, json, os, hashlib
import numpy as np
import torch
from ofsi.rl2 import space as S

KEYS = ("self", "players", "units", "atts", "bank", "grid", "pmask", "umask", "amask", "bmask", "type_mask", "ptr_mask", "ep", "step")


def load_shards(pattern, meta_path=None):
    D = {}; files = sorted(glob.glob(pattern)); assert files, f"aucun shard pour {pattern}"
    for f in files:
        z = np.load(f)
        for k in KEYS: D.setdefault(k, []).append(z[k])
    D = {k: np.concatenate(v) for k, v in D.items()}
    D["_files"] = files
    if meta_path:
        meta = json.load(open(meta_path)); D["_meta"] = {e["ep"]: e for e in meta["episodes"]}
    h = hashlib.sha256()
    for f in files: h.update(os.path.basename(f).encode()); h.update(str(os.path.getsize(f)).encode())
    D["_sig"] = h.hexdigest()[:16]
    return D


def type_masks(D, idx=None):
    tm = D["type_mask"] if idx is None else D["type_mask"][idx]
    return np.unpackbits(tm, axis=1)[:, :S.NT].astype(bool)


def batch(D, idx, device="cpu"):
    """Indices -> dict de tenseurs (masques depaquetes), identique au format de collate()."""
    o = {}
    for k in ("self", "players", "units", "atts", "bank", "grid"): o[k] = torch.from_numpy(D[k][idx].astype(np.float32)).to(device)
    for k, n in (("pmask", S.N_PLAYERS), ("umask", S.N_UNITS), ("amask", S.N_ATT), ("bmask", S.NB), ("type_mask", S.NT)):
        o[k] = torch.from_numpy(np.unpackbits(D[k][idx], axis=1)[:, :n].astype(bool)).to(device)
    o["ptr_mask"] = torch.from_numpy(np.unpackbits(D["ptr_mask"][idx], axis=1)[:, :S.NT * S.NB].reshape(len(idx), S.NT, S.NB).astype(bool)).to(device)
    return o


def single(o_np):
    """Observation numpy unique (sortie de build_obs) -> batch de 1."""
    from ofsi.rl2.model import collate
    return collate([o_np], "cpu")


def labels(D, idx, horizons=(20,)):
    """Labels par etat : carte, episode, issue ; dead_within_H = l'episode finit par la mort de l'agent ET il reste <= H decisions (quantite enregistree, future : NON
    disponible pour la politique, utilisee seulement comme cible de sonde). threat = troupes entrantes / troupes max (ENTREE de l'observation : cible de controle)."""
    meta = D.get("_meta", {}); out = {"map": [], "ep": [], "end": [], "remaining": []}
    for i in idx:
        e = meta.get(int(D["ep"][i]), {}); out["map"].append(e.get("map", "?")); out["ep"].append(int(D["ep"][i])); out["end"].append(e.get("end", "?"))
        out["remaining"].append(int(e.get("steps", -1)) - int(D["step"][i]) if e else -1)
    out = {k: np.array(v) for k, v in out.items()}
    for H in horizons: out[f"dead_within_{H}"] = ((out["end"] == "dead") & (out["remaining"] >= 0) & (out["remaining"] <= H)).astype(np.int64)
    out["threat"] = D["self"][idx, 17].astype(np.float32)          # inc / maxTroops (space.build_obs, sv[17])
    out["troop_ratio"] = D["self"][idx, 2].astype(np.float32)      # troops / maxTroops (sv[2])
    return out


def raw_features(D, idx):
    """Baseline « entrees brutes » : vecteur self complet + resume des jetons attaques + moyenne/max des jetons joueurs presents + moyenne des 4 canaux de grille."""
    sv = D["self"][idx].astype(np.float32); at = D["atts"][idx].astype(np.float32).reshape(len(idx), -1)
    pm = np.unpackbits(D["pmask"][idx], axis=1)[:, :S.N_PLAYERS].astype(np.float32)[:, :, None]; pl = D["players"][idx].astype(np.float32)
    pmean = (pl * pm).sum(1) / np.maximum(1, pm.sum(1)); pmax = np.where(pm > 0, pl, -1).max(1)
    g = D["grid"][idx].astype(np.float32).mean((2, 3))
    return np.concatenate([sv, at, pmean, pmax, g], 1)
