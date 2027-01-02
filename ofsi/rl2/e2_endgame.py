"""STR-088 §C — fin de partie et survie residuelle : analyse RETROSPECTIVE et EXPLORATOIRE (graines 78 M deja consommees par H5 ; aucune confirmation possible ici).
Sources : benchmarks/sel78_{v5,it2b,it3}_n270.json (fin_trace des morts, tuiles_hist), reports/diag_northamerica/replay/suivi_*.json (24 rejeux, suivi toutes les 5 decisions),
reports/e2/replay_sel78/*.jsonl + *.events/ (rejeux INSTRUMENTES : evenements exacts). Lecture seule ; ecrit reports/e2/fin_de_partie.json.

Questions :
 (1) mort precoce NA-100 vs perte du leadership : effectifs par agent/cellule ;
 (2) morts : pression des voisins (troupes de l'attaquant / mes troupes) et reserve, COMPAREES a des etats COMPARABLES de parties survivantes (meme ordre de tuiles et de decision) —
     pas de conclusion « manque de reserve » sans cette comparaison ;
 (3) episodes de leadership (suivi 24 rejeux, approximation) et, pour les rejeux instrumentes, cause EXACTE de la fin de chaque episode (MIRV identifie par evenement, depassement sans MIRV, fin de partie).
Usage : PYTHONPATH=. python ofsi/rl2/e2_endgame.py"""
import json, sys, pathlib, statistics as st
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
ROOT = pathlib.Path(__file__).resolve().parents[2]
AG = {"v5": "benchmarks/sel78_v5_n270.json", "it2b": "benchmarks/sel78_it2b_n270.json", "it3": "benchmarks/sel78_it3_n270.json"}
LAND = {"NorthAmerica": 1243929, "Europe": 2345907, "Asia": 1079587}       # terre de la carte (reports/diag_northamerica/analyses.json « cartes », egale a numLandTiles du moteur pour NA : evenement `partie`)


def med(v): return round(st.median(v), 3) if v else None


def q(v, p): return round(sorted(v)[min(len(v) - 1, int(p * len(v)))], 3) if v else None


def classes(P):
    """(1) classes de fin par carte x bots : victoire, survie apres domination perdue (max >= 40 % et final <= 60 % du max), survie autre, mort precoce (< 300 decisions), mort tardive."""
    out = {}
    for ag, parts in P.items():
        for p in parts:
            m, b = p["spec"]["map"], p["spec"]["bots"]; k = f"{m}-{b}|{ag}"; d = out.setdefault(k, {"n": 0, "victoire": 0, "domination_perdue": 0, "survie_autre": 0, "mort_precoce": 0, "mort_tardive": 0})
            d["n"] += 1; land = LAND[m]; mx = p.get("tuiles_max_observees") or 0
            if p["win"]: d["victoire"] += 1
            elif p["survit"]:
                if mx >= 0.40 * land and (p.get("tuiles_finales") or 0) <= 0.6 * mx: d["domination_perdue"] += 1
                else: d["survie_autre"] += 1
            elif p["steps"] < 300: d["mort_precoce"] += 1
            else: d["mort_tardive"] += 1
    return out


def death_windows(P):
    """(2a) morts (fin_trace, 14 dernieres decisions) : reserve au debut, rapport troupes de l'attaquant le plus fort / mes troupes, types. Descriptif seul (pas de temoin dans le JSON)."""
    out = {}
    for ag, parts in P.items():
        for p in parts:
            if p["end"] != "dead" or not p.get("fin_trace"): continue
            k = f"{p['spec']['map']}-{p['spec']['bots']}|{ag}"; ft = p["fin_trace"]; f0 = ft[0]
            att = [a for r in ft for a in r.get("inc_from", [])]
            ratio = max([(a.get("their_troops") or 0) / max(1, r["troops"]) for r in ft for a in r.get("inc_from", [])] or [0])
            d = out.setdefault(k, {"n": 0, "precoce": 0, "reserve0": [], "ratio_attaquant_max": [], "types": {}, "attaque_visible": 0})
            d["n"] += 1; d["precoce"] += p["steps"] < 300; d["reserve0"].append(f0["troops"] / max(1, f0["maxTroops"])); d["ratio_attaquant_max"].append(ratio); d["attaque_visible"] += bool(att)
            for a in att: d["types"][a["type"]] = d["types"].get(a["type"], 0) + 1
    return {k: {"n": v["n"], "precoces_<300": v["precoce"], "attaque_visible_dans_fenetre": v["attaque_visible"], "reserve_debut_med": med(v["reserve0"]), "reserve_debut_q25_q75": [q(v["reserve0"], .25), q(v["reserve0"], .75)],
                "troupes_attaquant_max_sur_miennes_med": med(v["ratio_attaquant_max"]), "q75": q(v["ratio_attaquant_max"], .75), "types_attaquants": v["types"]} for k, v in sorted(out.items())}


