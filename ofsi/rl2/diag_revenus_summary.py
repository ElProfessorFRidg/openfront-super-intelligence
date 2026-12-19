"""Synthese du diagnostic des revenus (lecture seule des rejeux de reports/diag_revenus/runs/). Comptes bruts, aucune statistique inferentielle.
Pour chaque partie et chaque couple « meme apparition » (A : apparition d'e08 = e08_own vs v5_at_e08 ; B : apparition de v5 = e08_at_v5 vs v5_own) :
fenetre = min(200, decisions communes). Sources de revenu sur la fenetre (differences de compteurs CUMULES du moteur) :
  - commerce (tradeGold) : MESURE directement ; trains (trainGold), piraterie (piracyGold) : MESURES ;
  - travail (« work ») : FORMULE du moteur (100 or/tick pour un joueur non bot, EngineConfig.goldAdditionRate) ; verifiee ici (ecart nul sur les decisions sans autre source) ;
  - autres = goldEarned - commerce - trains - piraterie - travail : INFERE (conquete d'un joueur : tout son or si bot/nation ; dons recus ; non separes par le moteur expose a l'agent).
Depenses (+pertes) = solde_{t-1} + (goldEarned_t - goldEarned_{t-1}) - solde_t, attribuees aux unites apparues (comptes par type) a ce pas ; sinon « autre ».
Usage : python ofsi/rl2/diag_revenus_summary.py  -> reports/diag_revenus/summary.json, summary_tables.txt"""
import json, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[2]; RV = ROOT / "reports/diag_revenus"; RUNS = RV / "runs"; W = 200
MOBILE = ("Transport", "Trade Ship", "Train")


def load(kind, i):
    p = RUNS / f"rev_{kind}_{i}.json"
    return json.loads(p.read_text()) if p.exists() else None


def econ_rows(run):
    return [x for x in run["trajectoire"] if "earned" in x]


def window(rows, n_dec):
    """Etats d'economie dont l'indice de decision d < n_dec (d compte aussi les decisions de la phase d'apparition, comme les diagnostics precedents)."""
    return [x for x in rows if x["d"] < n_dec]


