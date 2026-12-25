#!/usr/bin/env python3
"""S3 (docs/PREREGISTRATION_S3.md) : v5 joue les K premieres decisions puis it6 (K = 0, 1, 100, 300), sur cloud-principal, version signee dee251fbeed4. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : s3_coord.py submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import s3_verdict as V
S, V2 = C2.S, C2.V2; OUT = S.ROOT / "reports/s3/bruts"; IDT = S.ROOT / "reports/s3/identite"


def tasks():
    P = V.PLAN; k = P["paquet"]
    return [C2.task(f"s3_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


def ident_tasks():
    """open5:0 doit rejouer it6 seul a l'identique ; fumee de K1 et K100."""
    ag = {"SEUL": V.PLAN["agents"]["K0"], "OPEN0": f"open5:0:{V.CK6}"}
    return [C2.task(f"s3i_{n}_{b}", a, b, s0, 2, 70) for b, s0 in ((20, 99990000), (100, 99990002)) for n, a in ag.items()] + [C2.task(f"s3i_fumee_{n}", V.PLAN["agents"][n], 100, 95500000, 2, 70) for n in ("K1", "K100")]


def submit(ts):
    import subprocess, os, time
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f = pathlib.Path("/home/user/ofsi-worker/s1/s3.submit.json"); f.write_text(json.dumps({"experiment": {"id": "s3_eval", "title": "S3 ablation de l'ouverture : v5 joue K decisions puis it6, bloc 88 M, 270 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(ident_tasks())
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("identite", ident_tasks()), ("s3", tasks())):
            n = collections.Counter()
            for t in ts:
                try: n[S.rec(t["id"])[0]["status"]] += 1
                except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
            print(nom, dict(n))
        return 0
    if c == "ident":
        if S.fetch(ident_tasks(), IDT): return 3
        ok = True; J = lambda n: json.load(open(IDT / f"s3i_{n}.json"))["parties"]
        for b in (20, 100):
            g = [{p["spec"]["_seed"]: [p.get(k) for k in V2.IDENT_KEYS] for p in J(f"{n}_{b}")} for n in ("SEUL", "OPEN0")]; same = g[0] == g[1] and len(g[0]) == 2
            print(b, "OPEN0 contre it6 seul :", "IDENTIQUE" if same else "DIFFERENT"); ok &= same
        for n in ("K1", "K100"): e = [p.get("error") for p in J(f"fumee_{n}")]; ok &= len(e) == 2 and not any(e); print("fumee", n, "sans erreur" if not any(e) else e)
        return 0 if ok else 8
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(tasks(), OUT): return 3
        P = {}
        for t in tasks(): d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": C2.machine(d), "attempts": d.get("attempts")}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
