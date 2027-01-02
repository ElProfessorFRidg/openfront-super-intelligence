#!/usr/bin/env python3
"""Telecharge les collectes dagger_it7 terminees (ancien professeur, reserve 0,15), verifie chaque sha256, re-etiquette a reserve 0,30 (relabel_reserve.relabel, valide sur les graines 1201 et 1350) et ecrit data/it7_reserve30/shard_*.npz.
Reprise possible (fragments deja ecrits sautes). Manifeste : reports/it7r/manifeste.json (sha d'origine, sha obtenu, decisions, etiquettes modifiees). Aucune donnee d'origine modifiee. Jeton : OPEN_SI_ADMIN_TOKEN, jamais affiche."""
import os, sys, io, json, time, hashlib, pathlib, urllib.request, concurrent.futures as cf
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); from ofsi.rl2 import relabel_reserve as R; import numpy as np
U = "https://ofsi.57.128.183.60.sslip.io/api/v1"; OUT = ROOT / "data/it7_reserve30"; MAN = ROOT / "reports/it7r/manifeste.json"; OUT.mkdir(parents=True, exist_ok=True)


def get(p):
    for k in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(U + p, headers={"Authorization": "Bearer " + os.environ["OPEN_SI_ADMIN_TOKEN"]}), timeout=180).read()
        except Exception as e:
            if k == 5: raise
            time.sleep(3 * 2 ** k)


def one(tid):
    d = json.loads(get("/tasks/" + tid)); d = d.get("task", d); rows = []
    for a in d["result"]["artifacts"]:
        if not a["name"].startswith("shard_"): continue
        b = get("/artifacts/" + a["sha"]); assert hashlib.sha256(b).hexdigest() == a["sha"], a["name"]
        z = np.load(io.BytesIO(b)); D = {k: z[k] for k in z.files}; ty, pt, pa, fr, ch = R.relabel(D); diff = (ty != D["types"]).any(1) | (pt != D["ptrs"]).any(1) | (np.abs(fr - D["frac"]) > 1e-6).any(1)
        D.update(types=ty.astype(D["types"].dtype), ptrs=pt.astype(D["ptrs"].dtype), params=pa.astype(D["params"].dtype), frac=fr.astype(D["frac"].dtype)); f = OUT / a["name"]; t = f.with_suffix(".tmp"); 
        with open(t, "wb") as h: np.savez_compressed(h, **D)
        t.replace(f); rows.append({"fichier": a["name"], "tache": tid, "sha_origine": a["sha"], "sha": hashlib.sha256(f.read_bytes()).hexdigest(), "decisions": len(ty), "modifiees": int(diff.sum())})
    return rows


def main():
    M = json.loads(MAN.read_text()) if MAN.exists() else []; fait = {m["tache"] for m in M}
    T = sorted(t["id"] for t in json.loads(get("/tasks?limit=100000")) if t["id"].startswith("dagger_it7_s") and t["status"] == "succeeded"); print(len(T), "taches,", len(fait), "deja faites", flush=True)
    with cf.ProcessPoolExecutor(2) as ex:
        for i, r in enumerate(ex.map(one, [t for t in T if t not in fait])):
            M += r; tmp = MAN.with_suffix(".tmp"); tmp.write_text(json.dumps(M, indent=0)); tmp.replace(MAN)
            if i % 20 == 0: print(i, sum(m["decisions"] for m in M), flush=True)
    n = sum(m["decisions"] for m in M); print("FINI", len({m["tache"] for m in M}), "taches", len(M), "fragments", n, "decisions", round(100 * sum(m["modifiees"] for m in M) / n, 2), "% modifiees")


if __name__ == "__main__": main()
