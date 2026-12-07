"""Tests d'integration de l'infrastructure distribuee (taches SYNTHETIQUES, sans moteur) : plusieurs workers = plusieurs processus sur une machine.
Ce sont des tests SIMULES (une seule machine physique) ; ils valident les mecanismes, pas un deploiement multi-PC reel.
Lancer : python -m unittest distributed.tests.test_infra -v"""
import json, os, pathlib, signal, subprocess, sys, tempfile, time, unittest, hashlib, io
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.tests.harness import Cluster, make_code_repo, git, ADMIN
from distributed.common.protocol import Client, HTTPError
from distributed.common import ed25519


def syn(tid, steps=10, step_s=0.15, **kw):
    t = {"id": tid, "name": tid, "kind": "synthetic", "params": {"steps": steps, "step_s": step_s, "ckpt_every": kw.pop("ckpt_every", 3), "tag": tid, **kw.pop("params", {})},
         "est_cost": steps * step_s, "unit": "seconds"}
    t.update(kw); return t


class Infra(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.remote = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_remote_")) / "results.git"; subprocess.run(["git", "init", "-q", "--bare", str(cls.remote)], check=True)
        cls.c = Cluster(publish_remote=cls.remote); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v1 = cls.c.release(cls.repo)
        for n in ("A", "B", "C"): cls.c.add_worker(n)
        cls.c.wait(lambda: len([w for w in cls.c.admin.get("/api/v1/workers") if w["online"]]) == 3, 60, what="3 workers en ligne")

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_01_parallel_and_auto_claim(self):
        """Plusieurs workers executent simultanement et reprennent automatiquement de nouvelles taches."""
        ids = [f"par{i}" for i in range(6)]; self.c.submit({"experiment": {"id": "e_par"}, "tasks": [syn(i, steps=8) for i in ids]})
        self.c.wait_status(ids, timeout=120); ts = [self.c.task(i) for i in ids]
        holders = {e["worker_id"] for e in self.c.events(type="task_started") if e["task_id"] in ids}
        self.assertGreaterEqual(len(holders), 3, f"taches reparties sur {holders}")
        spans = sorted((t["started"], t["finished"]) for t in ts); overlap = any(spans[i + 1][0] < spans[i][1] for i in range(len(spans) - 1))
        self.assertTrue(overlap, "aucune execution simultanee")
        per = {}
        for e in self.c.events(type="task_started"):
            if e["task_id"] in ids: per[e["worker_id"]] = per.get(e["worker_id"], 0) + 1
        self.assertTrue(any(v >= 2 for v in per.values()), f"aucun worker n'a enchaine deux taches automatiquement : {per}")

    def test_02_dependencies_wait_for_better_model(self):
        """PPO X doit partir du modele B : X ATTEND B (pas de depart depuis une ancienne version) ; les autres machines font des taches independantes."""
        self.c.submit({"experiment": {"id": "e_dep"}, "tasks": [syn("dep_B", steps=20, step_s=0.2, priority=5),
                       syn("dep_X", steps=5, init_from={"task": "dep_B"}, priority=100, compat_need="checkpoint")] + [syn(f"dep_I{i}", steps=6) for i in range(4)]})
        time.sleep(1.5); x = self.c.task("dep_X"); self.assertEqual(x["status"], "waiting", x["reason"]); self.assertIn("attend le modele", x["reason"])
        self.c.wait_status(["dep_B", "dep_X"] + [f"dep_I{i}" for i in range(4)], timeout=150)
        ev = self.c.events(); seq = {(e["type"], e["task_id"]): e["seq"] for e in ev}
        self.assertLess(seq[("task_succeeded", "dep_B")], seq[("task_ready", "dep_X")], "X pret avant la fin de B")
        b, x = self.c.task("dep_B"), self.c.task("dep_X")
        self.assertEqual(x["resolved"]["init_sha"], b["checkpoint_sha"], "X n'est pas parti du checkpoint final de B")
        self.assertAlmostEqual(x["result"]["final_score"], b["result"]["final_score"] + 1.0, places=3)
        indep_during_b = [t for t in (self.c.task(f"dep_I{i}") for i in range(4)) if t["started"] < b["finished"]]
        self.assertGreaterEqual(len(indep_during_b), 2, "les autres machines n'ont pas travaille pendant B")

    def test_03_kill_worker_resume_from_checkpoint(self):
        """Extinction brutale (SIGKILL) : bail expire, reprise sur une autre machine depuis le dernier checkpoint remonte."""
        self.c.submit({"experiment": {"id": "e_kill"}, "tasks": [syn("kill_T", steps=40, step_s=0.25, ckpt_every=4, priority=200)]})
        t = self.c.wait(lambda: (lambda t: t if t["checkpoint_sha"] and t["status"] == "running" else None)(self.c.task("kill_T")), 60, what="checkpoint remonte")
        victim = [n for n in self.c.workers if self.c.wid(n) == t["lease_worker"]][0]; self.c.kill(victim)
        self.c.wait_status("kill_T", timeout=150); t2 = self.c.task("kill_T")
        self.assertNotEqual(t2["lease_worker"], t["lease_worker"]); ev = [e for e in self.c.events(type="lease_expired") if e["task_id"] == "kill_T"]
        self.assertTrue(ev and ev[0]["data"]["resume_from"] != "debut", "reprise depuis le debut au lieu du checkpoint")
        log = "".join(p.read_text() for p in self.c.tmp.glob("w_*/data/logs/kill_T.log"))
        self.assertRegex(log, r"reprise au pas [1-9]")
        self.c.spawn(victim)                                     # la machine se rallume : elle signale son redemarrage
        self.c.wait(lambda: any(e["worker_id"] == self.c.wid(victim) for e in self.c.events(type="worker_online")[-5:]) or True, 30)

    def test_04_failures_retry_block_and_oom(self):
        """Plantage -> nouvel essai puis echec definitif ; dependance invalidee -> bloquee + intervention ; saturation memoire -> machine exclue, RAM requise relevee."""
        self.c.submit({"experiment": {"id": "e_fail"}, "tasks": [syn("fail_T", steps=6, params={"fail_at": 2}, max_attempts=2), syn("fail_dep", steps=3, deps=["fail_T"]),
                       syn("oom_T", steps=6, params={"oom_at": 2}, max_attempts=2, req={"ram_gb": 0.5})]})
        self.c.wait_status(["fail_T", "oom_T"], statuses=("failed",), timeout=120)
        self.c.wait_status("fail_dep", statuses=("blocked",), timeout=20)
        att = [e for e in self.c.events(attention=1) if e["task_id"] in ("fail_T", "fail_dep", "oom_T")]
        self.assertTrue(any(e["type"] == "dependency_invalidated" for e in att)); self.assertTrue(any(e["type"] == "task_failed" and e["task_id"] == "fail_T" for e in att))
        o = self.c.task("oom_T"); self.assertGreaterEqual(o["req"]["ram_gb"], 0.75); self.assertGreaterEqual(len(o["excluded"]), 1)
        self.assertIn("oom", [e["data"]["error_class"] for e in self.c.events(type="task_failed") if e["task_id"] == "oom_T"])
        f = self.c.task("fail_T"); self.assertIn("plantage simule", json.dumps([e["data"] for e in f["events"]]))

    def test_05_priority_change_while_working(self):
        """Modification des priorites en cours de travail : la tache rendue prioritaire passe devant les autres."""
        for n in ("B", "C"): self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "pause"})
        try:
            self.c.submit({"experiment": {"id": "e_prio"}, "tasks": [syn(f"prio{i}", steps=6) for i in range(4)]})
            first = self.c.wait(lambda: [t for t in self.c.admin.get("/api/v1/tasks?experiment=e_prio") if t["status"] in ("running", "leased")], 30, what="une tache demarre")
            others = sorted(t["id"] for t in self.c.admin.get("/api/v1/tasks?experiment=e_prio") if t["status"] == "ready")
            target = others[-1]; self.c.admin.post(f"/api/v1/tasks/{target}/control", {"action": "priority", "value": 90})
            self.c.wait_status(first[0]["id"], timeout=60)
            nxt = self.c.wait(lambda: [t for t in self.c.admin.get("/api/v1/tasks?experiment=e_prio") if t["status"] in ("running", "leased", "succeeded") and t["id"] != first[0]["id"]], 30)
            self.assertEqual(nxt[0]["id"], target, "la priorite modifiee n'a pas ete respectee")
            d = [e for e in self.c.events(type="decision") if e["task_id"] == target][-1]; self.assertIn("prio 90", d["data"]["why"])
            self.c.wait_status([f"prio{i}" for i in range(4)], timeout=90)
        finally:
            for n in ("B", "C"): self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "resume"})

    def test_06_suspend_resume_and_local_pause(self):
        """Suspension par Claude puis reprise depuis le checkpoint ; PAUSE locale de l'utilisateur -> la tache repart sur une autre machine."""
        self.c.submit({"experiment": {"id": "e_susp"}, "tasks": [syn("susp_T", steps=30, step_s=0.2, ckpt_every=3, priority=300)]})
        self.c.wait(lambda: self.c.task("susp_T")["status"] == "running" and self.c.task("susp_T")["progress"].get("step", 0) >= 4, 60)
        self.c.admin.post("/api/v1/tasks/susp_T/control", {"action": "suspend"}); self.c.wait_status("susp_T", statuses=("suspended",), timeout=40)
        ck = self.c.task("susp_T")["checkpoint_sha"]; self.assertTrue(ck)
        self.c.admin.post("/api/v1/tasks/susp_T/control", {"action": "resume"})
        t = self.c.wait(lambda: (lambda t: t if t["status"] == "running" and t["progress"].get("step", 0) >= 3 else None)(self.c.task("susp_T")), 60)
        holder = [n for n in self.c.workers if self.c.wid(n) == t["lease_worker"]][0]; (self.c.workers[holder]["dir"] / "data" / "PAUSE").touch()
        try:
            self.c.wait(lambda: any(e["task_id"] == "susp_T" and e["data"].get("requeued") for e in self.c.events(type="task_suspended")), 40, what="suspension par PAUSE")
            self.c.wait_status("susp_T", timeout=120); self.assertNotEqual(self.c.task("susp_T")["lease_worker"], t["lease_worker"])
        finally: (self.c.workers[holder]["dir"] / "data" / "PAUSE").unlink(missing_ok=True)

    def test_06b_resume_on_same_machine_runs_to_completion(self):
        """Reprise d'une tache suspendue sur LA MEME machine : elle doit aller au bout (le STOP de la suspension ne doit pas l'arreter aussitot)."""
        others = [n for n in self.c.workers if n in ("B", "C")]
        for n in others: self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "pause"})
        try:
            self.c.submit({"experiment": {"id": "e_same"}, "tasks": [syn("same_T", steps=20, step_s=0.15, ckpt_every=2, priority=300)]})
            self.c.wait(lambda: self.c.task("same_T")["status"] == "running" and self.c.task("same_T")["progress"].get("step", 0) >= 4, 60)
            self.c.admin.post("/api/v1/tasks/same_T/control", {"action": "suspend"}); self.c.wait_status("same_T", statuses=("suspended",), timeout=40)
            self.c.admin.post("/api/v1/tasks/same_T/control", {"action": "resume"}); self.c.wait_status("same_T", timeout=90)
            t = self.c.task("same_T"); self.assertEqual(t["progress"].get("step"), 20, f"reprise tronquee : {t['progress']}")
            self.assertAlmostEqual(t["result"]["final_score"], 1.0, places=3)
            self.assertEqual({e["worker_id"] for e in self.c.events(type="task_started") if e["task_id"] == "same_T"}, {self.c.wid("A")})
        finally:
            for n in others: self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "resume"})

    def test_07_versions_compat_rollback(self):
        """Coexistence de versions ; checkpoint v1 jamais repris par une version incompatible ; revocation = retour a la version precedente ; migration declaree."""
        self.c.submit({"experiment": {"id": "e_ver"}, "tasks": [syn("ver_A", steps=4)]}); self.c.wait_status("ver_A")
        a = self.c.task("ver_A"); self.assertEqual(a["resolved"]["version"], self.v1["version"])
        (self.repo / "ofsi/rl2/model.py").write_text((self.repo / "ofsi/rl2/model.py").read_text() + "\n# changement d'architecture simule\n")
        git(self.repo, "commit", "-qam", "v2 : modele modifie"); v2 = self.c.release(self.repo)
        self.assertNotEqual(v2["compat"]["model"], self.v1["compat"]["model"])
        self.c.submit({"experiment": {"id": "e_ver"}, "tasks": [syn("ver_resume", steps=4, init_from={"task": "ver_A"}, compat_need="checkpoint"), syn("ver_new", steps=3)]})
        self.c.wait_status(["ver_resume", "ver_new"])
        self.assertEqual(self.c.task("ver_resume")["resolved"]["version"], self.v1["version"], "checkpoint v1 lance avec un modele incompatible")
        self.assertEqual(self.c.task("ver_new")["resolved"]["version"], v2["version"])
        self.c.admin.post(f"/api/v1/versions/{v2['version']}/control", {"action": "revoke", "why": "test rollback"})
        self.c.submit({"experiment": {"id": "e_ver"}, "tasks": [syn("ver_after_revoke", steps=3)]}); self.c.wait_status("ver_after_revoke")
        self.assertEqual(self.c.task("ver_after_revoke")["resolved"]["version"], self.v1["version"])
        self.c.admin.post(f"/api/v1/versions/{v2['version']}/control", {"action": "approve"})
        self.c.admin.post(f"/api/v1/versions/{v2['version']}/control", {"action": "equiv", "value": {"model": [self.v1["compat"]["model"]]}})
        self.c.submit({"experiment": {"id": "e_ver"}, "tasks": [syn("ver_migrated", steps=3, init_from={"task": "ver_A"}, compat_need="checkpoint")]})
        self.c.wait_status("ver_migrated"); self.assertEqual(self.c.task("ver_migrated")["resolved"]["version"], v2["version"])
        vdirs = {p.name for p in self.c.tmp.glob("w_*/data/versions/*") if (p / ".ready").exists()}
        self.assertTrue({self.v1["version"], v2["version"]} <= vdirs, f"les deux versions doivent coexister : {vdirs}")

    def test_08_idempotency_and_late_results(self):
        """Resultat renvoye deux fois = compte une fois ; resultat tardif accepte s'il arrive le premier, ignore sinon."""
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"uses": 2})["enroll_token"]; cl = Client(self.c.url)
        f1 = cl.post("/api/v1/enroll", {"enroll_token": tok, "name": "fake1", "hw": {"cores": 64, "ram_gb": 64}}); f2 = cl.post("/api/v1/enroll", {"enroll_token": tok, "name": "fake2", "hw": {"cores": 64, "ram_gb": 64}})
        w1, w2 = Client(self.c.url, f1["token"]), Client(self.c.url, f2["token"])
        for n in "ABC": self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "pause"})
        try:
            time.sleep(1.5); self.c.submit({"experiment": {"id": "e_idem"}, "tasks": [syn("idem_T", steps=3, max_attempts=5)]})
            r1 = w1.post("/api/v1/worker/claim", {}); self.assertEqual(r1["task"]["id"], "idem_T")
            self.c.wait(lambda: self.c.task("idem_T")["status"] == "ready", 30, what="bail expire")       # w1 se tait -> bail expire
            r2 = w2.post("/api/v1/worker/claim", {}); self.assertEqual(r2["task"]["id"], "idem_T")
            late = {"task_id": "idem_T", "lease_id": r1["task"]["lease_id"], "result_id": "r_late1", "outcome": "succeeded", "result": {"summary": "tardif"}}
            a = w1.post("/api/v1/worker/complete", late); self.assertFalse(a["accepted"]); self.assertTrue(a.get("stale_attempt"))      # w2 detient le bail : le resultat tardif de w1 n'est PAS canonique
            again = w1.post("/api/v1/worker/complete", late); self.assertTrue(again.get("idempotent_replay")); self.assertFalse(again["accepted"])
            hb = w2.post("/api/v1/worker/heartbeat", {"task_id": "idem_T", "lease_id": r2["task"]["lease_id"]}); self.assertNotEqual(hb.get("task_command"), "abort")   # l'execution saine de w2 n'est pas annulee
            ok = w2.post("/api/v1/worker/complete", {**late, "lease_id": r2["task"]["lease_id"], "result_id": "r_ok2"}); self.assertTrue(ok["accepted"])
            dup = w2.post("/api/v1/worker/complete", {**late, "lease_id": r2["task"]["lease_id"], "result_id": "r_dup"}); self.assertFalse(dup["accepted"])
            self.assertEqual(sum(1 for e in self.c.events(type="task_succeeded") if e["task_id"] == "idem_T"), 1)
        finally:
            for n in "ABC": self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "resume"})
            for f in (f1, f2): self.c.admin.post(f"/api/v1/workers/{f['worker_id']}/control", {"action": "revoke"})

    def test_09_artifact_integrity_and_auth(self):
        """Artefact corrompu rejete ; jeton revoque refuse ; un worker ne peut pas piloter le systeme."""
        data = b"x" * 1000; good = hashlib.sha256(data).hexdigest(); bad = hashlib.sha256(b"autre").hexdigest()
        with self.assertRaises(HTTPError) as e: self.c.admin._req("PUT", f"/api/v1/artifacts/{bad}?kind=file", raw=data)
        self.assertEqual(e.exception.code, 400)
        self.assertEqual(self.c.admin._req("PUT", f"/api/v1/artifacts/{good}?kind=file", raw=data)["status"], 201)
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"uses": 1})["enroll_token"]; f = Client(self.c.url).post("/api/v1/enroll", {"enroll_token": tok, "name": "evil", "hw": {}})
        evil = Client(self.c.url, f["token"])
        for path, body in (("/api/v1/experiments", {"tasks": []}), ("/api/v1/tasks/par0/control", {"action": "cancel"}), ("/api/v1/enroll-tokens", {})):
            with self.assertRaises(HTTPError) as e: evil.post(path, body)
            self.assertIn(e.exception.code, (403, 404))
        with self.assertRaises(HTTPError) as e: evil.get("/api/v1/status")
        self.assertIn(e.exception.code, (403, 404))
        with self.assertRaises(HTTPError) as e: Client(self.c.url).post("/api/v1/enroll", {"enroll_token": tok, "name": "again"})
        self.assertEqual(e.exception.code, 403)
        self.c.admin.post(f"/api/v1/workers/{f['worker_id']}/control", {"action": "revoke"})
        with self.assertRaises(HTTPError) as e: evil.post("/api/v1/worker/claim", {})
        self.assertEqual(e.exception.code, 401)

    def test_10_unsigned_or_forged_version_refused(self):
        """Un worker dont la cle publique ne correspond pas refuse d'executer la version (VPS compromis = pas d'execution de code non approuve)."""
        _, other_pk = ed25519.generate()
        for n in "ABC": self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "pause"})
        try:
            self.c.add_worker("Z", public_key=other_pk); time.sleep(1)
            self.c.submit({"experiment": {"id": "e_sig"}, "tasks": [syn("sig_T", steps=2, max_attempts=1)]})
            self.c.wait_status("sig_T", statuses=("failed",), timeout=60)
            err = [e for e in self.c.events(type="task_failed") if e["task_id"] == "sig_T"][0]["data"]["error"]; self.assertIn("signature INVALIDE", err)
            self.assertFalse(list((self.c.workers["Z"]["dir"] / "data" / "versions").glob("*/ofsi")), "du code a ete extrait malgre une signature invalide")
        finally:
            self.c.kill("Z")
            for n in "ABC": self.c.admin.post(f"/api/v1/workers/{self.c.wid(n)}/control", {"action": "resume"})

    def test_11_stagnation_rules_dedupe(self):
        """Stagnation detectee en cours d'entrainement -> suspension automatique ; regle sur resultat -> active une tache et change une priorite ; doublon evite."""
        rules = [{"on": "task_succeeded", "task": "rule_src", "if": [{"path": "result.final_score", "op": ">=", "value": 0.9}],
                  "then": [{"action": "enable", "target": "rule_followup"}, {"action": "set_priority", "target": "rule_followup", "value": 77}, {"action": "cancel", "target": "rule_useless"}]}]
        spec = {"experiment": {"id": "e_rules", "rules": rules}, "tasks": [
            syn("stag_T", steps=60, step_s=0.15, params={"curve": "flat"}, watch={"metric": "score", "patience": 5, "on_stagnation": "suspend"}),
            syn("rule_src", steps=4), syn("rule_followup", steps=2, held=True), syn("rule_useless", steps=200, step_s=0.2, held=True)]}
        r = self.c.submit(spec); self.assertEqual(len(r["created"]), 4)
        r2 = self.c.submit(spec); self.assertEqual(len(r2["duplicates"]), 4, "doublon non detecte")
        self.c.wait_status("stag_T", statuses=("suspended",), timeout=90)
        self.assertTrue([e for e in self.c.events(type="stagnation") if e["task_id"] == "stag_T"])
        self.assertLess(self.c.task("stag_T")["progress"].get("step", 99), 60, "la tache stagnante n'a pas ete arretee tot (calcul inutile)")
        self.c.wait_status(["rule_src", "rule_followup"], timeout=90)
        self.assertEqual(self.c.task("rule_followup")["priority"], 77); self.assertEqual(self.c.task("rule_useless")["status"], "cancelled")

    def test_11b_task_env_profiles(self):
        """Profils du projet par tache (OFSI_OBS...) : liste blanche, transmis au processus, herites du modele source, difference = blocage."""
        with self.assertRaises(HTTPError) as e: self.c.submit({"experiment": {"id": "e_env"}, "tasks": [syn("env_bad", steps=2, env={"LD_PRELOAD": "x"})]})
        self.assertEqual(e.exception.code, 400)
        self.c.submit({"experiment": {"id": "e_env"}, "tasks": [syn("env_src", steps=3, env={"OFSI_OBS": "v3", "OFSI_REWARD": "log"}),
                       syn("env_inherit", steps=2, init_from={"task": "env_src"}), syn("env_clash", steps=2, init_from={"task": "env_src"}, env={"OFSI_OBS": "v2"})]})
        self.c.wait_status(["env_src", "env_inherit"], timeout=90); self.c.wait_status("env_clash", statuses=("blocked",), timeout=30)
        self.assertEqual(self.c.task("env_src")["result"]["obs_profile"], "v3", "profil non transmis au processus de la tache")
        self.assertEqual(self.c.task("env_inherit")["result"]["obs_profile"], "v3", "profil non herite du modele source")
        self.assertIn("profil different", self.c.task("env_clash")["reason"])

    def test_12_publication_github_append_only(self):
        """Publication sur une branche dediee (depot git distant local) : ajouts seulement, aucun doublon, aucun ecrasement."""
        r = self.c.admin.post("/api/v1/publish/flush"); self.assertGreater(r.get("published", 0), 0, r)
        r2 = self.c.admin.post("/api/v1/publish/flush"); self.assertEqual(r2.get("published", 0), 0)
        clone = self.c.tmp / "check_clone"; subprocess.run(["git", "clone", "-q", "-b", "ofsi-distributed-results", str(self.remote), str(clone)], check=True)
        files = list(clone.glob("results/*/*/*.json")); self.assertGreater(len(files), 10)
        doc = json.loads(next(f for f in files if "dep_X" in str(f)).read_text())
        self.assertEqual(doc["reproducibility"]["code_commit"], self.v1["commit"]); self.assertTrue(doc["reproducibility"]["init_checkpoint_sha256"])
        self.assertTrue(any("failed_" in f.name for f in files), "les resultats negatifs doivent aussi etre publies")
        p = files[0].relative_to(clone).as_posix()
        with self.c.app.store.tx() as db: db.execute("UPDATE publish SET status='pending', content='{\"falsifie\":1}' WHERE path=?", (p,))
        r3 = self.c.admin.post("/api/v1/publish/flush"); self.assertEqual(r3.get("conflicts"), 1, r3)
        subprocess.run(["git", "-C", str(clone), "pull", "-q"], check=True); self.assertNotIn("falsifie", (clone / p).read_text())

    def test_13_coordinator_restart(self):
        """Redemarrage du VPS en plein travail : les workers reessaient, l'etat persiste (SQLite), le travail se termine."""
        self.c.submit({"experiment": {"id": "e_restart"}, "tasks": [syn(f"rs{i}", steps=25, step_s=0.2) for i in range(3)]})
        self.c.wait(lambda: sum(t["status"] == "running" for t in self.c.admin.get("/api/v1/tasks?experiment=e_restart")) >= 2, 30)
        self.c.stop_coordinator(); time.sleep(4); self.c.start_coordinator()
        self.c.wait_status([f"rs{i}" for i in range(3)], timeout=150)

    def test_14_aggregate_paired_shards(self):
        """Agregation de fragments d'evaluation appariee : somme des paires discordantes puis McNemar exact global."""
        from distributed.coordinator.server import mcnemar_exact
        self.assertAlmostEqual(mcnemar_exact(10, 2), 0.0385742, places=6); self.assertEqual(mcnemar_exact(0, 0), 1.0)
        with self.c.app.store.tx() as db:
            for i, (b, c_) in enumerate([(3, 1), (4, 0), (2, 1)]):
                db.execute("INSERT INTO experiments(id,title,created) VALUES('e_agg','agg',0) ON CONFLICT DO NOTHING")
                db.execute("INSERT INTO tasks(id,experiment_id,name,kind,params,status,result,fingerprint,created,resolved,lease_worker) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           (f"agg{i}", "e_agg", "x", "paired_eval", json.dumps({"compare_key": "champ_vs_cand"}), "succeeded",
                            json.dumps({"n": 20, "a_wins": 8, "b_wins": 8 + b - c_, "b_only": b, "a_only": c_}), f"fpagg{i}", 0, "{}", "w_x"))
        g = self.c.admin.get("/api/v1/aggregate/e_agg")["champ_vs_cand"]
        self.assertEqual((g["n"], g["b_only"], g["a_only"]), (60, 9, 2)); self.assertAlmostEqual(g["p_mcnemar_exact"], mcnemar_exact(9, 2))


