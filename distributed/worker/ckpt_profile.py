"""Verification AVANT lancement : le profil de la tache (OFSI_OBS / OFSI_N_PLAYERS / OFSI_AGG / OFSI_FRACS / OFSI_SPAWNFEAT) correspond-il a
l'architecture enregistree dans le checkpoint de depart (champ `arch` ecrit par ofsi/rl2/model.py : n_players, agg, n_fracs, spawnfeat, obs) ?

Sans cette verification, ppo2.py plante a l'initialisation (AssertionError de PolicyV2) et la tache est retentee plusieurs fois pour rien.
Bibliotheque standard seulement (le worker n'importe pas torch) : on lit `data.pkl` dans l'archive zip du checkpoint avec un depickleur
RESTREINT qui ne resout AUCUNE classe ni fonction (tenseurs, tableaux numpy... deviennent des objets inertes ; les stockages ne sont jamais lus).
Aucun code du fichier n'est donc execute. Checkpoint illisible, ancien format ou sans `arch` : pas de verification (None), comme PolicyV2."""
import collections, io, pickle, zipfile

MAX_PKL = 64 * 2**20


class ProfileMismatch(Exception):
    """Profil de tache incompatible avec le checkpoint : erreur de CONFIGURATION (classe « config »), jamais retentee a l'identique."""


class _Inert:
    def __new__(cls, *a, **k): return object.__new__(cls)
    def __init__(self, *a, **k): pass
    def __call__(self, *a, **k): return _Inert()
    def __setstate__(self, state): pass
    def __setitem__(self, k, v): pass
    def append(self, x): pass
    def extend(self, x): pass


_SAFE = {("collections", "OrderedDict"): collections.OrderedDict, ("builtins", "set"): set, ("builtins", "frozenset"): frozenset,
         ("builtins", "slice"): slice, ("builtins", "complex"): complex}


class _Unpickler(pickle.Unpickler):
    def find_class(self, module, name): return _SAFE.get((module, name), _Inert)        # rien n'est importe : objet inerte
    def persistent_load(self, pid): return None                                          # stockages des tenseurs : jamais lus


def read_arch(path):
    """`arch` du checkpoint (dict) ou None si indeterminable."""
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.endswith("/data.pkl") or n == "data.pkl"]
            if not names: return None
            info = z.getinfo(sorted(names, key=len)[0])
            if info.file_size > MAX_PKL: return None
            payload = _Unpickler(io.BytesIO(z.read(info))).load()
    except Exception: return None
    arch = payload.get("arch") if isinstance(payload, dict) else None
    return dict(arch) if isinstance(arch, dict) else None


def expected(env):
    """Profil que le processus aura avec cet environnement (memes regles et valeurs par defaut que ofsi/rl2/space.py)."""
    obs = env.get("OFSI_OBS", "v2")
    try: npl = int(env.get("OFSI_N_PLAYERS") or (64 if obs in ("v3", "v4") else 24))
    except ValueError: npl = None
    return {"obs": obs, "n_players": npl, "agg": obs in ("v3", "v4") or env.get("OFSI_AGG") == "1",
            "n_fracs": 24 if env.get("OFSI_FRACS", "v1") == "fine" else 5, "spawnfeat": env.get("OFSI_SPAWNFEAT", "legacy")}


def mismatches(arch, env):
    """Liste de (cle, valeur du checkpoint, valeur du processus, variable a fixer) ; vide = compatible ou non verifiable."""
    if not arch: return []
    e = expected(env); out = []
    if arch.get("obs") == "v4" and e["obs"] != "v4": out.append(("obs", "v4", e["obs"], "OFSI_OBS=v4"))
    if arch.get("obs") != "v4" and e["obs"] == "v4" and arch.get("n_players") is not None: out.append(("obs", "v2/v3", "v4", "OFSI_OBS=" + ("v3" if (arch.get("n_players") or 0) > 24 else "v2")))
    if arch.get("n_players") is not None and arch["n_players"] != e["n_players"]:
        out.append(("n_players", arch["n_players"], e["n_players"], "OFSI_OBS=" + ("v3" if arch["n_players"] > 24 else "v2")))
    if arch.get("agg") is not None and bool(arch["agg"]) != e["agg"]:
        out.append(("agg", bool(arch["agg"]), e["agg"], "OFSI_OBS=v3" if arch["agg"] else "OFSI_OBS=v2"))
    if arch.get("n_fracs") is not None and arch["n_fracs"] != e["n_fracs"]:
        out.append(("n_fracs", arch["n_fracs"], e["n_fracs"], {24: "OFSI_FRACS=fine", 5: "OFSI_FRACS=v1"}.get(arch["n_fracs"], "grille inconnue")))
    if arch.get("spawnfeat") is not None and arch["spawnfeat"] != e["spawnfeat"]:
        out.append(("spawnfeat", arch["spawnfeat"], e["spawnfeat"], f"OFSI_SPAWNFEAT={arch['spawnfeat']}"))
    return out


def check(path, env, what="checkpoint de depart"):
    """Leve ProfileMismatch avec un message explicite si le profil de la tache ne correspond pas au checkpoint. Retourne `arch` (ou None)."""
    arch = read_arch(path); bad = mismatches(arch, env)
    if bad:
        fix = sorted({b[3] for b in bad if "=" in b[3]})
        raise ProfileMismatch(f"profil de la tache incompatible avec le {what} : "
                              + "; ".join(f"{k} checkpoint={a!r} tache={p!r}" for k, a, p, _ in bad)
                              + (f". Ajouter a la tache \"env\": {{{', '.join(repr(x.split('=')[0]).replace(chr(39), chr(34)) + ': ' + repr(x.split('=')[1]).replace(chr(39), chr(34)) for x in fix)}}}" if fix else "")
                              + " (erreur de configuration : la tache n'est pas relancee a l'identique)")
    return arch
