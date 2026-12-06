"""Resume de perf/bench_ticks.sh : par cas et par voie, mediane et etendue de dec_per_s et engine_ticks_per_s, puis RAPPORT APPARIE a la voie de base
(meme cas, meme repetition = meme partie) : mediane, min, max des rapports. Usage : python perf/bench_ticks_summary.py bench.jsonl [base]"""
import collections, json, statistics, sys


def main(path, base="base"):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    by = collections.defaultdict(dict)
    for r in rows: by[(r["case"], r["rep"])][r["lane"]] = r
    lanes = sorted({r["lane"] for r in rows}, key=lambda l: (l != base, l))
    for case in sorted({r["case"] for r in rows}):
        print(f"== {case}")
        for l in lanes:
            rs = [v[l] for (c, _), v in by.items() if c == case and l in v]
            if not rs: continue
            d = [r["dec_per_s"] for r in rs]; t = [r["engine_ticks_per_s"] for r in rs if r.get("engine_ticks_per_s")]
            pair_d, pair_t, same = [], [], 0
            for (c, rep), v in by.items():
                if c != case or l not in v or base not in v: continue
                pair_d.append(v[l]["dec_per_s"] / v[base]["dec_per_s"])
                if v[l].get("engine_ticks_per_s") and v[base].get("engine_ticks_per_s"): pair_t.append(v[l]["engine_ticks_per_s"] / v[base]["engine_ticks_per_s"])
                same += (v[l]["tick"] == v[base]["tick"] and v[l]["decisions"] == v[base]["decisions"] and v[l]["end"] == v[base]["end"])
            f = lambda xs: f"med {statistics.median(xs):7.2f} [{min(xs):7.2f}, {max(xs):7.2f}]" if xs else "-"
            g = lambda xs: f"x{statistics.median(xs):.3f} [{min(xs):.3f}, {max(xs):.3f}]" if xs else "-"
            print(f"  {l:12s} n={len(rs)}  dec/s {f(d)}  ticks/s {f(t)}" + ("" if l == base else f"  | apparie/base : dec/s {g(pair_d)}  ticks/s {g(pair_t)}  memes fins {same}/{len(pair_d)}"))


if __name__ == "__main__":
    main(sys.argv[1], *(sys.argv[2:3]))