def stats(run, n_dec):
    rows = window(econ_rows(run), n_dec)
    if len(rows) < 2: return None
    a, b = rows[0], rows[-1]; ticks = b["tick"] - a["tick"]
    # etat initial = avant la 1re decision de jeu : earned = 0 (le solde de depart n'est pas un revenu)
    prev = {"earned": 0, "trade": 0, "train": 0, "piracy": 0, "tick": a["tick"] - (a["tick"] - 202 if a["tick"] > 202 else 0), "gold": None, "units": {}}
    spend = collections.Counter(); spend_n = collections.Counter(); spend_tot = 0; pos_other = []; work = 0; resid = 0; first = {}; neg_other = 0; n_pay = 0; pay_sum = 0; pay_max = 0; inbound_floor = 0
    p = None
    for x in rows:
        if p is not None:
            dt = x["tick"] - p["tick"]; w = 100 * dt; de = x["earned"] - p["earned"]; dtr = x["trade"] - p["trade"]; dtn = x["train"] - p["train"]; dpi = x["piracy"] - p["piracy"]
            other = de - dtr - dtn - dpi - w; work += w; resid += other
            if other > 0: pos_other.append({"d": x["d"], "or": other, "nOthers": [p["nOthers"], x["nOthers"]], "joueur_elimine_au_pas": x["nOthers"] < p["nOthers"]})
            if other < 0: neg_other += other
            if dtr > 0:
                n_pay += 1; pay_sum += dtr; pay_max = max(pay_max, dtr)
                if p["units"].get("Trade Ship", 0) == 0 and x["units"].get("Trade Ship", 0) == 0: inbound_floor += dtr
            sp = p["gold"] + de - x["gold"]
            if sp > 0:
                built = sorted(u for u in set(x["units"]) | set(p["units"]) if x["units"].get(u, 0) > p["units"].get(u, 0) and u not in MOBILE)
                up = sorted(u for u in set(x["lv"]) | set(p["lv"]) if x["lv"].get(u, 0) > p["lv"].get(u, 0) and u not in built)
                key = ",".join(built) or ("amelioration:" + ",".join(up) if up else "autre"); spend[key] += sp; spend_n[key] += 1; spend_tot += sp
        for u, c in x["units"].items():
            if u not in first and u in ("Port", "City", "Factory", "Trade Ship"): first[u] = x["d"]
        if "trade_pos" not in first and x["trade"] > 0: first["trade_pos"] = x["d"]
        if "embargo_nation" not in first and x["emb"]["nat_embargo_contre_moi"] > 0: first["embargo_nation"] = x["d"]
        if "attaque_joueur" not in first and "ATTACK_PLAYER" in x["acts"]: first["attaque_joueur"] = x["d"]
        if "train_pos" not in first and x["train"] > 0: first["train_pos"] = x["d"]
        p = x
    n = len(rows) - 1; ts = [x["units"].get("Trade Ship", 0) for x in rows]
    live = [x for x in rows[1:] if x["alive"]] or rows[1:]      # moyennes sur les etats ou l'agent est vivant (l'etat de mort a tout a zero)
    avg = lambda f: round(sum(f(x) for x in live) / len(live), 2)
    return {"decisions": n, "d_debut": rows[0]["d"], "d_fin": rows[-1]["d"], "ticks": ticks, "fin_vivant": rows[-1]["alive"],
            "gagne": {"total": b["earned"] - a["earned"], "commerce": b["trade"] - a["trade"], "trains": b["train"] - a["train"], "piraterie": b["piracy"] - a["piracy"], "travail_formule": work, "autres_inferes": resid},
            "depense_pertes": {"total": spend_tot, "par_poste": {k: {"n": spend_n[k], "or": v} for k, v in sorted(spend.items(), key=lambda kv: -kv[1])}},
            "autres_positifs_avec_elimination": sum(e["or"] for e in pos_other if e["joueur_elimine_au_pas"]), "autres_positifs_sans_elimination": sum(e["or"] for e in pos_other if not e["joueur_elimine_au_pas"]), "autres_negatifs": neg_other,
            "paiements_commerce": {"decisions_avec_paiement": n_pay, "somme": pay_sum, "max_un_pas": pay_max, "plancher_recu_sans_navire_propre": inbound_floor},
            "decisions_avec_port": sum(1 for x in rows[1:] if x["units"].get("Port", 0) > 0), "decisions_port_sans_navire": sum(1 for x in rows[1:] if x["units"].get("Port", 0) > 0 and x["units"].get("Trade Ship", 0) == 0),
            "niveau_port_decisions": sum(x["lv"].get("Port", 0) for x in rows[1:]), "niveau_ville_decisions": sum(x["lv"].get("City", 0) for x in rows[1:]),
            "solde_fin": b["gold"], "premiere_apparition_d": first, "autres_positifs": pos_other[:12],
            "moy": {"navires_commerce": avg(lambda x: x["units"].get("Trade Ship", 0)), "ports": avg(lambda x: x["units"].get("Port", 0)), "niveaux_ports": avg(lambda x: x["lv"].get("Port", 0)), "villes": avg(lambda x: x["units"].get("City", 0)),
                    "niveaux_villes": avg(lambda x: x["lv"].get("City", 0)), "usines": avg(lambda x: x["units"].get("Factory", 0)), "trains": avg(lambda x: x["units"].get("Train", 0)), "tuiles": avg(lambda x: x["tiles"]), "troupes": avg(lambda x: x["troops"]),
                    "maxTroupes": avg(lambda x: x["maxTroops"]), "voisins_frontaliers": avg(lambda x: x["nb"]["n"]), "voisins_nations": avg(lambda x: x["nb"]["nation"]), "voisins_bots": avg(lambda x: x["nb"]["bot"]), "nations_vivantes": avg(lambda x: x["nations_alive"]),
                    "autres_vivants": avg(lambda x: x["nOthers"]), "allies": avg(lambda x: x["allies"]), "partenaires_commerce_ratio": avg(lambda x: x["partners"] / max(1, x["nOthers"])),
                    "nations_embargo_contre_moi": avg(lambda x: x["emb"]["nat_embargo_contre_moi"]), "nations_commerce_possible": avg(lambda x: x["emb"]["nat_commerce_possible"]), "nations_listees": avg(lambda x: x["emb"]["nat_listees"]),
                    "nations_relation_hostile": avg(lambda x: x["emb"]["nat_relation_vers_moi"][0]), "nations_relation_amicale": avg(lambda x: x["emb"]["nat_relation_vers_moi"][3]), "sous_attaque_part": avg(lambda x: 1 if x["inc"] else 0)},
            "fin": {"navires_commerce": rows[-1]["units"].get("Trade Ship", 0), "ports": rows[-1]["units"].get("Port", 0), "villes": rows[-1]["units"].get("City", 0), "usines": rows[-1]["units"].get("Factory", 0), "tuiles": rows[-1]["tiles"], "troupes": rows[-1]["troops"]},
            "navire_decisions": sum(ts[1:]), "or_commerce_par_navire_decision": round((b["trade"] - a["trade"]) / max(1, sum(ts[1:])))}


