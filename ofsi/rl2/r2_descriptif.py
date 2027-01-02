"""Analyses DESCRIPTIVES de R2 (section 6 de docs/PREREGISTRATION_R2.md). Ne decident de rien : le verdict est dans r2_verdict.py. Ecrit avant la fin des parties, essaye sur R1 seulement.
Usage : r2_descriptif.py --bruts reports/r2/bruts [--prefixe r2 --paquets 84] --out reports/r2/descriptif.json"""
import sys, json, argparse, pathlib, statistics as st
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

TOT = 320  # mort precoce : avant cette decision


def vivant(g, t): return bool(g["survit"]) or g["steps"] > t


def resume(arms, keep):
    F, V = ({s: g for s, g in arms[a].items() if keep(s)} for a in "FV"); r = {"paires": len(F)}
    r["survie"], r["victoires"] = S.pair(F, V, "survit"), S.pair(F, V, "win")
    # Horizon commun d'une paire = la plus courte des deux parties : vivant a cet instant ?
    H = {a: {s: {"v": vivant(X[s], min(F[s]["steps"], V[s]["steps"]))} for s in F} for a, X in (("F", F), ("V", V))}
    r["survie_horizon_commun"] = S.pair(H["F"], H["V"], "v")
    for a, X in (("F", F), ("V", V)):
        g = list(X.values()); n = len(g); fins, rangs = {}, {}
        for x in g: fins[x["end"]] = fins.get(x["end"], 0) + 1; k = str(x["rang"]); rangs[k] = rangs.get(k, 0) + 1
        r[a] = {"n": n, "fins": fins, "rang_1": rangs.get("1", 0), "rang_2": rangs.get("2", 0), "sans_rang": rangs.get("None", 0), "territoire_moyen": round(st.mean(x["part_territoire"] for x in g), 4), "territoire_median": round(st.median(x["part_territoire"] for x in g), 4),
                "morts": sum(not x["survit"] for x in g), f"morts_avant_{TOT}": sum(not x["survit"] and x["steps"] < TOT for x in g), "decisions_moyennes": round(st.mean(x["steps"] for x in g), 1)}
    # Que deviennent les morts de v5 que F evite, et l'inverse ?
    r["morts_V_evitees_par_F"] = {"n": sum(F[s]["survit"] and not V[s]["survit"] for s in F), "dont_victoires_F": sum(F[s]["win"] and not V[s]["survit"] for s in F), "dont_rang_2_F": sum(F[s]["survit"] and F[s]["rang"] == 2 and not V[s]["survit"] for s in F)}
    r["morts_F_evitees_par_V"] = {"n": sum(V[s]["survit"] and not F[s]["survit"] for s in F), "dont_victoires_V": sum(V[s]["win"] and not F[s]["survit"] for s in F)}
    return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bruts", required=True); ap.add_argument("--out", required=True); ap.add_argument("--prefixe", default="r2"); ap.add_argument("--paquets", type=int, default=84)
    a = ap.parse_args(); arms, repris = {}, set()
    for k in "FV":
        arms[k] = {}
        for i in range(a.paquets):
            d = json.loads((pathlib.Path(a.bruts) / f"{a.prefixe}_{k}_p{i:02d}.json").read_text())
            for g in d["parties"]: arms[k][g["spec"]["_seed"]] = g
            if d["secondes"] < 300: repris.add(i)
    if set(arms["F"]) != set(arms["V"]): print("REFUS : graines non appariees"); return 7
    P = {}
    for i in repris:
        for g in json.loads((pathlib.Path(a.bruts) / f"{a.prefixe}_V_p{i:02d}.json").read_text())["parties"]: P[g["spec"]["_seed"]] = i
    B = {s: g["spec"]["bots"] for s, g in arms["V"].items()}
    r = {"type": "DESCRIPTIF", "tout": resume(arms, lambda s: True), "cellules": {str(b): resume(arms, lambda s: B[s] == b) for b in sorted(set(B.values()))}, "paquets_repris": sorted(repris)}
    if repris: r["sans_paquets_repris"] = resume(arms, lambda s: s not in P)
    pathlib.Path(a.out).write_text(json.dumps(r, indent=1, ensure_ascii=False)); print(json.dumps(r, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
