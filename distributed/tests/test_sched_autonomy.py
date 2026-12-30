"""Ordonnanceur autonome : contraintes de placement, epinglage expirant, paquets apparies, mode auto par defaut, pause, budget et annulation (undo).
EN PROCESSUS, sur SQLite temporaire : aucun reseau, aucun moteur, aucun jeton reel. Les « machines » sont des lignes de la table `workers` ; le temps est simule en
reculant `last_seen` (le planificateur lit l'horloge reelle)."""
import json, os, tempfile, time, unittest

os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0")
from distributed.coordinator.server import App
from distributed.coordinator import pilot, constraints as C, manual
from distributed.coordinator.store import L

CPU_HW = {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True}
GPU_HW = {**CPU_HW, "cuda": True, "gpus": [{"name": "RTX", "vram_gb": 8}]}
MIN = 60


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ofsi_sched_"); self.app = App(self.dir, ""); self.s, self.p = self.app.store, self.app.planner
        self.vn = 0; self.version()

    def tearDown(self):
        try: self.s.db.close()
        except Exception: pass

    # ---- outils
    def version(self, status="approved"):
        self.vn += 1; vid = f"v{self.vn:07d}"
        self.s.add_version({"version": vid, "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status=status)
        with self.s.tx() as db: db.execute("UPDATE versions SET created=? WHERE id=?", (time.time() + self.vn, vid))     # ordre de creation deterministe
        return vid

    def worker(self, name, hw=None, limits=None, agent="3.4"):
        tok = self.s.create_enroll(name); wid, _ = self.s.enroll(tok, name, dict(hw or CPU_HW))
        with self.s.tx() as db: db.execute("UPDATE workers SET agent=?, limits=? WHERE id=?", (agent, json.dumps(limits or {}), wid))
        return wid

    def lose(self, wid, minutes):
        with self.s.tx() as db: db.execute("UPDATE workers SET online=0, last_seen=? WHERE id=?", (time.time() - minutes * MIN, wid))

    def alive(self, wid):
        with self.s.tx() as db: db.execute("UPDATE workers SET online=1, last_seen=? WHERE id=?", (time.time(), wid))

    def submit(self, *tasks, eid="e", prio=0):
        return self.p.submit({"experiment": {"id": eid, "priority": prio}, "tasks": [{"kind": "synthetic", "params": {"i": t.get("id")}, **t} for t in tasks]})     # params uniques : pas de deduplication

    def claim(self, wid):
        c = self.p.claim(wid)
        if c.get("task"): self.p.heartbeat(wid, {"task_id": c["task"]["id"], "lease_id": c["task"]["lease_id"]})
        return c

    def got(self, wid):
        c = self.claim(wid); return c["task"]["id"] if c.get("task") else None

    def status(self, tid): return self.s.q1("SELECT status FROM tasks WHERE id=?", (tid,))["status"]

    def placement(self, tid): return L(self.s.q1("SELECT placement FROM tasks WHERE id=?", (tid,))["placement"], {})

    def tick(self): return pilot.tick(self.app)

    def decisions(self, kind=None):
        return [d for d in self.s.q("SELECT * FROM decisions ORDER BY id") if kind is None or d["kind"] == kind]

    def done(self, wid, c, rid="r1"):
        return self.p.complete(wid, {"task_id": c["task"]["id"], "lease_id": c["task"]["lease_id"], "result_id": rid, "outcome": "succeeded", "result": {"summary": "ok"}})


class ConstraintSchema(Base):
    def test_legacy_shape_unchanged(self):
        self.assertEqual(manual.placement(None), {"workers": [], "best": False})
        self.assertEqual(manual.placement({"workers": ["w_a"], "best": True}), {"workers": ["w_a"], "best": True})
        self.assertEqual(manual.placement({}), {"workers": [], "best": False})

    def test_new_keys_validated(self):
        p = manual.placement({"group": "p1", "classes": ["gpu"], "avoid": ["w_x"], "sticky": True})
        self.assertEqual((p["group"], p["classes"], p["avoid"], p["sticky"]), ("p1", ["gpu"], ["w_x"], True))
        for bad in ({"group": "a b"}, {"same_machine": True}, {"classes": []}, {"classes": ["GPU!"]}, {"avoid": "w"}, {"pin_released": {"t": 1}},
                    {"workers": ["w_a"], "avoid": ["w_a"]}, {"workers": ["w_a"], "allow": ["w_b"]}, {"pin_timeout_s": 5}, {"zzz": 1}):
            with self.assertRaises(ValueError, msg=str(bad)): manual.placement(bad)

    def test_unknown_pinned_machine_refused(self):
        with self.assertRaises(ValueError): self.submit({"id": "t", "placement": {"workers": ["w_nope"]}})

    def test_fingerprint_unchanged_without_constraints(self):
        a = self.submit({"id": "t1", "params": {"x": 1}}, eid="e1"); b = self.submit({"id": "t2", "params": {"x": 1}}, eid="e1")
        self.assertEqual(len(b["duplicates"]), 1, "tache identique sans contrainte : toujours dedupliquee")
        c = self.submit({"id": "t3", "params": {"x": 1}, "placement": {"classes": ["cpu"]}}, eid="e1")
        self.assertEqual(c["created"], ["t3"], "une contrainte change l'identite de la tache")


class AutoByDefault(Base):
    def test_default_mode_is_auto(self):
        cfg = pilot.get_config(self.s)
        self.assertEqual((cfg["mode"], cfg["paused"], cfg["pin_timeout_s"]), ("auto", False, 1800))

    def test_dry_remains_available_and_applies_nothing(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}})
        self.lose(a, 45); pilot.set_config(self.s, mode="dry"); r = self.tick()
        self.assertEqual(r["applied"], 0); self.assertTrue(self.decisions("release_pin"))
        self.assertFalse(self.decisions("release_pin")[0]["applied"]); self.assertIsNone(self.got(b))
        self.assertIn("[dry-run", self.decisions("release_pin")[0]["reason"])

    def test_global_pause_blocks_auto(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}})
        self.lose(a, 45); pilot.set_config(self.s, paused=True); r = self.tick()
        self.assertEqual(r["applied"], 0); self.assertIsNone(self.got(b))
        pilot.set_config(self.s, paused=False); self.assertEqual(self.tick()["applied"], 1)
        self.assertEqual(self.got(b), "t")

    def test_hourly_budget_respected(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}})
        self.lose(a, 45); pilot.set_config(self.s, budget_per_h=0); self.assertEqual(self.tick()["applied"], 0)
        self.assertIn("budget épuisé", self.decisions("release_pin")[0]["reason"])

    def test_off_records_nothing(self):
        pilot.set_config(self.s, mode="off"); self.assertEqual(self.tick(), {"mode": "off", "observations": 0})


