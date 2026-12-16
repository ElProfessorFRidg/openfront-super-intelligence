"""Detection GPU robuste (nvidia-smi absent / GPU en veille / carte sans pilote) et bascule automatique du worker sur le GPU apparu apres l'installation."""
import pathlib, subprocess, sys, tempfile, threading, types, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.worker import hw as HW, gpu_watch as GW
from distributed.exe import runtime as R, setupx


def res(rc, out="", err=""): return types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)


class SmiQuery(unittest.TestCase):
    def test_no_smi(self):
        with mock.patch.object(HW, "smi_candidates", return_value=[]): self.assertEqual(HW.smi_query("name"), ([], "no_smi"))

    def test_sleeping_gpu_answers_on_retry(self):
        calls = []
        def run(cmd):
            calls.append(cmd); return res(6, "No devices were found") if len(calls) < 2 else res(0, "NVIDIA GeForce RTX 4060 Laptop GPU, 581.15, 8.9\n")
        with mock.patch.object(HW, "smi_candidates", return_value=["nvidia-smi"]):
            rows, st = HW.smi_query("name,driver_version,compute_cap", retries=2, sleep=lambda s: None, run=run)
        self.assertEqual(st, "ok"); self.assertEqual(rows[0][0], "NVIDIA GeForce RTX 4060 Laptop GPU"); self.assertEqual(len(calls), 2)

    def test_second_location_used(self):
        def run(cmd): return res(0, "RTX, 590.1, 12.0\n") if cmd[0] == "driverstore" else res(9, "", "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver")
        with mock.patch.object(HW, "smi_candidates", return_value=["system32", "driverstore"]):
            self.assertEqual(HW.smi_query("name,driver_version,compute_cap", run=run)[1], "ok")

    def test_transient_then_gives_up(self):
        with mock.patch.object(HW, "smi_candidates", return_value=["x"]):
            self.assertEqual(HW.smi_query("name", retries=1, sleep=lambda s: None, run=lambda c: res(15, "GPU is lost"))[1], "transient")


class GpuState(unittest.TestCase):
    def test_ok(self):
        s = HW.gpu_state(smi=lambda: ([["RTX 5060", "590.1", "12.0", "8151"]], "ok")); self.assertEqual(s["state"], "ok"); self.assertEqual(s["gpus"][0]["vram_gb"], 8.0)

    def test_absent(self): self.assertEqual(HW.gpu_state(smi=lambda: ([], "no_smi"), pci=lambda: [])["state"], "absent")

    def test_card_without_driver(self):
        s = HW.gpu_state(smi=lambda: ([], "no_smi"), pci=lambda: [{"name": "NVIDIA GeForce RTX 3060", "status": "pilote absent", "ok": False}])
        self.assertEqual(s["state"], "no_driver"); self.assertIn("pilote", s["message"])

    def test_card_sleeping(self):
        s = HW.gpu_state(smi=lambda: ([], "transient"), pci=lambda: [{"name": "NVIDIA GeForce RTX 4060", "status": "ok", "ok": True}]); self.assertEqual(s["state"], "sleeping")

    def test_disabled(self):
        s = HW.gpu_state(smi=lambda: ([], "transient"), pci=lambda: [{"name": "NVIDIA", "status": "desactive", "ok": False}]); self.assertEqual(s["state"], "disabled")

    def test_pci_unknown_and_smi_silent(self): self.assertEqual(HW.gpu_state(smi=lambda: ([], "transient"), pci=lambda: None)["state"], "sleeping")


class FakeWorker:
    def __init__(self, base, runtime, cuda=False):
        self.base = pathlib.Path(base); self.runtime = runtime; self.hw = {"cuda": cuda}; self.cfg = {"limits": {}}; self.pkg = self.base
        self.stop_evt = threading.Event(); self.restarting = False; self.active = {}; self.rt = types.SimpleNamespace(running=False); self._busy = False
    def limits(self): return {}
    def busy(self): return self._busy


