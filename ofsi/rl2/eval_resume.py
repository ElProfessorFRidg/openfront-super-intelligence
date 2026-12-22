"""Reprise SURE des evaluations longues (STR-044). Le fichier `<out>.partial.jsonl` n'est reutilise que si le manifeste d'identite `<out>.partial.meta.json` (agent, SHA-256 du checkpoint, horizon, graines, cartes, profil d'observation/fractions, hash des specs) est IDENTIQUE ; sinon refus explicite (code 4), jamais de reetiquetage de lignes anciennes.
Les lignes tronquees sont ignorees (et comptees), les doublons dedoubles, les lignes en ERREUR sont ecartees vers `<out>.errors.jsonl` et REJOUEES ; le fichier partiel est reecrit atomiquement."""
import json, hashlib, os, pathlib


class ResumeRefused(SystemExit):
    def __init__(self, msg): print("REPRISE REFUSEE : " + msg, flush=True); super().__init__(4)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def agent_files(spec):
    """Tous les fichiers existants cites par une specification d'agent (prefixes spawngreedy:/greedy:/capped:/pgreedy:, switch:K:A|B, ...) ; STR-047."""
    import re
    return sorted({t for t in re.split(r"[:|]", spec) if t and os.path.isfile(t)})


PERF_DEFAULTS = {"OFSI_FAST": "1", "OFSI_FASTINF": "1", "OFSI_PACKENC": "1", "OFSI_NATIVE": "", "OFSI_NATIVE_PATH": "", "OFSI_MAPCACHE_LEGACY": "", "OFSI_DAEMON": "", "OFSI_INFER_THREADS": "", "OFSI_RNG_LEGACY": "", "OFSI_MASKSTOP": "1", "OFSI_DECODE_SEED": "hash", "OFSI_TEACHER_SEED": "hash", "OFSI_PARAMMASK": "1", "OFSI_NSTART_FIX": "1"}
OPTIN_FLAGS = {"OFSI_MASKFIX": "0"}            # drapeaux enregistres dans `perf.flags` seulement s'ils different de leur defaut (manifeste par defaut inchange)


