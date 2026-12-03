"""Scanners d'invariants OFAL-lite : fonctions PURES (aucune E/S, aucun moteur). Chaque scanner retourne un dict JSON :
{"scanner", "entree", "regle", "seuil", "n_unites", "n_anomalies", "anomalies": [...], "stats": {...}, "limites": [...]}.

Codes : A = ordres autres que SPAWN a la decision d'apparition ; B = type/pointeur emis hors masque ; C = couverture des types ;
D = ordres dont l'acceptation/l'effet n'est pas attribuable ; E = etats absurdes ; F = divergences ledger / observations.
Les seuils sont des PARAMETRES explicites (valeurs par defaut documentees dans docs/OFAL_LITE.md), jamais ajustes apres lecture des resultats.
"""
import collections
import numpy as np

# Liste des types de l'espace d'actions (ofsi/rl2/space.py TYPES, profils v2/v3/v4 sans escorte : 32 types). Recopiee pour que les scanners
# ne dependent pas du profil d'observation du processus ; test_ofal.py verifie l'egalite avec space.TYPES[:32].
TYPES = ["STOP", "ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "BUILD_City", "BUILD_Port", "BUILD_Defense Post", "BUILD_Factory", "BUILD_SAM Launcher", "BUILD_Missile Silo",
         "UPGRADE", "NUKE_Atom Bomb", "NUKE_Hydrogen Bomb", "NUKE_MIRV", "BUILD_Warship", "MOVE_WARSHIPS", "CANCEL_ATTACK", "CANCEL_BOAT", "DELETE_UNIT",
         "ALLY_REQUEST", "ALLY_REJECT", "ALLY_EXTEND", "ALLY_BREAK", "TARGET_PLAYER", "DONATE_GOLD", "DONATE_TROOPS", "EMBARGO_ON", "EMBARGO_OFF",
         "EMBARGO_ALL_ON", "EMBARGO_ALL_OFF", "SPAWN", "EMOJI"]
NT = 32
T = {n: i for i, n in enumerate(TYPES)}
STOP, SPAWN = T["STOP"], T["SPAWN"]
NO_PTR = {T["STOP"], T["ATTACK_NEUTRAL"], T["EMBARGO_ALL_ON"], T["EMBARGO_ALL_OFF"]}      # = space.NO_PTR
M_SUB = 3
# Types dont action_ledger.Ledger._accepted retourne None par construction (aucun effet individuel observable) : ofsi/rl2/action_ledger.py:79-86
LEDGER_NO_ACCEPT = {"ALLY_REQUEST", "ALLY_EXTEND", "ALLY_REJECT", "TARGET_PLAYER", "EMOJI", "EMBARGO_ALL_ON", "EMBARGO_ALL_OFF"}
SPEND_PREFIX = ("BUILD_", "UPGRADE", "NUKE_", "DONATE_GOLD")


def _out(scanner, entree, regle, seuil, n_unites, anomalies, stats=None, limites=None):
    return {"scanner": scanner, "entree": entree, "regle": regle, "seuil": seuil, "n_unites": n_unites, "n_anomalies": len(anomalies),
            "anomalies": anomalies, "stats": stats or {}, "limites": limites or []}


def _gid(p):
    s = p.get("spec") or {}
    return {"id": s.get("_id"), "graine": s.get("_seed"), "carte": s.get("map"), "bots": s.get("bots"), "fin": p.get("end")}


def _last_step_orders(p):
    """Ordres (hors STOP/SPAWN, M_SUB premiers) de la derniere decision d'une partie terminee par la mort : eval_big.py n'appelle ledger.step que si
    l'etat APRES contient encore `self` (eval_big.py:158) ; la derniere ligne de fin_trace (eval_big.py:151) porte les ordres de cette decision."""
    if p.get("end") != "dead": return 0
    ft = p.get("fin_trace") or []
    if not ft: return None
    return len([a for a in ft[-1].get("acts", [])[:M_SUB] if a not in ("STOP", "SPAWN")])


