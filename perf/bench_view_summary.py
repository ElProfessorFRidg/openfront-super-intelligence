"""Resume de perf/bench_view.sh : dec/s par cas et par voie (mediane [min-max] sur les parties), rapports all/ref et str060/ref, et passage a l'echelle.
Usage : python perf/bench_view_summary.py OUT"""
import json, pathlib, statistics, sys, collections

out = pathlib.Path(sys.argv[1])
for tag in sorted({f.stem.split("_")[1] for f in out.glob("bench_h*_*.jsonl")}, key=lambda s: int(s[1:])):
    rows = collections.defaultdict(lambda: collections.defaultdict(list))
    for lane in ("ref", "str060", "all"):
        f = out / f"bench_{tag}_{lane}.jsonl"
        if not f.exists(): continue
        for l in f.read_text().splitlines():
            d = json.loads(l)
            if "dec_per_s" in d: rows[d["case"]][lane].append(d["dec_per_s"])
    print(f"\n### horizon {tag[1:]} decisions (dec/s : mediane [min-max] sur les parties)")
    print(f"| cas | ref | STR-060 | toutes (OFSI_FAST=1) | STR-060/ref | toutes/ref |\n|---|---|---|---|---|---|")
    for c, r in rows.items():
        fmt = lambda v: f"{statistics.median(v):.2f} [{min(v):.2f}-{max(v):.2f}]" if v else "-"
        m = {k: statistics.median(v) for k, v in r.items() if v}
        pr = lambda k: "/".join(f"{a / b:.2f}" for a, b in zip(r[k], r["ref"]))          # rapports APPARIES par partie (meme graine)
        print(f"| {c} | {fmt(r['ref'])} | {fmt(r['str060'])} | {fmt(r['all'])} | {m.get('str060', 0) / m['ref']:.3f} ({pr('str060')}) | {m.get('all', 0) / m['ref']:.3f} ({pr('all')}) |")
for lane in ("ref", "str060", "all"):
    f = out / f"scaling_{lane}.jsonl"
    if f.exists(): print(f"\nscaling {lane}: " + " ; ".join(l for l in f.read_text().splitlines()))