class PinExpiry(Base):
    def test_pinned_machine_offline_since_T_redistributes(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}})
        self.assertIsNone(self.got(b), "epinglage actif : B n'y touche pas")
        self.lose(a, 29); self.assertEqual(self.tick()["applied"], 0); self.assertIsNone(self.got(b), "29 min < 30 min : toujours epingle")
        self.lose(a, 31); r = self.tick(); self.assertEqual(r["applied"], 1)
        d = self.decisions("release_pin")[0]; self.assertTrue(d["applied"]); self.assertEqual(d["mode"], "auto")
        self.assertTrue(self.placement("t").get("pin_released")); self.assertEqual(self.placement("t")["workers"], [a], "l'ancien epinglage reste lisible (trace)")
        self.assertEqual(self.got(b), "t", "redistribuee sur B")
        ev = [e for e in self.s.q("SELECT type FROM events") if e["type"] == "pin_released"]; self.assertEqual(len(ev), 1)

    def test_custom_timeout_per_task_and_global(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a], "pin_timeout_s": 600}})
        self.lose(a, 11); self.assertEqual(self.tick()["applied"], 1)
        c, d = self.worker("C"), self.worker("D"); self.submit({"id": "u", "placement": {"workers": [c]}}, eid="e2")
        pilot.set_config(self.s, pin_timeout_s=3600); self.lose(c, 45); self.assertEqual(self.tick()["applied"], 0, "T global = 60 min : 45 min ne suffit pas")

    def test_remaining_constraints_survive_release(self):
        a, b, g = self.worker("A"), self.worker("B"), self.worker("G", GPU_HW)
        self.submit({"id": "t", "placement": {"workers": [a], "classes": ["gpu"]}})
        self.lose(a, 45); self.assertEqual(self.tick()["applied"], 1)
        self.assertIsNone(self.got(b), "B n'est pas de classe gpu : contrainte conservee")
        self.assertEqual(self.got(g), "t")

    def test_no_alternative_raises_alert_and_keeps_pin(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a], "avoid": [b]}})
        self.lose(a, 45); r = self.tick(); self.assertEqual(r["applied"], 0)
        self.assertFalse(self.decisions("release_pin")); self.assertTrue(self.decisions("placement_unsatisfiable"))
        self.assertFalse(self.placement("t").get("pin_released"))
        att = [e for e in self.s.q("SELECT type, attention FROM events WHERE type='placement_unsatisfiable'")]; self.assertTrue(att and att[0]["attention"])
        self.assertIsNone(self.got(b), "jamais une contrainte cassee pour remplir une machine")

    def test_sched_view_lists_pins_and_groups(self):
        from distributed.coordinator import ext_sched
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}}, {"id": "g", "placement": {"group": "pk"}})
        self.assertEqual(self.got(b), "g"); self.lose(a, 40)
        v = ext_sched.route_get(self.app, {})[1]; self.assertEqual(v["groups"][0]["group"], "pk"); self.assertEqual(v["groups"][0]["worker"], b)
        p = v["pinned"][0]; self.assertEqual((p["task"], p["expired"], p["released"], p["machine_alive"]), ("t", True, False, False)); self.assertGreaterEqual(p["lost_s"], 2400)

    def test_undo_restores_pin(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}})
        self.lose(a, 45); self.tick(); did = self.decisions("release_pin")[0]
        pilot.undo(self.app, did["id"]); self.assertFalse(self.placement("t").get("pin_released")); self.assertEqual(self.placement("t")["workers"], [a])
        self.assertIsNone(self.got(b)); self.assertTrue(self.s.q1("SELECT undone FROM decisions WHERE id=?", (did["id"],))["undone"])

    def test_started_task_is_never_touched(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "t", "placement": {"workers": [a]}}); self.assertEqual(self.got(a), "t")
        self.lose(a, 45); self.tick(); self.assertFalse(self.decisions("release_pin"), "tache deja attribuee : le pilote ne lui retire pas son epinglage")

    def test_pin_online_but_busy_is_alerted_not_stolen_by_default(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "busy", "placement": {"workers": [a]}}, {"id": "t", "placement": {"workers": [a]}})
        self.assertEqual(self.got(a), "busy")
        with self.s.tx() as db: db.execute("UPDATE tasks SET updated=? WHERE id='t'", (time.time() - 700,))
        self.tick(); self.assertTrue(self.decisions("pinned_elsewhere")); self.assertFalse(self.decisions("steal_pin")); self.assertIsNone(self.got(b))

    def test_steal_after_opt_in(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "busy", "placement": {"workers": [a]}}, {"id": "t", "placement": {"workers": [a], "steal_after_s": 300}})
        self.assertEqual(self.got(a), "busy")
        with self.s.tx() as db: db.execute("UPDATE tasks SET updated=? WHERE id='t'", (time.time() - 400,))
        self.assertEqual(self.tick()["applied"], 1); self.assertTrue(self.decisions("steal_pin")[0]["applied"]); self.assertEqual(self.got(b), "t")


