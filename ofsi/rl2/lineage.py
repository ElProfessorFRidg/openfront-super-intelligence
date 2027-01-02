"""Lignee des artefacts et controle de contamination « OpenFront Zero » (STR-081, docs/PROTOCOLE_OPENFRONT_ZERO.md §3).

Chaque artefact d'entrainement (checkpoint, jeu de donnees, encodeur, replay) porte un manifeste de lignee a cote de lui :
  fichier  X        -> X.lineage.json
  dossier  D/       -> D/lineage.json          (jeu de donnees : shards *.npz)
Schema (ofsi-lineage-v1) :
  {"schema", "artifact", "kind": checkpoint|dataset|encoder|replay, "lineage": zero|zero_tadv|teacher|unknown, "sha256": empreinte du contenu,
   "parents": [{"ref": chemin ou "builtin:<nom>", "sha256": ..., "role": init|kl_ref|selfplay_opp|bc_data|ssl_data|encoder|replay|generator|opponent}],
   "init_fingerprint": {...} (racine aleatoire), "created", "code", "args"}

Regles « Zero strict » (fail-closed, verifiees TRANSITIVEMENT sur tous les ancetres) :
  - toute racine doit etre une racine permise : builtin:random_init (init aleatoire), builtin:random_agent, builtin:official_bots ;
  - aucun ancetre sans manifeste (UNKNOWN), aucun manifeste dont l'empreinte ne correspond plus au fichier (ALTERE), aucun cycle ;
  - aucun ancetre de lignee != zero, aucune racine professorale (builtin:teacher*, Teacher Academy), aucun chemin qui ressemble a un artefact
    professoral connu du depot (liste de refus : defense en profondeur contre un manifeste mal etiquete) ;
  - un adversaire d'entrainement non-Zero (ex. v5) ne contamine pas les POIDS mais fait sortir de « Zero strict » : lignee zero_tadv
    (« sans imitation, avec adversaire professeur », STR-081A), variante distincte.
Aucune dependance a torch sauf pour l'empreinte d'initialisation et l'inspection des checkpoints (import paresseux)."""
import os, re, json, glob, time, hashlib, pathlib, subprocess

SCHEMA = "ofsi-lineage-v1"
LINEAGES = ("zero", "zero_tadv", "teacher", "unknown")
ZERO_ROOTS = {"builtin:random_init", "builtin:random_agent", "builtin:official_bots"}
TEACHER_ROOTS = {"builtin:teacher", "builtin:teacher2", "builtin:teacher3", "builtin:teacher4", "builtin:teacher5", "builtin:teacher6", "builtin:teacher_academy", "builtin:planner"}
OPPONENT_ROLES = {"selfplay_opp", "opponent"}                 # roles qui n'entrent pas dans les poids (adversaires)
WEIGHT_ROLES = {"init", "kl_ref", "bc_data", "ssl_data", "encoder", "replay", "generator", "resume"}
# Liste de refus : motifs de chemins d'artefacts PROFESSORAUX connus du depot (demonstrations v1-v5, DAgger, agregats, BC, PPO initialises depuis BC, auto-jeu sp_a,
# instantanes spawn_it*, bras A..D anciens, Teacher Academy). Un artefact qui y correspond est refuse en Zero strict MEME si son manifeste dit « zero ».
TEACHER_PATH_PATTERNS = [r"(^|/)demos?_", r"dagger", r"(^|/)agg_", r"(^|/)bc_", r"teacher", r"(^|/)spawn_it\d", r"(^|/)arm_[B-D]_", r"(^|/)init_(bc|ssl|both)",
                         r"(^|/)sp_a(/|$)", r"(^|/)real_v3_ppo", r"academy"]
_TP = [re.compile(p, re.I) for p in TEACHER_PATH_PATTERNS]


class Contamination(Exception):
    """Lignee non conforme a Zero strict (le rapport complet est dans .report)."""
    def __init__(self, report):
        self.report = report; super().__init__("; ".join(v["msg"] for v in report["violations"][:5]))


# ---------------------------------------------------------------- empreintes et chemins

def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""): h.update(ch)
    return h.hexdigest()


def sha_dataset(d):
    """Empreinte d'un jeu de donnees = SHA-256 de la liste triee (nom, SHA-256) de ses fichiers de donnees (hors manifeste de lignee)."""
    d = pathlib.Path(d); h = hashlib.sha256()
    for f in sorted(x for x in d.rglob("*") if x.is_file() and x.name != "lineage.json" and not x.name.endswith(".lineage.json")):
        h.update(str(f.relative_to(d)).encode() + b"\0" + sha_file(f).encode() + b"\0")
    return h.hexdigest()