# ------------------------------------------------------------------------------------------------------------------------------------
# A. Ordres autres que SPAWN a la decision d'apparition
# ------------------------------------------------------------------------------------------------------------------------------------
def a_spawn_orders_bench(parties, seuil=0):
    """Benchmarks eval_big SANS trace par decision. Identite comptable (eval_big.py:131-158, env2.py:131-134) :
    exec_n = 1 (SPAWN) + extras_apparition + somme(ledger.selectionnees_ledger) + ordres_derniere_decision_si_mort.
    Donc extras_apparition = exec_n - 1 - somme(ledger) - derniere(mort). Regle : extras > seuil (0) -> anomalie ; extras < 0 -> comptabilite incoherente."""
    an = []; dist = collections.Counter(); inval = collections.Counter(); n = 0; incoh = 0
    for p in parties:
        if "error" in p or "exec_n" not in p or "ledger" not in p: continue
        if p.get("end") == "spawn_failed": continue
        n += 1; led = sum(v.get("selectionnees_ledger", 0) for v in p["ledger"].values()); last = _last_step_orders(p)
        if last is None: an.append({**_gid(p), "code": "A_indetermine", "raison": "mort sans fin_trace"}); continue
        ex = p["exec_n"] - 1 - led - last; dist[ex] += 1; inval[(ex, p.get("invalid_exec"))] += 1
        if ex < 0: incoh += 1; an.append({**_gid(p), "code": "A_comptabilite_incoherente", "extras": ex, "exec_n": p["exec_n"], "ledger": led, "derniere": last})
        elif ex > seuil: an.append({**_gid(p), "code": "A_ordres_apparition", "extras": ex, "invalid_exec": p.get("invalid_exec")})
    return _out("A_apparition_benchmark", "JSON eval_big (parties[].exec_n, ledger, fin_trace)", "extras = exec_n - 1 - sum(ledger.selectionnees_ledger) - ordres_derniere_decision(mort) ; anomalie si extras > seuil",
                seuil, n, an, {"distribution_extras": {str(k): v for k, v in sorted(dist.items())}, "extras_x_invalid_exec": {f"{k[0]}|{k[1]}": v for k, v in sorted(inval.items(), key=str)},
                               "parties_avec_extras": sum(v for k, v in dist.items() if k > seuil), "incoherentes": incoh},
                ["types des ordres parasites NON identifiables sans trace (seul leur nombre l'est)", "suppose le code eval_big/env2 de comptage d'exec_n ; un temoin professeur (extras = 0) doit valider chaque version de code"])


def a_spawn_orders_traj(runs, seuil=0):
    """Trajectoires de diagnostic (reports/diag_revenus runs et sondes : trajectoire[].spawnPhase/acts ; traces150 : decisions[].spawnPhase/actions).
    Regle : a une decision spawnPhase=True, tout ordre autre que SPAWN (et STOP) -> anomalie."""
    an = []; n = 0; n_spawn = 0; seq = collections.Counter()
    for name, r in runs:
        recs = [(x.get("d", x.get("decision")), x.get("acts") if "acts" in x else [a.get("type") for a in x.get("actions", [])]) for x in (r.get("decisions") or r.get("trajectoire") or []) if x.get("spawnPhase")]
        n += 1
        if not recs: continue
        n_spawn += 1
        for d, acts in recs:
            extra = [a for a in (acts or []) if a not in ("SPAWN", "STOP")]; seq[",".join(acts or [])] += 1
            if len(extra) > seuil: an.append({"run": name, "decision": d, "code": "A_ordres_apparition", "ordres": acts, "extras": extra})
    return _out("A_apparition_trajectoire", "trajectoires de diagnostic (acts a la decision spawnPhase)", "ordre != SPAWN/STOP a une decision d'apparition", seuil, n, an,
                {"runs_avec_decision_apparition": n_spawn, "sequences": dict(seq.most_common())}, ["les runs sans decision d'apparition enregistree ne sont pas evalues (comptes dans n_unites, pas dans runs_avec_decision_apparition)"])


# ------------------------------------------------------------------------------------------------------------------------------------
# Shards .npz (collect_v2.py) : decodage des masques compresses par np.packbits
# ------------------------------------------------------------------------------------------------------------------------------------
def unpack_type_mask(tm_packed, nt=NT):
    return np.unpackbits(np.asarray(tm_packed, np.uint8), axis=1)[:, :nt].astype(bool)


def ptr_bit(ptr_packed, t, ptr, nb):
    """Bit ptr_mask[row, t, ptr] sans tout decompresser (np.packbits : ordre big-endian dans l'octet)."""
    idx = np.asarray(t, np.int64) * nb + np.asarray(ptr, np.int64); byte = ptr_packed[np.arange(len(idx)), idx >> 3]
    return ((byte >> (7 - (idx & 7))) & 1).astype(bool)