class Watch(unittest.TestCase):
    def setUp(self): self.tmp = pathlib.Path(tempfile.mkdtemp()); self.t = [1000.0]; self.launched = []; self.logs = []

    def make(self, runtime, cuda=False, state="ok", variant="cu132"):
        w = FakeWorker(self.tmp, runtime, cuda)
        g = GW.GpuWatch(w, logf=self.logs.append, now=lambda: self.t[0], launcher=lambda h, v: (self.launched.append(v), {"ok": True})[1],
                        chooser=lambda: {"variant": variant, "reason": "test"},
                        state_fn=lambda: {"state": state, "message": "RTX", "gpus": [{"driver": "590.1"}]})
        return w, g

    def run_check(self, g):
        with mock.patch.object(setupx, "gpu_upgrade_running", return_value=None), mock.patch.object(GW.GpuWatch, "enabled", return_value=True): return g.tick(force=True)

    def test_cpu_runtime_gpu_appears_installs_cuda_in_background(self):
        w, g = self.make(str(self.tmp / "runtime" / "cpu"))
        self.assertEqual(self.run_check(g)["action"], "upgrade"); self.assertEqual(self.launched, ["cu132"])
        self.t[0] += 60; self.assertEqual(self.run_check(g)["action"], "none"); self.assertEqual(len(self.launched), 1)     # pas de relance immediate
        self.t[0] += GW.RETRY_S + 1; self.run_check(g); self.t[0] += GW.RETRY_S + 1; self.run_check(g)
        self.t[0] += GW.RETRY_S + 1; self.assertIn("essais", self.run_check(g)["why"]); self.assertEqual(len(self.launched), GW.MAX_TRIES)

    def test_no_gpu_nothing(self):
        w, g = self.make(str(self.tmp / "runtime" / "cpu"), state="sleeping"); self.assertEqual(self.run_check(g)["action"], "none"); self.assertEqual(self.launched, [])

    def test_driver_too_old_stays_cpu(self):
        w, g = self.make(str(self.tmp / "runtime" / "cpu"), variant="cpu"); self.assertEqual(self.run_check(g)["action"], "none"); self.assertEqual(self.launched, [])

    def test_cuda_runtime_gpu_was_off_restarts_between_tasks(self):
        w, g = self.make(str(self.tmp / "runtime" / "cu132")); w._busy = True
        self.assertEqual(self.run_check(g)["action"], "wait"); self.assertFalse(w.restarting)
        w._busy = False; self.assertEqual(self.run_check(g)["action"], "restart"); self.assertTrue(w.restarting and w.stop_evt.is_set())

    def test_already_on_gpu(self):
        w, g = self.make(str(self.tmp / "runtime" / "cu132"), cuda=True); self.assertEqual(self.run_check(g)["action"], "none")

    def test_use_gpu_false_disables(self):
        w, g = self.make(str(self.tmp / "runtime" / "cpu")); w.cfg["limits"]["use_gpu"] = False; self.assertFalse(g.enabled())

    def test_first_check_delayed(self):
        w, g = self.make(str(self.tmp / "runtime" / "cpu")); self.assertFalse(g.due()); self.t[0] += GW.FIRST_S; self.assertTrue(g.due())


class PythonMin(unittest.TestCase):
    def test_min_python_matches_lock(self): self.assertGreaterEqual(setupx.MIN_PY, (3, 12))          # networkx 3.7 du verrou : Requires-Python >= 3.12

    def test_old_venv_redone(self):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "pyvenv.cfg").write_text("home = C:\\Python311\nversion = 3.11.9\n"); self.assertFalse(R.venv_python_ok(d))
        (d / "pyvenv.cfg").write_text("version_info = 3.13.13\n"); self.assertTrue(R.venv_python_ok(d))
        self.assertTrue(R.venv_python_ok(d / "absent"))


if __name__ == "__main__":
    unittest.main()
