"""Canal de controle instantane (long-polling POST /api/v1/worker/wait, coordinator/doorbell.py) et bridage EcoQoS (worker/power.py).

Mesure : commande de console envoyee -> recue par le worker en < 2 s alors que heartbeat_s/poll_s valent 15/30 s ; repli silencieux sur le heartbeat
face a un coordinateur sans /wait (404) ; aucune double execution quand le heartbeat et /wait sont actifs en meme temps ; securite inchangee
(console refusee si le PC ne l'a pas autorisee, /wait reserve aux workers authentifies) ; limites (1 attente par PC, plafond global)."""
import ctypes, json, os, pathlib, sys, threading, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.common.protocol import Client, HTTPError
from distributed.coordinator import doorbell as DB
from distributed.tests.test_runtime_remote import Base
from distributed.worker import worker as WK, power as PW
from distributed.worker.remote_cmd import RemoteCmd

LINUX = not sys.platform.startswith("win")


class Bell(unittest.TestCase):
    def test_ring_wakes_waiter_fast_and_marks_change(self):
        b = DB.Doorbell(); out = {}
        def wait(): out["r"] = b.wait("w1", None, 10); out["t"] = time.monotonic()
        th = threading.Thread(target=wait); th.start(); time.sleep(0.2); t0 = time.monotonic(); b.ring("w1"); th.join(3)
        self.assertEqual(out["r"][0], "wake"); self.assertLess(out["t"] - t0, 0.5)
        self.assertEqual(b.wait("w1", "autre-epoque:0", 5)[0], "wake")                   # evenement survenu entre deux /wait : retour immediat
        st, mark = b.wait("w1", b.mark("w1"), 0.3); self.assertEqual(st, "timeout")        # rien de neuf : expiration
        b.ring("w2"); self.assertEqual(b.wait("w1", mark, 0.3)[0], "timeout")             # la sonnette d'un autre PC ne reveille pas celui-ci

    def test_one_waiter_per_worker_and_global_cap(self):
        b = DB.Doorbell(max_total=1); out = {}
        th = threading.Thread(target=lambda: out.setdefault("first", b.wait("w1", None, 10))); th.start(); time.sleep(0.2)
        self.assertEqual(b.wait("w2", None, 1)[0], "busy")                                 # plafond global atteint
        th2 = threading.Thread(target=lambda: out.setdefault("second", b.wait("w1", None, 0.5))); th2.start()
        th.join(3); th2.join(3)
        self.assertEqual(out["first"][0], "superseded"); self.assertEqual(out["second"][0], "timeout")
        self.assertEqual(b.snapshot()["waiting"], 0)


