"""Diagnostic EXPLORATOIRE hors ligne d'E4 (aucune partie jouée, aucun test) :
pourquoi `sam` aide en Europe et pas en NorthAmerica. Lit les bruts publiés reports/e4/{ctrl,sam}.json.partial.jsonl
et écrit reports/e4/diagnostic_carte.json. Corrélationnel : être frappé par un MIRV n'est pas tiré au hasard."""
import json, statistics as st
from collections import Counter

def load(p):
    return {json.loads(l)['spec']['_seed']: json.loads(l) for l in open(p)}

def main():
    C = load('reports/e4/ctrl.json.partial.jsonl'); S = load('reports/e4/sam.json.partial.jsonl')
    out = {"nature": "exploratoire, descriptif, sans test", "cartes": {}}
    for m in ('NorthAmerica', 'Europe'):
        L = [(C[s], S[s]) for s in C if C[s]['spec']['map'] == m and S[s]['e2_agent'].get('decisions_declenchees', 0) > 0]
        d = {"declenchees": len(L)}
        for lab, i in (('temoin', 0), ('sam', 1)):
            g = [p[i] for p in L]
            r = {"victoires": sum(x['win'] for x in g), "morts": sum(not x['survit'] for x in g),
                 "mirv_sur_agent_moy": round(st.mean(x['e2']['mirv_sur_agent'] for x in g), 2),
                 "pct_frappe_mirv": round(100 * sum(x['e2']['mirv_sur_agent'] > 0 for x in g) / len(g), 1),
                 "part_finale_moy": round(st.mean(x['part_territoire'] for x in g), 3),
                 "fins": dict(Counter(x['end'] for x in g))}
            for hit in (True, False):
                h = [x for x in g if (x['e2']['mirv_sur_agent'] > 0) == hit]
                r[f"victoires_pct_si_frappe_{hit}"] = round(100 * sum(x['win'] for x in h) / max(1, len(h)), 1)
                r[f"n_frappe_{hit}"] = len(h)
            d[lab] = r
        d["sam_ajoutes_moy"] = round(st.mean(p[1]['e2_agent'].get('ajoutees', {}).get('BUILD_SAM Launcher', 0) for p in L), 2)
        d["villes_retirees_moy"] = round(st.mean(p[1]['e2_agent'].get('retirees', {}).get('BUILD_City', 0) for p in L), 1)
        out["cartes"][m] = d
    json.dump(out, open('reports/e4/diagnostic_carte.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