class PairedGroups(Base):
    def packet(self, name="p1", n=2, **extra):
        return self.submit(*[{"id": f"{name}_{'ab'[i]}", "params": {"arm": i}, "placement": {"group": name, **extra}} for i in range(n)])

    def test_packet_never_split_even_if_machine_idle(self):
        a, b = self.worker("A"), self.worker("B"); self.packet()
        self.assertEqual(self.got(a), "p1_a"); self.assertIsNone(self.got(b), "B est libre mais le 2e bras appartient a la machine du 1er")
        self.assertIsNone(self.s.q1("SELECT lease_worker FROM tasks WHERE id='p1_b'")["lease_worker"])

    def test_second_arm_runs_on_same_machine_after_first(self):
        a, b = self.worker("A"), self.worker("B"); self.packet()
        c = self.claim(a); self.done(a, c); self.assertEqual(self.got(b), None); self.assertEqual(self.got(a), "p1_b")

    def test_other_packets_fill_the_other_machine(self):
        a, b = self.worker("A"), self.worker("B"); self.packet("p1"); self.packet("p2")
        first = self.got(a); second = self.got(b)
        self.assertEqual((first, second), ("p1_a", "p2_a"), "chaque machine prend un paquet different : aucune machine inactive")

    def test_same_version_enforced(self):
        a, b = self.worker("A"), self.worker("B"); self.packet(); v_first = self.version()
        c = self.claim(a); self.assertEqual(c["version"]["version"], v_first, "latest = la plus recente approuvee")
        self.done(a, c); v_new = self.version(); c2 = self.claim(a)
        self.assertEqual(c2["version"]["version"], v_first, f"meme version pour les deux bras (la plus recente {v_new} est ignoree)")

    def test_same_version_but_not_machine(self):
        a, b = self.worker("A"), self.worker("B"); self.packet(same_machine=False)
        self.assertEqual(self.got(a), "p1_a"); self.assertEqual(self.got(b), "p1_b")

    def test_lost_machine_before_start_packet_released(self):
        a, b = self.worker("A"), self.worker("B"); self.packet()
        c = self.p.claim(a); self.assertTrue(c["task"])                      # bail pris, jamais de heartbeat : rien n'a commence
        self.lose(a, 45)
        with self.s.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id='p1_a'")
        self.p.sweep(); self.assertEqual(self.status("p1_a"), "ready")
        self.assertIsNone(self.got(b), "avant l'expiration le paquet reste lie a A")
        self.tick(); self.assertTrue(self.decisions("release_group")[0]["applied"])
        first = self.got(b); self.assertIn(first, ("p1_a", "p1_b")); self.assertIsNone(self.got(a))
        self.assertEqual({r["lease_worker"] for r in self.s.q("SELECT lease_worker FROM tasks WHERE id LIKE 'p1_%' AND lease_worker IS NOT NULL")}, {b})

    def test_started_member_never_replayed_elsewhere(self):
        a, b = self.worker("A"), self.worker("B"); self.packet()
        self.assertEqual(self.got(a), "p1_a")                                # heartbeat -> started
        self.lose(a, 45)
        with self.s.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id='p1_a'")
        self.p.sweep(); self.tick()
        self.assertFalse(self.decisions("release_group")); self.assertTrue(self.decisions("group_stranded"))
        self.assertIsNone(self.got(b), "la moitie faite n'est pas rejouee ailleurs, le paquet n'est pas separe")
        self.alive(a); self.assertIn(self.got(a), ("p1_a", "p1_b"), "au retour de A, le paquet continue sur A")

    def test_sticky_task(self):
        a, b = self.worker("A"), self.worker("B"); self.submit({"id": "s", "placement": {"sticky": True}})
        self.assertEqual(self.got(a), "s"); self.lose(a, 5)
        with self.s.tx() as db: db.execute("UPDATE tasks SET lease_expires=0 WHERE id='s'")
        self.p.sweep(); self.assertEqual(self.status("s"), "ready"); self.assertIsNone(self.got(b))


