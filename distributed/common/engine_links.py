"""Liens d'espaces de travail npm du moteur (package.json `workspaces`, ex. node_modules/@openfront/engine-api -> packages/engine-api).

npm les cree en LIENS (Linux) ou en JONCTIONS (Windows). Une copie qui ne les reconnait pas (shutil.copytree, ou un parcours qui ignore les jonctions)
les transforme en vrais dossiers : le moteur ne resout plus ses paquets (« Cannot find package 'resources' imported from
node_modules/@openfront/engine-api/src/Schemas.ts », mesure le 2026-12-02 sur un PC et reproduit en CI Windows). `repair(engine)` remet chaque lien
vers le dossier du paquet DANS ce meme moteur ; idempotent, aucun telechargement."""
import glob, json, os, pathlib, shutil, sys


def _is_link(p):
    try: return os.path.islink(p) or bool(getattr(os.path, "isjunction", lambda _: False)(p))
    except OSError: return False


def _strip(p):
    s = str(p)
    for pre in ("\\\\?\\", "\\??\\"):
        if s.startswith(pre): return s[len(pre):]
    return s


def workspace_packages(engine):
    """[(nom npm, dossier du paquet)] d'apres package.json -> workspaces."""
    engine = pathlib.Path(engine); out = []
    try: ws = json.loads((engine / "package.json").read_text(encoding="utf-8")).get("workspaces") or []
    except (OSError, ValueError): return out
    if isinstance(ws, dict): ws = ws.get("packages") or []
    for pat in ws:
        for d in sorted(glob.glob(os.path.join(glob.escape(str(engine)), pat))):          # [ ] dans le chemin (ex. « Jean [CORP] ») : pas des motifs
            try: name = json.loads((pathlib.Path(d) / "package.json").read_text(encoding="utf-8")).get("name")
            except (OSError, ValueError): continue
            if name: out.append((name, pathlib.Path(d)))
    return out


def _points_to(link, target):
    try: return os.path.normcase(os.path.realpath(_strip(link))) == os.path.normcase(os.path.realpath(_strip(target)))
    except OSError: return False


def _make_link(target, link):
    if sys.platform.startswith("win"):
        import _winapi; _winapi.CreateJunction(_strip(target), _strip(link))
    else: os.symlink(os.path.relpath(target, pathlib.Path(link).parent), link, target_is_directory=True)


def _broken(engine):
    for name, pkg in workspace_packages(engine):
        link = engine / "node_modules" / pathlib.Path(*name.split("/"))
        if not (_is_link(link) and _points_to(link, pkg)): return True
    return False


def repair(engine, log=None, wait_s=120):
    """Retourne la liste des liens recrees (vide = deja correct). Verrou ENTRE PROCESSUS (plusieurs taches/emplacements sur la meme instance) :
    un seul repare, les autres attendent puis reverifient (sinon l'un supprimait le lien que l'autre venait de poser)."""
    engine = pathlib.Path(engine)
    if not (engine / "node_modules").is_dir() or not _broken(engine): return []
    import time
    lock = engine / ".links.lock"; t0 = time.time(); fd = None
    while fd is None:
        try: fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 300: lock.unlink(); continue          # verrou orphelin (processus tue)
            except OSError: pass
            if time.time() - t0 > wait_s: break
            time.sleep(0.3)
    try:
        if not _broken(engine): return []                                                   # repare par un autre processus pendant l'attente
        return _repair(engine, log)
    finally:
        if fd is not None:
            os.close(fd)
            try: lock.unlink()
            except OSError: pass


def _repair(engine, log=None):
    fixed = []
    for name, pkg in workspace_packages(engine):
        link = engine / "node_modules" / pathlib.Path(*name.split("/"))
        if _is_link(link) and _points_to(link, pkg): continue
        if _is_link(link): os.unlink(link) if not sys.platform.startswith("win") else os.rmdir(link)
        elif link.exists(): shutil.rmtree(link)
        link.parent.mkdir(parents=True, exist_ok=True); _make_link(pkg, link); fixed.append(name)
    if fixed and log: log(f"liens d'espaces de travail du moteur recrees : {', '.join(fixed)}")
    return fixed
