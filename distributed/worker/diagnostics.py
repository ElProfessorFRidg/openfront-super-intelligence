"""Diagnostics distants TYPES du worker (CTRL-06 / CTRL-07). LISTE FERMEE (allowlist) : le coordinateur ne peut demander que des identifiants de cette liste ;
aucun shell, aucune commande ni code fourni a distance, aucun chemin fourni par l'appelant (seul `repair_args.version` est accepte, valide par expression reguliere
puis recoupe avec l'etat REEL du disque). Chaque diagnostic a un delai maximal, un resultat structure et EXPURGE (chemins personnels, noms d'utilisateur, secrets
remplaces), et porte le correlation_id de la demande. Bibliotheque standard uniquement.

Une seule action de reparation existe : `purge_cache_version` (supprime UNE version en cache dont l'etat est prouve corrompu ; le prochain `prepare_version` la
re-telecharge et re-verifie signature + SHA-256). Jamais pendant une tache. Tout le reste = recommandation."""
import json, os, pathlib, re, shutil, ssl, subprocess, sys, threading, time, urllib.error, urllib.request

from distributed.common.protocol import sha256_file, hidden_kwargs
from distributed.worker import hw as HW

IDS = ("disk", "python", "engine", "network", "resources", "cache")
REPAIRS = ("purge_cache_version",)
TIMEOUTS = {"disk": 20, "python": 60, "engine": 45, "network": 20, "resources": 25, "cache": 30}      # secondes, delai maximal par diagnostic
VID_RX = re.compile(r"[A-Za-z0-9_.\-]{1,64}")
_SECRET = re.compile(r"(?i)(bearer\s+[A-Za-z0-9._\-]{8,}|enr_[A-Za-z0-9_\-]{8,}|(?:token|secret|password|api[_-]?key)\s*[=:]\s*\S+|://[^/\s:@]+:[^/\s@]+@)")
_PATH = re.compile(r"(?:[A-Za-z]:\\(?:Users|Documents and Settings)\\[^\\\s\"']+|/(?:home|Users|root)/[^/\s\"']+)")


class Ctx:
    """Contexte d'execution (lecture seule) : dossier de travail, runtime, interpreteurs, client reseau du worker, etat courant."""
    def __init__(self, base, runtime="", python="", node="", client=None, busy=lambda: False):
        self.base = pathlib.Path(base); self.runtime = runtime or ""; self.python = python or sys.executable; self.node = node or ""; self.client = client; self.busy = busy


def redact(text, ctx=None, limit=600):
    """Expurge un texte : dossier de travail -> <work_dir>, dossier utilisateur -> <home>, noms d'utilisateur dans les chemins, secrets -> [secret]."""
    if not isinstance(text, str): return text
    if ctx is not None:
        for p, tag in ((str(ctx.base), "<work_dir>"), (ctx.runtime, "<runtime>")):
            if p and len(p) > 3: text = text.replace(p, tag)
    h = os.path.expanduser("~")
    if h and len(h) > 3 and h != os.sep: text = text.replace(h, "<home>")
    text = _PATH.sub("<home>", text)
    return _SECRET.sub("[secret]", text)[:limit]


def _clean(o, ctx):
    if isinstance(o, str): return redact(o, ctx)
    if isinstance(o, dict): return {str(k)[:40]: _clean(v, ctx) for k, v in list(o.items())[:40]}
    if isinstance(o, (list, tuple)): return [_clean(v, ctx) for v in list(o)[:40]]
    return o if isinstance(o, (int, float, bool)) or o is None else str(o)[:200]


def _run(cmd, timeout, cwd=None):
    """Sous-processus a arguments FIXES (jamais fournis par le coordinateur), sans fenetre, avec delai."""
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, **hidden_kwargs())
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def _ver(cmd, timeout=15):
    try: rc, out = _run(cmd, timeout); return {"ok": rc == 0, "version": out.splitlines()[0][:80] if out else ""}
    except FileNotFoundError: return {"ok": False, "version": "", "error": "introuvable"}
    except subprocess.TimeoutExpired: return {"ok": False, "version": "", "error": "delai depasse"}
    except OSError as e: return {"ok": False, "version": "", "error": type(e).__name__}


def d_disk(ctx):
    base = ctx.base; du = shutil.disk_usage(base); free = round(du.free / 2**30, 2); d = {"free_gb": free, "total_gb": round(du.total / 2**30, 1)}
    probe = base / f".diag_{os.getpid()}_{int(time.time() * 1000)}"; payload = os.urandom(1 << 20)
    try:
        with open(probe, "wb") as f: f.write(payload); f.flush(); os.fsync(f.fileno())
        d["write_ok"] = probe.read_bytes() == payload
    except OSError as e: d["write_ok"] = False; d["write_error"] = type(e).__name__ + (f" errno {e.errno}" if e.errno else "")
    finally:
        try: probe.unlink()
        except OSError: pass
    if not d["write_ok"]: return "fail", d, "ecriture impossible dans le dossier de travail (droits, ACL, antivirus ou disque plein)"
    if free < 2: return "fail", d, "moins de 2 Go libres : liberer de l'espace sur le disque du worker"
    if free < 10: return "warn", d, "moins de 10 Go libres : les gros checkpoints peuvent echouer"
    return "ok", d, ""


