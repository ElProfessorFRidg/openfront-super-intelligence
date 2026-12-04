"""Categorie 04 : profils d'execution (garde-fous, controle local), benchmark reproductible, autotune recommande, simulateur d'ETA, route /api/v1/x/compute."""
import json, os, pathlib, sys, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.worker import profiles as PR, bench as BN
from distributed.coordinator import ext_compute as XC, extensions as EXT
from distributed.tests.test_coordinator03 import mk, enroll

HW = {"cores": 16, "physical_cores": 8, "ram_gb": 32.0}
CALM = {"battery_discharging": False, "temp_c": 50.0, "ram_avail_gb": 24.0, "load_ratio": 0.1}
NOON = time.mktime((2026, 6, 1, 12, 0, 0, 0, 0, -1)); NIGHT = time.mktime((2026, 6, 1, 23, 30, 0, 0, 0, -1))


class Profiles(unittest.TestCase):
    def test_default_is_legacy_no_silent_change(self):
        r = PR.resolve({}, HW, CALM); self.assertEqual((r["profile"], r["cores"]), ("legacy", 16))
        self.assertEqual(PR.resolve({"max_cores": 4}, HW, CALM)["cores"], 4)

    def test_profiles_reuse_exe_and_order(self):
        c = {n: PR.resolve({"profile": n, "extreme_optin": True}, HW, CALM)["cores"] for n in ("eco", "balanced", "high", "extreme")}
        self.assertEqual(c, {"eco": 2, "balanced": 6, "high": 8, "extreme": 16})
        from distributed.exe.supervisor import PROFILES; self.assertIs(PR._EXE, PROFILES)

    def test_extreme_needs_optin(self):
        r = PR.resolve({"profile": "extreme"}, HW, CALM); self.assertEqual((r["profile"], r["cores"]), ("high", 8)); self.assertTrue(any("opt-in" in x for x in r["reasons"]))

    def test_guards_only_reduce(self):
        lim = {"profile": "high"}
        self.assertEqual(PR.resolve(lim, HW, {**CALM, "battery_discharging": True})["profile"], "eco")
        self.assertEqual(PR.resolve(lim, HW, {**CALM, "temp_c": 85})["profile"], "balanced")
        self.assertEqual(PR.resolve(lim, HW, {**CALM, "temp_c": 95})["profile"], "eco")
        self.assertEqual(PR.resolve(lim, HW, {**CALM, "load_ratio": 0.9})["profile"], "balanced")
        self.assertEqual(PR.resolve({"profile": "eco"}, HW, {**CALM, "load_ratio": 0.9})["profile"], "eco")
        r = PR.resolve(lim, HW, {**CALM, "ram_avail_gb": 4.0}); self.assertLessEqual(r["max_ram_gb"], 3.0); self.assertTrue(r["reduced"])
        none = {"battery_discharging": None, "temp_c": None, "ram_avail_gb": None, "load_ratio": None}
        self.assertEqual(PR.resolve(lim, HW, none)["profile"], "high")                    # capteurs absents : aucune reduction inventee

    def test_local_cap_prevails(self):
        r = PR.resolve({"profile": "extreme", "extreme_optin": True, "max_cores": 3, "max_ram_gb": 4, "use_gpu": False}, HW, CALM)
        self.assertEqual((r["cores"], r["max_ram_gb"], r["use_gpu"]), (3, 4.0, False))

    def test_night_window(self):
        lim = {"profile": "night", "night_hours": "22-7", "night_profile": "high", "day_profile": "eco"}
        self.assertEqual(PR.resolve(lim, HW, CALM, NIGHT)["profile"], "high"); self.assertEqual(PR.resolve(lim, HW, CALM, NOON)["profile"], "eco")
        self.assertTrue(PR.in_window("22-7", 3) and not PR.in_window("22-7", 12) and PR.in_window("9-17", 10) and not PR.in_window("", 1) and not PR.in_window("5-5", 5))

    def test_custom(self):
        r = PR.resolve({"profile": "custom", "max_cores": 5, "max_ram_gb": 10}, HW, CALM); self.assertEqual((r["cores"], r["max_ram_gb"]), (5, 10.0))
        self.assertFalse(PR.resolve({"profile": "custom", "max_cores": 5}, HW, {**CALM, "battery_discharging": True})["use_gpu"])

    def test_sensors_shape(self):
        s = PR.sensors(); self.assertIn("ram_avail_gb", s); self.assertTrue(all(k in s for k in ("battery_discharging", "temp_c", "load_ratio")))


class Bench(unittest.TestCase):
    def test_quick_cpu_mem_disk_shape(self):
        c = BN.bench_cpu(2, quick=True, repeats=2); self.assertEqual([o["procs"] for o in c["scaling"]], [1, 2]); self.assertEqual(c["scaling"][0]["efficiency"], 1.0)
        self.assertTrue(all(o["total_mips"]["n"] == 2 and o["total_mips"]["min"] <= o["total_mips"]["median"] <= o["total_mips"]["max"] for o in c["scaling"]))
        self.assertGreater(BN.bench_mem(True, 2)["copy_gib_s"]["median"], 0); self.assertGreater(BN.bench_disk(True, 2)["write_mib_s"]["median"], 0)
        self.assertIn("available", BN.bench_gpu(True, 1)); self.assertEqual(BN.BENCH_VERSION, 1)

    def test_script_whitelisted(self):
        self.assertIn("distributed/worker/bench.py", json.loads((ROOT / "distributed/allowed_scripts.json").read_text())["scripts"])


