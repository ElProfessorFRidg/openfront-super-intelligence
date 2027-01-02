"""Resume des sorties de perf/diff_engine.py (un repertoire de .jsonl) : par cas, identite, longueur, fin, couverture (nucleaire, navires de guerre, irradiation), compteurs boat.
Usage : python perf/identity_summary.py DIR"""
import json, pathlib, sys

KEEP = ("Atom Bomb", "Hydrogen Bomb", "MIRV", "MIRV Warhead", "Warship", "SAMMissile", "Missile Silo", "SAM Launcher", "Train")
for f in sorted(pathlib.Path(sys.argv[1]).glob("*.jsonl")):
    for l in f.read_text().splitlines():
        d = json.loads(l)
        if "selftest" in d: print(f"{f.name}: selftest {d['selftest']}")
        if "case" not in d or "inject" in d: continue
        c = d.get("coverage", {}); u = c.get("units_max", {}); es = (d.get("fast_info") or {}).get("end_stats")
        print(f"{f.name[:24]:24s} {d['case']:20s} {d['seed']:8s} dec={d.get('decisions')} tick={d.get('tick')} fin={d.get('end')} IDENTIQUE={d['identical']}"
              f" div={d.get('first_divergence')} max={ {k: u[k] for k in KEEP if k in u} } irradie={c.get('fallout_tiles_end')} eau_v={c.get('waterVersion')} boat={es}")
