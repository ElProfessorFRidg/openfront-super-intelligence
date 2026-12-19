"""Peripherique de calcul impose par le worker distribue (variable OFSI_DEVICE=cpu|gpu, posee par distributed/worker/worker.py d'apres le
device_mode de la tache ou le masquage historique ; nom partage : distributed/common/device_mode.ENV, verifie par distributed/tests/test_device_mode.py).

Hors worker (variable absente) : RIEN ne change, chaque script garde son defaut historique (CUDA si disponible).
Sous le worker : `agent_device()` donne le peripherique a passer EXPLICITEMENT aux agents, et `enforce()` arrete la tache tout de suite si l'environnement
contredit la demande (OFSI_DEVICE=cpu mais un GPU CUDA reste visible malgre le masquage ; OFSI_DEVICE=gpu sans CUDA) : jamais de calcul silencieux
sur le mauvais peripherique. Le controle utilise torch.cuda.is_available(), qui interroge le pilote sans creer de contexte CUDA
(torch.cuda.is_initialized() reste faux ; verifie par distributed/tests/test_device_mode.py)."""
import os, sys

ENV = "OFSI_DEVICE"
EXIT_CODE = 13                         # code de sortie d'un refus (peripherique incoherent)


class DeviceMismatch(RuntimeError):
    pass


def requested():
    """'cpu' | 'cuda' | None (aucune demande : comportement historique). Une valeur inconnue est une erreur de configuration."""
    v = os.environ.get(ENV, "").strip().lower()
    if not v: return None
    if v == "cpu": return "cpu"
    if v in ("gpu", "cuda"): return "cuda"
    raise DeviceMismatch(f"{ENV}={v!r} inconnu (cpu ou gpu)")


def agent_device():
    """Peripherique a passer aux agents (make_agent(..., device=...)) ; None hors worker = defaut historique de l'agent."""
    return requested()


def default_device(torch):
    """Defaut des agents neuronaux : la demande du worker si elle existe, sinon le choix historique (CUDA si disponible)."""
    return requested() or ("cuda" if torch.cuda.is_available() else "cpu")


def check(torch=None):
    """Leve DeviceMismatch si l'environnement contredit OFSI_DEVICE ; retourne le peripherique demande (None si aucune demande)."""
    r = requested()
    if r is None: return None
    if torch is None: import torch
    avail = bool(torch.cuda.is_available())
    if r == "cpu" and avail:
        raise DeviceMismatch(f"{ENV}=cpu mais un GPU CUDA reste visible (CUDA_VISIBLE_DEVICES={os.environ.get('CUDA_VISIBLE_DEVICES')!r}) : "
                             "calcul refuse pour ne pas tourner en silence sur le GPU (bf16). Agent worker >= 3.3 requis (masquage par CUDA_VISIBLE_DEVICES=-1).")
    if r == "cuda" and not avail:
        raise DeviceMismatch(f"{ENV}=gpu mais aucun GPU CUDA n'est disponible pour PyTorch {getattr(torch, '__version__', '?')} : calcul refuse (pas de repli silencieux sur CPU).")
    return r


def enforce(torch=None):
    """check() pour un point d'entree : message clair sur stderr et sortie immediate (code EXIT_CODE) en cas d'incoherence."""
    try: return check(torch)
    except DeviceMismatch as e:
        print(f"[ofsi] ERREUR peripherique : {e}", file=sys.stderr, flush=True); sys.exit(EXIT_CODE)


def enforce_subprocess():
    """enforce() execute dans un processus Python COURT (meme interpreteur, meme environnement) : le processus parent n'importe pas torch
    (eval_big : le parent ne fait que distribuer les parties a ses processus fils). Sans demande : aucun processus lance."""
    try:
        if requested() is None: return None
    except DeviceMismatch as e:
        print(f"[ofsi] ERREUR peripherique : {e}", file=sys.stderr, flush=True); sys.exit(EXIT_CODE)
    import subprocess, pathlib
    root = str(pathlib.Path(__file__).resolve().parents[2])
    rc = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); from ofsi.rl2 import devsel; print(devsel.enforce())", root]).returncode
    if rc != 0:
        print(f"[ofsi] ERREUR peripherique : controle {ENV} en echec (code {rc}) ; evaluation non lancee", file=sys.stderr, flush=True); sys.exit(rc if rc == EXIT_CODE else EXIT_CODE)
    return requested()


def describe(agent):
    """Peripherique effectif d'un agent pour la tracabilite : {"device", "dtype", "generateur"}.
    Agents neuronaux (attributs `dev` et `bf16`) : device = celui du reseau ; dtype bf16 si autocast actif, sinon fp32 ; generateur = RNG torch global
    (ou prive, IsolatedRNG) du peripherique ou sont tires les echantillons. Agents a regles : CPU, sans reseau, generateur Python (random.Random)."""
    seen, stack, found = set(), [agent], []
    while stack:
        a = stack.pop(0)
        if a is None or id(a) in seen or len(seen) > 16: continue
        seen.add(id(a))
        if hasattr(a, "dev") and hasattr(a, "bf16"): found.append(a); continue
        for k in ("a", "b", "base", "agent", "inner"):
            x = getattr(a, k, None)
            if x is not None and hasattr(x, "act"): stack.append(x)
    if not found:                                              # agents a regles (TeacherAgent, RandomAgent) ; autre agent sans reseau de la ligue : nomme tel quel
        rules = type(agent).__name__ in ("TeacherAgent", "RandomAgent")
        return {"device": "cpu", "dtype": None, "generateur": "python:random" if rules else f"agent:{type(agent).__name__}"}
    out = []
    for a in found:
        dev = str(a.dev); kind = "cuda" if dev.startswith("cuda") else "cpu"
        out.append({"device": dev, "dtype": "bf16" if getattr(a, "bf16", False) else "fp32",
                    "generateur": f"torch:{kind}:{'prive' if getattr(a, 'isolate', None) is not None else 'global'}"})
    if len(out) == 1 or all(o == out[0] for o in out): return out[0]
    return {"device": ",".join(o["device"] for o in out), "dtype": ",".join(o["dtype"] for o in out), "generateur": ",".join(o["generateur"] for o in out), "agents": out}