def comparable_states(replay_dir):
    """(2b) Etats COMPARABLES (24 rejeux de suivi) : lignes des 20 decisions precedant une mort vs lignes de parties qui NE meurent PAS dans les 100 decisions suivantes,
    a tuiles comparables (facteur 2) et decision comparable (+/- 100). Reserve = troupes/max ; pression = troupes entrantes / mes troupes ; voisins = troupes des voisins / mes troupes."""
    rows_d, rows_s = [], []; files = sorted(pathlib.Path(replay_dir).glob("suivi_*.json"))
    res = {json.loads(l)["_diag"]["condition"] + "|" + json.loads(l)["spec"]["_seed"]: json.loads(l) for l in (pathlib.Path(replay_dir) / "resultats.jsonl").read_text().splitlines()}
    for f in files:
        tag = f.stem[len("suivi_"):]; cond, seed = tag.rsplit("_", 1); cond = cond.replace("_at_", "@").replace("_", ":", 1); r = res.get(cond + "|" + seed)
        if r is None: continue
        sv = json.loads(f.read_text()); dead = r["end"] == "dead"; last = sv[-1]["i"] if sv else 0
        for x in sv:
            if not x.get("troupes") or not x.get("tuiles"): continue
            v = {"i": x["i"], "tuiles": x["tuiles"], "reserve": x["troupes"] / max(1, x["max_troupes"] or 1), "pression": x["inc_troupes"] / max(1, x["troupes"]), "voisins": x["voisins_troupes"] / max(1, x["troupes"]),
                 "voisins_nations": x["voisins_nations"], "allies": x["allies_n"], "seed": seed, "cond": cond}
            if dead and x["i"] >= last - 20: rows_d.append(v)
            elif (not dead) or x["i"] < last - 100: rows_s.append(v)
    match = []
    for d in rows_d:
        c = [s for s in rows_s if 0.5 <= s["tuiles"] / max(1, d["tuiles"]) <= 2 and abs(s["i"] - d["i"]) <= 100]
        if c: match.append((d, c))
    key = lambda k: {"mort": med([d[k] for d, _ in match]), "comparables": med([st.median([s[k] for s in c]) for _, c in match])}
    return {"lignes_pre_mort": len(rows_d), "lignes_pre_mort_appariees": len(match), "parties_mortes": len({(d["seed"], d["cond"]) for d in rows_d}),
            "reserve": key("reserve"), "pression_entrante_sur_troupes": key("pression"), "troupes_voisins_sur_troupes": key("voisins"), "voisins_nations": key("voisins_nations"), "allies": key("allies"),
            "lecture": "medianes ; comparables = mediane, par ligne pre-mort, des lignes de parties non mourantes de tuiles (x0,5-x2) et decision (+/-100) comparables ; descriptif, n tres petit"}


def leader_episodes_suivi(replay_dir):
    """(3a) episodes « je suis le plus gros » dans le suivi (toutes les 5 decisions ; meneur = max des listes + resume des non listes : approximation) ; fin = un autre plus gros."""
    out = []
    for f in sorted(pathlib.Path(replay_dir).glob("suivi_*.json")):
        sv = json.loads(f.read_text()); cur = None
        for x in sv:
            lead = x["plus_gros_que_moi_listes"] == 0 and x["tuiles"] > 0
            if lead and cur is None: cur = {"fichier": f.name, "debut_i": x["i"], "debut_tick": x["tick"], "part_max_pm": 0}
            if lead: cur["part_max_pm"] = max(cur["part_max_pm"], round(x["ma_part_pm"] or 0)); cur["fin_tick"] = x["tick"]
            if not lead and cur is not None:
                cur.update(perdu_tick=x["tick"], nouveau_meneur_type=x["meneur_type"], mes_tuiles_apres=x["tuiles"]); out.append(cur); cur = None
        if cur is not None: cur["perdu_tick"] = None; out.append(cur)
    long_ = [e for e in out if e["part_max_pm"] >= 300]
    return {"episodes": len(out), "episodes_part_max_>=30%": len(long_), "perdus_parmi_>=30%": sum(e["perdu_tick"] is not None for e in long_),
            "nouveau_meneur_types": {t: sum(1 for e in long_ if e.get("nouveau_meneur_type") == t) for t in {e.get("nouveau_meneur_type") for e in long_}}, "detail_>=30%": long_}


