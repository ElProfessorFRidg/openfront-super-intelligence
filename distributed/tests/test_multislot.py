"""Categorie 04 : multi-slots OPT-IN (plusieurs taches independantes sur un PC).
- Unitaires (planificateur en processus, vraie base SQLite) : defaut 1 emplacement inchange, plafonds (profil/CPU/RAM/agent), admission (somme des ressources,
  une seule tache GPU par GPU), baux par tentative (heartbeat/complete/sweep/redemarrage n'affectent que LEUR tentative / LEUR machine).
- Infra reelle (coordinateur HTTP + worker = processus separe, taches SYNTHETIQUES) : 1 worker a 2 emplacements execute 2 taches en parallele, arret propre
  (fichier STOP) -> les deux sont suspendues avec checkpoint et remises en file, puis redemarrage -> reprise des deux depuis leur checkpoint jusqu'au bout.
Ce sont des tests SIMULES sur une seule machine : ils valident le mecanisme, pas un gain de debit (les taches synthetiques dorment)."""
import json, os, pathlib, shutil, sys, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.common import slots as SL
from distributed.coordinator import planner as P
from distributed.coordinator.store import J, L
from distributed.tests.test_coordinator03 import mk, enroll, syn, finish


def setw(app, wid, limits=None, agent="1.6", hw=None):
    with app.store.tx() as db:
        db.execute("UPDATE workers SET limits=?, agent=?, online=1, last_seen=? WHERE id=?", (J(limits or {}), agent, time.time(), wid))
        if hw is not None: db.execute("UPDATE workers SET hw=? WHERE id=?", (J(hw), wid))


class SlotCap(unittest.TestCase):
    def test_pure_caps(self):
        self.assertEqual(SL.slot_cap({}, 16, 64), 1)                                   # defaut : 1
        self.assertEqual(SL.slot_cap({"slots": 1}, 16, 64), 1)
        self.assertEqual(SL.slot_cap({"slots": 4}, 16, 64), 2)                         # sans extreme : 2 au plus
        self.assertEqual(SL.slot_cap({"slots": 4, "profile": "extreme"}, 16, 64), 2)   # extreme sans opt-in = high
        self.assertEqual(SL.slot_cap({"slots": 4, "profile": "extreme", "extreme_optin": True}, 16, 64), 4)
        self.assertEqual(SL.slot_cap({"slots": 4, "profile": "eco"}, 16, 64), 1)
        self.assertEqual(SL.slot_cap({"slots": 8, "profile": "extreme", "extreme_optin": True}, 3, 64), 3)   # CPU
        self.assertEqual(SL.slot_cap({"slots": 2}, 8, 3), 1)                           # RAM : 2 Go par emplacement
        self.assertEqual(SL.slot_cap({"slots": "x"}, 8, 16), 1)
        self.assertFalse(SL.agent_ok("1.5")); self.assertTrue(SL.agent_ok("1.6")); self.assertFalse(SL.agent_ok(""))


