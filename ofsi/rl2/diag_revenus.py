"""DIAGNOSTIC des REVENUS (docs/DIAGNOSTIC_REVENUS.md) : rejoue UNE partie d'eval_big a l'identique (meme fonction `play`, memes drapeaux) et journalise, EN LECTURE SEULE,
apres CHAQUE decision, l'economie de l'agent controle ; et tous les W decisions un releve du monde entier (autres joueurs : or, tuiles, troupes, ports, villes, usines, navires de commerce).
Aucune regle de jeu, aucun generateur aleatoire ni aucune decision n'est modifie : on enveloppe seulement Session.apply (copie de champs de l'etat retourne) et on interroge
le demon par des commandes existantes en lecture seule (`result`, `replay_view`). La porte de fidelite (diag_revenus_summary.py) compare les K premiers etats au rejeu enregistre de reports/diag_morts.

Champs de l'etat du moteur utilises (adapter/state2.mts, donc le moteur officiel) : gold (solde), goldEarned (revenu CUMULE toutes sources : addGold), tradeGold (cumule : navires de commerce, ports source ET destination),
trainGold (cumule : trains), piracyGold (cumule : navires captures), units (comptes par type), units[] (niveau de chaque unite), tradingPartners, allies, boats, players (24 plus pertinents, avec `border`), othersSummary.
Depenses + pertes d'or du pas = gold_{t-1} + (goldEarned_t - goldEarned_{t-1}) - gold_t (exact : le solde ne change que par addGold et removeGold).

Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share .venv/bin/python ofsi/rl2/diag_revenus.py --agent teacher5 --id 19 --spawn-at 1380,960 --horizon 400 --out reports/diag_revenus/runs/x.json"""
import sys, os, json, time, pathlib, argparse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

LVL_TYPES = ("Port", "City", "Factory", "Defense Post", "SAM Launcher", "Missile Silo")


def econ(st, acts, d):
    me = st.get("self")
    if me is None: return {"d": d, "tick": st.get("tick"), "spawnPhase": bool(st.get("spawnPhase")), "acts": acts}
    byid = {q["id"]: q for q in st.get("players", [])}; inc = [a for a in st.get("incomingAttacks", []) if not a.get("retreating")]
    lv = {}
    for u in st.get("units", []):
        if u.get("type") in LVL_TYPES: lv[u["type"]] = lv.get(u["type"], 0) + int(u.get("level") or 1)
    pl = st.get("players", []); nb = [q for q in pl if q.get("border")]
    osum = st.get("othersSummary") or {}
    nat = [q for q in pl if str(q.get("type")).upper() == "NATION"]; rel = [0, 0, 0, 0]
    for q in nat:
        r_ = q.get("theirRelation"); r_ = {"Hostile": 0, "Distrustful": 1, "Neutral": 2, "Friendly": 3}.get(r_, r_) if not isinstance(r_, int) else r_
        if isinstance(r_, int) and 0 <= r_ <= 3: rel[r_] += 1
    emb = {"nat_listees": len(nat), "nat_embargo_contre_moi": sum(1 for q in nat if q.get("embargoesMe")), "nat_embargo_par_moi": sum(1 for q in nat if q.get("embargoedByMe")), "nat_commerce_possible": sum(1 for q in nat if q.get("canTrade")),
           "nat_relation_vers_moi": rel, "nat_allies": sum(1 for q in nat if q.get("allied")), "listes": len(pl), "listes_embargo_contre_moi": sum(1 for q in pl if q.get("embargoesMe")), "listes_commerce_possible": sum(1 for q in pl if q.get("canTrade"))}
    return {"d": d, "tick": st.get("tick"), "spawnPhase": bool(st.get("spawnPhase")), "alive": me["alive"], "gold": round(me["gold"]), "earned": round(me["goldEarned"]), "trade": round(me["tradeGold"]),
            "train": round(me["trainGold"]), "piracy": round(me["piracyGold"]), "tiles": me["tiles"], "troops": round(me["troops"]), "maxTroops": round(me["maxTroops"]), "units": dict(me["units"]), "lv": lv,
            "partners": me.get("tradingPartners"), "allies": len(me.get("allies") or []), "boats": me.get("boats"), "nOthers": st.get("nOthersAlive"),
            "nb": {"n": len(nb), "nation": sum(1 for q in nb if str(q.get("type")).upper() == "NATION"), "bot": sum(1 for q in nb if str(q.get("type")).upper() == "BOT"), "human": sum(1 for q in nb if str(q.get("type")).upper() == "HUMAN")},
            "emb": emb, "nations_alive": sum(1 for q in pl if str(q.get("type")).upper() == "NATION") + int(osum.get("nations") or 0),
            "inc": len(inc), "inc_troops": round(sum(a["troops"] for a in inc)), "out": len(st.get("outgoingAttacks", [])),
            "inc_from": [[str((byid.get(a["from"]) or {}).get("type")), a["troops"]] for a in sorted(inc, key=lambda a: -a["troops"])[:3]], "acts": acts}


