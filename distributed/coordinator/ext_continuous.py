"""Campagnes CONTINUES : la logique de `ops/keepbusy/keepbusy.py` (cron externe, fichier non versionne, redemarre avec le conteneur de dev) integree au coordinateur.

Une campagne continue = une experience dont le coordinateur soumet LUI-MEME les taches suivantes pour que la file ne soit jamais vide :
  recette        modele de tache versionne dans le depot (`distributed/campaigns/<id>.json`), `{seed}` substitue dans toutes les chaines ;
  graines        seeds.start / seeds.step ; la prochaine graine est deduite des taches DEJA presentes (aucun compteur a perdre, aucune graine reutilisee) ;
  plafond        `cap` (en `unit`, ex. 300 000 decisions) : au plafond la campagne s'ARRETE seule et lève l'evenement `campaign_cap_reached` ; relever `cap` dans le fichier la reprend ;
  garde-fou disque  `max_storage_pct` (defaut 80) : au-dela de ce pourcentage du quota d'artefacts du coordinateur, ou si le disque du serveur approche sa reserve, la campagne s'arrete
                 (evenement `campaign_storage_guard`) au lieu de remplir le VPS partage ; elle reprend seule quand la place revient ;
  priorite       celle de l'experience (basse par defaut) ; les evaluations pre-enregistrees passent devant ;
  workers        `allow` : liste blanche (consentement) -> `placement.allow` des taches ; `classes` / `avoid` aussi possibles ; aucun epinglage.
Controle des arguments identique a keepbusy : chaque argument, sortie et script passe par le filtre du worker (`runners._safe`) AVANT soumission ; un refus = rien n'est soumis.
La soumission est une action du pilote (`campaign_topup`) : elle suit le mode (off / dry / auto), la PAUSE globale et peut etre ANNULEE (les taches pas encore demarrees sont annulees).
Elle n'use pas le budget horaire des autres actions (elle est bornee par `max_per_tick` et par le plafond). Adoption : une campagne dont les taches existent deja (migration
depuis keepbusy) reprend a la graine suivante sans rien resoumettre. Aucune issue de partie n'est lue ni stockee ici : seulement des nombres de taches."""
import copy, json, pathlib, re, shutil, time
from .store import J, L

DIR = pathlib.Path(__file__).resolve().parents[1] / "campaigns"
TERMINAL_BAD = ("failed", "cancelled")
KINDS = ("script", "eval", "paired_eval", "ppo_train", "synthetic")
ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{2,39}")
WORKER_RE = re.compile(r"[\w.-]{1,96}")


def _safe(v):
    try:
        from ..worker.runners import _safe as f
        return f(v)
    except ImportError:                                      # image sans les dependances du worker : meme regle, recopiee
        s = str(v)
        if not re.match(r"^[\w.,:+=@/ -]{0,200}$", s) or ".." in s or s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", s): raise ValueError(f"parametre refuse : {s!r}")
        return s


def _sub(o, seed):
    if isinstance(o, str): return o.replace("{seed}", str(seed))
    if isinstance(o, list): return [_sub(x, seed) for x in o]
    if isinstance(o, dict): return {k: _sub(v, seed) for k, v in o.items()}
    return o


