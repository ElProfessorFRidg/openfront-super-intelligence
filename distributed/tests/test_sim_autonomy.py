"""Simulation a 3 machines, horloge VIRTUELLE (5 h simulees en quelques secondes) : une machine tombe a 1 h 00 et revient a 3 h 00.

Scenario (statuts seulement, aucune issue de partie) :
  A, B, C : trois machines a 1 emplacement ; une campagne continue (plafond), 4 paquets apparies (2 bras, meme machine et meme version), 4 taches EPINGLEES sur C (ancien mode).
  C tombe : ses baux expirent (tache remise en file), au bout de 30 min l'epinglage nominatif est leve et les 4 taches vont sur A/B ; le paquet deja COMMENCE sur C n'est ni separe ni
  rejoue ailleurs (alerte), et reprend sur C a son retour.
Invariants verifies A CHAQUE PAS : aucune machine en ligne et libre alors qu'une tache prete lui est compatible ; un paquet n'est jamais execute par deux machines ; le plafond est respecte."""
import json, os, pathlib, tempfile, unittest
from unittest import mock

os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0")
from distributed.coordinator.server import App
from distributed.coordinator import pilot, ext_continuous as EC
from distributed.coordinator.store import L

HW = {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True}
STEP = 30.0; DUR = 300.0          # un pas = 30 s virtuelles ; une tache dure 5 min
T0 = 1_800_000_000.0


class Clock:
    def __init__(self): self.t = T0
    def __call__(self): return self.t
    def tick(self, d=STEP): self.t += d


