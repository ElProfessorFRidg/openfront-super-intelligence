"""Strategy Studio : variantes DECLARATIVES et versionnees du professeur heuristique + scenarios d'evaluation (categorie 08 de la feuille de route).

Principes :
- Une variante est un objet JSON plat de parametres (jamais de code) : base du professeur (v2/v3/v4/v5) + reglages existants de cette base
  + quelques regles optionnelles ajoutees ici (« extras » : choix de spawn, finir un petit voisin, cible des invasions navales). Extras absents = base EXACTE.
- Ce qui est REGLE / CONTRAINTE / RECOMPENSE (ce module, heuristique) est separe des POIDS NEURONAUX : une variante n'a aucun poids ; la recompense
  de l'environnement n'est pas modifiable ici (`recompense.modifiee` doit valoir false : un professeur ne s'entraine pas).
- Ce que le moteur / l'espace d'actions ne permettent PAS est REFUSE explicitement (ex. plusieurs fronts simultanes : un seul ATTACK_PLAYER par decision).
- Un scenario ne contient que ce que `env2.Session.start` / `eval2.py` acceptent reellement (carte, difficulte, bots, nations, budget de decisions, graines) ;
  le seul handicap initial disponible est le choix de spawn impose (« smallest » / « random »), MARQUE artificiel. Pas de troupes/or initiaux modifiables
  (`overrides` du moteur est reserve aux tests, interdit en evaluation)."""
import json, hashlib, pathlib, random, re
import numpy as np
from ofsi.rl2 import space as S

T = S.T
ROOT = pathlib.Path(__file__).resolve().parents[2]
VARIANTS_FILE = pathlib.Path(__file__).with_name("strategy_variants.json")
FORMAT = "ofsi.strategy_variants/1"

# ---------------------------------------------------------------- schema des parametres (type, bornes) par base
_B = ("bool",); _F = lambda lo, hi: ("float", lo, hi); _I = lambda lo, hi: ("int", lo, hi); _E = lambda *v: ("enum",) + v
V2 = {"ratio": _F(1.0, 5.0), "naval": _B, "diplomacy": _B, "nuke": _B, "city_per_tiles": _I(500, 20000), "reserve": _F(0.0, 0.9),
      "send": _I(0, len(S.FRACS) - 1), "expand": _I(0, len(S.FRACS) - 1), "defend": _F(0.05, 5.0), "ally_mode": _E("none", "threats", "all"), "ally_ratio": _F(0.1, 5.0)}
V3_RULES = ("sam", "warship", "hbomb", "cancel", "embargo", "extend", "break", "target", "emoji", "donate")
V4_PROFILES = ("none", "defender", "naval", "diplomat", "nuclear", "economist")
SCHEMA = {
    "v2": V2,
    "v3": {**V2, "rules": ("csv", V3_RULES)},
    "v4": {**V2, "mods": _E(*V4_PROFILES)},
    "v5": {**V2, "neutral_mode": _E("fixed", "dyn"), "player_mode": _E("fixed", "dyn"), "boat_mode": _E("fixed", "dyn"), "def_mult": _F(0.5, 5.0), "floor_frac": _F(0.0, 0.9)},
}
EXTRAS = {"spawn": _E("largest", "random", "smallest"), "finish_small_tiles": _F(0.0, 1.0), "finish_small_ratio": _F(1.0, 5.0),
          "boat_target": _E("base", "largest_landmass", "weakest_owner")}
META = {"studio", "variant", "variant_version"}                     # cles de tracabilite, sans effet sur le jeu
# Demandes impossibles avec le moteur / l'espace d'actions actuels : refusees avec la raison (jamais ignorees en silence).
UNSUPPORTED = {
    "fronts": "plusieurs fronts simultanes : l'espace d'actions n'autorise qu'UN ATTACK_PLAYER par decision (M_SUB=3, types sans doublon)",
    "multi_front": "idem 'fronts'",
    "troupes_initiales": "le moteur n'expose pas de troupes initiales reglables hors `overrides` (reserve aux tests)",
    "or_initial": "idem : or initial non reglable en evaluation",
    "overrides": "`overrides` du moteur (infiniteGold, instantBuild...) interdit en entrainement/evaluation",
    "reward": "la recompense n'est pas un parametre du professeur",
    "weights": "aucun poids neuronal dans une variante du professeur",
}
SPAWN_ARTIFICIAL = {"random", "smallest"}


