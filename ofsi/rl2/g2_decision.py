"""Porte G2 (criblage EXPLORATOIRE) du pilote perception sv5 — applique docs/PREREGISTRATION_PERCEPTION_PILOTE.md §3 + addendum 2 (regles figees AVANT toute partie G2).
C = sv5head sv5_s0, A = sv5head ctrl_s0 ; 270 paires bg93000001..bg93000270 (NorthAmerica, Europe, World x 20, 100 bots x 45).
POURSUITE (vers G3) si dV >= +5 pts ET dS >= -3 pts ET aucune cellule carte x bots < -15 pts (victoires ET survie, interpretation stricte, addendum 2).
FUTILITE si dV <= 0 ET dS <= 0. Sinon ZONE INTERMEDIAIRE = pas de poursuite automatique (decision documentee requise, sans regarder G3).
REFUS (exit 7) : graine manquante, en erreur, hors plan ou en double ; agent ou empreinte de tete differents ; adapter/git_dirty incoherents ; specs differentes entre bras.
Ce bloc est CONSOMME par la selection : jamais cite comme confirmation. Usage : python ofsi/rl2/g2_decision.py --c C.partial.jsonl --a A.partial.jsonl --out decision.json ; --selftest."""
import sys, json, argparse, pathlib, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "reports/plan_perception_pilote.json").read_text())
G2 = PLAN["G2_criblage"]
AGENTS = {"C": PLAN["bras"]["C"]["agent"], "A": PLAN["bras"]["A"]["agent"]}
RULE = {"dV_min": 5.0, "dS_min": -3.0, "cellule_min": -15.0}


class Refus(Exception):
    pass


def plan_seeds():
    out, k = [], 0
    for m in G2["cartes"]:
        for b in G2["bots"]:
            for _ in range(G2["parties_par_cellule"]): k += 1; out.append((f"bg{G2['seed0'] + k:08d}", m, b))
    return out


def load(path, agent):
    R = {}
    for l in pathlib.Path(path).read_text().splitlines():
        if not l.strip(): continue
        r = json.loads(l)
        if "error" in r: raise Refus(f"{path} : partie en erreur {r['spec']['_seed']}")
        s = r["spec"]["_seed"]
        if s in R: raise Refus(f"{path} : doublon {s}")
        R[s] = r
    seeds = plan_seeds(); miss = [s for s, _, _ in seeds if s not in R]; extra = set(R) - {s for s, _, _ in seeds}
    if miss: raise Refus(f"{path} : {len(miss)} graine(s) manquante(s) (ex. {miss[:3]})")
    if extra: raise Refus(f"{path} : graines hors plan {sorted(extra)[:3]}")
    for s, m, b in seeds:
        sp = R[s]["spec"]
        if (sp["map"], sp["bots"], sp.get("difficulty"), sp.get("overtime")) != (m, b, G2["difficulte"], G2["overtime"]): raise Refus(f"{path} : spec de {s} hors plan")
    return R


def check_meta(meta_path, arm):
    d = json.loads(pathlib.Path(meta_path).read_text())
    if d.get("agent") != AGENTS[arm]: raise Refus(f"meta {arm} : agent {d.get('agent')} != plan {AGENTS[arm]}")
    if d.get("horizon") != G2["horizon"]: raise Refus(f"meta {arm} : horizon")
    return d


def pairs_of(c, a):
    return {s: (m, b, c[s], a[s]) for s, m, b in plan_seeds()}


def paired(pairs, key):
    n11 = n10 = n01 = n00 = 0
    for m, b, x, y in pairs.values():
        u, v = bool(x.get(key)), bool(y.get(key))
        if u and v: n11 += 1
        elif u: n10 += 1
        elif v: n01 += 1
        else: n00 += 1
    n = n11 + n10 + n01 + n00; lo, hi = P.newcombe_paired(n11, n10, n01, n00)
    return {"n": n, "C_et_A": n11, "C_seul": n10, "A_seul": n01, "aucun": n00, "diff_pts": round(100 * (n10 - n01) / max(1, n), 2),
            "ic95_pts": [round(100 * lo, 2), round(100 * hi, 2)], "p_mcnemar_descriptif": P.mcnemar_exact_p(n10, n01), "discordance": round((n10 + n01) / max(1, n), 4)}


