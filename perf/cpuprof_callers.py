"""Appelants (2 niveaux) d'une fonction dans un profil Node --cpu-prof, ponderes par le temps INCLUSIF de la fonction sous chaque appelant.
Usage : python perf/cpuprof_callers.py fichier.cpuprofile "prefixe de libelle" [prefixe2 ...] [--top 8]
Libelle = « nom [fichier:ligne] » comme dans cpuprof_inclusive.py ; on prend l'occurrence la plus EXTERNE de la fonction dans chaque pile."""
import collections, json, sys


def main():
    args = sys.argv[1:]; top = 8
    if "--top" in args: i = args.index("--top"); top = int(args[i + 1]); del args[i:i + 2]
    path, targets = args[0], args[1:]
    p = json.load(open(path)); nodes = {n["id"]: n for n in p["nodes"]}
    parent = {c: n["id"] for n in p["nodes"] for c in n.get("children", [])}
    def lab(n):
        cf = n["callFrame"]; return f"{cf['functionName'] or '(anon)'} [{cf['url'].split('/')[-1]}:{cf['lineNumber'] + 1}]"
    keep = [(s, d) for s, d in zip(p["samples"], p["timeDeltas"]) if nodes[s]["callFrame"]["functionName"] not in ("(idle)", "(program)")]
    tot = sum(d for _, d in keep)
    chains = {}
    for t in targets:
        c = collections.Counter(); inc = 0
        for s, d in keep:
            if s not in chains:
                ch, x = [], s
                while x is not None: ch.append(lab(nodes[x])); x = parent.get(x)
                chains[s] = ch
            ch = chains[s]
            idx = [i for i, l in enumerate(ch) if l.startswith(t)]
            if not idx: continue
            i = idx[-1]; inc += d
            c[(ch[i + 1] if i + 1 < len(ch) else "-") + "  <-  " + (ch[i + 2] if i + 2 < len(ch) else "-")] += d
        print(f"== {t} : inclusif {100 * inc / tot:.1f} %")
        for k, v in c.most_common(top): print(f"  {100 * v / tot:5.1f}%  {k}")


if __name__ == "__main__":
    main()
