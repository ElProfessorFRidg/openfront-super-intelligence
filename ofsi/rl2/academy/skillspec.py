"""Contrat commun SkillSpec (STR-080B) : fiche versionnee d'une competence de professeur ou d'un professeur d'evaluation.

Une fiche est une DONNEE (JSON, specs/*.json), validee par `validate` (schema et regles de methode) et par `verify_sources` (chaque citation
« fichier:lignes » du moteur doit exister ET contenir le symbole annonce : garde contre les citations inventees).

Regles de methode imposees par la validation (chacune a un test avec defaut injecte, test_skillspec.py) :
  R1  role `generator` (propose des options) XOR `evaluator` (mesure, ne propose rien) ; un generateur nomme un evaluateur DISTINCT.
  R2  lignee toujours `teacher`, `zero_compatible` toujours False (docs/PROTOCOLE_OPENFRONT_ZERO.md §1 : aucun label Academy en Zero strict).
  R3  preconditions `exact` = citees dans le moteur (E/ ou L/) ; preconditions `interface` = citees dans le depot (space.py, adapter) ;
      `preferences` empiriques = jamais `exact`, avec une preuve citee (document/benchmark) OU le statut `hypothese`.
  R4  visibilite : tout champ utilise doit etre connu (visibility.FIELDS) ; un champ invisible dans le profil impose `oracle: true`
      et `label_use: "offline_oracle"` ; la memoire interne d'un professeur doit etre declaree (`markov: false`).
  R5  au moins un cas positif, un cas negatif et un cas d'ABSTENTION ; l'abstention fait partie du contrat.
  R6  criteres de succes MESURABLES (metrique, comparateur, reference, outil) ; jamais la seule frequence d'usage ni l'accord avec un professeur.
  R7  fixtures : au moins une fixture `reachable` (etat atteignable du jeu normal, STR-080C) ; une fixture `controlled` avec overrides
      (infiniteGold, instantBuild...) n'est permise qu'avec `allowed_for: "test_only"`.
  R8  actions d'un generateur dans les 32 types de base (space.TYPES[:NT_BASE]) ; MOVE_WARSHIPS_N seulement si `requires_profile` = v4+escort.
  R9  statut dans {spec, draft, shadow, active, retired} ; `active` refuse tant que registry.ACTIVE_ALLOWED est False (verrou du registre).
Aucune de ces regles ne dit qu'une competence est UTILE : elles bornent ce qu'une fiche a le droit d'affirmer."""
import json, os, re, pathlib
from dataclasses import dataclass, field
from ofsi.rl2 import space as S
from ofsi.rl2.academy import visibility as V

SCHEMA = "ofsi-skillspec-v1"
BASE_TYPES = tuple(S.TYPES[:S.NT_BASE])                  # 32 types de tous les checkpoints existants
ESCORT_TYPE = "MOVE_WARSHIPS_N"                           # type opt-in (OFSI_OBS=v4 + OFSI_ESCORT=1), space.py:21-29
ROLES = ("generator", "evaluator")
STATUSES = ("spec", "draft", "shadow", "active", "retired")
FAMILIES = ("reserve", "economie", "naval", "expansion", "militaire", "defense", "diplomatie", "coordination")
FORBIDDEN_PRIMARY_METRICS = ("frequence_usage", "taux_proposition", "accord_professeur", "accord_generateur")
OVERRIDES = ("infiniteGold", "instantBuild", "infiniteTroops")
ID_RE = re.compile(r"^[a-z]+\.[a-z0-9_]+$")
VER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SRC_RE = re.compile(r"^(E|L|R)/[^:]+:(\d+)(?:-(\d+))?$")         # E/ moteur, L/ engine-lib, R/ depot (ofsi/, adapter/, docs/)


@dataclass
class SkillSpec:
    schema: str
    id: str
    version: str
    role: str
    family: str
    status: str
    title: str
    question: str
    lineage: str
    zero_compatible: bool
    evaluator: str | None
    actions: list
    sources: list
    visibility: dict
    preconditions: list
    preferences: list
    states_useful: list
    states_useless: list
    alternatives: list
    parameters: dict
    expected_effects: list
    success_criteria: list
    cases: dict
    fixtures: list
    measurable_now: list
    risks: list
    raw: dict = field(default_factory=dict, repr=False)

    @property
    def key(self): return (self.id, self.version)


FIELDS = [f for f in SkillSpec.__dataclass_fields__ if f != "raw"]


def from_dict(d):
    """Construit la fiche ; les cles manquantes deviennent None (signalees par validate), les cles inconnues sont signalees aussi."""
    kw = {k: d.get(k) for k in FIELDS}
    return SkillSpec(**kw, raw=d)


def load(path):
    with open(path, encoding="utf-8") as f: return from_dict(json.load(f))


def _src_ok_format(s): return isinstance(s, str) and SRC_RE.match(s) is not None


