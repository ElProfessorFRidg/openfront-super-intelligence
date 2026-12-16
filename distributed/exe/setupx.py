"""OFSI-Setup : inventaire borne des runtimes, verification (--check), reparation (--repair), configuration/enrolement local, migration v1.4 avec sauvegarde et retour arriere.
Ne telecharge et n'installe rien sans --install-runtime explicite ; ne touche jamais aux checkpoints, au jeton ni a l'identite du worker ; aucun secret dans la sortie."""
import getpass, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, time
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core
from distributed.worker import hw as HW

MIN_PY = (3, 12)                       # verrou : networkx 3.7 exige Python >= 3.12 (torch 2.15 : >= 3.11) ; un Python 3.11 du PC faisait echouer pip (retour d'un vrai PC Windows) -> Python 3.13 installe automatiquement a la place
MIN_DISK_GB = 5.0


def _run(cmd, timeout=20, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, **hidden_kwargs())
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e: return -1, str(e)


def python_candidates(runtime_root="", configured=""):
    """Inventaire borne (aucun scan de disque) : configure, runtime du projet, PATH, py launcher, puis les environnements
    d'autres outils (conda, pyenv, uv, venv : voir other_envs). Ecarte les alias du Microsoft Store."""
    out = []; seen = set()
    def add(path, src):
        if not path: return
        p = str(pathlib.Path(path))
        low = p.lower()
        if "windowsapps" in low and low.endswith("python.exe"):                 # alias Store : ouvre le Store au lieu de lancer Python
            return
        key = os.path.normcase(os.path.realpath(p)) if os.path.exists(p) else os.path.normcase(p)
        if key in seen: return
        seen.add(key); out.append({"path": p, "source": src})
    if configured: add(HW.find_python("", configured), "config")
    if runtime_root:
        r = pathlib.Path(runtime_root)
        for c in (".venv/bin/python", ".venv/Scripts/python.exe", ".venv-gpu/Scripts/python.exe", ".venv-gpu/bin/python", "python/python.exe"):
            if (r / c).exists(): add(r / c, "runtime")
    for n in (("python.exe", "python") if core.IS_WINDOWS else ("python3", "python")): add(shutil.which(n), "PATH")
    if core.IS_WINDOWS:                                                         # emplacements standard (winget / python.org par utilisateur ou machine, installation OFSI)
        la = os.environ.get("LOCALAPPDATA", ""); pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        for v in ("314", "313", "312", "311"):
            for base in ((pathlib.Path(la) / "Programs" / "Python" / f"Python{v}") if la else None, pathlib.Path(pf) / f"Python{v}",
                         (pathlib.Path(la) / "OFSI" / "python" / f"Python{v}") if la else None):
                if base and (base / "python.exe").is_file(): add(base / "python.exe", "standard")
    if core.IS_WINDOWS and shutil.which("py"):                                  # py launcher : Python 3 reel, y compris installe hors PATH
        rc, o = _run(["py", "-3", "-c", "import sys;print(sys.executable)"], 15)
        if rc == 0 and o.strip(): add(o.strip().splitlines()[-1], "py-launcher")
    if not core.FROZEN: add(sys.executable, "self")
    # Pythons tucked away in other tools' environments (conda, pyenv, uv, virtualenvwrapper, projects' .venv): listed AFTER the
    # standard ones, so that they never become the base of a new venv by accident; they matter for reusing an identical PyTorch.
    for path, src in other_envs():
        add(path, src)
    return out


OTHER_ENV_SOURCES = ("conda", "pyenv", "uv", "venv")


def _env_python(d):
    """The interpreter of an environment folder (Windows or POSIX layout), or None."""
    d = pathlib.Path(d)
    for c in (("python.exe", "Scripts/python.exe") if core.IS_WINDOWS else ("bin/python3", "bin/python")):
        if (d / c).is_file():
            return d / c
    return None


