"""Runtime d'entrainement isole et verifiable : venv Python (numpy + PyTorch CPU ou CUDA), Node epingle, moteur OpenFront au commit epingle (npm ci).
Disposition (compatible avec hw.find_python / find_node / engine_ok du worker) : <home>/runtime/<variante>/{.venv, node/, vendor/openfront-engine/, install.json}.
Jamais de pip/npm global, jamais de PATH global modifie. Modes : en ligne (telechargements reprenables, empreintes verifiees) ou HORS LIGNE depuis un bundle signe (Full Setup).
Chaque etape est idempotente et marquee dans install.json : la reparation ne refait QUE l'etape defectueuse."""
import hashlib, json, os, pathlib, platform, re, shutil, subprocess, sys, tarfile, tempfile, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from distributed.common import bundle as B, engine_links
from distributed.common.protocol import hidden_kwargs
from distributed.exe import core, transfer

NODE_VERSION = "24.22.3"
NPM_VERSION = "12.2.3"          # le moteur exige npm >=12.1 <13 ; le npm livre avec Node 24.22.3 (11.x) ne convient pas (constate en reel)
NPM_REGISTRY = "https://registry.npmjs.org"
ENGINE_URL = "https://github.com/openfrontio/openfrontio"
ENGINE_COMMIT = "db8bf7c4195bd3e2e4fb7936889dc406b42fe44a"
STEPS = ["venv", "pip", "node", "engine", "npm"]
DISK_NEED_GB = {"cpu": 4.0, "cuda": 9.0}
# Matrice driver -> etiquette de roue CUDA. Point de depart documente, PAS une promesse : le choix est toujours valide par un vrai calcul GPU apres installation (sinon repli CPU).
CUDA_MATRIX = [(580, "cu132"), (580, "cu130"), (570, "cu129"), (570, "cu128"), (560, "cu126"), (525, "cu121")]   # (pilote minimal, variante), du plus recent au plus ancien
# La variante retenue doit AUSSI exister pour la version de torch du verrou et le Python cible : torch 2.15 n'est publie qu'en cpu et cu132 (verifie sur
# download.pytorch.org le 2026-12-02) ; choisir cu128 bloquait l'installation (retour d'un vrai PC Windows).
BLACKWELL_MIN_DRIVER = 570              # RTX 50xx (capacite 12.x) : exige une roue cu128+ et un pilote >= 570


def lock_path():
    for c in (pathlib.Path(getattr(sys, "_MEIPASS", "/nonexistent")) / "requirements-lock.txt", pathlib.Path(__file__).resolve().parents[2] / "requirements-lock.txt"):
        if c.is_file(): return c
    raise FileNotFoundError("requirements-lock.txt introuvable (EXE : embarque ; sources : racine du depot)")


def lock_for_variant(text, variant):
    """Remplace l'etiquette locale de torch (+cpu) par la variante choisie."""
    return text if variant == "cpu" else re.sub(r"(?m)^(torch==[\d.]+)\+cpu\s*$", r"\1+" + variant, text)


def torch_index(variant): return f"https://download.pytorch.org/whl/{variant}"


def nvidia_gpus(retries=2):
    """GPU NVIDIA utilisables (nvidia-smi : PATH, System32, NVSMI, DriverStore ; nouvelles tentatives si le GPU est en veille / eteint / pilote en
    chargement, voir worker/hw.smi_query)."""
    from distributed.worker import hw as HW
    rows, _st = HW.smi_query("name,driver_version,compute_cap", retries=retries)
    out = []
    for p in rows:
        if len(p) >= 2:
            try: drv = float(p[1].split(".")[0] + "." + (p[1].split(".")[1] if "." in p[1] else "0"))
            except ValueError: continue
            cc = p[2] if len(p) > 2 else ""
            out.append({"name": p[0], "driver": drv, "driver_major": int(drv), "cc": float(cc) if re.fullmatch(r"\d+(\.\d+)?", cc) else None})
    return out


def locked_torch_version(lock_text=None):
    t = lock_text if lock_text is not None else lock_path().read_text(encoding="utf-8")
    m = re.search(r"(?m)^torch==([\d.]+)", t); return m.group(1) if m else None


def platform_wheel_tag():
    import platform as _pf
    m = _pf.machine().lower()
    if core.IS_WINDOWS: return "win_amd64" if m in ("amd64", "x86_64") else "win_arm64"
    if sys.platform == "darwin": return "macosx"
    return "manylinux" + ("_2_28_x86_64" if m in ("x86_64", "amd64") else "_2_28_aarch64")


_IDX = {}


def wheel_available(variant, torch_version, py_tag, plat=None, proxy="", fetch=None):
    """True/False si la roue torch==<version>+<variant> existe pour <py_tag> (ex. cp315) et la plateforme ; None si on ne peut pas le savoir (hors ligne)."""
    if not (torch_version and py_tag): return None
    plat = plat or platform_wheel_tag(); key = variant
    if key not in _IDX:
        try:
            if fetch: html = fetch(f"{torch_index(variant)}/torch/")
            else:
                import urllib.request, threading
                req = urllib.request.Request(f"{torch_index(variant)}/torch/", headers={"User-Agent": "ofsi-setup"})
                op = urllib.request.build_opener(*( [urllib.request.ProxyHandler({"https": proxy, "http": proxy})] if proxy and proxy != "none" else []))
                box = {}
                def get():
                    try:
                        with op.open(req, timeout=12) as r: box["html"] = r.read().decode("utf-8", "replace")
                    except Exception as e: box["err"] = e
                th = threading.Thread(target=get, daemon=True); th.start(); th.join(25)       # plafond STRICT : un proxy qui ne repond pas ne bloque jamais l'installation
                if "html" not in box: return None
                html = box["html"]
            _IDX[key] = html.replace("%2B", "+")
        except Exception: return None
    want = re.compile(r"torch-" + re.escape(torch_version) + r"\+" + re.escape(variant) + r"-" + re.escape(py_tag) + r"-" + re.escape(py_tag) + r"-[^\"'#<>]*" + re.escape(plat))
    return bool(want.search(_IDX[key]))


def python_tag(py):
    """'cp315' pour l'interpreteur donne (None si inconnu)."""
    if not py: return None
    try:
        from distributed.exe import setupx
        v = setupx.probe_python(py).get("version", "")
        a, b = v.split(".")[:2]; return f"cp{a}{b}"
    except Exception: return None