def shard_rows(z, nt=NT):
    """Vue minimale d'un shard : type_mask [N,NT], labels (types, ptrs), executes (x_types, x_ptrs) si schema >= 2, src, ep, step, ptr_mask compresse, nb."""
    tm = unpack_type_mask(z["type_mask"], nt); pm = np.asarray(z["ptr_mask"], np.uint8); nb = pm.shape[1] * 8 // nt
    out = {"tm": tm, "pm": pm, "nb": nb, "types": np.asarray(z["types"]), "ptrs": np.asarray(z["ptrs"]), "ep": np.asarray(z["ep"]), "step": np.asarray(z["step"])}
    for k in ("x_types", "x_ptrs", "src"):
        if k in z: out[k] = np.asarray(z[k])
    return out


def is_spawn_row(tm):
    """Ligne de phase d'apparition : le masque ne contient QUE SPAWN (space.py:149-150)."""
    only = np.zeros(tm.shape[1], bool); only[SPAWN] = True
    return (tm == only).all(1)


def _check_actions(tm, pm, nb, types, ptrs):
    """Violations par sous-action (B) : type hors masque, doublon de type, pointeur hors masque (types a pointeur), type non-STOP apres STOP."""
    N = len(types); viol = []
    used = np.zeros((N, tm.shape[1]), bool); stopped = np.zeros(N, bool)
    for k in range(types.shape[1]):
        t = types[:, k].astype(np.int64); p = ptrs[:, k].astype(np.int64); act = (t != STOP)
        after_stop = act & stopped
        t_ok = tm[np.arange(N), np.clip(t, 0, tm.shape[1] - 1)] & (t < tm.shape[1])
        dup = act & used[np.arange(N), np.clip(t, 0, tm.shape[1] - 1)]
        needs_ptr = act & ~np.isin(t, list(NO_PTR)) & t_ok
        p_ok = np.ones(N, bool)
        if needs_ptr.any():
            ii = np.flatnonzero(needs_ptr); p_ok[ii] = ptr_bit(pm[ii], t[ii], np.clip(p[ii], 0, nb - 1), nb) & (p[ii] < nb) & (p[ii] >= 0)
        for i in np.flatnonzero(act & (~t_ok | dup | ~p_ok | after_stop)):
            viol.append({"row": int(i), "k": k, "type": TYPES[t[i]] if 0 <= t[i] < NT else int(t[i]), "type_hors_masque": bool(~t_ok[i]), "doublon": bool(dup[i]),
                         "pointeur_hors_masque": bool(~p_ok[i]), "apres_stop": bool(after_stop[i])})
        used[np.arange(N)[act], t[act]] = True; stopped |= ~act
    return viol


def a_b_shard(name, z, seuil=0, max_listes=50):
    """Shard DAgger/demonstrations. A : lignes d'apparition dont les actions EXECUTEES (x_types, src) ou les ETIQUETTES (types) contiennent autre chose
    que SPAWN/STOP. B : sous-actions executees/etiquetees hors masque de types, doublons, pointeur hors masque. Sortie : comptes par source (0 professeur, 1 eleve, 2 bruit)."""
    R = shard_rows(z); tm, pm, nb = R["tm"], R["pm"], R["nb"]; sp = is_spawn_row(tm); src = R["src"][:, 0] if "src" in R else None
    res = {"shard": name, "lignes": int(len(tm)), "lignes_apparition": int(sp.sum()), "episodes": int(len(np.unique(R["ep"]))), "nb": int(nb), "schema_x": "x_types" in R}
    out_a, out_b = [], []
    for kind, tk, pk in (("etiquette", "types", "ptrs"), ("execute", "x_types", "x_ptrs")):
        if tk not in R: continue
        ty = R[tk]; extra = sp[:, None] & (ty != STOP) & (ty != SPAWN)
        rows = np.flatnonzero(extra.any(1))
        by_src = collections.Counter((int(src[i]) if src is not None else -1) for i in rows)
        seqs = collections.Counter(",".join(TYPES[int(t)] for t in ty[i] if int(t) != STOP) for i in rows)
        eps = sorted({int(R["ep"][i]) for i in rows})
        res[f"A_{kind}"] = {"lignes": int(len(rows)), "par_src": {str(k): v for k, v in sorted(by_src.items())}, "sequences": dict(seqs.most_common(10)), "episodes": eps[:max_listes], "n_episodes": len(eps)}
        if len(rows) > seuil: out_a.append({"shard": name, "code": f"A_ordres_apparition_{kind}", "lignes": int(len(rows)), "par_src": res[f"A_{kind}"]["par_src"], "sequences": res[f"A_{kind}"]["sequences"]})
        viol = _check_actions(tm, pm, nb, ty, R[pk])
        cnt = collections.Counter((v["type"], "hors_masque" if v["type_hors_masque"] else ("pointeur" if v["pointeur_hors_masque"] else ("doublon" if v["doublon"] else "apres_stop")),
                                   "apparition" if sp[v["row"]] else "jeu", (int(src[v["row"]]) if src is not None else -1)) for v in viol)
        res[f"B_{kind}"] = {"violations": len(viol), "detail": {"|".join(map(str, k)): c for k, c in cnt.most_common()}}
        if len(viol) > seuil: out_b.append({"shard": name, "code": f"B_hors_masque_{kind}", "violations": len(viol), "detail": res[f"B_{kind}"]["detail"], "exemples": viol[:5]})
    if "x_types" in R and src is not None:                         # F : quand l'action executee vient du professeur (src 0), elle doit egaler l'etiquette
        t0 = (src == 0); div = t0 & (R["x_types"] != R["types"]).any(1)
        res["F_src0_execute_vs_etiquette"] = {"lignes_src0": int(t0.sum()), "divergentes": int(div.sum())}
    return res, out_a, out_b