def other_envs(home=None, environ=None, max_projects=60):
    """Bounded inventory of the environments other tools keep, one folder level deep (no disk scan):
    conda / mamba / miniforge (envs/* and the base), pyenv and pyenv-win versions, uv-managed Pythons,
    virtualenvwrapper (~/.virtualenvs/*) and the .venv / venv of projects in the usual code folders.
    Returns [(path, source)]."""
    env = os.environ if environ is None else environ
    hm = pathlib.Path(home) if home else pathlib.Path.home()
    la, ad = env.get("LOCALAPPDATA", ""), env.get("APPDATA", "")
    out = []

    def envs_of(root, src):
        root = pathlib.Path(root)
        if not root.is_dir():
            return
        py = _env_python(root)
        if py:
            out.append((py, src))
        sub = root / "envs"
        if sub.is_dir():
            for e in sorted(sub.iterdir())[:max_projects]:
                py = _env_python(e)
                if py:
                    out.append((py, src))

    # conda family: active env, CONDA_EXE's install, the usual install folders
    if env.get("CONDA_PREFIX"):
        envs_of(env["CONDA_PREFIX"], "conda")
    if env.get("CONDA_EXE"):
        envs_of(pathlib.Path(env["CONDA_EXE"]).resolve().parent.parent, "conda")
    for name in ("miniconda3", "anaconda3", "miniforge3", "mambaforge", "micromamba", "Miniconda3", "Anaconda3"):
        for base in (hm, pathlib.Path(la) if la else None, pathlib.Path("C:/ProgramData") if core.IS_WINDOWS else None):
            if base:
                envs_of(base / name, "conda")
    # pyenv / pyenv-win
    for vroot in (hm / ".pyenv" / "versions", hm / ".pyenv" / "pyenv-win" / "versions",
                  pathlib.Path(env["PYENV_ROOT"]) / "versions" if env.get("PYENV_ROOT") else None):
        if vroot and vroot.is_dir():
            for v in sorted(vroot.iterdir())[:max_projects]:
                py = _env_python(v)
                if py:
                    out.append((py, "pyenv"))
    # uv-managed Pythons
    for uroot in ((pathlib.Path(ad) / "uv" / "python") if ad else None, hm / ".local" / "share" / "uv" / "python",
                  pathlib.Path(env["UV_PYTHON_INSTALL_DIR"]) if env.get("UV_PYTHON_INSTALL_DIR") else None):
        if uroot and uroot.is_dir():
            for v in sorted(uroot.iterdir())[:max_projects]:
                py = _env_python(v)
                if py:
                    out.append((py, "uv"))
    # virtualenvwrapper, and projects' own .venv / venv in the usual code folders
    for vroot in (hm / ".virtualenvs", pathlib.Path(env["WORKON_HOME"]) if env.get("WORKON_HOME") else None):
        if vroot and vroot.is_dir():
            for v in sorted(vroot.iterdir())[:max_projects]:
                py = _env_python(v)
                if py:
                    out.append((py, "venv"))
    for code in (hm / "source" / "repos", hm / "Documents", hm / "Desktop", hm / "projects", hm / "Projects", hm / "dev", hm / "code"):
        if not code.is_dir():
            continue
        try:
            projects = sorted(p for p in code.iterdir() if p.is_dir())[:max_projects]
        except OSError:
            continue
        for proj in projects:
            for vn in (".venv", "venv", ".venv-gpu"):
                py = _env_python(proj / vn)
                if py:
                    out.append((py, "venv"))
    return out


def probe_python(path):
    rc, out = _run([path, "-c", "import sys,platform,struct;print(sys.version.split()[0],struct.calcsize('P')*8,platform.machine())"], 15)
    if rc != 0: return {"ok": False, "error": out.strip()[:120]}
    try: v, bits, arch = out.split()[:3]
    except ValueError: return {"ok": False, "error": "sortie inattendue"}
    ver = tuple(int(x) for x in v.split(".")[:2])
    return {"ok": ver >= MIN_PY and bits == "64", "version": v, "bits": int(bits), "arch": arch, **({} if ver >= MIN_PY and bits == "64" else {"error": f"Python >= {MIN_PY[0]}.{MIN_PY[1]} 64 bits requis"})}


