"""Autonomie de l'ordonnancement : observations et actions du pilote sur le PLACEMENT (constraints.py). Aucune IA dans la boucle.

Le principe : le claim (planner.claim) attribue deja la meilleure tache prete des qu'une machine compatible a un emplacement libre ; ce module traite ce qui
empechait une machine de travailler ou une tache d'avancer :
  release_pin        un epinglage nominatif dont TOUTES les machines visees sont hors ligne depuis >= `pin_timeout_s` (30 min par defaut) est leve ; les AUTRES contraintes
                     (paquet, classe, allow, avoid, version) restent. Une decision par ensemble de machines perdues, annulable (undo).
  steal_pin          opt-in (`steal_after_s`) : tache epinglee prete depuis ce delai alors qu'une machine compatible est libre -> epinglage leve.
  release_group      un paquet apparie dont la machine liee est perdue depuis >= T, et dont AUCUN membre n'a commence, est delie (il sera relie a la prochaine machine).
  group_stranded     (alerte) la machine liee est perdue et un membre a deja commence : on ne separe jamais un paquet, on ne rejoue jamais une moitie ailleurs ; decision humaine.
  placement_unsatisfiable (alerte) une tache prete depuis >= 10 min n'a AUCUNE machine en ligne qui respecte ses contraintes (ou l'epinglage a expire sans alternative).
  pinned_elsewhere   (alerte) une machine compatible est libre alors que des taches prêtes sont epinglees sur d'autres machines EN LIGNE (epinglage explicite : jamais leve sans `steal_after_s`).
  idle_compatible    (alerte) une machine a un emplacement libre, des taches compatibles sont pretes depuis >= 2 min et elle ne les prend pas : cause locale (ex. RAM libre insuffisante).
Toute decision est enregistree par pilot.py (table `decisions`), soumise au mode, a la pause globale et au budget horaire."""
import time
from .store import L, dur_fr
from . import constraints as C

READY_STATUSES = ("ready", "waiting", "held", "suspended", "blocked")
IDLE_COMPAT_S = 120                  # une tache compatible prete depuis 2 min avec un emplacement libre : anormal
MAX_TASKS_SCAN = 400


def _workers(s): return {w["id"]: w for w in s.q("SELECT id,name,online,last_seen,revoked,paused,quarantine_until,hw,limits,agent,live,command FROM workers")}


def _name(ws, wid): return (ws.get(wid) or {}).get("name") or wid


def _pending(s):
    return s.q("SELECT * FROM tasks WHERE status IN ('ready','waiting','held','suspended','blocked') ORDER BY created LIMIT ?", (MAX_TASKS_SCAN,))