def validate(spec):
    """Liste d'erreurs (vide = fiche conforme au contrat). Ne lit aucun fichier du moteur (voir verify_sources)."""
    E = []; d = spec.raw if spec.raw else {}
    unknown = sorted(set(d) - set(FIELDS))
    if unknown: E.append(f"cles inconnues : {unknown}")
    for k in FIELDS:
        if getattr(spec, k) is None and k != "evaluator": E.append(f"champ manquant : {k}")
    if E: return E
    if spec.schema != SCHEMA: E.append(f"schema {spec.schema!r} != {SCHEMA!r}")
    if not ID_RE.match(spec.id or ""): E.append(f"id {spec.id!r} : format famille.nom attendu")
    if not VER_RE.match(spec.version or ""): E.append(f"version {spec.version!r} : format X.Y.Z attendu")
    if spec.family not in FAMILIES: E.append(f"famille inconnue {spec.family!r}")
    if spec.status not in STATUSES: E.append(f"statut inconnu {spec.status!r}")
    # R2 lignee
    if spec.lineage != "teacher": E.append(f"R2 : lignee {spec.lineage!r} : toute fiche Academy est de lignee 'teacher'")
    if spec.zero_compatible is not False: E.append("R2 : zero_compatible doit valoir False (aucun label Academy en Zero strict)")
    # R1 roles
    if spec.role not in ROLES: E.append(f"R1 : role {spec.role!r} inconnu")
    elif spec.role == "generator":
        if not spec.evaluator: E.append("R1 : un generateur doit nommer un evaluateur")
        elif spec.evaluator == spec.id: E.append("R1 : un generateur ne peut pas etre son propre evaluateur (circularite)")
        if not spec.actions: E.append("R1/R8 : un generateur doit declarer ses types d'action")
    else:
        if spec.actions: E.append("R1 : un evaluateur ne propose aucune action")
        if spec.evaluator: E.append("R1 : un evaluateur ne nomme pas d'evaluateur")
    # R8 actions
    prof = (spec.visibility or {}).get("profile")
    escort_ok = prof == "v4+escort"
    for a in spec.actions or []:
        if a == ESCORT_TYPE:
            if not escort_ok: E.append(f"R8 : {a} exige visibility.profile = 'v4+escort'")
        elif a not in BASE_TYPES: E.append(f"R8 : type d'action inconnu {a!r}")
        elif a in ("STOP", "SPAWN"): E.append(f"R8 : {a} n'est pas une action de competence (STOP = abstention implicite ; SPAWN hors perimetre)")
    # sources
    if not spec.sources: E.append("sources : au moins une citation du moteur")
    src_ids = set()
    for s in spec.sources or []:
        if not isinstance(s, dict) or not {"id", "ref", "token", "fact"} <= set(s): E.append(f"source mal formee : {s!r}"); continue
        if not _src_ok_format(s["ref"]): E.append(f"source {s['id']} : reference {s['ref']!r} hors format X/chemin:ligne[-ligne]")
        if s["id"] in src_ids: E.append(f"source {s['id']} en double")
        src_ids.add(s["id"])
    # R3 preconditions / preferences
    for p in spec.preconditions or []:
        kind = p.get("kind"); refs = p.get("sources") or []
        if kind not in ("exact", "interface"): E.append(f"R3 : precondition {p.get('id')} : kind {kind!r} (exact|interface ; une preference empirique va dans `preferences`)"); continue
        if not refs: E.append(f"R3 : precondition {p.get('id')} sans source"); continue
        for r in refs:
            if r not in src_ids: E.append(f"R3 : precondition {p.get('id')} cite la source inconnue {r!r}"); continue
            ref = next(s["ref"] for s in spec.sources if s["id"] == r)
            if kind == "exact" and not ref.startswith(("E/", "L/")): E.append(f"R3 : precondition exacte {p.get('id')} citee hors moteur ({ref})")
    for p in spec.preferences or []:
        if p.get("kind") == "exact": E.append(f"R3 : preference {p.get('id')} marquee exact (une preference empirique n'est jamais exacte)")
        if p.get("status") not in ("mesure", "hypothese"): E.append(f"R3 : preference {p.get('id')} : status {p.get('status')!r} (mesure|hypothese)")
        if p.get("status") == "mesure" and not p.get("evidence"): E.append(f"R3 : preference {p.get('id')} dite mesuree sans preuve citee")
    # R4 visibilite
    vis = spec.visibility or {}
    base_prof = {"v4+escort": "v4"}.get(prof, prof)
    if spec.role == "evaluator":                  # un evaluateur MESURE (etat moteur complet permis hors ligne) mais ne produit aucun label
        if prof != "evaluation_hors_ligne" or vis.get("labels") != "aucun": E.append("R4 : evaluateur : visibility.profile='evaluation_hors_ligne' et labels='aucun' exiges")
    elif base_prof not in V.PROFILES: E.append(f"R4 : profil {prof!r} inconnu")
    else:
        used = vis.get("fields_used") or []
        if not used: E.append("R4 : fields_used vide (declarer ce que la competence lit)")
        unk = [f for f in used if f not in V.FIELDS]
        if unk: E.append(f"R4 : champs inconnus du catalogue de visibilite : {unk}")
        hid = [f for f in used if f in V.FIELDS and not V.visible(f, base_prof)]
        if hid and not (vis.get("oracle") is True and vis.get("label_use") == "offline_oracle"):
            E.append(f"R4 : champs invisibles en {prof} {hid} : oracle=true et label_use='offline_oracle' exiges (ou enrichir legalement le profil)")
        if not hid and vis.get("oracle"): E.append("R4 : oracle=true sans champ invisible : incoherent")
        mem = [f for f in used if f.startswith(("memoire_professeur:", "hasard_professeur:"))]
        if mem and vis.get("markov") is not False: E.append(f"R4 : etat interne {mem} utilise : declarer markov=false")
    # R5 cas
    c = spec.cases or {}
    for k in ("positive", "negative", "abstention"):
        if not c.get(k): E.append(f"R5 : aucun cas {k}")
    # R6 criteres
    if not spec.success_criteria: E.append("R6 : aucun critere de succes")
    for i, cr in enumerate(spec.success_criteria or []):
        miss = [k for k in ("metric", "comparator", "reference", "tool", "level") if not cr.get(k)]
        if miss: E.append(f"R6 : critere {i} incomplet {miss}")
        if cr.get("metric") in FORBIDDEN_PRIMARY_METRICS and cr.get("primary"): E.append(f"R6 : critere principal {cr.get('metric')!r} interdit (frequence/accord != utilite)")
    if spec.success_criteria and not any(cr.get("primary") for cr in spec.success_criteria): E.append("R6 : aucun critere principal")
    # R7 fixtures
    if not any(fx.get("kind") == "reachable" for fx in spec.fixtures or []): E.append("R7 : aucune fixture d'etat atteignable (reachable)")
    for fx in spec.fixtures or []:
        if fx.get("kind") not in ("reachable", "controlled", "unit", "identity"): E.append(f"R7 : fixture {fx.get('id')} : kind {fx.get('kind')!r}")
        ov = [o for o in fx.get("overrides") or [] if o in OVERRIDES]
        if ov and fx.get("allowed_for") != "test_only": E.append(f"R7 : fixture {fx.get('id')} utilise {ov} sans allowed_for='test_only'")
        if ov and fx.get("kind") == "reachable": E.append(f"R7 : fixture {fx.get('id')} : une fixture avec overrides n'est pas un etat atteignable")
    # parametres : origine declaree
    for n, p in (spec.parameters or {}).items():
        if not isinstance(p, dict) or "default" not in p or p.get("origin") not in ("moteur", "professeur", "choix", "mesure"):
            E.append(f"parametre {n} : default et origin (moteur|professeur|choix|mesure) exiges")
    return E