def inventory(home, cfg=None, deep=False):
    cfg = cfg or {}
    runtime = cfg.get("runtime_root") or ""
    if runtime and not os.path.isabs(runtime): runtime = str(home.root / runtime)
    pys = []
    for c in python_candidates(runtime, cfg.get("python", "")):
        if c["source"] in OTHER_ENV_SOURCES and not deep:
            pys.append({**c, "ok": None}); continue          # listed, not launched: a PC can hold dozens of venvs (deep=True probes them)
        pr = probe_python(c["path"]); pys.append({**c, **pr})
        if pr["ok"] and len([p for p in pys if p["ok"]]) >= 1 and not deep: break
    good = next((p for p in pys if p["ok"]), None)
    node = HW.find_node(runtime) or ""
    node_v = ""
    if node:
        rc, o = _run([node, "-v"], 10); node_v = o.strip() if rc == 0 else ""
    eng_ok, eng_why = HW.engine_ok(runtime)
    inv = {"python": {"found": bool(good), "selected": good, "candidates": pys},
           "node": {"found": bool(node_v), "path": node, "version": node_v},
           "engine": {"found": eng_ok, "detail": eng_why},
           "gpus": HW.gpus(),
           "runtime_root": runtime}
    if good:
        t = HW.probe_python(good["path"], cwd=runtime or None) if deep else {}
        inv["torch"] = t
    tot, avail = HW.ram_gb(); du = shutil.disk_usage(home.root if home.root.exists() else home.root.parent if home.root.parent.exists() else pathlib.Path.cwd())
    inv["system"] = {"os": f"{platform.system()} {platform.release()}", "arch": platform.machine(), "cpu": HW.cpu_model(), "cores": os.cpu_count(), "ram_gb": tot, "ram_avail_gb": avail, "disk_free_gb": round(du.free / 2**30, 1)}
    return inv


def check(home, cfg=None, deep=False):
    """Rapport de prerequis. `ready` n'est vrai que si TOUT ce qui est necessaire au calcul reel est la : pas de faux succes."""
    cfg = cfg if cfg is not None else core.read_json(home.config, {})
    inv = inventory(home, cfg, deep)
    items = []
    def add(name, ok, level, detail, fix=""): items.append({"name": name, "ok": bool(ok), "level": "ok" if ok else level, "detail": detail, "fix": fix})
    add("config", bool(cfg.get("coordinator")), "error", "worker.json " + ("present" if home.config.exists() else "absent") + (f", coordinateur {core.redact_url(cfg['coordinator'])}" if cfg.get("coordinator") else ", coordinateur non renseigne"),
        "ofsi setup --url https://... --yes (le jeton est saisi localement)")
    add("python", inv["python"]["found"], "error", (inv["python"]["selected"] or {}).get("version", "aucun Python >= %d.%d 64 bits utilisable" % MIN_PY), "Installer Python %d.%d+ ou" % MIN_PY + " fournir un runtime (runtime_root)")
    add("node", inv["node"]["found"], "warn", inv["node"]["version"] or "Node absent (requis pour le moteur OpenFront)", "Lancer le setup du runtime (--install-runtime) ou fournir OFSI_NODE")
    add("engine", inv["engine"]["found"], "warn", inv["engine"]["detail"] or "moteur OpenFront present", "Lancer le setup du runtime (--install-runtime)")
    add("disk", inv["system"]["disk_free_gb"] >= MIN_DISK_GB, "warn", f"{inv['system']['disk_free_gb']} Go libres", f"Liberer au moins {MIN_DISK_GB} Go")
    add("ram", inv["system"]["ram_gb"] >= 4, "warn", f"{inv['system']['ram_gb']} Go", "Au moins 4 Go recommandes")
    if inv["gpus"]: add("gpu", True, "info", ", ".join(g.get("name", "?") for g in inv["gpus"]))
    else:
        gs = HW.gpu_state(retries=0) if deep else {"state": "absent"}
        add("gpu", True, "info", "aucun GPU NVIDIA detecte : calcul CPU" if gs.get("state") == "absent" else gs.get("message", "") + " (calcul CPU en attendant)")
    cuda = bool((inv.get("torch") or {}).get("cuda"))
    if inv["gpus"] and not cuda and cfg.get("use_gpu", (cfg.get("limits") or {}).get("use_gpu", True)) is not False:     # GPU present mais inutilise : jamais affiche comme « OK »
        g = inv["gpus"][0]
        add("cpu_variant", False, "notice", f"CPU alors qu'un GPU NVIDIA est present ({g.get('name', '?')}" + (f", pilote {g['driver']}" if g.get("driver") else "") + ") : le calcul N'UTILISE PAS le GPU",
            "mettre a jour le pilote NVIDIA puis `OFSI-Setup runtime install` (variante automatique) ; le CUDA Toolkit n'est pas utilise")
    else: add("cpu_variant", True, "info", "CUDA" if cuda else "CPU")
    blocking = [i for i in items if not i["ok"] and i["level"] == "error"]
    degraded = [i for i in items if not i["ok"] and i["level"] == "warn"]
    return {"tool": "OFSI-Setup", "version": core.EXE_VERSION, "time": core.now_iso(), "home": str(home.root), "ready": not blocking and not degraded,
            "blocking": [i["name"] for i in blocking], "degraded": [i["name"] for i in degraded], "items": items, "inventory": inv,
            "legacy_v14": detect_v14(home)}