class Coordinator(Base):
    def wait(self, client=None, since=None, timeout=10, out=None):
        t0 = time.monotonic(); r = (client or self.wk).post("/api/v1/worker/wait", {"since": since, "timeout": timeout})
        if out is not None: out["r"] = r; out["dt"] = time.monotonic() - t0
        return r

    def bg(self, **kw):
        if not kw.get("since"): kw["since"] = self.wait(client=kw.get("client"), timeout=1)["gen"]       # poignee de main (retour immediat)
        out = {}; th = threading.Thread(target=self.wait, kwargs={**kw, "out": out}, daemon=True); th.start(); time.sleep(0.3); return out, th

    def test_auth_required(self):
        with self.assertRaises(HTTPError) as c: Client(self.url, "", proxy="none").post("/api/v1/worker/wait", {})
        self.assertEqual(c.exception.code, 401)
        with self.assertRaises(HTTPError) as c: Client(self.url, "wkr_faux", proxy="none").post("/api/v1/worker/wait", {})
        self.assertEqual(c.exception.code, 401)
        with self.assertRaises(HTTPError) as c: self.adm.post("/api/v1/worker/wait", {})                # jeton admin : ce n'est pas un worker
        self.assertNotEqual(c.exception.code, 200)

    def test_console_command_delivered_by_wait_in_under_2s_and_never_twice(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.3"})
        out, th = self.bg(timeout=20)
        t0 = time.monotonic(); cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo x", "timeout": 10})["history"][0]["id"]
        th.join(5); lat = time.monotonic() - t0
        self.assertEqual(out["r"]["remote_cmd"]["id"], cid); self.assertTrue(out["r"]["wake"]); self.assertLess(lat, 2.0)
        print(f"\n[mesure] /wait : commande recue {lat * 1000:.0f} ms apres l'envoi (attente en cours depuis 0,3 s)")
        self.assertNotIn("remote_cmd", self.wk.post("/api/v1/worker/heartbeat", {}))          # deja livree : le heartbeat ne la renvoie pas
        self.assertNotIn("remote_cmd", self.wait(since=out["r"]["gen"], timeout=1))
        self.assertEqual(self.app.bell.snapshot()["waiting"], 0)

    def test_pending_command_returned_immediately(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.3"})
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo x"})["history"][0]["id"]
        t0 = time.monotonic(); r = self.wait(timeout=20); self.assertLess(time.monotonic() - t0, 1.0); self.assertEqual(r["remote_cmd"]["id"], cid)

    def test_old_agent_keeps_heartbeat_delivery(self):
        """Agent 3.0/3.1 : jamais de /wait ; la sonnette ne consomme rien, le heartbeat livre comme avant."""
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.0"})
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo x"})["history"][0]["id"]
        self.assertEqual(self.wk.post("/api/v1/worker/heartbeat", {})["remote_cmd"]["id"], cid)

    def test_worker_and_task_controls_ring(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.3"})
        t0 = time.monotonic(); g = self.wait(timeout=20)["gen"]; self.assertLess(time.monotonic() - t0, 1.0)   # premier /wait = poignee de main immediate
        out, th = self.bg(since=g, timeout=20)
        self.adm.post(f"/api/v1/workers/{self.wid}/control", {"action": "pause"}); th.join(5)
        self.assertTrue(out["r"]["wake"]); self.assertLess(out["dt"], 2.3)
        self.assertEqual(self.wk.post("/api/v1/worker/heartbeat", {})["command"], "pause")
        # ordre sur une tache (declencheur SQLite : quel que soit le module qui l'ecrit)
        s = self.app.store
        with s.tx() as db: db.execute("INSERT INTO tasks(id,name,kind,status,lease_id,lease_worker,created,updated) VALUES('t1','t','eval','running','L1',?,?,?)", (self.wid, time.time(), time.time()))
        out, th = self.bg(since=out["r"]["gen"], timeout=20)
        with s.tx() as db: self.app.planner._cancel(db, "t1", "test")
        th.join(5); self.assertTrue(out["r"]["wake"]); self.assertLess(out["dt"], 2.3)
        # un autre PC n'est pas reveille
        out2, th2 = self.bg(client=self.wk2, timeout=1.5)
        self.adm.post(f"/api/v1/workers/{self.wid}/control", {"action": "resume"}); th2.join(5); self.assertFalse(out2["r"]["wake"])

    def test_enable_delivered_once_by_wait(self):
        os.environ["OFSI_RCMD_ENABLE"] = "1"; os.environ["OFSI_RCMD_PIN"] = "secret-123"
        try:
            self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.3"})
            out, th = self.bg(timeout=20)
            self.adm.post(f"/api/v1/x/rcmd/{self.wid}/enable", {"on": True, "pin": "secret-123"}); th.join(5)
            self.assertEqual(out["r"]["rcmd_enable"], {"on": True})
            r = self.wait(since=out["r"]["gen"], timeout=1); self.assertNotIn("rcmd_enable", r)              # pas de boucle si le PC refuse (verrou « never »)
            self.assertEqual(self.wk.post("/api/v1/worker/heartbeat", {})["rcmd_enable"], {"on": True})     # le heartbeat la repete comme avant
        finally: os.environ.pop("OFSI_RCMD_ENABLE", None); os.environ.pop("OFSI_RCMD_PIN", None)

    def test_kill_switch_and_cap(self):
        os.environ["OFSI_INSTANT_CONTROL"] = "0"
        try:
            with self.assertRaises(HTTPError) as c: self.wait(timeout=1)
            self.assertEqual(c.exception.code, 404)
        finally: os.environ.pop("OFSI_INSTANT_CONTROL", None)
        self.app.bell.max_total = 1; out, th = self.bg(timeout=3)
        with self.assertRaises(HTTPError) as c: self.wait(client=self.wk2, since="x:0", timeout=1)
        self.assertEqual(c.exception.code, 503); th.join(5)

    def test_partial_output_then_final_not_overwritten(self):
        self.wk.post("/api/v1/worker/hello", {"hw": {}, "agent": "3.3"})
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "x"})["history"][0]["id"]; self.wk.post("/api/v1/worker/heartbeat", {})
        self.wk.post("/api/v1/worker/rcmd/progress", {"id": cid, "output": "debut", "seconds": 1})
        c = self.adm.get(f"/api/v1/x/rcmd/{self.wid}")["history"][0]; self.assertEqual((c["status"], c["output"]), ("running", "debut"))
        self.wk.post("/api/v1/worker/rcmd/result", {"id": cid, "status": "done", "output": "debut\nfin", "exit_code": 0})
        self.assertFalse(self.wk.post("/api/v1/worker/rcmd/progress", {"id": cid, "output": "tardif"})["ok"])
        c = self.adm.get(f"/api/v1/x/rcmd/{self.wid}")["history"][0]; self.assertEqual((c["status"], c["output"]), ("done", "debut\nfin"))
        self.assertEqual(len(self.events("remote_command_result")), 1)                 # la sortie partielle ne cree pas d'evenement


@unittest.skipUnless(LINUX, "commandes sh")
class EndToEnd(Base):
    """Vrai Worker.run() (meme code que sur un PC) dans un thread, avec des intervalles de PRODUCTION (heartbeat 15 s, attente au repos 30 s)."""
    def setUp(self): super().setUp(); self._wk = []

    def tearDown(self):
        for w, _ in self._wk: w.stop_evt.set(); w.poke()
        for _, th in self._wk: th.join(15)
        super().tearDown()

    def start_worker(self, allow=True, poll_s=30, name="pkg"):
        pkg = pathlib.Path(self.tmp) / name; pkg.mkdir()
        w = WK.Worker({"coordinator": self.url, "work_dir": str(pkg / "wd"), "proxy": "none", "runtime_root": "", "name": "PC-A", "_dir": str(pkg),
                       "allow_remote_commands": allow, "heartbeat_s": 15, "poll_s": poll_s, "reauth_poll_s": 2})
        w.state.update(worker_id=self.wid, token=self.wt); w.client.token = self.wt
        def run():
            try: w.run()
            except WK.Fatal: pass                                    # arret pendant une attente reseau (fin du test)
        th = threading.Thread(target=run, daemon=True); th.start(); self._wk.append((w, th))
        end = time.time() + 30
        while time.time() < end and w.ctl_state == "off": time.sleep(0.05)
        return w, pkg

    def send_and_time(self, code, t=10):
        t0 = time.monotonic(); cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": code, "timeout": 10})["history"][0]["id"]
        got = done = None; end = time.monotonic() + t
        while time.monotonic() < end:
            c = next(x for x in self.adm.get(f"/api/v1/x/rcmd/{self.wid}")["history"] if x["id"] == cid)
            if got is None and c["status"] != "pending": got = time.monotonic() - t0
            if c["status"] not in ("pending", "sent", "running"): done = time.monotonic() - t0; return cid, c, got, done
            time.sleep(0.02)
        self.fail(f"commande {cid} non terminee en {t} s")

    def test_latency_under_2s_with_production_intervals_and_single_execution(self):
        w, pkg = self.start_worker()
        self.assertEqual(w.ctl_state, "ok"); time.sleep(0.5)
        marks = pkg / "runs.txt"; lats = []
        for i in range(3):
            cid, c, got, done = self.send_and_time(f"echo {i} >> '{marks}'; echo ok{i}")
            self.assertEqual((c["status"], c["exit_code"]), ("done", 0)); self.assertIn(f"ok{i}", c["output"])
            self.assertLess(got, 2.0); self.assertLess(done, 3.0); lats.append((got, done))
        print("\n[mesure] worker reel (heartbeat 15 s / repos 30 s) : recue / terminee apres l'envoi = " + ", ".join(f"{g * 1000:.0f}/{d * 1000:.0f} ms" for g, d in lats))
        time.sleep(1.5)
        self.assertEqual(marks.read_text().split(), ["0", "1", "2"])                    # chaque commande executee UNE fois

    def test_pause_order_reaches_idle_worker_fast(self):
        w, _ = self.start_worker(); time.sleep(0.5); t0 = time.monotonic()
        self.adm.post(f"/api/v1/workers/{self.wid}/control", {"action": "pause"})
        while time.monotonic() - t0 < 5 and not w.server_paused: time.sleep(0.02)
        self.assertTrue(w.server_paused); self.assertLess(time.monotonic() - t0, 2.0)
        print(f"\n[mesure] pause appliquee par le worker {(time.monotonic() - t0) * 1000:.0f} ms apres l'ordre")

    def test_refused_when_not_allowed_locally(self):
        w, _ = self.start_worker(allow=False)
        cid, c, got, _ = self.send_and_time("echo interdit"); self.assertEqual(c["status"], "refused"); self.assertIn("DESACTIVEES", c["output"]); self.assertLess(got, 2.0)

    def test_partial_output_streamed(self):
        w, _ = self.start_worker()
        cid = self.adm.post(f"/api/v1/x/rcmd/{self.wid}", {"kind": "sh", "code": "echo debut; sleep 3; echo fin", "timeout": 10})["history"][0]["id"]
        seen_partial = False; end = time.time() + 10
        while time.time() < end:
            c = next(x for x in self.adm.get(f"/api/v1/x/rcmd/{self.wid}")["history"] if x["id"] == cid)
            if c["status"] == "running" and "debut" in c["output"] and "fin" not in c["output"]: seen_partial = True
            if c["status"] == "done": break
            time.sleep(0.1)
        self.assertTrue(seen_partial); self.assertEqual(c["status"], "done"); self.assertIn("fin", c["output"])


@unittest.skipUnless(LINUX, "commandes sh")
class Fallback(EndToEnd):
    def test_old_coordinator_404_falls_back_to_heartbeat(self):
        os.environ["OFSI_INSTANT_CONTROL"] = "0"                   # /wait -> 404, comme un coordinateur sans canal instantane
        self.addCleanup(lambda: os.environ.pop("OFSI_INSTANT_CONTROL", None))
        w, pkg = self.start_worker(poll_s=1)
        self.assertEqual(w.ctl_state, "unsupported")
        marks = pkg / "runs.txt"
        cid, c, got, done = self.send_and_time(f"echo 1 >> '{marks}'", t=15)
        self.assertEqual(c["status"], "done"); time.sleep(2.5); self.assertEqual(marks.read_text().split(), ["1"])
        print(f"\n[mesure] repli heartbeat (poll_s=1 s) : commande recue {got * 1000:.0f} ms apres l'envoi")

    test_latency_under_2s_with_production_intervals_and_single_execution = test_pause_order_reaches_idle_worker_fast = None
    test_refused_when_not_allowed_locally = test_partial_output_streamed = None


class RemoteCmdDedup(unittest.TestCase):
    def test_same_command_from_two_threads_runs_once(self):
        class W: cfg = {"allow_remote_commands": True}; pkg = pathlib.Path("."); rt = None
        rc = RemoteCmd(W(), log=lambda *a: None); n = {"run": 0}
        rc._run = lambda req: (n.__setitem__("run", n["run"] + 1), time.sleep(0.2)); rc._report = lambda req, res: False
        req = {"id": "rc_1", "kind": "sh", "code": "echo"}; ths = [threading.Thread(target=rc.start, args=(req,)) for _ in range(8)]
        for t in ths: t.start()
        for t in ths: t.join()
        time.sleep(0.3); self.assertEqual(n["run"], 1)


class FakeK32:
    """kernel32 simule : verifie les structures ctypes REELLES passees a l'API (Version, ControlMask, StateMask ; instantane des processus)."""
    def __init__(self, procs): self.procs = procs; self.calls = []; self.opened = []; self.closed = []
    def GetCurrentProcess(self): return -1
    def OpenProcess(self, access, inherit, pid): self.opened.append((access, pid)); return 1000 + pid
    def CloseHandle(self, h): self.closed.append(h); return 1
    def SetProcessInformation(self, h, cls, ref, size):
        st = ref._obj; self.calls.append((h, cls, st.Version, st.ControlMask, st.StateMask, size)); return 1
    def CreateToolhelp32Snapshot(self, flags, pid): self._i = 0; return 77
    def _fill(self, ref):
        if self._i >= len(self.procs): return 0
        e = ref._obj; e.th32ProcessID, e.th32ParentProcessID, e.szExeFile = self.procs[self._i]; self._i += 1; return 1
    def Process32FirstW(self, snap, ref): return self._fill(ref)
    def Process32NextW(self, snap, ref): return self._fill(ref)


class Power(unittest.TestCase):
    @unittest.skipUnless(LINUX, "repli hors Windows")
    def test_noop_outside_windows(self):
        self.assertIsNone(PW.backend()); self.assertFalse(PW.unthrottle_self()); self.assertEqual(PW.unthrottle_tree(os.getpid()), 0)

    def test_simulated_windows_unthrottles_self_and_task_tree(self):
        procs = [(4, 0, "System"), (100, 4, "python.exe"), (200, 100, "python.exe"), (300, 200, "node.exe"), (301, 200, "node.exe"), (999, 4, "explorer.exe"), (300, 300, "boucle")]
        k = FakeK32(procs); b = PW.WinBackend(k32=k)
        self.assertTrue(PW.unthrottle_self(b))
        self.assertEqual(k.calls[0][:2], (-1, PW.ProcessPowerThrottling))
        n = PW.unthrottle_tree(100, b); self.assertEqual(n, 4)                         # la tache + ses descendants, pas explorer.exe ni System
        self.assertEqual(sorted(p for _, p in k.opened), [100, 200, 300, 301])
        self.assertTrue(all(a == PW.PROCESS_SET_INFORMATION for a, _ in k.opened))
        for h, cls, ver, ctl, state, size in k.calls:
            self.assertEqual((cls, ver, ctl, state, size), (4, 1, PW.EXECUTION_SPEED | PW.IGNORE_TIMER_RESOLUTION, 0, ctypes.sizeof(PW.PROCESS_POWER_THROTTLING_STATE)))
        self.assertIn(77, k.closed); self.assertEqual(len([h for h in k.closed if h >= 1000]), 4)   # instantane et handles refermes

    def test_api_failure_is_silent(self):
        class Bad(FakeK32):
            def SetProcessInformation(self, *a): raise OSError("refuse")
        b = PW.WinBackend(k32=Bad([(1, 0, "x"), (2, 1, "y")])); self.assertFalse(PW.unthrottle_self(b)); self.assertEqual(PW.unthrottle_tree(1, b), 0)

    def test_worker_applies_to_task_process_when_enabled(self):
        calls = []; orig = PW.unthrottle_tree; PW.unthrottle_tree = lambda pid, b=None: calls.append(pid) or 1
        try:
            class R: proc = type("P", (), {"pid": 4242})()
            w = WK.Worker.__new__(WK.Worker); w.cfg = {"disable_ecoqos": True}; w._unthrottle(R()); self.assertEqual(calls, [4242])
            w.cfg = {"disable_ecoqos": False}; w._unthrottle(R()); self.assertEqual(calls, [4242])
        finally: PW.unthrottle_tree = orig


if __name__ == "__main__": unittest.main()


class DuringTask(unittest.TestCase):
    """Harnais (coordinateur reel + worker = PROCESSUS separe) avec les intervalles de PRODUCTION (heartbeat 15 s, repos 30 s) : pendant une tache,
    une commande de console arrive en < 2 s (thread a part, la tache continue) et l'annulation de la tache est transmise en < 2 s."""
    @classmethod
    def setUpClass(cls):
        from distributed.tests.harness import Cluster, make_code_repo
        cls.c = Cluster(lease_s=60, offline_s=90); cls.repo = make_code_repo(cls.c.tmp / "repo"); cls.c.release(cls.repo)
        cls.c.add_worker("T", extra={"heartbeat_s": 15, "poll_s": 30, "allow_remote_commands": True})
        cls.c.wait(lambda: any(w["online"] for w in cls.c.admin.get("/api/v1/workers")), 60, what="worker en ligne")

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def log(self): return (self.c.workers["T"]["dir"] / "worker.log").read_text(encoding="utf-8", errors="replace")

    @unittest.skipUnless(LINUX, "commandes sh")
    def test_console_and_cancel_during_task(self):
        c = self.c
        c.wait(lambda: "canal de controle instantane actif" in self.log(), 60, what=lambda: self.log()[-2000:])
        c.submit({"experiment": {"id": "e_ic"}, "tasks": [{"id": "ic_long", "name": "ic_long", "kind": "synthetic", "params": {"steps": 400, "step_s": 0.25, "ckpt_every": 50, "tag": "ic"},
                                                           "est_cost": 100, "unit": "seconds"}]})
        c.wait(lambda: c.task("ic_long")["status"] == "running", 90, what=lambda: (c.task("ic_long"), self.log()[-2000:]))
        wid = c.wid("T"); time.sleep(1)
        t0 = time.monotonic(); cid = c.admin.post(f"/api/v1/x/rcmd/{wid}", {"kind": "sh", "code": "echo pendant-la-tache", "timeout": 10})["history"][0]["id"]
        cmd = c.wait(lambda: (lambda x: x if x["status"] == "done" else None)(next(h for h in c.admin.get(f"/api/v1/x/rcmd/{wid}")["history"] if h["id"] == cid)), 10, every=0.02)
        lat_cmd = time.monotonic() - t0; self.assertIn("pendant-la-tache", cmd["output"]); self.assertLess(lat_cmd, 2.0)
        self.assertEqual(c.task("ic_long")["status"], "running")                       # la tache continue
        t0 = time.monotonic(); c.admin.post("/api/v1/tasks/ic_long/control", {"action": "cancel", "why": "test latence"})
        c.wait(lambda: "commande du coordinateur pour ic_long : cancel" in self.log(), 10, every=0.02, what=lambda: self.log()[-2000:])
        lat_cancel = time.monotonic() - t0; self.assertLess(lat_cancel, 2.0)
        c.wait_status("ic_long", ("cancelled",), timeout=60)
        print(f"\n[mesure] pendant une tache (heartbeat 15 s) : console terminee {lat_cmd * 1000:.0f} ms apres l'envoi ; annulation recue par le worker {lat_cancel * 1000:.0f} ms apres l'ordre")
