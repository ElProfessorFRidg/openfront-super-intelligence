"""Lecture et resume des EVENEMENTS nucleaires / course au meneur (STR-088 §B-§C, E2), produits par l'instrumentation OPT-IN adapter/nukeevents.mts.

Activation (DEFAUT : DESACTIVEE, aucun effet) :
  OFSI_NUKE_EVENTS_DIR=<dossier>  ET  OFSI_DAEMON=<entree daemon_e2.mts>  (voir perf/e2_overlay.sh : copie de l'adaptateur hors de vendor/, utilisable pendant que H6 tourne).
Le demon ecrit <dossier>/ev_<pid>.jsonl ; `read_events(dossier, pid)` le relit. Rien ici n'appelle le moteur : fonctions PURES sur des listes d'evenements (testees par test_e2_events.py).

Evenements (une ligne JSON chacun) : partie, mirv_lancement, mirv_separation, mirv_bilan, bombe_lancement, bombe_issue, interception_hors_suivi, meneur, rang_agent, echantillon, vainqueur.
"""
import json, os, pathlib

ENV_DIR = "OFSI_NUKE_EVENTS_DIR"
AGENT_CLIENT = "agentAA00"


def enabled():
    return bool(os.environ.get(ENV_DIR))


def events_path(d, pid):
    return pathlib.Path(d) / f"ev_{int(pid)}.jsonl"


def read_events(d, pid):
    """Evenements du demon `pid` (liste vide si le fichier n'existe pas). Les lignes illisibles (ecriture interrompue) sont ignorees et comptees dans l'attribut `bad` de la liste retournee."""
    p = events_path(d, pid); out = _Events()
    if not p.exists(): return out
    for l in p.read_text(encoding="utf-8").splitlines():
        try: out.append(json.loads(l))
        except json.JSONDecodeError: out.bad += 1
    return out


class _Events(list):
    bad = 0


def agent_id(ev):
    """Identifiant moteur de l'agent (premier evenement qui le porte)."""
    for e in ev:
        a = e.get("agent")
        if isinstance(a, dict) and a.get("client") == AGENT_CLIENT and a.get("id"): return a["id"]
        for k in ("lanceur", "cible", "meneur", "second", "vainqueur"):
            x = e.get(k)
            if isinstance(x, dict) and x.get("client") == AGENT_CLIENT and x.get("id"): return x["id"]
    return None


def mirv_table(ev, me=None):
    """Une ligne par MIRV : lancement (lanceur, cible, regle probable, part de terre, villes, fuite estimee) + bilan (ogives, interceptees, tuiles retirees a la cible, troupes avant/apres).
    `sur_agent` : la cible est l'agent. Association par IDENTIFIANT d'unite (evenement exact), pas par compteur."""
    me = me or agent_id(ev); L = {e["id"]: e for e in ev if e.get("ev") == "mirv_lancement"}; B = {e["id"]: e for e in ev if e.get("ev") == "mirv_bilan"}
    rows = []
    for i, l in sorted(L.items(), key=lambda kv: kv[1]["tick"]):
        b = B.get(i) or {}; r = l.get("regles") or {}; g = l.get("global") or {}; c = l.get("cible") or {}
        rows.append({"id": i, "tick": l["tick"], "lanceur": (l.get("lanceur") or {}).get("id"), "lanceur_type": (l.get("lanceur") or {}).get("type"), "cible": c.get("id"), "cible_type": c.get("type"),
                     "sur_agent": bool(me and c.get("id") == me), "agent_lanceur": bool(me and (l.get("lanceur") or {}).get("id") == me),
                     "cible_tuiles": c.get("tiles"), "cible_or": c.get("gold"), "cible_troupes": c.get("troops"), "cible_sam": c.get("sam"), "cible_villes": c.get("villes"),
                     "cible_est_meneur": bool((g.get("meneur") or {}).get("id") == c.get("id")), "regle_probable": r.get("regle_probable"), "deni_victoire": r.get("deni_victoire"), "rouleau": r.get("rouleau"),
                     "riposte": r.get("riposte"), "part_terre_totale_pm": r.get("part_terre_totale_pm"), "villes_top": r.get("villes_top"), "villes_second": r.get("villes_second"),
                     "seuil_dixiemes": g.get("seuil_dixiemes"), "terre": g.get("terre"), "retombees": g.get("retombees"), "fuite_estimee_moteur": l.get("fuite_estimee_moteur"),
                     "ogives": b.get("ogives"), "interceptees": b.get("interceptees"), "detonees": b.get("detonees"), "tuiles_retirees_cible": b.get("tuiles_retirees_cible"),
                     "tuiles_cible_apres": b.get("tuiles_cible_apres"), "troupes_cible_avant": b.get("troupes_cible_avant"), "troupes_cible_apres": b.get("troupes_cible_apres"),
                     "villes_cible_avant": b.get("villes_cible_avant"), "villes_cible_apres": b.get("villes_cible_apres"), "bilan_incomplet": (not b) or bool(b.get("incomplet"))})
    return rows


def bomb_table(ev, me=None):
    """Bombes A/H : une ligne par bombe (lancement + issue : detonee / interceptee / annulee, tuiles retirees a la cible)."""
    me = me or agent_id(ev); L = {e["id"]: e for e in ev if e.get("ev") == "bombe_lancement"}; B = {e["id"]: e for e in ev if e.get("ev") == "bombe_issue"}
    rows = []
    for i, l in sorted(L.items(), key=lambda kv: kv[1]["tick"]):
        b = B.get(i) or {}; c = l.get("cible") or {}
        issue = None if not b else ("interceptee" if b.get("interceptees") else "detonee" if b.get("detonees") else "annulee" if b.get("annulees") else "inconnue")
        rows.append({"id": i, "tick": l["tick"], "type": l.get("type"), "lanceur": (l.get("lanceur") or {}).get("id"), "lanceur_type": (l.get("lanceur") or {}).get("type"), "cible": c.get("id"),
                     "sur_agent": bool(me and c.get("id") == me), "agent_lanceur": bool(me and (l.get("lanceur") or {}).get("id") == me), "cible_sam": c.get("sam"), "issue": issue,
                     "intercepteurs": b.get("intercepteurs"), "tuiles_retirees_cible": b.get("tuiles_retirees_cible"), "tuiles_retirees_total": b.get("tuiles_retirees_total")})
    return rows