def choose_variant(gpus=None, force=None, py_tag=None, torch_version=None, available=None, log=None, proxy=""):
    """-> {'variant': 'cpu'|'cuXXX', 'reason': ...}. Variante CUDA la plus recente que le PILOTE supporte ET qui est REELLEMENT publiee pour la version de
    torch verrouillee et le Python cible ; sinon CPU explicite (jamais de promesse AMD/DirectML/ROCm). `available(variant)` injectable (tests)."""
    if force: return {"variant": force, "reason": "choix explicite"}
    gpus = nvidia_gpus() if gpus is None else gpus
    if not gpus: return {"variant": "cpu", "reason": "aucun GPU NVIDIA detecte"}
    drv = min(g["driver_major"] for g in gpus); blackwell = any((g["cc"] or 0) >= 12 for g in gpus)
    if log: log(f"     GPU : {gpus[0].get('name', '?')} ; pilote NVIDIA {drv}")
    tv = torch_version or locked_torch_version()
    if py_tag is None and available is None:
        try: py_tag = python_tag(_pick_python(core.Home(core.default_home()), {}))
        except Exception: py_tag = None
        if py_tag is None and core.IS_WINDOWS: py_tag = "cp" + "".join(PY_WIN_VERSION.split(".")[:2])     # aucun Python : celui qu'on installera (3.13)
    avail = available or (lambda v: wheel_available(v, tv, py_tag, proxy=proxy))
    skipped = []
    for need, tag in CUDA_MATRIX:
        if drv < need: continue
        if blackwell and need < BLACKWELL_MIN_DRIVER: continue
        if log: log(f"     PyTorch {tv} publie en {tag} pour {py_tag or 'ce Python'} ? (verification en ligne)")
        ok = avail(tag)
        if log: log("       -> " + ("oui" if ok else "non" if ok is False else "inconnu (hors ligne / proxy)"))
        if ok is False: skipped.append(tag); continue
        return {"variant": tag, "reason": f"pilote {drv} >= {need} ({gpus[0]['name']})" + (f" ; non publiees pour torch {tv}/{py_tag} : {', '.join(skipped)}" if skipped else "") + ("" if ok else " (disponibilite non verifiee : hors ligne)")}
    newest = CUDA_MATRIX[0]
    why = (f"aucune variante CUDA publiee pour torch {tv} et {py_tag or 'ce Python'} compatible avec le pilote {drv}" if skipped or drv >= newest[0]
           else f"pilote NVIDIA {drv} trop ancien (torch {tv} exige {newest[1]}, pilote >= {newest[0]}) : mettez a jour le pilote NVIDIA pour utiliser le GPU")
    return {"variant": "cpu", "reason": why + " : repli CPU explicite" + (" (RTX 50xx : pilote >= 570 requis)" if blackwell and drv < BLACKWELL_MIN_DRIVER else "")}


def is_cuda(variant): return variant != "cpu"


class Paths:
    def __init__(self, home, variant):
        self.root = home.root / "runtime" / variant; self.variant = variant
        self.venv = self.root / ".venv"; self.node = self.root / "node"; self.engine = self.root / "vendor" / "openfront-engine"; self.meta = self.root / "install.json"
        self.py = self.venv / ("Scripts/python.exe" if core.IS_WINDOWS else "bin/python")
        self.node_bin = self.node / ("node.exe" if core.IS_WINDOWS else "bin/node")
    @property
    def npm_dir(self): return self.root / "npm"
    def npm_cli(self):
        for c in (self.npm_dir / "bin/npm-cli.js",):
            if c.is_file(): return c
        return None


def npm_tarball(dest_dir, proxy="", cafile=None, registry=NPM_REGISTRY):
    """npm epingle : tarball du registre, verifie par l'integrite sha512 publiee (metadonnees recuperees en TLS). Retourne le chemin."""
    import base64
    meta = pathlib.Path(transfer.download(f"{registry}/npm/{NPM_VERSION}", pathlib.Path(dest_dir) / "npm-meta.json", proxy=proxy, cafile=cafile)["path"])
    d = json.loads(meta.read_text(encoding="utf-8"))["dist"]; meta.unlink(missing_ok=True)
    out = pathlib.Path(transfer.download(d["tarball"], pathlib.Path(dest_dir) / f"npm-{NPM_VERSION}.tgz", proxy=proxy, cafile=cafile)["path"])
    algo, _, b64 = d["integrity"].partition("-")
    if algo != "sha512" or hashlib.sha512(out.read_bytes()).digest() != base64.b64decode(b64): out.unlink(missing_ok=True); raise RuntimeError("integrite sha512 de npm invalide")
    return out


def node_platform():
    m = platform.machine().lower()
    arch = "arm64" if m in ("arm64", "aarch64") else "x64"
    return (f"win-{arch}", "zip") if core.IS_WINDOWS else (f"linux-{arch}", "tar.xz")


def node_asset(): p, ext = node_platform(); return f"node-v{NODE_VERSION}-{p}.{ext}"


def _run(cmd, cwd=None, env=None, timeout=3600, log=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **hidden_kwargs())
    if log: log(f"{' '.join(str(c) for c in cmd[:4])} ... rc={r.returncode}")
    if r.returncode != 0: raise RuntimeError(f"{' '.join(str(c) for c in cmd[:5])} : {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout


def _run_stream(cmd, cwd=None, env=None, timeout=7200, log=None, keep=(), every=30):
    """Comme _run, mais AFFICHE l'avancement (lignes utiles + « toujours en cours » toutes les 30 s) : PyTorch CUDA pese plusieurs Go, une installation
    muette ressemblait a un blocage (retour d'un vrai PC). Erreur = exception avec la fin de la sortie."""
    import threading, collections
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **hidden_kwargs())
    tail = collections.deque(maxlen=60); t0 = time.time(); last = [time.time()]; out = print if log is None else log
    def pump():
        for line in p.stdout:
            line = line.rstrip(); tail.append(line)
            if line and (not keep or line.lstrip().startswith(keep)): out("     " + line[:160]); last[0] = time.time()
    th = threading.Thread(target=pump, daemon=True); th.start()
    while th.is_alive():
        th.join(timeout=5)
        if time.time() - t0 > timeout: p.kill(); raise RuntimeError(f"{' '.join(str(c) for c in cmd[:4])} : delai depasse ({timeout} s)")
        if th.is_alive() and time.time() - last[0] >= every: out(f"     ... toujours en cours ({int(time.time() - t0)} s ; gros telechargement possible, ne fermez pas la fenetre)"); last[0] = time.time()
    rc = p.wait()
    if log: log(f"{' '.join(str(c) for c in cmd[:4])} ... rc={rc} ({int(time.time() - t0)} s)")
    if rc != 0: raise RuntimeError(f"{' '.join(str(c) for c in cmd[:5])} : " + "\n".join(list(tail)[-12:])[-1200:])
    return "\n".join(tail)


