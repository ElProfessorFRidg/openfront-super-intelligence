"""Registre VERSIONNE des entrees d'observation existantes (STR-091 §5.2, lot J2.0 / premier lot de code J2.2-C01). OPT-IN, LECTURE SEULE.

Ce module n'est importe par AUCUN chemin existant (env2, model, ppo2, pretrain, eval_*) : sans appel explicite, aucun comportement ne change.
Il DECRIT le contrat reel (pas celui, propose, de STR-091 §3.1) :
  - les cles et formes produites par ofsi/rl2/space.py build_obs (profils v2/v3/v4, escorte), env2.py et spawn_view.py (sv5) ;
  - l'ordre des canaux des trames (grille v3 4x32x32 = adapter/daemon.mts grid2 ; V4_CH = adapter/views4.mts ; RCH sv5 = adapter/spawnview.mts) ;
  - un hash canonique du registre, a comparer entre collecte, entrainement, evaluation et inference.
Fournit :
  registry()                 -> dict canonique du profil du PROCESSUS (variables OFSI_OBS, OFSI_ESCORT, OFSI_SPAWNVIEW, OFSI_FRACS, OFSI_SPAWNFEAT)
  registry_hash(reg)         -> sha256 du JSON canonique
  ts_crosscheck(root)        -> ecarts entre les constantes Python et les constantes TypeScript de l'adaptateur (lecture statique des .mts, sans moteur)
  validate_obs(obs, reg)     -> liste d'erreurs (cles, formes, dtypes, valeurs finies, bornes des trames, coherence des masques)
  to_manifest(obs, reg, ...) -> (manifeste JSON, {data_ref: octets}) : buffers little-endian C-contigus, pas de grilles serialisees en texte
  from_manifest(man, bufs)   -> obs reconstruite (verifie schema + validation croisee AVANT de reconstruire)
  validate_manifest(man, ...)-> erreurs JSON Schema (sous-ensemble Draft 2020-12, sans dependance) + validation croisee (IDs, references, tailles, ordre des canaux, versions)
  check_ckpt_arch(arch, reg) -> ecarts entre le champ `arch` d'un checkpoint et le profil du registre (refuse au lieu de permuter)
Aucune de ces fonctions n'appelle le moteur."""
import hashlib, json, math, os, pathlib, re, sys
import numpy as np

from ofsi.rl2 import space as S
from ofsi.rl2 import spawn_view as SV

REGISTRY_VERSION = "ofsi.obsreg/0.1"          # version du FORMAT du registre (pas du profil d'observation)
MANIFEST_VERSION = "ofsi.obsmanifest/0.1"     # version du FORMAT du manifeste
KNOWN_REGISTRY = (REGISTRY_VERSION,)
KNOWN_MANIFEST = (MANIFEST_VERSION,)
ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA_PATH = pathlib.Path(__file__).resolve().parent / "schemas" / "obs_manifest.schema.json"

# grille v3 : adapter/daemon.mts:152-167 (reference) et adapter/fast.mts:127-155 (voie rapide) ; fractions de POINTS ECHANTILLONNES (1 sur 2 en x et y), eau comprise au denominateur
V3_CH = ("v3_land", "v3_mine", "v3_ally", "v3_other")
UNIT_CH = ("my_struct", "hostile_struct", "my_port", "hostile_port", "my_ships", "hostile_warship", "hostile_transport")      # V4_CH 9..15 : comptes log
COORD_CH = ("map_x", "map_y", "scale")                                                                                      # V4_CH 16..18 : coordonnees


def _t(key, shape, dtype, phase="all", src="", channels=None, kind="tensor", bounds=None, note=""):
    d = {"key": key, "shape": [int(x) for x in shape], "dtype": dtype, "phase": phase, "src": src, "kind": kind}
    if channels is not None: d["channels"] = list(channels)
    if bounds is not None: d["bounds"] = list(bounds)
    if note: d["note"] = note
    return d


