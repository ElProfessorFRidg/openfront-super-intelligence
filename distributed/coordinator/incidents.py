"""Classification des erreurs et politique de reprise (CTRL-06 / CTRL-09). Deterministe : AUCUN modele de langage dans la boucle des baux.

`classify(error, exit_code, error_class)` -> classe stable parmi CLASSES, avec `scope` (machine / commun / scientifique) et la politique associee :
 retry (oui/non), backoff exponentiel + jitter, exclusion de la machine, quarantaine, besoin d'une action humaine.
Une erreur scientifique (NaN, divergence, donnees invalides) n'est JAMAIS « reparee » en relancant : elle demande une decision (pas de retry aveugle)."""
import random, re

CLASSES = ("config", "oom", "gpu", "disk", "network", "env", "engine", "version", "timeout", "data", "diverge", "crash")
# (classe, motif, perimetre) : le premier qui correspond gagne ; l'ordre va du plus specifique au plus general
RULES = [
    ("config", re.compile(r"DeviceMismatch|ProfileMismatch|profil de la tache incompatible|grille de fractions du checkpoint|checkpoint entraine avec OFSI_SPAWNFEAT|profil d'observation du checkpoint .* != profil du processus|checkpoint au profil d'observation v4"), "commun"),
    ("oom", re.compile(r"(?i)MemoryError|out of memory|cannot allocate memory|std::bad_alloc|JavaScript heap out of memory|ENOMEM"), "machine"),
    ("gpu", re.compile(r"(?i)CUDA error|CUDA out of memory|cudnn|no kernel image|NVIDIA|device-side assert|CUBLAS"), "machine"),
    ("disk", re.compile(r"(?i)No space left|ENOSPC|disk full|espace disque|\[Errno 28\]|WinError 112|PermissionError.*(data|runs)"), "machine"),
    ("network", re.compile(r"(?i)ConnectionResetError|ConnectionRefused|TimeoutError|timed out|Temporary failure in name resolution|getaddrinfo|SSLError|CERTIFICATE_VERIFY|ProxyError|407 Proxy|WinError 10054|WinError 10060|EAI_AGAIN|ECONNRESET|ETIMEDOUT"), "machine"),
    ("version", re.compile(r"(?i)incompatible (?:protocol|version)|protocole|compat(?:ibility)? mismatch|version .* absente|unknown action|schema"), "commun"),
    ("env", re.compile(r"(?i)ModuleNotFoundError|ImportError|No module named|npm ERR|Cannot find package 'tsx'|tsx: not found|node: command not found|Cannot find module|python.*not found|(?<![\w.\\/])venv\b(?![\\/])|ENOENT.*(node|npm|python)"), "machine"),
    ("diverge", re.compile(r"(?i)\bnan\b|loss is nan|diverg|inf\b.*(?:loss|grad)|exploding gradient"), "scientifique"),
    ("data", re.compile(r"(?i)checkpoint .*(?:invalid|corrompu|corrupt)|sha256|hash mismatch|unpickl|invalid dataset|donnees invalides|truncated|EOFError"), "scientifique"),
    ("engine", re.compile(r"(?i)openfront|engine|moteur|GameRunner|Configuration invalide|map .* not found"), "commun"),
    ("timeout", re.compile(r"(?i)deadline|lease|bail|watchdog|hung|no progress"), "machine"),
]
POLICY = {   # retry, base backoff (s), exclure la machine, action humaine necessaire apres epuisement
    "config": dict(retry=False, backoff=0, exclude=False, human=True, note="profil de la tâche (env OFSI_OBS/OFSI_FRACS/OFSI_SPAWNFEAT) incompatible avec le checkpoint, ou périphérique vu par la tâche contraire à son device_mode (GPU visible en mode cpu, GPU absent en mode gpu) : corriger puis relancer une copie"),
    "oom": dict(retry=True, backoff=30, exclude=True, human=False, note="augmenter la RAM demandée (x1,5) et éviter cette machine"),
    "gpu": dict(retry=True, backoff=60, exclude=True, human=False, note="éviter cette machine ; repli CPU seulement si la tâche l'autorise"),
    "disk": dict(retry=True, backoff=300, exclude=True, human=True, note="libérer de l'espace sur la machine (action locale)"),
    "network": dict(retry=True, backoff=20, exclude=False, human=False, note="coupure réseau : reprise automatique, pas de contournement TLS/proxy"),
    "env": dict(retry=True, backoff=120, exclude=True, human=False, note="réparation ciblée du runtime (Updater/Setup) puis nouveau test"),
    "engine": dict(retry=True, backoff=60, exclude=False, human=True, note="bug moteur commun possible : confirmer sur plusieurs machines avant correctif"),
    "version": dict(retry=True, backoff=60, exclude=False, human=False, note="attendre/repointer vers une version compatible approuvée"),
    "timeout": dict(retry=True, backoff=15, exclude=False, human=False, note="bail expiré : reprise au dernier checkpoint confirmé"),
    "data": dict(retry=False, backoff=0, exclude=False, human=True, note="données ou checkpoint invalides : ne pas relancer à l'identique"),
    "diverge": dict(retry=False, backoff=0, exclude=False, human=True, note="échec scientifique : décision requise, jamais de retry aveugle"),
    "crash": dict(retry=True, backoff=30, exclude=False, human=False, note="crash non classé : limite de tentatives"),
}


def classify(error="", exit_code=None, declared=None):
    err = error or ""
    if exit_code in (137, -9, 3221225477) or declared == "oom": return "oom", "machine"
    if declared == "config": return "config", "commun"
    if declared in ("env",): return "env", "machine"
    for cls, rx, scope in RULES:
        if rx.search(err): return cls, scope
    return "crash", "inconnu"


def backoff_s(cls, attempt, rng=random):
    """Backoff exponentiel PLAFONNE a 1 h avec gigue +-25 % (evite les tempetes de reprises simultanees)."""
    base = POLICY.get(cls, POLICY["crash"])["backoff"]
    if base <= 0: return 0.0
    return min(3600.0, base * (2 ** max(0, attempt - 1))) * (0.75 + 0.5 * rng.random())


BREAKER_WINDOW_S = 3600; BREAKER_THRESHOLD = 3; BREAKER_BASE_S = 600


def breaker_quarantine(recent_failures, previous_trips=0):
    """Disjoncteur par machine : >= 3 echecs de classe machine dans l'heure -> quarantaine temporaire (10 min x 2^n, plafonnee a 6 h).
    Retourne la duree en secondes (0 = pas de quarantaine). La machine continue d'envoyer sa telemetrie : on voit POURQUOI elle est inactive."""
    n = sum(1 for f in recent_failures if f in ("oom", "gpu", "disk", "network", "env"))
    if n < BREAKER_THRESHOLD: return 0
    return min(6 * 3600, BREAKER_BASE_S * (2 ** previous_trips))