def decide(pairs):
    v, s = paired(pairs, "win"), paired(pairs, "survit")
    cells = {}
    for sd, (m, b, x, y) in pairs.items():
        d = cells.setdefault(f"{m}-{b}", {"n": 0, "vC": 0, "vA": 0, "sC": 0, "sA": 0})
        d["n"] += 1; d["vC"] += bool(x.get("win")); d["vA"] += bool(y.get("win")); d["sC"] += bool(x.get("survit")); d["sA"] += bool(y.get("survit"))
    for d in cells.values(): d["dV_pts"] = round(100 * (d["vC"] - d["vA"]) / d["n"], 2); d["dS_pts"] = round(100 * (d["sC"] - d["sA"]) / d["n"], 2)
    worst = min(min(d["dV_pts"], d["dS_pts"]) for d in cells.values())
    same = sum(1 for (m, b, x, y) in pairs.values() if (x.get("spawn") or {}).get("x") is not None and (x.get("spawn") or {}).get("x") == (y.get("spawn") or {}).get("x") and (x["spawn"].get("y") == y["spawn"].get("y")))
    go = v["diff_pts"] >= RULE["dV_min"] and s["diff_pts"] >= RULE["dS_min"] and worst >= RULE["cellule_min"]
    fut = v["diff_pts"] <= 0 and s["diff_pts"] <= 0
    dec = "POURSUITE vers G3" if go else "FUTILITE (NO-GO, resultat negatif a publier)" if fut else "ZONE INTERMEDIAIRE (pas de poursuite automatique)"
    return {"regle": RULE, "victoires": v, "survie": s, "cellules": cells, "pire_cellule_pts": worst, "meme_tuile_apparition": same, "decision": dec,
            "portee": "CRIBLAGE EXPLORATOIRE (bloc 93 M consomme par la selection) : jamais une confirmation ; p descriptifs seulement"}


def run(c_p, a_p):
    c, a = load(c_p, "C"), load(a_p, "A")
    mc = check_meta(c_p.replace(".partial.jsonl", ".partial.meta.json"), "C"); ma = check_meta(a_p.replace(".partial.jsonl", ".partial.meta.json"), "A")
    for k in ("specs_sha256", "seed0", "maps", "bots", "difficulties", "games", "obs", "fracs", "spawnfeat"):
        if mc.get(k) != ma.get(k): raise Refus(f"meta : {k} differe entre bras ({mc.get(k)} != {ma.get(k)})")
    fc, fa = (mc.get("perf") or {}).get("flags", {}), (ma.get("perf") or {}).get("flags", {})
    if fc != fa: raise Refus(f"meta : drapeaux d'execution differents entre bras {set(k for k in fc if fc.get(k) != fa.get(k)) | set(k for k in fa if fc.get(k) != fa.get(k))}")
    ids = set()
    for arm, R in (("C", c), ("A", a)):
        code = [((r.get("integrite") or {}).get("code") or {}) for r in R.values()]
        if any(k.get("git_dirty") is not False for k in code): raise Refus(f"{arm} : git_dirty vrai ou inconnu sur {sum(k.get('git_dirty') is not False for k in code)} partie(s)")
        ids |= {(k.get("git_head"), k.get("adapter_sha256"), k.get("engine_commit")) for k in code}
    if len({(x[1], x[2]) for x in ids}) != 1: raise Refus(f"adaptateur ou moteur differents entre parties/bras : {sorted(map(str, ids))[:3]}")   # lecon E2/A2
    heads = sorted({x[0] for x in ids})
    if None in heads: raise Refus("git_head inconnu")
    import subprocess                                                   # les commits de telemetrie changent HEAD : on exige seulement ofsi/ et adapter/ identiques entre tous les HEAD
    for h in heads[1:]:
        if subprocess.run(["git", "diff", "--quiet", heads[0], h, "--", "ofsi", "adapter"], cwd=ROOT).returncode != 0: raise Refus(f"ofsi/ ou adapter/ differents entre {heads[0][:8]} et {h[:8]}")
    rep = decide(pairs_of(c, a)); rep["plan_sha256"] = hashlib.sha256((ROOT / "reports/plan_perception_pilote.json").read_bytes()).hexdigest()
    return rep


def selftest():
    seeds = plan_seeds(); assert len(seeds) == 270 and seeds[0][0] == "bg93000001" and seeds[-1][0] == "bg93000270"
    mk = lambda win, surv, x=1: {"win": win, "survit": surv, "spawn": {"x": x, "y": 2}}
    base = {s: (m, b, mk(i % 3 == 0, i % 2 == 0), mk(i % 3 == 0, i % 2 == 0)) for i, (s, m, b) in enumerate(seeds)}
    r = decide(base); assert r["decision"].startswith("FUTILITE") and r["meme_tuile_apparition"] == 270, r["decision"]
    up = dict(base)
    for i, (s, m, b) in enumerate(seeds):
        if i % 10 == 1: up[s] = (m, b, mk(True, True, 5), mk(False, True))
    r = decide(up); assert r["decision"].startswith("POURSUITE"), (r["victoires"], r["pire_cellule_pts"])
    bad = dict(up); cell = [s for s, m, b in seeds if (m, b) == ("World", 100)][:8]
    for s in cell: m, b, x, y = bad[s]; bad[s] = (m, b, mk(False, False), mk(True, True))
    r = decide(bad); assert not r["decision"].startswith("POURSUITE"), r
    mid = dict(base)
    for i, (s, m, b) in enumerate(seeds):
        if i % 30 == 1: mid[s] = (m, b, mk(True, True), mk(False, True))
    assert decide(mid)["decision"].startswith("ZONE"), decide(mid)["victoires"]
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--c"); ap.add_argument("--a"); ap.add_argument("--out"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest: print("selftest", selftest()); sys.exit(0)
    try: rep = run(a.c, a.a)
    except Refus as e: print("REFUS :", e); sys.exit(7)
    print(json.dumps({k: rep[k] for k in ("victoires", "survie", "pire_cellule_pts", "decision")}, indent=1))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