def d_python(ctx):
    d = {"python": _ver([ctx.python, "--version"]), "host_python": sys.version.split()[0]}
    node = ctx.node or shutil.which("node") or ""; d["node"] = _ver([node, "--version"]) if node else {"ok": False, "version": "", "error": "absent"}
    npm = shutil.which("npm") or ""
    if not npm and node:
        for c in ("npm.cmd", "npm"):
            if (pathlib.Path(node).parent / c).exists(): npm = str(pathlib.Path(node).parent / c); break
    d["npm"] = _ver([npm, "--version"], 25) if npm else {"ok": False, "version": "", "error": "absent"}
    try:
        rc, out = _run([ctx.python, "-c", "import torch;print(torch.__version__, bool(torch.cuda.is_available()))"], 40)
        d["torch"] = {"ok": rc == 0, "version": out.split()[0] if rc == 0 and out else "", "cuda": rc == 0 and out.split()[-1] == "True", **({} if rc == 0 else {"error": "import impossible"})}
    except subprocess.TimeoutExpired: d["torch"] = {"ok": False, "version": "", "error": "delai depasse (import lent)"}
    except OSError as e: d["torch"] = {"ok": False, "version": "", "error": type(e).__name__}
    if not d["python"]["ok"]: return "fail", d, "interpreteur Python d'execution inutilisable : reparer le runtime (Updater/Setup)"
    if not d["node"]["ok"]: return "fail", d, "Node absent ou inutilisable : le moteur OpenFront ne peut pas tourner (reparer le runtime)"
    if not d["torch"]["ok"] or not d["npm"]["ok"]: return "warn", d, "torch ou npm indisponible : seules les taches sans entrainement/installation sont possibles"
    return "ok", d, ""


def d_engine(ctx):
    ok, why = HW.engine_ok(ctx.runtime); d = {"engine_present": ok, "detail": why}
    if not ok: return "fail", d, "moteur absent du runtime : relancer la reparation du runtime (Updater)"
    node = ctx.node or HW.find_node(ctx.runtime); e = pathlib.Path(ctx.runtime) / "vendor" / "openfront-engine"
    try: rc, out = _run([node, "-e", "process.exit(typeof process.version==='string'?0:1)"], 20, cwd=str(e)); d["node_smoke"] = rc == 0
    except (OSError, subprocess.TimeoutExpired) as ex: d["node_smoke"] = False; d["error"] = type(ex).__name__
    d["tsx"] = (e / "node_modules" / "tsx").is_dir() or (e / "node_modules" / ".bin").is_dir()
    if not d["node_smoke"]: return "fail", d, "Node ne demarre pas dans le dossier du moteur"
    if not d["tsx"]: return "warn", d, "tsx absent de node_modules : reinstaller les dependances du moteur (npm ci) via la reparation du runtime"
    return "ok", d, ""


def d_network(ctx):
    """Joignabilite du coordinateur SANS contourner proxy/TLS : on constate seulement, on classe la cause (DNS / proxy / TLS / delai / refus)."""
    c = ctx.client
    if c is None: return "error", {"error": "pas de client reseau"}, ""
    d = {"proxy": "configure" if c.proxy and c.proxy != "none" else ("direct" if c.proxy == "none" else "defaut")}; t0 = time.time()
    try:
        with c.opener.open(urllib.request.Request(c.base + "/healthz", headers={"User-Agent": "ofsi-dist/1"}), timeout=10) as r: d["http"] = r.status
    except urllib.error.HTTPError as e:
        d["http"] = e.code
        if e.code == 407: d["cause"] = "proxy_auth"; return "fail", d, "le proxy exige une authentification (407) : demander a l'administrateur reseau d'autoriser le domaine ; aucun contournement"
    except (urllib.error.URLError, OSError) as e:
        r = getattr(e, "reason", e); d["error"] = type(r).__name__; s = str(r).lower()
        d["cause"] = "tls" if isinstance(r, ssl.SSLError) or "certificate" in s else "dns" if "name resolution" in s or "getaddrinfo" in s or "11001" in s else "timeout" if "timed out" in s else "refused" if "refused" in s else "autre"
        return "fail", d, {"tls": "certificat TLS refuse : verifier l'heure de la machine et l'inspection TLS du reseau ; ne jamais desactiver la verification",
                           "dns": "nom du coordinateur non resolu : verifier la connexion/DNS", "timeout": "delai depasse : pare-feu ou proxy qui bloque",
                           "refused": "connexion refusee : coordinateur arrete ou port bloque"}.get(d["cause"], "coordinateur injoignable")
    d["latency_ms"] = round((time.time() - t0) * 1000); return "ok", d, ""


