"""Verdict S2 (CRIBLAGE, docs/PREREGISTRATION_S2.md) : it6 seul et OPEN6 (v5 300 decisions puis it6) contre v5 et it5, 270 graines du bloc 87 M. Regles de S1 inchangees.
Usage : s2_verdict.py --plan | --selftest | --bruts reports/s2/bruts --prov reports/s2/provenance.json --out reports/s2/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

CK5, CK6 = S.CK, "runs/_snap/spawn_it6_last.pt"; Refus = S.Refus; BASE = S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "games", "n", "horizon", "profil", "alpha_holm", "prometteur", "abandon")},
        "schema": "ofsi-prereg-s2-1", "document": "docs/PREREGISTRATION_S2.md", "seed0": 87000000, "version": "dee251fbeed4", "paquet": 15,
        "checkpoints_sha256": {"it5": BASE["checkpoint_sha256"], "it6": "5fa7af5905bb8d4ca70ff806c1a83cdbdd987e7ad2726781a38a92a4e6323d5e"},
        "agents": {"A": f"spawngreedy:{CK5}", "B": "teacher5", "IT6": f"spawngreedy:{CK6}", "OPEN6": f"open5:300:{CK6}"}, "candidats": ["IT6", "OPEN6"],
        "choix": "parmi les PROMETTEUR : plus de victoires, puis plus de survie, puis IT6",
        "progres_neuronal_a_confirmer": {"it6_vs_it5_survie_min_pts": 5.0, "it6_vs_it5_victoires_min_pts": 0.0}}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p):
    """Version, checkpoint et machine de CHAQUE tache ; les quatre bras d'un paquet doivent venir de la meme machine."""
    if set(p) != {f"s2_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    need = {"A": "it5", "IT6": "it6", "OPEN6": "it6"}
    for t, r in p.items():
        a = t.split("_")[1]
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
        if a in need and PLAN["checkpoints_sha256"][need[a]] not in r["inputs_sha256"]: raise Refus(f"{t} : checkpoint hors plan")
    for i in range(NP):
        w = {p[f"s2_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def verdict(arms):
    v = with_plan(S.verdict, arms); ok = [c for c in PLAN["candidats"] if v["candidats"][c]["decision"] == "PROMETTEUR"]
    v["a_confirmer"] = max(ok, key=lambda c: (v["candidats"][c]["victoires_vs_v5"]["x"], v["candidats"][c]["survie_vs_v5"]["x"], c == "IT6")) if ok else None
    r, q = v["candidats"]["IT6"], PLAN["progres_neuronal_a_confirmer"]
    v["progres_neuronal_a_confirmer"] = r["survie_vs_it5"]["diff_pts"] >= q["it6_vs_it5_survie_min_pts"] - 1e-9 and r["victoires_vs_it5"]["diff_pts"] >= q["it6_vs_it5_victoires_min_pts"] - 1e-9
    return v


def load(a, docs): return with_plan(S.load, a, docs)


def selftest():
    W = with_plan(S.seeds)
    def arm(a, fs, fw): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": fs(i), "win": fw(i), "end": "win" if fw(i) else "dead", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    haut, bas = (lambda i: i % 7 != 0), (lambda i: i % 3 != 0); w4, w3 = (lambda i: i % 4 == 1), (lambda i: i % 3 == 1)
    D = {"A": arm("A", bas, w4), "B": arm("B", haut, w4), "IT6": arm("IT6", haut, w3), "OPEN6": arm("OPEN6", bas, w3)}
    v = verdict({a: load(a, [d]) for a, d in D.items()}); nul = verdict({a: load(a, [d]) for a, d in {**D, "IT6": arm("IT6", bas, w4)}.items()})
    P = {f"s2_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w", "inputs_sha256": list(PLAN["checkpoints_sha256"].values())} for a in ARMS for i in range(NP)}; check_prov(P)
    def refuse(**k):
        q = copy.deepcopy(P); q["s2_IT6_p03"].update(k)
        try: check_prov(q); return False
        except Refus: return True
    def coupe():
        d = copy.deepcopy(D["B"]); d["parties"].pop()
        try: load("B", [d]); return False
        except Refus: return True
    ok = {"it6_prometteur": v["candidats"]["IT6"]["decision"] == "PROMETTEUR" and v["a_confirmer"] == "IT6", "open6_abandon": v["candidats"]["OPEN6"]["decision"] == "ABANDON", "progres": v["progres_neuronal_a_confirmer"] is True, "pas_de_progres": nul["progres_neuronal_a_confirmer"] is False and nul["a_confirmer"] is None,
          "empreinte": v["plan_sha256"] == PLAN_SHA256, "s1_intact": S.PLAN is BASE, "refus_machine": refuse(worker="z"), "refus_version": refuse(version="z"), "refus_ckpt": refuse(inputs_sha256=[]), "refus_manquante": coupe()}
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    for x in ("bruts", "prov", "out"): ap.add_argument("--" + x)
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.selftest: return selftest()
    try:
        check_prov(json.load(open(a.prov))); v = verdict({k: load(k, [json.loads((pathlib.Path(a.bruts) / f"s2_{k}_p{i:02d}.json").read_text()) for i in range(NP)]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
