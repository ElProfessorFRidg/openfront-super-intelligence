"""Provenance d'un exemple Academy (STR-080C) et lien avec la lignee (ofsi/rl2/lineage.py, STR-081).

Tout exemple ou jeu de donnees issu d'un professeur Academy est de lignee `teacher` : le parent `builtin:teacher_academy` (role `generator`) est
une racine PROFESSORALE de lineage.TEACHER_ROOTS, et le motif « academy » est dans la liste de refus des chemins (lineage.TEACHER_PATH_PATTERNS).
Un artefact qui en descend est donc refuse en OpenFront Zero strict, transitivement, meme si un manifeste pretendait le contraire.

`record` construit l'enregistrement d'UNE proposition ; `check_record` refuse un enregistrement incomplet, une lignee autre que `teacher`, un split
inconnu ou une graine d'un bloc reserve. Rien ici n'ecrit de fichier ; aucun label n'est produit par ce paquet."""
import re
from ofsi.rl2 import lineage as LIN
from ofsi.rl2.academy.proposal import mask_digest

ACADEMY_ROOT = "builtin:teacher_academy"
SPLITS = ("train", "dev", "holdout")
# Blocs de graines moteur RESERVES (docs/PROTOCOLE_OPENFRONT_ZERO.md §5 ; docs/PREREGISTRATION_IT2.md) : 72-74 M consommes (selection),
# 75-77 M it2/it2b, 80-81 M protocole Zero (entrainement 80 100 001-003, criblage 80 M, confirmation 81 M), >= 82 000 001 confirmation finale.
RESERVED = ((72_000_000, 77_999_999), (80_000_000, 81_999_999), (82_000_001, 10**12))
REQUIRED = ("teacher_id", "teacher_version", "lineage", "parents", "seed", "tick", "decision", "obs_profile", "masks_sha256", "prefix",
            "abstain", "options", "split", "flags", "engine_commit", "code")


def seed_number(seed):
    """Partie numerique d'une graine moteur (`bg74000001`, `c79000003-`, 79000001) ; None si aucune."""
    if isinstance(seed, int): return seed
    m = re.search(r"(\d+)", str(seed)); return int(m.group(1)) if m else None


def seed_reserved(seed):
    n = seed_number(seed)
    return n is not None and any(a <= n <= b for a, b in RESERVED)


def lineage_parents(spec):
    """Parents a inscrire dans le manifeste de lignee d'un jeu de donnees Academy (lineage.write_manifest)."""
    return [{"ref": ACADEMY_ROOT, "role": "generator", "sha256": None, "skill": f"{spec.id}@{spec.version}"}]


def lineage_class():
    """Lignee resultante d'un descendant de la racine Academy selon lineage.py (attendu : 'teacher')."""
    return LIN.classify(LIN.trace(ACADEMY_ROOT)["violations"])


def record(ps, spec, obs, *, seed, tick, decision, obs_profile, prefix, split, flags, engine_commit, code):
    return {"teacher_id": spec.id, "teacher_version": spec.version, "lineage": "teacher", "parents": [p["ref"] for p in lineage_parents(spec)],
            "seed": seed, "tick": tick, "decision": decision, "obs_profile": obs_profile, "masks_sha256": mask_digest(obs), "prefix": list(prefix),
            "abstain": bool(ps.abstain), "abstain_reason": ps.abstain_reason, "confidence": ps.confidence,
            "options": [{"type": o.type, "ptr": o.ptr, "param": o.param, "score": o.score} for o in ps.options],
            "preconditions": dict(ps.preconditions), "split": split, "flags": dict(flags), "engine_commit": engine_commit, "code": code}


def check_record(r):
    E = [f"champ manquant : {k}" for k in REQUIRED if k not in r]
    if E: return E
    if r["lineage"] != "teacher": E.append(f"lignee {r['lineage']!r} : un exemple Academy est toujours 'teacher'")
    if ACADEMY_ROOT not in r["parents"]: E.append(f"parent {ACADEMY_ROOT} absent : provenance non tracable")
    if r["split"] not in SPLITS: E.append(f"split {r['split']!r} inconnu")
    if seed_number(r["seed"]) is None: E.append(f"graine {r['seed']!r} illisible")
    elif seed_reserved(r["seed"]): E.append(f"graine {r['seed']!r} dans un bloc reserve {RESERVED}")
    if r["abstain"] == bool(r["options"]): E.append("abstention XOR options")
    fl = r["flags"] or {}
    for k, want in (("OFSI_MASKSTOP", "1"), ("OFSI_DECODE_SEED", "hash")):
        if str(fl.get(k)) != want: E.append(f"drapeau {k}={fl.get(k)!r} != {want!r} (decodage corrige exige)")
    if not r["engine_commit"]: E.append("commit moteur absent")
    return E
