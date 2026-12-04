"""Categorie 03C : campagnes scientifiques en DAG (validation avant lancement, refus « besoin d'implementation », deduplication, graines uniques,
DAG de vraies taches, agregation verifiee, porte de confirmation, replanification bornee). En processus, vraie base SQLite, planificateur reel."""
import copy, hashlib, io, os, pathlib, shutil, sys, tempfile, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0.1")
from distributed.coordinator.server import App
from distributed.coordinator import extensions as EXT, ext_campaigns as C
from distributed.coordinator.store import L

ADMIN = "t" * 32
VER = {"version": "v_c1", "commit": "c" * 40, "compat": {"engine": "e1", "model": "m1", "eval": "ev1", "train": "t1"}, "bundle_sha256": "b" * 64}
HW = {"cores": 8, "ram_gb": 16, "os": "linux", "engine": True, "torch": True}


def mk(approved=True):
    tmp = tempfile.mkdtemp(prefix="ofsi_camp_"); app = App(pathlib.Path(tmp) / "c", ADMIN)
    if approved: app.store.add_version(VER, status="approved")
    return app, tmp


def enroll(app, name="W"):
    tok = app.store.create_enroll("t", uses=0); return app.store.enroll(tok, name, HW)[0]


def art(app, data):
    sha = hashlib.sha256(data).hexdigest(); app.store.put_artifact(sha, io.BytesIO(data), len(data), "checkpoint", "x.pt", "w", None); return sha


def spec(init, **kw):
    s = {"title": "PPO v3 depuis teacher-bc", "hypothesis": "Le PPO depuis l'init exacte bat la reference sur cartes non vues",
         "baseline": {"sha": init}, "stages": ["smoke", "pilot", "collect", "train", "paired", "confirm"],
         "train": {"init": {"sha": init}, "updates": 10, "envs": 2, "T": 16, "pilot_updates": 1},
         "eval": {"maps": "heldout", "difficulties": "Medium", "per": 1, "bots": "12", "envs": 2},
         "seeds": {"base": 5_000_000, "collect": 2, "paired": 2, "confirm": 1},
         "stop": {"max_failed_shards": 1, "max_hours": 48}, "promotion": {"alpha": 0.2, "min_net_wins": 1},
         "budget": {"games": 1000, "decisions": 10000, "seconds": 600}, "max_parallel": 4}
    s.update(kw); return s


def post(app, path, body): return EXT.dispatch(app, "POST", path, {}, body, "admin")
def get(app, path): return EXT.dispatch(app, "GET", path, {}, {}, "read")
def task(app, tid): return app.store.q1("SELECT * FROM tasks WHERE id=?", (tid,))


class Base(unittest.TestCase):
    def setUp(self):
        self.app, self.tmp = mk(); self.w = enroll(self.app); self.init = art(self.app, b"checkpoint init " * 50)
    def tearDown(self): self.app.store.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)


class Validation(Base):
    def test_required_fields(self):
        v = C.validate(self.app.store, {"title": "x", "stages": ["collect"]}); e = " | ".join(v["errors"])
        self.assertFalse(v["ok"])
        for word in ("hypothese", "reference (baseline)", "seeds.base", "criteres d'arret", "criteres de promotion", "smoke test"): self.assertIn(word, e)

    def test_unsupported_stage_is_implementation_need(self):
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init, stages=["smoke", "bc", "collect", "dagger"]))
        self.assertEqual(code, 400); self.assertEqual({n["stage"] for n in r["needs_implementation"]}, {"bc", "dagger"})
        self.assertIn("besoin d'implementation", r["error"]); self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM tasks")["n"], 0)

    def test_no_approved_version(self):
        app, tmp = mk(approved=False)
        try:
            sha = art(app, b"z" * 300); self.assertIn("aucune version approuvee disponible", C.validate(app.store, spec(sha))["errors"])
        finally: app.store.db.close(); shutil.rmtree(tmp, ignore_errors=True)

    def test_budget_bounded(self):
        v = C.validate(self.app.store, spec(self.init, budget={"games": 5, "decisions": 10000, "seconds": 600}))
        self.assertTrue(any("budget declare" in e for e in v["errors"])); self.assertTrue(v["plan"]["cost"]["games"] > 5)
        v = C.validate(self.app.store, spec(self.init, budget={"games": 10**9, "decisions": 10000, "seconds": 600}))
        self.assertTrue(any("plafond global" in e for e in v["errors"]))

    def test_missing_checkpoint_and_incompatible(self):
        self.assertTrue(any("absent du coordinateur" in e for e in C.validate(self.app.store, spec("f" * 64))["errors"]))
        self.app.store.db.execute("UPDATE artifacts SET compat=? WHERE sha=?", ('{"model":"autre","actions":"a","obs":"o"}', self.init))
        self.assertTrue(any("aucune version approuvee compatible" in e for e in C.validate(self.app.store, spec(self.init))["errors"]))

    def test_preview_is_dry_run(self):
        code, r = post(self.app, "/api/v1/x/campaigns/preview", spec(self.init)); self.assertEqual(code, 200); self.assertTrue(r["ok"], r)
        self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM tasks")["n"], 0); self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM campaigns")["n"], 0)
        stages = [n["stage"] for n in r["plan"]["nodes"]]
        for s in ("smoke", "pilot", "train", "collect", "paired", "confirm", "aggregate"): self.assertIn(s, stages)
        self.assertEqual(r["plan"]["cost"], {"seconds": 60, "decisions": 1 * 2 * 16 + 10 * 2 * 16, "games": 2 * 4 + 2 * 8 + 1 * 8})