def leader_timeline(ev, me=None):
    """Episodes ou l'agent est MENEUR (par tuiles, tous joueurs vivants) : debut, fin, tuiles max, part max de la terre hors retombees, seuil au debut/fin, cause de fin
    (MIRV recu dans la fenetre [fin-300, fin] ticks, sinon depasse sans MIRV ; « vainqueur » si la partie se termine en tete)."""
    me = me or agent_id(ev); S = [e for e in ev if e.get("ev") in ("echantillon", "meneur", "vainqueur")]; S.sort(key=lambda e: e["tick"])
    mt = [m for m in mirv_table(ev, me) if m["sur_agent"]]; eps, cur = [], None
    for e in S:
        lead = (e.get("meneur") or {}).get("id") == me if me else False
        if e.get("ev") == "vainqueur":
            w = (e.get("vainqueur") or {}) if isinstance(e.get("vainqueur"), dict) else {}
            if cur: cur.update(fin=e["tick"], cause="vainqueur" if w.get("id") == me else "fin_partie"); eps.append(cur); cur = None
            continue
        land = (e.get("terre") or 0) - (e.get("retombees") or 0); t = (e.get("meneur") or {}).get("tiles") or 0
        if lead:
            if cur is None: cur = {"debut": e["tick"], "tuiles_max": 0, "part_max_pm": 0, "seuil_debut": e.get("seuil_dixiemes")}
            cur["tuiles_max"] = max(cur["tuiles_max"], t); cur["part_max_pm"] = max(cur["part_max_pm"], round(1000 * t / land) if land else 0); cur["seuil_fin"] = e.get("seuil_dixiemes")
        elif cur is not None:
            fin = e["tick"]; ep = [m for m in mt if cur["debut"] <= m["tick"] <= fin]; late = [m for m in ep if m["tick"] >= fin - 3000]
            cur.update(fin=fin, nouveau_meneur=(e.get("meneur") or {}).get("id"), nouveau_meneur_type=(e.get("meneur") or {}).get("type"), mirv_recus_episode=len(ep), mirv_recus_300s_avant_fin=len(late),
                       cause="mirv_dans_les_300s_avant_la_fin" if late else "depasse_sans_mirv_recent"); eps.append(cur); cur = None
    if cur is not None: cur.update(fin=None, cause="en_tete_a_la_fin_du_journal"); eps.append(cur)
    return eps


def summarize(ev, me=None):
    """Resume par partie (ajoute au JSON d'evaluation sous la cle `e2`). Tout est COMPTE a partir des evenements ; aucune valeur imputee."""
    me = me or agent_id(ev); mt = mirv_table(ev, me); bt = bomb_table(ev, me); win = next((e for e in ev if e.get("ev") == "vainqueur"), None)
    on_me = [m for m in mt if m["sur_agent"]]; b_me = [b for b in bt if b["sur_agent"]]
    samples = [e for e in ev if e.get("ev") == "echantillon"]; last = samples[-1] if samples else None
    return {"agent_id": me, "lignes_illisibles": getattr(ev, "bad", 0), "n_evenements": len(ev),
            "mirv_total": len(mt), "mirv_sur_agent": len(on_me), "mirv_par_agent": sum(m["agent_lanceur"] for m in mt),
            "mirv_sur_agent_regles": _count(m["regle_probable"] for m in on_me), "mirv_sur_agent_ogives": sum(m["ogives"] or 0 for m in on_me),
            "mirv_sur_agent_interceptees": sum(m["interceptees"] or 0 for m in on_me), "mirv_sur_agent_tuiles_retirees": sum(m["tuiles_retirees_cible"] or 0 for m in on_me),
            "bombes_sur_agent": _count(b["type"] + ":" + str(b["issue"]) for b in b_me), "bombes_par_agent": _count(b["type"] + ":" + str(b["issue"]) for b in bt if b["agent_lanceur"]),
            "agent_sam_max_niveaux": max(((s.get("agent") or {}).get("sam") or {}).get("niveaux", 0) for s in samples) if samples else None,
            "episodes_meneur": leader_timeline(ev, me),
            "vainqueur": None if not win else {"id": (win.get("vainqueur") or {}).get("id") if isinstance(win.get("vainqueur"), dict) else win.get("vainqueur"),
                                               "type": (win.get("vainqueur") or {}).get("type") if isinstance(win.get("vainqueur"), dict) else None, "tick": win["tick"],
                                               "part_hors_retombees_pm": win.get("part_hors_retombees_pm"), "seuil_dixiemes": win.get("seuil_dixiemes"), "est_agent": bool(me and isinstance(win.get("vainqueur"), dict) and win["vainqueur"].get("id") == me),
                                               "rang_agent": (win.get("agent") or {}).get("rang")},
            "dernier_echantillon": None if not last else {"tick": last["tick"], "agent": last.get("agent"), "meneur": last.get("meneur"), "seuil_dixiemes": last.get("seuil_dixiemes")}}


def _count(it):
    d = {}
    for x in it: d[str(x)] = d.get(str(x), 0) + 1
    return d
