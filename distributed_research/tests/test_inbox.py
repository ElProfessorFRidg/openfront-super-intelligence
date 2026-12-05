"""Boite de reception : curseur monotone, ACK idempotent, au moins une fois, atomicite resultat+evenement, redemarrage, fencing, deux consommateurs.
SQLite temporaire uniquement. Chaque test = defaut injecte + temoin."""
import os, pathlib, sqlite3, subprocess, sys, tempfile, textwrap, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed_research import contract as C
from distributed_research.inbox import Inbox, Conflict
from distributed_research.tests.test_contract import good_result, REQ_ART


def res(n, task="paired.0", attempt=1, lease=None, **over):
    return good_result(result_id=f"res_{n:08d}", task_id=task, attempt=attempt, lease_id=lease or f"l_{n:016x}", **over)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ofsi_inbox_"); self.path = os.path.join(self.d, "c.sqlite3"); self.ib = Inbox(self.path)


class Cursor(Base):
    def test_monotone_cursor_and_idempotent_ack(self):
        for i in range(5): self.ib.record_result(res(i, task=f"t{i}"), REQ_ART)
        ev = self.ib.fetch("claude"); seqs = [e["seq"] for e in ev]
        self.assertEqual(len(ev), 5); self.assertEqual(seqs, sorted(seqs)); self.assertTrue(all(e["type"] == "RESULT_READY" for e in ev))
        self.assertEqual(self.ib.ack("claude", seqs[1]), 0, "ACK hors ordre : le curseur ne saute pas le trou")
        self.assertEqual(self.ib.ack("claude", seqs[0]), seqs[1])
        self.assertEqual(self.ib.ack("claude", seqs[0]), seqs[1], "re-ACK : sans effet")
        self.assertEqual(self.ib.ack("claude", seqs[1]), seqs[1])
        self.assertEqual([e["seq"] for e in self.ib.fetch("claude")], seqs[2:])
        with self.assertRaises(ValueError): self.ib.ack("claude", 10**9)

    def test_lost_ack_redelivers(self):
        self.ib.record_result(res(1), REQ_ART); first = self.ib.fetch("svc")
        # ACK perdu (le consommateur plante avant d'acquitter) : la relecture renvoie le meme evenement (au moins une fois)
        self.assertEqual(self.ib.fetch("svc"), first)
        self.ib.ack("svc", first[0]["seq"]); self.assertEqual(self.ib.fetch("svc"), [])

    def test_two_consumers_independent_and_nothing_deleted(self):
        for i in range(3): self.ib.record_result(res(i, task=f"t{i}"), REQ_ART)
        a = self.ib.fetch("a"); [self.ib.ack("a", e["seq"]) for e in a]
        self.assertEqual(len(self.ib.fetch("b")), 3, "l'ACK d'un consommateur ne vole rien a l'autre")
        self.assertEqual(len(self.ib.fetch("a", after=0)), 3, "rejeu complet possible apres ACK (rien n'est efface)")

    def test_restart_catch_up(self):
        for i in range(3): self.ib.record_result(res(i, task=f"t{i}"), REQ_ART)
        e = self.ib.fetch("c"); self.ib.ack("c", e[0]["seq"]); self.ib.db.close()
        ib2 = Inbox(self.path)                                                  # coordinateur ou consommateur redemarre
        self.assertEqual([x["seq"] for x in ib2.fetch("c")], [x["seq"] for x in e[1:]])
        ib2.record_result(res(9, task="t9"), REQ_ART); self.assertEqual(len(ib2.fetch("c")), 3)

    def test_unrelated_coordinator_events_are_skipped_by_cursor(self):
        self.ib.record_result(res(1, task="a"), REQ_ART)
        self.ib.db.execute("INSERT INTO events(t,type,severity,data) VALUES(0,'task_started','info','{}')")    # evenement ordinaire du coordinateur
        self.ib.record_result(res(2, task="b"), REQ_ART)
        ev = self.ib.fetch("x"); self.assertEqual(len(ev), 2)
        self.ib.ack("x", ev[0]["seq"]); self.assertEqual(self.ib.ack("x", ev[1]["seq"]), ev[1]["seq"], "un trou de seq hors boite ne bloque pas le curseur")


