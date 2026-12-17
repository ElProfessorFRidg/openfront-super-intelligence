"""Mode de calcul par tache (`device_mode` : cpu, gpu, cpu_puis_gpu, gpu_puis_cpu, les_deux).
- Unitaires (planificateur en processus, vraie base SQLite, materiel SIMULE) : validation (400), placement de chaque mode sur une machine avec GPU et sur
  une machine sans GPU, admission `les_deux` a pools separes, agent trop ancien ecarte.
- Worker : masquage du GPU par une valeur NON VIDE (CUDA_VISIBLE_DEVICES=-1) en mono et multi-emplacements, sur Linux ET en simulant Windows ; sonde de
  demarrage ; rapport materiel (coeurs physiques sous Windows : decodage du tampon de GetLogicalProcessorInformationEx).
- Bout en bout (coordinateur HTTP + worker = processus separe, taches SYNTHETIQUES) : en mode cpu, un GPU encore visible (Python de la tache simule) fait
  echouer la tache en classe `config` SANS lancer le script ; sinon le peripherique reel remonte dans les heartbeats, le resultat et les metadonnees du checkpoint.
- Compatibilite : sans device_mode, placement et environnement IDENTIQUES a la reference produite avec le code de base (tests/legacy_snapshot.py).
Ce qui n'est PAS teste ici : un vrai GPU NVIDIA et un vrai Windows (aucun dans cet environnement) ; PyTorch n'y est pas installe."""
import json, os, pathlib, shutil, stat, struct, sys, time, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.common import device_mode as DM
from distributed.coordinator.store import J, L
from distributed.tests.test_coordinator03 import mk, enroll, syn, finish

GPU_HW = {"cores": 8, "ram_gb": 32, "os": "linux", "engine": True, "torch": True, "cuda": True, "gpus": [{"name": "GPU0", "vram_gb": 8}]}
CPU_HW = {"cores": 8, "ram_gb": 32, "os": "linux", "engine": True, "torch": True, "cuda": False, "gpus": []}
MULTI = {"slots": 4, "profile": "extreme", "extreme_optin": True}


def setw(app, wid, hw, limits=None, agent="3.3"):
    with app.store.tx() as db:
        db.execute("UPDATE workers SET hw=?, limits=?, agent=?, online=1, last_seen=? WHERE id=?", (J(hw), J(limits or {}), agent, time.time(), wid))


def last_rejections(app):
    return json.dumps(L(app.store.q("SELECT data FROM events WHERE type='decision' ORDER BY seq DESC LIMIT 1")[0]["data"], {}).get("not_eligible", {}), ensure_ascii=False)


class Pure(unittest.TestCase):
    def test_check_and_contradictions(self):
        for m in DM.MODES: self.assertEqual(DM.check(m), m)
        self.assertIsNone(DM.check(None)); self.assertIsNone(DM.check(""))
        for bad in ("CPU", "gpu ", "auto", 1, "both"):
            with self.assertRaises(ValueError): DM.check(bad)
        with self.assertRaises(ValueError): DM.check_task({"device_mode": "cpu", "params": {"device": "cuda"}})
        with self.assertRaises(ValueError): DM.check_task({"device_mode": "gpu", "params": {"device": "cpu"}})
        with self.assertRaises(ValueError): DM.check_task({"device_mode": "cpu", "req": {"gpu": True}})
        with self.assertRaises(ValueError): DM.check_task({"device_mode": "cpu", "req": {"vram_gb": 4}})
        self.assertEqual(DM.check_task({"device_mode": "gpu", "req": {"gpu": True, "vram_gb": 4}, "params": {"device": "cuda"}}), "gpu")
        self.assertIsNone(DM.check_task({"req": {"gpu": True}}))            # historique : rien n'est valide de plus qu'avant

    def test_choose_table(self):
        # (has_cuda, gpu_free, cpu_free) -> peripherique
        exp = {"cpu":          {(1, 1, 1): "cpu", (1, 1, 0): None, (0, 0, 1): "cpu"},
               "gpu":          {(1, 1, 1): "gpu", (1, 0, 1): None, (0, 0, 1): None},
               "cpu_puis_gpu": {(1, 1, 1): "cpu", (1, 1, 0): "gpu", (1, 0, 0): None, (0, 0, 1): "cpu"},
               "gpu_puis_cpu": {(1, 1, 1): "gpu", (1, 0, 1): "cpu", (1, 0, 0): None, (0, 0, 1): "cpu"},
               "les_deux":     {(1, 1, 1): "gpu", (1, 0, 1): "cpu", (0, 0, 1): "cpu"}}
        for m, rows in exp.items():
            for (c, g, cp), want in rows.items(): self.assertEqual(DM.choose(m, bool(c), bool(g), bool(cp)), want, (m, c, g, cp))

    def test_legacy_label_display_only(self):
        self.assertEqual(DM.legacy_mode("eval", {}, {"device": "cpu"}), "cpu")
        self.assertEqual(DM.legacy_mode("ppo_train", {"gpu": "prefer"}, {}), "gpu_puis_cpu")
        self.assertEqual(DM.legacy_mode("synthetic", {"gpu": True}, {}), "gpu")