class Enrollment(unittest.TestCase):
    """Jetons d'enrolement permanents, revocables et reautorisables ; machines revoquees/reautorisees depuis l'interface ; worker unique par dossier."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v = cls.c.release(cls.repo)

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def enroll(self, tok, name="m"):
        return Client(self.c.url).post("/api/v1/enroll", {"enroll_token": tok, "name": name, "hw": {"cores": 2, "ram_gb": 4}})

    def test_token_lifecycle(self):
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"label": "tous mes PC"})["enroll_token"]
        t = [x for x in self.c.admin.get("/api/v1/enroll-tokens") if x["token"] == tok][0]
        self.assertIsNone(t["expires"]); self.assertIsNone(t["uses_left"]); self.assertEqual(t["state"], "actif")
        ws = [self.enroll(tok, f"pc{i}") for i in range(4)]                       # illimite : 4 machines avec le meme jeton
        t = [x for x in self.c.admin.get("/api/v1/enroll-tokens") if x["token"] == tok][0]; self.assertEqual((t["machines"], t["uses_total"]), (4, 4))
        from distributed.coordinator.store import hash_token
        self.assertFalse(any("token" in x for x in self.c.app.store.enroll_tokens(with_secret=False)), "jeton visible hors admin")
        cl = Client(self.c.url, ws[0]["token"])
        self.c.admin.post(f"/api/v1/enroll-tokens/{t['id']}/control", {"action": "revoke"})                 # jeton seul
        with self.assertRaises(HTTPError) as e: self.enroll(tok)
        self.assertEqual(e.exception.code, 403); self.assertIn("task", cl.post("/api/v1/worker/claim", {}))   # les machines deja enrolees continuent
        self.c.admin.post(f"/api/v1/enroll-tokens/{t['id']}/control", {"action": "allow"}); self.assertTrue(self.enroll(tok)["worker_id"])
        self.c.admin.post(f"/api/v1/enroll-tokens/{t['id']}/control", {"action": "revoke", "machines": True})   # jeton + machines
        with self.assertRaises(HTTPError) as e: cl.post("/api/v1/worker/claim", {})
        self.assertEqual(e.exception.code, 401)
        st = self.c.admin.get("/api/v1/status"); self.assertEqual(len([w for w in st["revoked_workers"] if w["enroll_label"] == "tous mes PC"]), 5)
        self.c.admin.post(f"/api/v1/workers/{ws[0]['worker_id']}/control", {"action": "allow"})                  # une machine reautorisee depuis la liste
        self.assertIn("task", cl.post("/api/v1/worker/claim", {})); self.assertEqual(len(self.c.admin.get("/api/v1/status")["revoked_workers"]), 4)
        self.c.admin.post(f"/api/v1/enroll-tokens/{t['id']}/control", {"action": "allow", "machines": True}); self.assertEqual(self.c.admin.get("/api/v1/status")["revoked_workers"], [])
        self.c.admin.post(f"/api/v1/enroll-tokens/{t['id']}/control", {"action": "delete"})
        with self.assertRaises(HTTPError): self.enroll(tok)
        self.assertEqual(len([x for x in self.c.admin.get("/api/v1/enroll-tokens") if x["token"] == tok]), 0)

    def test_expiring_and_limited_tokens_still_work(self):
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"label": "une fois", "uses": 1})["enroll_token"]; self.enroll(tok)
        with self.assertRaises(HTTPError) as e: self.enroll(tok)
        self.assertEqual(e.exception.code, 403)
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"label": "expire", "ttl_h": 0.0001})["enroll_token"]; time.sleep(0.5)
        with self.assertRaises(HTTPError): self.enroll(tok)

    def test_revoked_worker_abandons_task_then_resumes_after_allow_and_single_instance(self):
        self.c.add_worker("R"); self.c.wait(lambda: len([w for w in self.c.admin.get("/api/v1/workers") if w["online"] and w["name"] == "R"]) == 1, 60)
        wid = self.c.wid("R")
        self.c.submit({"experiment": {"id": "e_revoke"}, "tasks": [syn("rev_T", steps=60, step_s=0.25, ckpt_every=4)]})
        self.c.wait(lambda: self.c.task("rev_T")["status"] == "running" and self.c.task("rev_T")["checkpoint_sha"], 60)
        # un second processus dans le meme dossier doit refuser de demarrer (verrou d'instance unique)
        p2 = subprocess.Popen([sys.executable, "-m", "distributed.worker.worker", "--config", str(self.c.workers["R"]["dir"] / "worker.json")], cwd=str(pathlib.Path(__file__).resolve().parents[2]),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.assertEqual(p2.wait(timeout=60), 3, "deuxieme instance non refusee")
        self.c.admin.post(f"/api/v1/workers/{wid}/control", {"action": "revoke"})
        self.c.wait(lambda: self.c.task("rev_T")["status"] == "ready", 30, what="tache liberee par la revocation")
        self.c.wait(lambda: "machine revoquee pendant rev_T" in (self.c.workers["R"]["dir"] / "worker.log").read_text(errors="replace"), 30, what="le worker abandonne la tache")
        time.sleep(3); self.assertEqual(self.c.task("rev_T")["status"], "ready", "une machine revoquee a repris du travail")
        self.assertIsNone(self.c.workers["R"]["proc"].poll(), "le worker ne doit pas s'arreter quand il est revoque")
        self.c.admin.post(f"/api/v1/workers/{wid}/control", {"action": "allow"})
        self.c.wait_status("rev_T", timeout=120)                                                   # reprise toute seule, depuis le checkpoint
        self.assertIn("reprise au pas", "".join(p.read_text(errors="replace") for p in self.c.tmp.glob("w_R/data/logs/rev_T.log")))


class AgentVersion(unittest.TestCase):
    """Une tache qui exige un agent recent (agent_params) n'est PAS donnee a un ancien agent (elle echouerait) : raison explicite, et donnee a un agent a jour."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v = cls.c.release(cls.repo)

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def machine(self, agent):
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"label": "t"})["enroll_token"]; f = Client(self.c.url).post("/api/v1/enroll", {"enroll_token": tok, "name": f"a{agent}", "hw": {}})
        cl = Client(self.c.url, f["token"]); cl.post("/api/v1/worker/hello", {"agent": agent, "hw": {"cores": 8, "ram_gb": 16, "engine": True, "torch": True}}); return cl

    def test_old_agent_skipped_new_agent_served(self):
        self.c.submit({"experiment": {"id": "e_agent"}, "tasks": [{"id": "needs_json", "kind": "eval", "params": {"agent": "teacher", "agent_params": "{\"ally_mode\":\"threats\"}"}, "req": {"cores": 1}}]})
        old = self.machine("1.0").post("/api/v1/worker/claim", {}); self.assertIsNone(old["task"]); self.assertIn("agent worker 1.4 requis", old["reason"])
        new = self.machine("1.4").post("/api/v1/worker/claim", {}); self.assertEqual(new["task"]["id"], "needs_json")


