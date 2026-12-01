"""Categorie 05 : registre immuable, lignage, actions de recherche, Data Lab, export/import. Tests en processus sur une vraie base SQLite."""
import base64, hashlib, json, os, pathlib, shutil, sqlite3, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator import ext_registry as R, extensions as EXT
from distributed.tests.test_coordinator03 import mk, claim_one, finish, put_art


def call(app, method, path, body=None, qs=None):
    r = EXT.dispatch(app, method, path, qs or {}, body or {}, "admin"); assert r is not None, path; return r


def ppo(tid, **kw):
    return {"id": tid, "name": tid, "kind": "ppo_train", "params": {"updates": 4, "envs": 1, "T": 8, "seed": 1, "real": True}, "est_cost": 10, "unit": "decisions", **kw}


def ev(tid, agent, seed0=2000000, **kw):
    return {"id": tid, "name": tid, "kind": "eval", "params": {"agent": agent, "maps": "heldout", "difficulties": "Medium", "per": 2, "bots": "12", "seed0": seed0, "envs": 1, "sample": True}, "est_cost": 4, "unit": "games", **kw}


class Registry(unittest.TestCase):
    def setUp(self):
        self.app, self.tmp = mk(); self.w = self.enroll(); self.s = self.app.store
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [ppo("p1")]}); t = claim_one(self.app, self.w, "p1")
        self.c1 = put_art(self.app, b"ckpt-one", task="p1"); finish(self.app, self.w, t, checkpoint_sha=self.c1)
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [ppo("p2", init_from={"task": "p1"})]}); t = claim_one(self.app, self.w, "p2")
        self.c2 = put_art(self.app, b"ckpt-two", task="p2"); finish(self.app, self.w, t, checkpoint_sha=self.c2)

    def enroll(self):
        tok = self.app.store.create_enroll("t", uses=0); wid, _ = self.app.store.enroll(tok, "W", {"cores": 8, "ram_gb": 32, "os": "linux", "engine": True, "torch": True}); return wid

    def tearDown(self): self.app.store.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sync_lineage_unknowns_and_immutability(self):
        code, r = call(self.app, "GET", "/api/v1/x/registry"); self.assertEqual(r["n"], 2)
        e = {x["sha"]: x for x in r["entries"]}
        self.assertEqual(e[self.c2]["parents"], [self.c1]); self.assertEqual(e[self.c1]["parents"], []); self.assertIn("racine", e[self.c1]["parent_state"])
        _, d = call(self.app, "GET", "/api/v1/x/registry/entry", qs={"sha": [self.c2]})
        self.assertEqual(d["frozen"]["task"]["id"], "p2"); self.assertEqual(d["exposure"]["entrainement_amont"][0]["bots"], R.UNKNOWN)
        self.assertEqual(d["exposure"]["difficultes_evaluees"], R.UNKNOWN)
        _, g = call(self.app, "GET", "/api/v1/x/registry/lineage", qs={"sha": [self.c1]}); self.assertEqual({(x["from"], x["to"]) for x in g["edges"]}, {(self.c1, self.c2)})
        for sql in ("UPDATE reg_entries SET name='x'", "DELETE FROM reg_entries"):
            with self.assertRaises(sqlite3.DatabaseError): self.s.db.execute(sql)
        call(self.app, "POST", "/api/v1/x/registry/status", {"sha": self.c2, "status": "valide", "why": "ok"})
        self.assertEqual(call(self.app, "GET", "/api/v1/x/registry/entry", qs={"sha": [self.c2]})[1]["status"]["status"], "valide")
        for sql in ("UPDATE reg_status SET status='x'", "DELETE FROM reg_status"):
            with self.assertRaises(sqlite3.DatabaseError): self.s.db.execute(sql)
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/status", {"sha": self.c2, "status": "valide", "why": ""})

    def test_actions_are_distinct_and_refuse_incompatible(self):
        A = lambda **b: call(self.app, "POST", "/api/v1/x/registry/action", b)[1]
        with self.assertRaises(ValueError): A(action="retry", task="p1")                       # reussi : pas de retry
        r = A(action="reproduction", task="p1"); t = self.s.q1("SELECT params,description FROM tasks WHERE id=?", (r["created"][0],))
        self.assertEqual(json.loads(t["params"])["seed"], 2); self.assertIn("reproduction de p1", t["description"]); self.assertIn("compare", r)
        r = A(action="prolongation", task="p2", updates=5); t = self.s.q1("SELECT params,init_from FROM tasks WHERE id=?", (r["created"][0],))
        self.assertEqual(json.loads(t["init_from"]), {"sha": self.c2}); self.assertEqual(json.loads(t["params"])["updates"], 5)
        with self.assertRaises(ValueError): A(action="prolongation", task="p2")                  # updates requis
        with self.assertRaises(ValueError): A(action="warm_start", task="p2")                    # config requise
        r = A(action="warm_start", task="p2", params={"updates": 12, "envs": 1, "T": 8}); t = self.s.q1("SELECT init_from FROM tasks WHERE id=?", (r["created"][0],))
        self.assertEqual(json.loads(t["init_from"]), {"sha": self.c2})
        os.remove(self.s.artifact_path(self.c2))
        with self.assertRaises(ValueError): A(action="prolongation", task="p2", updates=2)       # checkpoint non confirme
        _, acts = call(self.app, "GET", "/api/v1/x/registry/actions"); self.assertEqual(sorted(a["action"] for a in acts["actions"]), ["prolongation", "reproduction", "warm_start"])
        self.s.db.execute("UPDATE tasks SET status='cancelled' WHERE status NOT IN ('succeeded','failed','cancelled')")
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [ppo("p3", max_attempts=1, params={"updates": 4, "envs": 1, "T": 8, "seed": 9, "real": True})]}); t = claim_one(self.app, self.w, "p3"); finish(self.app, self.w, t, outcome="failed", error="boom")
        r = A(action="retry", task="p3"); n = self.s.q1("SELECT params FROM tasks WHERE id=?", (r["created"][0],)); self.assertEqual(json.loads(n["params"])["seed"], 9)

    def test_eval_extension_dedups_pairs(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [ev("v1", {"sha": self.c1})]}); t = claim_one(self.app, self.w, "v1"); finish(self.app, self.w, t, result={"n": 2, "wins": 1})
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/action", {"action": "eval_extension", "task": "v1", "seed0": 2000001})
        r = call(self.app, "POST", "/api/v1/x/registry/action", {"action": "eval_extension", "task": "v1"})[1]
        new = json.loads(self.s.q1("SELECT params FROM tasks WHERE id=?", (r["created"][0],))["params"])
        self.assertGreaterEqual(new["seed0"], 2000002); self.assertEqual(new["agent"], {"sha": self.c1})
        x = call(self.app, "GET", "/api/v1/x/registry/entry", qs={"sha": [self.c1]})[1]["exposure"]; self.assertEqual(x["cartes_evaluees"], ["heldout"]); self.assertEqual(len(x["evaluations"]), 2)

    def test_data_lab_transform_export_import(self):
        data = b"".join(b'{"i":%d}\n' % i for i in range(10)); ds = put_art(self.app, data, kind="dataset", task="p1")
        q = call(self.app, "GET", "/api/v1/x/registry/quality", qs={"sha": [ds]})[1]; st = {c["check"]: c["state"] for c in q["checks"]}
        self.assertEqual((st["hash"], st["provenance"], st["splits"], st["mauvais_professeur"]), ("ok", "ok", "inconnu", "inconnu"))
        out = call(self.app, "POST", "/api/v1/x/registry/transform", {"sha": ds, "params": {"every": 2}})[1]
        self.assertEqual(out["lines_out"], 5); self.assertEqual(self.s.artifact_path(ds).read_bytes(), data)      # source intacte
        e = call(self.app, "GET", "/api/v1/x/registry/entry", qs={"sha": [out["output"]]})[1]; self.assertEqual(e["parents"], [ds])
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/transform", {"sha": self.c1, "params": {"every": 2}})
        m = call(self.app, "GET", "/api/v1/x/registry/export", qs={"sha": [self.c2]})[1]
        self.assertEqual(m["model"]["sha"], self.c2); self.assertEqual(len(m["recreate"]["steps"]), 2)
        self.assertTrue(call(self.app, "POST", "/api/v1/x/registry/import", {"manifest": m})[1]["ok"])
        bad = json.loads(json.dumps(m)); bad["model"]["name"] = "falsifie"
        self.assertFalse(call(self.app, "POST", "/api/v1/x/registry/import", {"manifest": bad})[1]["ok"])
        raw = b"ckpt-ext"; sha = hashlib.sha256(raw).hexdigest(); mm = {"format": "ofsi-registry-manifest/1", "model": {"sha": sha, "kind": "checkpoint", "name": "ext.pt"}, "lineage": []}
        mm["manifest_hash"] = R.hsha(mm)
        self.assertFalse(call(self.app, "POST", "/api/v1/x/registry/import", {"manifest": mm})[1]["ok"])
        self.assertFalse(call(self.app, "POST", "/api/v1/x/registry/import", {"manifest": mm, "file_b64": base64.b64encode(b"autre").decode()})[1]["ok"])
        self.assertTrue(call(self.app, "POST", "/api/v1/x/registry/import", {"manifest": mm, "file_b64": base64.b64encode(raw).decode()})[1]["ok"])
        self.assertTrue(self.s.q1("SELECT 1 FROM reg_entries WHERE sha=?", (sha,)))

    def test_teacher_detector_and_split_leak(self):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [ev("tv", "teacher")]}); t = claim_one(self.app, self.w, "tv"); finish(self.app, self.w, t, result={"n": 10, "wins": 0})
        ds = put_art(self.app, b"a\nb\n", kind="dataset", task="p1")
        q = call(self.app, "GET", "/api/v1/x/registry/quality", qs={"sha": [ds]})[1]; self.assertEqual({c["check"]: c["state"] for c in q["checks"]}["mauvais_professeur"], "alerte")
        d2 = hashlib.sha256(b"c\n").hexdigest(); sp = {"train": ["g1", "g2"], "test": ["g2"]}
        self.s.put_artifact(d2, __import__("io").BytesIO(b"c\n"), 2, "dataset", "d2.jsonl", "w", "p1", meta={"splits": sp})
        q = call(self.app, "GET", "/api/v1/x/registry/quality", qs={"sha": [d2]})[1]
        self.assertEqual(next(c for c in q["checks"] if c["check"] == "fuite_hash_splits")["state"], "alerte"); self.assertEqual(q["leaks"][0]["n"], 1)

    def test_pipeline_presets_preview_then_validated_submit_with_budget(self):
        _, lst = call(self.app, "GET", "/api/v1/x/registry/presets"); self.assertEqual({x["key"] for x in lst["presets"]}, {"prolonger_evaluer_confirmer", "reproduire_nouvelles_seeds"})
        before = self.s.q1("SELECT COUNT(*) n FROM tasks")["n"]
        _, pv = call(self.app, "POST", "/api/v1/x/registry/preset/preview", {"preset": "prolonger_evaluer_confirmer", "sha": self.c2, "updates": 6})
        self.assertTrue(pv["ok"], pv["errors"]); self.assertEqual(self.s.q1("SELECT COUNT(*) n FROM tasks")["n"], before)                    # apercu : rien cree
        self.assertEqual(pv["margin"], 1.2)
        for u, c in pv["cost"].items(): self.assertGreaterEqual(pv["budget"][u], c); self.assertLessEqual(pv["budget"][u], c * 1.2 + 1)         # budget affiche = estimation x 1,2
        stages = {n["stage"] for n in pv["nodes"]}; self.assertTrue({"smoke", "pilot", "train", "paired", "confirm", "aggregate"} <= stages)
        self.assertIn("ESTIMATIONS", pv["estimation"]); self.assertTrue(any(str(d).startswith("sha:") for n in pv["nodes"] for d in n["deps"]))      # entree exacte visible dans le DAG
        _, ok = call(self.app, "POST", "/api/v1/x/registry/preset/submit", {"preset": "prolonger_evaluer_confirmer", "sha": self.c2, "updates": 6})
        self.assertTrue(ok["ok"]); self.assertEqual(ok["budget"], pv["budget"]); self.assertGreater(self.s.q1("SELECT COUNT(*) n FROM tasks")["n"], before)
        self.assertEqual(self.s.q1("SELECT init_from FROM tasks WHERE id=?", (ok["campaign"] + ".train",))["init_from"], json.dumps({"sha": self.c2}))
        act = self.s.q1("SELECT * FROM reg_actions WHERE action='preset:prolonger_evaluer_confirmer'"); self.assertEqual(json.loads(act["provenance"])["campaign"], ok["campaign"])
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/preset/submit", {"preset": "prolonger_evaluer_confirmer", "sha": self.c2, "updates": 6, "seed_base": pv["seed_ranges"][0]["seed0"]})   # meme apercu soumis deux fois : doublon refuse
        r = call(self.app, "POST", "/api/v1/x/registry/preset/preview", {"preset": "reproduire_nouvelles_seeds", "sha": self.c2})[1]; self.assertTrue(r["ok"], r["errors"])
        self.assertNotIn("train", {n["stage"] for n in r["nodes"]})                                                                       # reproduction : aucun entrainement
        lo = [x["lo"] for x in r["seed_ranges"]]; used = [x["hi"] for x in pv["seed_ranges"]]; self.assertGreater(min(lo), max(used))      # graines neuves, disjointes de la campagne precedente
        for bad in ({"preset": "x", "sha": self.c2}, {"preset": "reproduire_nouvelles_seeds", "sha": "0" * 64}, {"preset": "reproduire_nouvelles_seeds", "sha": self.c2, "per": 0}):
            with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/preset/preview", bad)

    def test_page_declared(self):
        self.assertEqual(R.PAGE["module"], "pages/studio.js"); self.assertTrue(any(p["key"] == "studio" for p in EXT.pages()))


