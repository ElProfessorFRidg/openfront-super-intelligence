"""Categorie 09 : suivi de livraison (delivery.json), registre ADR, routes /api/v1/x/governance, suggestions append-only jamais executees.
Tests en processus sur une vraie base SQLite temporaire (sans HTTP)."""
import json, os, pathlib, shutil, sqlite3, subprocess, sys, tempfile, unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import ext_governance as G, extensions as EXT
from distributed.coordinator.server import App

ADMIN = "g" * 32
GOV = ROOT / "docs" / "governance"
ETATS = {"proposé", "en cours", "livré", "validé"}
CATS = {f"{i:02d}" for i in range(1, 10)}
DELIVERY = json.loads((GOV / "delivery.json").read_text(encoding="utf-8"))


class DeliveryTests(unittest.TestCase):
    def test_champs_obligatoires_et_types(self):
        for l in DELIVERY["lots"]:
            for k in ("id", "categorie", "titre", "responsable", "dependances", "criteres_acceptation", "tests", "etat", "validation_independante", "resultats_negatifs"):
                self.assertIn(k, l, l.get("id"))
            self.assertIsInstance(l["id"], str); self.assertTrue(l["titre"].strip(), l["id"]); self.assertTrue(l["responsable"].strip(), l["id"])
            for k in ("dependances", "criteres_acceptation", "tests", "resultats_negatifs"): self.assertIsInstance(l[k], list, f"{l['id']}.{k}")
            self.assertTrue(l["criteres_acceptation"], f"{l['id']} sans critere d'acceptation")

    def test_ids_uniques_et_categories_valides(self):
        ids = [l["id"] for l in DELIVERY["lots"]]
        self.assertEqual(len(ids), len(set(ids)), "identifiants de lot en double")
        for l in DELIVERY["lots"]: self.assertIn(l["categorie"], CATS, l["id"])
        self.assertEqual({l["categorie"] for l in DELIVERY["lots"]}, CATS, "chaque categorie 01-09 doit avoir au moins un lot")

    def test_etats_autorises(self):
        self.assertEqual(set(DELIVERY["etats_autorises"]), ETATS)
        for l in DELIVERY["lots"]: self.assertIn(l["etat"], ETATS, l["id"])

    def test_valide_exige_validation_independante(self):
        for l in DELIVERY["lots"]:
            if l["etat"] != "validé": continue
            v = l.get("validation_independante")
            self.assertIsInstance(v, dict, f"{l['id']} : 'validé' sans validation independante")
            self.assertTrue(str(v.get("relecteur", "")).strip(), l["id"])
            self.assertNotEqual(v.get("relecteur"), l["responsable"], f"{l['id']} : relecteur = responsable")

    def test_dependances_existent_et_sans_cycle(self):
        deps = {l["id"]: l["dependances"] for l in DELIVERY["lots"]}
        for k, ds in deps.items():
            for d in ds: self.assertIn(d, deps, f"{k} depend de {d} inexistant")
        state = {}
        def visit(n):
            if state.get(n) == 1: self.fail(f"cycle de dependances au lot {n}")
            if state.get(n) == 2: return
            state[n] = 1
            for d in deps[n]: visit(d)
            state[n] = 2
        for n in deps: visit(n)

    def test_tests_lies_existent(self):
        for l in DELIVERY["lots"]:
            for t in l["tests"]:
                self.assertTrue((ROOT / t).is_file(), f"{l['id']} : test lie introuvable {t}")

    def test_lot_livre_ou_valide_a_des_tests_ou_une_justification(self):
        for l in DELIVERY["lots"]:
            if l["etat"] in ("livré", "validé"):
                self.assertTrue(l["tests"] or l["resultats_negatifs"], f"{l['id']} : livre sans test ni resultat negatif documente")

    def test_rien_n_est_valide_sans_validation(self):
        self.assertFalse([l["id"] for l in DELIVERY["lots"] if l["etat"] == "validé"], "aucun lot ne doit etre 'validé' sans validation independante")


