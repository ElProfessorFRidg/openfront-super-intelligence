"""Coordinator console contracts using a temporary SQLite database and worker protocol."""
from http.server import ThreadingHTTPServer
import tempfile
import threading
import time
import unittest

from distributed.common.protocol import Client, HTTPError
from distributed.coordinator.server import App, Handler


class Console(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = App(self.tmp.name, "admin-test", "read-test")
        self.addCleanup(self.app.store.db.close)
        handler = type("TestHandler", (Handler,), {"app": self.app})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.admin = Client(self.url, "admin-test")
        self.read = Client(self.url, "read-test")
        self.app.store.add_version({"version": "aaaaaaaa", "commit": "a"*40, "bundle_sha256": "b"*64,
                                    "compat": {}}, "approved")
        enroll = self.app.store.create_enroll("Tests seulement")
        self.a, tok_a = self.app.store.enroll(enroll, "PC CPU", {"cores": 4, "ram_gb": 12, "engine": True, "torch": True})
        self.b, tok_b = self.app.store.enroll(enroll, "PC CUDA", {"cores": 12, "ram_gb": 32, "engine": True, "torch": True,
                                                                  "cuda": True, "gpus": [{"name": "Fixture", "vram_gb": 12}]})
        self.cpu, self.cuda = Client(self.url, tok_a), Client(self.url, tok_b)

    def create(self, **values):
        return self.admin.post("/api/v1/console/tasks", {"preset": "synthetic", **values})["created"][0]

    def control(self, task, action, value=None):
        return self.admin.post(f"/api/v1/tasks/{task}/control", {"action": action, "value": value})

    def claim(self, client):
        return client.post("/api/v1/worker/claim", {})["task"]

    def test_read_only_catalog_and_cuda_refusals(self):
        self.assertFalse(self.read.get("/api/v1/console")["write"])
        body = {"preset": "ppo", "device": "cuda", "req": {"vram_gb": 8}, "params": {"updates": 10}}
        with self.assertRaises(HTTPError) as error:
            self.read.post("/api/v1/console/tasks", body)
        self.assertEqual(error.exception.code, 403)
        preview = self.admin.post("/api/v1/console/preview", body)
        self.assertEqual(preview["workers"][0]["id"], self.b)
        self.assertIn("CUDA", preview["workers"][1]["reason"])
        self.assertTrue(preview["task"]["params"]["real"])
        self.assertEqual(preview["task"]["params"]["device"], "cuda")
        with self.assertRaises(HTTPError) as error:
            self.admin.post("/api/v1/console/tasks", {**body, "placement":{"workers":[self.a]}})
        self.assertEqual(error.exception.code, 400)
        self.assertEqual(self.admin.get("/api/v1/tasks"), [])

    def test_reserved_task_waits_on_its_targets(self):
        assigned = self.create(placement={"workers":[self.b]}, goal="Tester une réservation")
        with self.app.store.tx() as db:
            db.execute("UPDATE workers SET paused=1 WHERE id=?", (self.b,))
        self.assertIsNone(self.claim(self.cpu))
        self.assertIsNone(self.claim(self.cuda))
        details = self.admin.get(f"/api/v1/tasks/{assigned}")
        self.assertEqual(details["status"], "ready")
        self.assertEqual(details["description"], "Tester une réservation")
        self.admin.post(f"/api/v1/workers/{self.b}/control", {"action":"resume"})
        self.assertEqual(self.claim(self.cuda)["id"], assigned)

    def test_best_free_worker_and_fallback_when_busy(self):
        with self.app.store.tx() as db:
            db.execute('UPDATE workers SET perf=? WHERE id=?', ('{"synthetic:seconds":10}', self.b))
        first = self.create(placement={"best": True})
        self.assertIsNone(self.claim(self.cpu))
        self.assertEqual(self.claim(self.cuda)["id"], first)
        second = self.create(placement={"best": True, "workers":[self.a,self.b]})
        self.assertEqual(self.claim(self.cpu)["id"], second)

    def test_move_preserves_checkpoint_and_fences_old_result(self):
        tid = self.create(placement={"workers":[self.a]})
        first = self.claim(self.cpu)
        self.control(tid, "placement", {"workers":[self.b], "best": True})
        self.assertIsNone(self.claim(self.cuda))
        base = {"task_id": tid, "lease_id": first["lease_id"]}
        reply = self.cpu.post("/api/v1/worker/heartbeat", base)
        self.assertEqual(reply["task_command"], "requeue")
        import hashlib, io
        data = b"checkpoint reel " * 64; snapshot = hashlib.sha256(data).hexdigest()      # un checkpoint doit etre CONFIRME (televerse) pour servir de point de reprise
        self.assertIn(self.app.store.put_artifact(snapshot, io.BytesIO(data), len(data), "checkpoint", "c.pt", self.a, tid)[0], (200, 201))
        self.cpu.post("/api/v1/worker/complete", {**base, "result_id":"old-suspend","outcome":"suspended","checkpoint_sha":snapshot})
        second = self.claim(self.cuda)
        self.assertEqual((second["id"],second["resume_sha"]), (tid,snapshot))
        late = self.cpu.post("/api/v1/worker/complete", {**base,"result_id":"late","outcome":"succeeded"})
        self.assertFalse(late["accepted"])
        self.assertEqual(self.admin.get(f"/api/v1/tasks/{tid}")["lease_worker"],self.b)

    def test_terminal_copy_and_expired_suspend(self):
        tid = self.create(placement={"workers":[self.a]})
        self.claim(self.cpu)
        self.control(tid,"suspend")
        with self.app.store.tx() as db:
            db.execute("UPDATE tasks SET lease_expires=? WHERE id=?", (time.time()-1, tid))
        self.app.planner.sweep()
        self.assertEqual(self.admin.get(f"/api/v1/tasks/{tid}")["status"],"suspended")
        self.control(tid,"cancel")
        copy = self.admin.post(f"/api/v1/tasks/{tid}/copy", {"placement":{"workers":[self.b]}})["created"][0]
        self.assertNotEqual(copy, tid)
        self.assertEqual(self.claim(self.cuda)["id"],copy)

    def test_manual_scenarios_enforce_evaluation_protocol(self):
        preview = self.admin.post("/api/v1/console/preview", {"preset":"paired",
            "params":{"maps":"heldout","difficulties":"Medium,Hard","per":12,"bots":"12, 24"}})
        self.assertIs(preview["task"]["req"]["gpu"], False)
        self.assertIs(preview["task"]["params"]["sample"], True)
        self.assertEqual(preview["task"]["params"]["bots"],"12,24")
        self.assertEqual(preview["task"]["est_cost"],192)
        with self.assertRaises(HTTPError):
            self.admin.post("/api/v1/console/tasks", {"preset":"paired", "params":{"agent_a":"teacher","agent_b":"teacher"}})


if __name__ == "__main__":
    unittest.main()