class PlannerSlots(unittest.TestCase):
    def setUp(self): self.app, self.tmp = mk(); self.w = enroll(self.app, cores=8); self.pl = self.app.planner
    def tearDown(self): self.app.store.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def sub(self, *tasks): self.pl.submit({"experiment": {"id": "e"}, "tasks": list(tasks)})

    def test_default_single_slot_unchanged(self):
        setw(self.app, self.w, {})
        self.sub(syn("a"), syn("b")); r = self.pl.claim(self.w)
        self.assertNotIn("slots", r["task"]); self.assertNotIn("gpu_index", r["task"])          # reponse identique a l'historique
        r2 = self.pl.claim(self.w); self.assertIsNone(r2["task"]); self.assertEqual(r2["reason"], f"tâche {r['task']['id']} déjà en cours sur cette machine")
        self.assertNotIn("gpu_index", L(self.app.store.q1("SELECT resolved FROM tasks WHERE id=?", (r["task"]["id"],))["resolved"]))

    def test_old_agent_ignores_slots(self):
        setw(self.app, self.w, {"slots": 2}, agent="1.5"); self.sub(syn("a"), syn("b"))
        self.assertTrue(self.pl.claim(self.w)["task"]); self.assertIn("déjà en cours", self.pl.claim(self.w)["reason"])

    def test_two_slots_then_full(self):
        setw(self.app, self.w, {"slots": 2}); self.sub(syn("a"), syn("b"), syn("c"))
        t1, t2 = self.pl.claim(self.w)["task"], self.pl.claim(self.w)["task"]
        self.assertTrue(t1 and t2); self.assertNotEqual(t1["id"], t2["id"]); self.assertNotEqual(t1["lease_id"], t2["lease_id"])
        self.assertEqual(t1["slots"], 2); self.assertIsNone(t1["gpu_index"])
        r3 = self.pl.claim(self.w); self.assertIsNone(r3["task"]); self.assertIn("2/2 emplacements", r3["reason"])
        st = {w["id"]: w for w in self.app.status()["workers"]}[self.w]
        self.assertEqual(sorted(x["id"] for x in st["tasks"]), sorted([t1["id"], t2["id"]]))

    def test_admission_sums_requested_resources(self):
        setw(self.app, self.w, {"slots": 2}); self.sub(syn("big", req={"cores": 6, "ram_gb": 4}, priority=9), syn("mid", req={"cores": 4}, priority=5), syn("ram", req={"ram_gb": 14}, priority=4), syn("small", req={"cores": 2}))
        self.assertEqual(self.pl.claim(self.w)["task"]["id"], "big")
        r = self.pl.claim(self.w); self.assertEqual(r["task"]["id"], "small", r)                # mid (6+4>8) et ram (4+14>16) refusees
        why = [e for e in self.app.store.q("SELECT data FROM events WHERE type='decision' ORDER BY seq DESC LIMIT 1")][0]
        ne = json.dumps(L(why["data"], {}).get("not_eligible", {}), ensure_ascii=False)
        self.assertIn("cœurs demandés au total", ne); self.assertIn("Go de RAM demandés au total", ne)

    def test_single_gpu_task_per_gpu(self):
        gpu = {"cores": 8, "ram_gb": 32, "os": "linux", "cuda": True, "gpus": [{"name": "G0", "vram_gb": 8}]}
        setw(self.app, self.w, {"slots": 2}, hw=gpu)
        self.sub(syn("g1", req={"gpu": True}, priority=9), syn("g2", req={"gpu": True}, priority=8), syn("cpu"))
        t1 = self.pl.claim(self.w)["task"]; self.assertEqual((t1["id"], t1["gpu_index"]), ("g1", 0))
        r = self.pl.claim(self.w); self.assertEqual(r["task"]["id"], "cpu", r); self.assertIsNone(r["task"]["gpu_index"])
        ne = json.dumps(L(self.app.store.q("SELECT data FROM events WHERE type='decision' ORDER BY seq DESC LIMIT 1")[0]["data"], {}), ensure_ascii=False)
        self.assertIn("une seule tâche GPU par GPU", ne)
        finish(self.app, self.w, t1)                                                            # GPU libere -> g2 peut le prendre
        t3 = self.pl.claim(self.w)["task"]; self.assertEqual((t3["id"], t3["gpu_index"]), ("g2", 0))

    def test_two_gpus_two_gpu_tasks(self):
        gpu = {"cores": 8, "ram_gb": 32, "os": "linux", "cuda": True, "gpus": [{"name": "G0", "vram_gb": 8}, {"name": "G1", "vram_gb": 8}]}
        setw(self.app, self.w, {"slots": 2}, hw=gpu); self.sub(syn("g1", req={"gpu": True}), syn("g2", req={"gpu": True}))
        idx = sorted(self.pl.claim(self.w)["task"]["gpu_index"] for _ in range(2)); self.assertEqual(idx, [0, 1])

    def test_leases_are_per_attempt(self):
        other = enroll(self.app, "O"); setw(self.app, other, {}); setw(self.app, self.w, {"slots": 2})
        self.sub(syn("a"), syn("b"), syn("c"))
        t1, t2 = self.pl.claim(self.w)["task"], self.pl.claim(self.w)["task"]; t3 = self.pl.claim(other)["task"]
        hb = self.pl.heartbeat(self.w, {"task_id": t1["id"], "lease_id": t1["lease_id"], "progress": {"step": 1}}); self.assertNotIn("task_command", hb)
        bad = self.pl.heartbeat(self.w, {"task_id": t1["id"], "lease_id": t2["lease_id"]}); self.assertEqual(bad["task_command"], "abort")   # bail d'une AUTRE tentative
        self.assertEqual(self.app.store.q1("SELECT status FROM tasks WHERE id=?", (t2["id"],))["status"], "leased")
        self.assertTrue(finish(self.app, self.w, t1)["accepted"])
        self.assertNotIn("task_command", self.pl.heartbeat(self.w, {"task_id": t2["id"], "lease_id": t2["lease_id"]}))
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id=?", (t2["id"],))      # seul le bail de t2 expire
        out = self.pl.sweep(); self.assertEqual(out["expired"], [t2["id"]])
        t4 = self.pl.claim(self.w)["task"]; self.assertEqual(t4["id"], t2["id"])                 # remise en file, reprise sur un emplacement libre
        self.pl.worker_restarted(self.w)                                                          # ne relache QUE les baux de cette machine
        st = {r["id"]: r for r in self.app.store.q("SELECT id,status,lease_worker FROM tasks")}
        self.assertEqual(st[t2["id"]]["status"], "ready"); self.assertEqual(st[t3["id"]]["lease_worker"], other)
        self.assertEqual(st[t3["id"]]["status"], "leased")

    def test_resume_on_same_machine_after_power_cut(self):
        """PC eteint en pleine tache : au retour la tache lui est reservee (reprise sur place), sans compter de tentative ; ailleurs apres AFFINITY_S."""
        other = enroll(self.app, "O2"); setw(self.app, other, {}); setw(self.app, self.w, {})
        self.sub(syn("p"))
        t = self.pl.claim(self.w)["task"]; self.pl.worker_restarted(self.w)
        row = self.app.store.q1("SELECT status,attempts FROM tasks WHERE id='p'"); self.assertEqual((row["status"], row["attempts"]), ("ready", 0))
        self.assertIsNone(self.pl.claim(other)["task"])                                           # reservee a la machine d'origine
        self.assertEqual(self.pl.claim(self.w)["task"]["id"], "p")                               # reprise sur place
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id='p'")
        self.pl.sweep()                                                                           # machine disparue (bail expire) : pas de reservation, la tache ne reste pas inactive
        from distributed.coordinator import planner as P
        self.app.store.kv_set(P._aff_key("p"), {"worker": self.w, "until": 0})
        self.assertEqual(self.pl.claim(other)["task"]["id"], "p")

    def test_local_checkpoint_rescued_after_power_cut(self):
        """Checkpoint local plus recent que le dernier envoye : adopte au redemarrage (bail encore la, ou bail expire sans reprise ailleurs)."""
        other = enroll(self.app, "O3"); setw(self.app, other, {}); setw(self.app, self.w, {})
        self.sub(syn("q"), syn("r"))
        a = self.pl.claim(self.w)["task"]
        self.pl.worker_restarted(self.w, [{"task_id": a["id"], "lease_id": a["lease_id"], "checkpoint_sha": "a" * 64}])
        self.assertEqual(self.app.store.q1("SELECT checkpoint_sha FROM tasks WHERE id=?", (a["id"],))["checkpoint_sha"], "a" * 64)
        b = self.pl.claim(self.w)["task"]; self.assertEqual(b["id"], a["id"]); self.assertEqual(b["resume_sha"], "a" * 64)
        with self.app.store.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id=?", (b["id"],))
        self.pl.sweep()                                                                           # PC eteint longtemps : bail expire, tache pas reprise
        self.pl.worker_restarted(self.w, [{"task_id": b["id"], "lease_id": b["lease_id"], "checkpoint_sha": "b" * 64}])
        self.assertEqual(self.app.store.q1("SELECT checkpoint_sha FROM tasks WHERE id=?", (b["id"],))["checkpoint_sha"], "b" * 64)
        self.pl.worker_restarted(self.w, [{"task_id": b["id"], "lease_id": "autre", "checkpoint_sha": "c" * 64}])   # autre tentative : refuse
        self.assertEqual(self.app.store.q1("SELECT checkpoint_sha FROM tasks WHERE id=?", (b["id"],))["checkpoint_sha"], "b" * 64)

    def test_vram_sum_per_gpu(self):
        gpu = {"cores": 8, "ram_gb": 32, "os": "linux", "cuda": True, "gpus": [{"name": "G0", "vram_gb": 8}]}
        setw(self.app, self.w, {"slots": 2}, hw=gpu)
        g = lambda i, v, p: syn(i, req={"gpu": True, "vram_gb": v}, priority=p)
        self.sub(g("a", 5, 9), g("b", 5, 8), g("huge", 10, 7), g("c", 3, 6))
        t1 = self.pl.claim(self.w)["task"]; self.assertEqual((t1["id"], t1["gpu_index"]), ("a", 0))
        r = self.pl.claim(self.w); self.assertEqual((r["task"]["id"], r["task"]["gpu_index"]), ("c", 0), r)       # 5+3 <= 8 : partage du GPU ; b (5+5) refusee
        ne = json.dumps(L(self.app.store.q("SELECT data FROM events WHERE type='decision' ORDER BY seq DESC LIMIT 1")[0]["data"], {}), ensure_ascii=False)
        self.assertIn("VRAM demandée 10 Go au total > 8 Go du GPU 0", ne); self.assertIn("10 Go VRAM requis", ne)   # huge : jamais eligible (depasse le GPU)

    def test_vram_undeclared_stays_exclusive(self):
        gpu = {"cores": 8, "ram_gb": 32, "os": "linux", "cuda": True, "gpus": [{"name": "G0", "vram_gb": 8}]}
        setw(self.app, self.w, {"slots": 2}, hw=gpu)
        self.sub(syn("a", req={"gpu": True, "vram_gb": 2}, priority=9), syn("b", req={"gpu": True}, priority=8), syn("cpu"))
        self.assertEqual(self.pl.claim(self.w)["task"]["id"], "a")
        self.assertEqual(self.pl.claim(self.w)["task"]["id"], "cpu")                               # b ne declare pas sa VRAM : exclusivite historique

    def test_partial_capacity_in_pilot_and_campaigns(self):
        from distributed.coordinator import pilot, ext_campaigns as EC
        setw(self.app, self.w, {"slots": 2}); self.sub(syn("a"), syn("b"), syn("c")); now = time.time()
        free = lambda: EC._free_workers(self.app.store, now)
        st = lambda: pilot.inspect(self.app.store, now)["workers"][0]
        self.assertEqual((st()["state"], st()["slots"], st()["free_slots"], free()), ("free", 2, 2, 2))
        self.pl.claim(self.w)
        w = st(); self.assertEqual((w["state"], w["free_slots"], free()), ("partial", 1, 1)); self.assertIn("1/2 emplacements occupés, 1 libre", w["why"])
        snap = pilot.inspect(self.app.store, now); self.assertEqual(snap["eta"]["slots"], {"total": 2, "free": 1, "multi_slot_machines": 1})
        with self.app.store.tx() as db: db.execute("UPDATE workers SET idle_reason='aucune tache compatible' WHERE id=?", (self.w,))
        obs = [o for o in pilot.observe(self.app.store, pilot.inspect(self.app.store, now), now) if o["kind"] == "idle_with_backlog"]
        self.assertEqual(len(obs), 1); self.assertIn("1 emplacement libre", obs[0]["reason"])        # capacite restante signalee, pas « occupee »
        self.pl.claim(self.w); w = st(); self.assertEqual((w["state"], w["free_slots"], free()), ("busy", 0, 0))

    def test_single_slot_machine_stays_busy(self):
        from distributed.coordinator import pilot, ext_campaigns as EC
        setw(self.app, self.w, {}); self.sub(syn("a")); self.pl.claim(self.w); now = time.time()
        w = pilot.inspect(self.app.store, now)["workers"][0]; self.assertEqual((w["state"], w["slots"], w["free_slots"], EC._free_workers(self.app.store, now)), ("busy", 1, 0, 0))
        self.assertEqual(w["why"], f"tache a")


