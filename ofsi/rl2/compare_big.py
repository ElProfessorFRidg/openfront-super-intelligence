"""Comparaison APPARIEE de deux sorties eval_big.py (memes specs) : survie, victoires, part de territoire ; McNemar exact bilateral. Usage : compare_big.py REF.json CAND.json"""
import sys, json
from math import comb


def mc(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


def load(f): return {json.dumps(p["spec"], sort_keys=True): p for p in json.load(open(f))["parties"]}


if __name__ == "__main__":
    R, C = load(sys.argv[1]), load(sys.argv[2]); ids = sorted(set(R) & set(C))
    print(f"{len(ids)} parties appariees")
    for key, lab in (("survit", "survie"), ("win", "victoire")):
        cand = sum(1 for i in ids if C[i][key] and not R[i][key]); ref = sum(1 for i in ids if R[i][key] and not C[i][key])
        print(f"{lab}: ref {sum(R[i][key] for i in ids)}/{len(ids)}  cand {sum(C[i][key] for i in ids)}/{len(ids)}  cand-seul {cand} ref-seul {ref}  McNemar p={mc(cand, ref):.4f}")
    import collections
    for nm, D in (("ref", R), ("cand", C)):
        c = collections.Counter(D[i]["end"] for i in ids); t = collections.defaultdict(list)
        for i in ids: t[D[i]["end"]].append(D[i]["tick"])
        print(f"issues {nm}: " + ", ".join(f"{k} {v} (tick moyen {sum(t[k]) / len(t[k]):.0f})" for k, v in sorted(c.items())) + "  [horizon = CENSURE ; loss_winner_other = joueur vivant mais un autre gagne ; survie inclut loss_winner_other]")
    d = [C[i]["part_territoire"] - R[i]["part_territoire"] for i in ids]; print(f"part de territoire cand-ref moyenne {sum(d)/len(d):+.4f}")
