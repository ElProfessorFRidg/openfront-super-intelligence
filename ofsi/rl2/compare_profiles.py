"""Comparaison APPARIEE de professeurs (memes parties par _id) : survie, victoire (McNemar exact), territoire (difference moyenne, bootstrap par partie), + compteurs de modules (proposees/selectionnees/ecartees, ledger).
Usage : python ofsi/rl2/compare_profiles.py --ref benchmarks/deaths_teacher_v2.json --cand benchmarks/t4prof_defender.json ..."""
import sys, json, argparse, pathlib, random
from math import comb
import statistics as S


def L(f): return {p["spec"]["_id"]: p for p in json.load(open(f))["parties"] if "spec" in p and "error" not in p}


def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ref", required=True); ap.add_argument("--cand", nargs="+", required=True); a = ap.parse_args(); R = L(a.ref); rng = random.Random(0)
    for f in a.cand:
        C = L(f); ks = sorted(set(R) & set(C)); out = [f"{pathlib.Path(f).stem}: n={len(ks)}"]
        for key, lab in (("survit", "survie"), ("win", "victoire")):
            b = sum(1 for k in ks if C[k][key] and not R[k][key]); c = sum(1 for k in ks if R[k][key] and not C[k][key])
            out.append(f"{lab} ref {sum(bool(R[k][key]) for k in ks)} cand {sum(bool(C[k][key]) for k in ks)} (cand seul {b}, ref seul {c}, p={mcnemar(b, c):.3f})")
        d = [C[k]["part_territoire"] - R[k]["part_territoire"] for k in ks]; bs = sorted(S.mean(rng.choices(d, k=len(d))) for _ in range(2000))
        out.append(f"territoire diff moy {S.mean(d):+.3f} IC95 [{bs[50]:+.3f} ; {bs[1949]:+.3f}]")
        prop, sel = {}, {}
        for p in C.values():
            for k, v in (p.get("proposees") or {}).items(): prop[k] = prop.get(k, 0) + v
            for k, v in (p.get("selectionnees_v4") or {}).items(): sel[k] = sel.get(k, 0) + v
        out.append(f"modules proposees {prop} | selectionnees {sel}"); print(" | ".join(out))


if __name__ == "__main__":
    main()