def world_stats(run, n_dec):
    ws = [w for w in run.get("monde", []) if w["d"] < n_dec]
    if not ws: return None
    g = lambda f: round(sum(f(w) for w in ws) / len(ws), 2)
    return {"releves": len(ws), "ports_des_autres": g(lambda w: w["agg_others"]["ports"]), "niveaux_ports_des_autres": g(lambda w: w["agg_others"]["port_levels"]), "ports_nations": g(lambda w: w["agg_others"]["nation_ports"]),
            "navires_commerce_des_autres": g(lambda w: w["agg_others"]["trade_ships"]), "nations_vivantes": g(lambda w: w["agg_others"]["nation_alive"]), "or_nations": g(lambda w: w["agg_others"]["nation_gold"]), "autres_vivants": g(lambda w: w["agg_others"]["alive"])}


def at(run, d):
    r = [x for x in econ_rows(run) if x["d"] <= d]
    return r[-1] if r else None


def main():
    ids = sorted({int(p.stem.rsplit("_", 1)[1]) for p in RUNS.glob("rev_*.json")}); out = {"fenetre_max_decisions": W, "paires": []}
    tot = {k: collections.defaultdict(lambda: collections.Counter()) for k in ("A", "B", "C", "D")}
    # C et D : CONTREFACTUEL (e08_spawnonly = e08 a sa apparition, seul l'ordre SPAWN transmis au moteur) ; "e08" = premier terme de la paire, "v5" = second terme (dans C : e08 sans embargo ; dans D : v5 meme apparition)
    for pair, (ka, kb) in (("A", ("e08_own", "v5_at_e08")), ("B", ("e08_at_v5", "v5_own")), ("C", ("e08_own", "e08_spawnonly")), ("D", ("e08_spawnonly", "v5_at_e08"))):
        for i in ids:
            ra, rb = load(ka, i), load(kb, i)
            if ra is None or rb is None: continue
            ea, eb = econ_rows(ra), econ_rows(rb)
            n = min(W, ea[-1]["d"] + 1, eb[-1]["d"] + 1)
            sa, sb = stats(ra, n), stats(rb, n)
            if sa is None or sb is None: continue
            row = {"paire": pair, "id": i, "carte": ra["spec"]["map"], "bots": ra["spec"]["bots"], "fenetre": n, "e08": sa, "v5": sb, "monde_e08": world_stats(ra, n), "monde_v5": world_stats(rb, n),
                   "fin_e08": ra["resultat"]["end"], "fin_v5": rb["resultat"]["end"], "decisions_e08": ra["resultat"]["steps"], "decisions_v5": rb["resultat"]["steps"]}
            # trajectoires a des decisions fixes
            snap = {}
            for d in (25, 50, 100, 150, 199):
                if d < n:
                    ya, yb = at(ra, d), at(rb, d)
                    f = lambda y: {"gold": y["gold"], "earned": y["earned"], "trade": y["trade"], "ports": y["units"].get("Port", 0), "villes": y["units"].get("City", 0), "usines": y["units"].get("Factory", 0),
                                   "navires": y["units"].get("Trade Ship", 0), "tuiles": y["tiles"], "troupes": y["troops"], "voisins": y["nb"]["n"]}
                    snap[str(d)] = {"e08": f(ya), "v5": f(yb)}
            row["etats"] = snap; out["paires"].append(row)
            for who, s in (("e08", sa), ("v5", sb)):
                t = tot[pair][who]; t["parties"] += 1; t["decisions"] += s["decisions"]
                for k, v in s["gagne"].items(): t["gagne_" + k] += v
                t["depense_total"] += s["depense_pertes"]["total"]; t["navire_decisions"] += s["navire_decisions"]
                for k, v in s["depense_pertes"]["par_poste"].items(): t["dep_" + k] += v["or"]
                t["decisions_avec_port"] += s["decisions_avec_port"]; t["decisions_port_sans_navire"] += s["decisions_port_sans_navire"]; t["niveau_port_decisions"] += s["niveau_port_decisions"]; t["plancher_recu_sans_navire_propre"] += s["paiements_commerce"]["plancher_recu_sans_navire_propre"]
                t["paiements_n"] += s["paiements_commerce"]["decisions_avec_paiement"]; t["autres_avec_elimination"] += s["autres_positifs_avec_elimination"]; t["autres_sans_elimination"] += s["autres_positifs_sans_elimination"]; t["autres_negatifs"] += s["autres_negatifs"]
                for k in ("navires_commerce", "ports", "niveaux_ports", "villes", "usines", "tuiles", "troupes", "voisins_frontaliers", "voisins_nations", "nations_vivantes", "allies", "sous_attaque_part", "partenaires_commerce_ratio", "nations_embargo_contre_moi", "nations_commerce_possible", "nations_listees", "nations_relation_hostile", "nations_relation_amicale"): t["moy_" + k] += s["moy"][k] * s["decisions"]
    # verification de la formule du travail : sur tous les pas ou ni commerce, ni train, ni piraterie, ni elimination d'un joueur, le gain du pas vaut EXACTEMENT 100 x ticks
    chk = collections.Counter()
    for f in sorted(RUNS.glob("rev_*.json")):
        rows = econ_rows(json.loads(f.read_text()))
        for a_, b_ in zip(rows, rows[1:]):
            if b_["trade"] == a_["trade"] and b_["train"] == a_["train"] and b_["piracy"] == a_["piracy"] and b_["nOthers"] == a_["nOthers"] and a_["alive"] and b_["alive"]:
                chk["pas_sans_autre_source"] += 1; chk["egal_100_par_tick"] += int(b_["earned"] - a_["earned"] == 100 * (b_["tick"] - a_["tick"]))
    out["verification_formule_travail"] = dict(chk)
    cnt = collections.defaultdict(collections.Counter)      # parties avec au moins un revenu de commerce / de train dans la fenetre
    for r in out["paires"]:
        for w in ("e08", "v5"):
            c = cnt[r["paire"] + "_" + w]; c["parties"] += 1; c["commerce_positif"] += int(r[w]["gagne"]["commerce"] > 0); c["trains_positifs"] += int(r[w]["gagne"]["trains"] > 0)
    out["parties_avec_revenu"] = {k: dict(v) for k, v in cnt.items()}
    out["totaux"] = {p: {w: dict(c) for w, c in d.items()} for p, d in tot.items()}
    for p in out["totaux"]:
        for w, c in out["totaux"][p].items():
            for k in [k for k in c if k.startswith("moy_")]: c[k] = round(c[k] / max(1, c["decisions"]), 2)
    (RV / "summary.json").write_text(json.dumps(out, indent=1))
    L = []
    for pair, title in (("A", "A : apparition d'e08 (e08_own vs v5_at_e08)"), ("B", "B : apparition de v5 (e08_at_v5 vs v5_own)"), ("C", "C (contrefactuel) : e08_own [1er] vs e08 sans les ordres parasites a l'apparition [2e]"),
                        ("D", "D (contrefactuel) : e08 sans ordres parasites [1er] vs v5 meme apparition [2e]")):
        L.append(f"== {title} ==")
        L.append("id   fen | gagne e08 (commerce/trains/pirat/travail/autres) | gagne v5 (idem) | villes ports usines navires fin e08 | v5")
        for r in [r for r in out["paires"] if r["paire"] == pair]:
            a, b = r["e08"], r["v5"]; g = lambda s: "/".join(str(round(s["gagne"][k] / 1000)) + "k" for k in ("commerce", "trains", "piraterie", "travail_formule", "autres_inferes"))
            f = lambda s: "%d %d %d %d" % (s["fin"]["villes"], s["fin"]["ports"], s["fin"]["usines"], s["fin"]["navires_commerce"])
            L.append(f"{r['id']:>3} {r['fenetre']:>4} | {g(a)} ({round(a['gagne']['total']/1000)}k) | {g(b)} ({round(b['gagne']['total']/1000)}k) | {f(a)} | {f(b)}")
        for w in ("e08", "v5"): L.append(f"TOTAL {w}: " + json.dumps(out["totaux"][pair].get(w, {})))
        L.append("")
    (RV / "summary_tables.txt").write_text("\n".join(L)); print("\n".join(L))


if __name__ == "__main__":
    main()