def perf_provenance():
    """STR-063 : voie d'execution EFFECTIVE (drapeaux normalises avec leurs defauts, empreinte de l'adaptateur, commit moteur, binaire natif) ; entre dans le manifeste -> reprise refusee si la voie change."""
    import subprocess
    root = pathlib.Path(__file__).resolve().parents[2]
    h = hashlib.sha256()
    for p in sorted((root / "adapter").rglob("*")):
        if p.is_file() and "node_modules" not in p.parts: h.update(str(p.relative_to(root / "adapter")).encode()); h.update(p.read_bytes())
    flags = {k: os.environ.get(k, d) for k, d in PERF_DEFAULTS.items()}
    _t = os.environ.get("OFSI_TICKS"); flags["OFSI_TICKS"] = _t.strip() if _t is not None else ("0" if flags["OFSI_FAST"].strip() in ("", "0") else "1")   # surcharges de ticks (adapter/ticks.mts) : suit OFSI_FAST sauf OFSI_TICKS explicite
    nat = flags["OFSI_NATIVE_PATH"]
    try: eng = subprocess.run(["git", "-C", str(root / "vendor" / "openfront-engine"), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception: eng = ""
    # STR-065 : code REELLEMENT execute par le daemon (copie vendor/openfront-engine/osi, ou OFSI_DAEMON), et etat du moteur (modifications locales non commitees)
    h2 = hashlib.sha256(); osi = pathlib.Path(os.environ.get("OFSI_DAEMON") or (root / "vendor" / "openfront-engine" / "osi" / "daemon.mts")).resolve()
    osi = osi.parent if osi.is_file() else osi
    if osi.is_dir():
        for q in sorted(osi.rglob("*")):
            if q.is_file() and "node_modules" not in q.parts: h2.update(str(q.relative_to(osi)).encode()); h2.update(q.read_bytes())
    try: dirty = subprocess.run(["git", "-C", str(root / "vendor" / "openfront-engine"), "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception: dirty = "?"
    # Drapeaux OPT-IN ajoutes apres coup (2026-12-07) : enregistres SEULEMENT s'ils sont demandes, pour que le manifeste des voies par defaut reste IDENTIQUE (reprises existantes intactes).
    for k, d in OPTIN_FLAGS.items():
        v = os.environ.get(k, d)
        if v != d: flags[k] = v
    nat_default = root / "native" / "ofsi_kernels" / "ofsi_kernels.node"         # chemin charge par adapter/fast.mts quand OFSI_NATIVE=1 sans OFSI_NATIVE_PATH (../../../native depuis vendor/openfront-engine/osi)
    eff = {}                                                                                                   # STR-085 : valeur EFFECTIVE des drapeaux d'integrite (celle lue par les modules), pas seulement l'environnement demande
    try:
        from ofsi.rl2 import model as _Mo, env2_multi as _Em
        eff = {"OFSI_MASKSTOP": bool(_Mo.MASKSTOP), "OFSI_PARAMMASK": bool(_Mo.PARAMMASK), "OFSI_NSTART_FIX": bool(_Em.NSTART_FIX)}
        from ofsi.rl2 import space as _Sp
        if _Sp.MASKFIX: eff["OFSI_MASKFIX"] = True                                                              # cle additive : absente sur la voie par defaut
    except Exception as e: eff = {"erreur": repr(e)[:80]}
    # Binaire natif (STR-063/083) : hash du fichier que fast.mts CHARGERAIT, y compris le chemin par defaut (auparavant : None sans OFSI_NATIVE_PATH). Sans OFSI_NATIVE=1 : None (inchange).
    nat_file = nat if nat else (str(nat_default) if flags["OFSI_NATIVE"] == "1" else "")
    return {"flags": flags, "effective": eff, "executed_daemon_sha256": h2.hexdigest() if osi.is_dir() else None, "engine_dirty": bool(dirty), "adapter_sha256": h.hexdigest(), "engine_commit": eng, "native_sha256": (sha256_file(nat_file) if nat_file and os.path.isfile(nat_file) else None),
            **({"native_requested_missing": nat_file} if flags["OFSI_NATIVE"] == "1" and not (nat_file and os.path.isfile(nat_file)) else {})}      # natif demande mais fichier absent : fast.mts retombe sur TS (repli visible ici)


def native_handshake(proc):
    """Etat natif REELLEMENT obtenu par un daemon lance (demande / charge / erreur), via la commande `fastinfo` (adapter/daemon.mts). A enregistrer dans les resultats d'une
    evaluation qui utilise OFSI_NATIVE=1 : le hash du fichier ne prouve pas qu'il a ete charge (repli TS silencieux en cas d'echec d'import)."""
    r = proc.call("fastinfo"); n = r.get("native") or {}
    return {"requested": bool(n.get("requested")), "loaded": bool(n.get("loaded")), "error": n.get("error")}


def make_manifest(a, specs):
    return {"schema": 2, "agent": a.agent, "agent_sha256": sha256_file(a.agent) if os.path.isfile(a.agent) else None, "agent_files_sha256": {f: sha256_file(f) for f in agent_files(a.agent)}, "spawnfeat": os.environ.get("OFSI_SPAWNFEAT", "legacy"), "n_players": os.environ.get("OFSI_N_PLAYERS", ""), "agg": os.environ.get("OFSI_AGG", ""), "horizon": a.horizon, "seed0": a.seed0, "maps": a.maps, "bots": a.bots, "difficulties": a.difficulties, "games": a.games,
            "obs": os.environ.get("OFSI_OBS", "v2"), "fracs": os.environ.get("OFSI_FRACS", ""), "specs_sha256": hashlib.sha256(json.dumps(specs, sort_keys=True).encode()).hexdigest(), "perf": perf_provenance()}


def _atomic_write(path, text):
    tmp = pathlib.Path(str(path) + ".tmp"); tmp.write_text(text, encoding="utf-8"); os.replace(tmp, path)


def load_partial(part, meta_path, meta, adopt=False):
    """Retourne la liste des lignes VALIDES deja jouees (sans erreur) ; ecrit/valide le manifeste ; leve ResumeRefused en cas d'incompatibilite."""
    part, meta_path = pathlib.Path(part), pathlib.Path(meta_path)
    if not part.exists() or not part.read_text().strip():
        _atomic_write(meta_path, json.dumps(meta, indent=1)); return []
    if not meta_path.exists():
        if not adopt: raise ResumeRefused(f"{part} existe sans manifeste d'identite ; relancer avec --adopt-unmanifested-partial si, et seulement si, il provient exactement des memes parametres, ou changer --out")
        _atomic_write(meta_path, json.dumps(meta, indent=1))
    old = json.loads(meta_path.read_text()); diff = sorted(k for k in set(old) | set(meta) if old.get(k) != meta.get(k))
    if diff: raise ResumeRefused("manifeste different sur " + ", ".join(f"{k} ({old.get(k)!r} -> {meta.get(k)!r})" for k in diff) + " ; utiliser un autre --out")
    rows, errs, bad = {}, [], 0
    for l in part.read_text().splitlines():
        if not l.strip(): continue
        try: r = json.loads(l)
        except Exception: bad += 1; continue
        if "spec" not in r: bad += 1; continue
        if "error" in r: errs.append(r); continue
        rows[r["spec"]["_id"]] = r
    if errs:
        with open(str(part).replace(".partial.jsonl", "") + ".errors.jsonl", "a") as f:
            for r in errs: f.write(json.dumps(r) + "\n")
    if bad or errs: print(f"reprise : {bad} ligne(s) tronquee(s)/invalide(s) ignoree(s), {len(errs)} partie(s) en erreur rejouee(s)", flush=True)
    _atomic_write(part, "".join(json.dumps(r) + "\n" for r in rows.values())); return list(rows.values())


class SwitchAgent:
    """Echange d'agent a etat egal : A decide jusqu'a la decision K (nombre d'appels a act), B ensuite. Seul l'agent ACTIF appelle `act` (l'autre ne voit PAS les observations intermediaires : correct pour des agents sans etat comme NeuralAgent/TeacherAgent v5 sans memoire ; a revoir pour un agent a etat, STR-049). Pas de planificateur."""
    def __init__(self, a, b, k): self.a, self.b, self.k, self.n = a, b, k, 0
    def act(self, obs, st, costs, cands):
        self.n += 1; return (self.a if self.n <= self.k else self.b).act(obs, st, costs, cands)