EMB_BY_ME = 17      # colonne `embargoedByMe` de space.player_feat : 4 (tuiles/troupes) + 4 (relation) + 3 (type) + allied, traitor, immune, border, canAttack, canTrade -> 17


def f_self_embargo_shard(shards, steps=(1, 10), min_listed=20, seuil=0.9):
    """Etat OBSERVE (pas suppose) d'auto-embargo dans des shards : part des joueurs listes (pmask) avec embargoedByMe = 1, moyennee sur les decisions
    steps[0]..steps[1] d'un episode ou >= min_listed joueurs sont listes. Regle : moyenne >= seuil -> episode « sous auto-embargo precoce ».
    shards = [(nom, npz)]. Temoin positif attendu : un episode dont l'action d'apparition executee contient EMBARGO_ALL_ON."""
    early = collections.defaultdict(list); emb_all = collections.defaultdict(list)
    for name, z in shards:
        P = np.asarray(z["players"][:, :, EMB_BY_ME]); pm = np.unpackbits(np.asarray(z["pmask"], np.uint8), axis=1)[:, :P.shape[1]].astype(bool)
        frac = ((P > 0.5) & pm).sum(1) / np.maximum(1, pm.sum(1)); ep = np.asarray(z["ep"]); st = np.asarray(z["step"]); nl = pm.sum(1)
        ok = (st >= steps[0]) & (st <= steps[1]) & (nl >= min_listed)
        for e, f in zip(ep[ok], frac[ok]): early[int(e)].append(float(f))
        if "x_types" in z:
            xt = np.asarray(z["x_types"])
            for i in np.flatnonzero((xt == T["EMBARGO_ALL_ON"]).any(1)): emb_all[int(ep[i])].append({"step": int(st[i]), "src": int(np.asarray(z["src"])[i, 0]) if "src" in z else None, "x_types": [TYPES[int(t)] for t in xt[i]]})
    per = {e: round(float(np.mean(v)), 4) for e, v in early.items()}
    an = [{"episode": e, "code": "F_auto_embargo_precoce", "part_moyenne": m, "embargo_all_executes": emb_all.get(e)} for e, m in sorted(per.items()) if m >= seuil]
    hist = np.histogram(list(per.values()), bins=[0, 0.01, 0.1, 0.5, 0.9, 1.01])[0].tolist() if per else []
    return _out("F_auto_embargo_observe", "shards (players[:, :, embargoedByMe], pmask, ep, step, x_types)", f"moyenne sur les decisions {steps[0]}..{steps[1]} (>= {min_listed} joueurs listes) de la part embargoedByMe >= seuil",
                seuil, len(per), an, {"histogramme_[0,.01,.1,.5,.9,1]": hist, "episodes_avec_embargo_all_execute": {str(k): v for k, v in emb_all.items()}},
                ["embargoedByMe peut aussi venir d'embargos legitimes ; seule la part precoce et quasi totale signe un EMBARGO_ALL_ON"])