def profile():
    """Profil d'observation du processus courant (memes variables que space.py / spawn_view.py)."""
    return {"obs": S.OBS_PROFILE, "n_players": S.N_PLAYERS, "agg": bool(S.AGG), "fracs": S.FRAC_PROFILE, "n_fracs": int(len(S.FRACS)), "spawnfeat": S.SPAWNFEAT,
            "escort": bool(S.ESCORT), "spawnview": SV.PROFILE, "spawnview_wait": int(SV.WAIT), "spawnview_prior": bool(SV.PRIOR),
            "maskfix": os.environ.get("OFSI_MASKFIX", "0") == "1"}


def registry():
    """Registre canonique du profil du processus. L'ordre des entrees et des canaux EST le contrat (jamais trie)."""
    p = profile(); grid_ch = list(V3_CH) + (list(S.V4_CH) if S.V4 else [])
    tensors = [
        _t("self", [S.S_DIM], "float32", src="ofsi/rl2/space.py:103-110", note="vecteur propre (48) + agregat des joueurs non listes (8) si agg"),
        _t("players", [S.N_PLAYERS, S.FP], "float32", src="ofsi/rl2/space.py:84-91,111-112", note="jetons joueurs SANS position (tri pertinence adapter/state2.mts)"),
        _t("pmask", [S.N_PLAYERS], "bool", kind="mask"),
        _t("units", [S.N_UNITS, S.FU], "float32", src="ofsi/rl2/space.py:113-117"),
        _t("umask", [S.N_UNITS], "bool", kind="mask"),
        _t("atts", [S.N_ATT, S.FA], "float32", src="ofsi/rl2/space.py:118-120", note="attaquant ANONYME (from jete)"),
        _t("amask", [S.N_ATT], "bool", kind="mask"),
        _t("bank", [S.NB, S.FC], "float32", src="ofsi/rl2/space.py:121-147", note="banque de candidats, domaines a offsets fixes (domains)"),
        _t("bmask", [S.NB], "bool", kind="mask"),
        _t("type_mask", [S.NT], "bool", kind="mask", src="ofsi/rl2/space.py:149-182"),
        _t("ptr_mask", [S.NT, S.NB], "bool", kind="mask"),
        _t("grid", [len(grid_ch), S.G, S.G], "float32", src="ofsi/rl2/env2.py:95-100 + space.py:211" if S.V4 else "ofsi/rl2/env2.py:95-100", channels=grid_ch, kind="raster", bounds=[0.0, 1.0],
           note="v3 : 4 canaux rafraichis tous les 5 pas, NULS en phase d'apparition (env2.py:47,130)" + ("; v4 : +19 canaux V4_CH a chaque pas (views4.mts V1)" if S.V4 else "")),
    ]
    if S.V4:
        tensors += [
            _t("grid_reg", [S.NV, S.G, S.G], "float32", src="adapter/views4.mts:90-91", channels=S.V4_CH, kind="raster", bounds=[0.0, 1.0], note="V2 regionale, carre centre sur la boite de ma frontiere +50 %"),
            _t("grid_loc", [S.NV, S.G, S.G], "float32", src="adapter/views4.mts:93-94 + env2.py:28-36", channels=S.V4_CH, kind="raster", bounds=[0.0, 1.0], note="V3 locale 64x64 tuiles (2 tuiles/cellule)"),
            _t("naval", [S.N_NAV, S.FN], "float32", src="ofsi/rl2/space.py:213-219", note="v4 : present aussi en phase d'apparition, NUL (space.py:157,209-212)"),
            _t("nmask", [S.N_NAV], "bool", kind="mask"),
        ]
    if SV.ON:
        tensors += [
            _t("sv5_cand", [SV.N_SPAWN, SV.FV], "float32", phase="spawn", src="ofsi/rl2/spawn_view.py:65-87", channels=SV.FEATS, kind="table", bounds=[0.0, 1.0]),
            _t("sv5_cmask", [SV.N_SPAWN], "bool", phase="spawn", kind="mask"),
            _t("sv5_map", [SV.NCH, SV.G, SV.G], "float32", phase="spawn", src="adapter/spawnview.mts:181-195 + spawn_view.py:97-105", channels=SV.RCH, kind="raster", bounds=[0.0, 1.0]),
            _t("sv5_glob", [SV.NG], "float32", phase="spawn", src="ofsi/rl2/spawn_view.py:90-94", channels=SV.GLOB, bounds=[0.0, 1.0]),
        ]
    reg = {"registry_version": REGISTRY_VERSION, "profile": p, "types": list(S.TYPES), "no_ptr": sorted(int(i) for i in S.NO_PTR), "uses_param": [bool(x) for x in S.USES_PARAM],
           "fracs": [round(float(x), 8) for x in S.FRACS], "domains": [{"name": n, "offset": S.OFF[n][0], "size": sz} for n, sz in S.DOM], "m_sub": S.M_SUB,
           "tensors": tensors,
           "constants": {"G": S.G, "FC": S.FC, "FP": S.FP, "FU": S.FU, "FA": S.FA, "S_DIM": S.S_DIM, "NB": S.NB, "NT": S.NT, "NB_BASE": S.NB_BASE, "NT_BASE": S.NT_BASE,
                         **({"NV": S.NV, "G1C": S.G1C, "N_NAV": S.N_NAV, "FN": S.FN, "BOATX": [S.BOATX_OFF, S.BOATX]} if S.V4 else {}),
                         **({"sv5_version": SV.VERSION, "R_WIN": list(SV.R_WIN), "G_DEPTH": list(SV.G_DEPTH), "COAST_MAX": SV.COAST_MAX, "GEO_MAX": SV.GEO_MAX} if SV.ON else {})}}
    reg["hash"] = registry_hash(reg)
    return reg