class Placement(unittest.TestCase):
    """Un test par mode : machine AVEC GPU (CUDA) et machine SANS GPU, mono-emplacement (defaut de la flotte)."""
    EXPECT = {"cpu": ("cpu", "cpu"), "gpu": ("gpu", None), "cpu_puis_gpu": ("cpu", "cpu"), "gpu_puis_cpu": ("gpu", "cpu"), "les_deux": ("gpu", "cpu")}

    def setUp(self):
        self.app, self.tmp = mk(); self.pl = self.app.planner
        self.g = enroll(self.app, "G"); self.c = enroll(self.app, "C")
        setw(self.app, self.g, GPU_HW); setw(self.app, self.c, CPU_HW)

    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def _place(self, mode, wid):
        self.pl.submit({"experiment": {"id": "e_" + mode}, "tasks": [syn("t_" + mode, device_mode=mode, req={"cores": 2})]})
        r = self.pl.claim(wid); return r

    def _check(self, mode):
        on_gpu, on_cpu = self.EXPECT[mode]
        r = self._place(mode, self.g); t = r["task"]
        self.assertIsNotNone(t, r); self.assertEqual((t["device_mode"], t["device"]), (mode, on_gpu))
        self.assertEqual(L(self.app.store.q1("SELECT resolved FROM tasks WHERE id=?", (t["id"],))["resolved"])["device"], on_gpu)
        self.assertEqual(self.app.tasks({"id": [t["id"]]})[0]["device_mode"], mode)                         # expose par l'API des taches
        finish(self.app, self.g, t)
        # meme mode, machine SANS GPU
        with self.app.store.tx() as db: db.execute("DELETE FROM tasks"); db.execute("DELETE FROM experiments")
        r = self._place(mode, self.c)
        if on_cpu is None:
            self.assertIsNone(r["task"], r); self.assertIn("GPU CUDA utilisable requis", r["reason"])
        else: self.assertEqual(r["task"]["device"], on_cpu, r)

    def test_mode_cpu(self): self._check("cpu")
    def test_mode_gpu(self): self._check("gpu")
    def test_mode_cpu_puis_gpu(self): self._check("cpu_puis_gpu")
    def test_mode_gpu_puis_cpu(self): self._check("gpu_puis_cpu")
    def test_mode_les_deux(self): self._check("les_deux")

    def test_gpu_disabled_locally_is_not_a_gpu_machine(self):
        setw(self.app, self.g, GPU_HW, {"use_gpu": False})
        r = self._place("gpu", self.g); self.assertIsNone(r["task"]); self.assertIn("GPU CUDA utilisable requis", r["reason"])

    def test_old_agent_never_gets_a_device_mode_task(self):
        for old in ("3.1", "3.2"):                                           # 3.2 = agent de plan/worker-manager-v2 (ea67dc9), sans device_mode
            setw(self.app, self.g, GPU_HW, agent=old)
            r = self.pl.claim(self.g) if self.app.store.q1("SELECT 1 FROM tasks WHERE id='t_cpu'") else self._place("cpu", self.g)
            self.assertIsNone(r["task"], old); self.assertIn("3.3 requis pour device_mode", r["reason"])

    def test_unknown_mode_is_rejected_and_nothing_created(self):
        with self.assertRaises(ValueError): self.pl.submit({"experiment": {"id": "e"}, "tasks": [syn("bad", device_mode="turbo")]})
        self.assertIsNone(self.app.store.q1("SELECT id FROM tasks WHERE id='bad'"))

    def test_same_task_with_and_without_mode_are_distinct(self):
        r1 = self.pl.submit({"experiment": {"id": "e"}, "tasks": [{**syn("x"), "id": None}]})
        r2 = self.pl.submit({"experiment": {"id": "e"}, "tasks": [{**syn("x"), "id": None, "device_mode": "cpu"}]})
        r3 = self.pl.submit({"experiment": {"id": "e"}, "tasks": [{**syn("x"), "id": None}]})
        self.assertEqual(len(r1["created"]), 1); self.assertEqual(len(r2["created"]), 1); self.assertEqual(r3["duplicates"], r1["created"])