class Classes(Base):
    def test_classes_allow_avoid(self):
        a, b, g = self.worker("A"), self.worker("B"), self.worker("G", GPU_HW)
        self.submit({"id": "gpu_only", "placement": {"classes": ["gpu"]}}, {"id": "cpu_only", "placement": {"classes": ["cpu"]}}, {"id": "no_a", "placement": {"avoid": [a]}},
                    {"id": "only_b", "placement": {"allow": [b]}})
        self.assertEqual(self.got(g), "gpu_only")
        self.assertEqual(self.got(a), "cpu_only", "A : ni no_a (avoid), ni only_b (allow), ni gpu_only (classe)")
        self.assertIn(self.got(b), ("only_b", "no_a")); self.assertIn(self.got(b), (None, "only_b", "no_a"))
        self.assertNotEqual(self.s.q1("SELECT lease_worker FROM tasks WHERE id='only_b'")["lease_worker"], a)
        self.assertNotEqual(self.s.q1("SELECT lease_worker FROM tasks WHERE id='no_a'")["lease_worker"], a)

    def test_admin_tags_are_classes(self):
        from distributed.coordinator import ext_sched
        a, b = self.worker("A"), self.worker("B")
        self.assertEqual(ext_sched.route_tags(self.app, {"body": {"worker": b, "tags": ["cloud"]}})[1]["tags"], ["cloud"])
        with self.assertRaises(ValueError): ext_sched.route_tags(self.app, {"body": {"worker": b, "tags": ["Pas Valide!"]}})
        self.assertEqual(ext_sched.route_tags(self.app, {"body": {"worker": "w_nope", "tags": []}})[0], 404)
        info = ext_sched.route_get(self.app, {})[1]; self.assertIn("cloud", info["machines"][b]["classes"]); self.assertIn("cpu", info["machines"][a]["classes"])
        self.submit({"id": "t", "placement": {"classes": ["cloud"]}}); self.assertIsNone(self.got(a)); self.assertEqual(self.got(b), "t")