# ------------------------------------------------------------------ verification des citations sur le code du moteur

def repo_root(): return pathlib.Path(__file__).resolve().parents[3]


def engine_root():
    """Moteur epingle (lecture seule) : OFSI_ENGINE_ROOT, sinon <depot>/vendor/openfront-engine, sinon un parent (worktree sous .claude/worktrees)."""
    env = os.environ.get("OFSI_ENGINE_ROOT")
    if env and pathlib.Path(env).is_dir(): return pathlib.Path(env)
    p = repo_root()
    for q in [p] + list(p.parents)[:5]:
        c = q / "vendor" / "openfront-engine"
        if (c / "packages" / "engine" / "src").is_dir(): return c
    return None


def resolve(ref, eng=None):
    m = SRC_RE.match(ref)
    if not m: raise ValueError(f"reference hors format : {ref!r}")
    pre, rest = ref[:2], ref[2:].rsplit(":", 1)[0]
    eng = eng if eng is not None else engine_root()
    if pre == "R/": base = repo_root()
    else:
        if eng is None: return None, int(m.group(2)), int(m.group(3) or m.group(2))
        base = eng / "packages" / ("engine" if pre == "E/" else "engine-lib") / "src"
    return base / rest, int(m.group(2)), int(m.group(3) or m.group(2))


def verify_sources(spec, eng=None):
    """Pour chaque source : le fichier existe, la plage de lignes existe, et le symbole `token` figure dans la plage.
    Retourne (erreurs, non_verifiees) ; les sources moteur sont `non_verifiees` si le moteur est introuvable (jamais declarees bonnes)."""
    errs, skipped = [], []
    for s in spec.sources or []:
        path, a, b = resolve(s["ref"], eng)
        if path is None: skipped.append(s["id"]); continue
        if not path.is_file(): errs.append(f"{s['id']} : fichier introuvable {s['ref']}"); continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if a < 1 or b < a or b > len(lines): errs.append(f"{s['id']} : lignes {a}-{b} hors du fichier ({len(lines)} lignes)"); continue
        if s["token"] not in "\n".join(lines[a - 1:b]): errs.append(f"{s['id']} : symbole {s['token']!r} absent de {s['ref']}")
    return errs, skipped
