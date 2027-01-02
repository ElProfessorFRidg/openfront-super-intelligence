"""Detecteur LEGER d'anomalies sur les traces de `trace_game.py` (STR-012). Il emet des EVENEMENTS CANDIDATS (jamais un verdict de « mauvaise decision ») : ID stable, run/graine/decision/tick, seuil, etat avant/apres, qualite des donnees.
Types : chute_territoire (>= 25 % des tuiles en <= 5 decisions), effondrement_reserve (troupes divisees par >= 2 en une decision), or_dormant (or > seuil pendant >= 30 decisions), ordres_repetes (meme type >= 25 decisions de suite sans
variation de tuiles), stagnation (tuiles ±1 % sur >= 60 decisions), transport_massif (BOAT/attaque avec fraction >= 0,3 suivie d'une chute de reserve). Usage : python ofsi/rl2/trace_anomalies.py <trace.jsonl>... --out traces/anomalies_index.jsonl"""
import sys, json, argparse, pathlib, hashlib


def detect(path, gold_thr=300_000):
    L = [json.loads(l) for l in open(path, encoding="utf-8")]; meta = next((r["meta"] for r in L if "meta" in r), {}); R = [r for r in L if "step" in r]; ev = []
    def add(kind, i, **kw):
        eid = hashlib.sha1(f"{path}|{kind}|{R[i]['step']}".encode()).hexdigest()[:10]
        ev.append({"id": eid, "type": kind, "run": meta.get("agent"), "seed": meta.get("seed"), "carte": meta.get("map"), "bots": meta.get("bots"), "step": R[i]["step"], "tick": R[i].get("tick"),
                   "avant": R[i]["avant"], "apres": R[i].get("apres"), "qualite": "etat avant/apres ; actions = ordres PROPOSES (acceptation non observable)", **kw})
    tiles = [r["avant"]["tiles"] for r in R]; troops = [r["avant"]["troops"] for r in R]; gold = [r["avant"]["gold"] for r in R]
    for i in range(len(R)):
        j = max(0, i - 5)
        if tiles[j] > 1000 and tiles[i] <= 0.75 * tiles[j] and (i == 0 or tiles[i - 1] > 0.75 * tiles[j]): add("chute_territoire", i, seuil="tuiles <= 75 % de celles d'il y a <= 5 decisions", tuiles_avant=tiles[j], tuiles=tiles[i])
        if i and troops[i - 1] > 50_000 and troops[i] <= 0.5 * troops[i - 1]: add("effondrement_reserve", i, seuil="troupes divisees par >= 2 en une decision", troupes=[troops[i - 1], troops[i]], actions=[(a["type"], a["fraction"]) for a in R[i - 1]["actions"]])
        if i >= 29 and all(g > gold_thr for g in gold[i - 29:i + 1]) and (i == 29 or not all(g > gold_thr for g in gold[i - 30:i])): add("or_dormant", i, seuil=f"or > {gold_thr} pendant 30 decisions", or_min=min(gold[i - 29:i + 1]))
        if i >= 60 and max(tiles[i - 59:i + 1]) <= 1.01 * min(tiles[i - 59:i + 1]) and tiles[i] > 200 and (i == 60 or max(tiles[i - 60:i]) > 1.01 * min(tiles[i - 60:i])): add("stagnation", i, seuil="tuiles ±1 % sur 60 decisions", tuiles=tiles[i])
        if i >= 25:
            win = R[i - 24:i + 1]; ts = [tuple(sorted({a["type"] for a in r["actions"]})) for r in win]
            if ts[0] and all(t == ts[0] for t in ts) and max(r["avant"]["tiles"] for r in win) <= 1.01 * min(r["avant"]["tiles"] for r in win) and (i == 25 or R[i - 25]["actions"] != R[i]["actions"]): add("ordres_repetes", i, seuil="memes types >= 25 decisions sans variation de tuiles", types=list(ts[0]))
    for i, r in enumerate(R[:-1]):
        big = [a for a in r["actions"] if a["type"] in ("BOAT", "ATTACK_NEUTRAL") and (a["fraction"] or 0) >= 0.3]       # hors ATTACK_PLAYER : de grandes fractions y sont normales (mediane v5 0,46)
        if big and R[i + 1]["avant"]["troops"] <= 0.6 * r["avant"]["troops"]: add("transport_massif", i, seuil="fraction >= 0,3 suivie d'une baisse de troupes >= 40 %", ordres=[(a["type"], a["fraction"]) for a in big], troupes=[r["avant"]["troops"], R[i + 1]["avant"]["troops"]])
    return ev


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("traces", nargs="+"); ap.add_argument("--out", default=""); a = ap.parse_args(); allev = []
    for p in a.traces: ev = detect(p); allev += ev; print(f"{p}: {len(ev)} evenements", {k: sum(1 for e in ev if e['type'] == k) for k in sorted({e['type'] for e in ev})})
    if a.out: pathlib.Path(a.out).write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in allev) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
