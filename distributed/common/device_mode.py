"""Mode de calcul PAR TACHE (`device_mode`), partage par le coordinateur (validation, eligibilite, admission) et le worker (masquage du GPU, verification
au demarrage). Fonctions pures : aucune E/S, testables sans coordinateur.

    cpu           CPU uniquement ; le GPU est rendu INVISIBLE au processus de la tache (CUDA_VISIBLE_DEVICES=-1, verifie au demarrage).
    gpu           GPU uniquement ; jamais placee sur une machine sans GPU CUDA utilisable ; refusee tant que le(s) GPU sont occupes.
    cpu_puis_gpu  CPU de preference ; GPU seulement si aucun CPU n'est libre (coeurs ou RAM insuffisants pour l'admission).
    gpu_puis_cpu  GPU de preference ; CPU en repli si aucun GPU n'est libre, ou machine sans GPU.
    les_deux      tache HYBRIDE (ex. PPO : reseau sur la carte, simulation des parties sur les coeurs) : sur le GPU s'il y en a un de libre ET sur
                  ses coeurs demandes, sinon CPU seul ; les coeurs restants accueillent EN MEME TEMPS des taches CPU (evaluations).

Admission multi-emplacements a POOLS SEPARES pour les taches a device_mode : pool GPU = une tache par GPU (ou partage si toutes declarent vram_gb) ;
pool CPU = coeurs + RAM. Une tache placee sur le GPU consomme le pool GPU et sa RAM, PAS de coeurs - sauf `les_deux`, qui consomme aussi ses coeurs.

Absent (None / "") = comportement historique, derive de `req.gpu` (true/"prefer") et de `params.device` : AUCUN chemin de code historique n'est modifie.
Pour `eval` et `paired_eval`, le mode recommande est `cpu` (appariement en fp32 : fp32 CPU et bf16 GPU divergent sur ~0,5 % des decisions)."""

MODES = ("cpu", "gpu", "cpu_puis_gpu", "gpu_puis_cpu", "les_deux")
RECOMMENDED = {"eval": "cpu", "paired_eval": "cpu"}
MIN_AGENT = (3, 3)         # worker qui applique device_mode (masquage non vide + verification au demarrage) ; plus ancien = jamais attribue.
                           # 3.3 et non 3.2 : l'agent 3.2 de plan/worker-manager-v2 (ea67dc9, arret pendant les attentes reseau) ne connait PAS device_mode
ENV = "OFSI_DEVICE"        # variable posee par le worker pour le processus de la tache : "cpu" (GPU masque) | "gpu" (device_mode=gpu) | absente (historique,
                           # le script garde son defaut). Lue par ofsi/rl2/devsel.py (eval_big, league.NeuralAgent). SEUL nom utilise.
CPU_MASK = "-1"            # valeur NON VIDE : sous Windows une variable vide equivaut a une variable absente (le GPU restait visible)
LABELS = {"cpu": "CPU uniquement", "gpu": "GPU uniquement", "cpu_puis_gpu": "CPU, puis GPU si aucun CPU libre",
          "gpu_puis_cpu": "GPU, puis CPU si aucun GPU libre", "les_deux": "GPU + cœurs en même temps (hybride), CPU seul si aucun GPU libre"}


def check(mode):
    """-> mode normalise (None si absent). ValueError si valeur inconnue."""
    if mode is None or mode == "": return None
    if not isinstance(mode, str) or mode not in MODES:
        raise ValueError(f"device_mode inconnu : {mode!r} (valeurs : {', '.join(MODES)})")
    return mode


EVAL_SCRIPTS = frozenset({"ofsi/rl2/eval_big.py", "ofsi/rl2/eval_planner.py", "ofsi/rl2/compare_eval.py", "ofsi/rl2/duel.py",
                          "ofsi/rl2/league.py", "ofsi/rl2/val_common.py"})


