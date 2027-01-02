"""Couverture des 32 types d'action : ce qui est EMIS (mesure : ledgers, comptes d'usage) contre ce que le CODE des professeurs peut emettre
(lecture statique) et ce que les fiches Academy PREVOIENT de couvrir. Lecture seule ; aucun moteur.

- `compare(counts)` : univers = space.TYPES[:NT_BASE] (32) ; STOP n'est jamais un ordre (abstention implicite) ; SPAWN est hors perimetre des
  competences (decision d'apparition separee). Un type inconnu ou un compte negatif/non entier est une ERREUR (pas ignore).
- `static_types(classe)` : types MENTIONNES dans le source d'un professeur et de ses parents (litteraux de types, build("X") -> BUILD_X,
  "NUKE_" + variable -> les 3 NUKE_*) : BORNE SUPERIEURE de ce qu'il peut emettre (une regle jamais declenchee compte quand meme).
- `consistency(emitted, static)` : un type emis absent du code est une incoherence (mauvais professeur, mauvais fichier, ou ledger faux).
Usage : python -m ofsi.rl2.academy.coverage [--ofal reports/ofal_lite/C_couverture_sel74.json]"""
import re, json, argparse, pathlib
from ofsi.rl2 import space as S

BASE = tuple(S.TYPES[:S.NT_BASE])
NON_ORDERS = ("STOP",)
OUT_OF_SCOPE = ("SPAWN",)
RL2 = pathlib.Path(__file__).resolve().parents[1]
# chaine d'heritage des professeurs (lue dans les sources : class TeacherVk(TeacherVj))
TEACHERS = {"v2": ("teacher_v2.py", None), "v3": ("teacher_v3.py", "v2"), "v4": ("teacher_v4.py", "v2"), "v5": ("teacher_v5.py", "v2"), "v6": ("teacher_v6.py", "v5")}
_LIT = re.compile(r'"([A-Z][A-Za-z_ ]+)"')
_BUILD = re.compile(r'\bbuild\("([A-Za-z ]+)"')


def compare(counts, universe=BASE):
    """counts : {type: nombre d'ordres emis}. Retourne {emis, jamais, n_emis, n_actionnables, erreurs}."""
    if len(universe) != 32: raise ValueError(f"univers de {len(universe)} types (32 attendus)")
    err = []
    for t, n in counts.items():
        if t not in universe: err.append(f"type inconnu {t!r}")
        if not isinstance(n, int) or isinstance(n, bool) or n < 0: err.append(f"compte invalide {t}={n!r}")
    act = [t for t in universe if t not in NON_ORDERS + OUT_OF_SCOPE]
    emitted = [t for t in act if counts.get(t, 0) > 0]
    return {"emis": emitted, "jamais": [t for t in act if counts.get(t, 0) <= 0], "n_emis": len(emitted), "n_actionnables": len(act), "erreurs": err}


def _mentions(src):
    out = {m for m in _LIT.findall(src) if m in BASE}
    out |= {"BUILD_" + k for k in _BUILD.findall(src) if "BUILD_" + k in BASE}
    if '"NUKE_" +' in src: out |= {t for t in BASE if t.startswith("NUKE_")}
    return out


def static_types(name, root=RL2):
    f, parent = TEACHERS[name]
    own = _mentions((pathlib.Path(root) / f).read_text(encoding="utf-8"))
    return sorted(own | (set(static_types(parent, root)) if parent else set()), key=BASE.index)


def consistency(emitted, static):
    return sorted(set(emitted) - set(static), key=BASE.index)


def union_never(per_agent):
    """Types actionnables jamais emis par AUCUN des agents (per_agent : {agent: counts})."""
    em = set().union(*(set(compare(c)["emis"]) for c in per_agent.values())) if per_agent else set()
    return [t for t in BASE if t not in NON_ORDERS + OUT_OF_SCOPE and t not in em]


def from_ofal(path):
    """Comptes par agent du scanner C d'OFAL-lite (reports/ofal_lite/C_couverture_sel74.json : ledgers sel74, hors decision d'apparition)."""
    d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return {a: {k: int(v) for k, v in x["comptes"].items()} for a, x in d["agents"].items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ofal", default=str(RL2.parents[1] / "reports" / "ofal_lite" / "C_couverture_sel74.json")); a = ap.parse_args()
    st = {k: static_types(k) for k in TEACHERS}
    rep = {"univers": len(BASE), "statique": {k: {"n": len([t for t in v if t not in OUT_OF_SCOPE]), "types": v} for k, v in st.items()}}
    p = pathlib.Path(a.ofal)
    if p.exists():
        per = from_ofal(p); rep["sel74"] = {ag: compare(c) for ag, c in per.items()}; rep["sel74_jamais_par_aucun"] = union_never(per)
        rep["v5_emis_hors_code"] = consistency(rep["sel74"]["v5"]["emis"], st["v5"]) if "v5" in per else None
    from ofsi.rl2.academy import registry as R
    rep["prevu_par_les_fiches"] = R.load_dir().planned_types()
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