def _check(k, spec, v):
    kind = spec[0]
    if kind == "bool":
        if type(v) is not bool: raise ValueError(f"{k} : booleen attendu")
    elif kind in ("float", "int"):
        if type(v) is bool or not isinstance(v, (int, float)) or (kind == "int" and not float(v).is_integer()): raise ValueError(f"{k} : nombre {kind} attendu")
        if not spec[1] <= v <= spec[2]: raise ValueError(f"{k} = {v} hors bornes [{spec[1]}, {spec[2]}]")
    elif kind == "enum":
        if v not in spec[1:]: raise ValueError(f"{k} = {v!r} : valeurs permises {list(spec[1:])}")
    elif kind == "csv":
        if not isinstance(v, str): raise ValueError(f"{k} : liste separee par des virgules attendue")
        bad = [x for x in v.split(",") if x and x not in spec[1]]
        if bad: raise ValueError(f"{k} : regles inconnues {bad}")


def validate_params(p):
    """Parametres plats d'un professeur Studio -> copie normalisee ; leve ValueError (message francais) sur toute cle inconnue/hors bornes/non supportee."""
    if not isinstance(p, dict): raise ValueError("parametres : objet attendu")
    base = p.get("studio", "v2")
    if base not in SCHEMA: raise ValueError(f"base de professeur inconnue {base!r} (permises : {sorted(SCHEMA)})")
    allowed = {**SCHEMA[base], **EXTRAS}; out = {}
    for k, v in p.items():
        if k in UNSUPPORTED: raise ValueError(f"non supporte : {k} — {UNSUPPORTED[k]}")
        if k in META:
            if k != "studio" and not (isinstance(v, str) and re.fullmatch(r"[\w.-]{1,60}", v)): raise ValueError(f"{k} invalide")
            out[k] = v; continue
        if k not in allowed: raise ValueError(f"parametre inconnu pour la base {base} : {k}")
        _check(k, allowed[k], v); out[k] = int(v) if allowed[k][0] == "int" else v
    if out.get("finish_small_tiles", 0) == 0 and "finish_small_ratio" in out: raise ValueError("finish_small_ratio sans finish_small_tiles > 0")
    dfl = defaults(base)                                             # forme NORMALE : une valeur egale au defaut de la base est retiree (meme comportement -> meme empreinte)
    out = {k: v for k, v in out.items() if k in META or k not in dfl or dfl[k] != v}
    out["studio"] = base
    return out


def defaults(base):
    """Valeurs par defaut EFFECTIVES de chaque parametre pour une base (signature des classes + setdefault ally_mode='threats' de v3/v5)."""
    import inspect
    from ofsi.rl2.teacher_v2 import TeacherV2
    d = {k: p.default for k, p in inspect.signature(TeacherV2.__init__).parameters.items() if k in V2}
    if base in ("v3", "v5"): d["ally_mode"] = "threats"
    if base == "v3": d["rules"] = ",".join(V3_RULES)
    if base == "v4": d["mods"] = "none"
    if base == "v5": d.update(neutral_mode="dyn", player_mode="dyn", boat_mode="dyn", def_mult=1.3, floor_frac=0.15)
    return {**d, "spawn": "largest", "boat_target": "base", "finish_small_tiles": 0.0}


def artificial(p):
    """Elements artificiels d'un jeu de parametres (a afficher : ne refletent pas une partie naturelle)."""
    return ["spawn impose : " + p["spawn"]] if p.get("spawn") in SPAWN_ARTIFICIAL else []


# ---------------------------------------------------------------- fichier versionne des variantes
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
VAR_KEYS = {"id", "version", "titre", "hypothese", "statut", "regles", "recompense", "poids_neuronaux", "limites"}
STATUTS = ("reference", "hypothese")