def _canon(x): return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def registry_hash(reg):
    return hashlib.sha256(_canon({k: v for k, v in reg.items() if k != "hash"}).encode()).hexdigest()


# ------------------------------------------------------------------ validation croisee TypeScript <-> Python (statique) ------------------------------------------------------------------
def _ts_array(text, name):
    m = re.search(r"export const " + re.escape(name) + r"\s*=\s*\[(.*?)\]", text, re.S)
    if not m: return None
    body = m.group(1)
    if '"' in body: return tuple(re.findall(r'"([^"]*)"', body))
    return tuple(int(v) for v in re.findall(r"-?\d+", body))


def ts_crosscheck(root=ROOT):
    """Compare les constantes de contrat ecrites des deux cotes (sans executer le TypeScript). Retourne la liste des ecarts (vide = synchronises)."""
    errs = []; root = pathlib.Path(root)
    v4 = (root / "adapter" / "views4.mts").read_text(encoding="utf-8"); sv = (root / "adapter" / "spawnview.mts").read_text(encoding="utf-8")
    if _ts_array(v4, "V4_CH") != tuple(S.V4_CH): errs.append(f"V4_CH : adaptateur {_ts_array(v4, 'V4_CH')} != space.py {S.V4_CH}")
    for name, py in (("RCH", SV.RCH), ("R_WIN", SV.R_WIN), ("G_DEPTH", SV.G_DEPTH)):
        if _ts_array(sv, name) != tuple(py): errs.append(f"{name} : adaptateur {_ts_array(sv, name)} != spawn_view.py {py}")
    m = re.search(r'export const SV5_VERSION\s*=\s*"([^"]+)"', sv)
    if not m or m.group(1) != SV.VERSION: errs.append(f"SV5_VERSION : adaptateur {m.group(1) if m else None} != spawn_view.py {SV.VERSION}")
    for name, py in (("COAST_MAX", SV.COAST_MAX), ("GEO_MAX", SV.GEO_MAX)):
        m = re.search(r"export const " + name + r"\s*=\s*(\d+)", sv)
        if not m or int(m.group(1)) != py: errs.append(f"{name} : adaptateur {m.group(1) if m else None} != spawn_view.py {py}")
    return errs