def instrumented(dirs):
    """(3b) rejeux INSTRUMENTES : vainqueur exact, episodes de meneur et cause exacte, MIRV (regle, ogives, interceptions, tuiles), bombes A/H sur l'agent."""
    from ofsi.rl2 import e2_events as EV
    out = []
    for d in dirs:
        d = pathlib.Path(d); res = pathlib.Path(str(d)[:-len(".events")] + ".jsonl")
        R = {json.loads(l)["spec"]["_seed"]: json.loads(l) for l in res.read_text().splitlines()} if res.exists() else {}
        for f in sorted(d.glob("*.jsonl")):
            seed = f.name.split("__")[0]; ev = _read(f); me = EV.agent_id(ev); r = R.get(seed, {})
            mt = EV.mirv_table(ev, me)
            out.append({"graine": seed, "agent": r.get("e2", {}).get("agent_demande"), "fin": r.get("end"), "rang": r.get("rang"), "reproduit_reference": r.get("_reproduit_reference"),
                        "resume": EV.summarize(ev, me), "mirv": mt, "bombes_sur_agent": [b for b in EV.bomb_table(ev, me) if b["sur_agent"]][:50]})
    return out


def _read(f):
    from ofsi.rl2.e2_events import _Events
    ev = _Events()
    for l in f.read_text().splitlines():
        try: ev.append(json.loads(l))
        except json.JSONDecodeError: ev.bad += 1
    return ev


def main():
    P = {ag: json.loads((ROOT / p).read_text())["parties"] for ag, p in AG.items()}
    rep = {"statut": "RETROSPECTIF / EXPLORATOIRE (graines 78 M deja utilisees) ; aucun test confirmatoire",
           "classes": classes(P), "morts_fenetre_fin_trace": death_windows(P),
           "etats_comparables_rejeux": comparable_states(ROOT / "reports/diag_northamerica/replay"),
           "leadership_suivi_rejeux": leader_episodes_suivi(ROOT / "reports/diag_northamerica/replay"),
           "rejeux_instrumentes": instrumented(sorted((ROOT / "reports/e2/replay_sel78").glob("*.events")))}
    out = ROOT / "reports/e2/fin_de_partie.json"; out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps({k: rep[k] for k in ("etats_comparables_rejeux",)}, indent=1))
    print(json.dumps({k: v for k, v in rep["leadership_suivi_rejeux"].items() if k != "detail_>=30%"}, indent=1))
    for k in ("NorthAmerica-20", "NorthAmerica-100", "Europe-20", "Europe-100"):
        print(k, {ag: rep["classes"].get(f"{k}|{ag}") for ag in AG})
    for k, v in rep["morts_fenetre_fin_trace"].items(): print("mort", k, {kk: v[kk] for kk in ("n", "precoces_<300", "reserve_debut_med", "troupes_attaquant_max_sur_miennes_med", "q75")})
    for r in rep["rejeux_instrumentes"]:
        s = r["resume"]; print("instr", r["graine"], r["agent"], r["fin"], r["rang"], "mirv_sur_agent", s["mirv_sur_agent"], s["mirv_sur_agent_regles"], "ogives", s["mirv_sur_agent_ogives"], "inter", s["mirv_sur_agent_interceptees"],
                               "tuiles", s["mirv_sur_agent_tuiles_retirees"], "bombes", s["bombes_sur_agent"], "vainqueur", s["vainqueur"])
        for e in s["episodes_meneur"]: print("   episode", e)


if __name__ == "__main__":
    main()
