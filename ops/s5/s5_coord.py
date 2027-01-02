#!/usr/bin/env python3
"""S5 (docs/PREREGISTRATION_S5.md) : v5 (V), OPEN (O), OPEN a reserve des 300 (G300) ou 600 (G600), quatre bras, MSI. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : s5_coord.py submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)"""
import sys, json, pathlib, collections, os, subprocess, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import s5_verdict as V
S = C2.S; OUT = S.ROOT / "reports/s5/bruts"; IDT = S.ROOT / "reports/s5/identite"; VERSION = "41401a317d14"; JAMAIS = f"openres5:300:0.30:999999:{V.CK}"


def task(*a): t = S.task(*a); t["version"] = VERSION; return t          # placement MSI pose par s1_coord


def tasks():
    P = V.PLAN; k = P["paquet"]                      # priorite 45 : avant la collecte it7 (30)
    return [task(f"s5_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 45) for i in range(V.NP) for a, ag in P["agents"].items()]


def ident_tasks():
    A = V.PLAN["agents"]
    return [task("s5i_V_20", A["V"], 20, 99990000, 2, 70), task("s5i_V_100", A["V"], 100, 99990002, 2, 70)] + [task(f"s5i_{n}_f", ag, 100, 95500000, 2, 70) for n, ag in {**{k: A[k] for k in ("O", "G300", "G600")}, "JAMAIS": JAMAIS}.items()]


def submit(ts):
    d = pathlib.Path("/home/user/ofsi-worker/s1"); d.mkdir(exist_ok=True); f = d / "s5.submit.json"
    for k in range(0, len(ts), 8):                   # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f.write_text(json.dumps({"experiment": {"id": "s5_eval", "title": "S5 criblage : OPEN a reserve de troupes contre v5 et OPEN, bloc 203 M, 540 graines", "priority": 45}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def main():
    c = sys.argv[1]
    if c == "submit-ident": return submit(ident_tasks())
    if c == "ident":
        if S.fetch(ident_tasks(), IDT): return 3
        D = lambda f: json.load(open(f))["parties"]; K = lambda ps: {p["spec"]["_seed"]: [p.get(k) for k in C2.V2.IDENT_KEYS] for p in ps}; n = lambda x: D(IDT / f"s5i_{x}.json"); old = lambda x: K(D(S.ROOT / f"reports/s1/identite/s1i_{x}.json"))
        err = [p.get("error") for x in ("V_20", "V_100", "O_f", "G300_f", "G600_f", "JAMAIS_f") for p in n(x) if p.get("error")]
        r = {"V = v5 de S1 (MSI)": K(n("V_20")) == old("B_20") and K(n("V_100")) == old("B_100"), "O = OPEN de S1 (MSI)": K(n("O_f")) == old("fumee_OPEN"), "reserve jamais active = O": K(n("JAMAIS_f")) == K(n("O_f")),
             "G300 modifie des ordres": sum(p["agent_diag"]["ecretes"] + p["agent_diag"]["retires"] for p in n("G300_f")) > 0, "aucune erreur": not err}
        for k, v in r.items(): print(k, ":", v)
        return 0 if all(r.values()) else 8
    if c == "submit": return submit(tasks())
    if c == "status":
        for nom, ts in (("identite", ident_tasks()), ("s5", tasks())):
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
        for t in tasks(): d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": C2.machine(d), "attempts": d.get("attempts")}
        (OUT.parent / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
