"""Separation stricte PUBLIC / PRIVE (CTRL-17/18). Politique « default-deny » : le depot GitHub est PUBLIC, toute branche, PR, release ou artefact CI y est
lisible par tous. Ce module est la SEULE porte par laquelle un document peut quitter le VPS vers GitHub.

- `scan(obj)` : cherche des secrets (jetons GitHub / HuggingFace / enrolement / worker / Bearer / cles privees), des chemins locaux absolus, des adresses
  IP privees, des URL internes ou signees, dans le JSON imbrique (cles ET valeurs), les chaines encodees en base64 et les URL avec identifiants.
- `public_view(doc)` : projection autorisee (allowlist) d'un rapport de tache : pas d'identifiant de machine (remplace par un pseudonyme opaque et STABLE),
  pas de nom de machine, pas de chemin, pas de log brut. Les champs inconnus sont ECARTES (pas copies par defaut).
- `Gate.check(path, content)` : verdict `ok` / `quarantine` ; utilise par le publisher avant toute ecriture dans le depot.
- `visibility(repo, token)` : lit `private` via l'API GitHub ; `unknown` bloque la publication (jamais d'hypothese favorable).

AVEUGLE PAR DEFAUT (STR-145 et suivants) : le depot est PUBLIC et les IA du projet doivent rester aveugles aux issues de parties tant qu'une experience n'a pas de verdict. `outcome_scan`
detecte toute cle ou valeur qui ressemble a une issue de partie (win, survit, end, victoire, loss...). Un document `results/<experience>/...` qui en contient est RETENU (statut `withheld`, rien
n'est pousse) sauf si l'administrateur a libere cette experience (`meta.public_outcomes`) ; un document de telemetrie (`reports/<experience>/telemetrie.*`) n'a JAMAIS le droit d'en contenir :
compteurs seulement, quelle que soit l'experience.

Une fuite detectee met la ligne de la file en quarantaine (statut `quarantined`), cree un evenement qui demande l'attention du proprietaire et n'arrete PAS le
calcul. Rien n'est jamais supprime de l'historique Git automatiquement ; rotation de tout secret reellement expose = decision du proprietaire."""
import base64, hashlib, json, re, urllib.request, urllib.error

SECRET_PATTERNS = [
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("huggingface_token", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("worker_token", re.compile(r"\bwkr_[A-Za-z0-9_\-]{20,}\b")),
    ("enroll_token", re.compile(r"\benr_[A-Za-z0-9_\-]{16,}\b")),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}")),
    ("private_key", re.compile(r"-----BEGIN (?:[A-Z ]+)?PRIVATE KEY-----")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("url_credentials", re.compile(r"\b[a-z][a-z0-9+.\-]*://[^/\s:@]+:[^/\s@]+@")),
    ("signed_url", re.compile(r"(?i)[?&](?:X-Amz-Signature|X-Amz-Credential|X-Amz-Security-Token|X-Goog-Signature|X-Goog-Credential|sig|token|access_token|signature)=[A-Za-z0-9%._\-]{12,}")),
    ("auth_header", re.compile(r"(?i)\bauthorization\s*[:=]\s*(?:basic|bearer|token)\s+\S{8,}")),
]
PATH_PATTERNS = [
    ("windows_path", re.compile(r"(?<![\w])[A-Za-z]:[\\/][^\s\"'<>|]{2,}")),                                   # TOUT chemin absolu Windows (C:\OFSI, D:\Jean...)
    ("unc_path", re.compile(r"\\\\[\w.$-]+\\[^\s\"']+")),
    ("unix_home_path", re.compile(r"(?<![\w./:])/(?:home|root|Users|var|mnt|data|opt|srv|tmp|etc|media|private|Volumes)/[^\s\"']+")),
]
NET_PATTERNS = [
    ("private_ipv6", re.compile(r"(?i)(?<![\w:])(?:f[cd][0-9a-f]{2}|fe[89ab][0-9a-f]):[0-9a-f:]*(?![\w:])")),
    ("private_ip", re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|127\.0\.0\.1|169\.254\.\d{1,3}\.\d{1,3})\b")),
    ("local_host", re.compile(r"(?i)\b(?:localhost|[\w-]+\.(?:local|lan|internal|corp))\b(?::\d+)?")),
]
# champs d'un rapport de tache publiables tels quels (liste blanche) ; tout le reste est ecarte
PUBLIC_TOP = ("experiment", "task", "name", "kind", "outcome", "result_id", "params", "attempts", "elapsed_s", "published")
# jetons (mots) qui nomment l'issue d'une partie dans une cle : win/wins/won/winner, victoire(s), survit/survie/survived, loss/defeat, end/ended, vivants, tuiles_finales...
OUTCOME_TOKENS = frozenset(("win", "wins", "won", "winner", "winners", "winrate", "victoire", "victoires", "survit", "survie", "survive", "survives", "survived", "survival", "survivants",
                            "loss", "losses", "lose", "lost", "defeat", "defeats", "end", "ended", "vivants", "tuiles", "rank", "ranks", "elimine", "eliminated", "alive", "dead"))
# mots AMBIGUS : « end » designe l'issue d'une partie quand la valeur est un TEXTE (end: "win" / "loss_winner_other" / "timeout") mais aussi une echeance quand elle est un NOMBRE
# (run.end = fin estimee en ms, forme de widget/status.json) : ils ne sont des issues que si la valeur est un texte
AMBIGUOUS_TOKENS = frozenset(("end", "ended", "rank", "ranks"))
OUTCOME_VALUES = frozenset(("win", "won", "loss", "lost", "defeat", "victory", "victoire", "survived", "eliminated", "dead", "alive", "draw"))
SENSITIVE_KEYS = re.compile(r"(?i)(token|secret|password|passwd|api[_-]?key|authorization|credential|private[_-]?key|cookie|ssh)")


def _tokens(key): return [t for t in re.split(r"[^a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1_\2", str(key)).lower()) if t]