def detect_v14(home):
    """Installation worker 1.4 reutilisable sur place : worker.json + worker-data/state.json (identite, jeton, proxy, checkpoints)."""
    st = core.read_json(home.data / "state.json", {})
    return {"present": home.config.exists() and bool(st), "worker_id": st.get("worker_id") or st.get("id") or "", "has_token": bool(st.get("token")),
            "checkpoints": len(list((home.data).glob("**/ckpt*.pt"))) if home.data.exists() else 0}


def verify_checkpoints(home):
    """Compare chaque ckpt*.pt a son .sha256 (contrat de OpenFront-SI.ps1 doctor). Lecture seule."""
    res = []
    for c in sorted(home.root.glob("runs/**/ckpt_latest.pt")) + sorted(home.data.glob("**/ckpt_latest.pt")):
        side = pathlib.Path(str(c) + ".sha256")
        h = hashlib.sha256()
        with open(c, "rb") as f:
            for ch in iter(lambda: f.read(1 << 20), b""): h.update(ch)
        exp = side.read_text().strip().split()[0].lower() if side.exists() and side.read_text().strip() else ""
        res.append({"path": str(c), "ok": exp == h.hexdigest(), "sha256": h.hexdigest()[:16], "has_sidecar": bool(exp)})
    return res


def backup_config(home, tag="pre-setup"):
    if not home.config.exists(): return None
    home.backups.mkdir(parents=True, exist_ok=True)
    dst = home.backups / f"worker.json.{tag}.{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy2(home.config, dst); return dst


def configure(home, url, name="", proxy="", public_key="", enroll_token="", runtime_root="", use_gpu=True, max_cores=None, force=False, machine_scope=False):
    """Ecrit/complete worker.json. Si une configuration existe : sauvegarde, puis fusion NON destructive (cles existantes conservees sauf celles explicitement donnees).
    Le jeton d'enrolement n'est ecrit que s'il est fourni ; identite et jeton du worker (worker-data/state.json) ne sont jamais touches : pas de double enrolement."""
    home.ensure()
    cur = core.read_json(home.config, None); bak = None
    if cur is not None: bak = backup_config(home)
    cfg = dict(cur or {})
    legacy = bool(cur) and detect_v14(home)["present"]
    def setv(k, v):
        if v not in (None, ""): cfg[k] = v
    setv("coordinator", url.rstrip("/")); setv("name", name); setv("proxy", proxy); setv("public_key", public_key); setv("runtime_root", runtime_root)
    if enroll_token and not (legacy and not force):
        from distributed.exe import secrets as sec
        cfg["enroll_token"] = sec.protect(enroll_token, machine=bool(machine_scope))       # DPAPI (Windows) ; jamais en clair dans worker.json      # worker deja enrole : jeton d'enrolement inutile (et pas de reenrolement)
    cfg.setdefault("work_dir", "worker-data"); cfg.setdefault("limits", {})
    cfg["limits"]["use_gpu"] = bool(use_gpu)
    if max_cores: cfg["limits"]["max_cores"] = int(max_cores)
    core.write_json_atomic(home.config, cfg)
    from distributed.exe import secrets as sec; sec.restrict_file(home.config)
    mig = {"time": core.now_iso(), "backup": str(bak) if bak else None, "kept_identity": legacy, "tool_version": core.EXE_VERSION}
    core.write_json_atomic(home.supervisor_dir / "migration.json", mig)
    return {"config": str(home.config), "backup": mig["backup"], "migrated_in_place": legacy}