class MultiSlotInfra(unittest.TestCase):
    """1 worker reel a 2 emplacements : 2 taches synthetiques en parallele, arret propre (STOP), reprise des deux depuis leur checkpoint."""

    @classmethod
    def setUpClass(cls):
        from distributed.tests.harness import Cluster, make_code_repo
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.c.release(cls.repo)
        cls.c.add_worker("M", limits={"slots": 2})
        cls.c.wait(lambda: any(w["online"] for w in cls.c.admin.get("/api/v1/workers")), 60, what="worker en ligne")

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_two_tasks_parallel_stop_and_resume(self):
        c = self.c; ids = ["ms_a", "ms_b"]
        c.submit({"experiment": {"id": "e_ms"}, "tasks": [{"id": i, "name": i, "kind": "synthetic", "params": {"steps": 40, "step_s": 0.25, "ckpt_every": 2, "tag": i},
                                                           "est_cost": 10, "unit": "seconds"} for i in ids]})
        both = lambda: (lambda ts: ts if all(t["status"] == "running" and t["progress"].get("step", 0) >= 4 and t["checkpoint_sha"] for t in ts) else None)([c.task(i) for i in ids])
        ts = c.wait(both, 90, what=lambda: {**{i: (c.task(i)["status"], c.task(i)["progress"], c.task(i).get("reason", "")[-600:]) for i in ids}, "worker": [w.get("idle_reason") for w in c.admin.get("/api/v1/workers")],
                                            "log": (c.workers["M"]["dir"] / "worker.log").read_text(encoding="utf-8", errors="replace")[-3000:]})
        self.assertEqual(len({t["lease_worker"] for t in ts}), 1, "les deux taches doivent tourner sur LE MEME worker")
        self.assertNotEqual(ts[0]["lease_id"], ts[1]["lease_id"])
        runs = list((c.workers["M"]["dir"] / "data" / "versions").glob("*/runs/dist_ms_*_*"))
        self.assertEqual(len(runs), 2, f"un dossier de run par tentative attendu : {runs}")
        # arret propre : fichier STOP -> les deux taches sont suspendues avec checkpoint et remises en file, le worker s'arrete
        (c.workers["M"]["dir"] / "data" / "STOP").touch()
        c.wait(lambda: all(any(e["task_id"] == i and e["data"].get("requeued") for e in c.events(type="task_suspended")) for i in ids), 60, what="suspension des deux taches")
        c.workers["M"]["proc"].wait(timeout=60); c.workers["M"]["log"].close()
        self.assertTrue((c.workers["M"]["dir"] / "data" / "STOPPED").exists())
        mid = {i: c.task(i) for i in ids}
        for i in ids:
            self.assertIn(mid[i]["status"], ("ready",)); self.assertTrue(mid[i]["checkpoint_sha"]); self.assertLess(mid[i]["progress"].get("step", 0), 40)
        self.assertFalse(c.events(type="task_requeued"), "un arret propre ne doit pas passer par le redemarrage brutal")
        # reprise : meme machine, les deux taches reprennent depuis LEUR checkpoint et vont au bout
        c.spawn("M"); c.wait_status(ids, timeout=120)
        for i in ids:
            t = c.task(i); self.assertEqual(t["progress"].get("step"), 40, t["progress"]); self.assertAlmostEqual(t["result"]["final_score"], 1.0, places=3)
            log = "".join(p.read_text() for p in (c.workers["M"]["dir"] / "data" / "logs").glob(f"{i}_*.log"))
            self.assertRegex(log, r"reprise au pas [1-9]")
        starts = [e for e in c.events(type="task_started") if e["task_id"] in ids]
        self.assertGreaterEqual(len(starts), 4)
        wlog = (c.workers["M"]["dir"] / "worker.log").read_text(errors="replace")
        self.assertIn("multi-slots : 2 emplacements", wlog)


