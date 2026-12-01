"""Strategy Studio (categorie 08) : validation stricte des variantes et scenarios, generation d'ablations appariees, compatibilite runner/eval2,
routes de l'extension. Le test sur le VRAI moteur est saute si le moteur n'est pas installe."""
import json, os, pathlib, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from distributed.common import strategy_spec as SD                                                    # noqa: E402
from distributed.coordinator import ext_strategy as X                               # noqa: E402

V = lambda **kw: {"id": "essai", "version": "1.0.0", "statut": "hypothese", "titre": "Essai", "hypothese": "Une hypothese.", "regles": {"studio": "v2"},
                  "recompense": {"id": "env2_default", "modifiee": False}, "poids_neuronaux": None, **kw}
SC = lambda **kw: {"cartes": ["Europe", "Pangaea"], "difficultes": ["Easy"], "bots": [8], **kw}


def _importable(mod):
    try: __import__(mod); return True
    except Exception: return False


class Variants(unittest.TestCase):
    def test_file_valid_and_versioned(self):
        vs = SD.load_variants(); ids = [v["id"] for v in vs]
        self.assertIn("base_v2", ids); self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(v["poids_neuronaux"] is None and v["recompense"]["modifiee"] is False for v in vs))
        self.assertEqual([v["hash"] for v in vs], [v["hash"] for v in SD.load_variants()])          # empreinte deterministe
        self.assertNotIn("confirme", {v["statut"] for v in vs})

    def test_rejections(self):
        bad = [V(regles={"studio": "v2", "fronts": 2}), V(regles={"studio": "v2", "ratio": 9.0}), V(regles={"studio": "v2", "mods": "defender"}),
               V(regles={"studio": "v9"}), V(regles={"studio": "v2", "naval": 1}), V(regles={"studio": "v2", "send": 1.5}), V(regles={"studio": "v3", "rules": "sam,laser"}),
               V(recompense={"id": "env2_default", "modifiee": True}), V(poids_neuronaux={"sha": "x"}), V(version="1.0"), V(statut="confirme"), V(code="print(1)"),
               V(regles={"studio": "v2", "finish_small_ratio": 1.2}), V(regles={"studio": "v2", "overrides": {}})]
        for b in bad:
            with self.assertRaises(ValueError, msg=str(b)): SD.validate_variant(b)
        self.assertEqual(SD.validate_variant(V(regles={"studio": "v4", "mods": "defender"}))["regles"], {"studio": "v4", "mods": "defender"})

    def test_normal_form_drops_defaults(self):
        self.assertEqual(SD.validate_params({"studio": "v2", "reserve": 0.3, "spawn": "largest"}), {"studio": "v2"})
        self.assertEqual(SD.validate_params({"studio": "v5", "ally_mode": "none"}), {"studio": "v5", "ally_mode": "none"})      # v5 : defaut effectif = threats
        self.assertEqual(SD.artificial({"spawn": "smallest"}), ["spawn impose : smallest"])

    def test_duplicate_versions_refused(self):
        d = json.loads(SD.VARIANTS_FILE.read_text(encoding="utf-8")); d["variants"].append(d["variants"][1])
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "v.json"; f.write_text(json.dumps(d))
            with self.assertRaises(ValueError): SD.load_variants(f)


class Scenarios(unittest.TestCase):
    def test_valid_and_flags(self):
        r = SD.validate_scenario(SC(handicap={"spawn": "smallest"}, budget_decisions=600, nations="disabled"))
        self.assertEqual(r["params"], {"maps": "Europe,Pangaea", "difficulties": "Easy", "bots": "8", "per": 1, "max_steps": 600, "nations": "disabled"})
        self.assertEqual(r["agent_extra"], {"spawn": "smallest"}); self.assertTrue(any("ARTIFICIEL" in a for a in r["artificiel"])); self.assertTrue(any("REDUIT" in a for a in r["artificiel"]))
        self.assertTrue(any("400 bots" in w for w in r["avertissements"]))

    def test_unsupported_refused(self):
        for sc in (SC(cartes=["Atlantide"]), SC(troupes_initiales=500), SC(overrides={"infiniteGold": True}), SC(compact=True), SC(handicap={"spawn": "largest"}),
                   SC(handicap={"or": 0}), SC(bots=[500]), SC(difficultes=["Easy", "Easy"]), SC(budget_decisions=10), SC(cartes=[]), SC(fronts=2)):
            with self.assertRaises(ValueError, msg=str(sc)): SD.validate_scenario(sc)


