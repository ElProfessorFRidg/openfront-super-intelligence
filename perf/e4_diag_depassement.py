"""Diagnostic EXPLORATOIRE hors ligne d'E4 (témoin seul, aucune partie jouée, aucun test) :
état de l'agent en tête juste avant le dépassement final (défaites « dépassé sans MIRV ») comparé à
l'état des victoires au premier échantillon où l'agent mène avec >= SEUIL_GAGNE de la terre (0,30 pour apparier à la part des défaites).
Écrit reports/e4/diagnostic_depassement.json."""
import json, os, statistics as st
SEUIL_GAGNE = 0.30

def load(p):
    return {json.loads(l)['spec']['_seed']: json.loads(l) for l in open(p)}

def samples(f):
    for l in open(f):
        if '"ev":"echantillon"' in l:
            e = json.loads(l)
            a, s = e.get('agent') or {}, e.get('second') or {}
            mn = e.get('meneur') or {}
            if mn.get('client') == 'agentAA00' and a.get('alive') and s.get('tiles'):
                yield e, a, s

def feats(e, a, s):
    return {"part": a['tiles'] / e['terre'], "troupes_vs_second": a['troops'] / max(1, s['troops']),
            "or_vs_second": a['gold'] / max(1, s['gold']), "troupes_vs_max": a['troops'] / max(1, a['max_troupes']),
            "entrantes_vs_troupes": a['entrantes_troupes'] / max(1, a['troops']), "sam": a['sam']['n'], "villes": a['villes']}

def main():
    D = load('reports/e4/ctrl.json.partial.jsonl'); out = {"nature": "exploratoire, descriptif, sans test, témoin seul", "cartes": {}}
    for m in ('NorthAmerica', 'Europe'):
        grp = {"perdu_depasse": [], "gagne": []}
        for s, r in D.items():
            if r['spec']['map'] != m or not r['e2']['episodes_meneur']:
                continue
            f = f"reports/e4/ctrl.json.events/{s}__e2_e2_mode_none_trig_share_0.25_.jsonl"
            if not os.path.exists(f):
                continue
            last = r['e2']['episodes_meneur'][-1]
            if not r['win'] and last['cause'] == 'depasse_sans_mirv_recent' and last.get('fin'):
                c = [x for x in samples(f) if x[0]['tick'] <= last['fin']]
                if c: grp["perdu_depasse"].append(feats(*c[-1]))
            elif r['win']:
                c = [x for x in samples(f) if x[1]['tiles'] / x[0]['terre'] >= SEUIL_GAGNE]
                if c: grp["gagne"].append(feats(*c[0]))
        out["cartes"][m] = {g: ({"n": len(v), **{k: round(st.median(x[k] for x in v), 3) for k in v[0]}} if v else {"n": 0}) for g, v in grp.items()}
    json.dump(out, open('reports/e4/diagnostic_depassement.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
