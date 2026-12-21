"""Contraintes de placement : remplacent l'epinglage dur (`placement.workers` strict, cause des 37 h d'inactivite du MSI pendant D2bis, 20-21/12).

Une tache porte une politique de placement (colonne `tasks.placement`, JSON). Cles acceptees d'un client :

  workers          epinglage NOMINATIF (explicite). Il EXPIRE : si toutes les machines visees sont hors ligne depuis `pin_timeout_s` (defaut 30 min, reglable
                   dans la config du pilote), le pilote leve l'epinglage (decision tracee, annulable) et la tache est redistribuee sur toute machine qui respecte
                   ENCORE les autres contraintes. Sans machine possible : alerte `placement_unsatisfiable`, jamais de contrainte cassee.
  pin_timeout_s    delai propre a cette tache (60 s a 7 j).
  steal_after_s    facultatif : une tache epinglee, prete depuis ce delai alors qu'une machine compatible est libre, voit son epinglage leve (vol de travail).
  best             existant : seulement le meilleur PC libre (inchange).
  group            paquet APPARIE : tous les membres (meme experience, meme `group`) tournent sur la MEME machine (same_machine) et la MEME version (same_version).
                   Le premier membre attribue lie le paquet ; jamais separe pour remplir une machine.
  classes          classes de machine autorisees (une suffit) : gpu, cpu, windows, linux, mac, ou une etiquette posee par l'administrateur sur la machine.
  allow            liste blanche de machines (consentement) : aucune autre n'est jamais utilisee ; pas d'expiration (decision du proprietaire).
  avoid            machines a eviter.
  sticky           une tache deja commencee sur une machine n'est jamais rejouee ailleurs (le protocole l'interdit) : elle attend cette machine, alerte au-dela de T.

Cle reservee au coordinateur (refusee d'un client) : `pin_released` {t, from, why}, ecrite par le pilote quand un epinglage expire.
Sortie normalisee : {"workers": [...], "best": bool} TOUJOURS (forme historique) + les cles ci-dessus seulement si elles sont posees : une tache ancienne
garde exactement la meme empreinte et le meme comportement. Fonctions pures (aucun acces base) sauf les aides explicitement prefixees `kv_`."""
import re, time

PIN_TIMEOUT_S = 1800            # defaut : 30 min hors ligne avant de lever un epinglage
PIN_TIMEOUT_MIN, PIN_TIMEOUT_MAX = 60, 7 * 86400
OFFLINE_S = 90                  # meme seuil que planner.OFFLINE_S (machine hors ligne apres 90 s de silence)
KNOWN_CLASSES = ("gpu", "cpu", "windows", "linux", "mac")
CLIENT_KEYS = {"workers", "best", "pin_timeout_s", "steal_after_s", "group", "same_machine", "same_version", "classes", "avoid", "allow", "sticky"}
EXTRA_KEYS = ("pin_timeout_s", "steal_after_s", "group", "same_machine", "same_version", "classes", "avoid", "allow", "sticky", "pin_released")
_ID = re.compile(r"[\w.-]{1,96}")
_TAG = re.compile(r"[a-z][a-z0-9_-]{0,31}")


def _ids(v, label, limit=64):
    if not isinstance(v, list) or len(v) > limit or any(not isinstance(w, str) or not _ID.fullmatch(w) for w in v):
        raise ValueError(f"{label} : liste d'identifiants de PC invalide.")
    return list(dict.fromkeys(v))


def _secs(v, label, lo, hi):
    if type(v) not in (int, float) or isinstance(v, bool) or not lo <= v <= hi: raise ValueError(f"{label} : entier entre {lo} et {hi} secondes attendu.")
    return int(v)


def normalize(value, *, internal=False):
    """Valide et normalise une politique de placement. `internal=True` : le coordinateur peut ecrire `pin_released`."""
    if value is None: return {"workers": [], "best": False}
    allowed = CLIENT_KEYS | ({"pin_released"} if internal else set())
    if not isinstance(value, dict) or set(value) - allowed: raise ValueError("Placement invalide.")
    workers = _ids(value.get("workers", []), "Sélection de PC"); best = value.get("best", False)
    if type(best) is not bool: raise ValueError("Sélection de PC invalide.")
    out = {"workers": workers, "best": best}
    if "pin_timeout_s" in value: out["pin_timeout_s"] = _secs(value["pin_timeout_s"], "pin_timeout_s", PIN_TIMEOUT_MIN, PIN_TIMEOUT_MAX)
    if "steal_after_s" in value: out["steal_after_s"] = _secs(value["steal_after_s"], "steal_after_s", 60, PIN_TIMEOUT_MAX)
    if "group" in value:
        g = value["group"]
        if not isinstance(g, str) or not _ID.fullmatch(g): raise ValueError("group : identifiant de paquet invalide.")
        out["group"] = g
        for k in ("same_machine", "same_version"):
            if k in value:
                if type(value[k]) is not bool: raise ValueError(f"{k} : booléen attendu.")
                if value[k] is not True: out[k] = value[k]                                  # vrai = defaut, jamais stocke
    elif "same_machine" in value or "same_version" in value: raise ValueError("same_machine / same_version exigent un `group`.")
    if "classes" in value:
        c = value["classes"]
        if not isinstance(c, list) or not 1 <= len(c) <= 8 or any(not isinstance(x, str) or not _TAG.fullmatch(x) for x in c): raise ValueError("classes : 1 à 8 noms de classe attendus.")
        out["classes"] = list(dict.fromkeys(c))
    for k in ("avoid", "allow"):
        if k in value:
            out[k] = _ids(value[k], k)
            if not out[k]: del out[k]
    if "sticky" in value:
        if type(value["sticky"]) is not bool: raise ValueError("sticky : booléen attendu.")
        if value["sticky"]: out["sticky"] = True
    if internal and isinstance(value.get("pin_released"), dict): out["pin_released"] = {k: value["pin_released"].get(k) for k in ("t", "from", "why")}
    if set(out.get("avoid", [])) & set(workers): raise ValueError("Un PC ne peut pas être à la fois épinglé et à éviter.")
    if out.get("allow") and workers and not set(workers) <= set(out["allow"]): raise ValueError("Les PC épinglés doivent faire partie des PC autorisés (allow).")
    return out