def observe(app, snap, cfg, now):
    """Propositions de placement : liste de {kind, subject, reason, detail, action}. Pure (lit la base, ne modifie rien)."""
    s, planner = app.store, app.planner; out = []; ws = _workers(s); timeout = cfg.get("pin_timeout_s", C.PIN_TIMEOUT_S)
    rows = _pending(s); by_lost = {}; unsat = []; memo = {}

    def elig(t, ignore_pin=False):
        """Machines compatibles d'une tache (memoise pour ce passage : un pas du pilote = au plus 2 calculs par tache)."""
        k = (t["id"], ignore_pin)
        if k not in memo: memo[k] = planner.eligible_machines(t, now, ignore_pin=ignore_pin)
        return memo[k]
    for t in rows:
        pol = L(t["placement"], {}) or {}
        st = C.pin_state(pol, ws, now, timeout)
        if st["expired"] and t["status"] in ("ready", "waiting", "held", "suspended"):
            ok, why = elig(t, True)
            key = tuple(sorted(C.pins(pol)))
            if ok: by_lost.setdefault(key, []).append((t, st, ok))
            else: unsat.append((t, f"épinglage expiré (machine perdue depuis {dur_fr(st['lost_s']) if st['lost_s'] != float('inf') else 'toujours'}) mais aucune autre machine ne respecte les contraintes : "
                                   + "; ".join(f"{_name(ws, k)} : {v}" for k, v in list(why.items())[:4])))
    for key, items in by_lost.items():
        names = ", ".join(_name(ws, k) for k in key); lost = min(i[1]["lost_s"] for i in items)
        tasks = [i[0]["id"] for i in items]
        out.append({"kind": "release_pin", "subject": "pin:" + ",".join(key), "reason": f"{len(tasks)} {'tâche épinglée' if len(tasks) == 1 else 'tâches épinglées'} sur {names}, hors ligne depuis "
                    f"{dur_fr(lost)} (limite {dur_fr(items[0][1]['timeout_s'])}) : épinglage levé, redistribution sur une machine qui respecte encore les autres contraintes",
                    "detail": {"tasks": tasks[:100], "n": len(tasks), "from": list(key), "lost_s": round(lost), "timeout_s": items[0][1]["timeout_s"]},
                    "action": {"type": "release_pin", "tasks": tasks, "from": list(key), "why": f"{names} hors ligne depuis {dur_fr(lost)}"}})
    # vol de travail (opt-in) et alertes sur les taches pretes
    free_ids = {w["id"] for w in snap["workers"] if w["state"] in ("free", "partial")}; free_name = {w["id"]: w["name"] for w in snap["workers"]}
    stolen = {}
    for t in rows:
        if t["status"] != "ready" or (t["not_before"] or 0) > now: continue
        age = now - (t["updated"] or now); pol = L(t["placement"], {}) or {}; pinned = C.pins(pol)
        if age < min(600, pol.get("steal_after_s") or 600): continue                  # file normale : rien a verifier (evite de calculer l'eligibilite de toute la file a chaque pas)
        ok, why = elig(t)
        pinned_free = [x for x in ok if x in free_ids]
        if pinned and not pinned_free:
            ok2, _ = elig(t, True)
            idle_other = [x for x in ok2 if x in free_ids and x not in ok]
        else: ok2, idle_other = [], []
        if pinned and pol.get("steal_after_s") and age >= pol["steal_after_s"] and idle_other:
            stolen.setdefault(tuple(sorted(pinned)), []).append((t, age, free_name[idle_other[0]])); continue
        if age < 600: continue
        if pinned and idle_other and ok:                      # machines epinglees EN LIGNE mais occupees, une machine compatible est libre
            out.append({"kind": "pinned_elsewhere", "subject": t["id"], "reason": f"{t['name']} : prête depuis {dur_fr(age)}, épinglée sur {', '.join(_name(ws, x) for x in pinned)} (en ligne, occupée) "
                        f"alors que {free_name[idle_other[0]]} est libre : épinglage explicite respecté (ajouter `steal_after_s` ou lever l'épinglage pour redistribuer)",
                        "detail": {"pinned": pinned, "free": [free_name[x] for x in idle_other][:5], "since_s": round(age)}, "action": None})
        if not ok and (not pinned or not ok2):
            unsat.append((t, "aucune machine en ligne ne respecte les contraintes : " + "; ".join(f"{_name(ws, k)} : {v}" for k, v in list(why.items())[:4])))
    for key, items in stolen.items():
        tasks = [i[0]["id"] for i in items]
        out.append({"kind": "steal_pin", "subject": "steal:" + ",".join(key), "reason": f"{len(tasks)} {'tâche prête' if len(tasks) == 1 else 'tâches prêtes'} depuis plus longtemps que `steal_after_s` sur "
                    f"{', '.join(_name(ws, k) for k in key)} alors que {items[0][2]} est libre : épinglage levé", "detail": {"tasks": tasks[:100], "n": len(tasks), "from": list(key)},
                    "action": {"type": "steal_pin", "tasks": tasks, "from": list(key), "why": "vol de travail : machine épinglée occupée, machine compatible libre"}})
    seen = set()
    if not any(w["state"] not in ("offline", "stale") for w in snap["workers"]): unsat = []        # AUCUNE machine en ligne : panne de la flotte (ou du coordinateur), pas un probleme de contraintes
    for t, why in unsat:
        if t["id"] in seen: continue
        seen.add(t["id"])
        out.append({"kind": "placement_unsatisfiable", "subject": t["id"], "reason": f"{t['name']} : {why}", "detail": {"experiment": t["experiment_id"], "constraints": C.describe(L(t["placement"], {}))}, "action": None})
    out += _groups(app, ws, cfg, now, rows)
    out += _idle_compatible(app, snap, ws, rows, now, elig)
    return out


