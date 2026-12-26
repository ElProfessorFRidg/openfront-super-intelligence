"""Inventaire NAVAL (lecture seule) des benchmarks publies : agrege les registres (ledger) BOAT / BUILD_Port / BUILD_Warship / MOVE_WARSHIPS / CANCEL_BOAT par fichier.
NB : « acceptees » = hausse du nombre de transports (ou d unites) dans les 3 decisions ; AUCUNE mesure d arrivee / de naufrage n existe dans ces fichiers.
Usage : python ofsi/rl2/naval_inventory.py <racine_depot>"""
import json, glob, sys, os, collections
os.chdir(sys.argv[1])
NAV = ("BOAT", "BUILD_Port", "BUILD_Warship", "MOVE_WARSHIPS", "CANCEL_BOAT")
first = True
for f in sorted(glob.glob("benchmarks/*.json")):
    try: d = json.load(open(f))
    except Exception: continue
    P = d.get("parties") if isinstance(d, dict) else None
    if not P or not isinstance(P, list) or not isinstance(P[0], dict) or "ledger" not in P[0]: continue
    if first: print("cles partie:", list(P[0].keys())[:40]); print("cles top:", [k for k in d if k != "parties"][:30]); first = False
    agg = collections.defaultdict(collections.Counter); maps = collections.Counter(); bots = collections.Counter(); wins = 0; games_boat = 0; diff = collections.Counter()
    for p in P:
        maps[p.get("map") or p.get("carte")] += 1; bots[p.get("bots")] += 1; diff[p.get("difficulty")] += 1
        wins += int(bool(p.get("win") or p.get("victoire")))
        L = p.get("ledger") or {}
        if L.get("BOAT", {}).get("executees"): games_boat += 1
        for k in NAV:
            for kk, v in (L.get(k) or {}).items(): agg[k][kk] += v
    print(f"== {f} parties={len(P)} victoires={wins} parties_avec_BOAT={games_boat} agent={d.get('agent') or d.get('ckpt') or d.get('config', {}).get('agent') if isinstance(d.get('config'), dict) else d.get('agent')}")
    print("   cartes", dict(maps), "bots", dict(bots), "diff", dict(diff))
    for k in NAV:
        if agg[k]: print("  ", k, dict(agg[k]))