class Ablations(unittest.TestCase):
    def test_ab_three_phases_paired(self):
        r = X.plan({"design": "ab", "variant": "finir_petit_voisin"}); t = r["tasks"]
        self.assertEqual([x["name"].split(" ·")[0] for x in t], ["Studio dev", "Studio confirmation", "Studio oubli"])
        self.assertEqual({x["kind"] for x in t}, {"paired_eval"})
        self.assertEqual([x["params"]["seed0"] for x in t], [3_000_000, 5_000_000, 7_000_000])
        for x in t:
            self.assertEqual(x["params"]["agent_a_params"]["variant"], "base_v2"); self.assertEqual(x["params"]["agent_b_params"]["finish_small_tiles"], 0.25)
        self.assertEqual(r["experiment"]["meta"]["strategy"]["statut"], "hypothese")

    def test_factorial_excludes_base_and_scenario_handicap_both_agents(self):
        r = X.plan({"design": "factorial", "factors": {"reserve": [0.3, 0.45], "finish_small_tiles": [0, 0.25]}, "scenario": SC(handicap={"spawn": "smallest"})})
        self.assertEqual(len(r["tasks"]), 3); self.assertTrue(r["experiment"]["meta"]["strategy"]["confirmation_a_faire"])
        for x in r["tasks"]:
            self.assertEqual(x["params"]["agent_a_params"]["spawn"], "smallest"); self.assertEqual(x["params"]["agent_b_params"]["spawn"], "smallest")
            self.assertEqual(x["params"]["maps"], "Europe,Pangaea")
        c = X.confirm({"arm": r["tasks"][0]["params"]["agent_b_params"], "scenario": SC(handicap={"spawn": "smallest"})})
        self.assertEqual([x["params"]["seed0"] for x in c["tasks"]], [5_000_000, 7_000_000])
        self.assertEqual(c["tasks"][1]["params"]["maps"], "train+heldout"); self.assertNotIn("spawn", c["tasks"][1]["params"]["agent_b_params"])    # oubli : protocole de base, sans handicap

    def test_refusals(self):
        for b in ({"design": "ab", "variant": "base_v2"}, {"design": "ab", "variant": "inconnue"}, {"design": "x"},
                  {"design": "ab", "variant": "finir_petit_voisin", "seeds": {"dev": 3_000_000, "confirmation": 3_000_010, "oubli": 7_000_000}},
                  {"design": "factorial", "factors": {"reserve": [0.1, 0.2, 0.3, 0.4], "ratio": [1.0, 1.5, 2.0, 3.0]}},
                  {"design": "factorial", "factors": {"reserve": [0.3, 0.3]}}, {"design": "factorial", "factors": {"fronts": [1, 2]}},
                  {"design": "ab", "variant": "spawn_aleatoire", "scenario": SC(handicap={"spawn": "smallest"})}):
            with self.assertRaises(ValueError, msg=str(b)): X.plan(b)


class Compat(unittest.TestCase):
    def _eval(self, params):
        from distributed.worker import runners
        with tempfile.TemporaryDirectory() as d:
            r = runners.Eval({"id": "t1", "kind": "paired_eval", "params": params}, d, "python", {}, os.path.join(d, "log")); r.build(); return r.steps

    def test_runner_per_agent_params_and_default_unchanged(self):
        s = self._eval({"agent_a": "teacher", "agent_b": "teacher", "per": 1, "agent_a_params": {"studio": "v2"}, "agent_b_params": {"studio": "v2", "reserve": 0.45}, "nations": "disabled"})
        ap = [c[c.index("--agent-params") + 1] for c in s]; self.assertEqual([json.loads(x) for x in ap], [{"studio": "v2"}, {"studio": "v2", "reserve": 0.45}])
        self.assertIn("--nations", s[0])
        s = self._eval({"agent_a": "teacher", "agent_b": "random", "per": 1, "agent_params": {"ally_mode": "threats"}})
        self.assertEqual([c[c.index("--agent-params") + 1] for c in s], ['{"ally_mode":"threats"}'] * 2)
        with self.assertRaises(ValueError): self._eval({"agent_a": "teacher", "agent_b": "teacher", "agent_b_params": {"x": "../etc"}})

    @unittest.skipUnless(_importable("numpy"), "eval2 (code d'entrainement) exige numpy : verifie la ou il est installe")
    def test_eval2_specs(self):
        from ofsi.rl2.eval2 import make_specs
        s = make_specs(["Europe"], ["Easy"], [8], 2, 3_000_000, nations="disabled")
        self.assertEqual([(x["map"], x["nations"], x["_seed"]) for x in s], [("Europe", "disabled", "e03000001"), ("Europe", "disabled", "e03000002")])
        self.assertNotIn("nations", make_specs(["Onion"], ["Easy"], [8], 1, 0)[0])


class Fixture(unittest.TestCase):
    def test_real_result_consistent_and_not_claimed(self):
        d = json.loads(X.FIXTURE.read_text(encoding="utf-8")); g = d["parties"]
        self.assertEqual(d["n"], len(g)); self.assertEqual(d["A"]["wins"], sum(x["A"]["win"] for x in g)); self.assertEqual(d["B"]["wins"], sum(x["B"]["win"] for x in g))
        self.assertEqual(d["b_only"], sum(x["B"]["win"] and not x["A"]["win"] for x in g)); self.assertIn("hypothese", d["statut"])
        self.assertEqual(d["B"]["params"]["variant"], "finir_petit_voisin")