class MultiSlotModes(unittest.TestCase):
    """Machine multi-emplacements simulee : 8 coeurs, 32 Go, 1 GPU de 8 Go, 4 emplacements."""

    def setUp(self):
        self.app, self.tmp = mk(); self.pl = self.app.planner; self.w = enroll(self.app); setw(self.app, self.w, GPU_HW, MULTI)

    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def sub(self, *tasks): self.pl.submit({"experiment": {"id": "e"}, "tasks": list(tasks)})

    def test_les_deux_gpu_and_two_cpu_together_third_gpu_refused(self):
        """Entrainement hybride sur la carte (2 coeurs) + 2 evaluations CPU (3 coeurs chacune) = 8 coeurs, 1 GPU : admis EN MEME TEMPS ;
        une 3e tache GPU attend que le GPU se libere (4e emplacement pourtant libre)."""
        self.sub(syn("L1", device_mode="les_deux", req={"cores": 2, "ram_gb": 6}, priority=9),
                 syn("C2", device_mode="cpu", req={"cores": 3, "ram_gb": 3}, priority=8),
                 syn("C3", device_mode="les_deux", req={"cores": 3, "ram_gb": 3}, priority=7),       # les_deux sans GPU libre -> CPU
                 syn("G4", device_mode="gpu", req={"cores": 1, "ram_gb": 4}, priority=1))
        t1, t2, t3 = (self.pl.claim(self.w)["task"] for _ in range(3))
        self.assertEqual((t1["id"], t1["device"], t1["gpu_index"]), ("L1", "gpu", 0))
        self.assertEqual(sorted((t["id"], t["device"], t["gpu_index"]) for t in (t2, t3)), [("C2", "cpu", None), ("C3", "cpu", None)])
        active = self.app.store.q("SELECT id FROM tasks WHERE lease_worker=? AND status IN ('leased','running')", (self.w,))
        self.assertEqual(sorted(a["id"] for a in active), ["C2", "C3", "L1"])             # 1 tache GPU + 2 taches CPU EN MEME TEMPS sur la meme machine
        r = self.pl.claim(self.w); self.assertIsNone(r["task"], r)                         # 4e emplacement libre, mais le GPU est occupe
        self.assertIn("GPU deja occupe", r["reason"])
        finish(self.app, self.w, t1)                                                      # GPU libere -> la tache GPU passe
        t4 = self.pl.claim(self.w)["task"]; self.assertEqual((t4["id"], t4["device"], t4["gpu_index"]), ("G4", "gpu", 0))

    def test_les_deux_on_gpu_also_counts_its_cores(self):
        """les_deux sur le GPU = carte ET coeurs : 4 (L) + 4 (C) = 8 coeurs -> une tache CPU de plus ne tient pas ; en gpu_puis_cpu, la tache placee
        sur le GPU ne consomme pas de coeurs -> 3 taches tiennent (GPU + 4 + 4)."""
        self.sub(syn("L", device_mode="les_deux", req={"cores": 4}, priority=9), syn("C", device_mode="cpu", req={"cores": 4}, priority=8), syn("X", device_mode="cpu", req={"cores": 1}))
        self.assertEqual([self.pl.claim(self.w)["task"]["device"] for _ in range(2)], ["gpu", "cpu"])
        r = self.pl.claim(self.w); self.assertIsNone(r["task"]); self.assertIn("9 coeurs demandes au total", r["reason"])
        app2, tmp2 = mk(); w2 = enroll(app2); setw(app2, w2, GPU_HW, MULTI)
        try:
            app2.planner.submit({"experiment": {"id": "e"}, "tasks": [syn(f"P{i}", device_mode="gpu_puis_cpu", req={"cores": 4}, priority=9 - i) for i in range(3)]})
            self.assertEqual([app2.planner.claim(w2)["task"]["device"] for _ in range(3)], ["gpu", "cpu", "cpu"])
        finally: app2.store.close(); shutil.rmtree(tmp2, ignore_errors=True)

    def test_cpu_puis_gpu_takes_gpu_only_when_cores_are_full(self):
        self.sub(syn("full", device_mode="cpu", req={"cores": 8}, priority=9), syn("cg", device_mode="cpu_puis_gpu", req={"cores": 2}, priority=1))
        a = self.pl.claim(self.w)["task"]; self.assertEqual((a["id"], a["device"]), ("full", "cpu"))
        b = self.pl.claim(self.w)["task"]; self.assertEqual((b["id"], b["device"], b["gpu_index"]), ("cg", "gpu", 0))

    def test_cpu_mode_never_on_gpu_even_if_cores_full(self):
        self.sub(syn("full", device_mode="cpu", req={"cores": 8}, priority=9), syn("c2", device_mode="cpu", req={"cores": 2}))
        self.pl.claim(self.w); r = self.pl.claim(self.w); self.assertIsNone(r["task"]); self.assertIn("device_mode=cpu", r["reason"])

    def test_gpu_mode_waits_for_vram(self):
        self.sub(syn("big", device_mode="gpu", req={"vram_gb": 6}, priority=9), syn("big2", device_mode="gpu", req={"vram_gb": 6}))
        self.assertEqual(self.pl.claim(self.w)["task"]["id"], "big")
        r = self.pl.claim(self.w); self.assertIsNone(r["task"]); self.assertIn("VRAM", r["reason"])

    def test_legacy_task_still_uses_legacy_admission(self):
        self.sub(syn("leg", req={"gpu": True}, priority=9), syn("gm", device_mode="gpu", priority=1))
        t = self.pl.claim(self.w)["task"]; self.assertEqual((t["id"], t["gpu_index"]), ("leg", 0)); self.assertNotIn("device_mode", t); self.assertNotIn("device", t)
        r = self.pl.claim(self.w); self.assertIsNone(r["task"]); self.assertIn("GPU deja occupe", r["reason"])   # le GPU tenu par une tache historique compte aussi


class ConsoleForm(unittest.TestCase):
    def test_form_accepts_device_mode(self):
        from distributed.coordinator.manual import task_from_form
        app, tmp = mk()
        try:
            t = task_from_form({"preset": "synthetic", "device_mode": "les_deux"}, app.store)["tasks"][0]
            self.assertEqual(t["device_mode"], "les_deux"); self.assertNotIn("gpu", t["req"])
            t = task_from_form({"preset": "synthetic"}, app.store)["tasks"][0]
            self.assertNotIn("device_mode", t); self.assertIs(t["req"]["gpu"], False)                          # formulaire historique inchange
            with self.assertRaises(ValueError): task_from_form({"preset": "synthetic", "device_mode": "x"}, app.store)
        finally: app.store.close(); shutil.rmtree(tmp, ignore_errors=True)


class Promotion(unittest.TestCase):
    def test_paired_fragments_must_be_cpu_when_device_mode_is_set(self):
        from distributed.coordinator.promotion import evaluate_promotion
        msg = "device_mode autre que cpu"
        for mode, used, refused in (("cpu", "cpu", False), ("cpu", "cuda:RTX", True), ("gpu_puis_cpu", "cpu", True), ("", "", False)):
            app, tmp = mk()
            try:
                with app.store.tx() as db:
                    db.execute("INSERT INTO experiments(id,title,created) VALUES('e','e',0)")
                    for i in range(2):
                        db.execute("INSERT INTO tasks(id,experiment_id,name,kind,params,status,result,fingerprint,created,resolved,lease_worker,device_mode,device_used) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (f"p{i}", "e", "x", "paired_eval", json.dumps({"compare_key": "k", "agent_a": {"sha": "a" * 64}, "agent_b": {"sha": "b" * 64}}), "succeeded",
                                    json.dumps({"n": 100, "a_wins": 40, "b_wins": 60, "b_only": 25, "a_only": 5}), f"fp{i}", 0, json.dumps({"version": "v_test1"}), "w", mode, used))
                ok, d = evaluate_promotion(app, "e", "k")
                self.assertEqual(any(msg in r for r in d["reasons"]), refused, (mode, used, d["reasons"]))
            finally: app.store.close(); shutil.rmtree(tmp, ignore_errors=True)