def rollback_migration(home):
    mig = core.read_json(home.supervisor_dir / "migration.json", None)
    if not mig or not mig.get("backup") or not pathlib.Path(mig["backup"]).exists(): return False, "aucune sauvegarde de migration"
    shutil.copy2(mig["backup"], home.config)
    return True, f"worker.json restaure depuis {mig['backup']}"


def repair(home, cfg=None, dry_run=False):
    """Repare sans toucher aux checkpoints : dossiers manquants, cles de config absentes (valeurs par defaut), verrou perime. Ne telecharge rien."""
    actions = []
    for d in (home.root, home.data, home.supervisor_dir):
        if not d.exists():
            actions.append(f"creer {d}")
            if not dry_run: d.mkdir(parents=True, exist_ok=True)
    cfg = core.read_json(home.config, None)
    if cfg is not None:
        from distributed.worker.worker import DEFAULTS
        miss = [k for k in DEFAULTS if k not in cfg]
        if miss:
            actions.append("ajouter les cles absentes de worker.json : " + ", ".join(miss))
            if not dry_run: backup_config(home, "pre-repair"); core.write_json_atomic(home.config, {**{k: DEFAULTS[k] for k in miss}, **cfg})
    for stale in ("STOP", "STOPPED"):
        if (home.data / stale).exists() and not _running(home):
            actions.append(f"supprimer le reliquat {stale}")
            if not dry_run: (home.data / stale).unlink()
    rt = _runtime_repair(home, cfg, dry_run)
    if rt: actions.append(rt)
    return {"actions": actions, "dry_run": dry_run, "checkpoints": verify_checkpoints(home)}


def _runtime_repair(home, cfg, dry_run):
    """Runtime installe par OFSI-Setup : verifie chaque etape et refait SEULEMENT celles qui sont defectueuses (jamais les checkpoints)."""
    root = home.root / "runtime"
    if not root.is_dir(): return None
    from distributed.exe import runtime
    for d in sorted(root.iterdir()):
        if not (d / "install.json").exists(): continue
        ins = runtime.Installer(home, d.name, cfg or {}, log=lambda *a: print(*a, file=sys.stderr)); v = ins.verify()
        if v["ok"]: return f"runtime {d.name} : sain"
        if dry_run: return f"runtime {d.name} : etapes a refaire : {', '.join(v['failed_steps'])}"
        r = ins.repair(); return f"runtime {d.name} : refait {', '.join(r.get('repaired', []))} -> {'ok' if r['ok'] else 'ECHEC (voir smoke)'}"
    return None


def _running(home):
    from distributed.exe import supervisor
    return supervisor.status(home)["running"]


def gpu_upgrade_running(home):
    """Une installation GPU detachee est-elle deja en cours ? (fichier pid + processus vivant)"""
    f = home.root / "logs" / "gpu-upgrade.pid"
    try: pid = int(f.read_text().strip())
    except (OSError, ValueError): return None
    try:
        if core.IS_WINDOWS:
            r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, errors="replace", **hidden_kwargs()); alive = str(pid) in r.stdout and "ofsi" in r.stdout.lower()   # PID reutilise par un autre programme apres un redemarrage : pas « en cours »
        else: os.kill(pid, 0); alive = True
    except (OSError, subprocess.SubprocessError): alive = False
    return pid if alive else None


def start_gpu_upgrade(home, variant):
    """Lance `runtime upgrade --variant <cuda>` DETACHE (aucune fenetre, survit a la fermeture de la console) ; sortie ajoutee au journal d'installation."""
    if gpu_upgrade_running(home): return {"ok": True, "pid": gpu_upgrade_running(home), "already": True}
    (home.root / "logs").mkdir(parents=True, exist_ok=True)                # (le fichier pid de l'etape GPU y vit, journaux ou non)
    base = [core.self_exe(home)] if core.FROZEN else [sys.executable, "-X", "utf8", "-m", "distributed.exe"]
    cmd = base + ["--home", str(home.root), "runtime", "upgrade", "--variant", variant]
    from distributed.common import logpolicy
    out = open(home.root / "logs" / "installation.log", "ab") if logpolicy.enabled_home(home.root) else subprocess.DEVNULL   # journaux desactives : rien sur le disque
    kw = {"cwd": str(home.root), "stdin": subprocess.DEVNULL, "stdout": out, "stderr": subprocess.STDOUT, "env": {**os.environ, "PYTHONUNBUFFERED": "1", "PYINSTALLER_RESET_ENVIRONMENT": "1"}}
    if core.IS_WINDOWS: kw.update(hidden_kwargs(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP))
    else: kw["start_new_session"] = True
    try: p = subprocess.Popen(cmd, **kw)
    except OSError as e: return {"ok": False, "error": str(e)}
    (home.root / "logs" / "gpu-upgrade.pid").write_text(str(p.pid)); return {"ok": True, "pid": p.pid}


