"""Diagnostic EXPLORATOIRE hors ligne d'E4 (aucune partie jouée, aucun test) : causes des défaites par carte.
Lit reports/e4/{ctrl,sam}.json.partial.jsonl, écrit reports/e4/diagnostic_defaites.json."""
import json, statistics as st
from collections import Counter

def load(p):
    return {json.loads(l)['spec']['_seed']: json.loads(l) for l in open(p)}

def main():
    out = {"nature": "exploratoire, descriptif, sans test", "bras": {}}
    for arm in ('ctrl', 'sam'):
        D = load(f'reports/e4/{arm}.json.partial.jsonl'); out["bras"][arm] = {}
        for m in ('NorthAmerica', 'Europe'):
            L = [r for r in D.values() if r['spec']['map'] == m and not r['win']]
            causes = Counter((r['e2']['episodes_meneur'][-1]['cause'] if r['e2']['episodes_meneur'] else 'jamais_meneur') for r in L)
            dep = [r for r in L if r['e2']['episodes_meneur'] and r['e2']['episodes_meneur'][-1]['cause'] == 'depasse_sans_mirv_recent']
            pmax = [max(e['part_max_pm'] for e in r['e2']['episodes_meneur']) / 10 for r in dep]
            seuil = [r['e2']['vainqueur']['seuil_dixiemes'] / 10 for r in dep if (r['e2'].get('vainqueur') or {}).get('seuil_dixiemes')]
            W = [r for r in D.values() if r['spec']['map'] == m and r['win'] and r['e2']['episodes_meneur']]
            out["bras"][arm][m] = {
                "defaites": len(L), "cause_dernier_episode_meneur": dict(causes),
                "depasse_sans_mirv": {"n": len(dep), "part_max_moy_pct": round(st.mean(pmax), 1) if pmax else None,
                                      "part_max_mediane_pct": round(st.median(pmax), 1) if pmax else None,
                                      "seuil_victoire_moy_pct": round(st.mean(seuil), 1) if seuil else None},
                "victoires_part_max_moy_pct": round(st.mean(max(e['part_max_pm'] for e in r['e2']['episodes_meneur']) / 10 for r in W), 1) if W else None}
    json.dump(out, open('reports/e4/diagnostic_defaites.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