class SubmitHTTP(unittest.TestCase):
    def test_unknown_mode_is_http_400(self):
        from distributed.coordinator.server import make_server
        from distributed.common.protocol import Client, HTTPError
        import threading
        app, tmp = mk(); srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = Client(f"http://127.0.0.1:{srv.server_address[1]}", "t" * 32)
            with self.assertRaises(HTTPError) as e: c.post("/api/v1/experiments", {"experiment": {"id": "e"}, "tasks": [syn("x", device_mode="gpu_only")]})
            self.assertEqual(e.exception.code, 400); self.assertIn("device_mode inconnu", str(e.exception))
            with self.assertRaises(HTTPError) as e: c.post("/api/v1/experiments", {"experiment": {"id": "e"}, "tasks": [syn("y", device_mode="cpu", params={"device": "cuda"})]})
            self.assertEqual(e.exception.code, 400)
            ok = c.post("/api/v1/experiments", {"experiment": {"id": "e"}, "tasks": [syn("z", device_mode="les_deux")]}); self.assertEqual(ok["created"], ["z"])
            t = c.get("/api/v1/tasks/z"); self.assertEqual((t["device_mode"], t["device_mode_effective"], t["device_used"]), ("les_deux", "les_deux", ""))
            c.post("/api/v1/experiments", {"experiment": {"id": "e"}, "tasks": [syn("old", req={"gpu": "prefer"})]})
            t = c.get("/api/v1/tasks/old"); self.assertEqual((t["device_mode"], t["device_mode_effective"]), ("", "gpu_puis_cpu"))      # historique : mode equivalent affiche
        finally: srv.shutdown(); srv.server_close(); app.store.close(); shutil.rmtree(tmp, ignore_errors=True)


def worker_stub(hw=CPU_HW, use_gpu=True):
    from distributed.worker.worker import Worker
    w = Worker.__new__(Worker); w.hw = hw; w.node = ""; w.pkg = pathlib.Path("/agent"); w.slots = 4
    w.limits = lambda: {}
    w.effective = lambda: {"profile": "legacy", "cores": 8, "torch_threads": 8, "max_ram_gb": None, "use_gpu": use_gpu, "nice": 0, "reasons": [], "reduced": False}
    return w


def gpu_visible(env, platform):
    """Le GPU est-il visible pour un processus lance avec `env` ? Semantique CUDA : variable absente = tout visible ; liste d'indices sinon ; -1 / liste
    invalide = rien. Sous Windows une variable de valeur VIDE equivaut a une variable ABSENTE (le bug constate)."""
    v = env.get("CUDA_VISIBLE_DEVICES")
    if v is None or (v == "" and platform.startswith("win")): return True
    return bool(v) and v.split(",")[0].strip().isdigit()


class WorkerMasking(unittest.TestCase):
    def _env(self, task, platform, hw=CPU_HW):
        with mock.patch.object(sys, "platform", platform):
            return worker_stub(hw).task_env(task)

    def test_cpu_mode_mask_is_non_empty_linux_and_windows(self):
        for platform in ("linux", "win32"):
            for multi in (False, True):
                task = {"id": "t", "kind": "eval", "params": {}, "device_mode": "cpu", "device": "cpu", **({"slots": 4, "gpu_index": None} if multi else {})}
                env, used = self._env(task, platform, GPU_HW)
                self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "-1", (platform, multi)); self.assertFalse(used)
                self.assertFalse(gpu_visible(env, platform), (platform, multi))

    def test_gpu_falls_back_to_cpu_mode_is_masked_too(self):
        for mode in ("cpu_puis_gpu", "gpu_puis_cpu", "les_deux"):
            env, _ = self._env({"id": "t", "kind": "ppo_train", "params": {}, "device_mode": mode, "device": "cpu", "slots": 4, "gpu_index": None}, "win32", GPU_HW)
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "-1", mode)

    def test_gpu_placement_uses_assigned_index_and_ppo_device(self):
        t = {"id": "t", "kind": "ppo_train", "params": {"envs": 4}, "device_mode": "les_deux", "device": "gpu", "slots": 4, "gpu_index": 1}
        env, used = self._env(t, "linux", GPU_HW); self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "1"); self.assertTrue(used)
        self.assertEqual(t["params"]["device"], "cuda"); self.assertEqual(t["_placed"], "gpu")
        t = {"id": "t", "kind": "ppo_train", "params": {"envs": 4}, "device_mode": "cpu", "device": "cpu"}
        self._env(t, "linux", GPU_HW); self.assertEqual(t["params"]["device"], "cpu")

    def test_gpu_mode_with_gpu_disabled_locally_is_config_error(self):
        from distributed.worker import device_check as DC
        with self.assertRaises(DC.DeviceMismatch): worker_stub(GPU_HW, use_gpu=False).task_env({"id": "t", "kind": "eval", "params": {}, "device_mode": "gpu", "device": "gpu"})
        env, _ = worker_stub(GPU_HW, use_gpu=False).task_env({"id": "t", "kind": "eval", "params": {}, "device_mode": "gpu_puis_cpu", "device": "gpu"})
        self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "-1")

    def test_legacy_bug_documented(self):
        """Ce que la correction evite : l'ancien masquage (valeur vide) laisse le GPU visible sous Windows. Les taches SANS device_mode gardent cet
        environnement a l'identique (compatibilite exigee pendant l'evaluation D1) : test de non-regression ci-dessous."""
        # Correction (integration) : le defaut reel touchait surtout les taches SANS device_mode (toutes les evaluations existantes). Elles sont
        # desormais masquees par "-1" elles aussi ; sous Linux "" et "-1" sont equivalents (aucun changement), sous Windows le GPU devient invisible.
        for multi in (False, True):
            task = {"id": "t", "kind": "eval", "params": {}, **({"slots": 4, "gpu_index": None} if multi else {})}
            env, used = self._env(task, "win32", GPU_HW)
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "-1", multi); self.assertFalse(used)
            self.assertFalse(gpu_visible(env, "win32")); self.assertFalse(gpu_visible(env, "linux"))
        self.assertTrue(gpu_visible({"CUDA_VISIBLE_DEVICES": ""}, "win32"))          # l'ancien masquage : sans effet sous Windows

    def test_used_gpu_is_computed_from_what_the_task_saw(self):
        from distributed.worker import worker as W
        self.assertFalse(W.used_gpu_of(None, {"CUDA_VISIBLE_DEVICES": "-1"}, True))      # ancien calcul : True (« -1 » != "")
        self.assertTrue(W.gpu_visible({"CUDA_VISIBLE_DEVICES": ""}, True, windows=True)); self.assertFalse(W.gpu_visible({"CUDA_VISIBLE_DEVICES": ""}, True, windows=False))
        self.assertTrue(W.used_gpu_of(None, {}, True)); self.assertFalse(W.used_gpu_of(None, {}, False)); self.assertTrue(W.used_gpu_of(None, {"CUDA_VISIBLE_DEVICES": "0"}, True))
        self.assertTrue(W.used_gpu_of("cuda:RTX", {"CUDA_VISIBLE_DEVICES": "-1"}, True))   # la sonde prime : ce que la tache a reellement vu
        self.assertFalse(W.used_gpu_of("cpu", {}, True)); self.assertTrue(W.used_gpu_of("cuda (non verifie)", {"CUDA_VISIBLE_DEVICES": "0"}, True))


