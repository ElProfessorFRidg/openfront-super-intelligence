"""Tests de chaos du coordinateur distribue (STR-077C/F), EN PROCESSUS, sur SQLite temporaire : aucun reseau, aucun moteur, aucun jeton reel.

Le coordinateur n'est pas dans cette branche : fournir une copie exportee (sans fusion) de la branche qui le contient :
    distributed_research/scripts/export_coordinator.sh origin/plan/worker-manager-v2 /chemin/copie
    OFSI_COORD_SRC=/chemin/copie python -m pytest -q distributed_research/tests/test_coordinator_chaos.py
Sans OFSI_COORD_SRC, tout le module est saute.

Convention : chaque test = defaut injecte + temoin. Les defauts AVERES sont marques `known_bug(Bn)` : ils affirment le contrat VOULU (077C),
echouent donc sur le code actuel et apparaissent en « xfail » ; un « XPASS » (succes inattendu) fait echouer la suite. Avec le correctif
(distributed_research/patches/) applique et OFSI_COORD_PATCHED=1, ils s'executent normalement et doivent passer."""
import json, os, pathlib, subprocess, sys, tempfile, textwrap, time, unittest

SRC = os.environ.get("OFSI_COORD_SRC", "")
PATCHED = os.environ.get("OFSI_COORD_PATCHED") == "1"
if not SRC or not pathlib.Path(SRC, "distributed/coordinator/planner.py").exists():
    raise unittest.SkipTest("OFSI_COORD_SRC absent : copie du coordinateur non fournie")
sys.path.insert(0, SRC); os.environ["OFSI_MIN_FREE_DISK_GB"] = "0"
from distributed.coordinator.server import App                 # noqa: E402
from distributed.coordinator.store import L                    # noqa: E402

WORKER_HW = {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True}


def known_bug(bid):
    def deco(f):
        f.known_bug = bid
        return f if PATCHED else unittest.expectedFailure(f)
    return deco


