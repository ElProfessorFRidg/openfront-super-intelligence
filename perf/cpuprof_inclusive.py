"""Temps INCLUSIF par fonction (Node --cpu-prof), par fenetre de temps (debut / milieu / fin), restreint aux echantillons DANS les ticks du moteur
(GameRunner.executeNextTick) ou a toute la partie (--all).
Usage : python perf/cpuprof_inclusive.py fichier.cpuprofile [--windows 3] [--top 40] [--all] [--match motif]
Une fonction recursive n'est comptee qu'une fois par echantillon. Les pourcentages sont relatifs au temps CPU echantillonne hors idle (toute la partie),
la colonne « ticks% » donne la part relative au seul temps des ticks. Les lignes NE S'ADDITIONNENT PAS (inclusif, piles imbriquees)."""
import argparse, collections, json


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("prof"); ap.add_argument("--windows", type=int, default=3); ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--all", action="store_true"); ap.add_argument("--match", default=None)
    a = ap.parse_args()
    p = json.load(open(a.prof)); nodes = {n["id"]: n for n in p["nodes"]}
    parent = {c: n["id"] for n in p["nodes"] for c in n.get("children", [])}
    def label(n):
        cf = n["callFrame"]; return f"{cf['functionName'] or '(anon)'} [{(cf['url'].split('/')[-1] or '(native)')}:{cf['lineNumber'] + 1}]"
    samples, deltas = p["samples"], p["timeDeltas"]
    ts, t = [], 0
    for d in deltas: t += d; ts.append(t)
    keep = [(s, d, tt) for s, d, tt in zip(samples, deltas, ts) if nodes[s]["callFrame"]["functionName"] not in ("(idle)", "(program)")]
    T0, T1 = keep[0][2], keep[-1][2]
    memo = {}
    def stack(nid):
        if nid in memo: return memo[nid]
        labs, x, intick = set(), nid, False
        while x is not None:
            n = nodes[x]; cf = n["callFrame"]; labs.add(label(n))
            if cf["functionName"] == "executeNextTick" and cf["url"].endswith("GameRunner.ts"): intick = True
            x = parent.get(x)
        memo[nid] = (labs, intick); return memo[nid]
    nw = a.windows
    inc = [collections.Counter() for _ in range(nw)]; tot = [0] * nw; tick = [0] * nw
    for s, d, tt in keep:
        w = min(nw - 1, int(nw * (tt - T0) / max(1, T1 - T0 + 1))); tot[w] += d
        labs, intick = stack(s)
        if intick: tick[w] += d
        if not (intick or a.all): continue
        for l in labs: inc[w][l] += d
    T = sum(tot); TK = sum(tick); alli = sum(inc, collections.Counter())
    print(f"# {a.prof}\n# CPU hors idle {T / 1e6:.1f} s ; dans les ticks {TK / 1e6:.1f} s ({100 * TK / max(1, T):.1f} %) ; fenetres ticks% : "
          + " ".join(f"{100 * tick[i] / max(1, tot[i]):.1f}" for i in range(nw)))
    print(f"{'total%':>7s} {'ticks%':>7s} " + " ".join(f"{'f' + str(i + 1):>5s}" for i in range(nw)) + "  fonction (inclusif" + ("" if a.all else ", dans les ticks") + ")")
    n = 0
    for k, v in alli.most_common():
        if a.match and a.match not in k: continue
        print(f"{100 * v / T:6.1f}% {100 * v / max(1, TK):6.1f}% " + " ".join(f"{100 * inc[i][k] / max(1, tot[i]):5.1f}" for i in range(nw)) + f"  {k}")
        n += 1
        if n >= a.top: break


if __name__ == "__main__":
    main()