def gpu_upgrade(home, variant):
    """Corps du processus detache : installe le runtime CUDA (reutilise moteur/Node/npm), et si son test GPU reel reussit, bascule worker.json puis redemarre
    le worker. Sinon le worker reste en CPU. Tout est ecrit dans logs/installation.log."""
    from distributed.exe import supervisor
    def switch(_r):
        if supervisor.status(home)["running"]: supervisor.stop_for_restart(home)
        print("     Worker : " + ("redemarre sur le GPU." if supervisor.start_background(home).get("ok") else "redemarrage impossible (relancez OFSI-Setup)"), flush=True)
    try: return install_runtime(home, variant=variant, staged=False, on_upgrade=switch, _gpu_switch=True)
    finally: (home.root / "logs" / "gpu-upgrade.pid").unlink(missing_ok=True)


def download_proxy(cfg, say=print, extra=()):
    """Teste chaque serveur de telechargement avec la MEME methode que la connexion au coordinateur (proxy systeme PAC/WPAD, variables, direct,
    + routes `extra`, ex. le proxy deja utilise par le worker) ; retourne cfg avec `proxy` = premiere route proxy qui fonctionne (cfg inchange sinon)."""
    from distributed.exe import connect
    say("     Test d'acces aux serveurs de telechargement (meme methode que la connexion au serveur : proxy systeme PAC/WPAD, variables, direct)...")
    chosen = ""; given = cfg.get("proxy", "") if cfg.get("proxy") != "none" else ""
    for name, url in connect.DOWNLOAD_HOSTS:
        r = connect.probe_download(url, given or next((e for e in extra if e), ""), cfg.get("cafile"))
        for st in r["routes"]: say(f"       {name:15} route {st['route']:10} {('OK http ' + str(st.get('http'))) if st['ok'] else ('ECHEC ' + str(st.get('code')) + ' ' + str(st.get('error', '')))[:150]} ({st['ms']} ms)")
        if r["ok"]:
            if r.get("proxy") and not chosen: chosen = r["proxy"]
        else:
            d = r["diagnostic"]; say(f"       {name} INACCESSIBLE : {d.get('message')} -> {d.get('action')}")
    if chosen and not cfg.get("proxy"): cfg = {**cfg, "proxy": chosen}; say(f"     Proxy retenu pour l'installation : {core.redact_url(chosen)} (passe a pip, npm, Node et au moteur)")
    return cfg