class Sim(unittest.TestCase):
    def setUp(self):
        self.clock = Clock(); self.patch = mock.patch("time.time", self.clock); self.patch.start()
        self.dir = tempfile.mkdtemp(prefix="ofsi_sim_"); self.camp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_sim_c_")); self._dir = EC.DIR; EC.DIR = self.camp
        self.app = App(self.dir, ""); self.s, self.p = self.app.store, self.app.planner
        self.s.add_version({"version": "v1", "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status="approved")
        self.w = {n: self.worker(n) for n in "ABC"}; self.ids = {v: k for k, v in self.w.items()}
        self.running = {}; self.ran = {}; self.groups = {}; self.violations = []; self.idle_steps = 0

    def tearDown(self):
        self.patch.stop(); EC.DIR = self._dir
        try: self.s.db.close()
        except Exception: pass

    def worker(self, name):
        tok = self.s.create_enroll(name); wid, _ = self.s.enroll(tok, name, dict(HW))
        with self.s.tx() as db: db.execute("UPDATE workers SET agent='3.4' WHERE id=?", (wid,))
        return wid

    # ---- une machine = une boucle claim / heartbeat / fin
    def machine_step(self, name):
        wid = self.w[name]; run = self.running.get(name)
        if run:
            r = self.p.heartbeat(wid, {"task_id": run["id"], "lease_id": run["lease"]})
            if r.get("task_command") == "abort": self.running.pop(name); run = None            # bail perdu (reattribuee ailleurs) : la machine abandonne
            elif self.clock.t - run["t0"] >= DUR:
                self.p.complete(wid, {"task_id": run["id"], "lease_id": run["lease"], "result_id": "r_" + run["lease"], "outcome": "succeeded", "result": {"summary": "ok"}, "elapsed_s": DUR})
                self.running.pop(name); run = None
        if not run:
            c = self.p.claim(wid); t = c.get("task")
            if t:
                self.running[name] = {"id": t["id"], "lease": t["lease_id"], "t0": self.clock.t}; self.p.heartbeat(wid, {"task_id": t["id"], "lease_id": t["lease_id"]})
                self.ran.setdefault(t["id"], []).append(name)

    def check_invariants(self, online):
        s = self.s; busy = {n for n in self.running}
        for t in s.q("SELECT * FROM tasks WHERE status='ready'"):
            if (t["not_before"] or 0) > self.clock.t: continue
            ok, _ = self.p.eligible_machines(t, self.clock.t)
            free = [self.ids[w] for w in ok if self.ids[w] in online and self.ids[w] not in busy]
            if free: self.violations.append((self.clock.t - T0, t["id"], free))                 # machine en ligne, libre, tache prete compatible
        for r in s.q("SELECT id, placement, lease_worker FROM tasks WHERE lease_worker IS NOT NULL AND status IN ('leased','running')"):
            g = L(r["placement"], {}).get("group")
            if g: self.groups.setdefault(g, set()).add(r["lease_worker"])

    def test_three_machines_one_drops_and_returns(self):
        sp = {"schema": "ofsi-campagne-continue/1", "id": "camp_sim", "version": 1, "enabled": True, "title": "t", "experiment": {"id": "camp", "title": "campagne", "priority": 5},
              "recipe": {"id": "camp_s{seed}", "kind": "synthetic", "params": {"steps": 1, "seed": "{seed}"}, "est_cost": 10}, "seeds": {"start": 1, "step": 1},
              "per_task": 10, "unit": "decisions", "cap": 400, "min_ready": 2, "max_ready": 4, "max_per_tick": 3}
        (self.camp / "camp_sim.json").write_text(json.dumps(sp))
        self.p.submit({"experiment": {"id": "packets", "priority": 40}, "tasks": [{"id": f"p{i}_{a}", "kind": "synthetic", "params": {"p": i, "arm": a}, "est_cost": 10, "placement": {"group": f"p{i}"}} for i in range(30) for a in "ab"]})
        steps = int(5 * 3600 / STEP); DROP, BACK = int(1 * 3600 / STEP), int(3 * 3600 / STEP); events = {}
        for i in range(steps):
            if i == DROP - 2:                                  # ancien mode : 4 taches epinglees sur C juste avant sa panne
                self.p.submit({"experiment": {"id": "pinned", "priority": 50}, "tasks": [{"id": f"pin{i}", "kind": "synthetic", "params": {"i": i}, "est_cost": 10, "placement": {"workers": [self.w["C"]]}} for i in range(4)]})
            online = {"A", "B"} | ({"C"} if not (DROP <= i < BACK) else set())
            if i == DROP: events["drop_running"] = self.running.get("C"); events["drop_groups"] = dict(self.groups)
            for n in sorted(online): self.machine_step(n)
            if i == BACK: events["back_running"] = bool(self.running.get("C"))
            self.p.sweep(); pilot.tick(self.app); self.check_invariants(online); self.clock.tick()
            if i in (DROP + 20, DROP + 70, BACK - 5): events[i] = {"pins_released": sum(1 for r in self.s.q("SELECT placement FROM tasks WHERE id LIKE 'pin%'") if L(r["placement"], {}).get("pin_released")),
                                                                     "pin_done_on": {t: v for t, v in self.ran.items() if t.startswith("pin")}}
        q = self.s.q
        # 1. aucune machine en ligne et libre alors qu'une tache prete lui etait compatible (hors le pas de grace ou la tache vient d'etre rendue prete par le balayage)
        self.assertEqual(self.violations, [], f"machine inactive avec tache compatible prete : {self.violations[:5]}")
        # 2. un paquet n'est jamais execute par deux machines
        self.assertTrue(self.groups); self.assertTrue(all(len(v) == 1 for v in self.groups.values()), self.groups)
        # 3. le plafond de la campagne est respecte (400 / 10 = 40 taches maximum) et l'evenement est leve une fois
        n_camp = q("SELECT COUNT(*) n FROM tasks WHERE experiment_id='camp' AND status NOT IN ('failed','cancelled')")[0]["n"]; self.assertLessEqual(n_camp, 40)
        # 4. l'epinglage sur C : jusqu'a 30 min d'absence rien ne bouge, apres 30 min il est leve et les taches tournent sur A/B pendant l'absence de C
        self.assertEqual(events[DROP + 20]["pins_released"], 0, "10 min d'absence : epinglage encore actif")
        self.assertEqual(events[DROP + 70]["pins_released"], 4, "35 min d'absence : epinglage leve (decision auto tracee)")
        self.assertTrue(any(m in ("A", "B") for v in events[BACK - 5]["pin_done_on"].values() for m in v), f"taches epinglees redistribuees : {events[BACK - 5]}")
        self.assertTrue(q("SELECT 1 FROM decisions WHERE kind='release_pin' AND applied=1 AND mode='auto'"))
        self.assertTrue(q("SELECT 1 FROM decisions WHERE kind='group_stranded'"), "paquet commence sur C et machine perdue : alerte, pas de separation")
        self.assertTrue(q("SELECT 1 FROM events WHERE type='group_stranded' AND attention=1"))
        # 5. paquet commence sur C : jamais rejoue ailleurs ; reprend sur C au retour
        started_on_c = {g for g, ms in events["drop_groups"].items() if ms == {self.w["C"]}}
        for g in started_on_c: self.assertEqual({m for t, ms in self.ran.items() if t.startswith(g + "_") for m in ms} <= {"C"}, True, f"paquet {g} separe ou rejoue ailleurs")
        # 6. tout finit : apres le retour de C, 0 echec, rien d'oublie dans la file
        left = q("SELECT id,status FROM tasks WHERE experiment_id IN ('packets','pinned') AND status<>'succeeded'"); self.assertEqual(left, [], left)
        self.assertEqual(q("SELECT COUNT(*) n FROM tasks WHERE status='failed'")[0]["n"], 0)
        self.assertEqual(len(q("SELECT 1 FROM events WHERE type='campaign_cap_reached'")), 1)


if __name__ == "__main__":
    unittest.main()