def canon_hash(obj): return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()[:16]


def validate_variant(v):
    if not isinstance(v, dict): raise ValueError("variante : objet attendu")
    extra = set(v) - VAR_KEYS; miss = {"id", "version", "titre", "hypothese", "statut", "regles", "recompense", "poids_neuronaux"} - set(v)
    if extra: raise ValueError(f"variante {v.get('id')} : cles inconnues {sorted(extra)}")
    if miss: raise ValueError(f"variante {v.get('id')} : cles manquantes {sorted(miss)}")
    if not re.fullmatch(r"[a-z0-9_]{2,40}", str(v["id"])): raise ValueError(f"identifiant invalide {v['id']!r}")
    if not _SEMVER.match(str(v["version"])): raise ValueError(f"{v['id']} : version semver attendue (ex. 1.0.0)")
    if v["statut"] not in STATUTS: raise ValueError(f"{v['id']} : statut {v['statut']!r} (permis : {STATUTS} ; « confirme » n'existe pas ici : un resultat se constate dans les evaluations)")
    for k in ("titre", "hypothese"):
        if not isinstance(v[k], str) or not 3 <= len(v[k]) <= 400: raise ValueError(f"{v['id']} : {k} (3-400 caracteres)")
    if v["recompense"] != {"id": "env2_default", "modifiee": False}: raise ValueError(f"{v['id']} : recompense doit valoir {{'id':'env2_default','modifiee':false}} (non modifiable par une variante)")
    if v["poids_neuronaux"] is not None: raise ValueError(f"{v['id']} : poids_neuronaux doit etre null (regles heuristiques uniquement)")
    r = validate_params(v["regles"])
    if any(isinstance(x, str) and len(x) > 80 for x in r.values()): raise ValueError(f"{v['id']} : valeur > 80 caracteres (non transportable vers un worker)")
    return {**v, "regles": r, "hash": canon_hash({k: v[k] for k in ("id", "version", "regles", "recompense", "poids_neuronaux")})}


def load_variants(path=VARIANTS_FILE):
    d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if d.get("format") != FORMAT: raise ValueError(f"format inattendu {d.get('format')!r}")
    out, seen = [], set()
    for v in d["variants"]:
        vv = validate_variant(v); key = (vv["id"], vv["version"])
        if key in seen: raise ValueError(f"variante en double {key}")
        seen.add(key); out.append(vv)
    if not any(v["statut"] == "reference" for v in out): raise ValueError("aucune variante de reference")
    return out


def variant_params(v):
    """Parametres transportes vers eval2 (--agent-params) : regles + tracabilite (id, version)."""
    return {**v["regles"], "variant": v["id"], "variant_version": v["version"]}