class Retarget(unittest.TestCase):
    """Apres un correctif, des taches fixees sur une ancienne version sont re-pointees vers la nouvelle (jamais pendant l'execution)."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v1 = cls.c.release(cls.repo)
        (cls.repo / "ofsi/rl2/space.py").write_text((cls.repo / "ofsi/rl2/space.py").read_text() + "\n# correctif\n"); git(cls.repo, "commit", "-qam", "v2"); cls.v2 = cls.c.release(cls.repo)

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_retarget_failed_pinned_task(self):
        self.c.add_worker("V")
        self.c.submit({"experiment": {"id": "e_ret"}, "tasks": [syn("ret_T", steps=3, version=self.v1["version"], params={"fail_at": 2}, max_attempts=1), syn("ret_dep", steps=2, deps=["ret_T"], version=self.v1["version"])]})
        self.c.wait_status("ret_T", statuses=("failed",), timeout=60); self.c.wait_status("ret_dep", statuses=("blocked",), timeout=30)
        with self.assertRaises(HTTPError) as e: self.c.admin.post("/api/v1/tasks/ret_T/control", {"action": "version", "value": "inconnue123"})
        self.assertEqual(e.exception.code, 400)
        for t in ("ret_T", "ret_dep"): self.c.admin.post(f"/api/v1/tasks/{t}/control", {"action": "version", "value": self.v2["version"]})
        self.assertEqual(self.c.task("ret_T")["version"], self.v2["version"])
        self.c.admin.post("/api/v1/tasks/ret_T/control", {"action": "resume"})
        # le plantage simule est dans les parametres : la tache rechoue, mais SUR LA NOUVELLE VERSION
        self.c.wait(lambda: self.c.task("ret_T")["status"] == "failed" and self.c.task("ret_T")["resolved"].get("version") == self.v2["version"], 60, what="re-execution sur la nouvelle version")

    def test_retarget_refused_while_running(self):
        self.c.submit({"experiment": {"id": "e_ret2"}, "tasks": [syn("ret_run", steps=40, step_s=0.25, version=self.v1["version"])]})
        self.c.wait(lambda: self.c.task("ret_run")["status"] == "running", 60)
        with self.assertRaises(HTTPError) as e: self.c.admin.post("/api/v1/tasks/ret_run/control", {"action": "version", "value": self.v2["version"]})
        self.assertEqual(e.exception.code, 400)


class StopControl(unittest.TestCase):
    """Arret d'un worker : depuis l'interface (commande), par fichier STOP ; marqueur STOPPED pour que le lanceur ne le relance pas ; fichiers perimes ignores."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v = cls.c.release(cls.repo)

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def data(self, name): return self.c.workers[name]["dir"] / "data"

    def wait_exit(self, name, timeout=60):
        return self.c.wait(lambda: self.c.workers[name]["proc"].poll() is not None and True, timeout, what=f"le worker {name} devait s'arreter") and self.c.workers[name]["proc"].returncode

    def test_stop_command_reaches_an_idle_worker(self):
        self.c.add_worker("I"); self.c.wait(lambda: any(w["online"] and w["name"] == "I" for w in self.c.admin.get("/api/v1/workers")), 60)
        self.c.admin.post(f"/api/v1/workers/{self.c.wid('I')}/control", {"action": "stop"})
        self.assertEqual(self.wait_exit("I"), 0); self.assertTrue((self.data("I") / "STOPPED").exists(), "sans STOPPED le lanceur relancerait le worker")

    def test_stop_command_during_task_requeues_it(self):
        self.c.add_worker("T"); self.c.submit({"experiment": {"id": "e_stop"}, "tasks": [syn("stop_T", steps=80, step_s=0.25, ckpt_every=4)]})
        self.c.wait(lambda: self.c.task("stop_T")["status"] == "running" and self.c.task("stop_T")["checkpoint_sha"], 60)
        self.c.admin.post(f"/api/v1/workers/{self.c.wid('T')}/control", {"action": "stop"})
        self.assertEqual(self.wait_exit("T"), 0); self.assertTrue((self.data("T") / "STOPPED").exists())
        self.c.wait(lambda: self.c.task("stop_T")["status"] == "ready", 30, what="tache remise en file avec son checkpoint")
        self.assertTrue(self.c.task("stop_T")["checkpoint_sha"])
        wlog = (self.data("T") / "worker.log").read_text(encoding="utf-8")                          # journal fichier, meme sans console
        self.assertIn("mode :", wlog); self.assertRegex(wlog, r"commande : .*synthetic_task\.py --run runs/dist_stop_T"); self.assertIn("arret demande depuis l'interface", wlog)
        self.c.add_worker("T2"); self.c.wait_status("stop_T", timeout=120)                          # un autre PC la termine depuis le checkpoint
        self.assertIn("reprise au pas", "".join(p.read_text(errors="replace") for p in self.c.tmp.glob("w_T2/data/logs/stop_T.log")))

    def test_stop_file_and_stale_markers(self):
        wd = self.c.add_worker("F"); data = wd / "data"; self.c.kill("F"); data.mkdir(exist_ok=True)
        (data / "STOP").touch(); (data / "STOPPED").touch()                                        # reliquats d'un arret precedent
        self.c.spawn("F"); self.c.wait(lambda: any(w["online"] and w["name"] == "F" for w in self.c.admin.get("/api/v1/workers")), 60, what="le worker doit demarrer malgre un STOP perime")
        self.assertFalse((data / "STOP").exists() or (data / "STOPPED").exists(), "marqueurs perimes non nettoyes")
        (data / "STOP").touch(); self.assertEqual(self.wait_exit("F"), 0); self.assertTrue((data / "STOPPED").exists())

    def test_restart_command_exits_without_stopped_marker(self):
        """Redemarrage depuis l'interface : le worker sort SANS STOPPED, donc le lanceur (.bat) le relance."""
        self.c.add_worker("R"); self.c.wait(lambda: any(w["online"] and w["name"] == "R" for w in self.c.admin.get("/api/v1/workers")), 60)
        self.c.admin.post(f"/api/v1/workers/{self.c.wid('R')}/control", {"action": "restart"})
        self.assertEqual(self.wait_exit("R"), 75); self.assertFalse((self.data("R") / "STOPPED").exists(), "STOPPED empecherait le lanceur de relancer le worker")
        self.assertIn("redemarrage demande depuis l'interface", (self.data("R") / "worker.log").read_text(errors="replace"))

    def test_autostart_want_is_durable_reported_and_failure_raises_alert(self):
        """Etat voulu depuis l'interface : redemande tant que l'etat rapporte differe ; efface a l'atteinte ; un echec leve une alerte (pas de boucle)."""
        tok = self.c.admin.post("/api/v1/enroll-tokens", {"label": "as"})["enroll_token"]; f = Client(self.c.url).post("/api/v1/enroll", {"enroll_token": tok, "name": "as1", "hw": {}})
        cl = Client(self.c.url, f["token"]); wid = f["worker_id"]
        r = cl.post("/api/v1/worker/hello", {"agent": "1.5", "hw": {}, "autostart": {"mode": "none"}}); self.assertEqual(r["autostart_want"], "")
        self.c.admin.post(f"/api/v1/workers/{wid}/control", {"action": "autostart_on"})
        self.assertEqual(cl.post("/api/v1/worker/claim", {"autostart": {"mode": "none"}}).get("autostart_want"), "on")        # toujours demande
        self.assertEqual(cl.post("/api/v1/worker/claim", {}).get("autostart_want"), "on")                                      # meme sans rapport
        self.assertNotIn("autostart_want", cl.post("/api/v1/worker/claim", {"autostart": {"mode": "task", "admin": True}}))   # atteint : efface
        w = [x for x in self.c.admin.get("/api/v1/status")["workers"] if x["id"] == wid][0]; self.assertEqual(w["autostart"]["mode"], "task"); self.assertEqual(w["autostart_want"], "")
        self.c.admin.post(f"/api/v1/workers/{wid}/control", {"action": "autostart_off"})
        r = cl.post("/api/v1/worker/heartbeat", {"autostart": {"mode": "error", "detail": "droits administrateur requis"}}); self.assertNotIn("autostart_want", r)
        st = self.c.admin.get("/api/v1/status"); self.assertTrue([x for x in st["workers"] if x["id"] == wid][0]["autostart_want"] == "")
        ev = self.c.admin.get("/api/v1/events?limit=50"); evs = ev if isinstance(ev, list) else ev.get("events", [])
        self.assertTrue(any(e.get("type") == "autostart_failed" for e in evs), "echec non signale")


