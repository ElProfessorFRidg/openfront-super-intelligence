"""Mise a jour de l'AGENT worker (worker.py, runners.py, common/ ...) depuis une version du code SIGNEE et deja verifiee (bundle Ed25519 + SHA-256).

Deux chemins, meme logique :
  - agent >= 1.7 : commande `agent_update` du coordinateur (reponse claim/heartbeat), appliquee seulement sans tache en cours, puis redemarrage ;
  - agents plus anciens : tache `script` (liste blanche) `distributed/worker/self_update.py` executee depuis la version signee.

Securite et surete :
  - la source est TOUJOURS le dossier d'une version installee par prepare_version (signature et empreinte verifiees) ; aucun fichier fourni autrement ;
  - copie d'abord dans un dossier de preparation, puis VALIDATION (import du nouvel agent avec l'interpreteur du worker, version lue) avant tout remplacement ;
  - sauvegarde des fichiers remplaces (worker-data/agent_backup/<ancienne version>) ; au redemarrage, si le nouvel agent echoue 3 fois avant d'avoir
    joint le coordinateur, l'ancien est restaure automatiquement (retour arriere) ;
  - les lanceurs en cours d'execution (START_WORKER.bat, START_WORKER_SERVICE.bat) ne sont jamais reecrits (cmd.exe relit un .bat pendant qu'il tourne) ;
  - installation par les EXE (OFSI-Setup, PyInstaller) : l'EXE n'est jamais modifie ; le nouvel agent (code Python de la version signee) est pose dans
    `<dossier>/agent/` et l'EXE le charge A LA PLACE de son code embarque quand il est plus recent (`OFSI-Setup worker-run`, voir overlay_dir) ;
    validation par l'EXE lui-meme, meme sauvegarde / retour arriere. Un Setup plus recent relance sur le PC reprend la main (version embarquee >= agent/).
Bibliotheque standard uniquement (s'execute aussi sous les anciens agents)."""
import json, os, pathlib, re, shutil, subprocess, sys, time
from distributed.common.protocol import hidden_kwargs

PENDING = "agent_update.json"
MAX_START_ATTEMPTS = 3
RUNNING_LAUNCHERS = {"START_WORKER.bat", "START_WORKER_SERVICE.bat"}
VER_RX = re.compile(r'^AGENT_VERSION\s*=\s*"([0-9]+(?:\.[0-9]+)*)"', re.M)


def vkey(v):
    try: return tuple(int(x) for x in str(v or "0").split("."))
    except ValueError: return (0,)


def agent_version(root):
    """Version de l'agent installe dans `root` (lue dans le fichier, sans l'importer) ou '' si absent."""
    try: m = VER_RX.search((pathlib.Path(root) / "distributed/worker/worker.py").read_text(encoding="utf-8"))
    except OSError: return ""
    return m.group(1) if m else ""


def exe_install(pkg):
    """Dossier d'une installation OFSI-Setup (EXE) ?"""
    pkg = pathlib.Path(pkg)
    return bool(getattr(sys, "frozen", False)) or (pkg / "bin" / "OFSI-Setup.exe").is_file() or (pkg / "bin" / "OFSI-Setup").is_file()


def agent_root(pkg):
    """Ou vit l'agent remplacable : le dossier du paquet (ZIP historique) ou `<dossier>/agent` (installation EXE)."""
    return pathlib.Path(pkg) / "agent" if exe_install(pkg) and not (pathlib.Path(pkg) / "distributed/worker/worker.py").is_file() else pathlib.Path(pkg)


def files(src, exe=False):
    """(source, destination relative) de l'agent dans une version : meme disposition que le paquet ZIP (make_package). `exe` : agent pour un EXE
    (ajoute distributed/exe, utilise par le worker sous l'EXE ; jamais les scripts du paquet)."""
    src = pathlib.Path(src); d = src / "distributed"
    for sub in ("__init__.py", "allowed_scripts.json", "common", "worker") + (("exe",) if exe else ()):
        p = d / sub
        if not p.exists(): continue
        for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
            if not f.is_file() or "__pycache__" in f.parts or f.suffix == ".pyc": continue
            rel = f.relative_to(src)
            if rel.parts[:3] == ("distributed", "worker", "package"):
                if exe or f.name in RUNNING_LAUNCHERS: continue
                yield f, pathlib.Path(f.name)                       # scripts du paquet : a la racine de la distribution
            else: yield f, rel