# ---------------------------------------------------------------- professeur Studio
class StudioTeacher:
    """Enveloppe : professeur de base inchange + extras optionnels. Sans extras, les actions sont EXACTEMENT celles de la base."""
    def __init__(self, seed=0, **params):
        p = validate_params(params); self.params = p; base = p["studio"]
        kw = {k: v for k, v in p.items() if k in SCHEMA[base]}
        if base == "v2":
            from ofsi.rl2.teacher_v2 import TeacherV2 as C
        elif base == "v3":
            from ofsi.rl2.teacher_v3 import TeacherV3 as C
            if "rules" in kw: kw["rules"] = tuple(x for x in kw["rules"].split(",") if x)
        elif base == "v4":
            from ofsi.rl2.teacher_v4 import TeacherV4 as C
        else:
            from ofsi.rl2.teacher_v5 import TeacherV5 as C
        self.base = C(seed=seed, **kw); self.name = f"studio_{base}"; self.rng = random.Random(seed * 7919 + 17)
        self.spawn = p.get("spawn", "largest"); self.fst = float(p.get("finish_small_tiles", 0.0)); self.fsr = float(p.get("finish_small_ratio", 1.5)); self.boat = p.get("boat_target", "base")
        self.stats = {"spawn_override": 0, "finish_small": 0, "boat_retarget": 0}

    def act(self, obs, st, costs, cands):
        out = list(self.base.act(obs, st, costs, cands)); tm = obs["type_mask"]
        if st.get("spawnPhase"):
            if self.spawn != "largest" and out and out[0][0] == T["SPAWN"]:
                sl = np.flatnonzero(obs["ptr_mask"][T["SPAWN"]]); sp = cands["spawn"]; o = S.OFF["spawn"][0]
                if len(sl):
                    j = int(self.rng.choice(list(sl))) if self.spawn == "random" else int(min(sl, key=lambda j: (sp[j - o][2], self.rng.random())))
                    out = [(T["SPAWN"], j, 0)]; self.stats["spawn_override"] += 1
            return out
        if "self" not in st: return out
        s = st["self"]; troops, mx = s["troops"], max(1, s["maxTroops"]); pl = st["players"]; po = S.OFF["players"][0]
        # Finir un petit voisin : cible prioritaire si son territoire <= fst x le mien et mes troupes hors reserve > fsr x les siennes
        if self.fst > 0 and tm[T["ATTACK_PLAYER"]]:
            avail = troops - getattr(self.base, "reserve", 0.3) * mx
            sl = [j for j in np.flatnonzero(obs["ptr_mask"][T["ATTACK_PLAYER"]]) if not pl[j - po].get("allied") and pl[j - po]["tiles"] <= self.fst * s["tiles"] and avail > self.fsr * pl[j - po]["troops"]]
            if sl:
                j = int(min(sl, key=lambda j: pl[j - po]["tiles"])); send = getattr(self.base, "send", 3); types = [a[0] for a in out]
                if T["ATTACK_PLAYER"] in types: i = types.index(T["ATTACK_PLAYER"]); out[i] = (out[i][0], j, out[i][2])
                elif T["ATTACK_NEUTRAL"] in types: out[types.index(T["ATTACK_NEUTRAL"])] = (T["ATTACK_PLAYER"], j, send)
                elif len(out) < S.M_SUB: out.append((T["ATTACK_PLAYER"], j, send))
                else: j = None
                if j is not None: self.stats["finish_small"] += 1
        # Cible des invasions navales (ne cree pas de bateau : ne change que la destination choisie par la base)
        types = [a[0] for a in out]
        if self.boat != "base" and T["BOAT"] in types and cands.get("boat"):
            bo = S.OFF["boat"][0]; bc = cands["boat"]; ok = [j for j in np.flatnonzero(obs["ptr_mask"][T["BOAT"]]) if bc[j - bo]["owner"] is None or bc[j - bo]["ownerTroops"] < 0.8 * troops]
            if ok:
                key = (lambda j: (-bc[j - bo]["landmassSize"], bc[j - bo]["owner"] is not None)) if self.boat == "largest_landmass" else (lambda j: (bc[j - bo]["owner"] is None, bc[j - bo]["ownerTroops"]))
                i = types.index(T["BOAT"]); j = int(min(ok, key=key))
                if j != out[i][1]: out[i] = (out[i][0], j, out[i][2]); self.stats["boat_retarget"] += 1
        return out


# ---------------------------------------------------------------- scenarios
DIFFS = ("Easy", "Medium", "Hard", "Impossible")
PRIORITY_MAPS = ("World", "World4000", "Europe", "NorthAmerica", "SouthAmerica", "Asia", "Africa")
_FALLBACK_MAPS = ("Africa", "AmazonRiver", "Asia", "BeringStrait", "BlackSea", "BosphorusStraits", "Caucasus", "DanishStraits", "Europe", "Iceland", "MississippiRiver",
                  "NorthAmerica", "Oceania", "Onion", "Pangaea", "SouthAmerica", "World", "World4000")
SCEN_KEYS = {"id", "version", "titre", "cartes", "difficultes", "bots", "nations", "parties_par_config", "budget_decisions", "handicap"}


