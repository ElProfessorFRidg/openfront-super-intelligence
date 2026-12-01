"""CTRL-06/07/09 : diagnostics distants types (liste fermee), reparation bornee du cache, chaine de recuperation liee aux incidents. Diagnostics du worker executes
en reel sur la machine de test ; coordinateur en processus sur une vraie base SQLite, plus un aller-retour HTTP reel (claim -> diagnose -> resultat)."""
import json, os, pathlib, shutil, sys, tempfile, threading, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.worker import diagnostics as D
from distributed.coordinator import ext_diag as X, pilot
from distributed.coordinator.server import make_server
from distributed.common.protocol import Client, HTTPError
from distributed.tests.test_coordinator03 import mk, enroll, syn, claim_one, finish, ADMIN


def mkctx(tmp, client=None, busy=False):
    base = pathlib.Path(tmp) / "worker-data"; (base / "cache").mkdir(parents=True, exist_ok=True); (base / "versions").mkdir(exist_ok=True)
    return D.Ctx(base, "", sys.executable, "", client, busy=lambda: busy)


def corrupt_version(ctx, vid="v_bad1"):
    v = ctx.base / "versions" / vid; v.mkdir(parents=True); (v / "version.json").write_text("{pas du json"); (v / ".ready").write_text("x")
    (ctx.base / "cache" / f"bundle_{vid}.tar.gz").write_bytes(b"corrompu"); return vid


