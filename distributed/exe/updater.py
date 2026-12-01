"""OFSI-Updater : mise a jour transactionnelle des EXE (A/B). Manifeste signe Ed25519 + empreintes SHA-256 + taille, compatibilite plateforme/protocole,
pas de downgrade silencieux, extraction sure, auto-test de la version en attente, activation atomique par pointeur (current.json), healthcheck et rollback automatique.
Ne touche JAMAIS a worker.json, worker-data (identite, jeton, checkpoints, resultats). Un worker en cours est arrete proprement (checkpoint) avant activation."""
import hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tempfile, time, zipfile
from distributed.common import bundle as B
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core, supervisor

KEEP_VERSIONS = 3
PRODUCT = "ofsi-exe"


class UpdateError(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code


def platform_tag():
    m = platform.machine().lower(); m = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}.get(m, m)
    return f"{'windows' if core.IS_WINDOWS else sys.platform.rstrip('0123456789')}-{m}"


def vkey(v):
    try: return tuple(int(x) for x in str(v).split("."))
    except ValueError: raise UpdateError("UPD_MANIFEST", f"version invalide : {v!r}")


def pointer_path(home): return home.versions / "current.json"


def read_pointer(home): return core.read_json(pointer_path(home), {}) or {}


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest()


def verify_manifest(manifest, public_key, current_version=core.EXE_VERSION, allow_downgrade=False):
    if not public_key: raise UpdateError("UPD_NO_KEY", "aucune cle publique de confiance (public_key dans worker.json) : mises a jour refusees")
    if not B.verify_manifest(manifest, public_key): raise UpdateError("UPD_SIGNATURE", "signature du manifeste invalide")
    if manifest.get("product") != PRODUCT: raise UpdateError("UPD_MANIFEST", "manifeste d'un autre produit")
    if manifest.get("platform") != platform_tag(): raise UpdateError("UPD_PLATFORM", f"plateforme {manifest.get('platform')} != {platform_tag()}")
    lo, hi = manifest.get("protocol_min", 1), manifest.get("protocol_max", 1)
    if not (lo <= core.PROTOCOL <= hi): raise UpdateError("UPD_PROTOCOL", f"protocole {core.PROTOCOL} hors de [{lo},{hi}]")
    if not allow_downgrade and vkey(manifest["version"]) <= vkey(current_version): raise UpdateError("UPD_DOWNGRADE", f"{manifest['version']} n'est pas plus recent que {current_version} (rollback explicite : `rollback`)")
    for f in manifest.get("files", []):
        n = f.get("name", "")
        if not n or os.path.isabs(n) or ".." in pathlib.PurePosixPath(n).parts or "\\" in n or ":" in n: raise UpdateError("UPD_MANIFEST", f"nom de fichier interdit : {n!r}")
    return manifest


