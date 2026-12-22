"""Telemetrie automatique + endpoint public du widget + NON-FUITE.

Les tests de non-fuite lisent la SORTIE REELLE (documents mis en file, fichiers pousses sur un depot git, corps HTTP de l'endpoint public) et la passent a `grep` : aucune issue de partie
(win, survit, end...) et aucun secret (jeton, chemin local, IP privee, nom de variable secrete). Le coordinateur contient pourtant, dans sa base, des resultats de taches avec des victoires :
ils servent de PIEGE (ils ne doivent jamais apparaitre)."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, threading, time, unittest, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0")
from distributed.coordinator.server import App, make_server
from distributed.coordinator import pilot, privacy, ext_telemetry as TEL, ext_continuous as EC
from distributed.coordinator.publisher import Publisher
from distributed.coordinator.store import L

HW = {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True}
BR = "ofsi-distributed-results"
# motifs INTERDITS dans tout ce qui est public (sortie reelle, grep insensible a la casse)
OUTCOME_GREP = re.compile(r"(?i)\b(win|wins|won|winner|winrate|win_rate|victoires?|survit|survie|survived|survival|defeat|loss|losses|end|ended|vivants|tuiles_finales)\b")
SECRET_GREP = re.compile(r"(?i)(wkr_[A-Za-z0-9_-]{8,}|enr_[A-Za-z0-9_-]{8,}|ghp_|github_pat_|hf_[A-Za-z0-9]{10,}|bearer\s+\S{8,}|OFSI_[A-Z_]*(TOKEN|PIN|KEY|SECRET)|private key|password"
                         r"|[A-Za-z]:\\|/home/|/root/|/Users/|/var/|\b(10|127|192\.168)\.\d+\.\d+\.\d+\b|localhost|\.local\b)")
TRAP_RESULT = {"summary": "eval terminee", "wins": 531, "win_rate": 0.49, "survit": 12, "end": "win", "units_done": 1080, "n": 1080}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ofsi_tel_"); self.app = App(self.dir, ""); self.s, self.p = self.app.store, self.app.planner
        self.s.add_version({"version": "v1", "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status="approved")
        self.w1, self.w2 = self.worker("MSI-secret-name"), self.worker("cloud-principal")

    def tearDown(self):
        try: self.s.db.close()
        except Exception: pass

    def worker(self, name):
        tok = self.s.create_enroll(name); wid, _ = self.s.enroll(tok, name, dict(HW))
        with self.s.tx() as db: db.execute("UPDATE workers SET agent='3.4' WHERE id=?", (wid,))
        return wid

    def tasks(self, eid, n, prio=0, params=None, **extra):
        return self.p.submit({"experiment": {"id": eid, "title": f"Experience {eid}", "priority": prio}, "tasks": [
            {"id": f"{eid}_t{i}", "kind": "synthetic", "params": {"i": i, **(params or {})}, "est_cost": 10, **extra} for i in range(n)]})

    def run_one(self, wid, outcome="succeeded", result=None, hb=True):
        c = self.p.claim(wid); t = c["task"]
        if hb: self.p.heartbeat(wid, {"task_id": t["id"], "lease_id": t["lease_id"]})
        if outcome: self.p.complete(wid, {"task_id": t["id"], "lease_id": t["lease_id"], "result_id": "r_" + t["id"], "outcome": outcome, "result": result or {"summary": "ok"}, "elapsed_s": 5})
        return t


class Snapshot(Base):
    def test_counts_progress_rate_machines(self):
        self.tasks("dagger", 6)
        for _ in range(2): self.run_one(self.w1)
        self.p.claim(self.w2); snap = TEL.snapshots(self.app); ex = snap["experiments"][0]
        self.assertEqual(ex["experiment"], "dagger"); t = ex["tasks"]
        self.assertEqual((t["ready"], t["running"], t["succeeded"], t["failed"], t["cancelled"], t["total"]), (3, 1, 2, 0, 0, 6))
        self.assertEqual(ex["progress"], {"unit": "tasks", "done": 2, "total": 6, "committed": 6}); self.assertEqual(ex["state"], "run")
        self.assertEqual(ex["rate"]["unit"], "tasks"); self.assertGreater(ex["rate"]["h1"], 0); self.assertIsNotNone(ex["eta_utc"], "debit mesure -> fin estimee")
        self.assertEqual(len(ex["machines"]), 1); self.assertRegex(ex["machines"][0]["machine"], r"^m_[0-9a-f]{10}$", "identifiant pseudonyme, jamais le nom de la machine")
        self.assertEqual(snap["coordinator"]["online"], 2); self.assertEqual(snap["coordinator"]["busy"], 1); self.assertEqual(snap["coordinator"]["mode"], "auto")

    def test_decisions_unit_from_task_arguments_not_results(self):
        self.p.submit({"experiment": {"id": "col"}, "tasks": [{"id": f"c{i}", "kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py", "args": ["--decisions", "10000", "--seed", str(i)]}} for i in range(3)]})
        ex = TEL.snapshots(self.app)["experiments"][0]; self.assertEqual(ex["progress"], {"unit": "decisions", "done": 0, "total": 30000, "committed": 30000})

    def test_interruptions_have_since_until_cause(self):
        self.tasks("e", 1); c = self.p.claim(self.w1); self.p.heartbeat(self.w1, {"task_id": c["task"]["id"], "lease_id": c["task"]["lease_id"]})
        with self.s.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id=?", (c["task"]["id"],))
        self.p.sweep(); ex = TEL.snapshots(self.app)["experiments"][0]; i = ex["interruptions"][0]
        self.assertEqual(set(i), {"since", "until", "cause"}); self.assertIsNone(i["until"]); self.assertIn("bail expiré", i["cause"])
        c2 = self.p.claim(self.w1); self.p.heartbeat(self.w1, {"task_id": c2["task"]["id"], "lease_id": c2["task"]["lease_id"]})
        self.assertIsNotNone(TEL.snapshots(self.app)["experiments"][0]["interruptions"][0]["until"], "reprise detectee")

    def test_idle_with_backlog_is_counted(self):
        self.tasks("e", 1, placement={"avoid": [self.w1, self.w2]})
        co = TEL.snapshots(self.app)["coordinator"]; self.assertEqual((co["ready"], co["idle"], co["idle_with_backlog"]), (1, 2, 2))

    def test_finished_experiment_stays_visible_then_leaves(self):
        self.tasks("e", 1); self.run_one(self.w1); self.assertEqual(TEL.snapshots(self.app)["experiments"][0]["state"], "done")
        with self.s.tx() as db: db.execute("UPDATE tasks SET finished=?", (time.time() - 4 * 3600,))
        self.assertEqual(TEL.snapshots(self.app)["experiments"], [])


class NoLeak(Base):
    def traps(self):
        """Une experience d'evaluation avec des resultats de victoires dans la base (piege) + une collecte."""
        self.tasks("d2_eval", 3, prio=60, params={"per": 4}); self.tasks("collect", 2)
        for _ in range(3): self.run_one(self.w1, result=dict(TRAP_RESULT))
        with self.s.tx() as db: db.execute("UPDATE experiments SET title=? WHERE id='collect'", ("Collecte : MSI + cloud-principal (pas de secret ici)",))
        self.s.q("SELECT 1")

    def test_telemetry_documents_contain_no_outcome_and_no_secret(self):
        self.traps(); snap = TEL.snapshots(self.app); docs = TEL.documents(snap); self.assertGreaterEqual(len(docs), 5)
        gate = privacy.Gate()
        for path, content in docs:
            self.assertEqual(gate.check(path, content)["verdict"], "ok", path)
            self.assertIsNone(OUTCOME_GREP.search(content), f"issue de partie dans {path} : {OUTCOME_GREP.search(content)}")
            self.assertIsNone(SECRET_GREP.search(content), f"secret/chemin/adresse dans {path} : {SECRET_GREP.search(content)}")
            self.assertNotIn("531", content); self.assertNotIn("MSI-secret-name", content, "aucun nom de machine dans GitHub")

    def test_gate_blocks_outcome_in_telemetry_even_if_released(self):
        g = privacy.Gate(released=lambda e: True)
        self.assertEqual(g.check("reports/x/telemetrie.json", json.dumps({"ready": 1, "wins": 3}))["verdict"], "quarantine")
        self.assertEqual(g.check("reports/x/telemetrie.md", "| prêtes |\nvictoires : 12\n")["verdict"], "quarantine")
        self.assertEqual(g.check("results/x/t/s.json", json.dumps({"wins": 3}))["verdict"], "ok", "experience liberee : les issues de ses resultats sont publiables")
        self.assertEqual(privacy.Gate().check("results/x/t/s.json", json.dumps({"wins": 3}))["verdict"], "withhold", "par defaut : aveugle")

    def test_telemetry_with_a_secret_in_a_title_is_blocked_not_published(self):
        self.tasks("e", 1); tok = "ghp_" + "a" * 30
        with self.s.tx() as db: db.execute("UPDATE experiments SET title=? WHERE id='e'", ("titre avec " + tok,))
        r = TEL.publish(self.app); self.assertGreaterEqual(r["blocked"], 2)
        self.assertEqual([x for x in self.s.q("SELECT path FROM publish WHERE content LIKE ?", (f"%{tok}%",))], [], "le secret n'est jamais mis en file")
        self.assertTrue([e for e in self.s.q("SELECT attention FROM events WHERE type='telemetry_blocked'")][0]["attention"])

    def test_widget_payload_whitelist_and_real_http_body(self):
        self.traps(); os.environ["OFSI_PUBLIC_WIDGET"] = "1"
        srv = make_server(self.app, "127.0.0.1", 0); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            r = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/public/widget", timeout=10); body = r.read().decode()
            self.assertEqual(r.status, 200); self.assertEqual(r.headers["Cache-Control"], "public, max-age=10, stale-while-revalidate=20"); self.assertEqual(r.headers["Access-Control-Allow-Origin"], "*")
            obj = json.loads(body); self.assertEqual(TEL.widget_violations(obj), []); self.assertIn(obj["state"], ("run", "idle", "done")); self.assertTrue(obj["at"].endswith("+00:00"))
            self.assertIsNone(OUTCOME_GREP.search(body), OUTCOME_GREP.search(body)); self.assertIsNone(SECRET_GREP.search(body), SECRET_GREP.search(body))
            self.assertNotIn("MSI-secret-name", body); self.assertNotIn("531", body); self.assertEqual(r.headers["Content-Type"], "application/json")
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/v1/public/widget", method="POST", data=b"{}")
            with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(req, timeout=10)
            self.assertIn(cm.exception.code, (401, 403, 404), "lecture seule : aucune ecriture sans jeton")
            os.environ.pop("OFSI_PUBLIC_WIDGET"); os.environ.pop("OFSI_PUBLIC_LIVE", None)
            with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/public/widget", timeout=10)
            self.assertEqual(cm.exception.code, 404, "desactive par defaut")
        finally: srv.shutdown(); srv.server_close(); os.environ.pop("OFSI_PUBLIC_WIDGET", None)

    def test_widget_with_eta_and_end_timestamp_is_served(self):
        """Regression trouvee EN PRODUCTION apres le deploiement : `run.end` (fin estimee, nombre) etait pris pour une issue de partie « end » -> HTTP 500. Cas avec debit mesure et fin estimee."""
        self.tasks("e", 6)
        for _ in range(2): self.run_one(self.w1)
        o = TEL.widget_payload(self.app); self.assertIn("end", o["run"]); self.assertIn("eta", o["run"]); self.assertIsInstance(o["run"]["end"], int)
        self.assertEqual(privacy.outcome_scan(o), []); os.environ["OFSI_PUBLIC_WIDGET"] = "1"
        try: body = TEL.PublicWidget().body(self.app)
        finally: os.environ.pop("OFSI_PUBLIC_WIDGET", None)
        self.assertEqual(json.loads(body)["run"]["end"], o["run"]["end"])
        self.assertEqual(privacy.outcome_scan({"end": "win"})[0]["rule"], "game_outcome", "une issue TEXTE nommee end reste detectee")
        self.assertEqual(privacy.outcome_scan({"run": {"end": 1797904952000, "rank": 3}}), [], "echeance numerique : pas une issue")
        self.assertTrue(privacy.outcome_scan({"win": True}) and privacy.outcome_scan({"vivants_fin": 4}) and privacy.outcome_scan({"survit": 0}), "les vrais champs d'issue restent detectes meme numeriques")

    def test_progress_never_exceeds_total_when_another_tool_submits_beyond_the_cap(self):
        """Constate en production : la campagne a un plafond de 300 000 mais le cron keepbusy a continue a soumettre (147 taches) -> le widget affichait 1 310 000 / 300 000."""
        from distributed.coordinator import ext_continuous as EC
        camp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_tel_camp_")); old_dir = EC.DIR; EC.DIR = camp
        try:
            sp = {"schema": "ofsi-campagne-continue/1", "id": "camp_x", "version": 1, "enabled": True, "title": "t", "experiment": {"id": "camp_x", "priority": 5},
                  "recipe": {"id": "camp_x_s{seed}", "kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py", "args": ["--decisions", "10", "--seed", "{seed}"]}}, "seeds": {"start": 1, "step": 1}, "per_task": 10, "unit": "decisions", "cap": 20}
            (camp / "camp_x.json").write_text(json.dumps(sp))
            self.p.submit({"experiment": {"id": "camp_x"}, "tasks": [{"id": f"camp_x_s{i}", "kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py", "args": ["--decisions", "10", "--seed", str(i)]}} for i in range(1, 7)]})   # 6 taches = 60 > plafond 20
            for _ in range(5): self.run_one(self.w1)
            ex = TEL.snapshots(self.app)["experiments"][0]; pr = ex["progress"]
            self.assertEqual((pr["unit"], pr["done"], pr["committed"]), ("decisions", 50, 60)); self.assertGreaterEqual(pr["total"], pr["done"]); self.assertEqual(pr["total"], 60)
            w = TEL.widget_payload(self.app); self.assertLessEqual(w["run"]["done"], w["run"]["total"]); self.assertEqual(TEL.widget_violations(w), [])
        finally: EC.DIR = old_dir; shutil.rmtree(camp, ignore_errors=True)

    def test_widget_whitelist_rejects_unknown_fields_and_outcomes(self):
        self.tasks("e", 1); o = TEL.widget_payload(self.app); self.assertEqual(TEL.widget_violations(o), [])
        for mut in (lambda d: d.update(wins=3), lambda d: d["tasks"].update(wins=1), lambda d: d.update(now="C:\\secret\\path"), lambda d: d["experiments"][0].update(machine="MSI"), lambda d: d.update(state="win")):
            d = json.loads(json.dumps(o)); mut(d); self.assertTrue(TEL.widget_violations(d) or privacy.outcome_scan(d) or privacy.scan(d), mut)

    def test_pilot_and_results_traps_withheld_on_real_git_remote(self):
        """Publication REELLE vers un depot git nu : la telemetrie arrive, le resultat piege (victoires) d'une experience sans verdict est RETENU, jamais pousse."""
        self.traps(); remote = pathlib.Path(self.dir) / "remote.git"; subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        pub = Publisher(self.s, str(remote), BR, "", pathlib.Path(self.dir) / "pub"); pub.visibility_fn = lambda: "public"; self.app.publisher = pub
        pub.gate = privacy.Gate(released=lambda e: TEL.is_released(self.s, e))
        rows = self.s.q("SELECT path,status FROM publish"); self.assertTrue([r for r in rows if r["path"].startswith("results/d2_eval/")], "les resultats de taches sont bien en file (piege)")
        r = TEL.publish(self.app); self.assertGreaterEqual(r["queued"], 6)
        for th in threading.enumerate():
            if th.name == "telemetry-flush": th.join(60)
        pub.flush()
        ls = subprocess.run(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only", BR], capture_output=True, text=True).stdout.split()
        self.assertIn("reports/collect/telemetrie.json", ls); self.assertIn("reports/collect/telemetrie.md", ls); self.assertIn("reports/coordinateur/telemetrie.json", ls); self.assertIn("reports/coordinateur/widget.json", ls)
        alltxt = ""
        for f in ls:
            c = subprocess.run(["git", "--git-dir", str(remote), "show", f"{BR}:{f}"], capture_output=True, text=True).stdout; alltxt += c
            if f.startswith("reports/"): self.assertIsNone(OUTCOME_GREP.search(c), f); self.assertIsNone(SECRET_GREP.search(c), f)
        self.assertNotIn("531", alltxt); self.assertNotIn("win_rate", alltxt); self.assertNotIn("MSI-secret-name", alltxt)
        st = {x["path"]: x["status"] for x in self.s.q("SELECT path,status FROM publish")}
        self.assertEqual({v for k, v in st.items() if k.startswith("results/d2_eval/") and "succeeded" in k}, {"withheld"}, "issues de victoires retenues")
        self.assertEqual(st["reports/collect/telemetrie.json"], "published", "ACK distant verifie")
        # liberation explicite par l'administrateur : les resultats retenus repartent
        res = TEL.route_release(self.app, {"body": {"experiment": "d2_eval", "released": True}})[1]; self.assertGreaterEqual(res["requeued"], 3)
        pub.flush(); self.assertTrue([k for k, v in {x["path"]: x["status"] for x in self.s.q("SELECT path,status FROM publish")}.items() if k.startswith("results/d2_eval/") and v == "published"])

    def test_snapshot_replaces_file_and_keeps_history_in_git(self):
        remote = pathlib.Path(self.dir) / "remote.git"; subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        pub = Publisher(self.s, str(remote), BR, "", pathlib.Path(self.dir) / "pub"); pub.visibility_fn = lambda: "public"; self.app.publisher = pub
        self.tasks("e", 3); TEL.publish(self.app); [th.join(60) for th in threading.enumerate() if th.name == "telemetry-flush"]; pub.flush()
        show = lambda: json.loads(subprocess.run(["git", "--git-dir", str(remote), "show", f"{BR}:reports/e/telemetrie.json"], capture_output=True, text=True).stdout)
        self.assertEqual(show()["tasks"]["succeeded"], 0)
        self.run_one(self.w1); TEL.publish(self.app); [th.join(60) for th in threading.enumerate() if th.name == "telemetry-flush"]; pub.flush()
        self.assertEqual(show()["tasks"]["succeeded"], 1, "le fichier est REMPLACE, pas en conflit")
        n = len(subprocess.run(["git", "--git-dir", str(remote), "log", "--oneline", BR], capture_output=True, text=True).stdout.splitlines()); self.assertGreaterEqual(n, 3)
        self.assertEqual({r["status"] for r in self.s.q("SELECT status FROM publish WHERE path LIKE 'reports/%'")}, {"published"})
        self.assertFalse(self.s.q("SELECT 1 FROM events WHERE type='publish_conflict'"))

    def test_widget_dispatch_after_verified_telemetry_is_throttled(self):
        remote = pathlib.Path(self.dir) / "remote.git"; subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True); calls = []
        pub = Publisher(self.s, str(remote), BR, "", pathlib.Path(self.dir) / "pub"); pub.visibility_fn = lambda: "public"; pub.dispatch_fn = lambda slug, ev: calls.append(ev) or True
        pub._slug = lambda: "owner/repo"; pub.token = "jeton-de-test"; self.app.publisher = pub; self.tasks("e", 2)        # depot local, mais « slug GitHub » simule pour le declenchement
        TEL.publish(self.app); [th.join(60) for th in threading.enumerate() if th.name == "telemetry-flush"]; pub.flush()
        self.run_one(self.w1); TEL.publish(self.app); [th.join(60) for th in threading.enumerate() if th.name == "telemetry-flush"]; pub.flush()
        self.assertEqual(calls, ["ofsi-telemetry"], "un declenchement du workflow, puis limite de frequence (15 min par defaut)")


if __name__ == "__main__":
    unittest.main()
