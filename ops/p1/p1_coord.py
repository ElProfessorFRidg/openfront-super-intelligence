#!/usr/bin/env python3
"""P1 (docs/PREREGISTRATION_P1.md) : v5 (V), professeur actuel d'it7 (P), professeur a reserve 0,30 (R), trois bras, meme machine par paquet. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : p1_coord.py submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections, os, subprocess, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import p1_verdict as V
S = C2.S; OUT = S.ROOT / "reports/p1/bruts"; IDT = S.ROOT / "reports/p1/identite"


def task(*a): t = C2.task(*a); t["version"] = V.PLAN["version"]; return t


def tasks():
    P = V.PLAN; k = P["paquet"]                      # priorite 55 : avant la collecte (30)
    return [task(f"p1_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


def ident_tasks():
    """V, P et R sur les 4 graines techniques : V = v5 de S2, P = professeur joue par l'ancien chemin de code (reports/p1/identite/anc_*.json), R doit differer de P."""
    return [task(f"p1i_{n}_{b}", ag, b, s0, 2, 70) for b, s0 in ((20, 99990000), (100, 99990002)) for n, ag in V.PLAN["agents"].items()]


def submit(ts):
    d = pathlib.Path("/home/user/ofsi-worker/s1"); d.mkdir(exist_ok=True); f = d / "p1.submit.json"
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f.write_text(json.dumps({"experiment": {"id": "p1_eval", "title": "P1 : professeur d'it7 a reserve 0,30 contre professeur actuel et v5, bloc 202 M, 900 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(ident_tasks())
    if c == "ident":
        if S.fetch(ident_tasks(), IDT): return 3
        J = lambda f: {p["spec"]["_seed"]: p for p in json.load(open(f))["parties"]}; key = lambda d: {s: [g.get(k) for k in C2.V2.IDENT_KEYS] for s, g in d.items()}; ok = True
        for b in (20, 100):
            g = {n: J(IDT / f"p1i_{n}_{b}.json") for n in "VPR"}; ref = {"V": key(J(S.ROOT / f"reports/s2/identite/s2i_B_{b}.json")), "P": key(J(IDT / f"anc_{b}.json"))}
            err = any(p.get("error") for d in g.values() for p in d.values()); v, p, r = key(g["V"]) == ref["V"], key(g["P"]) == ref["P"], sum(key(g["R"])[s] != ref["P"][s] for s in ref["P"])
            print(b, "bots : V = v5", v, "; P = ancien professeur", p, "; parties changees par R", r, "/ 2 ; erreurs", err); ok &= v and p and not err and len(ref["P"]) == 2 and r > 0
        return 0 if ok else 8
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("identite", ident_tasks()), ("p1", tasks())):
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