def _groups(app, ws, cfg, now, rows):
    """Paquets apparies dont la machine liee est perdue depuis >= T : delies s'ils sont intacts, sinon alerte (jamais separes)."""
    s, timeout = app.store, cfg.get("pin_timeout_s", C.PIN_TIMEOUT_S); out = []
    for kv in s.q("SELECT k, v FROM kv WHERE k LIKE 'grp.%'"):
        b = L(kv["v"], {}) or {}; wid = b.get("worker"); exp = b.get("experiment")
        if not wid or exp is None: continue
        w = ws.get(wid)
        if w is not None and not C.worker_lost(w, now): continue
        lost = now - ((w or {}).get("last_seen") or 0) if w else float("inf")
        if lost < timeout: continue
        group = kv["k"][len(f"grp.{exp}."):]
        members = s.q("SELECT id,status,started FROM tasks WHERE experiment_id=? AND placement LIKE ?", (exp, f'%"group": "{group}"%'))
        open_ = [m for m in members if m["status"] in ("ready", "waiting", "held", "suspended", "blocked", "leased", "running", "suspending")]
        if not open_: continue
        began = [m for m in members if m["started"] is not None or m["status"] == "succeeded"]
        name = _name(ws, wid); how = dur_fr(lost) if lost != float("inf") else "toujours"
        if began:
            out.append({"kind": "group_stranded", "subject": f"{exp}:{group}", "reason": f"paquet {group} : la machine liée {name} est hors ligne depuis {how} et {len(began)} {'membre a' if len(began) == 1 else 'membres ont'} déjà "
                        f"commencé ({len(open_)} à finir) : le paquet n'est pas séparé et la moitié faite n'est pas rejouée ailleurs ; décision humaine (reprendre la machine, ou resoumettre le paquet entier)",
                        "detail": {"experiment": exp, "group": group, "worker": wid, "lost_s": None if lost == float("inf") else round(lost), "open": len(open_), "began": len(began)}, "action": None})
        else:
            out.append({"kind": "release_group", "subject": f"{exp}:{group}", "reason": f"paquet {group} : machine liée {name} hors ligne depuis {how}, aucun membre commencé : lien levé, le paquet sera relié à la prochaine machine compatible",
                        "detail": {"experiment": exp, "group": group, "worker": wid, "open": len(open_)}, "action": {"type": "release_group", "experiment": exp, "group": group, "why": f"{name} hors ligne depuis {how}"}})
    return out


def _idle_compatible(app, snap, ws, rows, now, elig):
    """Machine en ligne avec un emplacement libre, tache compatible prete depuis >= 2 min : elle devrait deja l'avoir prise. Cause probable calculee (RAM libre locale, etc.)."""
    out = []; planner = app.planner
    ready = [t for t in rows if t["status"] == "ready" and (t["not_before"] or 0) <= now and now - (t["updated"] or now) >= IDLE_COMPAT_S]
    if not ready: return out
    for w in snap["workers"]:
        if w["state"] not in ("free", "partial") or w["free_slots"] <= 0: continue
        raw = ws.get(w["id"]) or {}; live = L(raw.get("live"), {}) or {}; lim = L(raw.get("limits"), {}) or {}
        comp = []
        for t in ready[:60]:
            if w["id"] in elig(t)[0]: comp.append(t)
        if not comp: continue
        avail = live.get("ram_avail_gb"); mf = float(lim.get("min_free_ram_gb", 1.0) or 1.0); need = max(float((L(t["req"], {}) or {}).get("ram_gb", 0) or 0) for t in comp)
        cause = "cause inconnue côté coordinateur (le worker ne prend pas la tâche)"; benign = False
        if isinstance(avail, (int, float)) and need and avail - mf < need:
            cause = f"RAM libre {avail:g} Go (réserve {mf:g} Go) < {need:g} Go demandés : garde mémoire locale du PC (normale, la tâche attend)"; benign = True
        out.append({"kind": "idle_compatible", "subject": w["id"], "reason": f"{w['name']} a {w['free_slots']} {'emplacement libre' if w['free_slots'] == 1 else 'emplacements libres'} et {len(comp)} "
                    f"{'tâche compatible est prête' if len(comp) == 1 else 'tâches compatibles sont prêtes'} depuis plus de {dur_fr(IDLE_COMPAT_S)} : {cause}",
                    "detail": {"free_slots": w["free_slots"], "compatible": len(comp), "cause": cause, "ram_avail_gb": avail, "needs_ram_gb": need or None, "benign": benign}, "action": None})
    return out


def apply(app, act, now=None):
    """Applique une action de placement du pilote. -> (before, after) pour la table `decisions` (annulation)."""
    planner = app.planner; t = act["type"]
    if t in ("release_pin", "steal_pin"):
        before = planner.release_pins(act["tasks"], act["why"], now)
        if not before: raise ValueError("aucune tâche à libérer (déjà démarrées ou déjà libérées)")
        return {"placements": before}, {"released": sorted(before), "from": act["from"]}
    if t == "release_group":
        old = planner.release_group(act["experiment"], act["group"], act["why"])
        if old is None: raise ValueError("paquet déjà délié")
        return {"experiment": act["experiment"], "group": act["group"], "link": old}, {"released": act["group"]}
    raise ValueError(f"action de placement inconnue : {t}")


def undo(app, d, before):
    """Annule une action de placement (appele par pilot.undo)."""
    planner = app.planner
    if d["kind"] in ("release_pin", "steal_pin"):
        done = planner.restore_placements((before or {}).get("placements"))
        if not done: raise ValueError("aucune tâche restaurable (elles ont démarré depuis)")
    elif d["kind"] == "release_group":
        if not planner.restore_group(before["experiment"], before["group"], before["link"]): raise ValueError("paquet déjà relié à une machine : rien à restaurer")
    else: raise ValueError("cette décision n'est pas annulable")
