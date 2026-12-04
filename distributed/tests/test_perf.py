"""Mode et performances d'un PC depuis le tableau de bord (ext_perf + Worker.apply_limits_want) : validation, livraison par claim/heartbeat a un agent
>= 2.4 seulement, application dans limits.json sans redemarrage, confirmation par les limites rapportees, lecture seule refusee, annulation."""
import json, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.coordinator import ext_perf as P
from distributed.common.protocol import HTTPError
from distributed.tests.test_runtime_remote import Base
from distributed.worker import worker as WK


class Perf(Base):
    def test_validate(self):
        self.assertEqual(P.validate({"profile": "high", "slots": "2", "use_gpu": 0}), {"profile": "high", "slots": 2, "use_gpu": False})
        for bad in ({"profile": "turbo"}, {"slots": 0}, {"night_hours": "25-3"}, {}, {"max_cores": 0}): 
            with self.assertRaises(ValueError): P.validate(bad)
        self.assertEqual(P.validate({"max_cores": None}), {"max_cores": None})

    def test_request_delivered_applied_confirmed(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "2.5", "limits": {"profile": "eco"}})
        with self.assertRaises(HTTPError): self.rd.post(f"/api/v1/x/perf/{self.wid}", {"profile": "high"})         # lecture seule
        r = self.adm.post(f"/api/v1/x/perf/{self.wid}", {"profile": "high", "slots": 2, "max_cores": None})
        self.assertEqual(r["want"]["profile"], "high"); self.assertTrue(r["supported"])
        resp = self.wk.post("/api/v1/worker/heartbeat", {}); self.assertEqual(resp.get("limits_want"), {"profile": "high", "slots": 2, "max_cores": None})
        # cote PC : application dans limits.json (sans redemarrage)
        pkg = pathlib.Path(self.tmp) / "pkg"; pkg.mkdir()
        w = WK.Worker({"coordinator": self.url, "work_dir": str(pkg / "wd"), "proxy": "none", "runtime_root": "", "name": "PC-A", "_dir": str(pkg)})
        (w.base / "limits.json").write_text(json.dumps({"profile": "eco", "max_cores": 3, "min_free_ram_gb": 1}))
        self.assertTrue(w.apply_limits_want(resp["limits_want"]))
        lim = json.loads((w.base / "limits.json").read_text())
        self.assertEqual(lim, {"profile": "high", "slots": 2, "min_free_ram_gb": 1}); self.assertFalse(w.apply_limits_want(resp["limits_want"]))   # idempotent
        self.assertEqual(w.limits()["profile"], "high")
        # le PC rapporte ses limites -> demande confirmee, plus livree
        self.wk.post("/api/v1/worker/heartbeat", {"limits": lim}); resp = self.wk.post("/api/v1/worker/heartbeat", {})
        self.assertNotIn("limits_want", resp); self.assertIsNone(self.adm.get(f"/api/v1/x/perf/{self.wid}")["want"]); self.assertTrue(self.events("perf_applied"))

    def test_old_agent_not_sent_and_cancel(self):
        self.wk2.post("/api/v1/worker/hello", {"hw": {}, "agent": "2.1"})
        v = self.adm.post(f"/api/v1/x/perf/{self.wid2}", {"profile": "eco"}); self.assertFalse(v["supported"])
        self.assertNotIn("limits_want", self.wk2.post("/api/v1/worker/heartbeat", {}))
        self.assertIsNone(self.adm.post(f"/api/v1/x/perf/{self.wid2}/cancel", {})["want"])


if __name__ == "__main__": unittest.main()
