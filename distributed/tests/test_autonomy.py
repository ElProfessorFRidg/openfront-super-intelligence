"""Categorie 03 (sans materiel ni compte externe) : CTRL-07 chaine de diagnostic declenchee par le superviseur (dry = proposee, auto = executee dans le budget, annulable,
jamais deux chaines par machine), CTRL-08 retarget vers une version approuvee de compatibilite EGALE prouvee, CTRL-14 rapport periodique (prive + resume public filtre),
CTRL-02 propositions automatiques de campagnes (jamais lancees sans validation humaine). En processus, vraie base SQLite, planificateur reel."""
import json, os, pathlib, shutil, sys, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import pilot, ext_diag as X, ext_autonomy as A, ext_campaigns as C, extensions as EXT
from distributed.coordinator.store import J, L
from distributed.tests.test_coordinator03 import mk, enroll, syn, claim_one, finish, put_art, VER


def add_version(app, vid, status, compat, created):
    with app.store.tx() as db: db.execute("INSERT INTO versions(id,commit_sha,created,status,manifest,bundle_sha) VALUES(?,?,?,?,?,?)", (vid, "x", created, status, J({"version": vid, "compat": compat}), "z"))


class Retarget(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app); self.s = self.app.store
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_equal_compat_proven_dry_then_auto_with_trace_and_undo(self):
        add_version(self.app, "v_old", "revoked", dict(VER["compat"]), 0)
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", version="v_old")]})
        pilot.set_config(self.s, mode="dry")                  # le mode par defaut est `auto` depuis feat/coord-autonome : `dry` est explicite
        r = pilot.tick(self.app); self.assertEqual(r["applied"], 0)
        d = self.s.q1("SELECT * FROM decisions WHERE kind='retarget_version'"); self.assertEqual(d["applied"], 0); self.assertIn("v_test1", d["reason"]); self.assertIn("dry-run", d["reason"])
        self.assertEqual(self.s.q1("SELECT version FROM tasks WHERE id='t1'")["version"], "v_old")
        with self.s.tx() as db: db.execute("DELETE FROM decisions")
        pilot.set_config(self.s, mode="auto"); self.assertEqual(pilot.tick(self.app)["applied"], 1)
        self.assertEqual(self.s.q1("SELECT version FROM tasks WHERE id='t1'")["version"], "v_test1")              # version EXPLICITE, plus « latest »
        d = self.s.q1("SELECT * FROM decisions WHERE applied=1"); self.assertEqual(L(d["before"])["version"], "v_old"); self.assertEqual(L(d["after"])["version"], "v_test1"); self.assertEqual(L(d["after"])["proof"]["engine"], "e1")
        ev = [e for e in self.s.q("SELECT data FROM events WHERE type='task_control'") if "v_old -> v_test1" in (L(e["data"], {}) or {}).get("why", "")]; self.assertTrue(ev)   # causalite dans le journal
        pilot.undo(self.app, d["id"]); self.assertEqual(self.s.q1("SELECT version FROM tasks WHERE id='t1'")["version"], "v_old")

    def test_no_proof_never_automatic_and_never_during_execution(self):
        add_version(self.app, "v_dif", "revoked", {**VER["compat"], "engine": "e0"}, 0)       # moteur different : pas de preuve d'egalite
        add_version(self.app, "v_nom", "revoked", {}, 0)                                       # manifeste sans cles : aucune preuve
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1", version="v_dif"), syn("t2", version="v_nom")]})
        pilot.set_config(self.s, mode="auto"); r = pilot.tick(self.app); self.assertEqual(r["applied"], 0)
        self.assertEqual({x["id"]: x["version"] for x in self.s.q("SELECT id,version FROM tasks")}, {"t1": "v_dif", "t2": "v_nom"})
        self.assertTrue(all("compatibilité égale prouvée" in d["reason"] for d in self.s.q("SELECT reason FROM decisions WHERE kind='retarget_version'")))
        # tache deja en execution sur une version egale : jamais touchee
        add_version(self.app, "v_eq", "revoked", dict(VER["compat"]), 0)
        self.app.planner.submit({"experiment": {"id": "e2"}, "tasks": [syn("t3", version="v_eq")]}); self.app.planner.claim(self.w); self.app.planner.claim(self.w)
        st = self.s.q1("SELECT status FROM tasks WHERE id='t3'")["status"]
        if st in ("leased", "running"):
            self.assertEqual([o for o in pilot.observe(self.s) if o["subject"] == "t3" and o["kind"] == "retarget_version"], [])
            self.assertEqual(self.s.q1("SELECT version FROM tasks WHERE id='t3'")["version"], "v_eq")


