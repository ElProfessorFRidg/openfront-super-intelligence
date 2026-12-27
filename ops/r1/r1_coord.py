#!/usr/bin/env python3
"""R1 (docs/PREREGISTRATION_R1.md) : v5 (V) contre v5 a reserve augmentee (M, F), cloud-principal, version signee 0eca405c7ed7. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : r1_coord.py submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections, os, subprocess, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import r1_verdict as V
S, V2 = C2.S, C2.V2; OUT = S.ROOT / "reports/r1/bruts"; IDT = S.ROOT / "reports/r1/identite"; REF = S.ROOT / "reports/s2/identite"


def task(*a): t = C2.task(*a); t["version"] = V.PLAN["version"]; return t


def tasks():
    P = V.PLAN; k = P["paquet"]                      # priorite 55 : avant la collecte (30)
    return [task(f"r1_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


def ident_tasks():
    """N (reserve5 aux valeurs d'origine) et V doivent redonner exactement le v5 de reports/s2/identite ; M et F : fumee."""
    return [task(f"r1i_{n}_{b}", ag, b, s0, 2, 70) for b, s0 in ((20, 99990000), (100, 99990002)) for n, ag in (("N", "reserve5:1.3:0.15"), *V.PLAN["agents"].items())]


def submit(ts):
    d = pathlib.Path("/home/user/ofsi-worker/s1"); d.mkdir(exist_ok=True); f = d / "r1.submit.json"
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f.write_text(json.dumps({"experiment": {"id": "r1_eval", "title": "R1 criblage : v5 a reserve de defense augmentee contre v5, bloc 200 M, 270 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(ident_tasks())
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("identite", ident_tasks()), ("r1", tasks())):
            n = collections.Counter()
            for t in ts:
                try: n[S.rec(t["id"])[0]["status"]] += 1
                except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
            print(nom, dict(n))
        return 0
    if c == "ident":
        IDT.mkdir(parents=True, exist_ok=True)
        if S.fetch(ident_tasks(), IDT): return 3
        J = lambda f: {p["spec"]["_seed"]: p for p in json.load(open(f))["parties"]}; key = lambda d: {s: [g.get(k) for k in V2.IDENT_KEYS] for s, g in d.items()}; ok = True
        for b in (20, 100):
            g = {n: J(IDT / f"r1i_{n}_{b}.json") for n in "NVMF"}; ref = key(J(REF / f"s2i_B_{b}.json")); err = any(p.get("error") for d in g.values() for p in d.values())
            n, v = key(g["N"]) == ref, key(g["V"]) == ref; diff = {x: sum(key(g[x])[s] != ref[s] for s in ref) for x in "MF"}
            print(b, "bots : N =", "v5" if n else "DIFFERENT", "; V =", "v5" if v else "DIFFERENT", "; parties changees :", diff, "/", len(ref), "; erreurs :", err); ok &= n and v and not err and len(ref) == 2 and all(diff.values())
        return 0 if ok else 8
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(tasks(), OUT): return 3
        P = {}
        for t in tasks(): d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "worker": C2.machine(d), "attempts": d.get("attempts")}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