def validate(spec):
    """-> liste d'erreurs ([] = valide). Pure."""
    e = []
    if not isinstance(spec, dict) or spec.get("schema") != "ofsi-campagne-continue/1": return ["schema : « ofsi-campagne-continue/1 » attendu"]
    if not isinstance(spec.get("id"), str) or not ID_RE.fullmatch(spec["id"]): e.append("id invalide")
    ex = spec.get("experiment") or {}
    if not isinstance(ex.get("id"), str) or not re.fullmatch(r"[\w.-]{1,64}", ex.get("id") or ""): e.append("experiment.id invalide")
    r = spec.get("recipe")
    if not isinstance(r, dict) or r.get("kind") not in KINDS: e.append("recipe.kind inconnu")
    elif "{seed}" not in str(r.get("id", "")): e.append("recipe.id doit contenir {seed} (une tache par graine)")
    sd = spec.get("seeds") or {}
    if type(sd.get("start")) is not int or sd["start"] < 0 or type(sd.get("step", 1)) is not int or sd.get("step", 1) < 1: e.append("seeds.start (>= 0) et seeds.step (>= 1) entiers attendus")
    for k, lo, hi, required in (("per_task", 1, 10**9, True), ("cap", 1, 10**12, True), ("min_ready", 1, 50, False), ("max_ready", 1, 100, False), ("max_per_tick", 1, 20, False)):
        if k not in spec:
            if required: e.append(f"{k} obligatoire")
            continue
        if type(spec[k]) is not int or not lo <= spec[k] <= hi: e.append(f"{k} : entier entre {lo} et {hi} attendu")
    if spec.get("min_ready", 2) > spec.get("max_ready", 100): e.append("min_ready > max_ready")
    if "max_storage_pct" in spec and (type(spec["max_storage_pct"]) is not int or not 10 <= spec["max_storage_pct"] <= 95): e.append("max_storage_pct : entier entre 10 et 95 attendu")
    for k in ("allow", "avoid"):
        v = spec.get(k)
        if v is not None and (not isinstance(v, list) or any(not isinstance(x, str) or not WORKER_RE.fullmatch(x) for x in v)): e.append(f"{k} : liste d'identifiants de machine attendue")
    if spec.get("classes") is not None and not isinstance(spec["classes"], list): e.append("classes : liste attendue")
    return e


def load_specs(directory=None):
    """Campagnes versionnees du depot. Un fichier invalide est signale (jamais charge a moitie)."""
    out, bad = {}, {}
    for f in sorted(pathlib.Path(directory or DIR).glob("*.json")):
        try: spec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as ex: bad[f.name] = f"JSON illisible : {ex}"; continue
        err = validate(spec)
        if err: bad[f.name] = "; ".join(err)
        elif spec["id"] in out: bad[f.name] = "identifiant en double"
        else: out[spec["id"]] = spec
    return out, bad


def render(spec, seed):
    """Tache soumise pour cette graine (recette substituee) ; le placement derive des contraintes de la campagne ; arguments controles par le filtre du worker."""
    t = _sub(copy.deepcopy(spec["recipe"]), seed)
    p = t.get("params") or {}
    for x in list(p.get("args") or []) + list(p.get("outputs") or []) + ([p["script"]] if p.get("script") else []): _safe(x)
    pl = {k: spec[k] for k in ("allow", "avoid", "classes") if spec.get(k)}
    if pl: t["placement"] = pl
    t.setdefault("name", t["id"])
    return t


def _id_regex(spec): return re.compile("^" + re.escape(spec["recipe"]["id"]).replace(re.escape("{seed}"), r"(\d+)") + "$")


def _members(s, spec):
    rx = _id_regex(spec)
    rows = s.q("SELECT id,status,finished FROM tasks WHERE experiment_id=?", (spec["experiment"]["id"],))
    return [(int(m.group(1)), r) for r in rows if (m := rx.match(r["id"]))]


def _state(s, cid): return s.kv_get(f"campaign.{cid}", {}) or {}


def enabled(s, spec):
    o = (_state(s, spec["id"])).get("enabled")
    return spec.get("enabled", True) if o is None else bool(o)