class Diagnosis(Base):
    def test_free_machine_with_compatible_ready_task_is_explained(self):
        """Cas reel du 21/12 : MSI avait 7 emplacements libres et 5 taches prêtes depuis 23-58 min ; cause = RAM libre locale (4 Go) < 6 Go demandes. Le pilote doit le DIRE."""
        a = self.worker("A", limits={"slots": 4, "min_free_ram_gb": 1.0}); self.submit({"id": "big", "req": {"cores": 1, "ram_gb": 6}})
        with self.s.tx() as db: db.execute("UPDATE workers SET live=? WHERE id=?", (json.dumps({"ram_avail_gb": 4.0}), a)); db.execute("UPDATE tasks SET updated=? WHERE id='big'", (time.time() - 400,))
        self.tick(); d = self.decisions("idle_compatible"); self.assertTrue(d); self.assertIn("RAM libre 4 Go", d[0]["reason"]); self.assertIn("garde mémoire", d[0]["reason"])
        self.assertFalse(self.s.q("SELECT 1 FROM events WHERE type='idle_compatible' AND attention=1"), "cause locale normale : decision visible, pas d'intervention demandee")
        with self.s.tx() as db: db.execute("UPDATE workers SET live='{}' WHERE id=?", (a,)); db.execute("DELETE FROM decisions")
        self.tick(); self.assertTrue(self.decisions("idle_compatible")); self.assertIn("cause inconnue", self.decisions("idle_compatible")[0]["reason"])
        self.assertTrue(self.s.q("SELECT 1 FROM events WHERE type='idle_compatible' AND attention=1"), "cause inconnue : intervention")

    def test_queue_wait_behind_busy_machines_is_not_called_stuck(self):
        a = self.worker("A"); self.submit({"id": "t1"}, {"id": "t2"}); self.assertTrue(self.got(a))
        with self.s.tx() as db: db.execute("UPDATE tasks SET updated=? WHERE id IN ('t1','t2')", (time.time() - 900,))
        self.tick(); self.assertFalse(self.decisions("stuck_ready"), "machine occupee mais compatible : file normale, pas « sans machine »")
        self.assertFalse(self.decisions("placement_unsatisfiable"))

    def test_fleet_outage_is_not_a_placement_problem(self):
        """Constate en production pendant la coupure du coordinateur (toutes les machines « hors ligne ») : pas d'alerte de contraintes quand AUCUNE machine n'est en ligne."""
        a = self.worker("A"); self.submit({"id": "t", "placement": {"classes": ["gpu"]}})
        with self.s.tx() as db: db.execute("UPDATE tasks SET updated=? WHERE id='t'", (time.time() - 700,)); db.execute("UPDATE workers SET online=0, last_seen=? WHERE id=?", (time.time() - 600, a))
        self.tick(); self.assertFalse(self.decisions("placement_unsatisfiable"))

    def test_ready_without_any_compatible_machine_is_flagged_after_10_min(self):
        a = self.worker("A"); self.submit({"id": "t", "placement": {"classes": ["gpu"]}})
        with self.s.tx() as db: db.execute("UPDATE tasks SET updated=? WHERE id='t'", (time.time() - 700,))
        self.tick(); self.assertTrue(self.decisions("stuck_ready")); self.assertTrue(self.decisions("placement_unsatisfiable"))
        self.assertIn("classe de machine requise : gpu", self.decisions("placement_unsatisfiable")[0]["reason"])


class NoIdleMachine(Base):
    def test_no_compatible_free_machine_while_ready_tasks_remain(self):
        """3 machines, taches de tous types : apres un tour de claims, aucune machine libre n'a de tache prete compatible."""
        a, b, g = self.worker("A"), self.worker("B"), self.worker("G", GPU_HW)
        tasks = [{"id": f"c{i}"} for i in range(4)] + [{"id": f"g{i}", "req": {"gpu": True}} for i in range(2)] + [{"id": "av", "placement": {"avoid": [a, b]}}, {"id": "pk", "placement": {"group": "pk"}}]
        self.submit(*tasks)
        for w in (a, b, g): self.claim(w)
        ready = self.s.q("SELECT * FROM tasks WHERE status='ready'")
        busy = {r["lease_worker"] for r in self.s.q("SELECT lease_worker FROM tasks WHERE status IN ('leased','running')")}
        self.assertEqual(busy, {a, b, g}, "chaque machine travaille")
        for t in ready:
            ok, _ = self.p.eligible_machines(t)
            self.assertTrue(set(ok) <= busy, f"{t['id']} : machine compatible libre alors que la tache est prete")

    def test_machine_gets_work_the_moment_a_slot_frees(self):
        a = self.worker("A"); self.submit({"id": "t1"}, {"id": "t2"})
        c = self.claim(a); self.assertIsNone(self.got(a)); self.done(a, c); self.assertEqual(self.got(a), "t2")



def setUpModule():       # les campagnes du depot ne doivent pas ajouter de taches dans les bases de ces tests
    import tempfile
    global _camp; from distributed.coordinator import ext_continuous as EC; _camp, EC.DIR = EC.DIR, tempfile.mkdtemp(prefix="ofsi_nocamp_")


def tearDownModule():
    from distributed.coordinator import ext_continuous as EC; EC.DIR = _camp


if __name__ == "__main__":
    unittest.main()
