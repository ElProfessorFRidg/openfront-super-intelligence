#!/usr/bin/env python3
"""S4 (docs/PREREGISTRATION_S4.md) : it6 a apparition tiree (E), it6 argmax (R), v5 (V), cloud-principal, version signee dee251fbeed4. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : s4_coord.py submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections, os, subprocess, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import s4_verdict as V
S, V2 = C2.S, C2.V2; OUT = S.ROOT / "reports/s4/bruts"; IDT = S.ROOT / "reports/s4/identite"


def tasks():
    P = V.PLAN; k = P["paquet"]
    return [C2.task(f"s4_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


def ident_tasks():
    """E joue deux fois les memes graines (doit etre identique) et R une fois."""
    A = V.PLAN["agents"]
    return [C2.task(f"s4i_{n}_{b}", ag, b, s0, 2, 70) for b, s0 in ((20, 99990000), (100, 99990002)) for n, ag in (("E1", A["E"]), ("E2", A["E"]), ("R", A["R"]))]


def submit(ts):
    f = pathlib.Path("/home/user/ofsi-worker/s1/s4.submit.json")
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f.write_text(json.dumps({"experiment": {"id": "s4_eval", "title": "S4 apparition tiree par le reseau : it6 contre it6 argmax et v5, bloc 89 M, 540 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(ident_tasks())
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("identite", ident_tasks()), ("s4", tasks())):
            n = collections.Counter()
            for t in ts:
                try: n[S.rec(t["id"])[0]["status"]] += 1
                except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
            print(nom, dict(n))
        return 0
    if c == "ident":
        if S.fetch(ident_tasks(), IDT): return 3
        ok = True; J = lambda n: {p["spec"]["_seed"]: p for p in json.load(open(IDT / f"s4i_{n}.json"))["parties"]}; key = lambda g: [g.get(k) for k in V2.IDENT_KEYS]
        for b in (20, 100):
            a, z, r = (J(f"{n}_{b}") for n in ("E1", "E2", "R")); err = any(p.get("error") for d in (a, z, r) for p in d.values())
            same = len(a) == 2 and all(key(a[s]) == key(z[s]) for s in a); sp = [(d[s].get("spawn") or {}) for d in (a, r) for s in d]; masse = all(x and x["masse"] == x["masse_max"] for x in sp)
            diff = sum(a[s]["integrite"]["spawn_acceptee"]["tile"] != r[s]["integrite"]["spawn_acceptee"]["tile"] for s in a)
            print(b, "E rejouee :", "IDENTIQUE" if same else "DIFFERENTE", "; masse maximale :", masse, "; apparitions E != R :", diff, "/ 2 ; erreurs :", err); ok &= same and masse and not err and diff > 0
        return 0 if ok else 8
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(tasks(), OUT): return 3
        P = {}
        for t in tasks(): d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": C2.machine(d), "attempts": d.get("attempts")}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
