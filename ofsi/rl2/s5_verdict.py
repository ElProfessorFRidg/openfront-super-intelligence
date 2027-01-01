"""Verdict S5 (CRIBLAGE, docs/PREREGISTRATION_S5.md) : OPEN (v5 300 decisions puis it5) avec reserve de troupes imposee aux ordres du reseau des la decision 300 (G300) ou 600 (G600),
contre v5 (V) et OPEN (O). 540 graines du bloc 203 M. Ne prouve jamais une superiorite : choisit au plus un candidat a confirmer.
Usage : s5_verdict.py --plan | --selftest | --bruts reports/s5/bruts --prov reports/s5/provenance.json --version <version signee> --out reports/s5/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

CK, Refus, BASE = S.CK, S.Refus, S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "horizon", "profil", "checkpoint_sha256")}, "schema": "ofsi-prereg-s5-1", "document": "docs/PREREGISTRATION_S5.md", "seed0": 203000000, "games": 270, "n": 540, "paquet": 15,
        "agents": {"V": "teacher5", "O": f"open5:300:{CK}", "G300": f"openres5:300:0.30:300:{CK}", "G600": f"openres5:300:0.30:600:{CK}"}, "candidats": ["G300", "G600"],
        "prometteur": {"survie_vs_v5_min_pts": -2.0, "victoires_vs_v5_min_pts": 4.0}, "abandon": {"survie_vs_open_sous_pts": 1.0, "victoires_vs_v5_sous_pts": 0.0},
        "choix": "parmi les PROMETTEUR : plus grande somme survie + victoires (ecarts contre v5), puis plus de survie, puis G600"}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]; KEYS = (("survie", "survit"), ("victoires", "win"))


def with_plan(f, *a):
    old = S.PLAN; S.PLAN = PLAN
    try: return f(*a)
    finally: S.PLAN = old


def load(a, docs): return with_plan(S.load, a, docs)


def check_prov(p, version):
    """Version signee, checkpoint et machine : les quatre bras d'un paquet viennent de la meme machine."""
    if set(p) != {f"s5_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != version: raise Refus(f"{t} : version {r['version']}")
        if t.split("_")[1] != "V" and PLAN["checkpoint_sha256"] not in r["inputs_sha256"]: raise Refus(f"{t} : checkpoint hors plan")
    for i in range(NP):
        w = {p[f"s5_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def decide(r):
    p, q, e = PLAN["prometteur"], PLAN["abandon"], 1e-9
    if r["survie_vs_open"]["diff_pts"] < q["survie_vs_open_sous_pts"] - e or r["victoires_vs_v5"]["diff_pts"] < q["victoires_vs_v5_sous_pts"] - e: return "ABANDON"
    return "PROMETTEUR" if r["survie_vs_v5"]["diff_pts"] >= p["survie_vs_v5_min_pts"] - e and r["victoires_vs_v5"]["diff_pts"] >= p["victoires_vs_v5_min_pts"] - e else "AMBIGU"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus("adaptateur different ou inconnu")
    W = with_plan(S.seeds); res = {}
    for c in PLAN["candidats"]:
        r = {f"{k}_vs_{n}": S.pair(arms[c], arms[b], key) for b, n in (("V", "v5"), ("O", "open")) for k, key in KEYS}; r["decision"] = decide(r)
        r["cellules"] = {str(b): {f"{k}_vs_{n}": S.pair(arms[c], arms[y], key, lambda s: W[s] == b)["diff_pts"] for y, n in (("V", "v5"), ("O", "open")) for k, key in KEYS} for b in PLAN["bots"]}
        res[c] = r
    for a in ("O", "G300", "G600"):
        d = [g.get("agent_diag") or {} for g in arms[a].values()]; s = {k: sum(x.get(k, 0) for x in d) for k in ("decisions", "v5", "ordres_troupes", "ecretes", "retires")}
        if a == "O": ref = s
        else: res[a]["diag"] = s
    ok = [c for c in PLAN["candidats"] if res[c]["decision"] == "PROMETTEUR"]; sc = lambda c: (round(res[c]["survie_vs_v5"]["diff_pts"] + res[c]["victoires_vs_v5"]["diff_pts"], 3), res[c]["survie_vs_v5"]["diff_pts"], c == "G600")
    return {"plan_sha256": PLAN_SHA256, "type": "CRIBLAGE (jamais une preuve de superiorite)", "candidats": res, "a_confirmer": max(ok, key=sc) if ok else None, "open_vs_v5": {k: S.pair(arms["O"], arms["V"], key) for k, key in KEYS}, "diag_open": ref,
            "totaux": {a: {k: sum(bool(g[key]) for g in v.values()) for k, key in KEYS} for a, v in arms.items()}}


def selftest():
    W = with_plan(S.seeds)
    def arm(a, fs, fw): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": PLAN["map"], "difficulty": PLAN["difficulty"]}, "survit": fs(i), "win": fw(i), "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    haut, bas, w4, w3 = (lambda i: i % 7 != 0), (lambda i: i % 3 != 0), (lambda i: i % 4 == 1), (lambda i: i % 3 == 1)
    D = {"V": arm("V", haut, w4), "O": arm("O", bas, w3), "G300": arm("G300", bas, w3), "G600": arm("G600", haut, w3)}; v = verdict({a: load(a, [d]) for a, d in D.items()})
    am = verdict({a: load(a, [d]) for a, d in {**D, "G300": arm("G300", haut, w4)}.items()})
    P = {f"s5_{a}_p{i:02d}": {"version": "x", "worker": "w", "inputs_sha256": [PLAN["checkpoint_sha256"]]} for a in ARMS for i in range(NP)}; check_prov(P, "x")
    def refuse(f):
        try: f(); return False
        except Refus: return True
    def prov(**k): q = copy.deepcopy(P); q["s5_G300_p03"].update(k); return refuse(lambda: check_prov(q, "x"))
    def coupe(): d = copy.deepcopy(D["V"]); d["parties"].pop(); return refuse(lambda: load("V", [d]))
    ok = {"abandon": v["candidats"]["G300"]["decision"] == "ABANDON", "prometteur": v["candidats"]["G600"]["decision"] == "PROMETTEUR" and v["a_confirmer"] == "G600", "ambigu": am["candidats"]["G300"]["decision"] == "AMBIGU", "s1_intact": S.PLAN is BASE,
          "refus_machine": prov(worker="z"), "refus_version": prov(version="z"), "refus_ckpt": prov(inputs_sha256=[]), "refus_manquante": coupe()}
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    for x in ("bruts", "prov", "version", "out"): ap.add_argument("--" + x)
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.selftest: return selftest()
    try: check_prov(json.load(open(a.prov)), a.version); v = verdict({k: load(k, [json.loads((pathlib.Path(a.bruts) / f"s5_{k}_p{i:02d}.json").read_text()) for i in range(NP)]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
