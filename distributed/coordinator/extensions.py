"""Extensions du coordinateur, decouvertes automatiquement : chaque module `distributed/coordinator/ext_<nom>.py` peut definir

    ROUTES = [("GET"|"POST", r"/api/v1/<regex>", fn), ...]   # fn(app, req) -> (code_http, objet_json) ; req = {"qs", "body", "role", "match"}
    PAGE = {"key": "campagnes", "label": "Campagnes", "icon": "flask", "module": "pages/campaigns.js", "short": "g c"}   # page web (facultatif)
    def tick(app): ...                                         # appele par le balayage periodique (toutes les ~30 s), facultatif
    def on_complete(app, task_id, body): ...                   # apres chaque fin de tache, facultatif

Les routes POST exigent le role admin (verifie par le serveur avant l'appel) ; GET est accessible au role lecture. Une extension qui leve ValueError renvoie 400.
Hooks cote WORKER (strict minimum, appeles par server._worker) : `WORKER_ROUTES = [("POST", r"/api/v1/worker/<regex>", fn)]` avec fn(app, req) ou req
ajoute `worker` (id de la machine authentifiee) ; `def worker_hello(app, worker_id, body)` recoit le hello (champs optionnels) ; `def worker_response(app, worker_id, resp)` complete les reponses claim/heartbeat (ex. commande `diagnose`) ;
`def decorate_workers(app, ws)` complete les lignes machines de /status.
Ainsi plusieurs fonctions peuvent etre developpees en parallele sans modifier server.py."""
import importlib, pathlib, re, traceback

_MODS = None


def modules():
    global _MODS
    if _MODS is None:
        _MODS = []
        for p in sorted(pathlib.Path(__file__).parent.glob("ext_*.py")):
            try: _MODS.append(importlib.import_module(f"{__package__}.{p.stem}"))
            except Exception: traceback.print_exc()
    return _MODS


def dispatch(app, method, path, qs, body, role):
    for m in modules():
        for meth, rx, fn in getattr(m, "ROUTES", []):
            if meth != method: continue
            mm = re.fullmatch(rx, path)
            if mm: return fn(app, {"qs": qs, "body": body, "role": role, "match": mm})
    return None


def pages():
    return [m.PAGE for m in modules() if isinstance(getattr(m, "PAGE", None), dict)]


def tick(app):
    for m in modules():
        if hasattr(m, "tick"):
            try: m.tick(app)
            except Exception: traceback.print_exc()


def on_complete(app, task_id, body):
    for m in modules():
        if hasattr(m, "on_complete"):
            try: m.on_complete(app, task_id, body)
            except Exception: traceback.print_exc()


def worker_dispatch(app, method, path, body, worker_id):
    for m in modules():
        for meth, rx, fn in getattr(m, "WORKER_ROUTES", []):
            if meth != method: continue
            mm = re.fullmatch(rx, path)
            if mm: return fn(app, {"qs": {}, "body": body, "role": "worker", "match": mm, "worker": worker_id})
    return None


def worker_hello(app, worker_id, body):
    """Appele a chaque hello d'un worker (hook facultatif) ; ne peut pas faire echouer le hello."""
    for m in modules():
        if hasattr(m, "worker_hello"):
            try: m.worker_hello(app, worker_id, body)
            except Exception: traceback.print_exc()


def decorate_workers(app, ws):
    """Hook facultatif `decorate_workers(app, ws)` : complete les lignes machines de /status (ex. statut systeme rapporte, installation du runtime)."""
    for m in modules():
        if hasattr(m, "decorate_workers"):
            try: m.decorate_workers(app, ws)
            except Exception: traceback.print_exc()


def worker_response(app, worker_id, resp):
    for m in modules():
        if hasattr(m, "worker_response"):
            try: m.worker_response(app, worker_id, resp)
            except Exception: traceback.print_exc()
