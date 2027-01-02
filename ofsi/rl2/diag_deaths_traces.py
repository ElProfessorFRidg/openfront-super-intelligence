"""Traces de decisions (eval_big --trace-decisions, 150 premieres decisions) : e08 vs v5 sur la meme graine (apparitions differentes !), lecture seule.
Pour chaque type d'action : decisions ou le type etait DISPONIBLE (masque), decisions ou il a ete EMIS, fractions emises (moyenne, mediane, part >= 0,5).
Usage : python ofsi/rl2/diag_deaths_traces.py"""
import json, pathlib, statistics, collections

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts/traces150"
TYPES = ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "BUILD_City", "BUILD_Port", "BUILD_Defense Post", "ALLY_REQUEST")


def prof(dec):
    from ofsi.rl2 import space as S
    av = collections.Counter(); em = collections.Counter(); fr = collections.defaultdict(list); n = 0; stat = collections.Counter()
    for d in dec:
        if d.get("spawnPhase"): continue
        n += 1; ids = set(d.get("types_disponibles") or [])
        for t in TYPES:
            if S.T[t] in ids: av[t] += 1
        seen = set()
        for a in d["actions"]:
            stat[a.get("statut")] += 1
            if a["type"] in TYPES and a.get("statut") == "execute":
                if a["type"] not in seen: em[a["type"]] += 1; seen.add(a["type"])
                if a.get("fraction") is not None: fr[a["type"]].append(a["fraction"])
    out = {"decisions": n, "statuts": dict(stat)}
    for t in TYPES:
        f = fr.get(t, []); out[t] = {"disponible": av[t], "emis": em[t], "frac_moy": round(statistics.mean(f), 3) if f else None, "frac_med": round(statistics.median(f), 3) if f else None, "part_frac_ge_0.5": round(sum(x >= 0.5 for x in f) / len(f), 2) if f else None}
    return out


def main():
    rows = []; agg = {"e08": [], "v5": []}
    for p in sorted(DM.glob("e08_*_t150.json"), key=lambda p: int(p.stem.split("_")[1])):
        i = int(p.stem.split("_")[1]); q = DM / f"v5_{i}_t150.json"
        if not q.exists(): continue
        a = json.loads(p.read_text()).get("decisions") or []; b = json.loads(q.read_text()).get("decisions") or []
        r = {"id": i, "e08": prof(a), "v5": prof(b)}; rows.append(r); agg["e08"] += a; agg["v5"] += b
    tot = {k: prof(v) for k, v in agg.items()}
    (ROOT / "reports/diag_morts/traces150_summary.json").write_text(json.dumps({"parties": rows, "total": tot}, indent=1))
    for k in ("e08", "v5"):
        print(k, "decisions", tot[k]["decisions"], tot[k]["statuts"])
        for t in TYPES: print("   ", t, tot[k][t])


if __name__ == "__main__":
    import sys; sys.path.insert(0, str(ROOT)); main()