def safe_extract(archive, dest, strip=0):
    """Extraction sure (zip-slip, liens, bombes de taille) d'un .zip/.tar.*. `strip` retire N niveaux de repertoire (archives GitHub/Node)."""
    dest = pathlib.Path(dest).resolve(); dest.mkdir(parents=True, exist_ok=True); total = 0; LIMIT = 8 << 30
    def target(name):
        parts = pathlib.PurePosixPath(name.replace("\\", "/")).parts[strip:]
        if not parts: return None
        if any(p in ("..", "") or ":" in p for p in parts) or name.startswith(("/", "\\")): raise ValueError(f"chemin interdit dans l'archive : {name}")
        t = dest.joinpath(*parts).resolve()
        if dest != t and dest not in t.parents: raise ValueError(f"chemin hors destination : {name}")
        return t
    if str(archive).endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                t = target(i.filename)
                if t is None: continue
                if i.is_dir(): t.mkdir(parents=True, exist_ok=True); continue
                total += i.file_size
                if total > LIMIT: raise ValueError("archive trop volumineuse (bombe ?)")
                t.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as s, open(t, "wb") as o: shutil.copyfileobj(s, o)
                if (i.external_attr >> 16) & 0o111 and not core.IS_WINDOWS: t.chmod(0o755)
    else:
        with tarfile.open(archive) as tf:
            for m in tf:
                t = target(m.name)
                if t is None: continue
                if m.isdir(): t.mkdir(parents=True, exist_ok=True); continue
                if m.issym() or m.islnk():
                    lt = (t.parent / m.linkname).resolve() if m.issym() else target(m.linkname)
                    if lt is None or (dest != lt and dest not in lt.parents): raise ValueError(f"lien hors destination : {m.name}")
                    t.parent.mkdir(parents=True, exist_ok=True); t.unlink(missing_ok=True)
                    try: os.symlink(m.linkname, t) if m.issym() else os.link(lt, t)
                    except (OSError, NotImplementedError):
                        if lt.exists(): shutil.copyfile(lt, t)
                    continue
                if not m.isfile(): continue
                total += m.size
                if total > LIMIT: raise ValueError("archive trop volumineuse (bombe ?)")
                t.parent.mkdir(parents=True, exist_ok=True)
                with tf.extractfile(m) as s, open(t, "wb") as o: shutil.copyfileobj(s, o)
                t.chmod(m.mode & 0o777 | 0o200)


PY_WIN_VERSION = "3.13.13"          # installateur officiel python.org (repli quand winget est absent) ; roues PyTorch publiees pour cp313