# ------------------------------------------------------------------ validation d'une observation ------------------------------------------------------------------
def validate_obs(obs, reg=None, phase=None):
    """Erreurs de contrat d'une observation (dict numpy, non batchee). phase : 'spawn' | 'post_spawn' | None (deduite de type_mask[SPAWN])."""
    reg = reg or registry(); errs = []; T = {n: i for i, n in enumerate(reg["types"])}
    if phase is None: phase = "spawn" if ("type_mask" in obs and bool(np.asarray(obs["type_mask"])[T["SPAWN"]])) else "post_spawn"
    want = {t["key"]: t for t in reg["tensors"] if t["phase"] in ("all", phase)}
    allowed = {t["key"] for t in reg["tensors"]}
    for k in obs:
        if k not in allowed: errs.append(f"cle inconnue du registre : {k}")
    for k, t in want.items():
        if k not in obs: errs.append(f"cle manquante : {k}"); continue
        a = np.asarray(obs[k])
        if list(a.shape) != t["shape"]: errs.append(f"{k} : forme {list(a.shape)} != {t['shape']}"); continue
        if t["dtype"] == "bool" and a.dtype != np.bool_: errs.append(f"{k} : dtype {a.dtype} != bool")
        if t["dtype"] == "float32":
            if a.dtype != np.float32: errs.append(f"{k} : dtype {a.dtype} != float32")
            if not np.all(np.isfinite(a)): errs.append(f"{k} : valeurs non finies ({int((~np.isfinite(a)).sum())})")
            elif "bounds" in t:
                lo, hi = t["bounds"]
                if a.size and (a.min() < lo - 1e-6 or a.max() > hi + 1e-6): errs.append(f"{k} : valeurs hors [{lo}, {hi}] (min {a.min():.4g}, max {a.max():.4g})")
    if errs: return errs
    tm, pm, bm = np.asarray(obs["type_mask"]), np.asarray(obs["ptr_mask"]), np.asarray(obs["bmask"])
    if np.any(pm & ~bm[None, :]): errs.append("ptr_mask designe des candidats absents de bmask")
    nop = set(reg["no_ptr"])
    for i, name in enumerate(reg["types"]):
        if i in nop: continue
        if tm[i] and not pm[i].any(): errs.append(f"type {name} autorise sans aucun pointeur legal")
        if pm[i].any() and not tm[i]: errs.append(f"type {name} interdit mais pointeurs legaux non vides")
    if phase == "spawn":
        if tm.sum() != 1 or not tm[T["SPAWN"]]: errs.append("phase d'apparition : seul SPAWN doit etre autorise (STOP masque, space.py:155)")
        if "sv5_cmask" in obs:
            o, sz = next((d["offset"], d["size"]) for d in reg["domains"] if d["name"] == "spawn")
            if np.any(np.asarray(obs["sv5_cmask"])[:sz] & ~bm[o:o + sz][:len(obs["sv5_cmask"])]): errs.append("sv5_cmask designe un candidat absent du domaine spawn")
    for mk, tk in (("pmask", "players"), ("umask", "units"), ("amask", "atts"), ("nmask", "naval")):      # sv5_cand : lignes remplies meme si sv5_cmask est faux (option keep), pas de controle
        if mk in obs and tk in obs:
            pad = ~np.asarray(obs[mk]); tab = np.asarray(obs[tk])
            if pad.any() and np.any(tab[pad] != 0): errs.append(f"{tk} : lignes de remplissage (masque {mk} faux) non nulles")
    return errs


# ------------------------------------------------------------------ JSON Schema (sous-ensemble Draft 2020-12, sans dependance) ------------------------------------------------------------------
_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _is_type(v, ty):
    if ty == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if ty == "number": return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    return isinstance(v, _TYPES[ty])