class DiagSupervision(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app); self.s = self.app.store
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def fail(self, tid, err="ModuleNotFoundError: No module named torch"):
        self.app.planner.submit({"experiment": {"id": "e" + tid}, "tasks": [syn(tid)]}); t = claim_one(self.app, self.w, tid)
        finish(self.app, self.w, t, outcome="failed", error=err, exit_code=1); return pilot.incident_list(self.s)["incidents"][0]

    def answer(self, cid, results, repair=None):
        resp = {}; X.worker_response(self.app, self.w, resp); self.assertIn(cid, [d["correlation_id"] for d in resp["diagnose"]])
        X.route_result(self.app, {"body": {"correlation_id": cid, "results": results, **({"repair": repair} if repair else {})}, "worker": self.w})

    def test_dry_only_proposes(self):
        inc = self.fail("t1"); pilot.set_config(self.s, mode="dry"); pilot.tick(self.app)
        d = self.s.q1("SELECT * FROM decisions WHERE kind='diag_chain'"); self.assertEqual(d["applied"], 0); self.assertIn("dry-run", d["reason"]); self.assertEqual(d["subject"], f"incident:{inc['seq']}")
        self.assertIsNone(self.s.kv_get(f"diag.chain.{inc['seq']}")); self.assertEqual(self.s.kv_get("diag.open", {}), {})

    def test_auto_chain_repair_escalation_undo_and_one_chain_per_machine(self):
        inc = self.fail("t1"); pilot.set_config(self.s, mode="auto", budget_per_h=5); pilot.tick(self.app)
        v = X.chain_view(self.app, inc["seq"]); self.assertEqual(v["state"], "diagnostic_en_attente"); self.assertEqual(v["requests"][0]["ids"], ["python", "engine", "cache"])
        d = self.s.q1("SELECT * FROM decisions WHERE kind='diag_chain'"); self.assertEqual(d["applied"], 1); self.assertEqual(L(d["after"])["seq"], inc["seq"])
        # un 2e incident sur la MEME machine : aucune 2e chaine (ni par le superviseur, ni par l'admin)
        inc2 = self.fail("t2", "ENOSPC: No space left on device")
        pilot.tick(self.app); self.assertIsNone(self.s.kv_get(f"diag.chain.{inc2['seq']}"))
        with self.assertRaises(ValueError): X.chain_start(self.app, inc2["seq"])
        # diagnostic : cache corrompu -> reparation bornee executee par le superviseur (budget), puis seulement « a verifier »
        self.answer(v["requests"][0]["cid"], [{"diag": "python", "status": "ok", "detail": {}}, {"diag": "engine", "status": "ok", "detail": {}},
                                              {"diag": "cache", "status": "fail", "detail": {"corrupt": {"v_bad1": "illisible"}}}])
        self.assertEqual(X.chain_view(self.app, inc["seq"])["state"], "diagnostique")
        pilot.tick(self.app); self.assertEqual(self.s.q1("SELECT applied FROM decisions WHERE kind='diag_repair'")["applied"], 1)
        v = X.chain_view(self.app, inc["seq"]); self.assertEqual(v["state"], "reparation_demandee"); rc = [r for r in v["requests"] if r["repair"]][0]["cid"]
        pilot.tick(self.app); self.assertEqual(self.s.q1("SELECT COUNT(*) n FROM decisions WHERE kind='diag_repair'")["n"], 1)     # pas de 2e reparation
        # annulation de la reparation (pas encore executee par le worker)
        rd = self.s.q1("SELECT id FROM decisions WHERE kind='diag_repair'"); pilot.undo(self.app, rd["id"]); self.assertEqual(X._get(self.s, rc)["status"], "cancelled")
        self.assertEqual(self.s.kv_get("diag.open", {}), {}); self.assertEqual(X.chain_view(self.app, inc["seq"])["state"], "diagnostique")
        with self.assertRaises(ValueError): pilot.undo(self.app, rd["id"])
        self.assertNotEqual(pilot.incident_list(self.s)["incidents"][-1]["state"], "repare verifie")

    def test_repair_never_verified_without_success_and_escalation_is_recorded(self):
        inc = self.fail("t1", "ENOSPC: No space left on device"); pilot.set_config(self.s, mode="auto"); pilot.tick(self.app)
        v = X.chain_view(self.app, inc["seq"]); self.answer(v["requests"][0]["cid"], [{"diag": "disk", "status": "fail", "detail": {"free_gb": 0.1}, "recommendation": "liberer de l'espace"}])
        pilot.tick(self.app); e = self.s.q1("SELECT * FROM decisions WHERE kind='diag_escalation'"); self.assertEqual(e["applied"], 0); self.assertIn("liberer", e["reason"])
        self.assertEqual(self.s.q1("SELECT COUNT(*) n FROM decisions WHERE kind='diag_repair'")["n"], 0)               # rien a reparer cote worker : escalade seulement

    def test_scientific_commun_and_offline_are_not_chained(self):
        inc = self.fail("t1", "loss is nan"); self.assertEqual(inc["scope"], "scientifique"); self.assertEqual([o for o in pilot.observe(self.s) if o["kind"] == "diag_chain"], [])
        inc = self.fail("t2"); self.assertEqual(len([o for o in pilot.observe(self.s) if o["kind"] == "diag_chain"]), 1)
        with self.s.tx() as db: db.execute("UPDATE workers SET online=0 WHERE id=?", (self.w,))
        self.assertEqual([o for o in pilot.observe(self.s) if o["kind"] == "diag_chain"], [])                           # hors ligne : rien n'est force


