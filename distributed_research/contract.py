"""Contrat ResearchRequest / ResearchResult v1 (STR-077B/C/D) : validation STRUCTURELLE (JSON Schema, sous-ensemble draft 2020-12 implemente ici en
bibliotheque standard, recoupe par `jsonschema` dans les tests quand il est installe) puis SEMANTIQUE (ce que JSON Schema ne sait pas dire).

Perimetre : schema + validateur + digest canonique. Aucun reseau, aucun jeton, aucune execution : ce module ne soumet rien au coordinateur.

Regles semantiques d'une requete (`validate_request`) :
  - DAG : identifiants de taches uniques, dependances connues, aucun cycle ;
  - graines : uniques DANS et ENTRE splits ; aucune graine dans une plage interdite du protocole ; une tache qui cite des graines les prend dans son split ;
  - split `confirmatory`/`holdout` seulement si le protocole est confirmatoire ET son document est epingle (doc_sha256) ;
  - provenance : entree sans SHA-256 refusee par le schema ; lignee `unknown` refusee si le protocole exige une lignee ; `teacher` refuse si lignee `zero` exigee ;
  - PPO : une tache `ppo_train` n'est jamais decoupee en shards (pas de faux entrainement synchrone reparti) ;
  - budget : estimation <= plafond ; plafonds positifs.
Regles d'un resultat (`classify_result`) : le statut DECLARE est re-derive ; SUCCEEDED seulement si complet et verifiable, sinon PARTIAL / FAILED_VALIDATION."""
import hashlib, json, math, pathlib, re

SCHEMA_DIR = pathlib.Path(__file__).resolve().parent / "schemas"
REQUEST_SCHEMA_ID = "ofsi.research_request/v1"
RESULT_SCHEMA_ID = "ofsi.research_result/v1"


def load_schema(name):
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------------------------- JSON canonique et digest
def canonical(obj):
    """JSON canonique : cles triees, separateurs compacts, UTF-8, NaN/Infini INTERDITS (ValueError)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(obj, exclude=("digest",)):
    o = {k: v for k, v in obj.items() if k not in exclude} if isinstance(obj, dict) else obj
    return hashlib.sha256(canonical(o)).hexdigest()


def request_content_digest(req):
    """Empreinte de CONTENU d'une requete pour la deduplication : meme protocole + memes taches + memes graines = meme experience, quel que soit
    l'auteur, l'identifiant ou la cle d'idempotence (STR-077B : dedupliquer requetes de meme contenu et meme protocole)."""
    return digest(req, exclude=("request_id", "idempotency_key", "author", "notes", "priority"))


# ----------------------------------------------------------------------------------------------- sous-ensemble JSON Schema
_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _is_type(v, t):
    if t == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if t == "number": return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, _TYPES[t])


def _resolve(root, ref):
    if not ref.startswith("#/"): raise ValueError(f"$ref non supporte : {ref}")
    node = root
    for part in ref[2:].split("/"): node = node[part]
    return node


