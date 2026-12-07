"""Mise a jour automatique de l'agent pour une installation EXE (OFSI-Setup) : le code de la version signee est pose dans <dossier>/agent/, l'EXE le
charge par-dessus son code embarque s'il est plus recent ; retour arriere = agent/ vide -> code embarque."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.worker import agent_update as AU, worker as W


def fake_version(d, ver):
    """Copie de l'agent du depot avec une version d'agent superieure (version signee simulee)."""
    src = pathlib.Path(d) / "versions" / "v2"
    for sub in ("distributed/__init__.py", "distributed/common", "distributed/worker", "distributed/exe"):
        s = ROOT / sub; t = src / sub
        (shutil.copytree(s, t, ignore=shutil.ignore_patterns("__pycache__", "tests")) if s.is_dir() else (t.parent.mkdir(parents=True, exist_ok=True), shutil.copy2(s, t)))
    w = src / "distributed/worker/worker.py"; w.write_text(re.sub(r'^AGENT_VERSION = "[0-9.]+"', f'AGENT_VERSION = "{ver}"', w.read_text(encoding="utf-8"), count=1, flags=re.M), encoding="utf-8")
    return src


class AgentExeTests(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp()); self.home = self.d / "OFSI"; (self.home / "bin").mkdir(parents=True)
        (self.home / "bin" / "OFSI-Setup.exe").write_bytes(b"exe"); (self.home / "worker.json").write_text("{}"); self.base = self.home / "worker-data"; self.base.mkdir()

    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def test_update_installs_overlay_then_rollback_restores_embedded(self):
        self.assertEqual(AU.agent_root(self.home), self.home / "agent")
        src = fake_version(self.d, "99.1")
        with mock.patch.object(AU, "validate", return_value="99.1") as v:
            rep = AU.update_from(src, self.home, self.base, "OFSI-Setup.exe", log=lambda *a: None)
        self.assertTrue(rep["ok"], rep); self.assertEqual((rep["from"], rep["to"]), (W.AGENT_VERSION, "99.1")); self.assertTrue(v.call_args[0][2])   # validation par l'EXE
        self.assertTrue((self.home / "agent/distributed/worker/worker.py").is_file()); self.assertTrue((self.home / "agent/distributed/exe/core.py").is_file())
        self.assertFalse(any(p.name.endswith(".bat") for p in self.home.iterdir()))                 # aucun lanceur ecrit a cote de l'EXE
        self.assertEqual(AU.overlay_dir(self.home, W.AGENT_VERSION), self.home / "agent")
        self.assertIsNone(AU.overlay_dir(self.home, "99.2"))                                        # Setup plus recent relance : il reprend la main
        for _ in range(AU.MAX_START_ATTEMPTS): self.assertEqual(AU.on_start(AU.agent_root(self.home), self.base)[0], "")
        self.assertEqual(AU.on_start(AU.agent_root(self.home), self.base)[0], "rollback")
        self.assertIsNone(AU.overlay_dir(self.home, W.AGENT_VERSION))                               # retour au code embarque

    def test_same_or_older_offer_is_skipped(self):
        src = fake_version(self.d, "1.0")
        rep = AU.update_from(src, self.home, self.base, "OFSI-Setup.exe", log=lambda *a: None)
        self.assertTrue(rep["skipped"])

    def test_activate_overlay_serves_distributed_from_agent_dir(self):
        src = fake_version(self.d, "99.3"); ov = self.home / "agent"; shutil.copytree(src, ov)
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import distributed.worker.agent_update as AU, distributed.worker.worker as emb; e = emb.AGENT_VERSION; "
                "AU.activate_overlay(sys.argv[2]); import distributed.worker.worker as w, distributed.worker.runners, distributed.common.protocol; "
                "print(e, w.AGENT_VERSION, w.__file__.startswith(sys.argv[2]))")
        r = subprocess.run([sys.executable, "-c", code, str(ROOT), str(ov)], capture_output=True, text=True, cwd=str(self.d), timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:]); emb, new, inside = r.stdout.split()
        self.assertEqual((emb, new, inside), (W.AGENT_VERSION, "99.3", "True"))


if __name__ == "__main__": unittest.main()
