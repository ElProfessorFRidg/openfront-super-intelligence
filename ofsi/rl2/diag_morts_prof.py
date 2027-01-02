"""EXPLORATOIRE, aucune partie jouee : ou se jouent les morts du professeur (NorthAmerica Medium) ?
1) effet de la regle selon la taille atteinte juste avant la divergence (E4 v5 -> sam, E5 sam -> sam_pression, E6 sans_rupture -> complet, paires de memes graines) ;
2) part des morts de « petits empires » (jamais plus de 250 000 tuiles observees). Sortie : reports/it7/morts_professeur.json"""
import json, pathlib
R = pathlib.Path(__file__).resolve().parents[2] / "reports"; SEUIL = 250_000
L = lambda f: {p["spec"]["_seed"]: p for p in json.loads((R / f).read_text())["parties"] if p["spec"]["map"] == "NorthAmerica"}
COUPLES = {"E4 v5->sam": ("e4/ctrl.json", "e4/sam.json"), "E5 sam->sam_pression": ("e5/ctrl.json", "e5/pression.json"), "E6 sans_rupture->complet": ("e6/sans_rupture.json", "e6/complet.json")}


def bilan(q):
    return {"n": len(q), "victoires": sum(b["win"] - a["win"] for a, b, _ in q), "morts_en_plus": sum(a["survit"] and not b["survit"] for a, b, _ in q), "sauvees": sum(b["survit"] and not a["survit"] for a, b, _ in q)}


def main():
    out = {}
    for nom, (fa, fb) in COUPLES.items():
        A, B = L(fa), L(fb); assert set(A) == set(B); q = []
        for s in A:
            i = next((i for i, (x, y) in enumerate(zip(A[s]["tuiles_hist"], B[s]["tuiles_hist"])) if x != y), None); q.append((A[s], B[s], i))
        d = [x for x in q if x[2]]; avant = lambda x: x[0]["tuiles_hist"][x[2] - 1]
        out[nom] = {"tout": bilan(q), "tuiles_avant_divergence": {f"{lo}-{hi}k": bilan([x for x in d if lo * 1000 <= avant(x) < hi * 1000]) for lo, hi in ((0, 300), (300, 400), (400, 500), (500, 5000))},
                    "pas_de_divergence": {f"{lo}-{hi}": bilan([x for x in d if lo <= x[2] * 25 < hi]) for lo, hi in ((0, 400), (400, 500), (500, 700), (700, 9999))},
                    "morts": {k: {"toutes": len(m), "petits_empires": sum(max(g["tuiles_hist"]) <= SEUIL for g in m)} for k, m in (("temoin", [g for g in A.values() if not g["survit"]]), ("bras", [g for g in B.values() if not g["survit"]]))}}
    (R / "it7/morts_professeur.json").write_text(json.dumps(out, indent=1, ensure_ascii=False)); print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__": main()