def schema_errors(instance, schema, root=None, path="$"):
    """Erreurs de validation (liste vide = valide). Mots-cles pris en charge : type, const, enum, required, properties, additionalProperties,
    maxProperties, items, minItems, maxItems, uniqueItems, minLength, maxLength, pattern, minimum, maximum, exclusiveMinimum, $ref.
    Tout autre mot-cle present dans les schemas de ce dossier est une erreur de programmation (verifie par les tests)."""
    root = root if root is not None else schema; errs = []
    if "$ref" in schema: return schema_errors(instance, _resolve(root, schema["$ref"]), root, path)
    if "type" in schema:
        ts = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, t) for t in ts): return [f"{path} : type {type(instance).__name__} au lieu de {ts}"]
    if "const" in schema and instance != schema["const"]: errs.append(f"{path} : {instance!r} != {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]: errs.append(f"{path} : {instance!r} hors de {schema['enum']}")
    if isinstance(instance, dict):
        for k in schema.get("required", []):
            if k not in instance: errs.append(f"{path} : champ obligatoire absent {k!r}")
        props = schema.get("properties", {}); addl = schema.get("additionalProperties", True)
        if "maxProperties" in schema and len(instance) > schema["maxProperties"]: errs.append(f"{path} : plus de {schema['maxProperties']} proprietes")
        for k, v in instance.items():
            if k in props: errs += schema_errors(v, props[k], root, f"{path}.{k}")
            elif addl is False: errs.append(f"{path} : champ inconnu {k!r}")
            elif isinstance(addl, dict): errs += schema_errors(v, addl, root, f"{path}.{k}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]: errs.append(f"{path} : moins de {schema['minItems']} elements")
        if "maxItems" in schema and len(instance) > schema["maxItems"]: errs.append(f"{path} : plus de {schema['maxItems']} elements")
        if schema.get("uniqueItems"):
            seen = set()
            for x in instance:
                key = canonical(x) if not isinstance(x, float) or math.isfinite(x) else repr(x)
                if key in seen: errs.append(f"{path} : element duplique {x!r}"); break
                seen.add(key)
        if "items" in schema:
            for i, x in enumerate(instance): errs += schema_errors(x, schema["items"], root, f"{path}[{i}]")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]: errs.append(f"{path} : trop court")
        if "maxLength" in schema and len(instance) > schema["maxLength"]: errs.append(f"{path} : trop long")
        if "pattern" in schema and not re.search(schema["pattern"], instance): errs.append(f"{path} : {instance[:60]!r} ne respecte pas {schema['pattern']}")
    if _is_type(instance, "number"):
        if "minimum" in schema and instance < schema["minimum"]: errs.append(f"{path} : {instance} < {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]: errs.append(f"{path} : {instance} > {schema['maximum']}")
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]: errs.append(f"{path} : {instance} <= {schema['exclusiveMinimum']}")
    return errs


SUPPORTED_KEYWORDS = {"$schema", "$id", "title", "description", "$defs", "type", "const", "enum", "required", "properties", "additionalProperties",
                      "maxProperties", "items", "minItems", "maxItems", "uniqueItems", "minLength", "maxLength", "pattern", "minimum", "maximum",
                      "exclusiveMinimum", "$ref"}


def unsupported_keywords(schema):
    """Mots-cles du schema que ce validateur n'implemente pas (doit etre vide : sinon une regle serait silencieusement ignoree)."""
    out = set()
    def walk(s, in_props=False):
        if not isinstance(s, dict): return
        for k, v in s.items():
            if in_props: walk(v); continue
            if k not in SUPPORTED_KEYWORDS: out.add(k)
            if k in ("properties", "$defs"): walk(v, in_props=True)
            elif k in ("items", "additionalProperties"): walk(v)
    walk(schema); return out


# ----------------------------------------------------------------------------------------------- utilitaires
def _non_finite_paths(obj, path="$"):
    """Chemins des nombres non finis (NaN, +-Infini) : interdits partout dans un contrat scientifique."""
    if isinstance(obj, float) and not math.isfinite(obj): return [path]
    if isinstance(obj, dict): return [p for k, v in obj.items() for p in _non_finite_paths(v, f"{path}.{k}")]
    if isinstance(obj, list): return [p for i, v in enumerate(obj) for p in _non_finite_paths(v, f"{path}[{i}]")]
    return []


def _in_ranges(x, ranges): return any(r["lo"] <= x <= r["hi"] for r in ranges)


def _find_cycle(tasks):
    deps = {t["id"]: list(t.get("deps", [])) for t in tasks}; state = {}
    def visit(n, stack):
        state[n] = 1; stack.append(n)
        for d in deps.get(n, []):
            if d not in deps: continue
            if state.get(d) == 1: return stack[stack.index(d):] + [d]
            if state.get(d) is None:
                c = visit(d, stack)
                if c: return c
        state[n] = 2; stack.pop(); return None
    for n in deps:
        if state.get(n) is None:
            c = visit(n, [])
            if c: return c
    return None


# ----------------------------------------------------------------------------------------------- requete
def validate_request(req):
    """-> (ok, erreurs). Structure puis semantique. Les erreurs sont des phrases lisibles, jamais d'exception pour une entree invalide."""
    if not isinstance(req, dict): return False, ["requete : objet JSON attendu"]
    nf = _non_finite_paths(req)
    if nf: return False, [f"nombre non fini interdit : {p}" for p in nf]
    errs = schema_errors(req, load_schema("research_request.v1.schema.json"))
    if errs: return False, errs
    proto = req["protocol"]; forbidden = proto.get("forbidden_seed_ranges", [])
    for r in forbidden:
        if r["lo"] > r["hi"]: errs.append(f"plage interdite invalide {r}")
    # --- graines : uniques entre splits, hors plages interdites, splits confirmatoires proteges
    owner = {}
    for block in req["seeds"]:
        sp = block["split"]
        if sp in ("confirmatory", "holdout") and not (proto["confirmatory"] and proto.get("doc_sha256")):
            errs.append(f"split {sp} refuse : protocole non confirmatoire ou document non epingle (doc_sha256)")
        for x in block["values"]:
            if x in owner: errs.append(f"graine {x} dupliquee (splits {owner[x]} et {sp})")
            owner.setdefault(x, sp)
            if _in_ranges(x, forbidden): errs.append(f"graine {x} dans une plage interdite par le protocole")
    # --- DAG
    ids = [t["id"] for t in req["tasks"]]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup: errs.append(f"identifiants de taches dupliques : {dup}")
    known = set(ids)
    for t in req["tasks"]:
        for d in t["deps"]:
            if d not in known: errs.append(f"tache {t['id']} : dependance inconnue {d}")
            if d == t["id"]: errs.append(f"tache {t['id']} : depend d'elle-meme")
    cyc = _find_cycle(req["tasks"])
    if cyc: errs.append("cycle de dependances : " + " -> ".join(cyc))
    # --- graines citees par les taches : dans leur split, sans recouvrement entre shards d'un meme split
    used = {}
    for t in req["tasks"]:
        if t.get("seeds"):
            sp = t.get("seed_split")
            if not sp: errs.append(f"tache {t['id']} : graines sans seed_split"); continue
            for x in t["seeds"]:
                if owner.get(x) != sp: errs.append(f"tache {t['id']} : graine {x} hors du split {sp}")
                if x in used and t["kind"] in ("eval_shard", "paired_eval_shard", "collect_shard"): errs.append(f"graine {x} reservee par {used[x]} et {t['id']}")
                used.setdefault(x, t["id"])
        # --- PPO : jamais decoupe en shards
        if t["kind"] == "ppo_train" and (t.get("shards", 1) != 1):
            errs.append(f"tache {t['id']} : ppo_train ne se decoupe pas en shards (entrainement synchrone reparti non pris en charge ; STR-027/067 pour un vrai acteur-learner)")
        if t["kind"] == "ppo_train" and t.get("seed_split") in ("screening", "confirmatory", "holdout"):
            errs.append(f"tache {t['id']} : un entrainement ne consomme jamais de graines d'evaluation ({t['seed_split']})")
        if t.get("resources", {}).get("gpu") == "required" and not t["resources"].get("vram_gb"):
            errs.append(f"tache {t['id']} : GPU requis sans vram_gb declare")
    # --- provenance
    lin = proto.get("lineage_required", "any")
    for i in req.get("inputs", []):
        if lin != "any" and i["lineage"] == "unknown": errs.append(f"entree {i['role']} {i['sha256'][:12]} : lignee inconnue refusee (protocole {lin})")
        if lin in ("zero", "zero_tadv") and i["lineage"] == "teacher": errs.append(f"entree {i['role']} {i['sha256'][:12]} : lignee teacher interdite dans un protocole {lin}")
    # --- budget
    b = req["budget"]
    est = b.get("estimated_cpu_hours")
    if est is None: est = sum(t.get("estimated_cpu_hours", 0) for t in req["tasks"]) or None
    if est is not None and est > b["max_cpu_hours"]: errs.append(f"estimation {est} CPU-h > plafond {b['max_cpu_hours']} CPU-h")
    if req["profile"]["backend"] == "jax" and not any(t["kind"] == "prepare" for t in req["tasks"]):
        errs.append("backend jax : une tache 'prepare' de mesure d'equivalence avec PyTorch est obligatoire (STR-077B)")
    return (not errs), errs


# ----------------------------------------------------------------------------------------------- resultat
def result_schema_errors(res):
    if not isinstance(res, dict): return ["resultat : objet JSON attendu"]
    return schema_errors(res, load_schema("research_result.v1.schema.json"))


def classify_result(res, required_artifacts=None):
    """Re-derive le statut d'un resultat. -> (statut_effectif, raisons). `required_artifacts` = exigences de la REQUETE (liste de {kind, min_count}),
    jamais celles declarees par le worker. Un statut declare SUCCEEDED mais incomplet devient PARTIAL (des unites valides existent) ou
    FAILED_VALIDATION ; un statut non-succes declare est conserve (FAILED reste FAILED, CANCELLED reste CANCELLED : annulation != panne)."""
    reasons = []
    nf = _non_finite_paths(res)
    if nf: return "FAILED_VALIDATION", [f"nombre non fini : {p}" for p in nf[:10]]
    errs = result_schema_errors(res)
    if errs: return "FAILED_VALIDATION", ["schema : " + e for e in errs[:10]]
    declared = res["status"]
    if res.get("digest") != digest(res): return "FAILED_VALIDATION", ["digest incorrect (contenu modifie ou tronque en transit)"]
    if declared != "SUCCEEDED": return declared, [res.get("cause") or "statut declare"]
    if res.get("truncated"): reasons.append("resultat tronque")
    exp, comp = res["seeds"]["expected"], res["seeds"]["completed"]
    dups = sorted({x for x in comp if comp.count(x) > 1})
    if dups: reasons.append(f"graines dupliquees : {dups[:10]}")
    missing = sorted(set(exp) - set(comp)); extra = sorted(set(comp) - set(exp))
    if missing: reasons.append(f"graines manquantes : {missing[:10]}" + (" ..." if len(missing) > 10 else ""))
    if extra: reasons.append(f"graines non demandees : {extra[:10]}")
    if res["seeds"].get("missing") and not missing: reasons.append("liste 'missing' declaree non vide")
    c = res["counters"]
    if c["units_done"] != c["units_expected"]: reasons.append(f"unites {c['units_done']}/{c['units_expected']}")
    arts = res["artifacts"]
    for a in arts:
        if not a["confirmed"]: reasons.append(f"artefact {a['name']} non confirme par le coordinateur")
    for need in (required_artifacts or []):
        have = [a for a in arts if a["kind"] == need["kind"] and a["confirmed"]]
        if len(have) < need.get("min_count", 1): reasons.append(f"artefact obligatoire manquant : {need['kind']} ({len(have)}/{need.get('min_count', 1)})")
    ck = res.get("checkpoint")
    if ck and not ck["confirmed"]: reasons.append("checkpoint final non confirme")
    if not reasons: return "SUCCEEDED", []
    partial_ok = bool(comp) and not dups and not extra and not res.get("truncated")
    return ("PARTIAL" if partial_ok else "FAILED_VALIDATION"), reasons


def seal_result(res):
    """Ajoute le digest canonique (utilitaire pour producteurs et tests)."""
    out = dict(res); out["digest"] = digest(out); return out
