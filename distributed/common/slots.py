"""Multi-slots (categorie 04, OPT-IN strict) : nombre de taches independantes qu'une machine peut executer en meme temps.
Defaut = 1 emplacement = comportement historique (une seule tache par machine). Fonction pure, partagee par le coordinateur (admission) et le worker
(nombre de boucles d'execution), pour que les deux cotes appliquent EXACTEMENT les memes plafonds :
- demande explicite `slots` dans limits.json (absente ou <= 1 -> 1) ;
- profil : eco -> 1 ; extreme (avec extreme_optin) -> pas de plafond de profil ; tout autre profil (ou aucun) -> 2 au plus ;
- CPU : jamais plus d'emplacements que de coeurs autorises ; RAM : au moins RAM_PER_SLOT_GB par emplacement ; plafond absolu MAX_SLOTS.
Le GPU ne limite pas le nombre d'emplacements mais l'admission : une seule tache GPU par GPU (voir planner._admit)."""

MAX_SLOTS = 16
RAM_PER_SLOT_GB = 2.0
MIN_AGENT = (1, 6)          # un worker plus ancien ne sait executer qu'une tache a la fois : le coordinateur l'ignore pour lui


def requested(lim):
    try: return max(1, int((lim or {}).get("slots") or 1))
    except (TypeError, ValueError): return 1


def slot_cap(lim, cores, ram_gb, profile=None):
    """-> nombre d'emplacements autorises. `profile` : profil EFFECTIF cote worker ; cote coordinateur, profil demande (extreme seulement avec opt-in)."""
    lim = lim or {}; n = requested(lim)
    if n <= 1: return 1
    prof = profile if profile is not None else lim.get("profile")
    if profile is None and prof == "extreme" and not lim.get("extreme_optin"): prof = "high"
    cap = 1 if prof == "eco" else n if prof == "extreme" else 2
    n = min(n, cap, MAX_SLOTS, max(1, int(cores or 1)))
    if ram_gb: n = min(n, max(1, int(float(ram_gb) // RAM_PER_SLOT_GB)))
    return max(1, n)


def worker_slots(hw, lim, agent):
    """Emplacements d'une machine vus du coordinateur (agent trop ancien -> 1) ; meme plafonnement coeurs/RAM que `planner._capacity`. Sert au planner, au pilote
    et aux campagnes : une seule definition de la capacite."""
    hw = hw or {}; lim = lim or {}
    if requested(lim) <= 1 or not agent_ok(agent): return 1
    return slot_cap(lim, min(hw.get("cores", 1), lim.get("max_cores") or 10**6), min(hw.get("ram_gb", 1), lim.get("max_ram_gb") or 10**6))


def free_slots(n_slots, active):
    """Capacite restante d'une machine a `n_slots` emplacements dont `active` sont pris (jamais negative)."""
    return max(0, int(n_slots) - int(active))


def agent_ok(agent):
    have = tuple(int(x) if x.isdigit() else 0 for x in ((agent or "1.0").split(".") + ["0", "0"])[:2])
    return have >= MIN_AGENT
