#!/usr/bin/env python3
"""C1 (docs/PREREGISTRATION_C1.md) : OPEN contre teacher5, 72 paquets x 2 bras sur le MSI, version signee dee251fbeed4. Usage : c1_coord.py submit | status | paquets | fetch (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s1"))
import s1_coord as S
from ofsi.rl2 import c1_verdict as V
S.EXP = "c1_eval"; OUT = S.ROOT / "reports/c1/bruts"; PACK = 15


def tasks():
    for k0 in range(0, V.PLAN["n"], PACK):
        for arm, ag in V.PLAN["agents"].items(): yield S.task(f"c1_{arm}_p{k0 // PACK:02d}", ag, 20 if k0 < V.PLAN["games"] else 100, V.PLAN["seed0"] + k0, PACK)


def machine(d):
    """Machine qui a rendu la tache (`lease_worker` est vide apres un resultat accepte en retard)."""
    return d.get("lease_worker") or next((e.get("worker_id") for e in d.get("events") or [] if e.get("type") == "task_succeeded"), None)


def paquets():
    """Amendement 1 de C1 : les deux bras d'un paquet doivent venir de la meme machine. Statuts et machines seulement."""
    n, bad = collections.Counter(), []
    for i in range(72):
        w = [machine(d) if d["status"] == "succeeded" else None for d in (S.rec(f"c1_{a}_p{i:02d}")[0] for a in "AB")]
        if None in w: n["incomplet"] += 1
        elif w[0] != w[1]: bad.append((i, w))
        else: n[w[0]] += 1
    print(dict(n), "| machines melangees :", bad); return 8 if bad else 0


def main():
    c = sys.argv[1]; ts = list(tasks()); assert len(ts) == 144 and S.VERSION == V.PLAN["version"]
    if c == "submit":
        import subprocess, os
        import time
        for k in range(0, len(ts), 8):             # lots de 8 (~6 Ko, taille habituelle) : le pare-feu du serveur refuse les 106 Ko d'un seul envoi (403 vide). Arret au premier refus ; deja soumis = doublon ignore.
            f = pathlib.Path("/home/user/ofsi-worker/s1/c1.submit.json"); f.write_text(json.dumps({"experiment": {"id": "c1_eval", "title": "C1 confirmation : OPEN contre v5, NorthAmerica Medium, bloc 86 M, 1 080 paires", "priority": 60}, "tasks": ts[k:k + 8]}))
            r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
            if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return r.returncode or 1
            time.sleep(2)
        print("soumis", len(ts)); return 0
    if c == "status":
        n = collections.Counter()
        for t in ts:
            try: n[S.rec(t["id"])[0]["status"]] += 1
            except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
        print(dict(n)); return 0
    if c == "paquets": return paquets()
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(ts, OUT): return 3
        P = {}
        for t in ts: d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": machine(d), "attempts": d.get("attempts") if not isinstance(d.get("attempts"), list) else len(d["attempts"])}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