def schema_errors(inst, sch, path="$", root=None):
    """Mots-cles supportes : type (chaine ou liste), enum, const, properties, required, additionalProperties (bool), items, minItems, maxItems, minimum, maximum,
    exclusiveMinimum, pattern, minLength, $ref (#/$defs/...), anyOf. Tout autre mot-cle leve une erreur (jamais ignore silencieusement)."""
    root = root or sch; errs = []
    known = {"$schema", "$id", "title", "description", "$defs", "type", "enum", "const", "properties", "required", "additionalProperties", "items", "minItems", "maxItems",
             "minimum", "maximum", "exclusiveMinimum", "pattern", "minLength", "$ref", "anyOf"}
    bad = set(sch) - known
    if bad: raise ValueError(f"mot-cle JSON Schema non supporte par le validateur : {sorted(bad)} a {path}")
    if "$ref" in sch:
        ref = sch["$ref"]; assert ref.startswith("#/$defs/"), ref
        return schema_errors(inst, root["$defs"][ref[8:]], path, root)
    if "anyOf" in sch:
        if not any(not schema_errors(inst, s, path, root) for s in sch["anyOf"]): errs.append(f"{path} : aucune alternative anyOf ne convient")
        return errs
    if "type" in sch:
        tys = sch["type"] if isinstance(sch["type"], list) else [sch["type"]]
        if not any(_is_type(inst, t) for t in tys): return [f"{path} : type {type(inst).__name__} != {tys}"]
    if "enum" in sch and inst not in sch["enum"]: errs.append(f"{path} : {inst!r} hors enum {sch['enum']}")
    if "const" in sch and inst != sch["const"]: errs.append(f"{path} : {inst!r} != const {sch['const']!r}")
    if isinstance(inst, str):
        if "pattern" in sch and not re.search(sch["pattern"], inst): errs.append(f"{path} : {inst!r} ne respecte pas {sch['pattern']}")
        if "minLength" in sch and len(inst) < sch["minLength"]: errs.append(f"{path} : chaine trop courte")
    if _is_type(inst, "number"):
        if "minimum" in sch and inst < sch["minimum"]: errs.append(f"{path} : {inst} < {sch['minimum']}")
        if "maximum" in sch and inst > sch["maximum"]: errs.append(f"{path} : {inst} > {sch['maximum']}")
        if "exclusiveMinimum" in sch and inst <= sch["exclusiveMinimum"]: errs.append(f"{path} : {inst} <= {sch['exclusiveMinimum']}")
    if isinstance(inst, list):
        if "minItems" in sch and len(inst) < sch["minItems"]: errs.append(f"{path} : {len(inst)} elements < {sch['minItems']}")
        if "maxItems" in sch and len(inst) > sch["maxItems"]: errs.append(f"{path} : {len(inst)} elements > {sch['maxItems']}")
        if "items" in sch:
            for i, v in enumerate(inst): errs += schema_errors(v, sch["items"], f"{path}[{i}]", root)
    if isinstance(inst, dict):
        for r in sch.get("required", []):
            if r not in inst: errs.append(f"{path} : champ obligatoire absent {r!r}")
        props = sch.get("properties", {})
        for k, v in inst.items():
            if k in props: errs += schema_errors(v, props[k], f"{path}.{k}", root)
            elif sch.get("additionalProperties", True) is False: errs.append(f"{path} : champ non prevu {k!r}")
    return errs


def load_schema(path=SCHEMA_PATH):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ manifeste + buffers ------------------------------------------------------------------
_DT = {"float32": ("<f4", 4), "bool": ("|u1", 1)}