class DeviceCheck(unittest.TestCase):
    def test_verify(self):
        from distributed.worker import device_check as DC
        with self.assertRaises(DC.DeviceMismatch): DC.verify("cpu", "cpu", {"torch": True, "cuda": True, "name": "RTX"})
        with self.assertRaises(DC.DeviceMismatch): DC.verify("gpu_puis_cpu", "cpu", {"torch": True, "cuda": True, "name": "RTX"})
        with self.assertRaises(DC.DeviceMismatch): DC.verify("gpu", "gpu", {"torch": True, "cuda": False})
        DC.verify("cpu", "cpu", {"torch": False, "cuda": False}); DC.verify("cpu", "cpu", None); DC.verify("gpu_puis_cpu", "gpu", {"cuda": False})
        DC.verify(None, None, {"cuda": True})                                           # historique : jamais bloquant
        self.assertEqual(DC.label({"cuda": True, "name": "NVIDIA RTX 3060"}), "cuda:NVIDIA RTX 3060"); self.assertEqual(DC.label({"cuda": False}), "cpu")
        self.assertEqual(DC.label(None, "cpu"), "cpu (non verifie)"); self.assertEqual(DC.label(None), "")

    def test_probe_runs_with_task_env(self):
        from distributed.worker import device_check as DC
        seen = {}
        class R: stdout = 'bruit\n{"torch": false, "cuda": false}\n'
        def run(cmd): seen["cmd"] = cmd; return R()
        self.assertEqual(DC.probe("py", {"CUDA_VISIBLE_DEVICES": "-1"}, run=run), {"torch": False, "cuda": False})
        self.assertIn("torch.cuda.is_available()", seen["cmd"][2])
        class Bad: stdout = ""
        self.assertIsNone(DC.probe("py", {}, run=lambda cmd: Bad()))
        r = DC.probe(sys.executable, dict(os.environ, CUDA_VISIBLE_DEVICES="-1"))     # vrai sous-processus (PyTorch absent ici : torch False)
        self.assertIsInstance(r, dict); self.assertFalse(r["cuda"])


class Hardware(unittest.TestCase):
    def test_windows_physical_cores_buffer(self):
        from distributed.worker import hw as HW
        rec = lambda rel, size=48: struct.pack("<II", rel, size) + b"\0" * (size - 8)
        buf = rec(0) * 6 + rec(2, 80) + rec(0) * 2                                   # 8 coeurs + un enregistrement d'une autre relation
        self.assertEqual(HW.count_cores_ex(buf, len(buf)), 8)
        self.assertIsNone(HW.count_cores_ex(b"", 0)); self.assertIsNone(HW.count_cores_ex(struct.pack("<II", 0, 0), 8))   # tampon incoherent : pas de boucle

    def test_detect_reports_model_and_cores(self):
        from distributed.worker import hw as HW
        d = HW.detect(ROOT, probe=False)
        self.assertTrue(d["cpu_model"]); self.assertEqual(d["cpu"], d["cpu_model"]); self.assertEqual(d["logical_cores"], os.cpu_count())
        self.assertIsInstance(d["physical_cores"], int); self.assertLessEqual(d["physical_cores"], d["logical_cores"])

    def test_windows_paths_are_used_on_windows(self):
        from distributed.worker import hw as HW
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(HW, "_win_physical_cores", return_value=6):
            self.assertEqual(HW.physical_cores(), 6)
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(HW, "_win_physical_cores", return_value=None), mock.patch.object(HW, "_ps_first", return_value="12"):
            self.assertEqual(HW.physical_cores(), 12)


class LegacyCompat(unittest.TestCase):
    def test_examples_without_device_mode_unchanged(self):
        """Specs historiques de distributed/examples/ x 4 machines simulees : placement + environnement = reference du code de base, a l'identique."""
        from distributed.tests import legacy_snapshot as LS
        golden = json.loads((ROOT / "distributed" / "tests" / "fixtures" / "device_mode_legacy_golden.json").read_text())
        now = json.loads(json.dumps(LS.snapshot()))
        self.assertEqual(sorted(now), sorted(golden))
        for k in golden: self.assertEqual(now[k], golden[k], k)
        self.assertGreater(sum("task" in x for v in golden.values() for x in v), 40)          # la reference couvre bien des attributions


FAKE_PY = """#!/bin/sh
# Python de tache SIMULE : la sonde de peripherique « voit » un GPU (CUDA_VISIBLE_DEVICES sans effet) ; tout le reste passe au vrai Python.
case "$2" in *cuda.is_available*) echo '{"torch": true, "cuda": true, "name": "GPU simule", "count": 1}'; exit 0;; esac
exec "%s" "$@"
"""


