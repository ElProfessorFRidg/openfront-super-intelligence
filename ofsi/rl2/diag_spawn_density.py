"""Densite de NATIONS autour de la tuile d'apparition (lecture seule) : coordonnees des nations du manifeste officiel de la carte (vendor/openfront-engine/resources/maps/<carte>/manifest.json),
distance a la nation la plus proche et nombre de nations a moins de R1/R2 tuiles. Croise avec l'issue (W victoire, D mort, a autre) pour chaque fichier d'evaluation donne,
et pour les apparitions v5 rejouees (reports/diag_morts/spawn_v5/). Indicatif : n petit, les nations ne restent pas a leur point de depart.
Usage : python ofsi/rl2/diag_spawn_density.py"""
import json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]; R1, R2 = 150, 250
BENCH = ["sel_sg_it1_e08_n30", "sel_sg_it1_e05_n30", "sel_spawn_e07_sg_n30", "sel_spawn_latest_sg_n30"]


def nations(m):
    d = json.loads((ROOT / f"vendor/openfront-engine/resources/maps/{m.lower()}/manifest.json").read_text())
    return [(n["name"], n["coordinates"][0], n["coordinates"][1]) for n in d.get("nations", [])]


def dens(m, x, y, cache={}):
    N = cache.setdefault(m, nations(m)); ds = sorted((math.hypot(nx - x, ny - y), nm) for nm, nx, ny in N)
    return {"plus_proche": ds[0][1], "dist_plus_proche": round(ds[0][0]), f"n_{R1}": sum(1 for d, _ in ds if d < R1), f"n_{R2}": sum(1 for d, _ in ds if d < R2)}


def issue(p): return "W" if p.get("win") else ("D" if p.get("end") == "dead" else "a")


def main():
    out = {}
    v5_long = {p["spec"]["_id"]: p for p in json.loads((ROOT / "benchmarks/long_v5_n30.json").read_text())["parties"]}
    for b in BENCH:
        rows = []
        for p in sorted(json.loads((ROOT / f"benchmarks/{b}.json").read_text())["parties"], key=lambda p: p["spec"]["_id"]):
            sp = p.get("spawn") or {}
            if "x" not in sp: continue
            rows.append({"id": p["spec"]["_id"], "carte": p["spec"]["map"], "bots": p["spec"]["bots"], "x": sp["x"], "y": sp["y"], "issue": issue(p), **dens(p["spec"]["map"], sp["x"], sp["y"])})
        out[b] = rows
    rows = []
    for f in sorted((ROOT / "reports/diag_morts/spawn_v5").glob("v5_*_spawn.json")):
        d = json.loads(f.read_text()); sp = (d.get("integrite") or {}).get("spawn_acceptee"); i = d["spec"]["_id"]
        if sp: rows.append({"id": i, "carte": d["spec"]["map"], "bots": d["spec"]["bots"], "x": sp["x"], "y": sp["y"], "issue": issue(v5_long[i]), **dens(d["spec"]["map"], sp["x"], sp["y"])})
    out["long_v5_n30 (apparitions rejouees)"] = sorted(rows, key=lambda r: r["id"])
    (ROOT / "reports/diag_morts/spawn_density.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for b, rows in out.items():
        print("==", b)
        for m in ("Europe", "NorthAmerica", "Asia"):
            R = [r for r in rows if r["carte"] == m]
            if not R: continue
            print(f"  {m:13s}", " ".join(f"{r['id']}:{r['issue']}[{r['dist_plus_proche']},{r[f'n_{R1}']},{r[f'n_{R2}']}]{r['plus_proche'][:8]}" for r in R))
            for k in ("D", "W", "a"):
                S = [r for r in R if r["issue"] == k]
                if S: print(f"     {k}: n={len(S)} n_{R2} moyen={sum(r[f'n_{R2}'] for r in S) / len(S):.1f} dist moyenne={sum(r['dist_plus_proche'] for r in S) / len(S):.0f}")


if __name__ == "__main__":
    main()
