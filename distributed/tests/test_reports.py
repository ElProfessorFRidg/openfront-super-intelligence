"""Categorie 06 : ligue Bradley-Terry/Elo (paires appariees reelles, bootstrap deterministe), Pareto, stratification, rapports, routes ext_reports (stub d'application)."""
import json, os, pathlib, sys, tempfile, types, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.coordinator import ext_reports as R, extensions
from distributed.coordinator.server import mcnemar_exact as coord_mcnemar


class Pure(unittest.TestCase):
    def test_wilson_mcnemar_parity(self):
        lo, hi = R.wilson(8, 10); self.assertAlmostEqual(lo, 0.4902, 3); self.assertAlmostEqual(hi, 0.9433, 3); self.assertEqual(R.wilson(0, 0), [None, None])
        for b in range(0, 25, 3):
            for c in range(0, 25, 4): self.assertAlmostEqual(R.mcnemar_exact(b, c), coord_mcnemar(b, c), places=12)
        d = R.paired_diff(30, 10, 100); self.assertAlmostEqual(d["d"], 0.2); self.assertAlmostEqual(d["lo"], 0.0824, 3)

    def test_bt_known_ratio_and_determinism(self):
        # A bat B 3 fois sur 4 : force 3:1 => ecart Elo 400*log10(3) = 190,8 (a la regularisation pres)
        r = R.bradley_terry({("A", "B"): (300, 100)}, boot=60)
        e = {a["agent"]: a for a in r["agents"]}; self.assertAlmostEqual(e["A"]["elo"] - e["B"]["elo"], 400 * 0.4771, delta=3)
        self.assertEqual(e["A"]["n"], 400); self.assertLess(e["A"]["ic95"][0], e["A"]["elo"]); self.assertGreater(e["A"]["ic95"][1], e["A"]["elo"])
        self.assertEqual(r, R.bradley_terry({("A", "B"): (300, 100)}, boot=60))                   # bootstrap deterministe (graine fixe)
        self.assertAlmostEqual((e["A"]["elo"] + e["B"]["elo"]) / 2, 1500, places=6)               # centre par composante

    def test_bt_transitive_components_and_unavailable(self):
        r = R.bradley_terry({("A", "B"): (60, 20), ("B", "C"): (60, 20)}, boot=20); order = [a["agent"] for a in r["agents"]]
        self.assertEqual(order, ["A", "B", "C"]); self.assertTrue(r["comparables"])
        r2 = R.bradley_terry({("A", "B"): (5, 5), ("C", "D"): (9, 1)}, boot=10); self.assertEqual(r2["composantes"], 2); self.assertFalse(r2["comparables"])
        self.assertIsNone(R.bradley_terry({})); self.assertIsNone(R.bradley_terry({("A", "B"): (0, 0), ("A", "A"): (3, 3)}))      # rien de reel : indisponible, pas zero
        inv = R.bradley_terry({("A", "B"): (10, 0)}, boot=10); self.assertTrue(all(math_ok(a["elo"]) for a in inv["agents"]))      # jamais d'infini (regularisation)

    def test_pareto(self):
        pts = R.pareto_front([{"cost": 10, "p": .5}, {"cost": 20, "p": .4}, {"cost": 30, "p": .7}, {"cost": None, "p": .99}, {"cost": 10, "p": .5}])
        self.assertEqual([q["pareto"] for q in pts], [True, False, True, False, True])           # cout inconnu : jamais sur le front ; ex aequo non dominants

    def test_stratify(self):
        mk = lambda i, m, d, w: {"cfg": {"_id": i, "map": m, "difficulty": d}, "win": w}
        A = [mk(1, "World", "Easy", False), mk(2, "World", "Easy", True), mk(3, "Asia", "Hard", False), mk(9, "Asia", "Hard", True)]
        B = [mk(1, "World", "Easy", True), mk(2, "World", "Easy", True), mk(3, "Asia", "Hard", False)]
        s = R.stratify_pairs(A, B); self.assertEqual(s["n_apparie"], 3); self.assertEqual(s["n_non_apparie"], 1)
        self.assertEqual(s["strates"][("ALL", "ALL")], {"n": 3, "a_wins": 1, "b_wins": 2, "b_only": 1, "a_only": 0})
        m = R.merge_strata([s, s]); tot = [x for x in m["lignes"] if x["carte"] == "ALL" and x["difficulte"] == "ALL"][0]; self.assertEqual(tot["n"], 6); self.assertTrue(tot["faible_effectif"])

    def test_report_contents(self):
        agg = {"n": 200, "a_wins": 80, "b_wins": 110, "b_only": 40, "a_only": 10, "done": 2, "shards": 3, "machines": ["pc1"], "versions": ["v1"], "warning": ""}
        d = {"titre": "T <b>", "experiment": "e1", "compare_key": "k1", "protocole": {"maps": "World", "seed0": 7}, "agg": agg, "a": "teacher", "b": "abc123", "promotion": {"eligible": False, "reasons": ["n"]}, "strates": None}
        md, page = R.build_report(d)
        for s in ("n)** : 200", "IC95", "McNemar", "B seul 40, A seul 10", "PARTIEL : 2/3", "Indisponible", "seed0=7", "bots du moteur"): self.assertIn(s, md)
        self.assertIn("< 0,0001", md); self.assertTrue(page.startswith("<!doctype html>")); self.assertNotIn("<b>", page.split("<h1>")[1].split("</h1>")[0]); self.assertNotIn("http", page.replace("http://www", ""))   # autonome, echappe
        md0, _ = R.build_report({**d, "agg": {}}); self.assertIn("indisponible", md0)           # pas de donnees : jamais de zero invente