class Coord(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ofsi_chaos_"); self.app = App(self.dir, ""); self.s, self.p = self.app.store, self.app.planner
        self.s.add_version({"version": "abc1234", "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status="approved")

    def tearDown(self):
        try: self.s.db.close()
        except Exception: pass

    # ------------------------------------------------------------------ outils
    def worker(self, name="pc", agent="1.9", limits=None):
        tok = self.s.create_enroll(name); wid, _ = self.s.enroll(tok, name, dict(WORKER_HW))
        with self.s.tx() as db: db.execute("UPDATE workers SET agent=?, limits=? WHERE id=?", (agent, json.dumps(limits or {}), wid))
        return wid

    def submit(self, *tasks, eid="e"):
        return self.p.submit({"experiment": {"id": eid}, "tasks": [{"kind": "synthetic", "params": {}, **t} for t in tasks]})

    def claim(self, wid, expect=None):
        c = self.p.claim(wid); self.assertTrue(c.get("task"), c)
        if expect: self.assertEqual(c["task"]["id"], expect)
        self.p.heartbeat(wid, {"task_id": c["task"]["id"], "lease_id": c["task"]["lease_id"]}); return c["task"]

    def expire(self, tid):
        with self.s.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id=?", (tid,))
        return self.p.sweep()

    def done(self, wid, task, rid, outcome="succeeded", **body):
        return self.p.complete(wid, {"task_id": task["id"], "lease_id": task["lease_id"], "result_id": rid, "outcome": outcome, **body})

    def row(self, tid): return self.s.q1("SELECT * FROM tasks WHERE id=?", (tid,))
    def n(self, sql, args=()): return self.s.q1(sql, args)["n"]


# ====================================================================================================== (a) fencing
class Fencing(Coord):
    def test_witness_other_worker_stale_result_rejected(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "T"})
        t1 = self.claim(a, "T"); self.expire("T"); t2 = self.claim(b, "T")
        r = self.done(a, t1, "r_old", result={"summary": "ANCIEN"})
        self.assertFalse(r["accepted"]); self.assertEqual(self.row("T")["status"], "running")
        self.assertTrue(self.done(b, t2, "r_new", result={"summary": "NOUVEAU"})["accepted"])
        self.assertEqual(L(self.row("T")["result"])["summary"], "NOUVEAU")

    @known_bug("B1")
    def test_same_worker_stale_lease_must_not_close_newer_attempt(self):
        """Defaut : bail L1 expire, la MEME machine recoit la tache (bail L2, tentative 2), puis le resultat de L1 arrive (outbox, multi-slots,
        reseau). Code actuel : planner.complete -> branche `else` -> _finish_success avec le resultat de la tentative 1."""
        a = self.worker("A"); self.submit({"id": "T"})
        t1 = self.claim(a, "T"); self.expire("T"); t2 = self.claim(a, "T")
        self.assertNotEqual(t1["lease_id"], t2["lease_id"]); self.assertEqual(t2["attempt"], 2)
        r = self.done(a, t1, "r_old", result={"summary": "ANCIEN"})
        self.assertFalse(r.get("accepted"), r)
        self.assertEqual(self.row("T")["status"], "running", "la tentative active (L2) doit rester ouverte")
        self.assertNotIn("task_command", self.p.heartbeat(a, {"task_id": "T", "lease_id": t2["lease_id"]}), "L2 ne doit pas etre avortee")

    def test_witness_late_result_kept_when_nobody_holds_task(self):
        a = self.worker("A"); self.submit({"id": "T"}); t1 = self.claim(a, "T"); self.expire("T")
        self.assertEqual(self.row("T")["status"], "ready")
        r = self.done(a, t1, "r_late", result={"summary": "x"})                # choix documente : calcul deja paye, aucune tentative concurrente
        self.assertTrue(r["accepted"]); self.assertTrue(r.get("late")); self.assertEqual(self.row("T")["status"], "succeeded")


# ====================================================================================================== (b) resultats incomplets
class Validation(Coord):
    def test_witness_complete_result_succeeds(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        self.assertTrue(self.done(a, t, "r1", result={"summary": "ok", "n": 3})["accepted"]); self.assertEqual(self.row("T")["status"], "succeeded")

    @known_bug("B2")
    def test_truncated_result_must_not_succeed(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        self.done(a, t, "r1", result={"summary": "gros", "per_game": ["x" * 100] * 6000})          # > 512 Kio
        row = self.row("T")
        self.assertNotEqual(row["status"], "succeeded", "resultat tronque marque succes (077C)")
        self.assertEqual(row["error_class"], "data"); self.assertEqual(row["attention"], 1)          # pas de reprise aveugle : decision humaine

    @known_bug("B3")
    def test_nan_result_must_not_succeed(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        self.done(a, t, "r1", result={"summary": "x", "winrate": float("nan")})
        self.assertNotEqual(self.row("T")["status"], "succeeded", "resultat NaN marque succes (077C)")

    @known_bug("B4")
    def test_required_artifact_missing_must_not_succeed(self):
        """Le coordinateur n'a aucune notion d'artefact obligatoire : une tache `script` dont la sortie attendue n'existe pas (glob vide, runners.py
        Script.artifacts) ou un artefact non confirme finit `succeeded`. Contrat propose : req.required_artifacts = [{kind, min_count}]."""
        a = self.worker(); self.submit({"id": "T", "req": {"required_artifacts": [{"kind": "eval", "min_count": 2}]}}); t = self.claim(a)
        self.done(a, t, "r1", result={"summary": "ok"}, artifacts=[{"sha": "e" * 64, "kind": "eval", "name": "eval_a.json", "size": 3}])   # 1 seul, non confirme
        self.assertNotEqual(self.row("T")["status"], "succeeded")

    @known_bug("B2b")
    def test_generic_aggregate_must_not_count_truncated_shard_as_complete(self):
        a = self.worker(); self.submit({"id": "S1", "params": {"compare_key": "k", "i": 1}}, {"id": "S2", "params": {"compare_key": "k", "i": 2}})
        with self.s.tx() as db: db.execute("UPDATE tasks SET kind='paired_eval'")
        for rid, big in (("r1", True), ("r2", False)):
            t = self.claim(a)
            res = {"n": 108, "a_wins": 3, "b_wins": 9, "b_only": 7, "a_only": 1, **({"per_game": ["x" * 100] * 6000} if big else {})}
            self.done(a, t, rid, result=res)
        g = self.app.aggregate("e")["k"]
        self.assertFalse(g["complete"] and g["n"] < 2 * 108, f"agregat declare complet avec {g['n']} parties au lieu de 216 : {g}")

    def test_witness_unconfirmed_checkpoint_not_retained(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        self.done(a, t, "r1", result={"summary": "ok"}, checkpoint_sha="9" * 64)
        self.assertEqual(self.row("T")["checkpoint_sha"], ""); self.assertEqual(self.n("SELECT COUNT(*) n FROM events WHERE type='checkpoint_unconfirmed'"), 1)


# ====================================================================================================== (c) ordre, ACK, redemarrage, graines, tentatives, annulation
class Ordering(Coord):
    def test_witness_reverse_order_two_workers_single_canonical(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "T"})
        t1 = self.claim(a, "T"); self.expire("T"); t2 = self.claim(b, "T")
        self.assertTrue(self.done(b, t2, "r_new", result={"summary": "NOUVEAU"})["accepted"])       # la tentative recente finit d'abord
        self.assertFalse(self.done(a, t1, "r_old", result={"summary": "ANCIEN"})["accepted"])      # puis l'ancienne : ignoree
        self.assertEqual(L(self.row("T")["result"])["summary"], "NOUVEAU")
        self.assertEqual(self.n("SELECT COUNT(*) n FROM events WHERE type='task_succeeded'"), 1)

    def test_witness_lost_ack_replay_has_single_effect(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        r1 = self.done(a, t, "r1", result={"summary": "ok"}); r2 = self.done(a, t, "r1", result={"summary": "ok"})     # reponse HTTP perdue -> renvoi
        self.assertTrue(r2.get("idempotent_replay")); self.assertEqual(r1["accepted"], r2["accepted"])
        self.assertEqual(self.n("SELECT COUNT(*) n FROM results"), 1); self.assertEqual(self.n("SELECT COUNT(*) n FROM events WHERE type='task_succeeded'"), 1)
        self.assertEqual(self.n("SELECT COUNT(*) n FROM publish"), 1)

    @known_bug("B6")
    def test_result_id_reused_with_other_task_must_not_be_acknowledged(self):
        """Idempotence liee au seul result_id : un result_id deja vu pour une AUTRE tache/bail renvoie l'ancienne reponse (accepted=True) ;
        le worker efface son outbox alors que la tache B n'est jamais close. Contrat : idempotence sur (result_id, task, lease, digest)."""
        a = self.worker(); self.submit({"id": "A", "params": {"x": 1}}, {"id": "B", "params": {"x": 2}})
        ta = self.claim(a); self.done(a, ta, "r_same", result={"v": 1}); tb = self.claim(a)
        try: r = self.done(a, tb, "r_same", result={"v": 2})
        except ValueError: r = {"accepted": False, "refused": True}
        self.assertFalse(r.get("accepted") and r.get("idempotent_replay"), r)

    def test_witness_exception_mid_commit_rolls_back(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        orig = self.p._rules
        def boom(*a_, **k): raise RuntimeError("panne injectee apres _finish_success")
        self.p._rules = boom
        with self.assertRaises(RuntimeError): self.done(a, t, "r1", result={"summary": "ok"})
        self.p._rules = orig
        self.assertEqual(self.row("T")["status"], "running"); self.assertEqual(self.n("SELECT COUNT(*) n FROM results"), 0); self.assertEqual(self.n("SELECT COUNT(*) n FROM publish"), 0)
        self.assertTrue(self.done(a, t, "r1", result={"summary": "ok"})["accepted"]); self.assertEqual(self.row("T")["status"], "succeeded")

    def test_witness_process_killed_mid_commit(self):
        """Coordinateur tue (os._exit) en pleine transaction de fin (apres UPDATE tasks, avant INSERT results) : apres redemarrage, rien n'est
        a moitie ecrit ; le renvoi du worker (meme result_id) est accepte une seule fois."""
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a)
        script = textwrap.dedent(f"""
            import os, sys; sys.path.insert(0, {SRC!r}); os.environ["OFSI_MIN_FREE_DISK_GB"] = "0"
            from distributed.coordinator.server import App
            app = App({self.dir!r}, "")
            app.planner._publish_task = lambda *a, **k: os._exit(9)
            app.planner.complete({a!r}, {{"task_id": "T", "lease_id": {t["lease_id"]!r}, "result_id": "r1", "outcome": "succeeded", "result": {{"summary": "ok"}}}})
        """)
        p = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 9, p.stderr[-2000:])
        self.assertEqual(self.row("T")["status"], "running"); self.assertEqual(self.n("SELECT COUNT(*) n FROM results"), 0)
        r = self.done(a, t, "r1", result={"summary": "ok"}); self.assertTrue(r["accepted"]); self.assertFalse(r.get("idempotent_replay"))
        self.assertEqual(self.n("SELECT COUNT(*) n FROM results"), 1); self.assertEqual(self.n("SELECT COUNT(*) n FROM events WHERE type='task_succeeded'"), 1)


class Seeds(Coord):
    def test_witness_identical_task_deduplicated(self):
        self.submit({"id": "A", "kind": "synthetic", "params": {"seed0": 80000000}})
        out = self.submit({"kind": "synthetic", "params": {"seed0": 80000000}})
        self.assertEqual(out["duplicates"], ["A"]); self.assertEqual(out["created"], [])

    def test_gap_overlapping_seed_shards_accepted_outside_campaigns(self):
        """CONSTAT (pas un bug du contrat actuel) : hors ext_campaigns, aucune reservation de graines ; deux shards dont les blocs se recouvrent
        sont acceptes. La disjonction n'est garantie que par ext_campaigns.validate (blocs calcules) et par contract.validate_request (propose)."""
        out = self.submit({"id": "S1", "params": {"seed0": 80000000, "per": 18}}, {"id": "S2", "params": {"seed0": 80000009, "per": 18}})
        self.assertEqual(sorted(out["created"]), ["S1", "S2"])

    def test_gap_paired_eval_runner_silently_drops_missing_and_duplicate_specs(self):
        """CONSTAT runner (runners.Eval.result) : n = intersection des _id ; un _id duplique est ecrase (dict). Aucune liste de specs manquantes."""
        from distributed.worker import runners
        d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_eval_"))
        fa, fb = d / "a.json", d / "b.json"
        fa.write_text(json.dumps({"parties": [{"cfg": {"_id": i}, "win": i % 2 == 0} for i in (1, 2, 3, 4)]}))
        fb.write_text(json.dumps({"parties": [{"cfg": {"_id": i}, "win": True} for i in (1, 2, 3, 3)]}))     # 4 manquant, 3 duplique
        r = runners.Eval.__new__(runners.Eval); r.t = {"kind": "paired_eval", "params": {}}; r.outs = [("agent_a", fa), ("agent_b", fb)]
        res = r.result()
        self.assertEqual(res["n"], 3); self.assertNotIn("missing", res); self.assertNotIn("duplicates", res)


class Attempts(Coord):
    def test_witness_lease_expiry_limit_is_max_plus_two(self):
        a = self.worker(); self.submit({"id": "T", "max_attempts": 1})
        states = []
        for _ in range(3):
            self.claim(a, "T"); self.expire("T"); states.append(self.row("T")["status"])
        self.assertEqual(states, ["ready", "ready", "failed"])

    def test_witness_deterministic_failure_limit(self):
        a = self.worker(); self.submit({"id": "T", "max_attempts": 2})
        t = self.claim(a); self.done(a, t, "f1", "failed", error="ValueError boom", exit_code=1)
        with self.s.tx() as db: db.execute("UPDATE tasks SET not_before=0 WHERE id='T'")        # sauter le backoff
        t = self.claim(a); self.done(a, t, "f2", "failed", error="ValueError boom", exit_code=1)
        self.assertEqual(self.row("T")["status"], "failed"); self.assertEqual(self.row("T")["attention"], 1)

    @known_bug("B5")
    def test_restart_loop_must_respect_attempt_limit(self):
        """Une tache qui fait redemarrer la machine (hello restarted=True) est remise en file SANS limite : worker_restarted incremente attempts
        mais ne le compare jamais a max_attempts (sweep, lui, plafonne a max+2)."""
        a = self.worker(); self.submit({"id": "T", "max_attempts": 2})
        for _ in range(8):
            c = self.p.claim(a)
            if not c.get("task"): break
            self.p.worker_restarted(a)
        row = self.row("T"); self.assertIn(row["status"], ("failed", "blocked"), dict(status=row["status"], attempts=row["attempts"]))


class CancelVsFailure(Coord):
    def test_witness_cancel_then_lease_expiry_is_cancelled(self):
        a = self.worker(); self.submit({"id": "T"}); self.claim(a); self.p.control_task("T", "cancel", why="proprietaire")
        self.expire("T"); self.assertEqual(self.row("T")["status"], "cancelled")

    def test_witness_cancel_then_machine_restart_is_cancelled(self):
        a = self.worker(); self.submit({"id": "T"}); self.claim(a); self.p.control_task("T", "cancel", why="proprietaire")
        self.p.worker_restarted(a); self.assertEqual(self.row("T")["status"], "cancelled")

    def test_witness_suspend_then_lease_expiry_is_suspended(self):
        a = self.worker(); self.submit({"id": "T"}); self.claim(a); self.p.control_task("T", "suspend")
        self.expire("T"); self.assertEqual(self.row("T")["status"], "suspended")

    @known_bug("B7")
    def test_failure_report_must_not_override_pending_cancel(self):
        """Annulation demandee, puis le worker rapporte `failed` (exception pendant l'arret, agent ancien) : _finish_failure efface control et
        remet la tache en file -> elle repart malgre l'annulation (annulation confondue avec panne)."""
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a); self.p.control_task("T", "cancel", why="proprietaire")
        self.done(a, t, "f1", "failed", error="RuntimeError pendant l'arret", exit_code=1)
        self.assertEqual(self.row("T")["status"], "cancelled")

    @known_bug("B7b")
    def test_failure_report_must_not_override_pending_suspend(self):
        a = self.worker(); self.submit({"id": "T"}); t = self.claim(a); self.p.control_task("T", "suspend")
        self.done(a, t, "f1", "failed", error="RuntimeError pendant l'arret", exit_code=1)
        self.assertEqual(self.row("T")["status"], "suspended")


if __name__ == "__main__":
    unittest.main()