def outcome_scan(obj):
    """Constats [{rule: 'game_outcome', where, sample}] : toute CLE dont un mot designe une issue de partie (win, survit, end...) ou toute VALEUR texte egale a une issue (win, loss...).
    Les compteurs neutres (n, games, steps, elapsed_s, ready, running...) passent. `sample` ne contient que le nom de la cle, jamais sa valeur."""
    found = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                toks = set(_tokens(k)); hit = (OUTCOME_TOKENS - AMBIGUOUS_TOKENS) & toks or (AMBIGUOUS_TOKENS & toks if isinstance(v, str) else set())
                if hit: found.append({"rule": "game_outcome", "where": f"{path}/{k}", "sample": str(k)[:40]})
                walk(v, f"{path}/{k}")
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o): walk(v, f"{path}[{i}]")
        elif isinstance(o, str) and (o.strip().lower() in OUTCOME_VALUES or _OUTCOME_LINE.search(o)): found.append({"rule": "game_outcome", "where": path, "sample": "<valeur d'issue>"})
    walk(obj, ""); return found


def pseudonym(value, salt="ofsi-public-v1"):
    """Identifiant opaque STABLE (meme machine -> meme pseudonyme, pas de retour possible vers l'identifiant reel)."""
    return "m_" + hashlib.sha256((salt + ":" + str(value)).encode()).hexdigest()[:10]


def _walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path + "/" + str(k), "key", str(k)
            yield from _walk(v, path + "/" + str(k))
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj): yield from _walk(v, f"{path}[{i}]")
    elif isinstance(obj, str): yield path, "value", obj
    elif obj is not None and not isinstance(obj, (int, float, bool)): yield path, "value", str(obj)


def _candidates(text):
    """Le texte lui-meme + les segments base64 plausibles decodes (un secret encode ne doit pas passer)."""
    yield text
    for m in re.finditer(r"[A-Za-z0-9+/=_\-]{24,}", text):
        s = m.group(0).replace("-", "+").replace("_", "/")
        try: dec = base64.b64decode(s + "=" * (-len(s) % 4), validate=False).decode("utf-8", "ignore")
        except Exception: continue
        if dec and sum(c.isprintable() for c in dec) / len(dec) > 0.9: yield dec


def scan(obj, *, allow_paths=False, allow_net=False):
    """Retourne la liste des constats [{rule, where, kind, sample}] ; `sample` est TOUJOURS masque."""
    found = []
    pats = SECRET_PATTERNS + ([] if allow_paths else PATH_PATTERNS) + ([] if allow_net else NET_PATTERNS)
    for where, kind, text in _walk(obj):
        if kind == "key" and SENSITIVE_KEYS.search(text) and text.lower() not in ("token_label",):
            found.append({"rule": "sensitive_key", "where": where, "sample": text[:40]})
        for cand in _candidates(text):
            for rule, rx in pats:
                m = rx.search(cand)
                if m:
                    s = m.group(0); found.append({"rule": rule, "where": where, "sample": s[:6] + "…" + f"({len(s)} car.)"})
                    break
            else: continue
            break
    return found


def redact(text):
    """Remplace secrets, chemins et adresses privees d'une chaine (pour messages d'erreur / journaux)."""
    if not isinstance(text, str): return text
    for rule, rx in SECRET_PATTERNS + PATH_PATTERNS + NET_PATTERNS: text = rx.sub(f"[{rule}]", text)
    return text