def status(app, spec, now=None):
    """Etat chiffre d'une campagne (nombres seulement)."""
    s = app.store; mem = _members(s, spec); per = spec["per_task"]
    live = [r for _, r in mem if r["status"] not in TERMINAL_BAD]
    seeds = [sd for sd, _ in mem]; step = spec["seeds"].get("step", 1)
    nxt = max([spec["seeds"]["start"] - step] + seeds) + step
    committed = len(live) * per; st = _state(s, spec["id"])
    count = lambda *names: sum(1 for r in live if r["status"] in names)
    return {"id": spec["id"], "experiment": spec["experiment"]["id"], "enabled": enabled(s, spec), "unit": spec.get("unit", "tâches"), "per_task": per, "cap": spec["cap"],
            "committed": committed, "done": count("succeeded") * per, "ready": count("ready", "waiting"), "running": count("leased", "running", "suspending"),
            "failed": sum(1 for _, r in mem if r["status"] == "failed"), "next_seed": nxt, "stopped": st.get("stopped"), "version": spec.get("version", 1),
            "room": max(0, (spec["cap"] - committed) // per)}


def storage_guard(app, spec):
    """Raison de ne PAS soumettre (stockage du coordinateur ou disque du VPS partage presque pleins), ou None. Mesure reelle, jamais estimee."""
    s = app.store; pct = spec.get("max_storage_pct", 80)
    try: used, quota = s.used_bytes(), s.quota
    except Exception: used, quota = 0, 0
    if quota and used / quota * 100 >= pct: return f"stockage du coordinateur à {used / quota * 100:.0f} % du quota (limite {pct} %)"
    try: free = shutil.disk_usage(s.dir).free
    except OSError: return None
    if free < s.min_free + 4 * 2**30: return f"disque du serveur : {free / 2**30:.1f} Go libres (réserve {s.min_free / 2**30:.0f} Go + 4 Go de marge)"
    return None


def _free_slots(snap, spec):
    allow = set(spec.get("allow") or []); avoid = set(spec.get("avoid") or [])
    return sum(w["free_slots"] for w in snap["workers"] if w["state"] in ("free", "partial") and (not allow or w["id"] in allow) and w["id"] not in avoid)


def observe(app, snap, cfg, now):
    """Propositions `campaign_topup` (pilot.observe). Leve (une seule fois) l'evenement `campaign_cap_reached` quand le plafond est atteint."""
    s = app.store; out = []; specs, bad = load_specs()
    for name, why in bad.items():
        out.append({"kind": "campaign_invalid", "subject": name, "reason": f"campagne continue {name} ignorée : {why}", "detail": {}, "action": None})
    for spec in specs.values():
        st = status(app, spec, now)
        if not st["enabled"]: continue
        cid = spec["id"]; state = _state(s, cid)
        if st["room"] < 1:
            if state.get("stopped") != "cap":
                s.kv_set(f"campaign.{cid}", {**state, "stopped": "cap", "t_cap": now})
                with s.tx() as db: s.event(db, "campaign_cap_reached", "warning", experiment=spec["experiment"]["id"], attention=True, campaign=cid, cap=spec["cap"], unit=spec.get("unit"),
                                          committed=st["committed"], message=f"campagne {cid} : plafond atteint ({st['committed']}/{spec['cap']} {spec.get('unit', '')}), arrêt automatique — relever `cap` ou changer de recette")
            continue
        if state.get("stopped") == "cap": s.kv_set(f"campaign.{cid}", {k: v for k, v in state.items() if k != "stopped"}); state = _state(s, cid)      # plafond releve : reprise
        why = storage_guard(app, spec)
        if why:
            if state.get("stopped") != "storage":
                s.kv_set(f"campaign.{cid}", {**state, "stopped": "storage", "t_storage": now})
                with s.tx() as db: s.event(db, "campaign_storage_guard", "warning", experiment=spec["experiment"]["id"], attention=True, campaign=cid, why=why, message=f"campagne {cid} suspendue : {why}")
            continue
        if state.get("stopped") == "storage": s.kv_set(f"campaign.{cid}", {k: v for k, v in state.items() if k != "stopped"})              # place revenue : reprise
        want = max(spec.get("min_ready", 2), min(spec.get("max_ready", 8), _free_slots(snap, spec)))
        if st["ready"] >= want: continue
        n = min(want - st["ready"] + 1, spec.get("max_per_tick", 3), st["room"]); step = spec["seeds"].get("step", 1)
        seeds = [st["next_seed"] + i * step for i in range(n)]
        out.append({"kind": "campaign_topup", "subject": f"campaign:{cid}", "reason": f"campagne {cid} : {st['ready']} {'prête' if st['ready'] == 1 else 'prêtes'} pour {want} voulue(s) → +{n} "
                    f"{'tâche' if n == 1 else 'tâches'} (graines {seeds[0]}–{seeds[-1]}), {st['committed']}/{spec['cap']} {spec.get('unit', '')} engagés",
                    "detail": {"campaign": cid, "ready": st["ready"], "want": want, "n": n, "committed": st["committed"], "cap": spec["cap"]},
                    "action": {"type": "campaign_topup", "campaign": cid, "seeds": seeds}})
    return out


def apply(app, act, now=None):
    """Soumet les taches de la campagne (verifie que les graines sont toujours libres et que le plafond tient). -> (before, after)."""
    specs, _ = load_specs(); spec = specs.get(act["campaign"])
    if not spec: raise ValueError("campagne inconnue ou invalide")
    st = status(app, spec)
    if not st["enabled"]: raise ValueError("campagne désactivée")
    if len(act["seeds"]) > st["room"]: raise ValueError("le plafond ne permet plus cette soumission")
    if min(act["seeds"]) < st["next_seed"]: raise ValueError("graines déjà utilisées depuis l'observation")
    tasks = [render(spec, sd) for sd in act["seeds"]]                         # refus du filtre d'arguments : exception, rien n'est soumis
    ex = spec["experiment"]
    res = app.planner.submit({"experiment": {"id": ex["id"], "title": ex.get("title", ex["id"]), "priority": ex.get("priority", 10), "meta": {"campaign": spec["id"]}}, "tasks": tasks})
    if not res["created"]: raise ValueError("aucune tâche créée (doublons : " + ", ".join(res["duplicates"][:3]) + ")")
    return {"campaign": spec["id"], "tasks": res["created"]}, {"created": res["created"], "seeds": act["seeds"]}


def undo(app, d, before):
    """Annule les taches de la soumission qui n'ont PAS demarre (les autres continuent : un calcul commence n'est pas jete)."""
    n = 0
    for tid in (before or {}).get("tasks", []):
        t = app.store.q1("SELECT status FROM tasks WHERE id=?", (tid,))
        if t and t["status"] in ("ready", "waiting", "held"): app.planner.control_task(tid, "cancel", why=f"annulation de la décision #{d['id']}"); n += 1
    if not n: raise ValueError("aucune tâche annulable (elles ont démarré)")


# ---------------------------------------------------------------------------- routes
def route_list(app, req):
    specs, bad = load_specs()
    return 200, {"campaigns": [status(app, sp) for sp in specs.values()], "invalid": bad, "dir": "distributed/campaigns"}


def route_toggle(app, req):
    cid, what = req["match"].group(1), req["match"].group(2); specs, _ = load_specs()
    if cid not in specs: return 404, {"error": "campagne continue inconnue"}
    s = app.store; st = _state(s, cid); st["enabled"] = what == "enable"; s.kv_set(f"campaign.{cid}", st)
    with s.tx() as db: s.event(db, "campaign_toggled", "info", campaign=cid, enabled=st["enabled"])
    return 200, status(app, specs[cid])


def units(app, experiment_id):
    """Nombres d'une campagne continue pour la telemetrie : {unit, done, total, committed} ou None."""
    specs, _ = load_specs()
    for sp in specs.values():
        if sp["experiment"]["id"] == experiment_id:
            st = status(app, sp); return {"unit": sp.get("unit", "tâches"), "done": st["done"], "total": sp["cap"], "committed": st["committed"], "stopped": bool(st["stopped"])}
    return None


ROUTES = [("GET", r"/api/v1/x/continuous", route_list), ("POST", r"/api/v1/x/continuous/([a-z0-9_-]+)/(enable|disable)", route_toggle)]