def fake_bench(t=None, cores=4):
    sc = [{"procs": n, "per_proc_mips": {"median": 10}, "total_mips": {"median": m, "min": m * .95, "max": m * 1.05, "n": 3}, "efficiency": e} for n, m, e in ((1, 10, 1.0), (2, 19, .95), (4, 20, .5))]
    return {"bench_version": 1, "t": t or time.time(), "host": {"cores": cores}, "cpu": {"scaling": sc}, "gpu": {"available": True, "device": "X", "gflops": {"median": 9000}, "cpu_gflops_same_op": 100},
            "engine": {"available": False}, "duration_s": 5}


class Autotune(unittest.TestCase):
    def test_recommend_with_evidence(self):
        r = XC.recommend({"cores": 4}, {}, [fake_bench()], {}, {}); ids = {x["id"]: x for x in r["recs"]}
        self.assertEqual(ids["threads"]["value"], 2); self.assertIn("19", ids["threads"]["evidence"]); self.assertTrue(ids["gpu"]["value"]); self.assertNotIn("envs", ids)
        self.assertTrue(any("batch" in m for m in r["missing"]))

    def test_no_bench_no_recommendation_and_stale(self):
        self.assertEqual(XC.recommend({"cores": 4}, {}, [], {}, {})["recs"], [])
        self.assertTrue(XC.recommend({"cores": 4}, {}, [fake_bench(t=time.time() - 40 * 86400)], {}, {})["bench_stale"])
        self.assertTrue(XC.recommend({"cores": 8}, {}, [fake_bench()], {}, {})["bench_stale"])

    def test_envs_never_recommended_without_curve(self):
        b = fake_bench(); b["engine"] = {"available": True, "ticks_per_s": 900}
        e = [x for x in XC.recommend({"cores": 4}, {}, [b], {}, {})["recs"] if x["id"] == "envs"][0]; self.assertIsNone(e["value"])


class Simulator(unittest.TestCase):
    def W(self, i, rate, n=3): return {"id": i, "name": i, "bands": {"k:u": (rate, rate * .8, rate * 1.2, n, "")}}

    def test_hand_computed(self):
        tasks = [{"id": "a", "key": "k:u", "cost": 12}, {"id": "b", "key": "k:u", "cost": 6}]; ws = [self.W("w1", 1), self.W("w2", 2)]
        s = {x["label"]: x for x in XC.simulate(tasks, ws)["scenarios"]}
        self.assertEqual(s["Toutes les machines mesurees"]["eta_s"], 6); self.assertEqual(s["w1 seule"]["eta_s"], 18); self.assertEqual(s["w2 seule"]["eta_s"], 9)
        lo, hi = s["w2 seule"]["range_s"]; self.assertLess(lo, 9); self.assertGreater(hi, 9); self.assertIn("estimee depuis", s["w2 seule"]["uncertainty"])

    def test_unmeasured_not_invented(self):
        s = XC.simulate([{"id": "a", "key": "z:u", "cost": 5}], [self.W("w1", 1)])["scenarios"][0]
        self.assertEqual((s["placed"], s["unplaceable_cost"]), (0, 5.0))
        self.assertIn("sous-estimee", XC.simulate([{"id": "a", "key": "k:u", "cost": 5}], [self.W("w1", 1, n=1)])["scenarios"][0]["uncertainty"])
        self.assertEqual(XC.simulate([], [])["scenarios"], [])

    def test_rate_band(self):
        self.assertIsNone(XC.rate_band({}, "k", {})); self.assertEqual(XC.rate_band({"k": 2.0}, "k", {"k": [1.0, 3.0]})[1:3], (1.0, 3.0)); self.assertEqual(XC.rate_band({"k": 2.0}, "k", {})[1:3], (2.0, 2.0))


class Route(unittest.TestCase):
    def test_route_and_store(self):
        app, _ = mk(); wid = enroll(app, "PC1", 4)
        self.assertIn("calcul", [p["key"] for p in EXT.pages()])
        code, snap = EXT.dispatch(app, "GET", "/api/v1/x/compute", {}, {}, "read"); self.assertEqual(code, 200)
        self.assertEqual(snap["machines"][0]["autotune"]["recs"], []); self.assertTrue(snap["multi_slots"]["implemented"]); self.assertTrue(snap["multi_slots"]["opt_in"])
        self.assertEqual(EXT.dispatch(app, "POST", "/api/v1/x/compute/bench", {}, {"worker": wid, "bench": fake_bench()}, "admin")[0], 200)
        code, snap = EXT.dispatch(app, "GET", "/api/v1/x/compute", {}, {}, "read"); self.assertEqual(snap["machines"][0]["bench"]["bench_version"], 1)
        with self.assertRaises(ValueError): EXT.dispatch(app, "POST", "/api/v1/x/compute/bench", {}, {"worker": wid, "bench": {"x": 1}}, "admin")
        with self.assertRaises(ValueError): EXT.dispatch(app, "POST", "/api/v1/x/compute/bench", {}, {"worker": "nope", "bench": fake_bench()}, "admin")


if __name__ == "__main__": unittest.main()
