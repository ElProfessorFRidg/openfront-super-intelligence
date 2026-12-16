"""Protocole partage coordinateur <-> workers <-> CLI : constantes, cles de compatibilite, JSON canonique, client HTTP minimal (bibliotheque standard).

Cles de compatibilite (calculees depuis le CONTENU des fichiers d'un commit, voir bundle.py) :
  engine   commit epingle du moteur officiel (ofsi.sh)          adapter  adapter/*.mts (demon, observations brutes, candidats)
  actions  ofsi/rl2/space.py (espace d'actions)                  obs      adapter/observe.mts + adapter/state2.mts + ofsi/rl2/space.py
  model    ofsi/rl2/model.py + ofsi/rl2/ckpt.py (architecture)  reward   ofsi/rl2/env2.py (recompenses, fins d'episode)
  training ofsi/rl2/ppo2.py (protocole PPO)                       eval     ofsi/rl2/eval2.py (protocole d'evaluation)
  deps     requirements-lock.txt
Une cle differente = incompatible PAR DEFAUT (prudent : un commentaire modifie suffit). Une migration validee se declare explicitement
(`ofsi_dist.py version-equiv`), jamais implicitement : on ne melange jamais silencieusement des donnees ou des modeles incompatibles."""
import json, hashlib, os, ssl, subprocess, time, urllib.request, urllib.error

PROTOCOL = 1
COMPAT_KEYS = ["engine", "adapter", "actions", "obs", "model", "reward", "training", "eval", "deps"]
COMPAT_FILES = {
    "adapter": ["adapter/daemon.mts", "adapter/env.mts", "adapter/observe.mts", "adapter/state2.mts", "adapter/cands.mts"],
    "actions": ["ofsi/rl2/space.py"],
    "obs": ["adapter/observe.mts", "adapter/state2.mts", "ofsi/rl2/space.py"],
    "model": ["ofsi/rl2/model.py", "ofsi/rl2/ckpt.py"],
    "reward": ["ofsi/rl2/env2.py", "ofsi/rl2/vecenv2.py"],
    "training": ["ofsi/rl2/ppo2.py", "ofsi/rl2/realistic.py", "ofsi/rl2/pretrain.py"],
    "eval": ["ofsi/rl2/eval2.py"],
    "deps": ["requirements-lock.txt"],
}
# Ce qu'il faut avoir en commun pour... (utilise par le coordinateur au moment d'attribuer une tache)
COMPAT_FOR = {
    "checkpoint": ["model", "actions", "obs"],                                  # charger un checkpoint et le faire jouer
    "resume": ["model", "actions", "obs", "reward", "training"],               # reprendre un entrainement (meme protocole)
    "eval_compare": ["engine", "adapter", "actions", "obs", "eval"],           # comparer deux evaluations entre elles
}
# Variables d'environnement qu'une tache peut fixer (profils du projet). Tout le reste est refuse. Elles font partie de l'empreinte de la tache,
# sont heritees du modele source (init_from) et une difference de profil entre un checkpoint et la tache qui le reprend BLOQUE la tache.
# OFSI_FRACS (grille de fractions : v1 = 5 niveaux, fine = 24) et OFSI_SPAWNFEAT (caracteristique d'apparition : legacy | share) font partie de l'architecture
# enregistree dans chaque checkpoint (`arch.n_fracs`, `arch.spawnfeat`) : un checkpoint it2b/it3 exige OFSI_OBS=v3, OFSI_FRACS=fine, OFSI_SPAWNFEAT=share.
TASK_ENV = {"OFSI_OBS": r"v2|v3", "OFSI_REWARD": r"linear|log", "OFSI_N_PLAYERS": r"[1-9][0-9]{0,2}", "OFSI_AGG": r"0|1", "OFSI_FRACS": r"v1|fine", "OFSI_SPAWNFEAT": r"legacy|share"}
PROFILE_KEYS = ["OFSI_OBS", "OFSI_N_PLAYERS", "OFSI_AGG", "OFSI_REWARD", "OFSI_FRACS", "OFSI_SPAWNFEAT"]


def check_task_env(env):
    import re as _re
    env = env or {}
    if not isinstance(env, dict): raise ValueError("env : objet attendu")
    for k, v in env.items():
        if k not in TASK_ENV or not _re.fullmatch(TASK_ENV[k], str(v)): raise ValueError(f"variable d'environnement refusee : {k}={v!r}")
    return {k: str(v) for k, v in env.items()}


TASK_KINDS = ["synthetic", "selftest", "ppo_train", "eval", "paired_eval", "script"]
TERMINAL = {"succeeded", "failed", "cancelled"}
STATUSES = ["held", "waiting", "ready", "leased", "running", "suspending", "suspended", "succeeded", "failed", "cancelled", "blocked"]


