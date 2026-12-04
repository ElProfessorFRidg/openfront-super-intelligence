"""Checkpoints atomiques + somme de controle SHA-256 (ecriture dans un fichier temporaire puis remplacement) et rotation des anciennes copies valides."""
import os, hashlib, glob
import torch


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


DEFAULT_ARCH = {"d": 128, "layers": 4, "heads": 4, "ff": 512}


def arch_from_state(sd, heads=None):
    """Architecture deduite des FORMES du state_dict (checkpoints anterieurs a `arch`). `heads` n'est pas deductible des formes : defaut 4 (valeur de tous les anciens checkpoints)."""
    d = sd["e_self.0.weight"].shape[0]; layers = 1 + max(int(k.split(".")[2]) for k in sd if k.startswith("enc.layers.")); ff = sd["enc.layers.0.linear1.weight"].shape[0]
    npl = int(sd["slot_pl.weight"].shape[0]); agg = int(sd["e_self.0.weight"].shape[1]) > 48
    out = {"d": int(d), "layers": int(layers), "heads": int(heads or DEFAULT_ARCH["heads"]), "ff": int(ff), "n_players": npl, "agg": bool(agg), "n_fracs": int(sd["param_head.2.weight"].shape[0])}
    if "conv_reg.0.weight" in sd:                           # profil v4 (modules ajoutes) : jamais confondu avec v3 meme sans `arch`
        from ofsi.rl2.model import v4_arch
        out.update({"obs": "v4", "grid_ch": 4 + int(sd["conv_x.weight"].shape[1]), "nv": int(sd["conv_x.weight"].shape[1]), "n_naval": int(sd["slot_nav.weight"].shape[0]), "fn": int(sd["e_nav.0.weight"].shape[1])})
        out.update({k: v for k, v in v4_arch().items() if k not in out})
        from ofsi.rl2 import space as S
        if int(sd["type_head.2.weight"].shape[0]) == S.NT_BASE + 1: out["escort"] = S.esc_arch()      # escorte navale (type ajoute) : jamais confondue avec v4 sans escorte
    return out


def build_model(payload, device="cpu"):
    """Construit PolicyV2 avec l'architecture DU CHECKPOINT (champ `arch`, sinon deduite des formes) puis charge les poids. Unique point d'entree pour charger un reseau."""
    from ofsi.rl2.model import PolicyV2
    arch = payload.get("arch") or arch_from_state(payload["model"]); m = PolicyV2(**arch).to(device); m.load_state_dict(payload["model"]); return m


def meta():
    """Provenance du checkpoint (portabilite cloud <-> PC : savoir ou, avec quoi et quand il a ete produit)."""
    import platform, time, subprocess
    try: commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception: commit = ""
    return {"torch": torch.__version__, "cuda": bool(torch.cuda.is_available()), "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu", "platform": platform.platform()[:60], "cpus": __import__("os").cpu_count(), "git": commit, "saved": time.strftime("%Y-%m-%d %H:%M:%S")}


def _replace(src, dst, tries=40):
    """os.replace avec nouvel essai : sous Windows, remplacer un fichier qu'un autre processus lit au meme instant (worker distribue qui envoie le
    checkpoint, antivirus) echoue avec PermissionError (WinError 5/32) ; ailleurs le premier essai reussit toujours. Delai total maximal ~10 s."""
    import time
    for i in range(tries):
        try: return os.replace(src, dst)
        except PermissionError:
            if i == tries - 1: raise
            time.sleep(0.25)


def save(path, payload, keep=3):
    if "model" in payload:                                  # JAMAIS de poids non finis : un modele diverge ne doit pas ecraser un bon checkpoint ni evincer les copies datees
        bad = [k for k, v in payload["model"].items() if v.is_floating_point() and not torch.isfinite(v).all()]
        if bad: raise RuntimeError(f"poids non finis ({len(bad)} tenseurs, ex. {bad[0]}) : checkpoint refuse")
    payload = {**payload, "meta": meta()} if "meta" not in payload else payload
    if "model" in payload and "arch" not in payload: payload = {**payload, "arch": arch_from_state(payload["model"])}
    tmp = path + ".tmp"
    torch.save(payload, tmp)
    digest = sha(tmp)
    _replace(tmp, path)
    with open(path + ".sha256", "w") as f:
        f.write(digest)
    if keep and "update" in payload:                        # copie datee pour retour arriere
        snap = path.replace("_latest.pt", f"_u{payload['update']:06d}.pt")
        if snap != path:
            torch.save(payload, snap)
            with open(snap + ".sha256", "w") as f:
                f.write(sha(snap))
            old = sorted(glob.glob(path.replace("_latest.pt", "_u*.pt")))
            for p in old[:-keep]:
                for q in (p, p + ".sha256"):
                    if os.path.exists(q):
                        os.remove(q)


def load(path, map_location="cpu"):
    if not os.path.exists(path + ".sha256"):
        raise RuntimeError(f"somme de controle absente pour {path}")
    if open(path + ".sha256").read().strip() != sha(path):
        raise RuntimeError(f"checkpoint corrompu (SHA-256 different) : {path}")
    return torch.load(path, map_location=map_location, weights_only=False)