def install_runtime(home, runtime_root=None, dry_run=False, variant=None, bundle=None, staged=True, on_ready=None, on_upgrade=None, detach_gpu=False, _gpu_switch=False):
    """Installation NATIVE du runtime (venv + Node + moteur, CPU/CUDA, en ligne ou bundle hors ligne) : voir distributed/exe/runtime.py.
    `staged` (defaut, sans bundle) : si la variante cible est CUDA, on installe D'ABORD la variante CPU (PyTorch ~200 Mo) -> le PC est operationnel en
    quelques minutes (`on_ready`), PUIS la variante CUDA (plusieurs Go) en reutilisant Node / moteur / dependances deja installes ; si son test GPU reel
    reussit on bascule dessus (`on_upgrade`), sinon on reste en CPU avec la raison."""
    from distributed.exe import runtime
    cfg = core.read_json(home.config, {}) or {}
    from distributed.common import logpolicy
    keep = logpolicy.enabled_home(home.root); logf = home.root / "logs" / "installation.log"
    if keep: logf.parent.mkdir(parents=True, exist_ok=True)
    def say(*a):                                               # ecran (immediat) + journal sur disque SEULEMENT si les journaux sont actives
        msg = " ".join(str(x) for x in a); print(msg, flush=True)
        if not keep: return
        try:
            with open(logf, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        except OSError: pass
    say(f"     Journal d'installation : {logf}" if keep else "     Journaux desactives : rien n'est ecrit sur le disque (activer : OFSI-Setup journaux on)")
    if not bundle: cfg = download_proxy(cfg, say)                   # reseau : MEME methode que la connexion au coordinateur, pour CHAQUE serveur de telechargement
    proxy = cfg.get("proxy", "") if cfg.get("proxy") != "none" else ""
    if not variant:
        say("     Detection du GPU NVIDIA et verification des versions de PyTorch publiees (quelques secondes)...")
        ch = runtime.choose_variant(log=say, proxy=proxy); v = ch["variant"]; say(f"     Variante cible : {v} ({ch['reason']})")
        if v == "cpu" and not ch["reason"].startswith("pilote"):
            try:
                gs = HW.gpu_state(retries=0)
                if gs.get("state") not in ("absent", "ok"):
                    say(f"     GPU : {gs['message']}")
                    say("     Le worker reverifie le GPU toutes les 10 minutes : des qu'il repond, PyTorch GPU est installe en arriere-plan et le worker bascule tout seul.")
            except Exception: pass
    else: v = variant
    def run_one(var, title):
        say(f"\n  === {title} : runtime {var} ===")
        ins = runtime.Installer(home, var, cfg, bundle, log=say); ins.pip_log = str(logf.with_name(f"pip-{var}.log")) if keep else None
        if dry_run: return {"ok": True, "dry_run": True, "variant": var, "root": str(ins.p.root), "steps": runtime.STEPS}
        try: r = ins.install()
        except Exception as e:
            say(f"     ERREUR pendant l'installation {var} : {type(e).__name__}: {e}")
            say(f"     Details complets : {logf} et {ins.pip_log}" if keep else "     Pour un journal complet : OFSI-Setup journaux on, puis relancez"); raise
        if r["ok"]:
            c = core.read_json(home.config, {}) or {}
            if c: c["runtime_root"] = str(ins.p.root); core.write_json_atomic(home.config, c)
        else: say(f"     Test reel en echec pour {var} : " + "; ".join(f"{x['name']}={x['detail']}" for x in r.get("smoke", {}).get("checks", []) if not x["ok"])[:400])
        return r
    if bundle or not staged or not runtime.is_cuda(v):
        r = run_one(v, "Installation GPU (arriere-plan)" if _gpu_switch else "Installation")
        if _gpu_switch:
            if r.get("ok") and on_upgrade: say(f"     GPU pret ({v}) : bascule du worker."); on_upgrade(r)
            elif not r.get("ok"):
                cpu_root = home.root / "runtime" / "cpu"; c = core.read_json(home.config, {}) or {}
                if c and cpu_root.is_dir(): c["runtime_root"] = str(cpu_root); core.write_json_atomic(home.config, c)
                say("     Le PC reste en CPU (test GPU en echec, voir ci-dessus).")
        return r
    cpu = run_one("cpu", "Etape 1/2 - moteur + PyTorch CPU (rapide)")
    if not cpu.get("ok"): return cpu
    if on_ready:
        try: on_ready(cpu)
        except Exception as e: say(f"     (demarrage du worker : {e})")
    if detach_gpu:                                              # etape GPU dans un processus INDEPENDANT : la fenetre peut etre fermee, l'installation continue
        r = start_gpu_upgrade(home, v)
        say("     Le PC est OPERATIONNEL en CPU. " + (f"Installation GPU {v} lancee en ARRIERE-PLAN (processus {r.get('pid')}) : vous pouvez FERMER cette fenetre, "
            f"le worker basculera tout seul sur le GPU a la fin. Suivi : {logf}" if r.get("ok") else f"Installation GPU non lancee : {r.get('error')} (relancez OFSI-Setup)"))
        return {**cpu, "gpu_background": r}
    say("     Le PC est OPERATIONNEL en CPU. Installation de la version GPU dans cette fenetre...")
    try: gpu = run_one(v, f"Etape 2/2 - PyTorch GPU {v} (plusieurs Go, reutilise le moteur deja installe)")
    except Exception as e:
        say(f"     Version GPU non installee ({e}) : le PC reste en CPU ; relancez OFSI-Setup pour reessayer."); return {**cpu, "gpu_error": str(e)[:400]}
    if gpu.get("ok"):
        say(f"     GPU pret ({v}) : bascule du worker sur la version GPU.")
        if on_upgrade:
            try: on_upgrade(gpu)
            except Exception as e: say(f"     (redemarrage du worker : {e})")
        return gpu
    c = core.read_json(home.config, {}) or {}
    if c: c["runtime_root"] = cpu["root"]; core.write_json_atomic(home.config, c)                  # le GPU a echoue son test : on garde le CPU qui marche
    say("     Le PC reste en CPU (test GPU en echec, voir ci-dessus).")
    return {**cpu, "gpu_failed": gpu.get("smoke")}


def human(rep):
    L = [f"OFSI-Setup {rep['version']} - dossier {rep['home']}"]
    for i in rep["items"]: L.append(f"  [{ 'OK' if i['ok'] else i['level'].upper() :5}] {i['name']:12} {i['detail']}" + (f"  -> {i['fix']}" if not i["ok"] and i["fix"] else ""))
    notes = [i["name"] for i in rep["items"] if not i["ok"] and i["level"] == "notice"]
    L.append(("PRET pour le calcul reel" + (f" (avec reserve : {', '.join(notes)})." if notes else ".")) if rep["ready"] else "NON PRET : " + ", ".join(rep["blocking"] + rep["degraded"]))
    if rep["legacy_v14"]["present"]: L.append(f"Installation 1.4 detectee (identite conservee, {rep['legacy_v14']['checkpoints']} checkpoint(s)).")
    return "\n".join(L)


def run(args, home):
    as_json = args.json
    if args.rollback_migration:
        ok, msg = rollback_migration(home); core.emit({"ok": ok, "message": msg}, as_json, msg); return core.EXIT_OK if ok else core.EXIT_CONFIG
    if args.install_runtime:
        r = install_runtime(home, args.runtime_root, args.dry_run, None, getattr(args, 'bundle', None)); core.emit(r, as_json, json.dumps(r)); return core.EXIT_OK if r["ok"] else core.EXIT_PREREQ
    if args.repair:
        r = repair(home, dry_run=args.dry_run); core.emit(r, as_json, "\n".join(r["actions"]) or "Rien a reparer."); return core.EXIT_OK
    if getattr(args, "code", None):
        from distributed.common import connect_code as CC
        try: cc = CC.decode(args.code)
        except CC.CodeError as e: core.emit({"ok": False, "error": str(e)}, as_json, f"Code de connexion refuse : {e}"); return core.EXIT_CONFIG
        args.url = cc["url"]; args.public_key = args.public_key or cc["public_key"]; os.environ["OFSI_ENROLL_TOKEN"] = cc["token"]; args.token_file = None
    if args.url:
        if not args.yes and (args.noninteractive or not sys.stdin or not sys.stdin.isatty()):
            core.emit({"ok": False, "error": "consentement requis : ajouter --yes pour ecrire la configuration en mode non interactif"}, as_json, "Consentement requis : ajouter --yes."); return core.EXIT_USAGE
        tok = ""
        if args.token_file:
            try: tok = open(args.token_file, encoding="utf-8").read().strip()
            except OSError as e: core.emit({"ok": False, "error": f"jeton illisible : {e}"}, as_json, f"Jeton illisible : {e}"); return core.EXIT_CONFIG
        tok = tok or os.environ.get("OFSI_ENROLL_TOKEN", "")
        if not tok and not args.noninteractive and sys.stdin and sys.stdin.isatty(): tok = getpass.getpass("Jeton d'enrolement (saisie masquee, facultatif) : ")
        if args.dry_run:
            core.emit({"ok": True, "dry_run": True, "would_write": str(home.config)}, as_json, f"[dry-run] ecrirait {home.config}"); return core.EXIT_OK
        r = configure(home, args.url, args.name or "", args.proxy or "", args.public_key or "", tok, args.runtime_root or "", not args.cpu_only, args.max_cores, args.force, args.machine_scope)
        core.emit({"ok": True, **r}, as_json, f"Configuration ecrite : {r['config']}" + (f" (sauvegarde {r['backup']})" if r["backup"] else "")); return core.EXIT_OK
    rep = check(home, deep=args.deep)
    core.emit(rep, as_json, human(rep)); return core.EXIT_OK if rep["ready"] else core.EXIT_PREREQ
