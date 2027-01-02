"""Resume d'un profil Node --cpu-prof (.cpuprofile) : temps PROPRE par fonction et par fichier, et temps INCLUSIF par fonction.
Usage : python perf/cpuprof_summary.py fichier.cpuprofile [top]"""
import json, sys, collections


def main(path, top=25):
    p = json.load(open(path)); nodes = {n["id"]: n for n in p["nodes"]}
    dt = collections.Counter()
    for s, d in zip(p.get("samples", []), p.get("timeDeltas", [])): dt[s] += d
    total = sum(dt.values()) or 1
    parent = {}
    for n in p["nodes"]:
        for c in n.get("children", []): parent[c] = n["id"]

    def name(n):
        cf = n["callFrame"]; f = cf["url"].split("/")[-1] or "(native)"; return f"{cf['functionName'] or '(anon)'} [{f}:{cf['lineNumber'] + 1}]"

    by_fn, by_file, incl = collections.Counter(), collections.Counter(), collections.Counter()
    for nid, t in dt.items():
        n = nodes[nid]; by_fn[name(n)] += t
        url = n["callFrame"]["url"]; by_file[(url.split("/packages/")[-1].split("/osi/")[-1]) if url else n["callFrame"]["functionName"]] += t
        seen = set(); x = nid
        while x is not None:                                  # inclusif : chaque fonction de la pile comptee une fois par echantillon
            k = name(nodes[x])
            if k not in seen: incl[k] += t; seen.add(k)
            x = parent.get(x)
    for c, title in ((by_fn, "temps propre par fonction"), (by_file, "temps propre par fichier"), (incl, "temps inclusif")):
        print(f"\n== {title} (total echantillonne {total / 1e6:.2f} s)")
        for k, t in c.most_common(top): print(f"{100 * t / total:6.1f}%  {k}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 25)