class AdrTests(unittest.TestCase):
    def test_adr_statuts_connus_et_comptes(self):
        adr = G._count_adr()
        self.assertGreater(adr["total"], 0)
        self.assertNotIn("erreur", adr)
        self.assertNotIn("inconnu", adr["par_statut"], "une entree ADR n'a pas de ligne « - Statut : »")
        self.assertTrue(set(adr["par_statut"]) <= set(G.ADR_STATUTS), adr["par_statut"])
        self.assertEqual(sum(adr["par_statut"].values()), adr["total"])


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ofsi_gov_")
        self.app = App(pathlib.Path(self.tmp) / "c", ADMIN); G._ensure(self.app)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, method, path, body=None, role="admin"):
        return EXT.dispatch(self.app, method, path, {}, body or {}, role)

    def test_page_declaree(self):
        self.assertEqual(G.PAGE, {"key": "suivi", "label": "Suivi", "icon": "check", "module": "pages/governance.js"})
        self.assertTrue((ROOT / "distributed/coordinator/web/js/pages/governance.js").is_file())
        self.assertIn(G.PAGE, EXT.pages())

    def test_get_gouvernance(self):
        code, out = self.call("GET", "/api/v1/x/governance", role="read")
        self.assertEqual(code, 200)
        for k in ("lots", "compte", "adr", "suggestions", "etats"): self.assertIn(k, out)
        self.assertEqual(sum(out["compte"]["par_etat"].values()), len(DELIVERY["lots"]))
        self.assertIsNone(out["erreur"])

    def test_post_suggestion_statut_propose_et_visible(self):
        code, out = self.call("POST", "/api/v1/x/governance/suggestions", {"titre": "Test accessibilite", "texte": "Auditer le contraste", "categorie": "02", "lot": "02-A", "auteur": "rev"})
        self.assertEqual(code, 201)
        self.assertEqual(out["statut"], "proposé"); self.assertFalse(out["executee"])
        _, g = self.call("GET", "/api/v1/x/governance", role="read")
        self.assertEqual([s["id"] for s in g["suggestions"]], [out["id"]])
        self.assertEqual(g["suggestions"][0]["statut"], "proposé")

    def test_post_invalide_refuse(self):
        bad = [{"titre": "", "texte": "x"}, {"titre": "t", "texte": ""}, {"titre": "t", "texte": "x", "categorie": "10"},
               {"titre": "t", "texte": "x", "lot": "rm -rf"}, {"titre": "t" * 201, "texte": "x"}, {"titre": "t", "texte": "x" * 5001}]
        for b in bad:
            code, out = self.call("POST", "/api/v1/x/governance/suggestions", b)
            self.assertEqual(code, 400, b); self.assertIn("error", out)
        self.assertEqual(self.app.store.q("SELECT COUNT(*) AS n FROM governance_suggestions")[0]["n"], 0)

    def test_methode_non_routee(self):
        self.assertIsNone(self.call("DELETE", "/api/v1/x/governance/suggestions"))
        self.assertIsNone(self.call("PUT", "/api/v1/x/governance"))

    def test_suggestion_jamais_executee(self):
        # Aucun appel systeme ne doit etre possible pendant le depot ni la lecture.
        boom = AssertionError("une suggestion a declenche une execution")
        with mock.patch.object(subprocess, "run", side_effect=boom), mock.patch.object(subprocess, "Popen", side_effect=boom), \
             mock.patch.object(os, "system", side_effect=boom):
            code, _ = self.call("POST", "/api/v1/x/governance/suggestions", {"titre": "Supprimer la base", "texte": "rm -rf data"})
            self.assertEqual(code, 201)
            self.call("GET", "/api/v1/x/governance", role="read")

    def test_module_sans_chemin_d_execution(self):
        src = (ROOT / "distributed/coordinator/ext_governance.py").read_text(encoding="utf-8")
        for mot in ("subprocess", "os.system", "os.popen", "eval(", "exec(", "urllib", "socket"):
            self.assertNotIn(mot, src, f"ext_governance.py ne doit pas contenir {mot}")

    def test_append_only_en_base(self):
        self.call("POST", "/api/v1/x/governance/suggestions", {"titre": "a", "texte": "b"})
        db = self.app.store.db
        with self.assertRaises(sqlite3.DatabaseError):
            db.execute("UPDATE governance_suggestions SET statut='validé'")
        with self.assertRaises(sqlite3.DatabaseError):
            db.execute("DELETE FROM governance_suggestions")
        self.assertEqual(self.app.store.q1("SELECT statut FROM governance_suggestions")["statut"], "proposé")


if __name__ == "__main__":
    unittest.main()