def artifact_path(ref):
    """Un motif glob de shards (« data/x/shard_*.npz ») designe son DOSSIER ; un chemin existant reste tel quel."""
    if ref.startswith("builtin:"): return ref
    if any(c in ref for c in "*?["): return str(pathlib.Path(ref).parent)
    return ref


def manifest_path(ref):
    p = pathlib.Path(artifact_path(ref))
    return p / "lineage.json" if p.is_dir() else pathlib.Path(str(p) + ".lineage.json")


def content_sha(ref):
    p = pathlib.Path(artifact_path(ref))
    if p.is_dir(): return sha_dataset(p)
    if p.is_file(): return sha_file(p)
    return None


def teacher_like(ref):
    if ref in TEACHER_ROOTS: return True
    if ref.startswith("builtin:"): return False
    s = str(ref).replace("\\", "/"); return any(r.search(s) for r in _TP)


def _norm(ref):
    if ref.startswith("builtin:"): return ref
    try: return str(pathlib.Path(artifact_path(ref)).resolve())
    except Exception: return ref


# ---------------------------------------------------------------- empreinte d'initialisation aleatoire

def state_fingerprint(state_dict):
    """SHA-256 des tenseurs (nom, dtype, forme, octets) dans l'ordre des cles : identite exacte des poids."""
    import torch
    h = hashlib.sha256()
    for k, v in state_dict.items():
        t = v.detach().cpu().contiguous(); h.update(k.encode() + b"\0" + str(t.dtype).encode() + str(tuple(t.shape)).encode())
        h.update(t.view(torch.uint8).numpy().tobytes() if t.numel() else b"")
    return h.hexdigest()


def random_init_fingerprint(arch, seed):
    """Empreinte des poids que donne PolicyV2(**arch) juste apres torch.manual_seed(seed) (meme sequence que ppo2 --init random), SANS toucher au RNG global de l'appelant."""
    import torch
    from ofsi.rl2.model import PolicyV2
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed); m = PolicyV2(**arch)
    return state_fingerprint(m.state_dict())


def verify_random_init(manifest):
    """Une racine builtin:random_init declaree doit etre REGENERABLE : on reconstruit le reseau a la graine declaree et on compare l'empreinte."""
    fp = (manifest or {}).get("init_fingerprint") or {}
    if not fp.get("sha256") or fp.get("seed") is None or not fp.get("arch"): return False, "init_fingerprint absent ou incomplet"
    got = random_init_fingerprint(fp["arch"], int(fp["seed"]))
    return got == fp["sha256"], (None if got == fp["sha256"] else f"empreinte regeneree {got[:12]} != declaree {fp['sha256'][:12]}")


# ---------------------------------------------------------------- manifestes

def code_head():
    try: return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10, cwd=pathlib.Path(__file__).resolve().parents[2]).stdout.strip() or None
    except Exception: return None


def make_manifest(ref, kind, lineage, parents, **extra):
    assert lineage in LINEAGES, lineage
    ps = [{"ref": p["ref"], "sha256": p.get("sha256") if p["ref"].startswith("builtin:") else (p.get("sha256") or content_sha(p["ref"])), "role": p["role"]} for p in parents]
    return {"schema": SCHEMA, "artifact": str(ref), "kind": kind, "lineage": lineage, "sha256": content_sha(ref), "parents": ps, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "code": code_head(), **extra}


def write_manifest(ref, kind, lineage, parents, **extra):
    m = make_manifest(ref, kind, lineage, parents, **extra); mp_ = manifest_path(ref); tmp = str(mp_) + ".tmp"
    with open(tmp, "w") as f: json.dump(m, f, indent=1, sort_keys=True)
    os.replace(tmp, mp_); return m


def read_manifest(ref):
    mp_ = manifest_path(ref)
    if not mp_.exists(): return None
    with open(mp_) as f: return json.load(f)


# ---------------------------------------------------------------- tracage transitif

def _ckpt_embedded_parents(ref):
    """Parents ECRITS dans le checkpoint lui-meme (ppo2 : reference KL et sa source ; lignee embarquee) : confrontes au manifeste."""
    out = []
    try:
        import torch
        pl = torch.load(artifact_path(ref), map_location="cpu", weights_only=False)
    except Exception: return out, None, False
    r = pl.get("ref") or {}
    for k in ("source", "path"):
        if r.get(k): out.append(r[k])
    emb = pl.get("lineage")
    return out, emb, pl.get("pretrain") is not None                     # champ ecrit par pretrain.py (BC/SSL) : le checkpoint vient d'un jeu de donnees