class WorkerDiagnostics(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.mkdtemp(prefix="ofsi_dg_"); self.ctx = mkctx(self.tmp)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def test_allowlist_is_closed(self):
        out = D.run_request({"correlation_id": "dg_x", "ids": ["disk", "rm -rf /", "shell"]}, self.ctx)
        self.assertEqual([r["status"] for r in out["results"]][1:], ["refused", "refused"]); self.assertEqual(set(D.FUNCS), set(D.IDS))
        self.assertEqual(out["repair"] if "repair" in out else None, None)
        self.assertEqual(D.run_request({"correlation_id": "dg_y", "ids": [], "repair": "format_disk"}, self.ctx)["repair"]["done"], False)

    def test_real_local_diagnostics_are_structured(self):
        out = D.run_request({"correlation_id": "dg_real", "ids": ["disk", "python", "resources", "cache", "engine"]}, self.ctx); by = {r["diag"]: r for r in out["results"]}
        self.assertEqual(by["disk"]["status"], "ok"); self.assertTrue(by["disk"]["detail"]["write_ok"]); self.assertGreater(by["disk"]["detail"]["free_gb"], 0)
        self.assertTrue(by["python"]["detail"]["python"]["ok"]); self.assertEqual(by["engine"]["status"], "fail")        # pas de runtime dans ce dossier de test
        self.assertIn("ram_avail_gb", by["resources"]["detail"]); self.assertEqual(by["cache"]["status"], "ok")
        for r in out["results"]: self.assertEqual(r["correlation_id"], "dg_real"); self.assertIn("timeout_s", r); self.assertIsInstance(r["elapsed_s"], float)
        self.assertEqual([f for f in os.listdir(self.ctx.base) if f.startswith(".diag_")], [])                           # sonde d'ecriture nettoyee

    def test_timeout_is_enforced_and_structured(self):
        old = (D.FUNCS["disk"], D.TIMEOUTS["disk"]); D.FUNCS["disk"] = lambda c: time.sleep(5); D.TIMEOUTS["disk"] = 0.3
        try: t0 = time.time(); r = D.run_one("disk", self.ctx, "dg_t"); dt = time.time() - t0
        finally: D.FUNCS["disk"], D.TIMEOUTS["disk"] = old
        self.assertEqual(r["status"], "timeout"); self.assertLess(dt, 2)
        D.FUNCS["disk"] = lambda c: 1 / 0
        try: self.assertEqual(D.run_one("disk", self.ctx, "dg_t")["status"], "error")
        finally: D.FUNCS["disk"] = old[0]

    def test_redaction_of_personal_paths_and_secrets(self):
        t = D.redact(f"echec {self.ctx.base}/x et /home/alice/secret/doc.txt et C:\\Users\\Bob\\Docs token=abc12345 Bearer abcdefghijklmnop", self.ctx)
        for leak in ("alice", "Bob", str(self.ctx.base), "abc12345", "abcdefghijklmnop"): self.assertNotIn(leak, t)
        self.assertIn("<work_dir>", t)

    def test_cache_corruption_detected_and_single_bounded_repair(self):
        vid = corrupt_version(self.ctx); good = self.ctx.base / "versions" / "v_ok"; good.mkdir()
        (good / "version.json").write_text(json.dumps({"version": "v_ok"})); (good / ".ready").write_text("x")
        r = D.run_one("cache", self.ctx, "dg_c"); self.assertEqual(r["status"], "fail"); self.assertEqual(list(r["detail"]["corrupt"]), [vid])
        # refus : tache en cours, identifiant invalide, version saine, action inconnue
        self.assertFalse(D.run_request({"correlation_id": "c", "ids": [], "repair": "purge_cache_version", "repair_args": {"version": vid}}, mkctx(self.tmp, busy=True))["repair"]["done"])
        for bad in ("../../etc", "v_ok", None, "a b"): self.assertFalse(D.repair_purge_cache_version(self.ctx, bad)["done"])
        self.assertTrue((self.ctx.base / "versions" / vid).exists() and (self.ctx.base / "versions" / "v_ok").exists())
        out = D.run_request({"correlation_id": "c", "ids": ["cache"], "repair": "purge_cache_version", "repair_args": {"version": vid}}, self.ctx)
        self.assertTrue(out["repair"]["done"]); self.assertFalse((self.ctx.base / "versions" / vid).exists()); self.assertFalse((self.ctx.base / "cache" / f"bundle_{vid}.tar.gz").exists())
        self.assertTrue((self.ctx.base / "versions" / "v_ok").exists()); self.assertEqual(out["after"]["status"], "ok")        # re-test immediat

    def test_network_reachable_and_classified_failure(self):
        app, tmp = mk(); srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            ok = D.run_one("network", mkctx(self.tmp, Client(f"http://127.0.0.1:{srv.server_address[1]}", proxy="none")), "dg_n"); self.assertEqual(ok["status"], "ok"); self.assertEqual(ok["detail"]["http"], 200)
        finally: srv.shutdown(); srv.server_close(); app.store.db.close(); shutil.rmtree(tmp, ignore_errors=True)
        ko = D.run_one("network", mkctx(self.tmp, Client(f"http://127.0.0.1:{srv.server_address[1]}", proxy="none")), "dg_n")      # port ferme
        self.assertEqual(ko["status"], "fail"); self.assertEqual(ko["detail"]["cause"], "refused")


class Coordinator(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app); self.s = self.app.store
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def fail_task(self, tid="t1", err="ModuleNotFoundError: No module named torch"):
        self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn(tid), syn(tid + "b")]}); t = claim_one(self.app, self.w, tid)
        finish(self.app, self.w, t, outcome="failed", error=err, exit_code=1); return pilot.incident_list(self.s)["incidents"][0]

    def deliver_and_answer(self, cid, results, repair=None):
        resp = {}; X.worker_response(self.app, self.w, resp); self.assertEqual([d["correlation_id"] for d in resp["diagnose"]], [cid])
        body = {"correlation_id": cid, "results": results, **({"repair": repair} if repair else {})}; return X.route_result(self.app, {"body": body, "worker": self.w})

    def test_request_validation_and_isolation(self):
        for kw in ({"ids": ["shell"]}, {"ids": []}, {"ids": ["disk"], "repair": "rm"}, {"ids": ["cache"], "repair": "purge_cache_version", "repair_args": {"version": "../x"}}):
            with self.assertRaises(ValueError): X.request(self.app, self.w, **kw)
        with self.assertRaises(ValueError): X.request(self.app, "w_inconnu", ["disk"])
        d = X.request(self.app, self.w, ["disk", "disk", "network"]); self.assertEqual(d["ids"], ["disk", "network"])
        other = enroll(self.app, "W2"); r = {}; X.worker_response(self.app, other, r); self.assertNotIn("diagnose", r)        # livree a la seule machine visee
        self.assertEqual(X.route_result(self.app, {"body": {"correlation_id": d["cid"], "results": []}, "worker": other})[0], 404)

    def test_delivery_redelivery_idempotent_result_and_server_side_redaction(self):
        d = X.request(self.app, self.w, ["disk"]); r1 = {}; X.worker_response(self.app, self.w, r1); self.assertEqual(r1["diagnose"][0]["ids"], ["disk"])
        r2 = {}; X.worker_response(self.app, self.w, r2); self.assertNotIn("diagnose", r2)                    # pas de rafale : redelivrance apres delai
        res = {"diag": "disk", "status": "fail", "detail": {"note": "dossier /home/alice/ofsi plein", "free_gb": 0.1}, "recommendation": "liberer token=abcdef123456", "elapsed_s": 0.1}
        self.assertEqual(X.route_result(self.app, {"body": {"correlation_id": d["cid"], "results": [res, {"diag": "shell", "status": "ok"}, {"diag": "disk", "status": "pasvalide"}]}, "worker": self.w})[0], 200)
        doc = X._get(self.s, d["cid"]); self.assertEqual(doc["status"], "done"); self.assertEqual(len(doc["result"]["results"]), 1)
        self.assertNotIn("alice", json.dumps(doc)); self.assertNotIn("abcdef123456", json.dumps(doc))
        self.assertTrue(X.route_result(self.app, {"body": {"correlation_id": d["cid"], "results": []}, "worker": self.w})[1]["duplicate"])      # renvoi : pas de double
        r3 = {}; X.worker_response(self.app, self.w, r3); self.assertNotIn("diagnose", r3)

    def test_expiry_for_silent_machine(self):
        d = X.request(self.app, self.w, ["disk"]); doc = X._get(self.s, d["cid"]); doc["created"] -= 2000; X._put(self.s, doc); X.tick(self.app)
        self.assertEqual(X._get(self.s, d["cid"])["status"], "expired"); self.assertEqual(self.s.kv_get("diag.open"), {})

    def test_chain_env_incident_to_bounded_repair_never_repaired_without_success(self):
        inc = self.fail_task(); self.assertEqual(inc["class"], "env")
        v = X.chain_start(self.app, inc["seq"]); self.assertEqual(v["planned"], ["python", "engine", "cache"]); self.assertEqual(v["state"], "diagnostic_en_attente")
        self.assertEqual(X.chain_start(self.app, inc["seq"])["requests"][0]["cid"], v["requests"][0]["cid"])        # idempotent
        with self.assertRaises(ValueError): X.chain_repair(self.app, inc["seq"])                                  # pas de verdict -> pas de reparation
        cid = v["requests"][0]["cid"]
        self.deliver_and_answer(cid, [{"diag": "python", "status": "ok", "detail": {}}, {"diag": "engine", "status": "ok", "detail": {}},
                                      {"diag": "cache", "status": "fail", "detail": {"corrupt": {"v_bad1": "version.json illisible"}}, "recommendation": "x"}])
        v = X.chain_view(self.app, inc["seq"]); self.assertEqual(v["state"], "diagnostique"); self.assertEqual(v["verdict"]["action"], {"type": "purge_cache_version", "version": "v_bad1"}); self.assertFalse(v["verdict"]["escalate"])
        with self.s.tx() as db: db.execute("UPDATE workers SET online=0 WHERE id=?", (self.w,))
        with self.assertRaises(ValueError): X.chain_repair(self.app, inc["seq"])                                  # hors ligne : intervention impossible
        with self.s.tx() as db: db.execute("UPDATE workers SET online=1 WHERE id=?", (self.w,))
        v = X.chain_repair(self.app, inc["seq"]); self.assertEqual(v["state"], "reparation_demandee"); rc = [r for r in v["requests"] if r["repair"]][0]["cid"]
        with self.assertRaises(ValueError): X.chain_repair(self.app, inc["seq"])                                  # une seule reparation par chaine
        self.deliver_and_answer(rc, [{"diag": "cache", "status": "ok", "detail": {}}], repair={"action": "purge_cache_version", "done": True})
        v = X.chain_view(self.app, inc["seq"]); self.assertEqual(v["state"], "reparation_faite_a_verifier"); self.assertNotEqual(v["incident_state"], "repare verifie")      # JAMAIS « repare » sans tache reussie
        self.app.planner.submit({"experiment": {"id": "e2"}, "tasks": [syn("t9")]}); time.sleep(0.02)
        while True:
            r = self.app.planner.claim(self.w)
            if not r["task"]: break
            finish(self.app, self.w, r["task"], result={"summary": "ok"})
        self.assertEqual(X.chain_view(self.app, inc["seq"])["state"], "repare verifie")

    def test_chain_escalation_scientific_and_all_healthy(self):
        inc = self.fail_task("t2", "ENOSPC: No space left on device"); v = X.chain_start(self.app, inc["seq"]); self.assertEqual(v["planned"], ["disk"])
        self.deliver_and_answer(v["requests"][0]["cid"], [{"diag": "disk", "status": "fail", "detail": {"free_gb": 0.2}, "recommendation": "liberer de l'espace"}])
        v = X.chain_view(self.app, inc["seq"]); self.assertTrue(v["verdict"]["escalate"]); self.assertIn("liberer", v["verdict"]["instruction"]); self.assertIsNone(v["verdict"]["action"])
        self.assertEqual(X.verdict("diverge", [])["verdict"], "non_diagnostiquable"); self.assertEqual(X.CHAINS["diverge"], [])
        self.assertEqual(X.verdict("crash", [{"diag": "disk", "status": "ok"}, {"diag": "resources", "status": "ok"}])["verdict"], "aucune_panne_locale")
        self.assertEqual(X.verdict("oom", [{"diag": "resources", "status": "warn", "recommendation": "m"}])["verdict"], "limite_locale")

    def test_repair_cooldown(self):
        X.request(self.app, self.w, ["cache"], "purge_cache_version", {"version": "v1"})
        with self.assertRaises(ValueError): X.request(self.app, self.w, ["cache"], "purge_cache_version", {"version": "v2"})


