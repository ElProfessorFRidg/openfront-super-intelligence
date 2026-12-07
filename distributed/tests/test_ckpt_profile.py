"""Profil de tache contre checkpoint (OFSI_FRACS / OFSI_SPAWNFEAT / OFSI_OBS) : liste blanche TASK_ENV, non-heritage depuis la machine, lecture sure de `arch`
dans un checkpoint torch (zip + data.pkl, sans torch ni execution de code), refus avant lancement en classe « config » (jamais retentee), heritage par le formulaire.
Lancer : python -m unittest distributed.tests.test_ckpt_profile -v"""
import io, os, pickle, sys, tempfile, types, unittest, zipfile, pathlib
from distributed.common.protocol import check_task_env, PROFILE_KEYS, TASK_ENV
from distributed.worker import ckpt_profile as C
from distributed.coordinator import incidents

IT2B = {"d": 256, "layers": 6, "heads": 8, "ff": 1024, "n_players": 64, "agg": True, "n_fracs": 24, "spawnfeat": "share"}
GOOD = {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}


def fake_torch_ckpt(path, arch, marker=None):
    """Archive au format torch.save (dossier/data.pkl + stockages) : les tenseurs y sont des appels a une fonction d'un module `torch` factice,
    absent au moment de la lecture (preuve que rien n'est importe ni execute)."""
    mod = types.ModuleType("faketorch_utils")
    def _rebuild_tensor_v2(*a):
        if marker: open(marker, "w").write("execute !")
        return "tensor"
    _rebuild_tensor_v2.__module__ = "faketorch_utils"; _rebuild_tensor_v2.__qualname__ = "_rebuild_tensor_v2"; mod._rebuild_tensor_v2 = _rebuild_tensor_v2; sys.modules["faketorch_utils"] = mod
    class T:
        def __reduce__(self): return (_rebuild_tensor_v2, ("storage", 0, (3, 4), (4, 1), False, None))
    class P(pickle.Pickler):
        def persistent_id(self, obj): return ("storage", "FloatStorage", "0", "cpu", 12) if obj == "STORAGE" else None
    buf = io.BytesIO(); payload = {"model": {"w": T(), "s": "STORAGE"}, "update": 7, "env_steps": 1000, "cur_log": [1, 2], "meta": {"git": "abc"}}
    if arch is not None: payload["arch"] = arch
    P(buf, protocol=2).dump(payload); del sys.modules["faketorch_utils"]
    with zipfile.ZipFile(path, "w") as z: z.writestr("ckpt_latest/data.pkl", buf.getvalue()); z.writestr("ckpt_latest/data/0", b"\0" * 48); z.writestr("ckpt_latest/version", "3\n")