def stage(home, manifest, package):
    """Extrait le paquet dans app-versions/<version>.staging puis verifie chaque fichier (taille + SHA-256) AVANT toute activation."""
    home.versions.mkdir(parents=True, exist_ok=True)
    final = home.versions / manifest["version"]; tmp = home.versions / (manifest["version"] + ".staging")
    if tmp.exists(): shutil.rmtree(tmp)
    tmp.mkdir()
    want = {f["name"]: f for f in manifest["files"]}
    try:
        with zipfile.ZipFile(package) as z:
            for info in z.infolist():
                if info.is_dir(): continue
                n = info.filename
                if n not in want: raise UpdateError("UPD_UNEXPECTED_FILE", f"fichier hors manifeste : {n}")
                dest = (tmp / n).resolve()
                if tmp.resolve() not in dest.parents: raise UpdateError("UPD_UNSAFE_PATH", f"chemin non sur : {n}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(dest, "wb") as out: shutil.copyfileobj(src, out)
        for n, f in want.items():
            p = tmp / n
            if not p.is_file(): raise UpdateError("UPD_MISSING_FILE", f"fichier manquant : {n}")
            if p.stat().st_size != f["size"] or sha256_of(p) != f["sha256"]: raise UpdateError("UPD_HASH", f"empreinte ou taille invalide : {n}")
            if not core.IS_WINDOWS and f.get("exec"): p.chmod(0o755)
    except zipfile.BadZipFile: shutil.rmtree(tmp, ignore_errors=True); raise UpdateError("UPD_HASH", "paquet corrompu")
    except UpdateError: shutil.rmtree(tmp, ignore_errors=True); raise
    if final.exists(): shutil.rmtree(final)
    os.replace(tmp, final)
    return final


def selftest(version_dir, manifest, timeout=30, runner=None):
    """Execute la version en attente (`<entree> version --json`) avec le compte courant : doit annoncer la version attendue et le meme protocole."""
    entry = manifest.get("entry")
    if not entry: return True, "pas d'entree executable declaree (paquet de donnees)"
    cmd = [str(version_dir / entry), "version", "--json"] if not entry.endswith(".py") else [sys.executable, str(version_dir / entry), "version", "--json"]
    try:
        r = (runner or subprocess.run)(cmd, capture_output=True, text=True, timeout=timeout, env={**os.environ, "OFSI_NO_REEXEC": "1", "PYINSTALLER_RESET_ENVIRONMENT": "1"}, **hidden_kwargs())
        info = json.loads(r.stdout)              # sortie JSON complete (indentee), pas la derniere ligne
        if r.returncode == 0 and info.get("version") == manifest["version"] and info.get("protocol") == core.PROTOCOL: return True, "ok"
        return False, f"auto-test : version/protocole inattendus ({info})"
    except Exception as e: return False, f"auto-test impossible : {e}"[:200]


def activate(home, version, previous=None, channel=None):
    """Activation atomique : un seul os.replace sur current.json. Avant : rien n'a change ; apres : la nouvelle version est la courante.
    `channel` (facultatif) memorise le canal de la version activee, pour la telemetrie de deploiement."""
    ptr = read_pointer(home)
    core.write_json_atomic(pointer_path(home), {"current": version, "previous": previous if previous is not None else ptr.get("current"), "activated": core.now_iso(), **({"channel": channel} if channel else {})})


def prune(home, keep=KEEP_VERSIONS):
    ptr = read_pointer(home); protect = {ptr.get("current"), ptr.get("previous")}
    vs = sorted([d for d in home.versions.iterdir() if d.is_dir() and not d.name.endswith(".staging") and d.name not in protect], key=lambda d: vkey(d.name), reverse=True) if home.versions.exists() else []
    removed = []
    for d in vs[max(0, keep - len([p for p in protect if p])):]: shutil.rmtree(d, ignore_errors=True); removed.append(d.name)
    return removed


def update(home, manifest_path, package_path, public_key=None, drain=True, allow_downgrade=False, dry_run=False, wait=180, current_version=None, runner=None):
    """Mise a jour transactionnelle ; le dernier resultat (ok / rollback / erreur) est conserve dans supervisor/update-state.json (cle `last`) pour la telemetrie."""
    try: r = _update(home, manifest_path, package_path, public_key, drain, allow_downgrade, dry_run, wait, current_version, runner)
    except UpdateError as e:
        if not dry_run and not getattr(e, "rolled_back", False): _record_last(home, "erreur", None, str(e), e.code)
        raise
    if not dry_run: _record_last(home, "ok", r["to"], "", None)
    return r


def _update(home, manifest_path, package_path, public_key, drain, allow_downgrade, dry_run, wait, current_version, runner):
    manifest = json.loads(pathlib.Path(manifest_path).read_text(encoding="utf-8"))
    cfg = core.read_json(home.config, {}) or {}
    ptr = read_pointer(home); cur = current_version or ptr.get("current") or core.EXE_VERSION
    verify_manifest(manifest, public_key if public_key is not None else cfg.get("public_key", ""), cur, allow_downgrade)
    pkg = pathlib.Path(package_path)
    if not pkg.is_file(): raise UpdateError("UPD_MISSING_FILE", f"paquet introuvable : {pkg}")
    if manifest.get("package_sha256") and sha256_of(pkg) != manifest["package_sha256"]: raise UpdateError("UPD_HASH", "empreinte du paquet invalide")
    plan = {"from": cur, "to": manifest["version"], "channel": manifest.get("channel", "stable"), "platform": manifest["platform"], "files": len(manifest["files"])}
    if dry_run: return {"ok": True, "dry_run": True, **plan}
    vdir = stage(home, manifest, pkg)
    ok, why = selftest(vdir, manifest, runner=runner)
    if not ok: shutil.rmtree(vdir, ignore_errors=True); raise UpdateError("UPD_SELFTEST", why)
    was_running = supervisor.status(home)["running"]
    if was_running:
        if not drain: raise UpdateError("UPD_BUSY", "un worker est en cours : relancer avec --drain (arret propre avec checkpoint) ou l'arreter d'abord")
        r = supervisor.request_stop(home, wait)
        if not r["ok"]: raise UpdateError("UPD_BUSY", "le worker n'a pas pu s'arreter proprement : mise a jour annulee, rien n'a ete modifie")
    old = dict(ptr)
    try:
        activate(home, manifest["version"], ptr.get("current") or cur, manifest.get("channel", "stable"))
        ok, why = selftest(vdir, manifest, runner=runner)                 # healthcheck apres activation
        if not ok: raise UpdateError("UPD_HEALTH", why)
    except Exception as e:
        _record_failure(home, manifest["version"], str(e))
        if old: core.write_json_atomic(pointer_path(home), old)
        else: pointer_path(home).unlink(missing_ok=True)
        _record_last(home, "rollback", manifest["version"], str(e), getattr(e, "code", "UPD_HEALTH"))
        err = UpdateError(getattr(e, "code", "UPD_HEALTH"), f"echec apres activation, retour arriere automatique : {e}"); err.rolled_back = True; raise err
    return {"ok": True, **plan, "restart_needed": was_running, "pruned": prune(home)}


def _record_failure(home, version, why):
    """Disjoncteur local : une version dont l'activation a echoue (puis retour arriere) n'est PAS reessayee automatiquement ; visible dans le Manager."""
    f = home.supervisor_dir / "update-state.json"; st = core.read_json(f, {}) or {}
    st.setdefault("failed", {})[version] = {"time": core.now_iso(), "why": why[:200]}; core.write_json_atomic(f, st)


def _record_last(home, status, version, why, code):
    """Dernier resultat d'une tentative de mise a jour (ok | rollback | erreur), lu par la telemetrie du worker. Ne leve jamais."""
    try:
        f = home.supervisor_dir / "update-state.json"; st = core.read_json(f, {}) or {}
        st["last"] = {"status": status, "version": version, "time": core.now_iso(), "why": (why or "")[:200], "code": code}
        home.supervisor_dir.mkdir(parents=True, exist_ok=True); core.write_json_atomic(f, st)
    except Exception: pass


def failed_versions(home): return set(((core.read_json(home.supervisor_dir / "update-state.json", {}) or {}).get("failed") or {}))


def rollback(home):
    ptr = read_pointer(home)
    prev = ptr.get("previous")
    if not prev or not (home.versions / prev).is_dir(): raise UpdateError("UPD_NO_PREVIOUS", "aucune version precedente saine disponible")
    r = supervisor.status(home)
    if r["running"]: raise UpdateError("UPD_BUSY", "arreter le worker (`stop`) avant le rollback")
    core.write_json_atomic(pointer_path(home), {"current": prev, "previous": ptr.get("current"), "activated": core.now_iso(), "rolled_back": True})
    _record_last(home, "rollback", ptr.get("current"), "rollback explicite", "UPD_MANUAL")
    return {"ok": True, "current": prev, "was": ptr.get("current")}


def maybe_reexec(home, argv):
    """Si une version activee existe (pointeur) et differe de l'executable en cours, la lancer a sa place. Evite les boucles (OFSI_REEXECED)."""
    if not core.FROZEN or os.environ.get("OFSI_NO_REEXEC") or os.environ.get("OFSI_REEXECED"): return None
    ptr = read_pointer(home); cur = ptr.get("current")
    if not cur: return None
    me = pathlib.Path(sys.executable).resolve()
    rel = pathlib.Path(me.parent.name) / me.name if (me.parent / "_internal").is_dir() else pathlib.Path(me.name)        # EXE onedir : <nom>/<nom>.exe
    target = home.versions / cur / rel
    if not target.is_file() or target.resolve() == me: return None
    return subprocess.call([str(target)] + argv, env={**os.environ, "OFSI_REEXECED": "1", "PYINSTALLER_RESET_ENVIRONMENT": "1"})


def bootstrap_install(home, source_dir=None, version=None):
    """`install` : copie les EXE voisins (ou source_dir) dans <home>/app-versions/<version>/ et active cette version (meme mecanisme A/B que les mises a jour),
    puis place des lanceurs stables dans <home>/bin (copie de l'EXE : il redirige vers la version active). Idempotent ; ne touche ni config ni donnees."""
    version = version or core.EXE_VERSION
    src = pathlib.Path(source_dir) if source_dir else pathlib.Path(sys.executable).resolve().parent
    names = [p for p in sorted(src.iterdir()) if p.name.startswith("OFSI-") and ((p.is_file() and p.suffix.lower() in ("", ".exe")) or (p.is_dir() and not p.name.startswith("OFSI-Full")))] if src.is_dir() else []
    if core.FROZEN and not names: names = [pathlib.Path(sys.executable).resolve()]
    if not names: raise UpdateError("UPD_MISSING_FILE", f"aucun executable OFSI-* dans {src}")
    vdir = home.versions / version; tmp = home.versions / (version + ".staging"); home.versions.mkdir(parents=True, exist_ok=True)
    if tmp.exists(): shutil.rmtree(tmp)
    tmp.mkdir()
    for n in names: shutil.copytree(n, tmp / n.name) if n.is_dir() else shutil.copy2(n, tmp / n.name)
    if vdir.exists(): shutil.rmtree(vdir)
    os.replace(tmp, vdir)
    (home.root / "bin").mkdir(parents=True, exist_ok=True)
    for n in names:
        dst = home.root / "bin" / n.name
        if dst.is_dir(): shutil.rmtree(dst)
        shutil.copytree(n, dst) if n.is_dir() else shutil.copy2(n, dst)
    activate(home, version, read_pointer(home).get("current"))
    return {"ok": True, "version": version, "files": [n.name for n in names], "bin": str(home.root / "bin")}


def link_bin(home, version):
    """Lanceurs stables <home>/bin : copie des OFSI-* de la version active (ils redirigent vers la version courante apres chaque mise a jour)."""
    src = home.versions / version; dst = home.root / "bin"; dst.mkdir(parents=True, exist_ok=True)
    for p in sorted(src.iterdir()):
        if not p.name.startswith("OFSI-"): continue
        t = dst / p.name
        if p.is_dir():
            if t.exists(): shutil.rmtree(t)
            shutil.copytree(p, t)
        else: shutil.copy2(p, t)