def to_manifest(obs, reg=None, match_id="fixture", tick=0, phase=None, meta=None):
    """Observation -> (manifeste JSON, buffers). Chaque tenseur = un buffer little-endian C-contigu (bool -> uint8 0/1) ; le manifeste porte forme, dtype, ordre des canaux,
    hash du registre et sha256 de chaque buffer. Refuse une observation invalide (aucune serialisation d'un contrat viole)."""
    reg = reg or registry(); errs = validate_obs(obs, reg, phase)
    if errs: raise ValueError("observation invalide : " + " ; ".join(errs[:5]))
    tdesc = {t["key"]: t for t in reg["tensors"]}; bufs = {}; entries = []
    for k in obs:
        t = tdesc[k]; dt, _ = _DT[t["dtype"]]; a = np.ascontiguousarray(np.asarray(obs[k]).astype(dt)); ref = f"{k}.bin"; b = a.tobytes(order="C"); bufs[ref] = b
        e = {"id": k, "shape": t["shape"], "dtype": t["dtype"], "layout": "CHW" if t["kind"] == "raster" else "C", "data_ref": ref, "nbytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "kind": t["kind"]}
        if "channels" in t: e["channels"] = t["channels"]
        entries.append(e)
    man = {"manifest_version": MANIFEST_VERSION, "registry_version": reg["registry_version"], "registry_hash": reg["hash"], "profile": reg["profile"], "match_id": str(match_id), "tick": int(tick),
           "phase": phase or ("spawn" if bool(np.asarray(obs["type_mask"])[reg["types"].index("SPAWN")]) else "post_spawn"), "tensors": entries, "meta": meta or {}}
    return man, bufs


def validate_manifest(man, bufs=None, reg=None, schema=None):
    """JSON Schema puis validation croisee (hors schema) : versions connues, registre identique (hash), IDs uniques, references presentes, tailles = prod(forme) x taille du dtype,
    sha256 des buffers, ordre des canaux identique au registre. Retourne la liste des erreurs."""
    reg = reg or registry(); errs = schema_errors(man, schema or load_schema())
    if errs: return errs
    if man["manifest_version"] not in KNOWN_MANIFEST: errs.append(f"version de manifeste inconnue {man['manifest_version']!r}")
    if man["registry_version"] not in KNOWN_REGISTRY: errs.append(f"version de registre inconnue {man['registry_version']!r}")
    if man["registry_hash"] != reg["hash"]: errs.append(f"registre du manifeste {man['registry_hash'][:12]} != registre du processus {reg['hash'][:12]} (profil {man['profile']} vs {reg['profile']})")
    ids = [e["id"] for e in man["tensors"]]
    if len(ids) != len(set(ids)): errs.append("identifiants de tenseurs dupliques")
    refs = [e["data_ref"] for e in man["tensors"]]
    if len(refs) != len(set(refs)): errs.append("data_ref dupliques")
    tdesc = {t["key"]: t for t in reg["tensors"]}
    for e in man["tensors"]:
        t = tdesc.get(e["id"])
        if t is None: errs.append(f"tenseur {e['id']} absent du registre"); continue
        if e["shape"] != t["shape"]: errs.append(f"{e['id']} : forme {e['shape']} != registre {t['shape']}")
        if e["dtype"] != t["dtype"]: errs.append(f"{e['id']} : dtype {e['dtype']} != registre {t['dtype']}")
        if e.get("channels") != t.get("channels"): errs.append(f"{e['id']} : ordre des canaux different du registre")
        n = int(np.prod(e["shape"])) * _DT[e["dtype"]][1]
        if e["nbytes"] != n: errs.append(f"{e['id']} : nbytes {e['nbytes']} != {n}")
        if bufs is not None:
            b = bufs.get(e["data_ref"])
            if b is None: errs.append(f"{e['id']} : buffer {e['data_ref']} absent"); continue
            if len(b) != n: errs.append(f"{e['id']} : buffer de {len(b)} octets != {n}")
            elif hashlib.sha256(b).hexdigest() != e["sha256"]: errs.append(f"{e['id']} : sha256 du buffer different")
    return errs


def from_manifest(man, bufs, reg=None, schema=None):
    """Manifeste + buffers -> observation. Refuse (ValueError) toute incompatibilite au lieu de reinterpreter les donnees."""
    reg = reg or registry(); errs = validate_manifest(man, bufs, reg, schema)
    if errs: raise ValueError("manifeste refuse : " + " ; ".join(errs[:5]))
    out = {}
    for e in man["tensors"]:
        dt, _ = _DT[e["dtype"]]; a = np.frombuffer(bufs[e["data_ref"]], dtype=dt).reshape(e["shape"])
        out[e["id"]] = a.astype(bool) if e["dtype"] == "bool" else a.astype(np.float32)
    errs = validate_obs(out, reg, man["phase"])
    if errs: raise ValueError("observation reconstruite invalide : " + " ; ".join(errs[:5]))
    return out


def write_manifest(dirpath, man, bufs):
    d = pathlib.Path(dirpath); d.mkdir(parents=True, exist_ok=True)
    (d / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    for ref, b in bufs.items(): (d / ref).write_bytes(b)


def read_manifest(dirpath):
    d = pathlib.Path(dirpath); man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    return man, {e["data_ref"]: (d / e["data_ref"]).read_bytes() for e in man["tensors"] if (d / e["data_ref"]).exists()}


# ------------------------------------------------------------------ checkpoints ------------------------------------------------------------------
def check_ckpt_arch(arch, reg=None):
    """Ecarts entre le champ `arch` d'un checkpoint (ofsi/rl2/model.py:60) et le profil du registre. Les checkpoints actuels ne portent PAS de hash de registre :
    seuls n_players / agg / n_fracs / spawnfeat / obs / escort sont comparables. Champ `obs_registry_hash` (futur) : compare s'il est present."""
    reg = reg or registry(); p = reg["profile"]; errs = []
    obs = arch.get("obs") or ("v3" if arch.get("n_players") == 64 and arch.get("agg") else "v2" if arch.get("n_players") == 24 else None)
    eff = "v3" if p["obs"] in ("v3",) else p["obs"]
    if obs != eff: errs.append(f"profil d'observation du checkpoint {obs!r} != processus {eff!r}")
    for k in ("n_players", "agg", "n_fracs", "spawnfeat"):
        if k in arch and arch[k] != p[k]: errs.append(f"{k} : checkpoint {arch[k]!r} != processus {p[k]!r}")
    if bool(arch.get("escort")) != p["escort"]: errs.append(f"escorte : checkpoint {bool(arch.get('escort'))} != processus {p['escort']}")
    if "obs_registry_hash" in arch and arch["obs_registry_hash"] != reg["hash"]: errs.append("hash de registre du checkpoint != processus")
    return errs


def _main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Registre versionne des entrees d'observation (lecture seule, sans moteur)")
    ap.add_argument("--dump", help="ecrire le registre du profil courant (JSON)")
    ap.add_argument("--check-ts", action="store_true", help="comparer constantes Python / TypeScript de l'adaptateur")
    ap.add_argument("--ckpt", help="verifier le champ arch d'un checkpoint .pt contre le profil courant")
    a = ap.parse_args(argv); reg = registry(); rc = 0
    print(f"profil {reg['profile']['obs']} sv={reg['profile']['spawnview']} escorte={reg['profile']['escort']} : {len(reg['tensors'])} tenseurs, hash {reg['hash'][:16]}")
    if a.dump: pathlib.Path(a.dump).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(a.dump).write_text(json.dumps(reg, indent=1, ensure_ascii=False), encoding="utf-8"); print("ecrit", a.dump)
    if a.check_ts:
        e = ts_crosscheck(); print("TS/Python :", "synchronises" if not e else e); rc |= bool(e)
    if a.ckpt:
        import torch
        arch = torch.load(a.ckpt, map_location="cpu", weights_only=False).get("arch") or {}; e = check_ckpt_arch(arch, reg); print("checkpoint :", "compatible" if not e else e); rc |= bool(e)
    return int(rc)


if __name__ == "__main__":
    sys.exit(_main())