class Dag(Base):
    def test_dag_unique_seeds_and_dedup(self):
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init)); self.assertEqual(code, 200, r); cid = r["id"]
        rows = {t["id"]: t for t in self.app.store.q("SELECT * FROM tasks WHERE experiment_id=?", (cid,))}
        self.assertEqual(len(rows), 1 + 1 + 1 + 2 + 2 + 1)
        seeds = [L(t["params"])["seed0"] for t in rows.values() if t["kind"] in ("eval", "paired_eval")]
        self.assertEqual(len(seeds), len(set(seeds)))
        rg = sorted((x["lo"], x["hi"]) for x in L(self.app.store.q1("SELECT plan FROM campaigns")["plan"])["seed_ranges"])
        self.assertTrue(all(a[1] < b[0] for a, b in zip(rg, rg[1:])))                    # blocs disjoints
        tr = rows[f"{cid}.train"]; self.assertEqual(L(tr["init_from"]), {"sha": self.init}); self.assertIn(f"{cid}.pilot", L(tr["deps"]))
        self.assertEqual(L(rows[f"{cid}.paired.00"]["params"])["agent_b"], {"from_task": f"{cid}.train"}); self.assertIn(f"{cid}.train", L(rows[f"{cid}.paired.00"]["deps"]))
        self.assertEqual(rows[f"{cid}.confirm.00"]["status"], "held")
        code, r2 = post(self.app, "/api/v1/x/campaigns", spec(self.init, title="autre titre")); self.assertEqual(code, 409); self.assertEqual(r2["duplicate"], cid)
        code, r3 = post(self.app, "/api/v1/x/campaigns", spec(self.init, promotion={"alpha": 0.05, "min_net_wins": 2}))
        self.assertEqual(code, 400); self.assertIn("deja utilisees", r3["error"])                   # memes graines : refus, extension sur nouvelles graines seulement
        nb = C.next_free_seed(self.app.store); self.assertGreater(nb, rg[-1][1])
        code, r4 = post(self.app, "/api/v1/x/campaigns", spec(self.init, promotion={"alpha": 0.05, "min_net_wins": 2}, seeds={"base": nb, "collect": 1, "paired": 1}))
        self.assertEqual(code, 200, r4)

    def test_full_run_with_confirmation_gate(self):
        for i in range(3): enroll(self.app, f"W{i}")
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init)); cid = r["id"]; P = self.app.planner; gps = 4
        def run_all():
            for _ in range(60):
                w = [x["id"] for x in self.app.store.q("SELECT id FROM workers")]
                did = False
                for wid in w:
                    c = P.claim(wid); t = c["task"]
                    if not t: continue
                    did = True; body = {"task_id": t["id"], "lease_id": t["lease_id"], "result_id": "r_" + os.urandom(4).hex(), "outcome": "succeeded", "elapsed_s": 1}
                    if t["kind"] == "ppo_train": body["checkpoint_sha"] = art(self.app, t["id"].encode() * 40)
                    elif t["kind"] == "eval": body["result"] = {"n": gps, "wins": 1, "summary": "x"}
                    elif t["kind"] == "paired_eval": body["result"] = {"n": gps, "a_wins": 0, "b_wins": 4, "a_only": 0, "b_only": 4, "summary": "x"}
                    else: body["result"] = {"ok": True}
                    P.complete(wid, body); C.on_complete(self.app, t["id"], body)
                C.tick(self.app)
                if not did and self.app.store.q1("SELECT status FROM campaigns WHERE id=?", (cid,))["status"] != "active": return
        run_all()
        d = C.detail(self.app.store, cid); st = d["state"]
        self.assertEqual(d["status"], "terminee"); self.assertEqual(st["gate"], "ouverte")
        self.assertEqual(st["aggregates"]["collect"]["n"], 2 * gps); self.assertEqual(st["aggregates"]["paired"]["net_wins"], 8)
        self.assertIn("confirmee", st["verdict"]); self.assertIn("/api/v1/promote", st["verdict"])
        self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM champions")["n"], 0)          # aucune promotion automatique
        # le pilote a fini avant que l'entrainement ne demarre (jamais deux optimisations concurrentes)
        self.assertLessEqual(task(self.app, f"{cid}.pilot")["finished"], task(self.app, f"{cid}.train")["started"] or time.time())

    def test_gate_closed_cancels_confirmation(self):
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init, promotion={"alpha": 0.01, "min_net_wins": 50})); cid = r["id"]
        plan = L(self.app.store.q1("SELECT plan FROM campaigns")["plan"])
        db = self.app.store.db
        for t in plan["tasks"]:
            if t["stage"] in ("smoke", "pilot", "train", "collect", "paired"):
                res = '{"n": 4, "a_wins": 1, "b_wins": 2, "a_only": 0, "b_only": 1, "wins": 1}'
                db.execute("UPDATE tasks SET status='succeeded', result=?, finished=? WHERE id=?", (res, time.time(), t["id"]))
        C.tick_one(self.app, cid); st = C.detail(self.app.store, cid)
        self.assertEqual(st["state"]["gate"], "fermee"); self.assertEqual(task(self.app, f"{cid}.confirm.00")["status"], "cancelled")
        self.assertEqual(st["status"], "terminee"); self.assertIn("non atteints", st["state"]["verdict"])


