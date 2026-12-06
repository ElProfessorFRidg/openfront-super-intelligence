"""Comparaison e08 vs v5 sur la MEME graine a partir des trajectoires de diag_deaths.py (lecture seule, aucune partie jouee).
Pour chaque partie : apparition (tuile acceptee), fin, et PREMIERE DIVERGENCE nette par tick (territoire, troupes, or, villes/ports/usines),
plus un resume de la fenetre precedant la mort (attaquant, part des troupes envoyees, transports actifs, or non depense, territoire fige).
Usage : python ofsi/rl2/diag_deaths_compare.py reports/diag_morts > reports/diag_morts/compare.txt (ecrit aussi compare.json)"""
import sys, json, pathlib

ECO = ("City", "Port", "Factory")


def load(p):
    d = json.loads(pathlib.Path(p).read_text()); tr = [x for x in d["trajectoire"] if "tick" in x]
    return d, tr


def at_tick(tr, t):
    best = None
    for x in tr:
        if x["tick"] <= t: best = x
        else: break
    return best


def eco(u): return {k: u.get(k, 0) for k in ECO}


def divergence(a, b, ratio=0.6, persist=5):
    """premier tick ou une serie de `a` (e08) passe sous `ratio` x la serie de `b` (v5) et y reste au moins `persist` points consecutifs (comparaison au meme tick)."""
    out = {}
    for key in ("tiles", "troops", "maxTroops", "gold"):
        run = 0; first = None
        for x in a:
            y = at_tick(b, x["tick"])
            if y is None or y[key] <= 0: continue
            if x[key] < ratio * y[key]:
                run += 1; first = first if first is not None else x
                if run >= persist: out[key] = {"tick": first["tick"], "decision": first["d"], "e08": first[key], "v5": at_tick(b, first["tick"])[key]}; break
            else: run = 0; first = None
    # economie : premier tick ou v5 possede au moins 2 batiments eco (ville+port+usine) de plus que e08
    for x in a:
        y = at_tick(b, x["tick"])
        if y is None: continue
        ea, eb = sum(eco(x["units"]).values()), sum(eco(y["units"]).values())
        if eb - ea >= 2: out["eco_retard_2"] = {"tick": x["tick"], "decision": x["d"], "e08": eco(x["units"]), "v5": eco(y["units"])}; break
    return out


def death_window(tr, n=40):
    w = tr[-n:]; last_alive = [x for x in tr if x["tiles"] > 0]
    peak = max(tr, key=lambda x: x["tiles"]) if tr else None
    inc_types = {}; attackers = {}
    for x in w:
        for f in x["inc"]: inc_types[f[2]] = inc_types.get(f[2], 0) + 1; attackers[f[0]] = attackers.get(f[0], 0) + 1
    # premiere attaque entrante > troupes (fenetre complete)
    over = next((x for x in tr if x["inc"] and sum(f[1] for f in x["inc"]) > x["troops"]), None)
    # chutes de troupes dues aux envois de l'agent (pas d'attaque entrante a ce pas, chute > 30 %)
    sends = []
    for p, x in zip(tr, tr[1:]):
        if p["troops"] > 0 and x["troops"] < 0.7 * p["troops"] and not x["inc"] and x["tiles"] >= p["tiles"] * 0.95: sends.append({"d": x["d"], "tick": x["tick"], "avant": p["troops"], "apres": x["troops"], "acts_avant": p.get("acts")})
    flat = 0; best = 0
    for p, x in zip(tr, tr[1:]):
        flat = flat + 1 if x["tiles"] == p["tiles"] else 0; best = max(best, flat)
    trans = sum(1 for x in w if x["units"].get("Transport", 0) > 0)
    return {"pic_tuiles": {"tick": peak["tick"], "d": peak["d"], "tuiles": peak["tiles"]} if peak else None, "types_attaquants_fenetre": inc_types, "n_attaquants_distincts_fenetre": len(attackers),
            "premiere_attaque_entrante_superieure_aux_troupes": ({"tick": over["tick"], "d": over["d"], "troupes": over["troops"], "entrant": sum(f[1] for f in over["inc"]), "de": over["inc"][0][2]} if over else None),
            "envois_massifs_sans_attaque_entrante": sends[-6:], "n_envois_massifs": len(sends), "plus_long_plateau_tuiles_decisions": best, "pas_avec_transport_fenetre": f"{trans}/{len(w)}",
            "or_moyen_fenetre": round(sum(x["gold"] for x in w) / max(1, len(w))), "dernier": {k: tr[-1][k] for k in ("tick", "tiles", "troops", "gold", "units")} if tr else None}


def main(root):
    root = pathlib.Path(root); rows = []
    summ = {(s["id"], s["fichier"]): s for s in json.loads((root / "summary_e08.json").read_text())}      # rejeu FIDELE a l'evaluation publiee (chaud ou froid selon la partie)
    fideles = sorted({i: f for (i, f), s in summ.items() if s["fidele_a_l_eval"] and s["fin"] == "dead"}.items())
    for i, f in fideles:
        p = root / f; q = root / f"v5_{i}.json"
        da, a = load(p); row = {"id": i, "carte": da["spec"]["map"], "bots": da["spec"]["bots"], "e08": {k: da["resultat"][k] for k in ("end", "steps", "tick")}, "e08_spawn": (da["integrite"] or {}).get("spawn_acceptee")}
        row["e08_fenetre_mort"] = death_window(a)
        if q.exists():
            db, b = load(q); row["v5"] = {k: db["resultat"][k] for k in ("end", "steps", "tick")}; row["v5_spawn"] = (db["integrite"] or {}).get("spawn_acceptee")
            if row["e08_spawn"] and row["v5_spawn"]: row["distance_spawn"] = round(((row["e08_spawn"]["x"] - row["v5_spawn"]["x"]) ** 2 + (row["e08_spawn"]["y"] - row["v5_spawn"]["y"]) ** 2) ** 0.5)
            row["divergence"] = divergence(a, b)
            for t in (1000, 2000, 3000, 5000):
                xa, xb = at_tick(a, t), at_tick(b, t)
                if xa and xb: row[f"t{t}"] = {"e08": [xa["tiles"], xa["troops"], xa["gold"], eco(xa["units"])], "v5": [xb["tiles"], xb["troops"], xb["gold"], eco(xb["units"])]}
            row["v5_a_la_mort_de_e08"] = (lambda y: {k: y[k] for k in ("tick", "tiles", "troops", "gold", "units")} if y else None)(at_tick(b, a[-1]["tick"]) if a else None)
        rows.append(row)
    (root / "compare.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(json.dumps(r))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "reports/diag_morts")