def d_resources(ctx):
    tot, avail = HW.ram_gb(); g = HW.gpus(); d = {"ram_total_gb": tot, "ram_avail_gb": avail, "gpus": [{"vram_gb": x["vram_gb"], "vram_free_gb": x["vram_free_gb"], "util": x["util"]} for x in g]}
    if avail < 1: return "fail", d, "moins de 1 Go de RAM disponible : fermer des applications ou baisser max_ram_gb"
    if avail < 3 or any(x["vram_free_gb"] < 1 for x in g): return "warn", d, "memoire (RAM ou VRAM) tres limitee : risque d'echec memoire pour les grosses taches"
    return "ok", d, ""


def _cache_state(base):
    """Examine versions/<id> et le bundle en cache : retourne {vid: probleme}. Ne modifie rien."""
    bad = {}; vroot = base / "versions"
    for v in (sorted(vroot.iterdir()) if vroot.is_dir() else []):
        if v.name.endswith(".tmp") or not v.is_dir(): continue
        if not (v / ".ready").exists(): bad[v.name] = "installation incomplete (.ready absent)"; continue
        try: man = json.loads((v / "version.json").read_text(encoding="utf-8"))
        except (OSError, ValueError): bad[v.name] = "version.json illisible"; continue
        if man.get("version") != v.name: bad[v.name] = "version.json ne correspond pas au dossier"; continue
        b = base / "cache" / f"bundle_{v.name}.tar.gz"
        if b.exists() and man.get("bundle_sha256") and sha256_file(b) != man["bundle_sha256"]: bad[v.name] = "bundle en cache different du SHA-256 du manifeste"
    return bad


def d_cache(ctx):
    bad = _cache_state(ctx.base); n = len([p for p in (ctx.base / "versions").iterdir() if p.is_dir()]) if (ctx.base / "versions").is_dir() else 0
    d = {"versions": n, "corrupt": bad}
    if bad: return "fail", d, "version(s) en cache corrompue(s) : reparation bornee possible (purge puis re-telechargement verifie) si aucune tache n'est en cours"
    return "ok", d, ""


FUNCS = {"disk": d_disk, "python": d_python, "engine": d_engine, "network": d_network, "resources": d_resources, "cache": d_cache}


def run_one(diag_id, ctx, correlation_id):
    """Un diagnostic, avec delai maximal : le resultat est TOUJOURS structure (ok | warn | fail | timeout | error), jamais d'exception vers l'appelant."""
    t0 = time.time(); out = {}
    def go():
        try: out["r"] = FUNCS[diag_id](ctx)
        except Exception as e: out["r"] = ("error", {"error": type(e).__name__}, "")
    th = threading.Thread(target=go, daemon=True); th.start(); th.join(TIMEOUTS[diag_id])
    st, d, rec = out.get("r", ("timeout", {"error": f"delai de {TIMEOUTS[diag_id]} s depasse"}, "diagnostic trop lent : machine saturee ou bloquee"))
    return {"diag": diag_id, "status": st, "detail": _clean(d, ctx), "recommendation": redact(rec, ctx), "elapsed_s": round(time.time() - t0, 2), "timeout_s": TIMEOUTS[diag_id], "correlation_id": correlation_id}


def repair_purge_cache_version(ctx, version):
    """Seule reparation : supprime versions/<version> + son bundle en cache, SI et seulement si l'etat corrompu est reconstate maintenant et qu'aucune tache ne tourne.
    Le prochain prepare_version re-telecharge le bundle et reverifie signature et SHA-256 : on ne reecrit jamais un artefact a la main."""
    if not isinstance(version, str) or not VID_RX.fullmatch(version): return {"done": False, "reason": "identifiant de version invalide"}
    if ctx.busy(): return {"done": False, "reason": "une tache est en cours : reparation refusee (jamais pendant un calcul)"}
    bad = _cache_state(ctx.base)
    if version not in bad: return {"done": False, "reason": "cette version n'est pas corrompue : rien a faire"}
    shutil.rmtree(ctx.base / "versions" / version, ignore_errors=True); (ctx.base / "cache" / f"bundle_{version}.tar.gz").unlink(missing_ok=True)
    gone = not (ctx.base / "versions" / version).exists()
    return {"done": gone, "was": bad[version], "next": "re-telechargement verifie (signature + SHA-256) a la prochaine tache de cette version"}


def run_request(req, ctx):
    """req = {correlation_id, ids, repair?, repair_args?}. Retourne {correlation_id, results, repair?}. Les ids hors liste fermee sont rejetes (statut `refused`)."""
    cid = str(req.get("correlation_id") or "")[:64]; ids = req.get("ids") or []; results = []
    for i in (ids if isinstance(ids, list) else [])[:len(IDS)]:
        results.append(run_one(i, ctx, cid) if i in FUNCS else {"diag": str(i)[:30], "status": "refused", "detail": {}, "recommendation": "diagnostic hors liste fermee", "elapsed_s": 0, "correlation_id": cid})
    out = {"correlation_id": cid, "results": results}
    rep = req.get("repair")
    if rep:
        a = req.get("repair_args") or {}
        out["repair"] = {"action": str(rep)[:40], **(repair_purge_cache_version(ctx, a.get("version")) if rep == "purge_cache_version" else {"done": False, "reason": "action hors liste fermee"})}
        if out["repair"].get("done"): out["after"] = run_one("cache", ctx, cid)      # re-test immediat : l'etat du cache apres reparation
    return out