@unittest.skipIf(os.name == "nt", "Python de tache simule par un script shell")
class DeviceModeInfra(unittest.TestCase):
    """Coordinateur HTTP reel + 2 workers (processus separes) : V = Python de tache simule qui voit un GPU, N = Python normal."""

    @classmethod
    def setUpClass(cls):
        from distributed.tests.harness import Cluster, make_code_repo
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.c.release(cls.repo)
        fake = cls.c.tmp / "fakepy.sh"; fake.write_text(FAKE_PY % sys.executable); fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        cls.c.add_worker("V", extra={"python": str(fake), "logs": True})
        cls.c.add_worker("N", extra={"python": sys.executable, "logs": True})
        cls.c.wait(lambda: sum(w["online"] for w in cls.c.admin.get("/api/v1/workers")) >= 2, 60, what="workers en ligne")
        cls.ids = {w["name"]: w["id"] for w in cls.c.admin.get("/api/v1/workers")}

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_cpu_mode_gpu_still_visible_fails_config_without_running(self):
        c = self.c
        c.submit({"experiment": {"id": "e_dm_v"}, "tasks": [{"id": "dm_vis", "name": "dm_vis", "kind": "synthetic", "device_mode": "cpu", "params": {"steps": 5, "step_s": 0.1},
                                                             "est_cost": 1, "unit": "seconds", "placement": {"workers": [self.ids["V"]]}}]})
        c.wait_status("dm_vis", statuses=("failed",), timeout=90)
        t = c.task("dm_vis"); self.assertEqual(t["error_class"], "config", t["reason"]); self.assertIn("DeviceMismatch", t["reason"])
        self.assertIn("GPU reste visible", t["reason"]); self.assertEqual(t["attempts"], 1)                       # pas de reprise a l'identique
        self.assertEqual(c.admin.get("/api/v1/tasks/dm_vis/metrics"), [], "le script de la tache a tourne")
        runs = list((c.workers["V"]["dir"] / "data" / "versions").glob("*/runs/dist_dm_vis*"))
        self.assertEqual(runs, [], "dossier de run cree : la tache a ete lancee")
        self.assertEqual(t["device_used"], "cuda:GPU simule")                                                     # ce que la tache AURAIT vu : rapporte pour le diagnostic

    def test_cpu_mode_runs_and_reports_device_everywhere(self):
        c = self.c
        c.submit({"experiment": {"id": "e_dm_n"}, "tasks": [{"id": "dm_ok", "name": "dm_ok", "kind": "synthetic", "device_mode": "cpu", "params": {"steps": 12, "step_s": 0.25, "ckpt_every": 2},
                                                             "est_cost": 3, "unit": "seconds", "placement": {"workers": [self.ids["N"]]}}]})
        seen = c.wait(lambda: (lambda t: t if t["status"] == "running" and t["device_used"] else None)(c.task("dm_ok")), 60, what=lambda: c.task("dm_ok"))
        self.assertEqual(seen["device_used"], "cpu")                                                                # remonte par le heartbeat, tache en cours
        c.wait_status("dm_ok", timeout=90); t = c.task("dm_ok")
        self.assertEqual((t["device_mode"], t["device_used"], t["result"]["device"], t["resolved"]["device"]), ("cpu", "cpu", "cpu", "cpu"))
        self.assertTrue(t["checkpoint_sha"])
        meta = L(c.app.store.q1("SELECT meta FROM artifacts WHERE sha=?", (t["checkpoint_sha"],))["meta"], {})
        self.assertEqual(meta.get("device"), "cpu", meta)                                                           # metadonnees du checkpoint
        wlog = (c.workers["N"]["dir"] / "worker.log").read_text(errors="replace")
        self.assertIn("peripherique vu par la tache = cpu (device_mode=cpu)", wlog)


# ===================================================================================================  portage de 32f5d53 (adapte a l'API de la PR #9)
FAKE_TORCH = "class _C:\n    @staticmethod\n    def is_available(): return True\n    @staticmethod\n    def is_initialized(): return False\ncuda = _C()\n__version__ = 'faux+cuda'\n"
WIN_GPU = {"cores": 16, "ram_gb": 32, "os": "Windows 11", "cuda": True, "torch": True, "engine": True, "gpus": [{"name": "RTX 3060 Laptop", "vram_gb": 6}]}


def fake_torch_dir():
    import tempfile
    d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_faketorch_")); (d / "torch").mkdir(); (d / "torch" / "__init__.py").write_text(FAKE_TORCH); return d


def ev(tid, **kw):
    return {"id": tid, "name": tid, "kind": "eval", "params": {"agent": "teacher", "per": 1, **kw.pop("params", {})}, "est_cost": 10, "unit": "games", **kw}


class OfsiDeviceVariable(unittest.TestCase):
    """Une seule variable (OFSI_DEVICE) entre le worker et les scripts : posee d'apres le placement, jamais heritee de la machine."""
    def _env(self, task, platform="win32", hw=GPU_HW, use_gpu=True, inherited=None):
        with mock.patch.object(sys, "platform", platform), mock.patch.dict(os.environ, inherited or {}):
            return worker_stub(hw, use_gpu).task_env(task)

    def test_same_name_on_both_sides(self):
        from ofsi.rl2 import devsel
        self.assertEqual(DM.ENV, devsel.ENV)

    def test_set_from_placement_never_inherited(self):
        bad = {"OFSI_DEVICE": "gpu", "CUDA_VISIBLE_DEVICES": ""}
        env, used = self._env({"id": "t", "kind": "eval", "params": {}}, inherited=bad)                       # historique : evaluation = CPU
        self.assertEqual((env["CUDA_VISIBLE_DEVICES"], env["OFSI_DEVICE"], used), ("-1", "cpu", False))
        env, used = self._env({"id": "t", "kind": "ppo_train", "params": {}}, inherited=bad)                  # historique auto : le script choisit
        self.assertNotIn("OFSI_DEVICE", env); self.assertTrue(used)
        env, _ = self._env({"id": "t", "kind": "ppo_train", "params": {}}, use_gpu=False, inherited=bad)      # GPU coupe par les limites
        self.assertEqual((env["CUDA_VISIBLE_DEVICES"], env["OFSI_DEVICE"]), ("-1", "cpu"))
        env, _ = self._env({"id": "t", "kind": "eval", "params": {}, "device_mode": "gpu", "device": "gpu"}, inherited=bad)
        self.assertEqual(env["OFSI_DEVICE"], "gpu")
        env, _ = self._env({"id": "t", "kind": "eval", "params": {}, "device_mode": "gpu_puis_cpu", "device": "gpu"}, inherited=bad)
        self.assertNotIn("OFSI_DEVICE", env)                                     # repli permis : pas d'exigence stricte pour le script
        for mode in DM.MODES:
            if mode == "gpu": continue
            env, _ = self._env({"id": "t", "kind": "eval", "params": {}, "device_mode": mode, "device": "cpu"}, inherited=bad)
            self.assertEqual((env["CUDA_VISIBLE_DEVICES"], env["OFSI_DEVICE"]), ("-1", "cpu"), mode)