def c_coverage_shard(rows_list):
    """Couverture par type sur des shards : lignes ou le type est LEGAL (masque), etiquete (professeur), execute par l'eleve (src 1)."""
    legal = np.zeros(NT, np.int64); lab = np.zeros(NT, np.int64); exe1 = np.zeros(NT, np.int64); n = 0
    for R in rows_list:
        tm = R["tm"]; n += len(tm); legal += tm.sum(0)[:NT]
        for t in R["types"].reshape(-1): lab[int(t)] += 1
        if "x_types" in R and "src" in R:
            s1 = R["src"][:, 0] == 1
            for t in R["x_types"][s1].reshape(-1): exe1[int(t)] += 1
    return {"lignes": int(n), "par_type": {TYPES[i]: {"legal_lignes": int(legal[i]), "etiquettes": int(lab[i]), "executes_eleve": int(exe1[i])} for i in range(NT)},
            "legaux_jamais_etiquetes": [TYPES[i] for i in range(NT) if legal[i] > 0 and lab[i] == 0 and i != STOP],
            "jamais_legaux": [TYPES[i] for i in range(NT) if legal[i] == 0]}


# ------------------------------------------------------------------------------------------------------------------------------------
# B (benchmark) : sans masque enregistre, seules les erreurs de decodage sont visibles
# ------------------------------------------------------------------------------------------------------------------------------------
def b_decode_bench(parties, seuil=0):
    """Indice indirect de type/pointeur illegal dans un benchmark : invalid_exec (decode a leve une exception, env2.py:133) et
    selectionnees_ledger - executees par type (decode leve ou retourne None, action_ledger.py:25-28). Regle : > seuil -> anomalie."""
    an = []; per_type = collections.Counter(); n = 0
    for p in parties:
        if "error" in p or "ledger" not in p: continue
        n += 1; miss = {k: v.get("selectionnees_ledger", 0) - v.get("executees", 0) for k, v in p["ledger"].items() if v.get("selectionnees_ledger", 0) - v.get("executees", 0) > 0}
        per_type.update(miss)
        if (p.get("invalid_exec") or 0) > seuil or miss: an.append({**_gid(p), "code": "B_decodage_invalide", "invalid_exec": p.get("invalid_exec"), "non_executes_par_type": miss})
    return _out("B_decodage_benchmark", "JSON eval_big (invalid_exec, ledger)", "invalid_exec > seuil ou selectionnees_ledger > executees pour un type", seuil, n, an,
                {"non_executes_par_type": dict(per_type), "parties_invalid_exec": sum(1 for p in parties if (p.get("invalid_exec") or 0) > 0)},
                ["le masque n'est pas enregistre dans les benchmarks : un ordre hors masque qui se decode sans erreur est INVISIBLE ici",
                 "invalid_exec inclut la decision d'apparition (hors ledger)"])


def b_mask_trace(runs, seuil=0):
    """Traces de decisions (eval_big --trace-decisions ou traces150 : actions[].type_disponible, statut). Regle : type emis avec type_disponible=False -> anomalie."""
    an = []; n = 0; cnt = collections.Counter()
    for name, r in runs:
        for x in r.get("decisions") or []:
            n += 1
            for j, a in enumerate(x.get("actions") or []):
                if a.get("type_disponible") is False:
                    cnt[(a.get("type"), "apparition" if x.get("spawnPhase") else "jeu", a.get("statut"))] += 1
                    an.append({"run": name, "decision": x.get("decision"), "k": j, "type": a.get("type"), "spawnPhase": x.get("spawnPhase"), "statut": a.get("statut"), "code": "B_hors_masque"})
    return _out("B_masque_trace", "traces de decisions (type_disponible)", "type emis alors que type_disponible = False", seuil, n, an[:200],
                {"total": len(an), "par_type_phase_statut": {"|".join(map(str, k)): v for k, v in cnt.most_common()}})