def has_extras(policy): return any(k in (policy or {}) for k in EXTRA_KEYS)


def fingerprint_part(policy):
    """Partie de la politique qui change l'IDENTITE d'une tache (empreinte anti-doublon) : vide pour une politique historique."""
    p = policy or {}
    return {k: p[k] for k in ("group", "same_machine", "same_version", "classes", "avoid", "allow", "sticky") if k in p}


def machine_classes(cap, tags=()):
    """Classes d'une machine : materiel DETECTE (gpu/cpu, systeme) + etiquettes posees par l'administrateur."""
    os_ = (cap.get("os") or "").lower()
    c = set(tags or ())
    c.add("gpu" if cap.get("cuda") else "cpu")
    c.add("windows" if os_.startswith("win") else "linux" if os_.startswith("linux") else "mac" if os_.startswith(("mac", "darwin")) else "other")
    return c


def pins(policy):
    """Epinglage encore ACTIF (ni leve par le pilote, ni vide) : liste d'identifiants, sinon []."""
    p = policy or {}
    return [] if p.get("pin_released") else list(p.get("workers") or [])


def eligible(policy, worker_id, cap, tags=()):
    """Contraintes sans etat de la politique pour UNE machine. -> (ok, raison). Le lien de paquet (group/sticky) est verifie a part par le planificateur."""
    p = policy or {}
    pw = pins(p)
    if pw and worker_id not in pw: return False, "Tâche réservée à d’autres PC"
    if p.get("allow") and worker_id not in p["allow"]: return False, "machine non autorisée pour cette tâche (liste allow)"
    if worker_id in (p.get("avoid") or []): return False, "machine à éviter pour cette tâche (avoid)"
    if p.get("classes") and not (set(p["classes"]) & machine_classes(cap, tags)): return False, f"classe de machine requise : {', '.join(p['classes'])}"
    return True, ""


def worker_lost(w, now, offline_s=OFFLINE_S):
    """Machine PERDUE : revoquee, ou hors ligne (drapeau ou silence > offline_s). Une machine en pause ou en quarantaine n'est PAS perdue (elle revient seule)."""
    return bool(w.get("revoked")) or not w.get("online") or (w.get("last_seen") or 0) < now - offline_s


def pin_state(policy, workers, now, default_timeout=PIN_TIMEOUT_S):
    """Etat de l'epinglage d'une tache. `workers` = {id: ligne}. -> {"pinned", "alive", "lost_s", "timeout_s", "expired"}.
    lost_s = depuis combien de temps TOUTES les machines visees sont perdues (la plus recemment vue compte) ; None si l'une est vivante ou s'il n'y a pas d'epinglage."""
    pw = pins(policy)
    timeout = (policy or {}).get("pin_timeout_s") or default_timeout
    if not pw: return {"pinned": False, "alive": False, "lost_s": None, "timeout_s": timeout, "expired": False}
    rows = [workers.get(w) for w in pw]
    if any(r is not None and not worker_lost(r, now) for r in rows):
        return {"pinned": True, "alive": True, "lost_s": None, "timeout_s": timeout, "expired": False}
    seen = max([(r.get("last_seen") or 0) for r in rows if r is not None] or [0])
    lost = max(0.0, now - seen) if seen else float("inf")                                    # machine jamais vue : perdue depuis toujours
    return {"pinned": True, "alive": False, "lost_s": lost, "timeout_s": timeout, "expired": lost >= timeout}


def group_key(experiment_id, group): return f"grp.{experiment_id}.{group}"
def sticky_key(task_id): return f"bind.{task_id}"


def release(policy, now, from_workers, why):
    """Politique avec epinglage leve (copie) : les AUTRES contraintes restent intactes."""
    out = dict(policy or {}); out["pin_released"] = {"t": now or time.time(), "from": list(from_workers), "why": why[:200]}
    return out


def unrelease(policy):
    out = dict(policy or {}); out.pop("pin_released", None); return out


def describe(policy):
    """Resume lisible d'une politique (console, journal) : « paquet d2b_p01 · classe gpu · évite w_x »."""
    p = policy or {}; parts = []
    if p.get("workers"): parts.append(("épinglé (levé)" if p.get("pin_released") else "épinglé") + " " + ", ".join(p["workers"]))
    if p.get("group"): parts.append(f"paquet {p['group']}" + ("" if p.get("same_machine", True) and p.get("same_version", True) else " (partiel)"))
    if p.get("classes"): parts.append("classe " + "/".join(p["classes"]))
    if p.get("allow"): parts.append("autorisé " + ", ".join(p["allow"]))
    if p.get("avoid"): parts.append("évite " + ", ".join(p["avoid"]))
    if p.get("sticky"): parts.append("reste sur sa machine")
    return " · ".join(parts) or "libre"
