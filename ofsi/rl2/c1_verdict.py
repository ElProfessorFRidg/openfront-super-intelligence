"""Verdict C1 (CONFIRMATION, docs/PREREGISTRATION_C1.md) : OPEN (v5 300 decisions puis it5) contre teacher5, 1 080 graines du bloc 86 M. Plan fige, empreinte PLAN_SHA256.
Usage : c1_verdict.py --plan | --selftest | --a open*.json --b v5*.json --prov provenance.json --out reports/c1/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

CK = S.CK
PLAN = {
    "schema": "ofsi-prereg-c1-1", "document": "docs/PREREGISTRATION_C1.md", "seed0": 86000000, "map": "NorthAmerica", "bots": [20, 100], "difficulty": "Medium", "games": 540, "n": 1080, "horizon": 2500,
    "profil": S.PLAN["profil"], "checkpoint_sha256": S.PLAN["checkpoint_sha256"], "version": "dee251fbeed4", "agents": {"A": f"open5:300:{CK}", "B": "teacher5"},
    "primaire": "victoires, McNemar exact bilateral", "alpha": 0.05, "secondaire": "survie, McNemar exact bilateral", "alpha_survie": 0.05,
    "regle": {"OPEN_BAT_V5": "victoires p < 0,05 en faveur d'OPEN ET survie non significativement pire", "VICTOIRES_MAIS_SURVIE_PIRE": "victoires p < 0,05 en faveur d'OPEN ET survie p < 0,05 en defaveur", "OPEN_PIRE": "victoires p < 0,05 en faveur de v5", "NON_CONCLUANT": "sinon"},
}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
Refus = S.Refus


def load(arm, docs):
    """Chargeur de S1 (memes refus : agent, horizon, profil, erreur, graine hors plan, double, absente) avec le plan C1."""
    old = S.PLAN; S.PLAN = PLAN
    try: return S.load(arm, docs)
    finally: S.PLAN = old


def seeds():
    old = S.PLAN; S.PLAN = PLAN
    try: return S.seeds()
    finally: S.PLAN = old


def check_prov(p):
    """Provenance ecrite par ops/c1/c1_coord.py fetch : version du code et SHA du checkpoint de CHAQUE tache."""
    if len(p) != 144: raise Refus(f"provenance : {len(p)} taches au lieu de 144")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
        if "_A_" in t and PLAN["checkpoint_sha256"] not in r["inputs_sha256"]: raise Refus(f"{t} : checkpoint hors plan")


def grappes(x, y, key, reps=10000):
    """Sensibilite descriptive : IC 95 % bootstrap par grappes de `_id` (la graine de v5 = _id, 1 a 15, se repete a chaque paquet)."""
    g = {}
    for s in x: g.setdefault(x[s]["spec"]["_id"], []).append(int(bool(x[s][key])) - int(bool(y[s][key])))
    k, r = sorted(g), random.Random(0); v = []
    for _ in range(reps): c = [g[r.choice(k)] for _ in k]; v.append(100 * sum(map(sum, c)) / sum(map(len, c)))
    v.sort(); return {"grappes": len(k), "ic95_pts": [round(v[int(.025 * reps)], 2), round(v[int(.975 * reps) - 1], 2)]}


def verdict(A, B):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in (A, B) for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    w, s = S.pair(A, B, "win"), S.pair(A, B, "survit"); W = seeds(); sw = w["p_exact"] < PLAN["alpha"]; pire = s["p_exact"] < PLAN["alpha_survie"] and s["diff_pts"] < 0
    dec = "NON_CONCLUANT" if not sw else "OPEN_PIRE" if w["diff_pts"] < 0 else "VICTOIRES_MAIS_SURVIE_PIRE" if pire else "OPEN_BAT_V5"
    d = [g.get("agent_diag") or {} for g in A.values()]; n = sum(x.get("decisions", 0) for x in d); ends = {}
    for a, v in (("OPEN", A), ("v5", B)):
        for g in v.values(): ends.setdefault(a, {}); ends[a][g["end"]] = ends[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "decision": dec, "victoires": w, "survie": s, "part_decisions_v5": round(sum(x.get("v5", 0) for x in d) / n, 4) if n else None,
            "cellules_descriptives": {str(b): {k: S.pair(A, B, key, lambda q: W[q] == b) for k, key in (("victoires", "win"), ("survie", "survit"))} for b in PLAN["bots"]},
            "sensibilite_grappes_id": {k: grappes(A, B, key) for k, key in (("victoires", "win"), ("survie", "survit"))}, "fins": ends}


def selftest():
    def arm(a, fs, fw): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "_id": i % 15 + 1, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": fs(i), "win": fw(i), "end": "win" if fw(i) else "dead", "agent_diag": {"decisions": 10, "v5": 3}, "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(seeds().items())]}
    t = lambda i: True; h = lambda i: i % 7 != 0; q = lambda i: i % 4 == 1; m = lambda i: i % 4 in (1, 2)
    go = lambda a, b: verdict(load("A", [arm("A", *a)]), load("B", [arm("B", *b)]))["decision"]
    ok = {"bat": go((t, m), (t, q)) == "OPEN_BAT_V5", "survie_pire": go((h, m), (t, q)) == "VICTOIRES_MAIS_SURVIE_PIRE", "pire": go((t, q), (t, m)) == "OPEN_PIRE", "nul": go((t, q), (t, q)) == "NON_CONCLUANT"}
    def refuse(f):
        try: f(); return False
        except Refus: return True
    def cut(): d = arm("A", t, q); d["parties"].pop(); load("A", [d])
    good = {f"c1_{a}_p{i:02d}": {"version": PLAN["version"], "inputs_sha256": [PLAN["checkpoint_sha256"]] if a == "A" else []} for a in "AB" for i in range(72)}
    check_prov(good); ok["refus_manquante"] = refuse(cut); ok["refus_ckpt"] = refuse(lambda: check_prov({**good, "c1_A_p00": {"version": PLAN["version"], "inputs_sha256": ["z"]}})); ok["refus_version"] = refuse(lambda: check_prov({**good, "c1_B_p00": {"version": "z", "inputs_sha256": []}}))
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--out"); ap.add_argument("--prov"); ap.add_argument("--a", nargs="+"); ap.add_argument("--b", nargs="+"); a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.selftest: return selftest()
    try: check_prov(json.load(open(a.prov))); v = verdict(*[load(k, [json.load(open(f)) for f in fs]) for k, fs in (("A", a.a), ("B", a.b))])
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