class Replan(Base):
    def test_failed_shard_retried_same_seed_then_stop(self):
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init, stop={"max_failed_shards": 0, "max_hours": 48})); cid = r["id"]
        tid = f"{cid}.collect.00"; seed = L(task(self.app, tid)["params"])["seed0"]
        for i in range(C.MAX_SHARD_RETRIES):
            self.app.store.db.execute("UPDATE tasks SET status='failed' WHERE id=?", (tid,)); C.tick_one(self.app, cid)
            t = task(self.app, tid); self.assertIn(t["status"], ("waiting", "ready", "held")); self.assertEqual(L(t["params"])["seed0"], seed)
        self.app.store.db.execute("UPDATE tasks SET status='failed' WHERE id=?", (tid,)); C.tick_one(self.app, cid)
        self.assertEqual(self.app.store.q1("SELECT status FROM campaigns")["status"], "arretee")
        self.assertEqual(task(self.app, f"{cid}.train")["status"], "cancelled")

    def test_ppo_lock_on_same_checkpoint(self):
        self.app.planner.submit({"experiment": {"id": "manuel"}, "tasks": [{"id": "autre_ppo", "kind": "ppo_train", "params": {"updates": 1}, "init_from": {"sha": self.init}, "unit": "decisions", "est_cost": 10}]})
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init)); cid = r["id"]
        self.assertEqual(task(self.app, f"{cid}.pilot")["status"], "held")
        self.assertIn(["ppo_lock_wait", f"{cid}.pilot"], [list(a) for a in C.tick_one(self.app, cid)["actions"]])
        self.app.planner.control_task("autre_ppo", "cancel"); C.tick_one(self.app, cid)
        self.assertNotEqual(task(self.app, f"{cid}.pilot")["status"], "held")
        self.assertEqual(task(self.app, f"{cid}.train")["status"], "held")                     # le pilote d'abord, l'entrainement ensuite

    def test_new_pc_releases_more_shards_and_aging(self):
        s = spec(self.init, stages=["smoke", "collect"], seeds={"base": 7_000_000, "collect": 6}, train={})
        code, r = post(self.app, "/api/v1/x/campaigns", s); self.assertEqual(code, 200, r); cid = r["id"]
        held = lambda: self.app.store.q1("SELECT COUNT(*) n FROM tasks WHERE experiment_id=? AND status='held'", (cid,))["n"]
        self.assertEqual(held(), 5)                                                            # 1 PC libre -> 1 shard
        for i in range(2): enroll(self.app, f"N{i}")
        C.tick_one(self.app, cid); self.assertEqual(held(), 2)                                 # arrivee de 2 PC -> 3 de plus (max_parallel 4)
        C.tick_one(self.app, cid); self.assertEqual(held(), 2)                                 # borne : rien de plus sans capacite
        smoke = f"{cid}.smoke"; self.app.store.db.execute("UPDATE tasks SET status='succeeded' WHERE id=?", (smoke,)); self.app.planner.refresh()
        tid = f"{cid}.collect.00"; self.app.store.db.execute("UPDATE tasks SET updated=? WHERE id=?", (time.time() - 30 * 3600, tid))
        C.tick_one(self.app, cid); self.assertEqual(task(self.app, tid)["priority"], C.EVAL_PRIORITY_BONUS + C.AGING_MAX)   # anti-famine plafonnee

    def test_routes_and_cancel(self):
        code, r = post(self.app, "/api/v1/x/campaigns", spec(self.init)); cid = r["id"]
        self.assertEqual(get(self.app, "/api/v1/x/campaigns")[1]["campaigns"][0]["id"], cid)
        self.assertIn("next_free_seed", get(self.app, "/api/v1/x/campaigns/model")[1])
        self.assertEqual({s["stage"] for s in get(self.app, f"/api/v1/x/campaigns/{cid}")[1]["stages"]}, {"smoke", "pilot", "train", "collect", "paired", "confirm", "aggregate"})
        post(self.app, f"/api/v1/x/campaigns/{cid}/cancel", {})
        self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM tasks WHERE experiment_id=? AND status<>'cancelled'", (cid,))["n"], 0)
        self.assertIn({"key": "campagnes", "label": "Campagnes", "icon": "flask", "module": "pages/campaigns.js", "short": "g c"}, EXT.pages())


if __name__ == "__main__": unittest.main()