class ImportPublished(unittest.TestCase):
    """Import historique de resultats PUBLIES (clone de la branche de resultats) : hashes verifies, provenance partielle marquee, fichiers non conformes refuses."""
    def setUp(self):
        import tempfile
        self.app, self.tmp = mk(); self.s = self.app.store; self.repo = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_pub_")); self.files = self.repo / "ckpts"; self.files.mkdir()
        self.ck = hashlib.sha256(b"published-ckpt").hexdigest(); self.parent = hashlib.sha256(b"parent-ckpt").hexdigest()
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True); shutil.rmtree(self.repo, ignore_errors=True)

    def doc(self, exp="e1", task="t1", outcome="succeeded", rid="r1", **kw):
        d = {"experiment": exp, "task": task, "name": task, "kind": "ppo_train", "outcome": outcome, "result_id": rid, "params": {"updates": 4}, "req": {}, "attempts": 1,
             "reproducibility": {"code_commit": "c" * 40, "version": "v1", "compat": {"engine": "e1"}, "init_checkpoint_sha256": self.parent, "init_from": "sha", "inputs": [],
                                 "machine": {"worker": "w1", "cpu": "X", "cores": 8, "ram_gb": 16, "os": "linux", "gpu": [], "torch": "2"}},
             "checkpoint": {"sha256": self.ck}, "published": "2026-01-01T00:00:00Z"}
        d.update(kw); return d

    def put(self, doc, rel=None, raw=None):
        rel = rel or f"results/{doc['experiment']}/{doc['task']}/{doc['outcome']}_{doc['result_id']}.json"
        f = self.repo / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(raw if raw is not None else json.dumps(doc).encode()); return rel

    def run_import(self, **kw): return call(self.app, "POST", "/api/v1/x/registry/import-published", {"dir": str(self.repo), **kw})[1]

    def test_import_marks_partial_provenance_and_is_idempotent(self):
        self.put(self.doc()); self.put(self.doc(task="t2", outcome="failed", rid="r2", checkpoint={"sha256": None})); (self.files / self.ck).write_bytes(b"published-ckpt")
        dry = self.run_import(dry_run=True); self.assertEqual(dry["counts"]["imported"], 1); self.assertEqual(call(self.app, "GET", "/api/v1/x/registry")[1]["n"], 0)       # dry-run n'ecrit rien
        r = self.run_import(files_dir=str(self.files)); self.assertTrue(r["ok"]); self.assertEqual((r["counts"]["imported"], r["counts"]["skipped"]), (1, 1)); self.assertTrue(r["imported"][0]["checkpoint_file_verified"])
        _, e = call(self.app, "GET", "/api/v1/x/registry/entry", qs={"sha": [self.ck]})
        self.assertEqual(e["provenance"], R.PARTIAL); self.assertIn("provenance partielle", e["parent_state"]); self.assertEqual(e["parents"], [self.parent])
        self.assertEqual(e["frozen"]["task"]["env"], R.UNKNOWN); self.assertTrue(e["frozen"]["imported"]["checkpoint_file_verified"]); self.assertEqual(e["status"]["status"], "candidat")
        r2 = self.run_import(); self.assertEqual((r2["counts"]["imported"], r2["counts"]["already"]), (0, 1))
        imp = self.s.q("SELECT verdict FROM reg_imports"); self.assertEqual([x["verdict"] for x in imp], ["importe_partiel"])
        with self.assertRaises(sqlite3.DatabaseError): self.s.db.execute("DELETE FROM reg_imports")

    def test_without_checkpoint_file_is_not_claimed_verified(self):
        self.put(self.doc()); r = self.run_import(); self.assertFalse(r["imported"][0]["checkpoint_file_verified"])
        self.assertFalse(call(self.app, "GET", "/api/v1/x/registry/entry", qs={"sha": [self.ck]})[1]["frozen"]["imported"]["checkpoint_file_verified"])

    def test_non_conforming_files_are_refused(self):
        (self.files / self.ck).write_bytes(b"TAMPERED")
        self.put(self.doc(), rel="results/e1/t1/succeeded_r1.json")                                                              # hash du checkpoint != fichier fourni
        self.put(self.doc(task="t3", rid="r3"), rel="results/e1/t3/succeeded_WRONG.json")                                        # result_id != nom
        self.put(self.doc(task="t4", rid="r4", checkpoint={"sha256": "xyz"}))                                                    # sha mal forme
        self.put(None, rel="results/e1/t5/succeeded_r5.json", raw=b"{pas du json")
        self.put(self.doc(task="t7", rid="r7", reproducibility={"code_commit": "zz"}))
        self.put(None, rel="results/e1/t8/notes.json", raw=b"{}")                                                                # nom hors format
        r = self.run_import(files_dir=str(self.files))
        self.assertEqual(r["counts"]["imported"], 0); self.assertFalse(r["ok"]); self.assertEqual(r["counts"]["refused"], 6)
        why = " ".join(x for f in r["refused"] for x in f["problems"])
        for frag in ("ne correspond pas au SHA-256", "result_id incoherent", "checkpoint.sha256 invalide", "JSON invalide", "code_commit invalide", "chemin non conforme"): self.assertIn(frag, why)
        self.assertEqual(call(self.app, "GET", "/api/v1/x/registry")[1]["n"], 0)
        self.assertTrue(all(x["verdict"] == "refuse" for x in self.s.q("SELECT verdict FROM reg_imports")))

    def test_bad_inputs_and_symlinks(self):
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/import-published", {"dir": str(self.repo)})                 # pas de results/
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/import-published", {})
        self.put(self.doc()); (self.repo / "results" / "e1" / "t1" / "succeeded_link.json").symlink_to(self.repo / "results" / "e1" / "t1" / "succeeded_r1.json")
        r = self.run_import(); self.assertEqual(r["counts"]["imported"], 1)                                                          # le lien symbolique est ignore, pas suivi
        with self.assertRaises(ValueError): call(self.app, "POST", "/api/v1/x/registry/import-published", {"dir": str(self.repo), "files_dir": str(self.repo / "absent")})


if __name__ == "__main__": unittest.main()
