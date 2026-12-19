"""Presets and validation for the operator console. Uses only existing worker commands."""
import math
import re
import json
from ..common import device_mode as DM

PPO = [
    {"key": "updates", "label": "Mises à jour PPO", "min": 1, "max": 100000, "default": 100},
    {"key": "envs", "label": "Moteurs en parallèle", "min": 1, "max": 64, "default": 4},
    {"key": "T", "label": "Décisions par moteur et par mise à jour", "min": 8, "max": 1024, "default": 64},
    {"key": "lr", "label": "Taux d’apprentissage", "min": 0.000001, "max": 0.01, "step": 0.000001, "default": 0.0001},
    {"key": "ent", "label": "Coefficient d’entropie", "min": 0, "max": 0.1, "step": 0.001, "default": 0.005},
    {"key": "stage0", "label": "Étape initiale du curriculum", "min": 0, "max": 4, "default": 0},
    {"key": "seed", "label": "Graine d’entraînement", "min": 0, "max": 4294967295, "default": 0},
    {"key": "ckpt_every", "label": "Checkpoint toutes les N mises à jour", "min": 1, "max": 100, "default": 5},
]
EVAL = [
    {"key": "maps", "label": "Groupes de cartes", "options": {"heldout": "Validation (4)", "train": "Entraînement (8)", "train+heldout": "Tous les groupes (12)"}, "default": "heldout"},
    {"key": "difficulties", "label": "Difficultés", "options": {"Easy": "Facile", "Medium": "Moyen", "Hard": "Difficile", "Impossible": "Impossible", "Medium,Hard": "Moyen et difficile", "Easy,Medium,Hard,Impossible": "Toutes"}, "default": "Medium"},
    {"key": "per", "label": "Parties par carte et difficulté", "min": 1, "max": 250, "default": 8},
    {"key": "bots", "label": "Nombre de bots par partie (liste séparée par des virgules)", "type": "bots", "default": "12"},
    {"key": "envs", "label": "Moteurs en parallèle", "min": 1, "max": 64, "default": 4},
    {"key": "seed0", "label": "Graine de départ du lot", "min": 0, "max": 99990000, "default": 2000000},
    {"key": "max_steps", "label": "Limite de décisions par partie", "min": 50, "max": 10000, "default": 6000},
    {"key": "trace", "label": "Parties dont les décisions sont enregistrées (0 = aucune)", "min": 0, "max": 20, "default": 0},
]
PRESETS = {
    "ppo": {"kind": "ppo_train", "title": "Entraîner un agent PPO", "description": "Initialisation aléatoire sur le curriculum de parties officielles. Produit un checkpoint et des métriques d’entraînement.", "devices": ["prefer", "cpu", "cuda"], "fields": PPO},
    "ppo_init": {"kind": "ppo_train", "title": "Affiner un checkpoint PPO", "description": "Initialise le réseau depuis un checkpoint. L’ancrage KL aide à préserver la politique de départ.", "devices": ["prefer", "cpu", "cuda"], "fields": PPO + [
        {"key": "init", "label": "Checkpoint source", "type": "model"},
        {"key": "value_warmup", "label": "Mises à jour de la valeur seule", "min": 0, "max": 1000, "default": 8},
        {"key": "kl_ref", "label": "Ancrage KL", "min": 0, "max": 10, "step": 0.001, "default": 1},
    ]},
    "eval": {"kind": "eval", "title": "Évaluer un agent", "description": "Mesure les victoires, la progression et l’intervalle de confiance sur les parties configurées. CPU, politique échantillonnée pour les checkpoints.", "devices": ["cpu"], "fields": [
        {"key": "agent", "label": "Agent", "type": "model", "default": "teacher", "baselines": True},
    ] + EVAL},
    "paired": {"kind": "paired_eval", "title": "Comparer deux agents", "description": "Joue les deux agents sur les mêmes cartes, graines et configurations, sur le même PC en CPU. Compare les victoires appariées.", "devices": ["cpu"], "fields": [
        {"key": "agent_a", "label": "Agent A", "type": "model", "default": "teacher", "baselines": True},
        {"key": "agent_b", "label": "Agent B", "type": "model", "default": "random", "baselines": True},
    ] + EVAL},
    "selftest": {"kind": "selftest", "title": "Vérifier le moteur d’un PC", "description": "Lance l’auto-test du bundle signé sur le moteur OpenFront. Produit un diagnostic technique.", "devices": ["cpu"], "fields": []},
    "synthetic": {"kind": "synthetic", "title": "Tester la connexion d’un worker", "description": "Exécute une courte tâche synthétique pour vérifier les baux, les métriques et la remontée du résultat.", "devices": ["cpu"], "fields": [
        {"key": "steps", "label": "Nombre d’étapes de diagnostic", "min": 1, "max": 300, "default": 12},
    ]},
}
REQUIREMENTS = [
    {"key": "cores", "label": "Cœurs CPU minimum", "min": 1, "max": 256, "default": 1},
    {"key": "ram_gb", "label": "RAM minimum (Go)", "min": 0, "max": 2048, "step": 0.5, "default": 0},
    {"key": "disk_gb", "label": "Disque libre minimum (Go)", "min": 0, "max": 2048, "step": 0.5, "default": 0},
    {"key": "vram_gb", "label": "VRAM minimum (Go)", "min": 0, "max": 256, "step": 0.5, "default": 0},
]