class Profile(unittest.TestCase):
    def setUp(self): self.d = pathlib.Path(tempfile.mkdtemp())

    def test_whitelist_and_profile_keys(self):
        self.assertEqual(check_task_env(GOOD), GOOD)
        for k in ("OFSI_FRACS", "OFSI_SPAWNFEAT"): self.assertIn(k, PROFILE_KEYS); self.assertIn(k, TASK_ENV)
        for bad in ({"OFSI_FRACS": "v2"}, {"OFSI_SPAWNFEAT": "share;rm"}, {"OFSI_FRACS": "fine "}):
            with self.assertRaises(ValueError): check_task_env(bad)

    def test_worker_never_inherits_machine_profile(self):
        src = (pathlib.Path(__file__).parents[1] / "worker" / "worker.py").read_text()
        self.assertIn("for k in PROFILE_KEYS: env.pop(k, None)", src)

    def test_read_arch_without_executing_anything(self):
        p, marker = self.d / "it2b.pt", self.d / "executed"; fake_torch_ckpt(p, IT2B, marker)
        self.assertEqual(C.read_arch(p), IT2B); self.assertFalse(marker.exists())
        fake_torch_ckpt(self.d / "old.pt", None); self.assertIsNone(C.read_arch(self.d / "old.pt"))          # ancien checkpoint sans arch : non verifiable
        (self.d / "junk.pt").write_bytes(b"pas un zip"); self.assertIsNone(C.read_arch(self.d / "junk.pt"))

    def test_mismatch_message_and_fix(self):
        p = self.d / "it2b.pt"; fake_torch_ckpt(p, IT2B)
        with self.assertRaises(C.ProfileMismatch) as cm: C.check(p, {"OFSI_OBS": "v3"})          # cas reel : OFSI_FRACS=v1 par defaut, spawnfeat legacy
        msg = str(cm.exception); self.assertIn("n_fracs checkpoint=24 tache=5", msg); self.assertIn('"OFSI_FRACS": "fine"', msg); self.assertIn('"OFSI_SPAWNFEAT": "share"', msg)
        with self.assertRaises(C.ProfileMismatch) as cm: C.check(p, {"OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"})   # v2 par defaut
        self.assertIn("OFSI_OBS", str(cm.exception))
        self.assertEqual(C.check(p, GOOD), IT2B)                                                   # profil correct : accepte
        self.assertIsNone(C.check(self.d / "absent.pt", {}))                                       # illisible : aucune verification (comme PolicyV2)

    def test_classified_config_never_retried(self):
        self.assertEqual(incidents.classify("ProfileMismatch: profil de la tache incompatible", -1, "config")[0], "config")
        real = "Traceback ...\nNVIDIA GeForce RTX 5060\nAssertionError: grille de fractions du checkpoint (24 niveaux) != processus (5 : OFSI_FRACS=v1) : lancer avec OFSI_FRACS=fine"
        self.assertEqual(incidents.classify(real, 1, "")[0], "config")                             # ancien worker : reconnu par le texte, avant la regle GPU
        self.assertFalse(incidents.POLICY["config"]["retry"]); self.assertTrue(incidents.POLICY["config"]["human"])

    def test_coordinator_fails_task_without_retry(self):
        from distributed.tests.test_coordinator03 import mk
        app, _ = mk(); s = app.store; wid = s.enroll(s.create_enroll("t"), "PC", {"cores": 8, "ram_gb": 16, "os": "linux", "engine": True, "torch": True})[0]
        app.planner.submit({"experiment": {"id": "e"}, "tasks": [{"id": "ppo", "kind": "ppo_train", "params": {"max_decisions": 100}, "env": GOOD, "max_attempts": 3}]})
        r = app.planner.claim(wid); t = r["task"]; self.assertTrue(t, r); self.assertEqual(t["env"], GOOD)
        out = app.planner.complete(wid, {"task_id": t["id"], "lease_id": t["lease_id"], "result_id": "r_x", "outcome": "failed", "error": "ProfileMismatch: profil de la tache incompatible", "exit_code": -1, "error_class": "config"})
        self.assertEqual(out["error_class"], "config"); self.assertFalse(out["retry"])
        self.assertEqual(s.q1("SELECT status, error_class FROM tasks WHERE id='ppo'"), {"status": "failed", "error_class": "config"})

    def test_console_form_inherits_fracs_spawnfeat(self):
        from distributed.coordinator.manual import task_from_form
        from distributed.tests.test_coordinator03 import mk
        app, _ = mk(); s = app.store
        app.planner.submit({"experiment": {"id": "e"}, "tasks": [{"id": "src", "kind": "ppo_train", "params": {}, "env": GOOD}]})
        with s.tx() as db: db.execute("UPDATE tasks SET status='succeeded', checkpoint_sha=? WHERE id='src'", ("c" * 64,))
        spec = task_from_form({"preset": "ppo_init", "name": "suite it2b", "obs": "v3", "params": {"init": {"from_task": "src"}}}, s)
        self.assertEqual(spec["tasks"][0]["env"], GOOD)
        with self.assertRaises(ValueError): task_from_form({"preset": "ppo_init", "name": "x", "obs": "v3", "fracs": "v1", "params": {"init": {"from_task": "src"}}}, s)


if __name__ == "__main__": unittest.main()