class MultiSlotDynamic(unittest.TestCase):
    """Changement de `slots` dans limits.json SANS redemarrage : 1 -> 2 (bascule multi-slots), puis 2 -> 1 (l'emplacement en trop s'arrete apres sa tache)."""

    @classmethod
    def setUpClass(cls):
        from distributed.tests.harness import Cluster, make_code_repo
        cls.c = Cluster(); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.c.release(cls.repo)
        cls.c.add_worker("D", limits={})
        cls.c.wait(lambda: any(w["online"] for w in cls.c.admin.get("/api/v1/workers")), 60, what="worker en ligne")

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_raise_then_lower_slots_without_restart(self):
        c = self.c; lim = c.workers["D"]["dir"] / "data" / "limits.json"; pid = c.workers["D"]["proc"].pid
        log = lambda: (c.workers["D"]["dir"] / "worker.log").read_text(encoding="utf-8", errors="replace")
        c.wait(lambda: "aucune tache" in log(), 30, what=lambda: log()[-2000:])       # worker DEMARRE (limites initiales lues) avant le changement : sinon il lit directement 2 emplacements
        lim.write_text(json.dumps({"slots": 2}))
        c.wait(lambda: "passage en multi-slots sans redemarrage" in log(), 30, what=lambda: log()[-2000:])
        long = lambda i: {"id": i, "name": i, "kind": "synthetic", "params": {"steps": 60, "step_s": 0.25, "ckpt_every": 2, "tag": i}, "est_cost": 10, "unit": "seconds"}
        c.submit({"experiment": {"id": "e_dyn"}, "tasks": [long("dy_a"), long("dy_b")]})
        both = lambda: all(c.task(i)["status"] == "running" and c.task(i)["progress"].get("step", 0) >= 2 for i in ("dy_a", "dy_b"))
        c.wait(both, 90, what=lambda: ([(c.task(i)["status"], c.task(i)["progress"]) for i in ("dy_a", "dy_b")], log()[-2000:]))          # 2 en parallele alors que le worker a demarre a 1 emplacement
        lim.write_text(json.dumps({"slots": 1}))
        c.wait(lambda: "emplacement retire" in log(), 60, what=lambda: log()[-2000:])
        self.assertTrue(all(c.task(i)["status"] in ("running", "succeeded") for i in ("dy_a", "dy_b")))            # l'emplacement en trop n'est retire qu'APRES sa tache (jamais pendant)
        c.wait_status(["dy_a", "dy_b"], timeout=120)
        for i in ("dy_a", "dy_b"): self.assertEqual(c.task(i)["progress"].get("step"), 60)
        self.assertIsNone(c.workers["D"]["proc"].poll()); self.assertEqual(c.workers["D"]["proc"].pid, pid)                              # jamais redemarre
        self.assertFalse(c.events(type="task_suspended"), "aucune suspension : la tache de l'emplacement retire va a son terme")


