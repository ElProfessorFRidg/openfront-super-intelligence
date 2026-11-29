"""Protocole partage coordinateur <-> workers <-> CLI : constantes, cles de compatibilite, JSON canonique, client HTTP minimal (bibliotheque standard).

Cles de compatibilite (calculees depuis le CONTENU des fichiers d'un commit, voir bundle.py) :
  engine   commit epingle du moteur officiel (ofsi.sh)          adapter  adapter/*.mts (demon, observations brutes, candidats)
  actions  ofsi/rl2/space.py (espace d'actions)                  obs      adapter/observe.mts + adapter/state2.mts + ofsi/rl2/space.py
  model    ofsi/rl2/model.py + ofsi/rl2/ckpt.py (architecture)  reward   ofsi/rl2/env2.py (recompenses, fins d'episode)
  training ofsi/rl2/ppo2.py (protocole PPO)                       eval     ofsi/rl2/eval2.py (protocole d'evaluation)
  deps     requirements-lock.txt
Une cle differente = incompatible PAR DEFAUT (prudent : un commentaire modifie suffit). Une migration validee se declare explicitement
(`ofsi_dist.py version-equiv`), jamais implicitement : on ne melange jamais silencieusement des donnees ou des modeles incompatibles."""
import json, hashlib, ssl, time, urllib.request, urllib.error

PROTOCOL = 1
COMPAT_KEYS = ["engine", "adapter", "actions", "obs", "model", "reward", "training", "eval", "deps"]
COMPAT_FILES = {
    "adapter": ["adapter/daemon.mts", "adapter/env.mts", "adapter/observe.mts", "adapter/state2.mts", "adapter/cands.mts"],
    "actions": ["ofsi/rl2/space.py"],
    "obs": ["adapter/observe.mts", "adapter/state2.mts", "ofsi/rl2/space.py"],
    "model": ["ofsi/rl2/model.py", "ofsi/rl2/ckpt.py"],
    "reward": ["ofsi/rl2/env2.py"],
    "training": ["ofsi/rl2/ppo2.py"],
    "eval": ["ofsi/rl2/eval2.py"],
    "deps": ["requirements-lock.txt"],
}
# Ce qu'il faut avoir en commun pour... (utilise par le coordinateur au moment d'attribuer une tache)
COMPAT_FOR = {
    "checkpoint": ["model", "actions", "obs"],                                  # charger un checkpoint et le faire jouer
    "resume": ["model", "actions", "obs", "reward", "training"],               # reprendre un entrainement (meme protocole)
    "eval_compare": ["engine", "adapter", "actions", "obs", "eval"],           # comparer deux evaluations entre elles
}
TASK_KINDS = ["synthetic", "selftest", "ppo_train", "eval", "paired_eval", "script"]
TERMINAL = {"succeeded", "failed", "cancelled"}
STATUSES = ["held", "waiting", "ready", "leased", "running", "suspending", "suspended", "succeeded", "failed", "cancelled", "blocked"]


def canonical(obj):
    """JSON canonique (cles triees, sans espaces) : base des signatures et des empreintes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def fingerprint(obj, n=16): return hashlib.sha256(canonical(obj)).hexdigest()[:n]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()


def now(): return time.time()


class HTTPError(Exception):
    def __init__(self, code, body):
        super().__init__(f"HTTP {code}: {body[:300]}"); self.code = code; self.body = body


class Client:
    """Client JSON minimal. `token` -> en-tete Authorization: Bearer. `cafile` : CA supplementaire (certificat auto-signe en test).
    Les erreurs reseau levent OSError/URLError : c'est a l'appelant de reessayer (le worker le fait avec un recul exponentiel)."""

    def __init__(self, base, token="", cafile=None, timeout=60):
        self.base = base.rstrip("/"); self.token = token; self.timeout = timeout
        self.ctx = ssl.create_default_context(cafile=cafile) if cafile else None

    def _req(self, method, path, body=None, raw=None, headers=None, stream_to=None):
        h = {"User-Agent": "ofsi-dist/1"}
        if self.token: h["Authorization"] = "Bearer " + self.token
        data = None
        if raw is not None: data = raw; h["Content-Type"] = "application/octet-stream"
        elif body is not None: data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        h.update(headers or {})
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as r:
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
        with open(filepath, "rb") as f: return self._req("PUT", path, raw=f.read())
    def download(self, path, dest): return self._req("GET", path, stream_to=dest)
