"""Profil Node --cpu-prof par PHASE et par FENETRE de temps (debut / milieu / fin de partie).
Usage : python perf/cpuprof_phases.py fichier.cpuprofile [nfenetres=3] [top=15]
- Fenetres : la duree echantillonnee (hors attente d'E/S : echantillons '(idle)' exclus) est coupee en N tranches de meme duree MURALE.
- Phases (temps INCLUSIF, chaque echantillon compte une fois par categorie ; une pile peut appartenir a plusieurs categories, ex. vue DANS ticks) :
  ticks = GameRunner.executeNextTick ; vue = calculs de presentation du moteur (toUpdate joueur/unite, sendUpdates, placeName, recordTileUpdate, drain/pack...) ;
  state2 ; cands(boat) = boatCandidates ; cands(autres) = buildCands*/upgrade/nuke/warship ; grid = grid2 ; ipc_json = JSON.stringify/parse + ecriture ; gc = (garbage collector).
- Top des fonctions au plus grand temps PROPRE par fenetre."""
import json, sys, collections

VIEW = {"toUpdate", "toFullUpdate", "sendUpdates", "placeName", "placeSpawnName", "recordTileUpdate", "drainPackedTileUpdates", "drainPackedPlayerUpdates",
        "drainPackedAttackUpdates", "drainPackedMotionPlans", "packUnitUpdates", "maybeAddUnitUpdate", "recordMotionPlan", "packMotionPlans", "diffPlayerUpdate",
        "packAttackTroopDeltas", "createGrid", "findLargestInscribedRectangle", "calculateBoundingBox", "largestRectangleInHistogram"}
PH = [("ticks", lambda fn, url: fn == "executeNextTick" and url.endswith("GameRunner.ts")),
      ("vue(presentation)", lambda fn, url: fn in VIEW and "/osi" not in url),
      ("state2", lambda fn, url: fn == "state2" and "state2.mts" in url),
      ("cands(boat)", lambda fn, url: fn == "boatCandidates"),
      ("cands(autres)", lambda fn, url: fn in ("buildCands", "buildCandsAll", "upgradeCands", "nukeCands", "warshipCands")),
      ("costs", lambda fn, url: fn == "costs" and "state2.mts" in url),
      ("grid2", lambda fn, url: fn in ("grid2Fast",) or (fn == "" and False)),
      ("canBuildTransportShip", lambda fn, url: fn == "canBuildTransportShip"),
      ("closestShoreByWater", lambda fn, url: fn == "closestShoreByWater"),
      ("closestReachableShore", lambda fn, url: fn == "closestReachableShore"),
      ("ipc_json", lambda fn, url: fn in ("stringify", "parse", "out", "PROTO_WRITE", "writeOrBuffer", "writeGeneric")),
      ("gc", lambda fn, url: fn == "(garbage collector)")]


def main(path, nw=3, top=15):
    p = json.load(open(path)); nodes = {n["id"]: n for n in p["nodes"]}
    parent = {c: n["id"] for n in p["nodes"] for c in n.get("children", [])}
    name = lambda n: n["callFrame"]["functionName"]
    def label(n):
        cf = n["callFrame"]; return f"{cf['functionName'] or '(anon)'} [{(cf['url'].split('/')[-1] or '(native)')}:{cf['lineNumber'] + 1}]"
    samples, deltas = p["samples"], p["timeDeltas"]
    ts, t = [], 0
    for d in deltas: t += d; ts.append(t)
    keep = [(s, d, tt) for s, d, tt in zip(samples, deltas, ts) if name(nodes[s]) not in ("(idle)", "(program)")]
    T0, T1 = keep[0][2], keep[-1][2]
    cats_of = {}
    def cats(nid):
        if nid in cats_of: return cats_of[nid]
        out = set(); x = nid
        while x is not None:
            n = nodes[x]; fn, url = name(n), n["callFrame"]["url"]
            for k, f in PH:
                if f(fn, url): out.add(k)
            x = parent.get(x)
        cats_of[nid] = out; return out
    wins = [collections.Counter() for _ in range(nw)]; selfw = [collections.Counter() for _ in range(nw)]; tot = [0] * nw
    for s, d, tt in keep:
        w = min(nw - 1, int(nw * (tt - T0) / max(1, T1 - T0 + 1)))
        tot[w] += d; selfw[w][label(nodes[s])] += d
        for c in cats(s): wins[w][c] += d
    idle = sum(d for s, d in zip(samples, deltas) if name(nodes[s]) == "(idle)")
    print(f"# {path}\n# CPU echantillonne (hors idle) {sum(tot) / 1e6:.1f} s ; idle (attente du client Python) {idle / 1e6:.1f} s")
    print("phase".ljust(24) + "".join(f"{'fen' + str(i + 1):>9s}" for i in range(nw)) + f"{'total':>9s}")
    for k, _ in PH:
        a = sum(w[k] for w in wins)
        print(k.ljust(24) + "".join(f"{100 * wins[i][k] / max(1, tot[i]):8.1f}%" for i in range(nw)) + f"{100 * a / max(1, sum(tot)):8.1f}%")
    allself = sum(selfw, collections.Counter())
    print(f"\n== top {top} temps PROPRE (toute la partie) ; colonnes = part par fenetre")
    for k, v in allself.most_common(top):
        print(f"{100 * v / sum(tot):6.1f}%  " + " ".join(f"{100 * selfw[i][k] / max(1, tot[i]):5.1f}" for i in range(nw)) + f"  {k}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3, int(sys.argv[3]) if len(sys.argv) > 3 else 15)