def engine_maps():
    """Cles GameMapType du moteur installe (Maps.gen.ts) ; liste de repli figee si le moteur est absent."""
    for base in (ROOT, pathlib.Path(__import__("os").environ.get("OFSI_ENGINE_ROOT", "/nonexistent"))):
        f = base / "vendor/openfront-engine/packages/engine-api/src/game/Maps.gen.ts"
        if f.exists():
            m = re.search(r"export enum GameMapType \{(.*?)\n\}", f.read_text(encoding="utf-8"), re.S)
            if m: return tuple(re.findall(r"^\s*([A-Za-z0-9]+)\s*=", m.group(1), re.M)), "moteur"
    return _FALLBACK_MAPS, "repli"


def validate_scenario(sc):
    """Scenario -> {params eval2, agent_extra (applique aux DEUX agents), artificiel[], avertissements[]}. ValueError sur tout champ non supporte."""
    if not isinstance(sc, dict): raise ValueError("scenario : objet attendu")
    for k in sc:
        if k in UNSUPPORTED: raise ValueError(f"non supporte : {k} — {UNSUPPORTED[k]}")
    extra = set(sc) - SCEN_KEYS
    if extra: raise ValueError(f"scenario : champs non supportes par l'environnement {sorted(extra)}")
    maps, src = engine_maps(); cartes = sc.get("cartes") or []
    if not isinstance(cartes, list) or not 1 <= len(cartes) <= 6: raise ValueError("cartes : 1 a 6 cartes")
    bad = [m for m in cartes if m not in maps]
    if bad: raise ValueError(f"cartes inconnues du moteur ({src}) : {bad}")
    diffs = sc.get("difficultes") or ["Easy"]
    if not isinstance(diffs, list) or not diffs or any(d not in DIFFS for d in diffs) or len(set(diffs)) != len(diffs): raise ValueError(f"difficultes parmi {DIFFS}")
    bots = sc.get("bots") or [8]
    if not isinstance(bots, list) or not 1 <= len(bots) <= 4 or any(type(b) is not int or not 0 <= b <= 400 for b in bots): raise ValueError("bots : 1 a 4 entiers dans [0, 400]")
    nations = sc.get("nations", "default")
    if nations not in ("default", "disabled"): raise ValueError("nations : 'default' ou 'disabled'")
    per = sc.get("parties_par_config", 1)
    if type(per) is not int or not 1 <= per <= 8: raise ValueError("parties_par_config : entier 1..8")
    budget = sc.get("budget_decisions", 1500)
    if type(budget) is not int or not 50 <= budget <= 1500: raise ValueError("budget_decisions : entier 50..1500 (decisions de 20 ticks)")
    hand = sc.get("handicap") or {}
    if not isinstance(hand, dict) or set(hand) - {"spawn"}: raise ValueError("handicap : seul {'spawn': 'smallest'|'random'} est supporte (pas de troupes/or initiaux)")
    if hand and hand.get("spawn") not in SPAWN_ARTIFICIAL: raise ValueError("handicap.spawn : 'smallest' ou 'random'")
    art = (["handicap ARTIFICIEL : spawn impose " + hand["spawn"]] if hand else []) + (["budget REDUIT : " + str(budget) + " decisions (temps limite = defaite)"] if budget < 1500 else [])
    warn = []
    if not set(cartes) & set(PRIORITY_MAPS): warn.append("aucune grande carte officielle prioritaire : resultat non transposable a World/Europe...")
    if max(bots) < 100: warn.append(f"{max(bots)} bots max : loin d'un lobby public (400 bots) ; resultat non representatif")
    n = len(cartes) * len(diffs) * per
    params = {"maps": ",".join(cartes), "difficulties": ",".join(diffs), "bots": ",".join(map(str, bots)), "per": per, "max_steps": budget}
    if nations != "default": params["nations"] = nations
    return {"params": params, "agent_extra": dict(hand), "artificiel": art, "avertissements": warn, "parties": n, "cartes_source": src}


BASE_PROTOCOL = {"maps": "train+heldout", "difficulties": "Easy,Medium", "bots": "8,12", "per": 1, "max_steps": 1500}      # protocole de base d'eval2 (controle d'oubli/regression)