def canonical(obj):
    """JSON canonique (cles triees, sans espaces) : base des signatures et des empreintes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def fingerprint(obj, n=16): return hashlib.sha256(canonical(obj)).hexdigest()[:n]


def open_shared(path):
    """Ouvre en lecture SANS bloquer un remplacement atomique concurrent. Sous Windows, open() refuse FILE_SHARE_DELETE : une tache
    (ppo2.py, os.replace du checkpoint) planterait si le worker lit le fichier au meme moment. Ailleurs : open() ordinaire."""
    if os.name != "nt": return open(path, "rb")
    import ctypes, msvcrt
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    h = k32.CreateFileW(str(path), 0x80000000, 0x1 | 0x2 | 0x4, None, 3, 0x80, None)   # GENERIC_READ, partage lecture|ecriture|suppression, OPEN_EXISTING
    if h in (None, wintypes.HANDLE(-1).value): raise ctypes.WinError(ctypes.get_last_error())
    return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), "rb")


def sha256_file(path):
    h = hashlib.sha256()
    with open_shared(path) as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()


def now(): return time.time()


class HTTPError(Exception):
    def __init__(self, code, body):
        super().__init__(f"HTTP {code}: {body[:300]}"); self.code = code; self.body = body


NO_WINDOW = 0x08000000    # CREATE_NO_WINDOW


def hidden_kwargs(extra_flags=0):
    """Arguments `subprocess` qui ne creent AUCUNE fenetre (Windows). Indispensable : quand un processus SANS console (pythonw.exe, tache planifiee,
    lanceur VBS) demarre un programme console (nvidia-smi, powershell, python.exe, taskkill...), Windows ouvre une nouvelle fenetre pour chacun : c'etait
    les « fenetres qui clignotent une demi-seconde ». Les descendants heritent de cette console invisible (node.exe lance par une tache : aucune fenetre).
    Hors Windows : aucun argument supplementaire."""
    if os.name != "nt": return {}
    si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW; si.wShowWindow = 0      # SW_HIDE (ceinture et bretelles)
    return {"creationflags": NO_WINDOW | extra_flags, "startupinfo": si}


def system_proxy(url):
    """Proxy que le SYSTEME utilise pour `url` (Windows : GetSystemWebProxy -> reglages Internet Options, PAC, WPAD, ce que fait le navigateur ; urllib ne
    sait lire que le proxy fixe du registre). Retourne '' si l'acces est direct ou hors Windows. Mesure sur un reseau d'organisation : connexion directe
    refusee (port 443 inaccessible) alors que le navigateur passait par un proxy."""
    import re, subprocess
    if os.name != "nt" or not re.fullmatch(r"https?://[A-Za-z0-9._:/-]+", url or ""): return ""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", f"([System.Net.WebRequest]::GetSystemWebProxy()).GetProxy([uri]'{url}').AbsoluteUri"],
                           capture_output=True, text=True, timeout=30, **hidden_kwargs())
        out = r.stdout.strip().rstrip("/")
        return "" if (not out or out == url.rstrip("/") or out.startswith(url.rstrip("/"))) else out
    except Exception: return ""


class Client:
    """Client JSON minimal. `token` -> en-tete Authorization: Bearer. `cafile` : CA supplementaire (certificat auto-signe en test).
    Les erreurs reseau levent OSError/URLError : c'est a l'appelant de reessayer (le worker le fait avec un recul exponentiel)."""

    def __init__(self, base, token="", cafile=None, timeout=60, proxy=None):
        """proxy : None = comportement par defaut d'urllib (variables HTTPS_PROXY, proxy fixe du registre) ; 'none' = connexion directe ; 'http://hote:port' = ce proxy."""
        self.base = base.rstrip("/"); self.token = token; self.timeout = timeout; self.proxy = proxy
        self.ctx = ssl.create_default_context(cafile=cafile) if cafile else None
        self.set_proxy(proxy)

    def set_proxy(self, proxy):
        """Change la route reseau SANS recreer le client (les methodes deja liees restent valides)."""
        self.proxy = proxy
        handlers = [urllib.request.HTTPSHandler(context=self.ctx)] if self.ctx else []
        if proxy: handlers.append(urllib.request.ProxyHandler({} if proxy == "none" else {"http": proxy, "https": proxy}))
        self.opener = urllib.request.build_opener(*handlers)

    def _req(self, method, path, body=None, raw=None, headers=None, stream_to=None):
        h = {"User-Agent": "ofsi-dist/1"}
        if self.token: h["Authorization"] = "Bearer " + self.token
        data = None
        if raw is not None: data = raw; h["Content-Type"] = "application/octet-stream"
        elif body is not None: data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        h.update(headers or {})
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with self.opener.open(req, timeout=self.timeout) as r:
                if stream_to is not None:
                    with open(stream_to, "wb") as f:
                        for chunk in iter(lambda: r.read(1 << 20), b""): f.write(chunk)
                    return None
                payload = r.read()
                return json.loads(payload) if r.headers.get("Content-Type", "").startswith("application/json") else payload
        except urllib.error.HTTPError as e:
            raise HTTPError(e.code, e.read().decode("utf-8", "replace")) from None

    def get(self, path): return self._req("GET", path)
    def post(self, path, body=None): return self._req("POST", path, body=body or {})
    def put_file(self, path, filepath):
        with open_shared(filepath) as f: return self._req("PUT", path, raw=f.read())
    def download(self, path, dest): return self._req("GET", path, stream_to=dest)
