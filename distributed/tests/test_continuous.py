"""Campagnes continues (ext_continuous) : equivalence avec la recette reellement executee en production (keepbusy it6), plafond, pause, dry, annulation, adoption.
EN PROCESSUS, SQLite temporaire, aucun reseau."""
import copy, json, os, pathlib, tempfile, time, unittest

os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0")
from distributed.coordinator.server import App
from distributed.coordinator import pilot, ext_continuous as EC
from distributed.coordinator.store import L

HW = {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True}
FIX = pathlib.Path(__file__).parent / "fixtures" / "dagger_it6_s749.json"


def spec(cid="camp_test", cap=60, per=10, **kw):
    s = {"schema": "ofsi-campagne-continue/1", "id": cid, "version": 1, "enabled": True, "title": "t", "experiment": {"id": "exp_" + cid, "title": "t", "priority": 5},
         "recipe": {"id": cid + "_s{seed}", "kind": "synthetic", "params": {"steps": 1, "seed": "{seed}"}, "est_cost": 10}, "seeds": {"start": 100, "step": 1},
         "per_task": per, "unit": "decisions", "cap": cap, "min_ready": 2, "max_ready": 4, "max_per_tick": 3}
    s.update(kw); return s


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ofsi_cont_"); self.camp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_campaigns_")); self._dir = EC.DIR; EC.DIR = self.camp
        self.app = App(self.dir, ""); self.s, self.p = self.app.store, self.app.planner
        self.s.add_version({"version": "v1", "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status="approved")

    def tearDown(self):
        EC.DIR = self._dir
        try: self.s.db.close()
        except Exception: pass

    def write(self, sp): (self.camp / (sp["id"] + ".json")).write_text(json.dumps(sp))

    def worker(self, name):
        tok = self.s.create_enroll(name); wid, _ = self.s.enroll(tok, name, dict(HW))
        with self.s.tx() as db: db.execute("UPDATE workers SET agent='3.4' WHERE id=?", (wid,))
        return wid

    def ids(self, eid="exp_camp_test"): return sorted(r["id"] for r in self.s.q("SELECT id FROM tasks WHERE experiment_id=?", (eid,)))
    def finish_all(self, w):
        while True:
            c = self.p.claim(w)
            if not c.get("task"): return
            self.p.complete(w, {"task_id": c["task"]["id"], "lease_id": c["task"]["lease_id"], "result_id": "r_" + c["task"]["id"], "outcome": "succeeded", "result": {"summary": "ok"}})


class Equivalence(unittest.TestCase):
    def test_recipe_identical_to_task_run_in_production(self):
        """La campagne versionnee reproduit EXACTEMENT la tache dagger_it6_s749 reellement soumise par keepbusy et executee en prod : comparaison de la ligne STOCKEE
        par le coordinateur (hors placement : une liste blanche `allow` au lieu d'un epinglage nominatif)."""
        prod = json.loads(FIX.read_text()); specs, bad = EC.load_specs(EC.DIR); self.assertEqual(bad, {}); sp = specs["dagger_it6"]
        self.assertEqual(sp["allow"], prod["placement"]["workers"], "memes machines autorisees que keepbusy")
        self.assertEqual((sp["per_task"], sp["cap"], sp["unit"], sp["experiment"]["priority"]), (10000, 5_000_000, "decisions", 30)); self.assertEqual(sp["max_storage_pct"], 80)
        d = tempfile.mkdtemp(prefix="ofsi_eq_"); app = App(d, ""); s = app.store
        try:
            s.add_version({"version": "0fabd38ff740", "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status="approved")
            mine = EC.render(sp, 749); self.assertEqual(mine["placement"], {"allow": sp["allow"]}); mine.pop("placement")      # machines de prod absentes de ce magasin de test
            app.planner.submit({"experiment": {"id": "dagger_it6", "priority": 30}, "tasks": [mine]})
            row = s.q1("SELECT * FROM tasks WHERE id='dagger_it6_s749'")
            for k, v in prod.items():
                if k == "placement": continue
                got = row[k]
                if isinstance(got, str) and (got.startswith(("[", "{")) or got == "null"): got = json.loads(got)
                self.assertEqual(got, v, k)
        finally: s.close()

    def test_all_repo_campaigns_valid_and_safe(self):
        specs, bad = EC.load_specs(EC.DIR); self.assertEqual(bad, {})
        for sp in specs.values():
            for seed in (0, 746, 99999): EC.render(sp, seed)


class Topup(Base):
    def test_queue_never_empty_and_cap_respected(self):
        self.write(spec(cap=60)); w1, w2 = self.worker("A"), self.worker("B")
        for _ in range(12):
            pilot.tick(self.app)
            for w in (w1, w2): self.finish_all(w)
        ids = self.ids(); self.assertEqual(len(ids), 6, "plafond 60 / 10 par tache = 6 taches, jamais plus"); self.assertEqual(ids[0], "camp_test_s100")
        st = EC.status(self.app, EC.load_specs()[0]["camp_test"]); self.assertEqual((st["committed"], st["done"], st["room"]), (60, 60, 0))
        ev = [e for e in self.s.q("SELECT type FROM events WHERE type='campaign_cap_reached'")]; self.assertEqual(len(ev), 1, "evenement « plafond atteint » une seule fois")
        pilot.tick(self.app); self.assertEqual(len(self.ids()), 6); self.assertEqual(len(self.s.q("SELECT 1 FROM events WHERE type='campaign_cap_reached'")), 1)

    def test_cap_raised_resumes(self):
        self.write(spec(cap=20)); w = self.worker("A")
        for _ in range(4): pilot.tick(self.app); self.finish_all(w)
        self.assertEqual(len(self.ids()), 2, "plafond 20 : 2 taches"); self.assertEqual(len(self.s.q("SELECT 1 FROM events WHERE type='campaign_cap_reached'")), 1)
        self.write(spec(cap=40))
        for _ in range(4): pilot.tick(self.app); self.finish_all(w)
        self.assertEqual(len(self.ids()), 4, "plafond releve a 40 : la campagne reprend seule")

    def test_pause_blocks_submission_and_dry_only_proposes(self):
        self.write(spec()); self.worker("A")
        pilot.set_config(self.s, paused=True); r = pilot.tick(self.app); self.assertEqual(self.ids(), []); d = self.s.q("SELECT * FROM decisions WHERE kind='campaign_topup'"); self.assertTrue(d and not d[0]["applied"])
        pilot.set_config(self.s, paused=False, mode="dry"); pilot.tick(self.app); self.assertEqual(self.ids(), [])
        pilot.set_config(self.s, mode="auto"); pilot.tick(self.app); self.assertGreaterEqual(len(self.ids()), 2, "reprise immediate des l'auto retabli")

    def test_not_limited_by_hourly_budget(self):
        self.write(spec(cap=1000)); self.worker("A"); pilot.set_config(self.s, budget_per_h=0)
        pilot.tick(self.app); self.assertGreaterEqual(len(self.ids()), 2)

    def test_undo_cancels_not_started_tasks(self):
        self.write(spec()); self.worker("A"); pilot.tick(self.app); n = len(self.ids()); self.assertGreaterEqual(n, 2)
        d = [x for x in self.s.q("SELECT * FROM decisions WHERE kind='campaign_topup' AND applied=1")][0]
        pilot.undo(self.app, d["id"]); st = {r["status"] for r in self.s.q("SELECT status FROM tasks WHERE experiment_id='exp_camp_test'")}; self.assertEqual(st, {"cancelled"})
        self.assertEqual(EC.status(self.app, EC.load_specs()[0]["camp_test"])["committed"], 0, "les taches annulees ne comptent plus dans le plafond")

    def test_adoption_of_existing_tasks_no_resubmission(self):
        """Migration depuis keepbusy : les taches deja soumises (graines 100-102) sont adoptees, la suite reprend a la graine 103, rien n'est resoumis."""
        sp = spec(cap=1000); self.write(sp); self.worker("A")
        self.p.submit({"experiment": {"id": "exp_camp_test"}, "tasks": [EC.render(sp, k) for k in (100, 101, 102)]})
        st = EC.status(self.app, sp); self.assertEqual((st["next_seed"], st["ready"]), (103, 3))
        pilot.tick(self.app); self.assertEqual(self.ids(), ["camp_test_s100", "camp_test_s101", "camp_test_s102"], "assez de taches pretes : rien de plus")

    def test_handoff_when_the_external_tool_stops(self):
        """Production le 22/12 : keepbusy (cron) remplit la file bien au-dela de l'ancien plafond ; quand il s'arrete, la campagne prend le relais A LA GRAINE SUIVANTE, sans collision d'identifiant."""
        sp = spec(cap=1000); self.write(sp); w = self.worker("A")
        self.p.submit({"experiment": {"id": "exp_camp_test"}, "tasks": [EC.render(sp, k) for k in (100, 101, 102, 103)]})          # soumises « par l'autre outil »
        for _ in range(3): pilot.tick(self.app)
        self.assertEqual(len(self.ids()), 4, "file assez pleine : la campagne ne soumet rien tant que l'autre outil alimente")
        self.finish_all(w); pilot.tick(self.app)                                                                                 # tout est consomme, l'autre outil ne soumet plus
        ids = self.ids(); self.assertGreater(len(ids), 4); self.assertEqual(ids[4], "camp_test_s104", "reprise a la graine suivante"); self.assertEqual(len(set(ids)), len(ids))

    def test_refused_argument_submits_nothing(self):
        sp = spec(recipe={"id": "camp_s{seed}", "kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py", "args": ["--teacher-params", '{"a":1}']}})
        self.write(sp); self.worker("A"); pilot.tick(self.app)
        self.assertEqual(self.s.q("SELECT id FROM tasks"), [], "le filtre d'arguments du worker refuse le JSON : rien n'est soumis")

    def test_failing_topup_does_not_flood_decisions(self):
        """Une campagne dont la soumission echoue (machine autorisee inconnue) ne cree pas une decision toutes les 30 s : une par delai anti-tempete, avec la cause."""
        self.write(spec(allow=["w_inconnue"])); self.worker("A")
        for _ in range(6): pilot.tick(self.app)
        d = self.s.q("SELECT * FROM decisions WHERE kind='campaign_topup'"); self.assertEqual(len(d), 1); self.assertFalse(d[0]["applied"])
        self.assertIn("échec", d[0]["reason"]); self.assertIn("w_inconnue", d[0]["reason"]); self.assertEqual(self.ids(), [])

    def test_storage_guard_suspends_then_resumes(self):
        """Garde-fou : stockage du coordinateur au-dela de la limite -> aucune soumission + evenement (une fois) ; place revenue -> reprise seule."""
        self.write(spec(cap=10_000)); self.worker("A"); self.s.quota = 100 * 2**20; usage = {"b": 90 * 2**20}; self.s.used_bytes = lambda: usage["b"]
        for _ in range(3): pilot.tick(self.app)
        self.assertEqual(self.ids(), []); ev = self.s.q("SELECT data, attention FROM events WHERE type='campaign_storage_guard'"); self.assertEqual(len(ev), 1); self.assertTrue(ev[0]["attention"]); self.assertIn("90 % du quota", ev[0]["data"])
        self.assertEqual(self.s.kv_get("campaign.camp_test")["stopped"], "storage")
        usage["b"] = 10 * 2**20; pilot.tick(self.app); self.assertGreaterEqual(len(self.ids()), 2); self.assertNotIn("stopped", self.s.kv_get("campaign.camp_test"))
        self.assertTrue([x for x in EC.validate({**spec(), "max_storage_pct": 5}) if "max_storage_pct" in x], "pourcentage hors bornes refuse"); self.assertEqual(EC.validate({**spec(), "max_storage_pct": 70}), [])

    def test_invalid_spec_is_reported_not_loaded(self):
        (self.camp / "bad.json").write_text(json.dumps({"schema": "x"})); (self.camp / "bad2.json").write_text("{")
        specs, bad = EC.load_specs(); self.assertEqual(specs, {}); self.assertEqual(set(bad), {"bad.json", "bad2.json"})

    def test_allow_list_becomes_placement_constraint_not_pin(self):
        a, b = self.worker("A"), self.worker("B"); self.write(spec(allow=[a])); pilot.tick(self.app)
        t = self.s.q("SELECT placement FROM tasks")[0]; pl = L(t["placement"], {}); self.assertEqual((pl["workers"], pl["allow"]), ([], [a]))
        self.assertIsNone(self.p.claim(b)["task"]); self.assertTrue(self.p.claim(a)["task"])

    def test_disable_toggle(self):
        self.write(spec()); self.worker("A"); st = self.s.kv_get("campaign.camp_test", {}); st["enabled"] = False; self.s.kv_set("campaign.camp_test", st)
        pilot.tick(self.app); self.assertEqual(self.ids(), [])


class Autonomy(Base):
    def test_it7_recipe_identical_to_production(self):
        """La campagne it7 rend exactement la tache dagger_it7_s1228 soumise par keepbusy et reussie en production ; aucune liste blanche."""
        prod = json.loads((FIX.parent / "dagger_it7_s1228.json").read_text()); specs, bad = EC.load_specs(self._dir); self.assertEqual(bad, {})
        mine = EC.render(specs["dagger_it7"], 1228); self.assertNotIn("placement", mine)
        self.assertEqual({k: mine.get(k) for k in prod}, prod)

    def _excluded(self, age, cls="env", attempts=1):
        w = self.worker("A"); self.p.submit({"experiment": {"id": "e"}, "tasks": [{"id": "t1", "kind": "synthetic", "params": {"steps": 1}, "est_cost": 1}]}); pilot.tick(self.app)
        with self.s.tx() as db: db.execute("UPDATE tasks SET status='ready', excluded=?, error_class=?, attempts=?, updated=? WHERE id='t1'", (json.dumps([w]), cls, attempts, time.time() - age))
        pilot.tick(self.app); return w, L(self.s.q1("SELECT excluded FROM tasks WHERE id='t1'")["excluded"], [])

    def test_env_exclusion_lifted_after_30_min(self):
        w, ex = self._excluded(1900); self.assertEqual(ex, []); self.assertEqual(self.p.claim(w)["task"]["id"], "t1")

    def test_exclusion_kept_when_recent(self):
        self.assertTrue(self._excluded(600)[1])

    def test_exclusion_kept_for_memory_errors(self): self.assertTrue(self._excluded(1900, cls="oom")[1])

    def test_exclusion_kept_without_attempt_left(self): self.assertTrue(self._excluded(1900, attempts=3)[1])


if __name__ == "__main__":
    unittest.main()