class Routes(unittest.TestCase):
    def test_state_plan_submit_validity(self):
        from distributed.coordinator.server import App
        with tempfile.TemporaryDirectory() as d:
            app = App(d, "admin-token-0123456789abcdef"); self.addCleanup(app.store.db.close); self.addCleanup(app.stop.set)
            from distributed.coordinator import extensions
            self.assertIn(X.PAGE, extensions.pages())
            code, st = extensions.dispatch(app, "GET", "/api/v1/x/strategy", {}, {}, "read"); self.assertEqual(code, 200); self.assertEqual(st["experiments"], [])
            code, pv = extensions.dispatch(app, "POST", "/api/v1/x/strategy/plan", {}, {"design": "ab", "variant": "reserves_prudentes"}, "admin"); self.assertTrue(pv["preview"])
            code, out = extensions.dispatch(app, "POST", "/api/v1/x/strategy/plan", {}, {"design": "ab", "variant": "reserves_prudentes", "submit": True, "held": True}, "admin")
            self.assertEqual(code, 201); self.assertEqual(len(out["created"]), 3)
            t0, t1 = out["created"][:2]; p0 = app.store.q1("SELECT params FROM tasks WHERE id=?", (t0,))["params"]; P = json.loads(p0)
            with app.store.tx() as db:
                db.execute("UPDATE tasks SET status='succeeded', result=? WHERE id=?", (json.dumps({"n": 24, "a_wins": 5, "b_wins": 6, "a_only": 1, "b_only": 2, "p": 1.0, "agent_params": {"A": P["agent_a_params"], "B": P["agent_b_params"]}}), t0))
                db.execute("UPDATE tasks SET status='succeeded', result=? WHERE id=?", (json.dumps({"n": 24, "a_wins": 5, "b_wins": 5, "a_only": 0, "b_only": 0, "p": 1.0}), t1))
            _, st = extensions.dispatch(app, "GET", "/api/v1/x/strategy", {}, {}, "read"); rows = {r["id"]: r for r in st["experiments"][0]["tasks"]}
            self.assertTrue(rows[t0]["valide"]); self.assertFalse(rows[t1]["valide"])          # worker ancien : aucune preuve que B a recu ses parametres
            code, v = extensions.dispatch(app, "POST", "/api/v1/x/strategy/validate", {}, {"params": {"studio": "v2", "spawn": "smallest"}}, "admin"); self.assertEqual(v["artificiel"], ["spawn impose : smallest"])


def _engine():
    return (ROOT / "vendor/openfront-engine/node_modules").exists() and (ROOT / "adapter").exists()


class FrozenDefaults(unittest.TestCase):
    @unittest.skipUnless(_importable("numpy"), "numpy absent : verification faite la ou le professeur est importable")
    def test_frozen_defaults_equal_real_teacher_signature(self):
        import inspect
        from ofsi.rl2.teacher_v2 import TeacherV2
        from ofsi.rl2 import space as S
        real = {k: p.default for k, p in inspect.signature(TeacherV2.__init__).parameters.items() if k in SD.V2}
        self.assertEqual(SD.V2_DEFAULTS, real); self.assertEqual(SD.N_FRACS, len(S.FRACS))


@unittest.skipUnless(_engine() and os.environ.get("OFSI_SKIP_REAL") != "1" and _importable("torch"),
                     "moteur OpenFront ou PyTorch absent de CET interpreteur (lancer avec .venv/bin/python)")
class RealEngine(unittest.TestCase):
    def test_studio_base_identical_to_teacher_and_extras_run(self):
        """Partie courte reelle : StudioTeacher sans extras == TeacherV2 (memes resultats) ; une variante avec extras s'execute jusqu'au bout."""
        from ofsi.rl2.eval2 import evaluate, make_specs
        specs = make_specs(["Pangaea"], ["Easy"], [8], 1, 4_200_000)
        a = evaluate("teacher", [dict(x) for x in specs], envs=1, max_steps=60, device="cpu")[0]
        b = evaluate("teacher", [dict(x) for x in specs], envs=1, max_steps=60, device="cpu", agent_params='{"studio":"v2"}')[0]
        self.assertEqual([(r["progress"], r["steps"], r["end"]) for r in a], [(r["progress"], r["steps"], r["end"]) for r in b])
        c = evaluate("teacher", [dict(x) for x in specs], envs=1, max_steps=60, device="cpu", agent_params='{"studio":"v2","finish_small_tiles":0.5,"boat_target":"largest_landmass","spawn":"smallest"}')[0]
        self.assertEqual(len(c), 1)


if __name__ == "__main__":
    unittest.main()
