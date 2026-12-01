"""Statistiques du comparateur (JavaScript) verifiees contre des references independantes : Wilson (valeurs publiees), McNemar exact identique a celui du coordinateur
(grille complete), difference appariee, lissage exponentiel, export CSV. Ignore si Node est absent.
Lancer : python -m unittest distributed.tests.test_stats_js -v"""
import json, math, pathlib, shutil, subprocess, unittest
from distributed.coordinator.server import mcnemar_exact

STATS = pathlib.Path(__file__).resolve().parents[1] / "coordinator" / "web" / "js" / "stats.js"


def node(expr):
    code = f"import * as S from '{STATS.as_uri()}'; console.log(JSON.stringify({expr}))"
    r = subprocess.run(["node", "--input-type=module", "-"], input=code, capture_output=True, text=True, timeout=60)         # par stdin : la ligne de commande Windows est limitee (WinError 206)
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


if __name__ == "__main__":
    unittest.main()