class LegacyProbe(unittest.TestCase):
    """Sonde du worker pour une tache HISTORIQUE : bloquante seulement si le worker y a masque le GPU (OFSI_DEVICE=cpu) et qu'il reste visible."""
    def run_check(self, task, env, seen):
        from distributed.worker import device_check as DC
        w = worker_stub(GPU_HW); w.python = "py"
        with mock.patch.object(DC, "probe", return_value=seen): return w.check_device(task, env, ROOT, "t")

    def test_masked_but_visible_is_config_error(self):
        from distributed.worker import device_check as DC
        with self.assertRaises(DC.DeviceMismatch):
            self.run_check({"id": "t", "kind": "eval", "params": {}}, {"OFSI_DEVICE": "cpu", "CUDA_VISIBLE_DEVICES": "-1"}, {"torch": True, "cuda": True, "name": "RTX"})
        self.assertEqual(self.run_check({"id": "t", "kind": "eval", "params": {}}, {"OFSI_DEVICE": "cpu"}, {"torch": True, "cuda": False}), "cpu")
        self.assertEqual(self.run_check({"id": "t", "kind": "eval", "params": {}}, {"OFSI_DEVICE": "cpu"}, None), "cpu (non verifie)")     # sonde muette : jamais bloquant

    def test_unmasked_legacy_is_information_only(self):
        self.assertEqual(self.run_check({"id": "t", "kind": "ppo_train", "params": {}}, {}, {"torch": True, "cuda": True, "name": "RTX"}), "cuda:RTX")
        self.assertIsNone(self.run_check({"id": "t", "kind": "synthetic", "params": {}}, {"OFSI_DEVICE": "cpu"}, {"cuda": True}))        # non sondee


class StopIfGpuVisible(unittest.TestCase):
    """Arret clair (code 13) si un GPU reste visible en mode cpu (faux torch « CUDA disponible ») ; avec le vrai masquage, le controle passe sans
    creer de contexte CUDA."""
    def test_devsel_check_and_enforce(self):
        from ofsi.rl2 import devsel
        class T:
            class cuda:
                @staticmethod
                def is_available(): return True
        with mock.patch.dict(os.environ, {"OFSI_DEVICE": "cpu"}):
            with self.assertRaises(devsel.DeviceMismatch): devsel.check(T)
            with self.assertRaises(SystemExit) as e: devsel.enforce(T)
            self.assertEqual(e.exception.code, devsel.EXIT_CODE)
        class N:
            class cuda:
                @staticmethod
                def is_available(): return False
        with mock.patch.dict(os.environ, {"OFSI_DEVICE": "gpu"}):
            with self.assertRaises(devsel.DeviceMismatch): devsel.check(N)                # jamais de repli CPU silencieux en mode gpu
        with mock.patch.dict(os.environ, {"OFSI_DEVICE": ""}): self.assertIsNone(devsel.check(T)); self.assertIsNone(devsel.agent_device())
        with mock.patch.dict(os.environ, {"OFSI_DEVICE": "turbo"}):
            with self.assertRaises(devsel.DeviceMismatch): devsel.requested()

    def test_real_torch_no_cuda_context(self):
        try: import torch
        except ImportError: self.skipTest("PyTorch absent")
        from ofsi.rl2 import devsel
        with mock.patch.dict(os.environ, {"OFSI_DEVICE": "cpu"}):
            self.assertEqual(devsel.check(torch), "cpu"); self.assertFalse(torch.cuda.is_initialized()); self.assertEqual(devsel.default_device(torch), "cpu")

    def test_eval_big_refuses_before_playing(self):
        """eval_big : controle dans un processus court AVANT toute partie (faux torch CUDA + OFSI_DEVICE=cpu -> code 13, aucun fichier de sortie)."""
        import subprocess
        d = fake_torch_dir(); out = d / "out.json"
        try:
            env = {**os.environ, "OFSI_DEVICE": "cpu", "PYTHONPATH": str(d)}
            r = subprocess.run([sys.executable, "ofsi/rl2/eval_big.py", "--agent", "teacher", "--maps", "NorthAmerica", "--bots", "1", "--games", "1", "--out", str(out)],
                               cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 13, r.stdout[-1500:] + r.stderr[-1500:]); self.assertIn("GPU CUDA reste visible", r.stderr)
            self.assertNotIn("a jouer", r.stdout); self.assertFalse(out.exists()); self.assertFalse(pathlib.Path(str(out) + ".partial.jsonl").exists())
            env.pop("OFSI_DEVICE")                                               # hors worker : aucun controle (comportement historique)
            r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); from ofsi.rl2 import devsel; print(devsel.enforce_subprocess())", str(ROOT)],
                               env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "None"), r.stderr)
        finally: shutil.rmtree(d, ignore_errors=True)


