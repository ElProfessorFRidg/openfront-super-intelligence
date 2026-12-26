"""Verdict S4 (docs/PREREGISTRATION_S4.md) : it6 avec apparition TIREE par son reseau (E) contre it6 en argmax (R) et contre v5 (V). 540 graines, bloc 89 M.
Usage : s4_verdict.py --plan | --selftest | --bruts reports/s4/bruts --prov reports/s4/provenance.json --out reports/s4/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

CK6 = "runs/_snap/spawn_it6_last.pt"; Refus = S.Refus; BASE = S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "horizon", "profil")},
        "schema": "ofsi-prereg-s4-1", "document": "docs/PREREGISTRATION_S4.md", "seed0": 89000000, "games": 270, "n": 540, "version": "dee251fbeed4", "paquet": 15,
        "checkpoint_sha256": "5fa7af5905bb8d4ca70ff806c1a83cdbdd987e7ad2726781a38a92a4e6323d5e",
        "agents": {"E": CK6, "R": f"spawngreedy:{CK6}", "V": "teacher5"},
        "principal": ["E", "R", "victoires"], "garde_survie": ["E", "R"], "secondaires_holm": [["E", "V", "victoires"], ["E", "V", "survie"]], "alpha": 0.05,
        "bat_v5": {"victoires": "p_holm < alpha et ecart > 0", "survie_borne_basse_ic95_min_pts": -5.0}}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]; KEY = {"victoires": "win", "survie": "survit"}


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p):
    """Version, checkpoint et machine de CHAQUE tache ; les trois bras d'un paquet doivent venir de la meme machine."""
    if set(p) != {f"s4_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
        if not t.startswith("s4_V_") and PLAN["checkpoint_sha256"] not in r["inputs_sha256"]: raise Refus(f"{t} : checkpoint hors plan")
    for i in range(NP):
        w = {p[f"s4_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def lecture_principale(vic, sur):
    """vic, sur : contrastes E-R (sortie de S.pair)."""
    al = PLAN["alpha"]; sig = lambda c: c["p_exact"] < al
    if sig(sur) and sur["diff_pts"] < 0: return "SURVIE_DEGRADEE"
    if sig(vic): return "CORRECTION_CONFIRMEE" if vic["diff_pts"] > 0 else "CORRECTION_NUISIBLE"
    return "NON_CONFIRMEE"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    W = with_plan(S.seeds); P = lambda x, y, k, keep=None: S.pair(arms[x], arms[y], KEY[k], keep)
    c = {f"{x}-{y}:{k}": P(x, y, k) for x, y in (("E", "R"), ("E", "V"), ("R", "V")) for k in KEY}
    sec = [f"{x}-{y}:{k}" for x, y, k in PLAN["secondaires_holm"]]; run = 0.0
    for i, k in enumerate(sorted(sec, key=lambda k: c[k]["p_exact"])): run = max(run, min(1.0, (len(sec) - i) * c[k]["p_exact"])); c[k]["p_holm"] = run
    v, s = c["E-V:victoires"], c["E-V:survie"]
    fins = {a: {} for a in ARMS}
    for a in ARMS:
        for g in arms[a].values(): fins[a][g["end"]] = fins[a].get(g["end"], 0) + 1
    tile = lambda a, x: (arms[a][x]["integrite"].get("spawn_acceptee") or {}).get("tile")
    return {"plan_sha256": PLAN_SHA256, "lecture_principale": lecture_principale(c["E-R:victoires"], c["E-R:survie"]),
            "bat_v5": bool(v["p_holm"] < PLAN["alpha"] and v["diff_pts"] > 0 and s["ic95_pts"][0] >= PLAN["bat_v5"]["survie_borne_basse_ic95_min_pts"]),
            "victoires": {a: sum(bool(g["win"]) for g in arms[a].values()) for a in ARMS}, "survie": {a: sum(bool(g["survit"]) for g in arms[a].values()) for a in ARMS}, "contrastes": c,
            "cellules": {str(b): {f"{x}-{y}:{k}": P(x, y, k, lambda z: W[z] == b)["diff_pts"] for x, y in (("E", "R"), ("E", "V")) for k in KEY} for b in PLAN["bots"]}, "fins": fins,
            "tuiles_distinctes": {a: len({tile(a, x) for x in W}) for a in ARMS}, "meme_tuile_E_R": sum(tile("E", x) == tile("R", x) for x in W)}


def load(a, docs): return with_plan(S.load, a, docs)


def selftest():
    W = with_plan(S.seeds)
    def arm(a, q, sv=10): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": i % 10 < sv, "win": i % 10 < q, "end": "win", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    def lit(e, r, v, se=10, sr=10, sv=10): return verdict({a: load(a, [arm(a, q, z)]) for a, q, z in zip(ARMS, (e, r, v), (se, sr, sv))})
    P = {f"s4_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w", "inputs_sha256": [] if a == "V" else [PLAN["checkpoint_sha256"]]} for a in ARMS for i in range(NP)}; check_prov(P)
    def refuse(t="s4_E_p03", **k):
        q = copy.deepcopy(P); q[t].update(k)
        try: check_prov(q); return False
        except Refus: return True
    def casse(f):
        d = arm("E", 3); f(d)
        try: load("E", [d]); return False
        except Refus: return True
    v = lit(4, 3, 3)
    ok = {"n": len(W) == 540 and sum(b == 20 for b in W.values()) == 270, "confirmee": v["lecture_principale"] == "CORRECTION_CONFIRMEE", "bat_v5": v["bat_v5"], "nulle": lit(3, 3, 3)["lecture_principale"] == "NON_CONFIRMEE", "nuisible": lit(2, 3, 3)["lecture_principale"] == "CORRECTION_NUISIBLE",
          "survie": lit(4, 3, 3, 8, 10)["lecture_principale"] == "SURVIE_DEGRADEE", "pas_v5_survie": not lit(4, 3, 3, 8, 8, 10)["bat_v5"], "pas_v5_egal": not lit(4, 3, 4)["bat_v5"], "diff": v["contrastes"]["E-R:victoires"]["diff_pts"] == 10.0,
          "s1_intact": S.PLAN is BASE, "refus_machine": refuse(worker="z"), "refus_version": refuse(version="z"), "refus_ckpt": refuse(inputs_sha256=[]), "refus_manquante": casse(lambda d: d["parties"].pop()), "refus_erreur": casse(lambda d: d["parties"][0].update(error="x")), "refus_agent": casse(lambda d: d.update(agent=PLAN["agents"]["R"]))}
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    for x in ("bruts", "prov", "out"): ap.add_argument("--" + x)
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.selftest: return selftest()
    try:
        check_prov(json.load(open(a.prov))); v = verdict({k: load(k, [json.loads((pathlib.Path(a.bruts) / f"s4_{k}_p{i:02d}.json").read_text()) for i in range(NP)]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