def trace(ref, inspect_ckpt=True, via_opp=False):
    """Parcourt tous les ancetres de `ref`. Retourne {"nodes": {ref_norm: info}, "violations": [...]} ; ne leve jamais.
    Un ancetre atteint par une arete d'ADVERSAIRE (selfplay_opp/opponent) ne contamine pas les poids : PROFESSEUR y devient ADVERSAIRE (variante zero_tadv)."""
    nodes, viol, stack = {}, [], [(ref, None, None, (), via_opp)]
    def bad(kind, node, msg):
        if opp and kind == "PROFESSEUR": kind, msg = "ADVERSAIRE", f"adversaire d'entrainement non-Zero : {msg}"
        viol.append({"type": kind, "ref": node, "msg": msg})
    while stack:
        r, want_sha, role, path, opp = stack.pop(); key = _norm(r) + ("#opp" if opp else "")
        if key in path: bad("CYCLE", r, f"cycle de lignee via {r}"); continue
        if key in nodes:
            if want_sha and nodes[key].get("sha256") and want_sha != nodes[key]["sha256"]: bad("ALTERE", r, f"{r} : empreinte attendue par un descendant {want_sha[:12]} != {nodes[key]['sha256'][:12]}")
            continue
        info = {"ref": artifact_path(r), "role": role, "lineage": None, "sha256": None, "depth": len(path)}; nodes[key] = info
        if r.startswith("builtin:"):
            info["lineage"] = "zero" if r in ZERO_ROOTS else ("teacher" if r in TEACHER_ROOTS else "unknown")
            if r in TEACHER_ROOTS: bad("PROFESSEUR", r, f"racine professorale {r} (role {role})")
            elif r not in ZERO_ROOTS: bad("INCONNU", r, f"racine inconnue {r}")
            continue
        if teacher_like(r): bad("PROFESSEUR", r, f"{r} : chemin d'artefact professoral connu (liste de refus) (role {role})")
        m = read_manifest(r); cs = content_sha(r); info["sha256"] = cs
        if cs is None: bad("ABSENT", r, f"{r} : artefact introuvable (role {role})")
        if m is None: info["lineage"] = "unknown"; bad("INCONNU", r, f"{r} : aucun manifeste de lignee ({manifest_path(r)}) : provenance non tracable (role {role})"); continue
        info["lineage"] = m.get("lineage"); info["kind"] = m.get("kind")
        if m.get("schema") != SCHEMA: bad("SCHEMA", r, f"{r} : schema {m.get('schema')!r}")
        if cs is not None and m.get("sha256") != cs: bad("ALTERE", r, f"{r} : contenu modifie depuis le manifeste ({(m.get('sha256') or '')[:12]} -> {cs[:12]})")
        if want_sha and cs is not None and want_sha != cs: bad("ALTERE", r, f"{r} : empreinte attendue par un descendant {want_sha[:12]} != contenu {cs[:12]}")
        if m.get("lineage") != "zero": bad("PROFESSEUR" if m.get("lineage") == "teacher" else ("ADVERSAIRE" if m.get("lineage") == "zero_tadv" else "INCONNU"), r, f"{r} : lignee declaree {m.get('lineage')!r}")
        refs = {_norm(p["ref"]) for p in m.get("parents", [])}
        if inspect_ckpt and m.get("kind") in ("checkpoint", "encoder") and str(r).endswith(".pt"):
            emb, emb_lin, pretrained = _ckpt_embedded_parents(r)
            if pretrained and not any(p.get("role") in ("bc_data", "ssl_data", "encoder", "init", "resume") for p in m.get("parents", []) if not p["ref"].startswith("builtin:")):
                bad("INCOHERENT", r, f"{r} : checkpoint issu de pretrain.py (champ `pretrain`) sans jeu de donnees ni parent declare dans le manifeste")
            for e in emb:
                if _norm(e) not in refs and _norm(e) != _norm(r): bad("INCOHERENT", r, f"{r} : le checkpoint cite {e} absent des parents du manifeste")
            if emb_lin is not None and emb_lin.get("lineage") not in (None, m.get("lineage")): bad("INCOHERENT", r, f"{r} : lignee embarquee {emb_lin.get('lineage')!r} != manifeste {m.get('lineage')!r}")
        if m.get("lineage") == "zero" and not m.get("parents"): bad("INCONNU", r, f"{r} : manifeste zero sans aucun parent (racine non declaree)")
        for p in m.get("parents", []):
            if p["ref"] == "builtin:random_init":
                ok, why = verify_random_init(m) if m.get("kind") in ("checkpoint", "encoder") else (True, None)
                if not ok: bad("INIT", r, f"{r} : initialisation aleatoire non verifiable ({why})")
            stack.append((p["ref"], p.get("sha256"), p.get("role"), path + (key,), opp or p.get("role") in OPPONENT_ROLES))
    return {"nodes": nodes, "violations": viol}