class Traceability(unittest.TestCase):
    def test_describe(self):
        from ofsi.rl2 import devsel
        from ofsi.rl2.league import RandomAgent, IsolatedRNG
        self.assertEqual(devsel.describe(RandomAgent(0)), {"device": "cpu", "dtype": None, "generateur": "agent:RandomAgent" if False else "python:random"})
        class Nn:                                                          # interface de NeuralAgent : dev, bf16, isolate
            def __init__(self, dev, bf16, iso=None): self.dev, self.bf16, self.isolate = dev, bf16, iso
            def act(self, *a): return []
        self.assertEqual(devsel.describe(Nn("cpu", False)), {"device": "cpu", "dtype": "fp32", "generateur": "torch:cpu:global"})
        self.assertEqual(devsel.describe(Nn("cuda", True)), {"device": "cuda", "dtype": "bf16", "generateur": "torch:cuda:global"})
        class Sw:
            def __init__(self, a, b): self.a, self.b = a, b
            def act(self, *a): return []
        mix = devsel.describe(Sw(Nn("cpu", False), Nn("cuda", True, IsolatedRNG(1))))
        self.assertEqual(mix["dtype"], "fp32,bf16"); self.assertEqual(mix["generateur"], "torch:cpu:global,torch:cuda:prive")

    def test_neural_agent_follows_ofsi_device(self):
        import subprocess
        ck = ROOT / "runs/_snap/spawn_it4_last.pt"
        if not ck.exists() or not pathlib.Path(str(ck) + ".sha256").exists(): self.skipTest("checkpoint de test absent")
        code = ("import sys, os; sys.path.insert(0, sys.argv[1]); from ofsi.rl2.league import make_agent; from ofsi.rl2 import devsel; import torch, json; "
                "a = make_agent('spawngreedy:' + sys.argv[2], seed=3, device=devsel.agent_device()); print(json.dumps(devsel.describe(a)), torch.cuda.is_initialized())")
        env = {**os.environ, "OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share", "OFSI_DEVICE": "cpu", "CUDA_VISIBLE_DEVICES": "-1"}
        r = subprocess.run([sys.executable, "-c", code, str(ROOT), str(ck)], env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(r.stdout.strip(), '{"device": "cpu", "dtype": "fp32", "generateur": "torch:cpu:global"} False')


class OldWindowsAgent(unittest.TestCase):
    """Agent < 3.3 sur un PC Windows a CUDA : son masquage (valeur vide) est sans effet. On ne lui retient une tache « CPU » que si la mise a jour
    vers 3.3 lui est REELLEMENT proposee ; sinon comportement historique (jamais de machine sans tache ni mise a jour)."""
    def setUp(self):
        self.app, self.tmp = mk(); self.pl = self.app.planner; self.w = enroll(self.app, "MSI", cores=16)
        self.vid = self.app.store.q1("SELECT id FROM versions WHERE status='approved'")["id"]

    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def offer(self, agent="3.3"): self.app.store.kv_set(f"agent.of.{self.vid}", agent); self.pl.__dict__.pop("_upd_cache", None)

    def claim(self):
        from distributed.coordinator import extensions as EXT
        self.pl.__dict__.pop("_upd_cache", None); r = self.pl.claim(self.w); EXT.worker_response(self.app, self.w, r); return r

    def test_no_update_available_keeps_historical_behavior(self):
        setw(self.app, self.w, WIN_GPU, agent="3.1"); self.offer("3.2")                     # 3.2 (ea67dc9) ne masque pas mieux : rien a proposer
        self.pl.submit({"experiment": {"id": "e"}, "tasks": [ev("e1")]})
        r = self.claim(); self.assertEqual(r["task"]["id"], "e1"); self.assertNotIn("agent_update", r)

    def test_update_offered_eval_held_back(self):
        setw(self.app, self.w, WIN_GPU, agent="3.1"); self.offer("3.3")
        self.pl.submit({"experiment": {"id": "e"}, "tasks": [ev("e1", priority=9), syn("s1"), {**syn("p1"), "kind": "ppo_train", "params": {"envs": 2}}]})
        got = []
        for _ in range(3):
            r = self.claim()
            if not r["task"]: break
            got.append(r["task"]["id"]); finish(self.app, self.w, r["task"])
        self.assertEqual(sorted(got), ["p1", "s1"])                                          # le reste passe (synthetique, PPO GPU visible voulu)
        self.assertIsNone(r["task"]); self.assertIn("3.3 requis pour un calcul CPU", r["reason"])
        self.assertEqual(r["agent_update"]["agent"], "3.3")                                  # la mise a jour arrive dans la MEME reponse (machine sans tache)
        setw(self.app, self.w, WIN_GPU, agent="3.3"); self.assertEqual(self.claim()["task"]["id"], "e1")

    def test_ppo_cpu_and_gpu_disabled_also_held(self):
        setw(self.app, self.w, WIN_GPU, limits={"use_gpu": False}, agent="3.1"); self.offer("3.3")
        self.pl.submit({"experiment": {"id": "e"}, "tasks": [{**syn("p1"), "kind": "ppo_train", "params": {"envs": 2}}]})
        self.assertIsNone(self.claim()["task"])

    def test_linux_or_auto_off_or_exhausted_still_served(self):
        self.offer("3.3"); self.pl.submit({"experiment": {"id": "e"}, "tasks": [ev(f"e{i}", params={"per": i + 1}) for i in range(3)]})
        setw(self.app, self.w, {**WIN_GPU, "os": "Linux 6.1"}, agent="3.1")                # Linux : la valeur vide masque bien le GPU
        r = self.claim(); self.assertEqual(r["task"]["id"][:1], "e"); finish(self.app, self.w, r["task"])
        setw(self.app, self.w, WIN_GPU, agent="3.1"); self.app.store.kv_set("agent.settings", {"auto": False})
        r = self.claim(); self.assertTrue(r["task"]); self.assertNotIn("agent_update", r); finish(self.app, self.w, r["task"])
        self.app.store.kv_set("agent.settings", {"auto": True}); self.app.store.kv_set(f"agent.try.{self.w}", {"target": "3.3", "n": 3, "t": time.time()})
        r = self.claim(); self.assertTrue(r["task"], r.get("reason"))                       # essais epuises : la machine continue a calculer


if __name__ == "__main__":
    unittest.main()