def world(e, my_id):
    """Releve de TOUS les joueurs (lecture seule) : `result` (type, vivant, tuiles, troupes, or) + `replay_view` (batiments / navires de commerce par joueur)."""
    res = e.call("result")["result"]; rv = e.call("replay_view", size=40)
    code_of = {s[7]: s[0] for s in rv["stats"]}; per = {}
    for p in res["players"]:
        per[p["id"]] = {"type": str(p["type"]), "alive": p["alive"], "tiles": p["tiles"], "troops": p["troops"], "gold": round(p["gold"]), "code": code_of.get(p["id"]), "U": {}, "L": {}}
    by_code = {v["code"]: v for v in per.values() if v["code"] is not None}
    for code, typ, x, y, lvl in rv["units"]:
        q = by_code.get(code)
        if q is None: continue
        q["U"][typ] = q["U"].get(typ, 0) + 1; q["L"][typ] = q["L"].get(typ, 0) + int(lvl or 1)
    for v in per.values(): v.pop("code", None)
    others = {k: v for k, v in per.items() if k != my_id}
    def agg(f): return sum(f(v) for v in others.values() if v["alive"])
    return {"tick": res["tick"], "me": per.get(my_id), "agg_others": {"alive": sum(1 for v in others.values() if v["alive"]), "ports": agg(lambda v: v["U"].get("Port", 0)), "port_levels": agg(lambda v: v["L"].get("Port", 0)),
            "trade_ships": agg(lambda v: v["U"].get("Trade Ship", 0)), "nation_ports": sum(v["U"].get("Port", 0) for v in others.values() if v["alive"] and v["type"].upper() == "NATION"),
            "nation_alive": sum(1 for v in others.values() if v["alive"] and v["type"].upper() == "NATION"), "gold": agg(lambda v: v["gold"]), "nation_gold": sum(v["gold"] for v in others.values() if v["alive"] and v["type"].upper() == "NATION")},
            "players": {k: {"type": v["type"], "alive": v["alive"], "tiles": v["tiles"], "troops": v["troops"], "gold": v["gold"], "ports": v["U"].get("Port", 0), "port_lv": v["L"].get("Port", 0), "cities": v["U"].get("City", 0),
                            "factories": v["U"].get("Factory", 0), "ts": v["U"].get("Trade Ship", 0)} for k, v in per.items() if v["alive"] and (v["U"].get("Port", 0) or v["type"].upper() == "NATION" or k == my_id)}}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--id", type=int, required=True); ap.add_argument("--maps", default="Europe,NorthAmerica,Asia"); ap.add_argument("--bots", default="20,100")
    ap.add_argument("--games", type=int, default=5); ap.add_argument("--seed0", type=int, default=72000000); ap.add_argument("--horizon", type=int, default=400); ap.add_argument("--warm", action="store_true"); ap.add_argument("--out", required=True)
    ap.add_argument("--world-every", type=int, default=10, help="releve du monde entier toutes les W decisions (0 = jamais)")
    ap.add_argument("--spawn-only", action="store_true", help="CONTREFACTUEL (pas une lecture seule) : a la decision d'apparition, ne transmettre au moteur que l'ordre SPAWN (les autres actions emises sont jetees APRES le decodage : le flux RNG de l'agent est inchange)")
    ap.add_argument("--spawn-at", default=None, help="X,Y : force l'apparition sur le candidat le plus proche (meme redirection que diag_deaths.py)"); a = ap.parse_args()
    if a.seed0 >= 82000000: sys.exit("graines reservees (>= 82 000 001) interdites")
    from ofsi.rl2 import eval_big as EB, env2 as E2
    spec = next(s for s in EB.specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], ["Medium"], a.games, a.seed0) if s["_id"] == a.id)
    if spec["map"] in ("GiantWorldMap", "Australia", "MiddleEast"): sys.exit("carte reservee")
    log = []; wlog = []; orig_apply = E2.Session.apply; ctr = {"n": 0}
    def apply(self, actions):
        if a.spawn_at:                                           # meme contrefactuel d'apparition que diag_deaths.py
            from ofsi.rl2 import space as S
            sx, sy = (int(v) for v in a.spawn_at.split(",")); cands = self.cur[2].get("spawn") or []; o0 = S.OFF["spawn"][0]
            if cands and any(x[0] == S.T["SPAWN"] for x in actions):
                j = min(range(len(cands)), key=lambda j: (cands[j][0] - sx) ** 2 + (cands[j][1] - sy) ** 2)
                actions = [((t, o0 + j, par) if t == S.T["SPAWN"] else (t, p, par)) for t, p, par in actions]; log.append({"spawn_force": [cands[j][0], cands[j][1]], "demande": [sx, sy]})
        if a.spawn_only and (self.cur[0].get("spawnPhase")):
            from ofsi.rl2 import space as S
            kept = [x for x in actions if x[0] == S.T["SPAWN"]]
            if len(kept) != len(actions): log.append({"spawn_only_jete": [S.TYPES[x[0]] for x in actions if x[0] != S.T["SPAWN"]]})
            actions = kept
        r = orig_apply(self, actions); ctr["n"] += 1
        try:
            from ofsi.rl2 import space as S
            st = r["state"]; c = econ(st, [S.TYPES[x[0]] for x in actions], sum(1 for x in log if "tick" in x))
            log.append(c)
            if a.world_every and "self" in st and not st.get("spawnPhase") and (c["d"] % a.world_every == 0):
                w = world(self.e, st["self"]["id"]); w["d"] = c["d"]; wlog.append(w)
        except Exception as e: log.append({"erreur_log": str(e)[:200]})
        return r
    E2.Session.apply = apply
    if a.warm:
        from ofsi.rl2.league import make_agent
        for part in a.agent.split("|"):
            if part.endswith(".pt"): make_agent(part.split(":", 1)[1] if ":" in part else part)
    t0 = time.time(); r = EB.play((spec, a.agent, a.horizon)); dt = round(time.time() - t0)
    res = {"agent_demande": a.agent, "spawn_at": a.spawn_at, "warm": a.warm, "rng_legacy": os.environ.get("OFSI_RNG_LEGACY", "") == "1", "spawn_only": a.spawn_only, "spec": spec, "secondes": dt, "world_every": a.world_every,
           "resultat": {k: r.get(k) for k in ("end", "win", "steps", "tick", "spawn", "tuiles_hist", "tuiles_max_observees", "error")}, "integrite": r.get("integrite"), "trajectoire": log, "monde": wlog}
    p = pathlib.Path(a.out); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(res, default=lambda o: float(o) if hasattr(o, "__float__") else str(o)), encoding="utf-8")
    print(a.agent, "id", a.id, spec["map"], spec["bots"], "->", r.get("end"), "decisions", r.get("steps"), "tick", r.get("tick"), f"{dt}s", (r.get("error") or "")[:300], flush=True)


if __name__ == "__main__":
    main()