class Results(Base):
    def test_idempotent_replay_and_conflict(self):
        r = res(1); a = self.ib.record_result(r, REQ_ART); b = self.ib.record_result(r, REQ_ART)
        self.assertTrue(b["replay"]); self.assertEqual(a["event_seq"], b["event_seq"]); self.assertEqual(len(self.ib.fetch("x")), 1)
        other = res(1, task="paired.0"); other["metrics"] = {"n": 99}; other = C.seal_result({k: v for k, v in other.items() if k != "digest"})
        with self.assertRaises(Conflict): self.ib.record_result(other, REQ_ART)                  # meme result_id, autre contenu : refuse
        twin = res(2, lease=r["lease_id"])                                                       # meme tache/tentative/bail, autre result_id
        with self.assertRaises(Conflict): self.ib.record_result(twin, REQ_ART)

    def test_one_canonical_late_duplicate_kept_for_audit(self):
        self.ib.record_result(res(1, attempt=2), REQ_ART)
        late = self.ib.record_result(res(2, attempt=1), REQ_ART)
        self.assertFalse(late["canonical"]); self.assertEqual(self.ib.canonical_result("paired.0")["result_id"], "res_00000001")
        self.assertEqual([e["type"] for e in self.ib.fetch("x")], ["RESULT_READY", "RESULT_LATE_DUPLICATE"])
        self.assertIsNotNone(self.ib.result("res_00000002"), "resultat tardif archive pour audit")

    def test_fencing_stale_attempt_same_machine_never_canonical(self):
        # defaut injecte : tentative 1 (ancien bail, MEME machine) arrive alors que la tentative 2 est active
        r = self.ib.record_result(res(1, attempt=1), REQ_ART, active_attempt=2)
        self.assertFalse(r["canonical"]); self.assertIsNone(self.ib.canonical_result("paired.0"))
        ok = self.ib.record_result(res(2, attempt=2), REQ_ART, active_attempt=2)                 # temoin : la tentative active devient canonique
        self.assertTrue(ok["canonical"])

    def test_incomplete_results_never_ready(self):
        trunc = res(1, task="a", truncated=True)
        nan = res(2, task="b"); nan["metrics"]["p"] = float("nan")
        miss = res(3, task="c"); miss["artifacts"] = miss["artifacts"][:1]; miss = C.seal_result({k: v for k, v in miss.items() if k != "digest"})
        part = res(4, task="d", seeds={"expected": [1, 2, 3], "completed": [1, 2]}, counters={"units_expected": 6, "units_done": 4})
        out = {k: self.ib.record_result(v, REQ_ART) for k, v in (("trunc", trunc), ("nan", nan), ("miss", miss), ("part", part))}
        self.assertTrue(all(not o["canonical"] for o in out.values()), out)
        types = [e["type"] for e in self.ib.fetch("x")]
        self.assertNotIn("RESULT_READY", types); self.assertIn("RESULT_PARTIAL", types); self.assertIn("FAILED", types)
        self.ib.record_result(res(5, task="e"), REQ_ART); self.assertEqual(self.ib.fetch("x")[-1]["type"], "RESULT_READY")     # temoin

    def test_atomic_result_and_event_on_injected_crash(self):
        def boom(stage):
            if stage == "after_event_insert": raise RuntimeError("panne injectee en plein commit")
        ib = Inbox(self.path, hook=boom)
        with self.assertRaises(RuntimeError): ib.record_result(res(1), REQ_ART)
        self.assertIsNone(self.ib.result("res_00000001")); self.assertEqual(self.ib.fetch("x"), []); self.assertIsNone(self.ib.canonical_result("paired.0"))
        self.assertTrue(self.ib.record_result(res(1), REQ_ART)["canonical"])                   # temoin : le renvoi passe, une seule fois

    def test_process_killed_mid_transaction(self):
        """Processus tue (os._exit) entre l'insertion du resultat et celle de l'evenement : apres redemarrage, ni l'un ni l'autre n'existe."""
        script = textwrap.dedent(f"""
            import os, sys; sys.path.insert(0, {str(ROOT)!r})
            from distributed_research.inbox import Inbox
            from distributed_research.tests.test_inbox import res
            from distributed_research.tests.test_contract import REQ_ART
            ib = Inbox({self.path!r}, hook=lambda s: os._exit(9) if s == "after_result_insert" else None)
            ib.record_result(res(1), REQ_ART)
        """)
        p = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 9, p.stderr)
        ib = Inbox(self.path)
        self.assertIsNone(ib.result("res_00000001")); self.assertEqual(ib.fetch("x"), [])
        self.assertTrue(ib.record_result(res(1), REQ_ART)["canonical"]); self.assertEqual(len(ib.fetch("x")), 1)


class OnCoordinatorSchema(unittest.TestCase):
    """La boite se greffe sur la base du coordinateur (meme table events). Saute si le code du coordinateur n'est pas fourni (OFSI_COORD_SRC)."""
    def test_reuses_store_events_table(self):
        src = os.environ.get("OFSI_COORD_SRC")
        if not src or not pathlib.Path(src, "distributed/coordinator/store.py").exists(): self.skipTest("OFSI_COORD_SRC absent")
        sys.path.insert(0, src); os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0")
        from distributed.coordinator.store import Store
        d = tempfile.mkdtemp(prefix="ofsi_inbox_store_"); s = Store(d)
        with s.tx() as db: s.event(db, "task_created", task="x")
        with s.lock:
            ib = Inbox(s.db); r = ib.record_result(res(1), REQ_ART)
        ev = s.q("SELECT seq,type FROM events ORDER BY seq")
        self.assertEqual([e["type"] for e in ev], ["task_created", "research.RESULT_READY"]); self.assertEqual(ev[-1]["seq"], r["event_seq"])
        self.assertEqual(len(ib.fetch("claude")), 1)


if __name__ == "__main__":
    unittest.main()