def math_ok(x): return x == x and abs(x) < 1e6


def task(tid, kind, params, res=None, status="succeeded", exp="e1", cpu=0, gpu=0, ck=""):
    return {"id": tid, "kind": kind, "params": params, "result": res, "status": status, "experiment_id": exp, "cpu_seconds": cpu, "gpu_seconds": gpu, "checkpoint_sha": ck, "lease_worker": "w", "resolved": {"version": "v1"}}


class Stub:
    """Application factice : tasks(), aggregate(), store.q/q1/artifact_path."""
    def __init__(self, tasks, arts=(), champs=(), root=None):
        self._t = tasks; self.arts = list(arts); self.champs = list(champs); self.root = root
        self.store = types.SimpleNamespace(q=self.q, q1=lambda sql, a=(): (self.q(sql, a) or [None])[0], artifact_path=lambda sha: pathlib.Path(self.root) / sha)
    def tasks(self, qs):
        rows = self._t
        if qs.get("experiment"): rows = [t for t in rows if t["experiment_id"] == qs["experiment"][0]]
        return rows
    def aggregate(self, eid): return {"k1": {"n": 100, "a_wins": 40, "b_wins": 60, "b_only": 25, "a_only": 5, "done": 1, "shards": 1, "machines": ["w"], "versions": ["v1"], "warning": ""}}
    def q(self, sql, a=()):
        if "FROM champions" in sql: return [dict(c) for c in self.champs]
        if "FROM tasks WHERE id" in sql: return [{"checkpoint_sha": next((t["checkpoint_sha"] for t in self._t if t["id"] == a[0]), "")}]
        if "kind='checkpoint'" in sql: return [x for x in self.arts if x["kind"] == "checkpoint"]
        if "task_id=?" in sql: return [x for x in self.arts if x["task_id"] == a[0] and x["kind"] == "eval"]
        return []


PP = {"maps": "World", "difficulties": "Easy", "per": 8, "bots": 10, "seed0": 1, "max_steps": 500, "sample": True, "compare_key": "k1"}