# ------------------------------------------------------------------------------------------------------------------------------------
# C. Couverture des types par agent (benchmarks)
# ------------------------------------------------------------------------------------------------------------------------------------
def c_coverage_bench(agents):
    """agents = {nom: parties}. Types emis (ledger.selectionnees_ledger > 0, decision d'apparition exclue) + SPAWN si au moins une apparition.
    Sortie : par agent, n types / 32, liste des jamais emis ; types emis par un agent et pas par l'autre."""
    out = {}
    for name, parties in agents.items():
        c = collections.Counter(); n = 0
        for p in parties:
            if "error" in p or "ledger" not in p: continue
            n += 1
            for k, v in p["ledger"].items(): c[k] += v.get("selectionnees_ledger", 0)
        emitted = sorted([k for k, v in c.items() if v > 0], key=lambda k: T.get(k, 99))
        out[name] = {"parties": n, "types_emis_hors_apparition": emitted, "n_hors_apparition": len(emitted), "n_avec_spawn": len(set(emitted) | {"SPAWN"}),
                     "jamais_emis": [t for t in TYPES if t not in emitted and t not in ("STOP", "SPAWN")], "comptes": dict(sorted(c.items(), key=lambda kv: -kv[1]))}
    names = list(out); diff = {}
    for a in names:
        for b in names:
            if a != b: diff[f"{a}_sans_{b}"] = sorted(set(out[a]["types_emis_hors_apparition"]) - set(out[b]["types_emis_hors_apparition"]), key=lambda k: T.get(k, 99))
    jamais_tous = [t for t in TYPES if t not in ("STOP", "SPAWN") and all(t in out[n]["jamais_emis"] for n in names)]
    return {"scanner": "C_couverture_types", "entree": "ledgers eval_big", "regle": "type emis si sum(selectionnees_ledger) > 0 (hors decision d'apparition)", "seuil": 0,
            "agents": out, "differences": diff, "jamais_emis_par_aucun": jamais_tous, "denominateur": NT,
            "limites": ["le ledger exclut la decision d'apparition et la derniere decision avant la mort", "emis != legal != utile (aucun masque enregistre)"]}


# ------------------------------------------------------------------------------------------------------------------------------------
# D. Ordres dont l'acceptation ou l'effet ne peut pas etre attribue
# ------------------------------------------------------------------------------------------------------------------------------------
def d_attribution_bench(parties, seuil_part=0.5):
    """Par type : executees, acceptees, rejetees, non tranchees (= executees - acceptees - rejetees : Ledger._accepted -> None) ;
    ATTACK_* : efficaces > acceptees = efficacite creditee a des ordres non acceptes (action_ledger.py:92 ne consomme aucun credit ; un gain de tuiles
    est attribue a TOUS les ordres d'attaque de la fenetre). Hors ledger : ordres de la decision d'apparition et de la derniere decision avant la mort.
    Regle : part non attribuable >= seuil_part pour un type -> anomalie (type) ; efficaces > acceptees -> anomalie (partie)."""
    agg = collections.defaultdict(collections.Counter); an = []; hors_ledger = collections.Counter(); n = 0; eff_over = 0
    for p in parties:
        if "error" in p or "ledger" not in p: continue
        n += 1
        for k, v in p["ledger"].items():
            for f in ("selectionnees_ledger", "executees", "acceptees", "rejetees_ou_sans_effet", "efficaces", "inefficaces"): agg[k][f] += v.get(f, 0)
        last = _last_step_orders(p)
        if last: hors_ledger["derniere_decision_mort"] += last
        for k in ("ATTACK_PLAYER", "ATTACK_NEUTRAL"):
            v = p["ledger"].get(k) or {}
            if v.get("efficaces", 0) > v.get("acceptees", 0): eff_over += 1
    types = {}
    for k, c in agg.items():
        nt = c["executees"] - c["acceptees"] - c["rejetees_ou_sans_effet"]; part = nt / c["executees"] if c["executees"] else 0.0
        types[k] = {**dict(c), "non_tranchees": nt, "part_non_tranchee": round(part, 4), "structurel": k in LEDGER_NO_ACCEPT}
        if c["executees"] and part >= seuil_part: an.append({"type": k, "code": "D_acceptation_non_attribuable", "executees": c["executees"], "non_tranchees": nt, "part": round(part, 4), "structurel": k in LEDGER_NO_ACCEPT})
        if k.startswith("ATTACK") and c["efficaces"] > c["acceptees"]:
            an.append({"type": k, "code": "D_efficacite_sans_acceptation", "acceptees": c["acceptees"], "efficaces": c["efficaces"], "inefficaces": c["inefficaces"],
                       "preuve": "action_ledger.py:38-40,92 : _effective (attaque) = tuiles(t+12) > tuiles(t), sans condition d'acceptation ni consommation de credit"})
    return _out("D_attribution", "ledgers eval_big", "part (executees - acceptees - rejetees)/executees >= seuil_part ; efficaces > acceptees (ATTACK_*)", {"seuil_part": seuil_part}, n, an,
                {"par_type": dict(sorted(types.items())), "hors_ledger": dict(hors_ledger), "parties_attaque_efficaces_gt_acceptees": eff_over},
                ["« acceptee » reste un PROXY (credit d'etat dans 3 decisions), pas un retour du moteur", "ordres de la decision d'apparition : voir scanner A"])


