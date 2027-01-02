#!/usr/bin/env python3
"""S2 (docs/PREREGISTRATION_S2.md) : it5, v5, it6 et OPEN6 sur cloud-principal, version signee dee251fbeed4. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : s2_coord.py submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, os, json, pathlib, collections, subprocess, time
os.environ["OPEN_SI_ADMIN_TOKEN"] = pathlib.Path("/root/.ofsi_admin_token").read_text().strip()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s1"))
import s1_coord as S
from ofsi.rl2 import s2_verdict as V, d2bis_verdict as V2
CLOUD = S.D.MACHINES["cloud"]; OUT = S.ROOT / "reports/s2/bruts"; IDT = S.ROOT / "reports/s2/identite"
IT6 = [{"sha": V.PLAN["checkpoints_sha256"]["it6"], "path": V.CK6}, {"sha": "839c2aa818f030cb893cc8b0d166db3a7b7009fddcdd410253ebc3d73911e7b7", "path": V.CK6 + ".sha256"}]


def task(tid, agent, bots, seed0, n, prio):
    t = S.task(tid, agent, bots, seed0, n, prio); t["placement"] = {"workers": [CLOUD]}
    if V.CK6 in agent: t["inputs"] = [dict(i) for i in IT6]
    return t


def tasks():
    P = V.PLAN; k = P["paquet"]                      # priorite 55 : apres C1 (60), avant la collecte (30)
    return [task(f"s2_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


REF = {"A": "A", "B": "B", "OPENTOUJOURS": "B"}      # bras local D2bis (cloud) attendu identique
def ident_tasks():
    ag = {"A": V.PLAN["agents"]["A"], "B": "teacher5", "OPENTOUJOURS": f"open5:999999:{V.CK5}"}
    return [task(f"s2i_{n}_{b}", a, b, s0, 2, 70) for b, s0 in ((20, 99990000), (100, 99990002)) for n, a in ag.items()] + [task(f"s2i_fumee_{n}", V.PLAN["agents"][n], 100, 95500000, 2, 70) for n in ("IT6", "OPEN6")]


def machine(d):
    """Machine qui a rendu la tache : `lease_worker` est vide apres un resultat accepte en retard, l'evenement `task_succeeded` la garde."""
    return d.get("lease_worker") or next((e.get("worker_id") for e in d.get("events") or [] if e.get("type") == "task_succeeded"), None)


def submit(ts):
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f = pathlib.Path("/home/user/ofsi-worker/s1/s2.submit.json"); f.write_text(json.dumps({"experiment": {"id": "s2_eval", "title": "S2 criblage : it6 et OPEN6 contre v5 et it5, bloc 87 M, 270 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(ident_tasks())
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("identite", ident_tasks()), ("s2", tasks())):
            n = collections.Counter()
            for t in ts:
                try: n[S.rec(t["id"])[0]["status"]] += 1
                except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
            print(nom, dict(n))
        return 0
    if c == "ident":
        if S.fetch(ident_tasks(), IDT): return 3
        ok = True
        for b in (20, 100):
            for n, ref in REF.items():
                X, Y = json.load(open(IDT / f"s2i_{n}_{b}.json")), json.load(open(S.ROOT / f"reports/d2bis/identite/d2b_ident{b}_{ref}_local.json"))
                g = [{p["spec"]["_seed"]: [p.get(k) for k in V2.IDENT_KEYS] for p in Z["parties"]} for Z in (X, Y)]; same = g[0] == g[1] and len(g[0]) == 2
                print(b, n, "IDENTIQUE" if same else "DIFFERENT"); ok &= same
        for n in ("IT6", "OPEN6"): e = [p.get("error") for p in json.load(open(IDT / f"s2i_fumee_{n}.json"))["parties"]]; ok &= len(e) == 2 and not any(e); print("fumee", n, "sans erreur" if not any(e) else e)
        return 0 if ok else 8
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True)
        if S.fetch(tasks(), OUT): return 3
        P = {}
        for t in tasks(): d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": machine(d), "attempts": d.get("attempts")}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
