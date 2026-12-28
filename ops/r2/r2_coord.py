#!/usr/bin/env python3
"""R2 (docs/PREREGISTRATION_R2.md) : confirmation, v5 (V) contre v5 a plancher de reserve double (F), cloud-principal, version signee 0eca405c7ed7. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : r2_coord.py submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections, os, subprocess, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import r2_verdict as V
S = C2.S; OUT = S.ROOT / "reports/r2/bruts"


def task(*a): t = C2.task(*a); t["version"] = V.PLAN["version"]; return t


def tasks():
    P = V.PLAN; k = P["paquet"]                      # priorite 55 : avant la collecte (30)
    return [task(f"r2_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


def submit(ts):
    d = pathlib.Path("/home/user/ofsi-worker/s1"); d.mkdir(exist_ok=True); f = d / "r2.submit.json"
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f.write_text(json.dumps({"experiment": {"id": "r2_eval", "title": "R2 confirmation : v5 a plancher de reserve double contre v5, bloc 201 M, 1 260 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("r2", tasks()),):
            n = collections.Counter()
            for t in ts:
                try: n[S.rec(t["id"])[0]["status"]] += 1
                except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
            print(nom, dict(n))
        return 0
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(tasks(), OUT): return 3
        P = {}
        for t in tasks(): d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "worker": C2.machine(d), "attempts": d.get("attempts")}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
