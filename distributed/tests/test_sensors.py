"""Capteurs en direct (ext_sensors) : bornes, authentification, fraicheur, affichage dans /status, adresse publique, historique."""
import json, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.coordinator import ext_gph as G, ext_sensors as S
from distributed.common.protocol import HTTPError
from distributed.tests.test_runtime_remote import Base

OK = {"temp_c": 88.12, "cpu_pct": 91, "ghz": 34.2, "ram_avail_gb": 5.17, "commit_pct": 97.4, "disk_free_gb": 258.4}


class Sensors(Base):
    def test_clean(self):
        self.assertEqual(S.clean({**OK, "token": "x", "autre": 3})["temp_c"], 88.1); self.assertNotIn("token", S.clean({**OK, "token": "x"}))
        self.assertEqual(S.clean({"temp_c": 999, "cpu_pct": 10}), {"cpu_pct": 10.0})
        for bad in ({}, {"temp_c": "88"}, {"temp_c": True}, {"temp_c": float("nan")}, {"temp_c": 999}, None):
            with self.assertRaises(ValueError): S.clean(bad)

    def test_worker_only_and_visible_in_status(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.4", "limits": {}}); self.wk.post("/api/v1/worker/heartbeat", {"live": {"ram_avail_gb": 9.9, "load1": 3.0}})
        with self.assertRaises(HTTPError): self.rd.post("/api/v1/worker/sensors", OK)
        with self.assertRaises(HTTPError): self.wk.post("/api/v1/worker/sensors", {"temp_c": "chaud"})
        self.assertTrue(self.wk.post("/api/v1/worker/sensors", OK)["ok"])
        ws = {w["id"]: w for w in self.adm.get("/api/v1/status")["workers"]}; lv = ws[self.wid]["live"]
        self.assertEqual((lv["temp_c"], lv["ram_avail_gb"], lv["load1"]), (88.1, 5.2, 3.0)); self.assertNotIn("temp_c", ws[self.wid2].get("live") or {})      # jamais sur un autre PC

    def test_stale_disappears(self):
        class App: pass
        a = App(); S.receive(a, {"worker": "w", "body": OK}); t = S.latest(a, "w")["sensors_t"]
        self.assertTrue(S.latest(a, "w", t + S.FRESH_S - 1)); self.assertEqual(S.latest(a, "w", t + S.FRESH_S + 1), {}); self.assertEqual(S.latest(App(), "w"), {})
