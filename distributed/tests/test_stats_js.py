"""Statistiques du comparateur (JavaScript) verifiees contre des references independantes : Wilson (valeurs publiees), McNemar exact identique a celui du coordinateur
(grille complete), difference appariee, lissage exponentiel, export CSV. Ignore si Node est absent.
Lancer : python -m unittest distributed.tests.test_stats_js -v"""
import json, math, pathlib, shutil, subprocess, unittest
from distributed.coordinator.server import mcnemar_exact
from distributed.coordinator import sequential as Q

STATS = pathlib.Path(__file__).resolve().parents[1] / "coordinator" / "web" / "js" / "stats.js"


def node(expr):
    code = f"import * as S from '{STATS.as_uri()}'; console.log(JSON.stringify({expr}))"
    r = subprocess.run(["node", "--input-type=module", "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=60)         # par stdin : la ligne de commande Windows est limitee (WinError 206)
    if r.returncode: raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(shutil.which("node"), "Node absent")
class StatsJs(unittest.TestCase):
    def test_wilson_reference_values(self):
        lo, hi = node("S.wilson(8,10)"); self.assertAlmostEqual(lo, 0.4902, 3); self.assertAlmostEqual(hi, 0.9433, 3)       # Wilson 1927 / tables usuelles
        lo, hi = node("S.wilson(0,10)"); self.assertEqual(lo, 0); self.assertAlmostEqual(hi, 0.2775, 3)
        lo, hi = node("S.wilson(100,100)"); self.assertAlmostEqual(lo, 0.9630, 3); self.assertEqual(hi, 1)
        self.assertEqual(node("S.wilson(0,0)"), [None, None])                                                                  # pas de donnees : indisponible, pas zero

    def test_mcnemar_identical_to_coordinator_on_full_grid(self):
        grid = [(b, c) for b in range(0, 41) for c in range(0, 41)]
        js = node("[" + ",".join(f"S.mcnemarExact({b},{c})" for b, c in grid) + "]")
        for (b, c), v in zip(grid, js): self.assertAlmostEqual(v, mcnemar_exact(b, c), places=12, msg=(b, c))
        self.assertEqual(node("S.mcnemarExact(0,0)"), 1)

    def test_paired_difference_and_smoothing_and_csv(self):
        d = node("S.pairedDiff(30,10,100)"); self.assertAlmostEqual(d["d"], 0.2); self.assertAlmostEqual(d["lo"], 0.0824, 3); self.assertAlmostEqual(d["hi"], 0.3176, 3)
        self.assertEqual(node("S.pairedDiff(0,0,0)"), {"d": None, "lo": None, "hi": None})
        e = node("S.ema([1,2,3,4],3)"); self.assertEqual([round(x, 3) for x in e], [1, 1.5, 2.25, 3.125]); self.assertEqual(node("S.ema([1,2,3],1)"), [1, 2, 3])        # fenetre 1 = brut
        self.assertEqual(node("S.toCsv([{a:'x,y',b:'q\"'}],['a','b'])"), 'a,b\n"x,y","q"""\n')
        self.assertNotEqual(node("S.protocolKey({maps:'a',per:8})"), node("S.protocolKey({maps:'a',per:9})"))                 # protocoles differents ne se melangent pas


    def test_pareto_filters_and_svg_export(self):
        f = node("S.paretoFront([{cost:10,p:.5},{cost:20,p:.4},{cost:30,p:.7},{cost:null,p:.99},{cost:10,p:.5}]).map(q=>q.pareto)")
        self.assertEqual(f, [True, False, True, False, True])                                                                  # meme resultat que ext_reports.pareto_front
        k = "maps=World|difficulties=Easy|per=8|bots=10|seed0=1|max_steps=500|sample=true"; k2 = k.replace("seed0=1", "seed0=2")
        self.assertEqual(node(f"S.parseProtocol('{k}').seed0"), "1")
        self.assertEqual(node(f"S.filterProtocols(['{k}','{k2}'],{{seed0:'2'}})"), [k2]); self.assertEqual(len(node(f"S.filterProtocols(['{k}','{k2}'],{{}})")), 2)
        self.assertEqual(node(f"S.filterProtocols(['{k}','{k2}'],{{seed0:'9'}})"), [])                                           # filtre vide : liste vide, pas de repli silencieux
        t = node("S.inlineVars('<g fill=\"var(--acc)\" stroke=\"var(--zz, #123)\" a=\"var(--no)\"/>', n => ({'--acc': '#4fd1c5'})[n] || '')")
        self.assertEqual(t, '<g fill="#4fd1c5" stroke="#123" a="#888"/>')
        s = node("S.svgStandalone('<svg viewBox=\"0 0 10 5\" width=\"3\"><g/></svg>', {w: 10, h: 5, bg: '#fff'})")
        self.assertTrue(s.startswith('<?xml')); self.assertIn('xmlns="http://www.w3.org/2000/svg"', s); self.assertIn('width="10" height="5"', s); self.assertIn('<rect width="100%" height="100%" fill="#fff"/>', s)
        self.assertNotIn("var(", s); self.assertEqual(s.count("width=\"3\""), 0)


    def test_sprt_identical_to_python_on_grid_and_dag_svg(self):
        protos = [(0.05, 0.2, 0.7, 40), (0.01, 0.1, 0.6, 200), (0.1, 0.3, 0.9, 12)]
        grid = [(b, c) for b in range(0, 31, 3) for c in range(0, 31, 3)]
        seen = set()
        for a, be, p1, mx in protos:
            js = node("[" + ",".join(f"S.sprt({b},{c},{{alpha:{a},beta:{be},p1:{p1},max_discordant:{mx}}})" for b, c in grid) + "]")
            for (b, c), v in zip(grid, js):
                py = Q.sprt(b, c, a, be, p1, mx); self.assertEqual(v["decision"], py["decision"], (b, c, a, be, p1, mx)); self.assertAlmostEqual(v["llr"], py["llr"], places=9)
                self.assertAlmostEqual(v["upper"], py["upper"], places=12); self.assertAlmostEqual(v["lower"], py["lower"], places=12); self.assertEqual(v["n_discordantes"], py["n_discordantes"]); seen.add(v["decision"])
        self.assertEqual(seen, {"B_meilleur", "pas_d_avantage", "continuer", "tronque_non_concluant"})                # les 4 issues sont exercees
        x = node("S.dagSvg([{id:'c.smoke',stage:'smoke',deps:[]},{id:'c.train',stage:'train',deps:['c.smoke','sha:abc123'],unit:'decisions',est_cost:100},{id:'c.paired.00',stage:'paired',deps:['c.smoke','c.train'],unit:'games',est_cost:4},{id:'c.paired.01',stage:'paired',deps:['c.smoke','c.train'],unit:'games',est_cost:4},{id:'c.aggregate.paired',stage:'aggregate',deps:['c.paired.00','c.paired.01']}])")
        self.assertTrue(x.startswith("<svg ")); self.assertNotIn("var(", x); self.assertIn("paired × 2", x); self.assertIn("entrée sha:abc123", x); self.assertIn("8 games", x)
        self.assertEqual(x.count("<rect"), 5); self.assertEqual(x.count("<path d=\"M"), 6)                      # 5 etapes/entrees ; aretes : smoke->train, sha->train, smoke->paired, train->paired, paired->agregation (+ fleche dans defs)
        self.assertNotIn("<script", node("S.dagSvg([{id:'a',stage:'<script>',deps:[]}])")); self.assertTrue(node("S.dagSvg([])").startswith("<svg "))

    def test_table_svg_and_heat_fill_for_heatmap_export(self):
        self.assertEqual(node("[S.heatFill(0),S.heatFill(1),S.heatFill(null),S.heatFill(7)]"), ["#f1f5f9", "#2dd4bf", "#e5e7eb", "#2dd4bf"])      # borne a [0,1], null = neutre
        x = node("S.tableSvg({title:'T<&>',cols:['Facile','Moyen'],rows:[{head:'agent \"a\"',cells:[{text:'50 %',sub:'5/10',fill:S.heatFill(.5)},null]}],note:'n'})")
        self.assertTrue(x.startswith("<svg ")); self.assertNotIn("var(", x); self.assertIn("T&lt;&amp;&gt;", x); self.assertIn("agent &quot;a&quot;", x)
        self.assertEqual(x.count("indisponible"), 1); self.assertIn("5/10", x)                                                      # cellule absente : « indisponible », jamais 0
        self.assertEqual(x.count("<rect"), 2); self.assertIn('viewBox="0 0 ', x)
        self.assertNotIn("<script", node("S.tableSvg({rows:[{head:'<script>',cells:[]}]})"))


if __name__ == "__main__":
    unittest.main()