def number(value, field):
    if (type(value) not in (int, float) or not field["min"] <= value <= field["max"]
            or (not field.get("step") and int(value) != value)):
        raise ValueError(f"{field['label']} : valeur attendue entre {field['min']} et {field['max']}.")
    return float(value) if field.get("step") else int(value)


def placement(value):
    if value is None:
        return {"workers": [], "best": False}
    if not isinstance(value, dict) or set(value) - {"workers", "best"}:
        raise ValueError("Placement invalide.")
    workers = value.get("workers", [])
    best = value.get("best", False)
    if (not isinstance(workers, list) or len(workers) > 64 or type(best) is not bool or
            any(not isinstance(w, str) or not re.fullmatch(r"[\w.-]{1,96}", w) for w in workers)):
        raise ValueError("Sélection de PC invalide.")
    return {"workers": list(dict.fromkeys(workers)), "best": best}


def model(value, field, store):
    if isinstance(value, str):
        if field.get("baselines") and value in ("teacher", "random"):
            return value
        if re.fullmatch(r"[a-f0-9]{64}", value):
            art = store.q1("SELECT kind FROM artifacts WHERE sha=?", (value,))
            if art and art["kind"] == "checkpoint":
                return {"sha": value}
    if isinstance(value, dict) and set(value) == {"from_task"} and isinstance(value["from_task"], str):
        task = store.q1("SELECT kind,status,checkpoint_sha FROM tasks WHERE id=?", (value["from_task"],))
        if (task and task["kind"] == "ppo_train" and task["status"] not in ("cancelled", "failed")
                and (task["status"] != "succeeded" or task["checkpoint_sha"])):
            return value
    raise ValueError(f"{field['label']} : sélectionnez un checkpoint disponible ou un entraînement qui doit en produire un.")


