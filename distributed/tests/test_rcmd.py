"""Console a distance : refusee tant que le PC ne l'a pas autorisee LOCALEMENT, jamais activable depuis le tableau de bord (ni par limits_want),
execution bornee, sortie et code de retour remontes, chaque commande tracee (evenement avec le texte), lecture seule refusee."""
import json, pathlib, sys, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.common.protocol import HTTPError
from distributed.tests.test_runtime_remote import Base
from distributed.worker import worker as WK


class RCmd(Base):
    def worker(self, allow):
        pkg = pathlib.Path(self.tmp) / f"pkg{int(allow)}"; pkg.mkdir()
        w = WK.Worker({"coordinator": self.url, "work_dir": str(pkg / "wd"), "proxy": "none", "runtime_root": "", "name": "PC-A", "_dir": str(pkg), "allow_remote_commands": allow})
        w.state.update(worker_id=self.wid, token=self.wt); w.client.token = self.wt; return w

    def wait_status(self, cid, t=20):
        end = time.time() + t
        while time.time() < end:
            c = next(x for x in self.adm.get(f"/api/v1/x/rcmd/{self.wid}")["history"] if x["id"] == cid)
            if c["status"] not in ("pending", "sent"): return c
            time.sleep(0.1)
        self.fail("delai")

    def test_disabled_by_default_then_allowed_runs_and_is_traced(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "2.7"})
        with self.assertRaises(HTTPError): self.rd.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo x"})      # lecture seule
        with self.assertRaises(HTTPError): self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "rm", "code": "x"})           # type inconnu
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo bonjour; exit 3", "timeout": 10})["history"][0]["id"]
        w = self.worker(False); r = self.wk.post("/api/v1/worker/heartbeat", {}); self.assertEqual(r["remote_cmd"]["id"], cid)
        w.on_command(r); c = self.wait_status(cid); self.assertEqual(c["status"], "refused"); self.assertIn("DESACTIVEES", c["output"])
        # limits_want (tableau de bord) ne peut pas l'activer
        w.apply_limits_want({"allow_remote_commands": True}); self.assertFalse(w.cfg["allow_remote_commands"])
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo bonjour; exit 3", "timeout": 10})["history"][0]["id"]
        w2 = self.worker(True); w2.on_command(self.wk.post("/api/v1/worker/heartbeat", {}))
        c = self.wait_status(cid); self.assertEqual((c["status"], c["exit_code"]), ("done", 3)); self.assertIn("bonjour", c["output"])
        self.assertTrue(any("echo bonjour" in json.loads(e["data"])["code"] for e in self.events("remote_command_sent")))
        self.assertTrue(self.events("remote_command_result"))

    def test_timeout(self):
        if sys.platform.startswith("win"): self.skipTest("sh")
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "2.7"})
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "sleep 5", "timeout": 1})["history"][0]["id"]
        w = self.worker(True); w.on_command(self.wk.post("/api/v1/worker/heartbeat", {}))
        self.assertEqual(self.wait_status(cid)["status"], "timeout")


if __name__ == "__main__": unittest.main()