class HttpRoundTrip(unittest.TestCase):
    def test_admin_request_worker_claim_diagnose_result(self):
        app, tmp = mk(); srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start(); url = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            tok = app.store.create_enroll("t", uses=0); wid, wt = app.store.enroll(tok, "W", {"cores": 2, "ram_gb": 8, "os": "linux"}); adm = Client(url, ADMIN); wk = Client(url, wt)
            with self.assertRaises(HTTPError) as e: wk.post("/api/v1/x/diag/request", {"worker": wid, "ids": ["disk"]})       # un worker ne peut PAS demander de diagnostic
            self.assertNotEqual(e.exception.code, 200)
            with self.assertRaises(HTTPError): adm.post("/api/v1/x/diag/request", {"worker": wid, "ids": ["bash"]})
            cid = adm.post("/api/v1/x/diag/request", {"worker": wid, "ids": ["disk", "resources"]})["request"]["cid"]
            r = wk.post("/api/v1/worker/claim", {}); self.assertEqual(r["diagnose"][0]["correlation_id"], cid)
            ctx = mkctx(tmp); out = D.run_request(r["diagnose"][0], ctx); self.assertEqual(wk.post("/api/v1/worker/diag/result", out), {"ok": True})
            doc = [d for d in adm.get("/api/v1/x/diag/list")["requests"] if d["cid"] == cid][0]; self.assertEqual(doc["status"], "done"); self.assertEqual({x["diag"] for x in doc["result"]["results"]}, {"disk", "resources"})
            with self.assertRaises(HTTPError) as e: wk.post("/api/v1/worker/diag/result", {"correlation_id": "dg_inconnu", "results": []})
            self.assertEqual(e.exception.code, 404)
        finally: srv.shutdown(); srv.server_close(); app.store.db.close(); shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