def classify(violations):
    """Lignee resultante : teacher (poids/donnees professoraux) > unknown (non tracable/altere/cycle) > zero_tadv (adversaire seulement) > zero."""
    t = {v["type"] for v in violations}
    if "PROFESSEUR" in t: return "teacher"
    if t - {"ADVERSAIRE"}: return "unknown"
    if "ADVERSAIRE" in t: return "zero_tadv"
    return "zero"


def check_artifact(ref):
    tr = trace(ref); lin = classify(tr["violations"])
    return {"artifact": ref, "lineage": lin, "zero_strict": lin == "zero", "violations": tr["violations"],
            "ancestors": sorted(({"ref": n["ref"], "role": n["role"], "lineage": n["lineage"], "sha256": n["sha256"], "depth": n["depth"]} for n in tr["nodes"].values()), key=lambda x: (x["depth"], x["ref"]))}


def assert_zero(ref):
    rep = check_artifact(ref)
    if not rep["zero_strict"]: raise Contamination(rep)
    return rep


# ---------------------------------------------------------------- controle d'un lancement ppo2

def check_ppo_args(args, env=None, run_dir=None):
    """Controle AVANT entrainement d'un lancement ppo2 (dict vars(args)). Separe :
       violations (contamination / non tracable : interdit en Zero strict) et ecarts (protocolaires : autorises mais a declarer, ex. KL vers sa propre init).
       Retourne aussi la liste des parents a inscrire dans le manifeste du checkpoint produit."""
    env = dict(os.environ if env is None else env); viol, ecarts, parents = [], [], []
    def sub(ref, role):
        for v in trace(ref, via_opp=role in OPPONENT_ROLES)["violations"]: viol.append(dict(v, via=role))
    init = args.get("init") or "random"; resume_ck = str(pathlib.Path(run_dir) / "ckpt_latest.pt") if run_dir else None
    if args.get("resume") and resume_ck and os.path.exists(resume_ck):
        parents.append({"ref": resume_ck, "role": "resume"}); sub(resume_ck, "resume")
    elif init == "random": parents.append({"ref": "builtin:random_init", "role": "init"})
    else: parents.append({"ref": init, "role": "init"}); sub(init, "init")
    if float(args.get("bc_coef") or 0) > 0:
        bd = args.get("bc_data") or ""; parents.append({"ref": bd, "role": "bc_data"}); sub(bd, "bc_data")
        ecarts.append("bc_coef > 0 : imitation auxiliaire (interdite en Z0 meme sur donnees Zero ; bras distinct)")
    if float(args.get("kl_ref") or 0) > 0: ecarts.append("kl_ref > 0 : ancrage KL vers l'initialisation (Z0 exige kl_ref = 0 ; vers une init aleatoire ce n'est pas une contamination)")
    opp = args.get("selfplay_opp") or ""
    if opp: parents.append({"ref": opp, "role": "selfplay_opp"}); sub(opp, "selfplay_opp")
    else: parents.append({"ref": "builtin:official_bots", "role": "opponent"})
    if env.get("OFSI_MASKSTOP", "1") == "0": ecarts.append("OFSI_MASKSTOP=0 : ancien decodage (ordres parasites a l'apparition) interdit dans le protocole Zero")
    for k, want in (("OFSI_OBS", "v3"), ("OFSI_FRACS", "fine"), ("OFSI_SPAWNFEAT", "share")):
        if env.get(k) != want: ecarts.append(f"{k}={env.get(k)!r} != profil du protocole {want!r}")
    lin = classify(viol)
    return {"lineage": lin, "zero_strict": lin == "zero", "violations": viol, "ecarts": ecarts, "parents": parents, "env_ofsi": {k: v for k, v in sorted(env.items()) if k.startswith("OFSI_")}}


if __name__ == "__main__":
    import sys
    rc = 0
    for a in sys.argv[1:]:
        rep = check_artifact(a); print(json.dumps({k: rep[k] for k in ("artifact", "lineage", "zero_strict", "violations")}, indent=1, ensure_ascii=False)); rc |= 0 if rep["zero_strict"] else 3
    sys.exit(rc)