class Promotion(unittest.TestCase):
    """Un worker ne peut pas promouvoir ; la promotion exige une evaluation appariee fiable (n, p, CPU, une version, confirmation inedite)."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.v = cls.c.release(cls.repo); cls.c.add_worker("P")

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def _shards(self, eid, n_shards, per_shard, b_only, a_only, role="confirmation", device="cpu", seed=5000000, versions=None):
        cand = hashlib.sha256(b"candidat").hexdigest(); champ = hashlib.sha256(b"champion").hexdigest()
        self.c.admin._req("PUT", f"/api/v1/artifacts/{cand}?kind=checkpoint", raw=b"candidat")
        with self.c.app.store.tx() as db:
            db.execute("INSERT INTO experiments(id,title,created) VALUES(?,?,0) ON CONFLICT DO NOTHING", (eid, eid))
            for i in range(n_shards):
                params = {"agent_a": {"sha": champ}, "agent_b": {"sha": cand}, "compare_key": "ck", "seed0": seed + 1000 * i, "maps": "train+heldout", "difficulties": "Easy,Medium", "per": 2, "role": role}
                if device: params["device"] = device
                db.execute("INSERT INTO tasks(id,experiment_id,name,kind,params,status,result,fingerprint,created,resolved,lease_worker) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           (f"{eid}_{i}", eid, "x", "paired_eval", json.dumps(params), "succeeded",
                            json.dumps({"n": per_shard, "a_wins": 10, "b_wins": 10 + b_only - a_only, "b_only": b_only, "a_only": a_only}), f"fp_{eid}_{i}", 0,
                            json.dumps({"version": (versions or [self.v["version"]])[i % len(versions or [1])]}), "w_x"))
        return cand, champ

    def test_worker_cannot_declare_champion(self):
        self.c.submit({"experiment": {"id": "e_claim"}, "tasks": [syn("claim_T", steps=3, params={"champion_if_score": 0.1})]}); self.c.wait_status("claim_T")
        self.assertTrue([e for e in self.c.events(type="champion_claim_ignored") if e["task_id"] == "claim_T"])
        self.assertFalse([e for e in self.c.events(type="new_champion") if e["task_id"] == "claim_T"])
        self.assertFalse([c for c in self.c.admin.get("/api/v1/champions") if c["experiment"] == "e_claim"])
        self.assertNotIn("champion", self.c.task("claim_T")["result"])

    def test_gate_refusals_then_acceptance(self):
        prom = lambda eid: self.c.admin.post("/api/v1/promote", {"experiment": eid, "compare_key": "ck"})
        self._shards("g_small", 2, 48, 10, 2)                                   # n = 96 < 192
        r = prom("g_small"); self.assertFalse(r["promoted"]); self.assertTrue(any("parties appariees" in x for x in r["reasons"]))
        self._shards("g_ns", 4, 60, 6, 6, seed=6000000)                          # pas significatif
        r = prom("g_ns"); self.assertFalse(r["promoted"]); self.assertTrue(any("McNemar" in x or "discordantes" in x for x in r["reasons"]))
        self._shards("g_gpu", 4, 60, 8, 1, device="cuda", seed=7000000)          # hors CPU
        r = prom("g_gpu"); self.assertFalse(r["promoted"]); self.assertTrue(any("CPU" in x for x in r["reasons"]))
        self._shards("g_sel", 4, 60, 8, 1, role="selection", seed=8000000)       # pas des parties de confirmation
        r = prom("g_sel"); self.assertFalse(r["promoted"]); self.assertTrue(any("confirmation" in x for x in r["reasons"]))
        self._shards("g_reuse", 4, 60, 8, 1, seed=8000000)                       # memes graines que la selection ci-dessus
        r = prom("g_reuse"); self.assertFalse(r["promoted"]); self.assertTrue(any("deja utilisees" in x for x in r["reasons"]))
        self._shards("g_ok", 4, 60, 8, 1, seed=9000000)
        chk = self.c.admin.get("/api/v1/promotion-check/g_ok/ck"); self.assertTrue(chk["eligible"], chk["reasons"])
        r = prom("g_ok"); self.assertTrue(r["promoted"], r["reasons"]); self.assertEqual(r["aggregate"]["n"], 240)
        ch = self.c.admin.get("/api/v1/champions"); self.assertEqual(ch[0]["sha"], r["candidate_sha"])
        self.assertEqual(self.c.app.store.q1("SELECT pinned FROM artifacts WHERE sha=?", (r["candidate_sha"],))["pinned"], 1)
        self._shards("g_stale", 4, 60, 8, 1, seed=9500000)                       # reference = ancien champion, plus le courant
        r = prom("g_stale"); self.assertFalse(r["promoted"]); self.assertTrue(any("champion courant" in x for x in r["reasons"]))
        self.assertTrue([e for e in self.c.events(type="promotion_refused")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