if __name__ == "__main__":
    unittest.main()


class CheckpointRace(unittest.TestCase):
    """Regression : deux emplacements produisent au MEME instant un checkpoint identique (meme SHA) -> un `.part` commun faisait echouer l'un d'eux."""
    def test_identical_checkpoints_from_two_slots_never_fail(self):
        import hashlib, tempfile, threading, shutil
        from distributed.worker import runners
        root = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_race_")); self.addCleanup(shutil.rmtree, root, True)
        data = b"checkpoint identique"; sha = hashlib.sha256(data).hexdigest(); errors = []
        for rnd in range(60):
            cache = root / f"cache{rnd}"; cache.mkdir(); runs = []
            for k in range(2):
                r = runners.Run.__new__(runners.Run); r.rd = root / f"r{rnd}_{k}"; r.rd.mkdir(); r.last_ck = ""
                (r.rd / "ckpt_latest.pt").write_bytes(data); (r.rd / "ckpt_latest.pt.sha256").write_text(sha); runs.append(r)
            bar = threading.Barrier(2)
            def go(r):
                bar.wait()
                try: out = r.checkpoint(cache); assert out and out[1] == sha
                except Exception as e: errors.append(repr(e))
            ts = [threading.Thread(target=go, args=(r,)) for r in runs]; [t.start() for t in ts]; [t.join() for t in ts]
            self.assertEqual(sorted(p.name for p in cache.iterdir()), [sha])            # un seul fichier final, aucun .part residuel
        self.assertEqual(errors, [])