class Routes(unittest.TestCase):
    def test_extension_registered(self):
        names = [m.__name__ for m in extensions.modules()]; self.assertIn("distributed.coordinator.ext_reports", names)

    def test_league_from_real_pairs_only(self):
        app = Stub([task("p1", "paired_eval", {**PP, "agent_a": "teacher", "agent_b": {"sha": "b" * 64}}, {"n": 100, "b_only": 25, "a_only": 5}),
                    task("p2", "paired_eval", {**PP, "agent_a": "teacher", "agent_b": {"sha": "b" * 64}}, {"n": 100, "b_only": 20, "a_only": 10}),
                    task("p3", "paired_eval", {**PP, "seed0": 2, "agent_a": "teacher", "agent_b": "random"}, {"n": 50, "b_only": 1, "a_only": 30}),
                    task("p4", "paired_eval", {**PP, "agent_a": "teacher", "agent_b": "random"}, None, status="running"),
                    task("e1", "eval", {"agent": "teacher"}, {"n": 10, "wins": 9})],
                   champs=[{"id": 1, "t": 1.0, "sha": "b" * 64, "experiment": "e1", "compare_key": "k1", "why": "x", "evidence": "{}"}])
        code, d = R.ROUTES[0][2](app, {"qs": {}}); self.assertEqual(code, 200); self.assertEqual(len(d["ligues"]), 2)                         # un classement par protocole, jamais melanges
        l1 = [l for l in d["ligues"] if "seed0=1" in l["protocole"]][0]; self.assertEqual(l1["paires_discordantes"], 60)
        ag = {a["agent"]: a for a in l1["classement"]["agents"]}; self.assertEqual(ag["b" * 12]["n"], 60); self.assertGreater(ag["b" * 12]["elo"], ag["teacher"]["elo"])
        self.assertEqual(len(d["champions"]), 1)
        code, d2 = R.ROUTES[0][2](Stub([task("e1", "eval", {"agent": "teacher"}, {"n": 10, "wins": 9})]), {"qs": {}}); self.assertEqual(d2["ligues"], [])                 # evaluation seule : aucune note

    def test_pareto_and_checkpoints(self):
        ev = {"maps": "World", "difficulties": "Easy", "per": 8, "bots": 10, "seed0": 1, "max_steps": 500, "sample": True}
        app = Stub([task("tr", "ppo_train", {}, cpu=100, gpu=50), task("tr2", "ppo_train", {}, cpu=0, gpu=0),
                    task("e1", "eval", {**ev, "agent": {"sha": "a" * 64}}, {"n": 40, "wins": 20}, cpu=10),
                    task("e2", "eval", {**ev, "agent": {"sha": "b" * 64}}, {"n": 40, "wins": 30}, cpu=10),
                    task("e3", "eval", {**ev, "agent": {"sha": "c" * 64}}, {"n": 40, "wins": 35}, cpu=10),
                    task("e4", "eval", {**ev, "agent": "teacher"}, {"n": 40, "wins": 38}, cpu=5)],
                   arts=[{"sha": "a" * 64, "task_id": "tr", "created": 1, "kind": "checkpoint"}, {"sha": "b" * 64, "task_id": "tr", "created": 2, "kind": "checkpoint"},
                         {"sha": "c" * 64, "task_id": "tr2", "created": 3, "kind": "checkpoint"}])
        code, d = R.ROUTES[1][2](app, {"qs": {}}); pts = {p["task"]: p for p in d["protocoles"][0]["points"]}
        self.assertEqual(pts["e1"]["cost"], 160); self.assertIsNone(pts["e3"]["cost"]); self.assertIsNone(pts["e4"]["cost"])                    # cout reel inconnu : indisponible, pas 0
        self.assertTrue(pts["e2"]["pareto"]); self.assertFalse(pts["e1"]["pareto"]); self.assertFalse(pts["e3"]["pareto"])
        self.assertAlmostEqual(pts["e2"]["ic95"][0], R.wilson(30, 40)[0]); self.assertEqual(pts["e2"]["n"], 40)
        self.assertEqual(R.pareto_data(app, "cpu")["cout"], "cpu")
        with self.assertRaises(ValueError): R.pareto_data(app, "x")
        code, c = R.ROUTES[2][2](app, {"qs": {}}); self.assertEqual(len(c["groupes"]), 1); self.assertEqual([x["sha"][0] for x in c["groupes"][0]["checkpoints"]], ["a", "b"])
        none = R.checkpoints_data(Stub([task("e1", "eval", {**ev, "agent": {"sha": "a" * 64}}, {"n": 4, "wins": 2})], arts=[{"sha": "a" * 64, "task_id": "tr", "created": 1, "kind": "checkpoint"}])); self.assertEqual(none["groupes"], [])

    def test_strata_and_report_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            mk = lambda i, w, m="World": {"cfg": {"_id": i, "map": m, "difficulty": "Easy"}, "win": w}
            (pathlib.Path(tmp) / "sa").write_text(json.dumps({"parties": [mk(1, False), mk(2, True), mk(3, False, "Asia")]})); (pathlib.Path(tmp) / "sb").write_text(json.dumps({"parties": [mk(1, True), mk(2, True), mk(3, True, "Asia")]}))
            app = Stub([task("p1", "paired_eval", {**PP, "agent_a": "teacher", "agent_b": "random"}, {"n": 3})], root=tmp,
                       arts=[{"sha": "sa", "task_id": "p1", "kind": "eval", "name": "eval_agent_a.json"}, {"sha": "sb", "task_id": "p1", "kind": "eval", "name": "eval_agent_b.json"}])
            s = R.strata_data(app, "e1", "k1"); self.assertTrue(s["disponible"]); tot = [x for x in s["lignes"] if x["carte"] == "ALL" and x["difficulte"] == "ALL"][0]
            self.assertEqual((tot["n"], tot["b_only"], tot["a_only"]), (3, 2, 0)); self.assertTrue(any(x["carte"] == "Asia" for x in s["lignes"]))
            rep = R.comparison_report(app, "e1", "k1"); self.assertIn("Stratification", rep["markdown"]); self.assertIn("Asia", rep["markdown"]); self.assertIn("<table>", rep["html"])
            app2 = Stub([task("p1", "paired_eval", {**PP, "agent_a": "teacher", "agent_b": "random"}, {"n": 3})], root=tmp); self.assertFalse(R.strata_data(app2, "e1", "k1")["disponible"])     # fichiers absents : indisponible
            with self.assertRaises(ValueError): R.comparison_report(app, "e1", "inconnu")


if __name__ == "__main__":
    unittest.main()
