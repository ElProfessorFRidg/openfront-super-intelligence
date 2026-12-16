"""Non-regression du banc de charge : petit scenario REEL (coordinateur en sous-processus, workers, navigateurs WebSocket, lecteurs HTTP) -> zero erreur, aucun evenement perdu
ni duplique, latences de livraison bornees. Le rapport chiffre complet est dans docs/LOAD_TEST_REPORT.md (scenario plus gros, a refaire sur la machine cible).
Lancer : python -m unittest distributed.tests.test_loadtest -v"""
import unittest
from distributed.tests import loadtest


class Load(unittest.TestCase):
    def test_small_real_scenario(self):
        r = loadtest.run(workers=8, nws=4, pollers=2, duration=8, event_rate=4, hb=2, log=lambda *a: None)
        self.assertEqual(r["errors"], 0, r); self.assertEqual(r["websocket"]["duplicates"], 0); self.assertEqual(r["websocket"]["clients_dropped"], 0)
        self.assertTrue(r["integrity"]["all_clients_received_every_event"], r["integrity"]); self.assertGreater(r["websocket"]["delivery_ms"]["n"], 50)
        self.assertLess(r["websocket"]["delivery_ms"]["p95"], 1500); self.assertLess(r["http_ms"]["status"]["p95"], 1500); self.assertLess(r["http_ms"]["heartbeat"]["p95"], 1500)
        self.assertIn("Charge réelle", loadtest.markdown(r))


if __name__ == "__main__":
    unittest.main()