def check_root(root):
    """Dossier d'un agent installe depuis le paquet ZIP (ou un checkout) ? Sinon : raison."""
    root = pathlib.Path(root)
    if root.name == "agent" and exe_install(root.parent): return ""                 # installation EXE : agent/ peut etre vide (agent embarque)
    if not (root / "distributed/worker/worker.py").is_file(): return "agent introuvable (installation par les EXE ? utiliser OFSI-Updater)"
    if not (root / "worker.json").is_file(): return "worker.json absent du dossier de l'agent"
    return ""


def stage(src, base, exe=False):
    st = pathlib.Path(base) / "agent_stage"; shutil.rmtree(st, ignore_errors=True)
    for f, rel in files(src, exe):
        dst = st / rel; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, dst)
    return st


def validate(stage_dir, python, exe=False):
    """Importe le nouvel agent avec l'interpreteur du worker (dossier de preparation seul sur le chemin). Retourne sa version ; leve si invalide.
    `exe` : `python` est l'EXE OFSI-Setup, qui charge le dossier par-dessus son code embarque (`worker-run --agent-validate`)."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); import distributed.worker.worker as w, distributed.worker.runners, distributed.common.protocol; print('AGENT=' + w.AGENT_VERSION)"
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    if exe: env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    cmd = [python, "worker-run", "--agent-validate", str(stage_dir)] if exe else [python, "-B", "-c", code, str(stage_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env, cwd=str(stage_dir), **hidden_kwargs())
    m = re.search(r"AGENT=([0-9.]+)", r.stdout or "")
    if r.returncode != 0 or not m: raise RuntimeError("nouvel agent invalide (import en echec) : " + ((r.stderr or r.stdout or "").strip().splitlines() or ["?"])[-1][:300])
    return m.group(1)


def _replace(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True); tmp = dst.with_name(dst.name + ".ofsi_new"); shutil.copy2(src, tmp)
    for i in range(20):
        try: os.replace(tmp, dst); return
        except PermissionError:
            if i == 19: raise
            time.sleep(0.25)


def apply(stage_dir, root, base, old, new, source_version):
    """Sauvegarde puis remplace fichier par fichier ; ecrit l'etat « en attente » consulte au redemarrage (retour arriere automatique)."""
    root, base, stage_dir = pathlib.Path(root), pathlib.Path(base), pathlib.Path(stage_dir)
    bk = base / "agent_backup" / f"{old or 'inconnu'}_{time.strftime('%Y%m%d_%H%M%S')}"; changed, added = [], []
    for f in sorted(p for p in stage_dir.rglob("*") if p.is_file()):
        rel = f.relative_to(stage_dir); cur = root / rel
        if cur.is_file():
            if cur.read_bytes() == f.read_bytes(): continue
            (bk / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(cur, bk / rel); changed.append(rel.as_posix())
        else: added.append(rel.as_posix())
    state = {"from": old, "to": new, "source_version": source_version, "backup": str(bk), "changed": changed, "added": added, "attempts": 0, "t": time.time(),
             "root": str(root)}                                           # lu par la garde (superviseur, gardien) : retour arriere sans code du nouvel agent
    (base / PENDING).write_text(json.dumps(state, indent=1))          # AVANT le remplacement : un arret brutal pendant la copie se rattrape au demarrage
    for rel in changed + added: _replace(stage_dir / rel, root / rel)
    shutil.rmtree(stage_dir, ignore_errors=True)
    _prune(base)
    return state


def _prune(base, keep=3):
    d = pathlib.Path(base) / "agent_backup"
    if not d.is_dir(): return
    for p in sorted((x for x in d.iterdir() if x.is_dir()), key=lambda x: x.stat().st_mtime, reverse=True)[keep:]: shutil.rmtree(p, ignore_errors=True)


def rollback(root, base, why=""):
    """Meme retour arriere que la garde du superviseur et le gardien (update_guard.rollback : un seul acteur gagne, reprenable)."""
    from distributed.worker import update_guard as UG
    return UG.rollback(base, root, why, by="agent") is not None


def on_start(root, base):
    """Appele tout au debut du worker. Retourne ('', None) normalement ; ('rollback', etat) si le nouvel agent a echoue trop de fois (ancien restaure :
    il faut redemarrer pour l'utiliser)."""
    p = pathlib.Path(base) / PENDING
    if not p.exists(): return "", None
    try: st = json.loads(p.read_text())
    except (OSError, ValueError): p.unlink(missing_ok=True); return "", None
    st["attempts"] = int(st.get("attempts", 0)) + 1; p.write_text(json.dumps(st, indent=1))
    if st["attempts"] > MAX_START_ATTEMPTS:
        rollback(root, base, f"{MAX_START_ATTEMPTS} demarrages sans joindre le coordinateur"); return "rollback", st
    return "", st


def commit(base):
    """Le nouvel agent a joint le coordinateur : la mise a jour est definitive (la sauvegarde reste disponible)."""
    base = pathlib.Path(base); p = base / PENDING; c = base / "agent_update.commit.json"
    try: os.replace(p, c)                                                 # renommage atomique : jamais en meme temps qu'un retour arriere de la garde
    except OSError: return None                                           # rien en attente, ou retour arriere deja engage
    try: st = json.loads(c.read_text())
    except (OSError, ValueError): st = {}
    st["committed"] = time.time(); (base / "agent_update_last.json").write_text(json.dumps(st, indent=1)); c.unlink(missing_ok=True)
    for f in ("agent_update_guard.json", "agent_update_probe.json"): (base / f).unlink(missing_ok=True)
    return st


def update_from(src, root, base, python, log=print):
    """Chaine complete : controle -> preparation -> validation -> sauvegarde + remplacement. Retourne un rapport (dict)."""
    root = agent_root(root); exe = root.name == "agent" and exe_install(root.parent)
    why = check_root(root)
    if why: return {"ok": False, "skipped": True, "reason": why}
    old = agent_version(root); offered = agent_version(src)
    if exe:                                                                      # agent/ vide ou plus ancien que l'EXE : la reference est l'agent embarque
        from distributed.worker import worker as _w
        if vkey(_w.AGENT_VERSION) > vkey(old or "0"): old = _w.AGENT_VERSION
    if not offered: return {"ok": False, "reason": "la version source ne contient pas d'agent"}
    if vkey(offered) <= vkey(old): return {"ok": True, "skipped": True, "reason": f"deja a jour (agent {old}, propose {offered})", "from": old, "to": old}
    st = stage(src, base, exe); log(f"mise a jour de l'agent {old} -> {offered} : fichiers prepares, validation...")
    new = validate(st, python, exe)
    if new != offered: raise RuntimeError(f"version validee {new} differente de la version annoncee {offered}")
    state = apply(st, root, base, old, new, pathlib.Path(src).name)
    bk = "<work_dir>/agent_backup/" + pathlib.Path(state["backup"]).name          # jamais de chemin absolu (nom d'utilisateur) dans les journaux remontes
    log(f"agent {old} -> {new} installe ({len(state['changed'])} fichier(s) modifie(s), {len(state['added'])} ajoute(s)) ; sauvegarde : {bk}")
    return {"ok": True, "from": old, "to": new, "changed": len(state["changed"]), "added": len(state["added"]), "backup": bk}


def overlay_dir(home_root, embedded_version):
    """EXE : dossier agent/ a charger A LA PLACE du code embarque, s'il contient un agent PLUS RECENT que celui de l'EXE ; sinon None."""
    d = pathlib.Path(home_root) / "agent"; v = agent_version(d)
    return d if v and vkey(v) > vkey(embedded_version) else None


def activate_overlay(d):
    """Charge le paquet `distributed` depuis `d` (EXE gele) : les modules deja importes sont oublies, un chercheur prioritaire sert `distributed.*`
    depuis `d` ; un module absent de `d` (ex. distributed.exe.nativegui) reste servi par l'EXE."""
    import importlib.machinery
    d = str(d)
    for name in [m for m in sys.modules if m == "distributed" or m.startswith("distributed.")]: del sys.modules[name]

    class _Finder:
        @staticmethod
        def find_spec(fullname, path=None, target=None):
            if fullname == "distributed": return importlib.machinery.PathFinder.find_spec(fullname, [d])
            if fullname.startswith("distributed."):
                return importlib.machinery.PathFinder.find_spec(fullname, path or [os.path.join(d, *fullname.split(".")[:-1])])
            return None
    sys.meta_path.insert(0, _Finder())
