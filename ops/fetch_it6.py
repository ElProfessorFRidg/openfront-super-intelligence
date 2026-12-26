#!/usr/bin/env python3
"""Telecharge les shards de la collecte DAgger it6 (taches reussies), SHA-256 verifie, reprise possible. Aucune issue affichee. Usage : fetch_it6.py"""
import sys, os, json, hashlib, pathlib, shutil, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "d2")); import d2bis_coord as D
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/dagger_e2na_it6"; OUT.mkdir(parents=True, exist_ok=True); man = OUT / "manifest.json"; M = json.loads(man.read_text()) if man.exists() else {}


def get(sha, dst):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{D.COORD}/api/v1/artifacts/{sha}", headers={"Authorization": "Bearer " + os.environ["OPEN_SI_ADMIN_TOKEN"]}), timeout=120) as r: b = r.read()
            if hashlib.sha256(b).hexdigest() == sha: tmp = dst.with_suffix(".tmp"); tmp.write_bytes(b); os.replace(tmp, dst); return True
        except OSError as e: print(dst.name, "essai", k + 1, type(e).__name__, flush=True)
        time.sleep(2 ** k)
    return False


ids = sorted(t["id"] for t in D.api("/api/v1/tasks") if t["id"].startswith("dagger_it6_s") and t["status"] == "succeeded"); bad = 0
for t in ids:
    if t in M: continue
    if shutil.disk_usage(OUT).free < 1.5e9: print("ARRET : moins de 1,5 Go libres"); break
    got, b0 = {}, bad
    for a in (D.api(f"/api/v1/tasks/{t}").get("result") or {}).get("artifacts") or []:
        n = pathlib.PurePosixPath(a["name"]).name
        if not n.startswith(("shard_", "meta_")): continue
        if not get(a["sha"], OUT / n): bad += 1; continue
        got[n] = a["sha"]
    if bad == b0 and any(n.startswith("shard_") for n in got): M[t] = got; man.write_text(json.dumps(M, indent=1))
print(len(ids), "reussies ;", len(M), "telechargees ;", bad, "corrompues ;", sum(f.stat().st_size for f in OUT.glob("*.npz")) / 1e9, "Go")