class Installer:
    def __init__(self, home, variant, cfg=None, bundle_dir=None, proxy="", cafile=None, log=print, lock=None, base_python=None, allow_unsigned=False, public_key="", node_base="https://nodejs.org/dist", engine_tar_url=None):
        self.home, self.variant, self.cfg = home, variant, cfg or {}; self.p = Paths(home, variant); self.log = log
        self.bundle = pathlib.Path(bundle_dir).resolve() if bundle_dir else None; self.proxy = proxy or (cfg or {}).get("proxy", ""); self.cafile = cafile or (cfg or {}).get("cafile")
        self.lock_text = lock if lock is not None else lock_path().read_text(encoding="utf-8")
        self.node_base = node_base; self.engine_tar_url = engine_tar_url or f"https://codeload.github.com/openfrontio/openfrontio/tar.gz/{ENGINE_COMMIT}"
        self.base_python = base_python; self.allow_unsigned = allow_unsigned; self.public_key = public_key; self.smoke_imports = ("numpy", "torch")
        self.meta = core.read_json(self.p.meta, {}) or {}

    # ------------------------------------------------------------------ utilitaires
    def _env(self):
        env = dict(os.environ); env["PIP_PROGRESS_BAR"] = "off"; env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"; env["PYTHONUTF8"] = "1"
        env["PYTHONUNBUFFERED"] = "1"                    # sortie de pip lue ligne a ligne (sinon tamponnee par blocs : rien ne s'affichait)
        for k in ("PYTHONPATH", "PYTHONHOME"): env.pop(k, None)
        if self.proxy and self.proxy != "none": env["HTTPS_PROXY"] = env["HTTP_PROXY"] = self.proxy
        if self.cafile:                                  # proxy d'entreprise qui inspecte TLS : la meme autorite pour pip, Node/npm et git
            env["SSL_CERT_FILE"] = env["PIP_CERT"] = env["NODE_EXTRA_CA_CERTS"] = env["npm_config_cafile"] = env["GIT_SSL_CAINFO"] = str(self.cafile)
        return env

    def _save(self, step=None, **kw):
        self.meta.update(kw)
        if step: self.meta.setdefault("steps", {})[step] = {"ok": True, "time": core.now_iso()}
        self.meta.update(variant=self.variant, node=NODE_VERSION, engine=ENGINE_COMMIT, lock_sha256=hashlib.sha256(lock_for_variant(self.lock_text, self.variant).encode()).hexdigest())
        core.write_json_atomic(self.p.meta, self.meta)

    def _dl(self, url, dest, **kw): return transfer.download(url, dest, proxy=self.proxy, cafile=self.cafile, **kw)

    # ------------------------------------------------------------------ etapes
    def step_venv(self):
        bundled = self._standalone_python() if (self.bundle and (self.bundle / "python").is_dir()) else None      # Full Setup : SON Python (les roues sont faites pour lui)
        reuse = None if (self.base_python or bundled) else self.python_with_torch()
        if reuse: self.log(f"     PyTorch {reuse[1]} deja installe dans {reuse[0]} : reutilise (aucun telechargement de PyTorch)")
        py = self.base_python or bundled or (reuse[0] if reuse else None) or _pick_python(self.home, self.cfg) or self._standalone_python()
        if not py and core.IS_WINDOWS and not self.cfg.get("no_auto_python"): py = self._install_python_windows()      # aucun Python : installe automatiquement
        from distributed.exe import setupx as _sx
        if not py: raise RuntimeError(f"aucun Python >= {_sx.MIN_PY[0]}.{_sx.MIN_PY[1]} 64 bits trouve : installer Python, fournir un bundle contenant python/<archive> (bundle-build --python-archive), ou python_url + python_sha256 dans worker.json")
        if self.p.venv.exists(): shutil.rmtree(self.p.venv)
        self.p.root.mkdir(parents=True, exist_ok=True)
        _run([py, "-m", "venv", *(["--system-site-packages"] if reuse else []), str(self.p.venv)], env=self._env(), log=self.log)
        self._save("venv", base_python=py)

    def _install_python_windows(self):
        """Installe Python 3.13 POUR CE COMPTE, sans droits administrateur : 1) winget (--scope user) ; 2) sinon l'installateur officiel de python.org,
        telecharge par le meme proxy, dont la signature Authenticode (Python Software Foundation) est verifiee avant execution, installe en silencieux
        dans <dossier>/python/Python313 (pas de PATH modifie, pas de lanceur, pas de raccourci). Retourne le chemin de python.exe ou None."""
        from distributed.exe import setupx
        target = self.home.root / "python" / "Python313"
        winget = shutil.which("winget")
        if winget:
            self.log("     Aucun Python trouve : installation de Python 3.13 par winget (pour ce compte, sans droits administrateur)...")
            try:
                r = subprocess.run([winget, "install", "--id", "Python.Python.3.13", "-e", "--source", "winget", "--scope", "user", "--silent",
                                    "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500, env=self._env(), **hidden_kwargs())
                self.log(f"     winget : code {r.returncode} {(r.stdout or r.stderr or '').strip().splitlines()[-1:] or ''}")
            except (OSError, subprocess.SubprocessError) as e: self.log(f"     winget indisponible ({type(e).__name__}: {e})")
            py = _pick_python(self.home, self.cfg)
            if py: self.log(f"     Python installe : {py}"); return py
        url = f"https://www.python.org/ftp/python/{PY_WIN_VERSION}/python-{PY_WIN_VERSION}-amd64.exe"
        self.log(f"     Installation de Python {PY_WIN_VERSION} depuis python.org (installateur officiel, pour ce compte, sans droits administrateur)...")
        try:
            exe = pathlib.Path(self._dl(url, self.p.root / "dl" / pathlib.PurePosixPath(url).name)["path"])
        except Exception as e: self.log(f"     telechargement de Python impossible : {e}"); return None
        ps = ("$s = Get-AuthenticodeSignature -LiteralPath $env:OFSI_PYEXE; "
              "Write-Output ($s.Status.ToString() + '|' + $s.SignerCertificate.Subject)")
        try:
            r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=120, env={**os.environ, "OFSI_PYEXE": str(exe)}, **hidden_kwargs())
            status, _, subject = (r.stdout or "").strip().partition("|")
        except (OSError, subprocess.SubprocessError) as e: status, subject = "Erreur", str(e)
        if status != "Valid" or "Python Software Foundation" not in subject:
            self.log(f"     installateur de Python REFUSE : signature {status or 'absente'} ({subject[:120]})"); exe.unlink(missing_ok=True); return None
        target.mkdir(parents=True, exist_ok=True)
        try:
            r = subprocess.run([str(exe), "/quiet", "InstallAllUsers=0", "PrependPath=0", "Include_launcher=0", "Include_test=0", "Shortcuts=0",
                                "AssociateFiles=0", "Include_doc=0", f"TargetDir={target}"], capture_output=True, timeout=1500, **hidden_kwargs())
            self.log(f"     installateur de Python : code {r.returncode}")
        except (OSError, subprocess.SubprocessError) as e: self.log(f"     installation de Python impossible : {e}"); return None
        py = target / "python.exe"
        if py.is_file() and setupx.probe_python(str(py))["ok"]: self.log(f"     Python installe : {py}"); return str(py)
        return None

    def _standalone_python(self):
        """Python autonome (type python-build-standalone) quand le systeme n'en a pas : archive du bundle, ou python_url + python_sha256 (obligatoire) de la configuration. Jamais sans empreinte."""
        arc = None
        if self.bundle and (self.bundle / "python").is_dir():
            c = sorted(f for f in (self.bundle / "python").iterdir() if f.is_file()); arc = c[0] if c else None
        elif self.cfg.get("python_url") and self.cfg.get("python_sha256"):
            arc = pathlib.Path(self._dl(self.cfg["python_url"], self.p.root / "dl" / pathlib.PurePosixPath(self.cfg["python_url"]).name, sha256=self.cfg["python_sha256"])["path"])
        if not arc: return None
        dest = self.p.root / "python"
        if dest.exists(): shutil.rmtree(dest)
        safe_extract(arc, dest, strip=1)
        for c in (dest / "python.exe", dest / "bin/python3", dest / "bin/python"):
            if c.is_file():
                if not core.IS_WINDOWS: c.chmod(0o755)
                from distributed.exe import setupx
                if setupx.probe_python(str(c))["ok"]: return str(c)
        return None

    def step_pip(self):
        lock = lock_for_variant(self.lock_text, self.variant); lf = self.p.root / "lock.txt"; lf.write_text(lock, encoding="utf-8")
        cmd = [str(self.p.py), "-u", "-m", "pip", "install", "--no-input", "-r", str(lf)] + (["--log", self.pip_log] if getattr(self, "pip_log", None) else [])   # journal pip complet (diagnostic)
        if self.bundle: cmd += ["--no-index", "--find-links", str(self.bundle / "wheels")]
        elif is_cuda(self.variant) or "+cpu" in self.lock_text: cmd += ["--extra-index-url", torch_index(self.variant)]
        _run_stream(cmd, env=self._env(), log=self.log, keep=("Collecting", "Downloading", "Installing", "Successfully", "ERROR", "error:")); self._save("pip")

    def step_node(self):
        asset = node_asset(); arch = self.p.root / "dl" / asset
        if self.bundle and (self.bundle / "node" / asset).is_file(): src = self.bundle / "node" / asset
        else:
            sums = self._dl(f"{self.node_base}/v{NODE_VERSION}/SHASUMS256.txt", self.p.root / "dl" / "SHASUMS256.txt")["path"]
            sha = next((l.split()[0] for l in pathlib.Path(sums).read_text().splitlines() if l.endswith(" " + asset)), None)
            if not sha: raise RuntimeError(f"{asset} absent de SHASUMS256.txt")
            src = pathlib.Path(self._dl(f"{self.node_base}/v{NODE_VERSION}/{asset}", arch, sha256=sha)["path"])
        if self.p.node.exists(): shutil.rmtree(self.p.node)
        safe_extract(src, self.p.node, strip=1)
        if not self.p.node_bin.exists(): raise RuntimeError(f"node introuvable apres extraction : {self.p.node_bin}")
        if not core.IS_WINDOWS: self.p.node_bin.chmod(0o755)
        out = _run([str(self.p.node_bin), "-v"], log=self.log).strip()
        if out != f"v{NODE_VERSION}": raise RuntimeError(f"version de Node inattendue : {out}")
        tgz = self.bundle / "npm" / f"npm-{NPM_VERSION}.tgz" if self.bundle else None
        if not (tgz and tgz.is_file()): tgz = npm_tarball(self.p.root / "dl", self.proxy, self.cafile)
        if self.p.npm_dir.exists(): shutil.rmtree(self.p.npm_dir)
        safe_extract(tgz, self.p.npm_dir, strip=1)
        if not self.p.npm_cli(): raise RuntimeError("npm-cli.js absent du paquet npm")
        self._save("node")

    def step_engine(self):
        tar = self.bundle / "engine" / f"{ENGINE_COMMIT}.tar.gz" if self.bundle else self.p.root / "dl" / f"{ENGINE_COMMIT}.tar.gz"
        if self.p.engine.exists(): shutil.rmtree(self.p.engine)
        if not (self.bundle and tar.is_file()):
            try: tar = pathlib.Path(self._dl(self.engine_tar_url, tar)["path"])
            except transfer.TransferError as e:
                if not self._engine_via_git(e): raise
                tar = None
        if tar: safe_extract(tar, self.p.engine, strip=1)
        if not (self.p.engine / "package.json").is_file(): raise RuntimeError("archive du moteur invalide (package.json absent)")
        self._save("engine", **({"engine_tar_sha256": transfer.file_sha256(tar)} if tar else {"engine_source": "git"}))

    def _engine_via_git(self, why):
        """Repli (meme methode que ofsi.sh) quand l'archive HTTPS est inaccessible : git fetch du commit epingle ; l'identite du commit est verifiee."""
        git = shutil.which("git")
        if not git: return False
        self.log(f"archive du moteur inaccessible ({why.code}) : repli sur git fetch du commit epingle")
        e = self.p.engine; e.mkdir(parents=True, exist_ok=True); env = self._env(); env["GIT_LFS_SKIP_SMUDGE"] = "1"
        try:
            for cmd in ([git, "init", "-q"], [git, "remote", "add", "origin", ENGINE_URL], [git, "fetch", "--depth=1", "-q", "origin", ENGINE_COMMIT], [git, "checkout", "-q", "FETCH_HEAD"]): _run(cmd, cwd=str(e), env=env, timeout=1800, log=self.log)
            if _run([git, "rev-parse", "HEAD"], cwd=str(e), env=env).strip() != ENGINE_COMMIT: raise RuntimeError("commit du moteur inattendu")
        except Exception: shutil.rmtree(e, ignore_errors=True); return False
        shutil.rmtree(e / ".git", ignore_errors=True); return True

    def step_npm(self):
        cli = self.p.npm_cli()
        if not cli: raise RuntimeError("npm absent de l'archive Node")
        env = self._env(); env["PATH"] = str(self.p.node_bin.parent) + os.pathsep + env.get("PATH", "")
        cmd = [str(self.p.node_bin), str(cli), "ci", "--ignore-scripts", "--no-audit", "--no-fund"]
        if self.bundle:
            work = self.p.root / "dl" / "npm-cache-offline"                                    # npm ecrit dans son cache (journaux) : jamais dans le bundle (integrite, support en lecture seule)
            if work.exists(): shutil.rmtree(work)
            shutil.copytree(self.bundle / "npm-cache", work); cmd += ["--offline", "--cache", str(work)]
        else: cmd += ["--cache", str(self.p.root / "dl" / "npm-cache")]
        try: _run(cmd, cwd=str(self.p.engine), env=env, log=self.log)
        finally: shutil.rmtree(self.p.root / "dl" / "npm-cache-offline", ignore_errors=True)
        engine_links.repair(self.p.engine, self.log)
        self._save("npm")

    # ------------------------------------------------------------------ orchestration
    def preflight(self):
        need = DISK_NEED_GB["cuda" if is_cuda(self.variant) else "cpu"]; self.home.root.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(self.home.root).free / 2**30
        if free < need: raise RuntimeError(f"espace disque insuffisant : {free:.1f} Go libres, ~{need:.0f} Go necessaires pour {self.variant}")
        if self.bundle: self.verify_bundle()

    def verify_bundle(self, public_key="", allow_unsigned=False):
        return verify_bundle(self.bundle, self.variant, public_key or self.public_key or self.cfg.get("public_key", ""), allow_unsigned or self.allow_unsigned or bool(self.cfg.get("allow_unsigned_bundle")))

    # ------------------------------------------------------------------ reutilisation de l'existant (aucun telechargement si deja present sur le PC)
    def donors(self):
        """Ce qui existe DEJA sur ce PC, a la MEME version epinglee : autres runtimes OFSI (node/npm/moteur/dependances), et clones du projet
        (`vendor/openfront-engine` dont le commit git est exactement ENGINE_COMMIT : moteur + node_modules). Liste de dicts {nom, node, npm, engine, steps}."""
        out = []; rt = self.home.root / "runtime"; roots = []
        if rt.is_dir(): roots += [d for d in sorted(rt.iterdir()) if d.is_dir() and d.resolve() != self.p.root.resolve()]
        for r in roots:
            m = core.read_json(r / "install.json", None) or {}
            if m.get("node") == NODE_VERSION and m.get("engine") == ENGINE_COMMIT:
                out.append({"nom": f"runtime {r.name}", "node": r / "node", "npm": r / "npm", "engine": r / "vendor" / "openfront-engine", "steps": {k for k, v in m.get("steps", {}).items() if v.get("ok")}})
        out += system_nodes()
        hm = pathlib.Path.home(); cands = [pathlib.Path(x.strip()) for x in (os.environ.get("OFSI_REUSE_DIRS") or "").split(os.pathsep) if x.strip()]
        for base in (hm, hm / "Documents", hm / "Desktop", hm / "Downloads", hm / "source" / "repos", pathlib.Path("C:/") if core.IS_WINDOWS else hm / "src"):
            for name in ("openfront-super-intelligence", "OpenFront-SI", "ofsi"):
                cands.append(base / name)
        seen = set()
        for c in cands:
            e = c / "vendor" / "openfront-engine"
            try:
                key = str(e.resolve())
                if key in seen or not (e / "package.json").is_file(): continue
                seen.add(key); head = (e / ".git" / "HEAD").read_text(encoding="utf-8").strip() if (e / ".git" / "HEAD").is_file() else ""
            except OSError: continue
            if head == ENGINE_COMMIT:                                                    # commit verifie : moteur officiel exactement a la version epinglee
                out.append({"nom": f"clone {c}", "node": None, "npm": None, "engine": e, "steps": {"engine"} | ({"npm"} if (e / "node_modules").is_dir() else set())})
        return out

    def _reuse(self, step):
        """Copie locale (rapide) depuis ce qui existe deja au lieu de telecharger : node+npm, moteur, ou moteur avec ses dependances (npm)."""
        for d in self.donors():
            if step not in d["steps"]: continue
            try:
                if step == "node":
                    nb = d["node"] / ("node.exe" if core.IS_WINDOWS else "bin/node") if d["node"] else None
                    if not (nb and nb.exists()): continue
                    npm_ok = bool(d["npm"]) and (d["npm"] / "bin" / "npm-cli.js").exists() and npm_version(d["npm"]) == NPM_VERSION
                    if self.p.node.exists(): shutil.rmtree(self.p.node)
                    # a Node installed by its own installer: copy only the runtime, not the global packages next to it
                    shutil.copytree(d["node"], self.p.node, symlinks=True, ignore=shutil.ignore_patterns("node_modules") if d.get("system") else None)
                    if self.p.npm_dir.exists(): shutil.rmtree(self.p.npm_dir)
                    if npm_ok:
                        shutil.copytree(d["npm"], self.p.npm_dir, symlinks=True)
                    else:
                        # Node 24 ships npm 11, the engine wants npm 12: only the small npm package is downloaded
                        tgz = self.bundle / "npm" / f"npm-{NPM_VERSION}.tgz" if self.bundle else None
                        if not (tgz and tgz.is_file()): tgz = npm_tarball(self.p.root / "dl", self.proxy, self.cafile)
                        safe_extract(tgz, self.p.npm_dir, strip=1)
                elif step in ("engine", "npm"):
                    if not (d["engine"] / "package.json").exists() or (step == "npm" and not (d["engine"] / "node_modules").is_dir()): continue
                    if step == "engine" and self.p.engine.exists(): shutil.rmtree(self.p.engine)
                    if not self.p.engine.exists():
                        self.p.engine.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copytree(d["engine"], self.p.engine, symlinks=True, ignore=shutil.ignore_patterns(".git"))
                    engine_links.repair(self.p.engine, self.log)          # copytree ne garde pas les jonctions Windows de npm : liens recrees
                else: continue
            except OSError as e: self.log(f"     reutilisation depuis {d['nom']} impossible ({e}) : telechargement"); continue
            if self._step_healthy(step): self.log(f"     deja present sur ce PC ({d['nom']}) : copie locale, rien a telecharger"); self._save(step, **{f"{step}_reused_from": d["nom"][:120]}); return True
        return False

    def python_with_torch(self):
        """Un Python du PC qui a DEJA la version de PyTorch voulue (meme version, meme variante cpu/cuXXX) : on le reutilise (venv --system-site-packages),
        rien a telecharger pour PyTorch. None sinon."""
        tv = locked_torch_version(self.lock_text)
        if not tv: return None
        from distributed.exe import setupx
        for c in setupx.python_candidates("", self.cfg.get("python", "")):
            pth = c["path"]
            if c["source"] == "self" and core.FROZEN: continue
            try:
                if os.path.realpath(pth).startswith(str(self.home.root.resolve())): continue
                # cheap filter first: the installed torch version is in its dist-info folder name; importing torch
                # in every conda/venv of the PC would take seconds each
                seen = torch_dist_versions(pth)
                if seen is not None and not any(v.partition("+")[0] == tv for v in seen): continue
                if not setupx.probe_python(pth).get("ok"): continue
                r = subprocess.run([pth, "-c", "import torch;print(torch.__version__)"], capture_output=True, text=True, timeout=90, **hidden_kwargs())
            except (OSError, subprocess.SubprocessError): continue
            v = (r.stdout or "").strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""
            base, _, suf = v.partition("+")
            if base == tv and (suf == self.variant or (self.variant == "cpu" and suf in ("", "cpu"))): return pth, v
        return None

    def install(self, only=None, force=False):
        self.preflight(); done = []
        for s in (only or STEPS):
            if not force and self.meta.get("steps", {}).get(s, {}).get("ok") and self._step_healthy(s): continue
            t = time.time(); self.log(f"[{s}] ...")
            if s in ("node", "engine", "npm") and not self.bundle and self._reuse(s): done.append({"step": s, "seconds": round(time.time() - t, 1), "reused": True}); continue
            getattr(self, "step_" + s)(); done.append({"step": s, "seconds": round(time.time() - t, 1)})
        res = self.smoke(); self._save(smoke=res, installed=core.now_iso())
        return {"ok": res["ok"], "variant": self.variant, "root": str(self.p.root), "steps": done, "smoke": res}

    def _step_healthy(self, s):
        return {"venv": self.p.py.exists() and venv_python_ok(self.p.venv), "pip": self.p.py.exists() and venv_python_ok(self.p.venv), "node": self.p.node_bin.exists() and bool(self.p.npm_cli()), "engine": (self.p.engine / "package.json").exists(), "npm": (self.p.engine / "node_modules").is_dir()}[s]

    def smoke(self):
        """Tests REELS : Python/numpy/torch (calcul CPU, et GPU si variante CUDA), Node, tsx du moteur. Un echec GPU est signale (repli CPU conseille), jamais masque."""
        try: engine_links.repair(self.p.engine, self.log)           # runtime installe par une version precedente (liens npm casses) : repare sur place
        except OSError as e: self.log(f"     reparation des liens du moteur impossible : {e}")
        r = {"ok": True, "checks": []}
        def chk(name, ok, detail): r["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:200]}); r["ok"] = r["ok"] and bool(ok)
        try:
            imp = ",".join(self.smoke_imports); torch = "torch" in self.smoke_imports
            code = f"import {imp}" + (";print(numpy.__version__ if 'numpy' in dir() else '-', torch.__version__, float((torch.ones(8)*2).sum()))" if torch else ";print('-', '-', '16.0')") + (";print(float((torch.ones(1024,device='cuda')*2).sum()))" if is_cuda(self.variant) and torch else "")
            out = _run([str(self.p.py), "-c", code], timeout=300).split(); chk("python_torch", out[2] == "16.0", " ".join(out[:2]))
            if is_cuda(self.variant) and torch: chk("cuda_compute", out[3] == "2048.0", "calcul GPU reel")
        except Exception as e: chk("cuda_compute" if is_cuda(self.variant) and "cuda" in str(e).lower() else "python_torch", False, e)
        try: chk("node", _run([str(self.p.node_bin), "-v"]).strip() == f"v{NODE_VERSION}", NODE_VERSION)
        except Exception as e: chk("node", False, e)
        tsx = self.p.engine / "node_modules/tsx/dist/cli.mjs"
        try: chk("engine_tsx", tsx.is_file() and bool(_run([str(self.p.node_bin), str(tsx), "--version"], cwd=str(self.p.engine)).strip()), "tsx")
        except Exception as e: chk("engine_tsx", False, e)
        return r

    def verify(self):
        """Lecture seule : etat de chaque etape. Retourne {'ok', 'failed_steps', 'items'}."""
        items = []; failed = []
        for s in STEPS:
            ok = bool(self.meta.get("steps", {}).get(s, {}).get("ok")) and self._step_healthy(s); items.append({"step": s, "ok": ok})
            if not ok: failed.append(s)
        if not failed:
            sm = self.smoke(); items += sm["checks"]
            if not sm["ok"]:
                for c in sm["checks"]:
                    if not c["ok"]: failed.append({"python_torch": "pip", "cuda_compute": "pip", "node": "node", "engine_tsx": "npm"}.get(c["name"], "pip"))
        return {"ok": not failed, "failed_steps": sorted(set(failed), key=STEPS.index), "items": items}

    def repair(self):
        """Refait uniquement les etapes defectueuses (et celles qui en dependent : venv -> pip ; engine -> npm)."""
        v = self.verify()
        if v["ok"]: return {"ok": True, "repaired": [], "verify": v}
        todo = set(v["failed_steps"])
        if "venv" in todo: todo.add("pip")
        if "engine" in todo: todo.add("npm")
        steps = [s for s in STEPS if s in todo]; res = self.install(only=steps, force=True); res["repaired"] = steps; return res


def npm_version(npm_dir):
    """Version of an npm package folder (its package.json), or ''."""
    try: return str(json.loads((pathlib.Path(npm_dir) / "package.json").read_text(encoding="utf-8")).get("version", ""))
    except (OSError, ValueError): return ""


def system_nodes(environ=None, home=None):
    """Node installs of the PC itself at EXACTLY the pinned version (another version could change the engine's results):
    the Node found on PATH (Windows installer folder), nvm / nvm-windows, fnm and Volta folders. Donors for the `node` step.
    On Linux and macOS only self-contained folders (nvm, fnm, Volta) are used, never a shared prefix such as /usr."""
    env = os.environ if environ is None else environ
    hm = pathlib.Path(home) if home else pathlib.Path.home()
    la, ad = env.get("LOCALAPPDATA", ""), env.get("APPDATA", "")
    v = f"v{NODE_VERSION}"
    dirs = []
    if core.IS_WINDOWS:
        on_path = shutil.which("node", path=env.get("PATH"))
        if on_path:
            dirs.append((pathlib.Path(on_path).resolve().parent, "Node du PC", True))
        for root in ([pathlib.Path(env["NVM_HOME"])] if env.get("NVM_HOME") else []) + ([pathlib.Path(ad) / "nvm"] if ad else []):
            dirs.append((root / v, "nvm", False))
        if ad: dirs.append((pathlib.Path(ad) / "fnm" / "node-versions" / v / "installation", "fnm", False))
        if la: dirs.append((pathlib.Path(la) / "Volta" / "tools" / "image" / "node" / NODE_VERSION, "Volta", False))
    else:
        nvm = pathlib.Path(env["NVM_DIR"]) if env.get("NVM_DIR") else hm / ".nvm"
        dirs += [(nvm / "versions" / "node" / v, "nvm", False),
                 (hm / ".local" / "share" / "fnm" / "node-versions" / v / "installation", "fnm", False),
                 (hm / ".fnm" / "node-versions" / v / "installation", "fnm", False),
                 (hm / ".volta" / "tools" / "image" / "node" / NODE_VERSION, "Volta", False)]
    out, seen = [], set()
    for d, name, system in dirs:
        exe = d / ("node.exe" if core.IS_WINDOWS else "bin/node")
        try:
            key = str(d.resolve())
            if key in seen or not exe.is_file(): continue
            seen.add(key)
            r = subprocess.run([str(exe), "-v"], capture_output=True, text=True, timeout=15, **hidden_kwargs())
        except (OSError, subprocess.SubprocessError): continue
        if (r.stdout or "").strip() != v: continue
        npm = d / "node_modules" / "npm" if core.IS_WINDOWS else d / "lib" / "node_modules" / "npm"
        out.append({"nom": f"{name} {d}", "node": d, "npm": npm if npm.is_dir() else None, "engine": None, "steps": {"node"}, "system": system})
    return out


def torch_dist_versions(python):
    """Versions of torch installed for this interpreter, read from the torch-<version>.dist-info folder names of its
    site-packages (no import). [] if it has a site-packages without torch, None if no site-packages was found
    (then only importing torch can tell)."""
    p = pathlib.Path(python)
    found_site = False; out = []
    for root in (p.parent, p.parent.parent):
        sites = [root / "Lib" / "site-packages"] + sorted(root.glob("lib/python3*/site-packages"))
        for sp in sites:
            if not sp.is_dir():
                continue
            found_site = True
            for d in sp.glob("torch-*.dist-info"):
                out.append(d.name[len("torch-"):-len(".dist-info")])
    return out if found_site else None


def venv_python_ok(venv):
    """Le venv a-t-il ete cree avec un Python assez recent pour le verrou ? (pyvenv.cfg, sans lancer Python). Un venv 3.11 d'une installation
    precedente ratee est refait avec le bon Python au lieu d'echouer encore sur pip. Inconnu -> True."""
    from distributed.exe import setupx
    try:
        for l in (pathlib.Path(venv) / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace").splitlines():
            k, _, v = l.partition("=")
            if k.strip().lower() in ("version", "version_info"):
                return tuple(int(x) for x in v.strip().split(".")[:2]) >= setupx.MIN_PY
    except (OSError, ValueError): pass
    return True


def _pick_python(home, cfg):
    from distributed.exe import setupx
    for c in setupx.python_candidates("", cfg.get("python", "")):
        if c["source"] == "self" and core.FROZEN: continue
        if os.path.realpath(c["path"]).startswith(str(home.root.resolve())): continue       # jamais un venv du runtime comme base
        if setupx.probe_python(c["path"])["ok"]: return c["path"]
    return None


# ------------------------------------------------------------------ bundles hors ligne (Full Setup)
def build_bundle(out, variant, lock_text=None, secret_hex=None, base_python=None, node_base="https://nodejs.org/dist", engine_tar_url=None, proxy="", skip=(), log=print, python_archive=None):
    """Construit le bundle hors ligne : roues Python verrouillees, Node, archive du moteur, cache npm ; manifeste signe Ed25519 si une cle privee est fournie."""
    out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    lock_text = lock_text if lock_text is not None else lock_path().read_text(encoding="utf-8"); lock = lock_for_variant(lock_text, variant)
    (out / "lock.txt").write_text(lock, encoding="utf-8")
    py = base_python or sys.executable if not core.FROZEN else base_python or _pick_python(core.Home(out), {})
    env = dict(os.environ); env["PIP_PROGRESS_BAR"] = "off"
    if proxy and proxy != "none": env["HTTPS_PROXY"] = proxy
    if "wheels" not in skip:
        cmd = [py, "-m", "pip", "download", "--no-input", "-r", str(out / "lock.txt"), "-d", str(out / "wheels"), "--extra-index-url", torch_index(variant)]
        log("[bundle] roues Python"); _run(cmd, env=env, timeout=7200, log=log)
    asset = node_asset()
    if "node" not in skip:
        log("[bundle] Node"); sums = transfer.download(f"{node_base}/v{NODE_VERSION}/SHASUMS256.txt", out / "dl" / "SHASUMS256.txt", proxy=proxy)["path"]
        sha = next(l.split()[0] for l in pathlib.Path(sums).read_text().splitlines() if l.endswith(" " + asset))
        transfer.download(f"{node_base}/v{NODE_VERSION}/{asset}", out / "node" / asset, sha256=sha, proxy=proxy)
    if "npm" not in skip or "node" not in skip:
        log("[bundle] npm"); (out / "npm").mkdir(exist_ok=True); npm_tarball(out / "npm", proxy=proxy)
    if "engine" not in skip:
        log("[bundle] moteur"); et = out / "engine" / f"{ENGINE_COMMIT}.tar.gz"
        try: transfer.download(engine_tar_url or f"https://codeload.github.com/openfrontio/openfrontio/tar.gz/{ENGINE_COMMIT}", et, proxy=proxy)
        except transfer.TransferError as e: _engine_tar_via_git(et, e, log)
    if "npm" not in skip:
        log("[bundle] cache npm (npm ci dans un dossier temporaire)"); tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_bundle_"))
        try:
            safe_extract(out / "node" / asset, tmp / "node", strip=1); safe_extract(out / "npm" / f"npm-{NPM_VERSION}.tgz", tmp / "npm", strip=1)
            safe_extract(out / "engine" / f"{ENGINE_COMMIT}.tar.gz", tmp / "engine", strip=1)
            nb = tmp / "node" / ("node.exe" if core.IS_WINDOWS else "bin/node"); cli = tmp / "npm/bin/npm-cli.js"
            e2 = dict(env); e2["PATH"] = str(nb.parent) + os.pathsep + e2.get("PATH", "")
            _run([str(nb), str(cli), "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--cache", str(out / "npm-cache")], cwd=str(tmp / "engine"), env=e2, timeout=3600, log=log)
        finally: shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(out / "dl", ignore_errors=True)
    if python_archive: (out / "python").mkdir(exist_ok=True); shutil.copy2(python_archive, out / "python" / pathlib.Path(python_archive).name)
    return write_manifest(out, variant, lock, secret_hex, _pyver(base_python) if base_python else f"{sys.version_info[0]}.{sys.version_info[1]}", skip)


def _engine_tar_via_git(dest, why, log):
    """Repli : git fetch du commit epingle puis `git archive` (meme contenu que l'archive HTTPS : prefixe openfrontio-<commit>/)."""
    git = shutil.which("git")
    if not git: raise why
    log(f"archive du moteur inaccessible ({why.code}) : repli git")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_eng_")); env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1")
    try:
        for cmd in ([git, "init", "-q"], [git, "remote", "add", "origin", ENGINE_URL], [git, "fetch", "--depth=1", "-q", "origin", ENGINE_COMMIT]): _run(cmd, cwd=str(tmp), env=env, timeout=1800)
        if _run([git, "rev-parse", "FETCH_HEAD"], cwd=str(tmp), env=env).strip() != ENGINE_COMMIT: raise RuntimeError("commit du moteur inattendu")
        dest.parent.mkdir(parents=True, exist_ok=True)
        _run([git, "archive", "--format=tar.gz", f"--prefix=openfrontio-{ENGINE_COMMIT}/", "-o", str(dest), "FETCH_HEAD"], cwd=str(tmp), env=env)
    finally: shutil.rmtree(tmp, ignore_errors=True)


def write_manifest(out, variant, lock, secret_hex=None, python=None, skip=()):
    out = pathlib.Path(out); files = []
    for f in sorted(out.rglob("*")):
        if f.is_file() and f.name != "bundle.json": files.append({"name": f.relative_to(out).as_posix(), "sha256": transfer.file_sha256(f), "size": f.stat().st_size})
    m = {"product": "ofsi-bundle", "variant": variant, "platform": f"{'windows' if core.IS_WINDOWS else 'linux'}-{platform.machine().lower().replace('amd64', 'x86_64')}", "python": python,
         "lock_sha256": hashlib.sha256(lock.encode()).hexdigest(), "node": NODE_VERSION, "engine": ENGINE_COMMIT, "created": core.now_iso(), "skipped": sorted(skip), "files": files}
    if secret_hex: m = B.sign_manifest(m, secret_hex)
    core.write_json_atomic(out / "bundle.json", m); return m


def _pyver(py):
    return _run([py, "-c", "import sys;print('%d.%d'%sys.version_info[:2])"]).strip()


def python_ok(want, py=None):
    """Les roues sont specifiques a la version mineure de Python : on le verifie avant d'installer (message clair plutot qu'une erreur pip obscure)."""
    try: return _pyver(py or _pick_python(core.Home(tempfile.gettempdir()), {}) or sys.executable) == want
    except Exception: return False


def verify_bundle(bdir, variant, public_key="", allow_unsigned=False, workers=4):
    """Controle COMPLET avant toute utilisation : signature (ou consentement explicite a l'absence de signature), variante, empreinte et taille de chaque fichier, fichiers non declares."""
    bdir = pathlib.Path(bdir); m = core.read_json(bdir / "bundle.json", None)
    if not m or m.get("product") != "ofsi-bundle": raise RuntimeError("bundle.json absent ou invalide")
    if m.get("signature"):
        if not public_key: raise RuntimeError("bundle signe mais aucune cle publique de confiance (public_key dans worker.json)")
        if not B.verify_manifest(m, public_key): raise RuntimeError("signature du bundle invalide")
    elif not allow_unsigned: raise RuntimeError("bundle non signe : refuse (allow_unsigned_bundle=true pour accepter l'integrite par empreintes seules)")
    if m["variant"] != variant: raise RuntimeError(f"bundle {m['variant']} != variante demandee {variant}")
    standalone = any(f["name"].startswith("python/") for f in m["files"])           # Python autonome fourni : la version systeme n'a pas d'importance
    if m.get("python") and not standalone and "wheels" not in m.get("skipped", []) and not python_ok(m["python"]): raise RuntimeError(f"les roues du bundle sont pour Python {m['python']} (autre version trouvee) : utiliser un bundle correspondant")
    declared = set()
    def chk(f):
        n = f["name"]
        if os.path.isabs(n) or ".." in pathlib.PurePosixPath(n).parts: raise RuntimeError(f"nom interdit : {n}")
        p = bdir / n; declared.add(n)
        if not p.is_file() or p.stat().st_size != f["size"] or transfer.file_sha256(p) != f["sha256"]: raise RuntimeError(f"fichier du bundle corrompu ou manquant : {n}")
    with ThreadPoolExecutor(max_workers=workers) as ex: list(ex.map(chk, m["files"]))
    extra = [f.relative_to(bdir).as_posix() for f in bdir.rglob("*") if f.is_file() and f.name != "bundle.json" and f.relative_to(bdir).as_posix() not in declared]
    if extra: raise RuntimeError(f"fichiers non declares dans le bundle : {extra[:3]}")
    return m