def task_from_form(body, store):
    if not isinstance(body, dict):
        raise ValueError("Formulaire invalide.")
    preset = body.get("preset")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError("Choisissez un scénario.")
    scenario = PRESETS[preset]
    fields = body.get("params", {})
    if not isinstance(fields, dict) or set(fields) - {f["key"] for f in scenario["fields"]}:
        raise ValueError("Paramètres du scénario invalides.")
    params = {}
    for field in scenario["fields"]:
        key = field["key"]
        value = fields.get(key, field.get("default"))
        if "options" in field:
            if not isinstance(value, str) or value not in field["options"]:
                raise ValueError(f"{field['label']} : option inconnue.")
        elif field.get("type") == "model":
            value = model(value, field, store)
        elif field.get("type") == "bots":
            if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,3}(?: *, *[0-9]{1,3}){0,7}", value):
                raise ValueError("Bots : indiquez 1 à 8 valeurs séparées par des virgules.")
            counts = [int(n) for n in value.split(",")]
            if min(counts) < 1 or max(counts) > 400:
                raise ValueError("Chaque nombre de bots doit être compris entre 1 et 400.")
            value = ",".join(map(str, counts))
        else:
            value = number(value, field)
        params[key] = value

    device = body.get("device", scenario["devices"][0])
    if device not in scenario["devices"]:
        raise ValueError("Le mode de calcul est indisponible pour ce scénario.")
    raw_req = body.get("req", {})
    if not isinstance(raw_req, dict) or set(raw_req) - {f["key"] for f in REQUIREMENTS}:
        raise ValueError("Exigences matérielles invalides.")
    req = {f["key"]: number(raw_req.get(f["key"], f["default"]), f) for f in REQUIREMENTS}
    device_mode = DM.check(body.get("device_mode"))                  # facultatif : absent = « Calcul » historique (req.gpu / params.device)
    if device_mode:
        device = "cuda" if device_mode == "gpu" else "cpu" if device_mode == "cpu" else "prefer"
    if req["vram_gb"] and device != "cuda":
        raise ValueError("Pour imposer une VRAM minimale, choisissez « GPU CUDA obligatoire ».")
    req["gpu"] = {"cpu": False, "cuda": True, "prefer": "prefer"}[device]
    if device_mode: req.pop("gpu")                                    # le mode de calcul decide seul du placement
    kind = scenario["kind"]
    init_from = None
    unit = "seconds"
    cost = 60
    compat_need = ""
    if kind == "ppo_train":
        if params.get("value_warmup", 0) >= params["updates"]:
            raise ValueError("Les mises à jour de la valeur seule doivent être inférieures au total des mises à jour.")
        init = params.pop("init", None)
        if init:
            init_from = {"task": init["from_task"]} if "from_task" in init else init
            compat_need = "checkpoint"
        params["real"] = True
        if device != "prefer" and not device_mode:
            params["device"] = device
        req["ram_gb"] = max(req["ram_gb"], math.ceil(2 + 0.45 * params["envs"]))
        unit, cost = "decisions", params["updates"] * params["envs"] * params["T"]
    elif kind in ("eval", "paired_eval"):
        if kind == "paired_eval" and params["agent_a"] == params["agent_b"]:
            raise ValueError("Choisissez deux agents distincts.")
        params["sample"] = True
        compat_need = "checkpoint"
        req["ram_gb"] = max(req["ram_gb"], math.ceil(2 + 0.45 * params["envs"]))
        unit = "games"
        cost = params["per"] * len(params["difficulties"].split(",")) * {"train": 8, "heldout": 4, "train+heldout": 12}[params["maps"]]
        if kind == "paired_eval":
            cost *= 2
    elif kind == "synthetic":
        cost = max(1, params["steps"] * 0.2)

    name = body.get("name") or scenario["title"]
    goal = body.get("goal", "")
    if not isinstance(name, str) or len(name.strip()) not in range(1, 121):
        raise ValueError("Le nom doit contenir de 1 à 120 caractères.")
    if not isinstance(goal, str) or len(goal) > 2000:
        raise ValueError("L’objectif ne peut pas dépasser 2 000 caractères.")
    priority = number(body.get("priority", 0), {"label": "Priorité", "min": -20, "max": 50})
    eid = body.get("experiment")
    if eid and (not isinstance(eid, str) or not store.q1("SELECT id FROM experiments WHERE id=?", (eid,))):
        raise ValueError("Expérience introuvable.")
    held = body.get("held", False)
    if type(held) is not bool:
        raise ValueError("État de départ invalide.")
    obs = body.get("obs", "v3" if preset == "ppo" else "v2")
    if obs not in ("v2", "v3"):
        raise ValueError("Profil d’observation inconnu.")
    env = {"OFSI_OBS": obs} if kind in ("ppo_train", "eval", "paired_eval") else {}
    for key, field, ok in (("OFSI_FRACS", "fracs", ("v1", "fine")), ("OFSI_SPAWNFEAT", "spawnfeat", ("legacy", "share"))):     # facultatifs (checkpoints it2b/it3 : fine + share)
        if body.get(field) not in (None, ""):
            if body[field] not in ok or not env: raise ValueError(f"{field} : {' ou '.join(ok)} (tâches PPO / évaluation seulement).")
            env[key] = body[field]
    for ref in [init_from, *(params.get(k) for k in ("agent", "agent_a", "agent_b"))]:
        if not isinstance(ref, dict):
            continue
        src = ref.get("task") or ref.get("from_task")
        if src:
            row = store.q1("SELECT env FROM tasks WHERE id=?", (src,))
        else:
            row = store.q1("SELECT env FROM tasks WHERE checkpoint_sha=? AND kind='ppo_train' ORDER BY finished DESC LIMIT 1", (ref["sha"],))
        if row:
            profile = json.loads(row["env"] or "{}")
            # A task may omit its profile to inherit the worker's default (v2).
            known = profile.get("OFSI_OBS", "v2")
            if known != obs:
                raise ValueError(f"Le modèle source utilise le profil {known}. Sélectionnez ce profil pour le charger.")
            for key in ("OFSI_FRACS", "OFSI_SPAWNFEAT"):         # grille de fractions / apparition du modele source : heritees si non precisees
                if key in profile and key not in env: env[key] = profile[key]
                elif key in profile and env[key] != profile[key]: raise ValueError(f"Le modèle source utilise {key}={profile[key]} : la tâche indique {env[key]}.")
    task = {"kind": kind, "name": name.strip(), "description": goal.strip() or scenario["description"],
            "params": params, "req": req, "priority": priority, "unit": unit, "est_cost": cost,
            "init_from": init_from, "compat_need": compat_need, "env": env,
            "held": held, "placement": placement(body.get("placement"))}
    if device_mode: task["device_mode"] = device_mode
    return {"experiment": {"id": eid, "title": name.strip(), "hypothesis": goal.strip()}, "tasks": [task]}
