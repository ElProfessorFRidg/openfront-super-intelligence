#!/usr/bin/env python3
"""Telecharge les shards de la collecte DAgger it6 (taches reussies), SHA-256 verifie, reprise possible. Aucune issue affichee. Usage : fetch_it6.py"""
import sys, json, hashlib, pathlib, shutil
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "d2")); import d2bis_coord as D
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/dagger_e2na_it6"; OUT.mkdir(parents=True, exist_ok=True); man = OUT / "manifest.json"; M = json.loads(man.read_text()) if man.exists() else {}
ids = sorted(t["id"] for t in D.api("/api/v1/tasks") if t["id"].startswith("dagger_it6_s") and t["status"] == "succeeded"); bad = 0
for t in ids:
    if t in M: continue
    if shutil.disk_usage(OUT).free < 1.5e9: print("ARRET : moins de 1,5 Go libres"); break
    got = {}
    for a in (D.api(f"/api/v1/tasks/{t}").get("result") or {}).get("artifacts") or []:
        n = pathlib.PurePosixPath(a["name"]).name
        if not n.startswith(("shard_", "meta_")): continue
        D.fetch(a["sha"], OUT / n)
        if hashlib.sha256((OUT / n).read_bytes()).hexdigest() != a["sha"]: (OUT / n).unlink(); bad += 1; continue
        got[n] = a["sha"]
    if any(n.startswith("shard_") for n in got): M[t] = got; man.write_text(json.dumps(M, indent=1))
print(len(ids), "reussies ;", len(M), "telechargees ;", bad, "corrompues ;", sum(f.stat().st_size for f in OUT.glob("*.npz")) / 1e9, "Go")
