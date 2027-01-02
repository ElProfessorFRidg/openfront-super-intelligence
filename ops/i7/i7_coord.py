#!/usr/bin/env python3
"""I7 (docs/PREREGISTRATION_I7.md) : v5 (V), it6 (A), it7 (N), apparition tiree, meme machine par paquet, version signee bdb0513eedae. Jeton lu dans /root/.ofsi_admin_token, jamais affiche.
Usage : i7_coord.py hote | submit-ident | ident | submit | status | fetch   (statuts seulement : aucune issue affichee)
Ordre : checkpoint.json commite, upload du reseau, submit-ident, ident (ecrit identite/resultat.json), submit. `submit` refuse sans ces etapes ou si l'hote a change depuis l'identite."""
import sys, json, hashlib, pathlib, collections, os, subprocess, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "s2"))
import s2_coord as C2
from ofsi.rl2 import i7_verdict as V
S = C2.S; R = S.ROOT / "reports/i7"; OUT, IDT, CKJ, HOTE = R / "bruts", R / "identite", R / "checkpoint.json", R / "hote.jsonl"
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def hote():
    """Processeur et heure de demarrage du cloud (lecon de P1)."""
    c = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")); b = next(int(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime"))
    return {"cpu": c, "demarrage": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(b)), "btime": b}


def meme_hote(a, b): return a["cpu"] == b["cpu"] and abs(a["btime"] - b["btime"]) <= 5     # btime peut bouger d'une seconde ou deux


def note_hote():
    R.mkdir(parents=True, exist_ok=True); h = hote(); L = [json.loads(x) for x in open(HOTE)] if HOTE.exists() else []; chg = bool(L) and not meme_hote(L[-1], h)
    with open(HOTE, "a") as f: f.write(json.dumps({"vu": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **h, "change": chg}) + "\n")
    print("hote", h["cpu"], h["demarrage"], "CHANGE : refaire l'identite, signaler les paquets a cheval" if chg else "inchange"); return chg


def reseau():
    """Entrees du reseau it7 ; refuse si checkpoint.json n'est pas commite ou ne correspond pas au fichier."""
    d = json.loads(CKJ.read_text()); f = S.ROOT / V.CK7; rel = str(CKJ.relative_to(S.ROOT))
    assert subprocess.run(["git", "-C", str(S.ROOT), "show", f"HEAD:{rel}"], capture_output=True, text=True).stdout == CKJ.read_text(), "checkpoint.json non commite"
    assert sha(f) == d["sha256"] and sha(f"{f}.sha256") == d["sha256_fichier"], "reseau local different de checkpoint.json"
    return [{"sha": d["sha256"], "path": V.CK7}, {"sha": d["sha256_fichier"], "path": V.CK7 + ".sha256"}]


def task(net, *a):
    t = C2.task(*a); t["version"] = V.PLAN["version"]                                       # C2 : cloud-principal seul, entrees d'it6 pour A
    if V.CK7 in a[1]: t["inputs"] = [dict(i) for i in net]
    return t


def tasks(net):
    P = V.PLAN; k = P["paquet"]                                                             # priorite 55 : avant la collecte (30)
    return [task(net, f"i7_{a}_p{i:02d}", ag, 20 if i * k < P["games"] else 100, P["seed0"] + i * k, k, 55) for i in range(V.NP) for a, ag in P["agents"].items()]


def ident_tasks(net):
    A = V.PLAN["agents"]; return [task(net, f"i7i_{n}_{b}", A[n[0]], b, s0, 2, 70) for b, s0 in ((20, 99990000), (100, 99990002)) for n in ("V", "A", "N1", "N2")]


def submit(ts):
    d = pathlib.Path("/home/user/ofsi-worker/s1"); d.mkdir(exist_ok=True); f = d / "i7.submit.json"
    for k in range(0, len(ts), 8):                                                          # lots de 8 : le pare-feu refuse les gros envois ; arret au premier refus
        f.write_text(json.dumps({"experiment": {"id": "i7_eval", "title": "I7 : reseau it7 contre v5 et it6, bloc 204 M, 900 graines", "priority": 55}, "tasks": ts[k:k + 8]}))
        r = subprocess.run([sys.executable, str(S.D.RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=S.D.COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True)
        if r.returncode or "HTTP" in r.stdout + r.stderr: print("ARRET au lot", k // 8, r.stdout[-300:], r.stderr[-300:]); return 1
        time.sleep(2)
    print("soumis", len(ts)); return 0


def ident(net):
    if S.fetch(ident_tasks(net), IDT): return 3
    def J(f, tuile=True):
        return {p["spec"]["_seed"]: [p.get(k) for k in C2.V2.IDENT_KEYS] + ([p["integrite"]["spawn_acceptee"]["tile"]] if tuile else []) for p in json.load(open(f))["parties"]}
    res, ok = {}, True
    for b in (20, 100):
        f = {n: IDT / f"i7i_{n}_{b}.json" for n in ("V", "A", "N1", "N2")}; err = any(p.get("error") for x in f.values() for p in json.load(open(x))["parties"])
        r = {"V = P1": J(f["V"]) == J(S.ROOT / f"reports/p1/identite/p1i_V_{b}.json"), "A = S4 bras E": J(f["A"]) == J(S.ROOT / f"reports/s4/identite/s4i_E1_{b}.json"), "N rejoue identique": J(f["N1"]) == J(f["N2"]),
             "N different de A": J(f["N1"]) != J(f["A"]), "2 graines": all(len(J(x)) == 2 for x in f.values()), "sans erreur": not err}
        print(b, "bots", r); res[str(b)] = r; ok &= all(r.values())
    (IDT / "resultat.json").write_text(json.dumps({"ok": ok, "hote": hote(), "reseau": net[0]["sha"], "detail": res}, indent=1, ensure_ascii=False)); return 0 if ok else 8


def main():
    c = sys.argv[1]
    if c == "hote": note_hote(); return 0
    net = reseau(); note_hote(); IDT.mkdir(parents=True, exist_ok=True)
    if c == "submit-ident": return submit(ident_tasks(net))
    if c == "ident": return ident(net)
    if c == "submit":
        i = json.loads((IDT / "resultat.json").read_text())
        if not i["ok"] or i["reseau"] != net[0]["sha"] or not meme_hote(i["hote"], hote()): print("REFUS : identite absente, ratee, autre reseau ou autre hote"); return 7
        return submit(tasks(net))
    if c == "status":
        for nom, ts in (("identite", ident_tasks(net)), ("i7", tasks(net))):
            n = collections.Counter()
            for t in ts:
                try: n[S.rec(t["id"])[0]["status"]] += 1
                except Exception as e: n[f"absente ({getattr(e, 'code', type(e).__name__)})"] += 1
            print(nom, dict(n))
        return 0
    if c == "fetch":
        OUT.mkdir(parents=True, exist_ok=True); ts = tasks(net)
        if S.fetch(ts, OUT): return 3
        P = {}
        for t in ts: d = S.rec(t["id"])[0]; P[t["id"]] = {"version": d.get("version"), "inputs_sha256": [i.get("sha256") or i.get("sha") for i in d.get("inputs") or []], "worker": C2.machine(d), "attempts": d.get("attempts")}
        (R / "provenance.json").write_text(json.dumps(P, indent=1)); return 0


if __name__ == "__main__": sys.exit(main())