# ------------------------------------------------------------------------------------------------------------------------------------
# E. Etats absurdes
# ------------------------------------------------------------------------------------------------------------------------------------
def _norm_recs(recs):
    out = []
    for x in recs:
        if x.get("spawnPhase") or x.get("alive") is False: continue
        if "tiles" not in x or "troops" not in x: continue
        out.append({"d": x.get("d", x.get("step")), "tiles": x["tiles"], "troops": x["troops"], "maxTroops": x.get("maxTroops"), "gold": x.get("gold"),
                    "units": x.get("units") or {}, "acts": x.get("acts") or [], "partners": x.get("partners")})
    return out


def _runs_of(flags):
    best = cur = 0; start = bs = None
    for i, f in enumerate(flags):
        if f:
            if cur == 0: start = i
            cur += 1
            if cur > best: best, bs = cur, start
        else: cur = 0
    return best, bs


def e_absurd_states(series, tiles_max=1, ratio_min=0.9, gold_min=500_000, gold_run=10, port_run=10):
    """series = [(nom, [enregistrements par decision])] (fin_trace des benchmarks ou trajectoires de diagnostic).
    E1 : tuiles <= tiles_max ET troupes/maxTroops >= ratio_min (au moins 1 decision).
    E2 : or >= gold_min pendant >= gold_run decisions consecutives sans aucun ordre de depense (BUILD_/UPGRADE/NUKE_/DONATE_GOLD).
    E3 : >= 1 port et 0 navire de commerce pendant >= port_run decisions consecutives (partenaires commerciaux rapportes si connus)."""
    an = []; n = 0; cnt = collections.Counter()
    for name, recs in series:
        R = _norm_recs(recs)
        if not R: continue
        n += 1
        e1 = [r for r in R if r["tiles"] <= tiles_max and r["maxTroops"] and r["troops"] / r["maxTroops"] >= ratio_min]
        if e1:
            cnt["E1"] += 1
            an.append({"serie": name, "code": "E1_une_tuile_reserve_pleine", "decisions": len(e1), "premiere": e1[0]["d"], "ratio_max": round(max(r["troops"] / r["maxTroops"] for r in e1), 4),
                       "troupes_max": max(r["troops"] for r in e1), "ordres_emis": dict(collections.Counter(a for r in e1 for a in r["acts"])), "or_max": max((r["gold"] or 0) for r in e1)})
        L, s = _runs_of([(r["gold"] or 0) >= gold_min and not any(a.startswith(SPEND_PREFIX) for a in r["acts"]) for r in R])
        if L >= gold_run:
            cnt["E2"] += 1; seg = R[s:s + L]
            an.append({"serie": name, "code": "E2_or_non_depense", "decisions_consecutives": L, "debut": seg[0]["d"], "or_min": min(r["gold"] for r in seg), "or_max": max(r["gold"] for r in seg)})
        L, s = _runs_of([(r["units"].get("Port", 0) >= 1 and r["units"].get("Trade Ship", 0) == 0) for r in R])
        if L >= port_run:
            cnt["E3"] += 1; seg = R[s:s + L]; pa = [r["partners"] for r in seg if r["partners"] is not None]
            an.append({"serie": name, "code": "E3_port_sans_commerce", "decisions_consecutives": L, "debut": seg[0]["d"], "ports_max": max(r["units"].get("Port", 0) for r in seg),
                       "partenaires_moy": (round(sum(pa) / len(pa), 2) if pa else None)})
    return _out("E_etats_absurdes", "series d'etats par decision (fin_trace / trajectoires)", "E1 tuiles<=tiles_max et troupes/max>=ratio_min ; E2 or>=gold_min sur gold_run decisions sans depense ; E3 port sans navire de commerce sur port_run decisions",
                {"tiles_max": tiles_max, "ratio_min": ratio_min, "gold_min": gold_min, "gold_run": gold_run, "port_run": port_run}, n, an, {"series_avec": dict(cnt)},
                ["fin_trace = 14 dernieres decisions des parties PERDUES PAR LA MORT seulement : E2/E3 bornes par 14 decisions sur ces series",
                 "E2/E3 sont des candidats a expliquer, pas des erreurs : ex. or garde pour une ville dont le cout double"])


