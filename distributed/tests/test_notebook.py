"""Categories 05/06 : carnet de recherche en ajout seul (declencheurs SQLite, scan de confidentialite) et protocole sequentiel SPRT preenregistre. Vraie base SQLite, en processus."""
import math, os, pathlib, shutil, sqlite3, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import ext_notebook as N, extensions as EXT, sequential as Q
from distributed.tests.test_coordinator03 import mk


def call(app, method, path, body=None, qs=None):
    r = EXT.dispatch(app, method, path, qs or {}, body or {}, "admin"); assert r is not None, path; return r


class Notebook(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.s = self.app.store
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_append_only_timestamped_and_linked(self):
        a = call(self.app, "POST", "/api/v1/x/notebook", {"kind": "tache", "ref": "t_1", "text": "Courbe de perte plate apres 20 MAJ."})[1]
        b = call(self.app, "POST", "/api/v1/x/notebook", {"kind": "modele", "ref": "a" * 64, "text": "Candidat a prolonger."})[1]
        c = call(self.app, "POST", "/api/v1/x/notebook", {"kind": "tache", "ref": "t_1", "text": "Correction : 25 MAJ, pas 20.", "corrige": a["seq"]})[1]
        self.assertTrue(a["seq"] < b["seq"] < c["seq"]); self.assertGreater(a["t"], 0)
        notes = call(self.app, "GET", "/api/v1/x/notebook", qs={"kind": ["tache"], "ref": ["t_1"]})[1]["notes"]
        self.assertEqual([n["seq"] for n in notes], [c["seq"], a["seq"]]); self.assertEqual(notes[0]["corrige"], a["seq"]); self.assertIn("20 MAJ", notes[1]["text"])     # l'ancienne reste lisible
        self.assertEqual(len(call(self.app, "GET", "/api/v1/x/notebook", qs={"q": ["candidat"]})[1]["notes"]), 1)
        for sql in ("UPDATE nb_notes SET text='x'", "DELETE FROM nb_notes"):
            with self.assertRaises(sqlite3.DatabaseError): self.s.db.execute(sql)
        self.assertEqual(len(call(self.app, "GET", "/api/v1/x/notebook")[1]["notes"]), 3)

    def test_secrets_paths_and_bad_input_refused_nothing_written(self):
        for text in ("jeton ghp_" + "a" * 36 + " a ne pas garder", "voir /home/alice/secret/notes.txt", "Authorization: Bearer " + "x" * 40, "serveur 192.168.1.20"):
            with self.assertRaises(ValueError, msg=text): call(self.app, "POST", "/api/v1/x/notebook", {"kind": "general", "ref": "g", "text": text})
        for body in ({"kind": "inconnu", "ref": "g", "text": "x"}, {"kind": "general", "ref": "g", "text": "  "}, {"kind": "general", "ref": "g", "text": "x" * 5000},
                     {"kind": "general", "ref": "g", "text": "x", "corrige": 999}, {"kind": "protocole", "ref": "g", "text": "x"}):
            with self.assertRaises(ValueError, msg=body): call(self.app, "POST", "/api/v1/x/notebook", body)
        self.assertEqual(len(call(self.app, "GET", "/api/v1/x/notebook")[1]["notes"]), 0)


class Sequential(unittest.TestCase):
    P = {"experiment": "e1", "group": "g1", "alpha": 0.05, "beta": 0.2, "p1": 0.7, "max_discordant": 40}

    def setUp(self): self.app, self.tmp = mk(); self.s = self.app.store
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)
    def ev(self, b, c): return call(self.app, "GET", "/api/v1/x/sequential/evaluate", qs={"experiment": ["e1"], "group": ["g1"], "b": [str(b)], "c": [str(c)]})[1]

    def test_pure_sprt_matches_wald_formulas(self):
        bd = Q.bounds(0.05, 0.2); self.assertAlmostEqual(bd["upper"], math.log(0.8 / 0.05)); self.assertAlmostEqual(bd["lower"], math.log(0.2 / 0.95))
        r = Q.sprt(12, 2, 0.05, 0.2, 0.7, 40); self.assertAlmostEqual(r["llr"], 12 * math.log(1.4) + 2 * math.log(0.6)); self.assertEqual(r["decision"], "B_meilleur")
        self.assertEqual(Q.sprt(0, 6, 0.05, 0.2, 0.7, 40)["decision"], "pas_d_avantage"); self.assertEqual(Q.sprt(3, 3, 0.05, 0.2, 0.7, 40)["decision"], "continuer")
        self.assertEqual(Q.sprt(6, 6, 0.05, 0.2, 0.7, 12)["decision"], "tronque_non_concluant")                     # troncature : jamais une victoire
        for bad in ((0, 0.2, 0.7, 40), (0.05, 0, 0.7, 40), (0.05, 0.2, 0.5, 40), (0.05, 0.2, 1, 40), (0.05, 0.2, 0.7, 2), (0.05, 0.2, 0.7, 40.0), (True, 0.2, 0.7, 40)):
            with self.assertRaises(ValueError): Q.canonical(*bad)

    def test_no_early_stop_without_preregistered_protocol_and_protocol_is_final(self):
        r = self.ev(20, 0); self.assertFalse(r["autorise"]); self.assertIn("aucun arret anticipe", r["raison"])
        a = call(self.app, "POST", "/api/v1/x/sequential/preregister", self.P)[1]; self.assertEqual(len(a["sha"]), 64); self.assertEqual(a["protocol"]["p1"], 0.7)
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/sequential/preregister", {**self.P, "alpha": 0.1})               # jamais remplace
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/sequential/preregister", {**self.P, "group": "g2", "p1": 0.4})
        r = self.ev(12, 2); self.assertTrue(r["autorise"]); self.assertEqual(r["decision"], "B_meilleur"); self.assertEqual(r["sha"], a["sha"]); self.assertGreater(r["preenregistre_le"], 0)
        self.assertEqual(self.ev(3, 3)["decision"], "continuer")
        notes = call(self.app, "GET", "/api/v1/x/notebook", qs={"kind": ["protocole"]})[1]["notes"]; self.assertEqual(len(notes), 1); self.assertIn(a["sha"][:12], notes[0]["text"])
        with self.assertRaises(sqlite3.DatabaseError): self.s.db.execute("DELETE FROM nb_notes WHERE kind='protocole'")


if __name__ == "__main__": unittest.main()