def public_view(doc):
    """Projection PUBLIQUE d'un rapport de tache : allowlist, machine pseudonymisee, aucun chemin ni log brut, resume du resultat sans artefacts prives."""
    out = {k: doc[k] for k in PUBLIC_TOP if k in doc}
    repro = doc.get("reproducibility") or {}; mach = repro.get("machine") or {}
    out["reproducibility"] = {"code_commit": repro.get("code_commit"), "version": repro.get("version"), "compat": repro.get("compat"),
                              "init_checkpoint_sha256": repro.get("init_checkpoint_sha256") or None,
                              "machine": {"id": pseudonym(mach.get("worker")), "cores": mach.get("cores"), "ram_gb": mach.get("ram_gb"), "os": (mach.get("os") or "")[:40],
                                          "gpu": [g for g in (mach.get("gpu") or [])][:4], "torch": mach.get("torch"), "device_used": mach.get("device_used")}}
    res = doc.get("result")
    if isinstance(res, dict): out["result"] = {k: v for k, v in res.items() if k not in ("artifacts", "log", "stdout", "stderr", "paths") and not SENSITIVE_KEYS.search(k)}
    else: out["result"] = res
    arts = (res or {}).get("artifacts") if isinstance(res, dict) else None
    out["artifacts"] = [{"kind": a.get("kind"), "sha256": a.get("sha"), "size": a.get("size")} for a in (doc.get("artifacts") or arts or []) if isinstance(a, dict)]  # identifiants opaques seulement, pas de nom ni d'URL
    ck = (doc.get("checkpoint") or {}).get("sha256"); out["checkpoint_sha256"] = ck
    if doc.get("error"): out["error_class_hint"] = "voir stockage prive"                                         # le texte d'erreur brut reste PRIVE
    out["storage"] = "prive (reference opaque : sha256)"; return json.loads(json.dumps(out, default=str))


class Gate:
    """Porte de publication. `policy` : allow_paths / allow_net sont toujours faux pour GitHub public. `released(experience) -> bool` : experiences dont l'administrateur a libere les
    issues (verdict publie) ; par defaut AUCUNE (aveugle). Verdicts : `ok` | `quarantine` (secret, chemin, adresse privee : intervention humaine) | `withhold` (issue de partie : retenu, sans alerte)."""
    def __init__(self, released=None): self.released = released or (lambda experiment: False)

    @staticmethod
    def kind(path):
        parts = path.replace("\\", "/").split("/")
        if len(parts) >= 3 and parts[0] == "reports" and parts[-1] in ("telemetrie.json", "telemetrie.md", "widget.json"): return "telemetry", parts[1]
        if len(parts) >= 3 and parts[0] in ("results", "reports"): return "results", parts[1]
        return "other", None

    def check(self, path, content):
        try: obj = json.loads(content)
        except ValueError: obj = content                      # fichier texte : scanne tel quel
        if ".." in path.replace("\\", "/").split("/") or path.startswith(("/", "\\")) or ":" in path.split("/")[0]:
            return {"verdict": "quarantine", "findings": [{"rule": "bad_path", "where": path, "sample": path[:40]}]}
        f = scan(obj)
        if f: return {"verdict": "quarantine", "findings": f[:20]}
        kind, exp = self.kind(path)
        if kind == "telemetry" or (kind == "results" and not self.released(exp)):
            # un texte libre (markdown) est scanne par motifs d'issue chiffree ; un JSON par cles et valeurs
            o = outcome_scan(obj) if not isinstance(obj, str) else outcome_scan_text(obj)
            if o: return {"verdict": "quarantine" if kind == "telemetry" else "withhold", "findings": o[:20]}
        return {"verdict": "ok", "findings": []}


_OUTCOME_LINE = re.compile(r"(?i)\b(?:victoires?|wins?|won|survit|survie|survived|survival|defaites?|defeats?|loss(?:es)?|lost|vivants[_ ]fin)\b\s*[:=|]\s*\d")


def outcome_scan_text(text):
    """Texte libre (markdown de telemetrie) : « victoires : 12 », « win = 3 »... Les compteurs neutres (prêtes, en cours, réussies) ne declenchent rien."""
    return [{"rule": "game_outcome", "where": f"ligne {i + 1}", "sample": "<issue chiffrée>"} for i, l in enumerate(str(text).splitlines()) if _OUTCOME_LINE.search(l)][:20]


def visibility(repo_full_name, token="", opener=None):
    """'public' | 'private' | 'unknown' pour owner/repo, via l'API GitHub. 'unknown' (reseau, quota, 404, droits) BLOQUE la publication."""
    req = urllib.request.Request(f"https://api.github.com/repos/{repo_full_name}", headers={"Accept": "application/vnd.github+json", "User-Agent": "ofsi-coordinator", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=15) as r: d = json.loads(r.read().decode("utf-8"))
        return "private" if d.get("private") is True else "public" if d.get("private") is False else "unknown"
    except (urllib.error.URLError, OSError, ValueError, TimeoutError): return "unknown"