# ------------------------------------------------------------------------------------------------------------------------------------
# F. Divergences ledger / observations
# ------------------------------------------------------------------------------------------------------------------------------------
UNIT_OF = {"BUILD_City": "City", "BUILD_Port": "Port", "BUILD_Defense Post": "Defense Post", "BUILD_Factory": "Factory", "BUILD_SAM Launcher": "SAM Launcher",
           "BUILD_Missile Silo": "Missile Silo", "BUILD_Warship": "Warship", "BOAT": "Transport"}


def f_ledger_vs_obs_bench(parties):
    """F1 coherence interne : acceptees <= executees <= selectionnees ; acceptees + rejetees <= executees.
    F2 fin_trace vs ledger : chaque type vu dans fin_trace (hors derniere decision, exclue du ledger) doit avoir un compte ledger >= son compte dans la trace.
    F3 unites observees (fin_trace) sans aucun ordre accepte qui les produise (ex. Port present, BUILD_Port acceptees = 0) : capture / don / divergence."""
    an = []; n = 0; cnt = collections.Counter()
    for p in parties:
        if "error" in p or "ledger" not in p: continue
        n += 1; L = p["ledger"]
        for k, v in L.items():
            s, e, a, r = v.get("selectionnees_ledger", 0), v.get("executees", 0), v.get("acceptees", 0), v.get("rejetees_ou_sans_effet", 0)
            if not (a <= e <= s) or a + r > e: cnt["F1"] += 1; an.append({**_gid(p), "code": "F1_ledger_incoherent", "type": k, "ledger": v})
        ft = p.get("fin_trace") or []
        if ft:
            body = ft[:-1] if p.get("end") == "dead" else ft
            tc = collections.Counter(a for x in body for a in x.get("acts", [])[:M_SUB] if a not in ("STOP", "SPAWN"))
            for k, c in tc.items():
                if L.get(k, {}).get("selectionnees_ledger", 0) < c: cnt["F2"] += 1; an.append({**_gid(p), "code": "F2_trace_hors_ledger", "type": k, "trace": c, "ledger": L.get(k, {}).get("selectionnees_ledger", 0)})
            umax = collections.Counter()
            for x in ft:
                for u, c in (x.get("units") or {}).items(): umax[u] = max(umax[u], c)
            for order, unit in UNIT_OF.items():
                if umax.get(unit, 0) > 0 and L.get(order, {}).get("acceptees", 0) == 0:
                    cnt["F3"] += 1; an.append({**_gid(p), "code": "F3_unite_sans_ordre_accepte", "unite": unit, "max_observe": umax[unit], "ordre": order,
                                               "ledger": L.get(order, {})})
    return _out("F_ledger_vs_observations", "ledgers + fin_trace eval_big", "F1 incoherence interne ; F2 ordre trace absent du ledger ; F3 unite observee sans ordre accepte correspondant", 0, n, an, {"par_code": dict(cnt)},
                ["F3 : une unite peut venir d'une capture ou d'un ordre accepte AVANT la fenetre ; le ledger peut aussi avoir rate l'acceptation (credit consomme par un autre ordre)"])


def f_ledger_vs_traj(runs):
    """Rejeux de diagnostic avec ledger ET trajectoire par decision (reports/diag_morts) : comptes par type de la trajectoire (decisions hors apparition)
    contre ledger.selectionnees_ledger. Ecart attendu : <= ordres de la derniere decision (exclue du ledger si mort)."""
    an = []; n = 0
    for name, r in runs:
        led = ((r.get("resultat") or {}).get("ledger")) or None; tr = r.get("trajectoire") or []
        if not led or not tr: continue
        n += 1; tc = collections.Counter(a for x in tr if not x.get("spawnPhase") for a in (x.get("acts") or [])[:M_SUB] if a not in ("STOP", "SPAWN"))
        lc = {k: v.get("selectionnees_ledger", 0) for k, v in led.items()}
        diff = {k: tc.get(k, 0) - lc.get(k, 0) for k in set(tc) | set(lc) if tc.get(k, 0) != lc.get(k, 0)}
        if diff: an.append({"run": name, "code": "F_trajectoire_vs_ledger", "trajectoire_moins_ledger": diff, "fin": (r.get("resultat") or {}).get("end"), "pas": len(tr)})
    return _out("F_trajectoire_vs_ledger", "rejeux diag (trajectoire.acts + resultat.ledger)", "compte par type trajectoire != ledger", 0, n, an,
                limites=["la trajectoire peut ne pas contenir la derniere decision ; l'ecart doit alors etre <= 3"])