def default_for(t):
    """device_mode PAR DEFAUT a la soumission (comme 32f5d53) : `cpu` pour une tache `script` qui lance un script d'EVALUATION (EVAL_SCRIPTS) sans
    device_mode, sans params.device (ou params.device=cpu) et sans demande de GPU (req.gpu / req.vram_gb) ; sinon None (placement historique inchange).
    Sans cela, une eval script restait en « auto » : sur le GPU (bf16) sous Windows. Echappatoire : params.device="auto" garde l'ancien comportement."""
    if t.get("device_mode") or t.get("kind") != "script": return None
    p, req = t.get("params") or {}, t.get("req") or {}
    if not isinstance(p, dict) or p.get("script") not in EVAL_SCRIPTS or p.get("device") not in (None, "", "cpu"): return None
    if req.get("gpu") or float(req.get("vram_gb", 0) or 0) > 0: return None
    return "cpu"


def check_task(t):
    """Validation a la soumission : valeur connue ET coherente avec `req.gpu` / `params.device` (une contradiction est refusee, jamais resolue en silence)."""
    mode = check(t.get("device_mode"))
    if mode is None: return None
    req, p = t.get("req") or {}, t.get("params") or {}
    dev = p.get("device")
    if dev not in (None, "", "auto", "cpu", "cuda"): raise ValueError(f"params.device inconnu : {dev!r}")
    if dev == "cuda" and mode != "gpu": raise ValueError(f"device_mode={mode} incompatible avec params.device=cuda (utilisez device_mode=gpu)")
    if dev == "cpu" and mode != "cpu": raise ValueError(f"device_mode={mode} incompatible avec params.device=cpu (utilisez device_mode=cpu)")
    if req.get("gpu") is True and mode != "gpu": raise ValueError(f"device_mode={mode} incompatible avec req.gpu=true (utilisez device_mode=gpu)")
    if mode == "cpu" and req.get("gpu") == "prefer": raise ValueError("device_mode=cpu incompatible avec req.gpu=prefer")
    if mode == "cpu" and float(req.get("vram_gb", 0) or 0) > 0: raise ValueError("device_mode=cpu incompatible avec req.vram_gb")
    return mode


def legacy_mode(kind, req, params):
    """Mode EQUIVALENT d'une tache historique (sans device_mode), pour l'AFFICHAGE seulement : le placement historique n'est pas recalcule avec."""
    req, params = req or {}, params or {}
    if req.get("gpu") is True or params.get("device") == "cuda": return "gpu"
    if req.get("gpu") == "prefer" or (kind == "ppo_train" and params.get("device", "auto") != "cpu"): return "gpu_puis_cpu"
    return "cpu"


def eligible(mode, has_cuda):
    """(ok, raison) : la machine peut-elle, par son materiel, executer ce mode ?"""
    if mode == "gpu" and not has_cuda: return False, "device_mode=gpu : GPU CUDA utilisable requis (absent, desactive par use_gpu=false ou PyTorch sans CUDA)"
    return True, ""


def choose(mode, has_cuda, gpu_free, cpu_free):
    """-> 'cpu' | 'gpu' | None (aucune ressource libre compatible). `gpu_free` / `cpu_free` : la ressource peut-elle admettre la tache MAINTENANT."""
    g = bool(has_cuda and gpu_free)
    if mode == "cpu": return "cpu" if cpu_free else None
    if mode == "gpu": return "gpu" if g else None
    if mode == "cpu_puis_gpu": return "cpu" if cpu_free else ("gpu" if g else None)
    if mode in ("gpu_puis_cpu", "les_deux"): return "gpu" if g else ("cpu" if cpu_free else None)
    return None


def gpu_counts_cores(mode):
    """Une tache placee sur le GPU consomme-t-elle aussi le budget de coeurs ? Oui seulement pour `les_deux` (hybride GPU + coeurs)."""
    return mode == "les_deux"


def device_label(probe):
    """Resultat de la sonde du worker -> chaine courte : 'cpu' ou 'cuda:<nom du GPU>'."""
    if probe and probe.get("cuda"): return "cuda:" + str(probe.get("name") or "?")[:60]
    return "cpu"