# ---------------------------------------------------------------- campagnes et rapport
def cspec(init, cand, base, **kw):
    s = {"title": "PPO candidat A", "hypothesis": "Le candidat bat la reference sur cartes non vues", "baseline": {"sha": init}, "candidate": {"sha": cand}, "stages": ["smoke", "paired"],
         "eval": {"maps": "heldout", "difficulties": "Medium", "per": 1, "bots": "12", "envs": 2}, "seeds": {"base": base, "paired": 2}, "stop": {"max_failed_shards": 1, "max_hours": 48},
         "promotion": {"alpha": 0.2, "min_net_wins": 1}, "budget": {"games": 1000, "seconds": 600}}
    s.update(kw); return s


class Autonomy(unittest.TestCase):
    def setUp(self):
        self.app, self.tmp = mk(); self.s = self.app.store; self.w = enroll(self.app); self.a = put_art(self.app, b"ckpt A " * 60); self.b = put_art(self.app, b"ckpt B " * 60)
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def finished(self, base, title, b_only, a_only, p):
        v = C.create(self.app, cspec(self.a, self.b, base, title=title)); self.assertTrue(v["ok"], v); cid = v["id"]
        st = L(self.s.q1("SELECT state FROM campaigns WHERE id=?", (cid,))["state"]); st["aggregates"] = {"paired": {"n": 8, "a_wins": 3, "b_wins": 4, "b_only": b_only, "a_only": a_only, "net_wins": b_only - a_only, "p": p, "shards": 2}}
        st["gate"] = "ouverte" if b_only - a_only >= 1 and p < 0.2 else "fermee"
        with self.s.tx() as db: db.execute("UPDATE campaigns SET status='terminee', state=? WHERE id=?", (J(st), cid))
        return cid

    def n_tasks(self): return self.s.q1("SELECT COUNT(*) n FROM tasks")["n"]

    def test_proposals_inconclusive_and_missing_confirmation_never_launched(self):
        inc = self.finished(5_000_000, "non concluante", 3, 2, 1.0); gain = self.finished(6_000_000, "gagnante", 9, 0, 0.004); reg = self.finished(7_000_000, "regression", 0, 9, 0.004)
        n0 = self.n_tasks(); camps0 = self.s.q1("SELECT COUNT(*) n FROM campaigns")["n"]
        added = A.scan(self.app); kinds = {p["source"]: p["kind"] for p in added}
        self.assertEqual(kinds, {inc: "extension_non_concluante", gain: "confirmation_manquante"})                    # la regression n'est PAS « etendue »
        self.assertEqual((self.n_tasks(), self.s.q1("SELECT COUNT(*) n FROM campaigns")["n"]), (n0, camps0))            # PROPOSITIONS : rien cree
        for p in added:
            self.assertEqual(p["status"], "proposee"); self.assertTrue(p["preview"]["ok"], p["preview"]); self.assertGreater(p["preview"]["cost"]["games"], 0)
            self.assertEqual(p["spec"]["candidate"], {"sha": self.b}); self.assertEqual(p["spec"]["stages"], ["smoke", "paired"])
            self.assertTrue(all(r["lo"] > 7_000_000 for r in p["preview"]["seed_ranges"]))                              # graines disjointes des campagnes existantes
        ranges = [r for p in added for r in p["preview"]["seed_ranges"]]
        self.assertFalse(any(x is not y and x["lo"] <= y["hi"] and y["lo"] <= x["hi"] for x in ranges for y in ranges))   # et entre propositions
        self.assertEqual(A.scan(self.app), [])                                                                          # idempotent
        # validation humaine : revalidation puis creation par le chemin normal
        code, r = EXT.dispatch(self.app, "POST", f"/api/v1/x/autonomy/proposals/{added[0]['id']}/accept", {}, {}, "admin"); self.assertEqual(code, 200)
        self.assertGreater(self.n_tasks(), n0); self.assertEqual(A._find(self.s, added[0]["id"])["status"], "lancee")
        with self.assertRaises(ValueError): A.accept(self.app, added[0]["id"])
        A.reject(self.app, added[1]["id"]); self.assertEqual(A._find(self.s, added[1]["id"])["status"], "rejetee")

    def test_invalid_proposal_kept_with_errors_and_depth_bounded(self):
        cid = self.finished(5_000_000, "non concluante", 3, 2, 1.0); self.s.q("SELECT 1")
        with self.s.tx() as db: db.execute("DELETE FROM tasks WHERE id=?", (f"{cid}.train",))
        sp = L(self.s.q1("SELECT spec FROM campaigns WHERE id=?", (cid,))["spec"]); sp.pop("candidate"); sp["train"] = {"init": {"sha": self.a}, "updates": 2, "envs": 1, "T": 8}; sp["stages"] = ["smoke", "train", "paired"]
        with self.s.tx() as db: db.execute("UPDATE campaigns SET spec=? WHERE id=?", (J(sp), cid))
        p = A.scan(self.app)[0]; self.assertFalse(p["preview"]["ok"]); self.assertIn("checkpoint du candidat introuvable", p["preview"]["errors"][0]); self.assertEqual(p["spec"], {})
        with self.assertRaises(ValueError): A.accept(self.app, p["id"])

    def test_report_deltas_gains_regressions_ic_private_and_public_filtered(self):
        self.finished(5_000_000, "gagnante secrete", 9, 0, 0.004); self.finished(6_000_000, "regression", 0, 9, 0.004); self.finished(7_000_000, "non concluante", 3, 2, 1.0)
        A.scan(self.app); self.app.planner.submit({"experiment": {"id": "ex"}, "tasks": [syn("t1")]}); t = claim_one(self.app, self.w, "t1"); finish(self.app, self.w, t, result={"summary": "ok"})
        rep = A.build_report(self.app); cl = {c["title"]: c for c in rep["campagnes"]}
        g = cl["gagnante secrete"]["resultats"][0]; self.assertEqual(g["classe"], "gain"); self.assertEqual(g["ic95_part_candidat"][0] > 0.5, True)
        self.assertEqual(cl["regression"]["resultats"][0]["classe"], "regression"); nc = cl["non concluante"]["resultats"][0]; self.assertEqual(nc["classe"], "non_concluant"); self.assertLess(nc["ic95_part_candidat"][0], 0.5)
        self.assertEqual(len(rep["gains"]), 1); self.assertEqual(len(rep["regressions"]), 1); self.assertEqual(rep["taches"]["synthetic"]["succeeded"]["n"], 1)
        self.assertEqual(len(rep["propositions"]), 2); self.assertTrue(all(p["cout_estime"] for p in rep["propositions"]))
        pub = A.public_summary(rep); txt = json.dumps(pub)
        self.assertNotIn("secrete", txt); self.assertNotIn(self.w, txt); self.assertEqual(pub["propositions"]["n"], 2); self.assertIn("non_concluant", txt)       # non concluant publie tel quel
        # delta : un 2e rapport sans changement ne re-annonce ni gain ni regression
        rep2 = A.build_report(self.app, time.time() + 5); self.assertEqual((rep2["gains"], rep2["regressions"], rep2["taches"]), ([], [], {}))
        # la porte retient un resume qui contiendrait un chemin personnel
        bad = json.loads(json.dumps(rep)); bad["campagnes"][0]["id"] = "/home/alice/ofsi/x"; bad["campagnes"][0]["nouveau_ou_modifie"] = True
        self.assertTrue(A.public_summary(bad).get("retenu"))
        # routes (lecture) et tick periodique
        code, r = EXT.dispatch(self.app, "GET", "/api/v1/x/autonomy/report", {}, {}, "read"); self.assertEqual((code, r["id"]), (200, rep2["id"]))
        self.assertEqual(EXT.dispatch(self.app, "GET", "/api/v1/x/autonomy/report/public", {}, {}, "read")[0], 200)
        self.assertEqual(len(EXT.dispatch(self.app, "GET", "/api/v1/x/autonomy/reports", {}, {}, "read")[1]["reports"]), 2)

    def test_tick_generates_when_due_only_and_respects_off(self):
        self.s.kv_set("autonomy.config", {"report_every_s": 3600}); pilot.set_config(self.s, mode="off"); A.tick(self.app); self.assertIsNone(A.latest(self.s))
        pilot.set_config(self.s, mode="dry"); self.app.planner.submit({"experiment": {"id": "ex"}, "tasks": [syn("t1")]}); A.tick(self.app); r1 = A.latest(self.s); self.assertIsNotNone(r1)
        A.tick(self.app); self.assertEqual(A.latest(self.s)["id"], r1["id"]); A.tick(self.app, time.time() + 4000); self.assertNotEqual(A.latest(self.s)["id"], r1["id"])



def setUpModule():       # les campagnes du depot ne doivent pas ajouter de taches dans les bases de ces tests
    import tempfile
    global _camp; from distributed.coordinator import ext_continuous as EC; _camp, EC.DIR = EC.DIR, tempfile.mkdtemp(prefix="ofsi_nocamp_")


def tearDownModule():
    from distributed.coordinator import ext_continuous as EC; EC.DIR = _camp


if __name__ == "__main__":
    unittest.main()
