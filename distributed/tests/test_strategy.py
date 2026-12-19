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


SHA = "ab" * 32
MB = lambda **kw: {"init": SHA, "scenario": SC(budget_decisions=300), "train": {"updates": 4, "envs": 2, "T": 16}, **kw}


class Micro(unittest.TestCase):
    def test_plan_exact_start_scenario_and_two_paired_phases(self):
        r = X.micro(MB(obs="v2")); tr, cible, oubli = r["tasks"]
        self.assertEqual(tr["kind"], "ppo_train"); self.assertEqual(tr["init_from"], {"sha": SHA}); self.assertEqual(tr["compat_need"], "checkpoint")
        self.assertEqual({k: tr["params"][k] for k in ("maps", "difficulties", "bots", "max_steps", "updates", "envs", "T")},
                         {"maps": "Europe,Pangaea", "difficulties": "Easy", "bots": "8", "max_steps": 300, "updates": 4, "envs": 2, "T": 16})
        self.assertNotIn("real", tr["params"]); self.assertEqual(tr["est_cost"], 4 * 2 * 16); self.assertEqual(tr["env"], {"OFSI_OBS": "v2"})
        for t, ph in ((cible, "cible"), (oubli, "oubli")):
            p = t["params"]; self.assertEqual(t["kind"], "paired_eval"); self.assertEqual(t["deps"], [tr["id"]]); self.assertEqual(t["env"], {"OFSI_OBS": "v2"})
            self.assertEqual(p["agent_a"], {"sha": SHA}); self.assertEqual(p["agent_b"], {"from_task": tr["id"]})
            self.assertEqual(p["role"], "micro"); self.assertNotEqual(p["role"], "confirmation"); self.assertEqual(p["seed0"], X.MICRO_SEEDS[ph])
        self.assertEqual(cible["params"]["maps"], "Europe,Pangaea"); self.assertEqual(oubli["params"]["maps"], "train+heldout"); self.assertEqual(oubli["params"]["max_steps"], 6000)      # STR-120 : plafond de securite haut
        m = r["experiment"]["meta"]["strategy"]; self.assertEqual((m["design"], m["statut"], m["promotion"]), ("micro", "hypothese", "jamais automatique"))
        self.assertEqual(r["tasks"][0]["id"], X.micro(MB(obs="v2"))["tasks"][0]["id"])                   # identifiant deterministe (deduplication)

    def test_heldout_leak_warned_and_options(self):
        r = X.micro(MB(scenario=SC(cartes=["Africa"], nations="disabled"), train={"updates": 3, "max_decisions": 50, "device": "prefer", "kl_ref": 0}))
        tr = r["tasks"][0]["params"]; self.assertEqual(tr["nations"], "disabled"); self.assertEqual(tr["max_decisions"], 50); self.assertNotIn("kl_ref", tr); self.assertNotIn("device", tr)
        self.assertTrue(any("JAMAIS VUES" in w for w in r["resume"]["avertissements"])); self.assertEqual(r["tasks"][0]["env"], {})

    def test_refusals(self):
        for b in (MB(init="random"), MB(init=None), MB(scenario=None), MB(scenario=SC(handicap={"spawn": "smallest"})), MB(train={"updates": 500}),
                  MB(train={"updates": 2, "value_warmup": 2}), MB(train={"bc_coef": 1}), MB(train={"device": "tpu"}), MB(train={"updates": 1, "envs": 1, "T": 8, "max_decisions": 9}),
                  MB(seeds={"cible": 11_000_000, "oubli": 11_000_001}), MB(obs="v9"), MB(envs=0)):
            with self.assertRaises(ValueError, msg=str(b)): X.micro(b)


class Compat(unittest.TestCase):
    def _ppo(self, params):
        from distributed.worker import runners
        with tempfile.TemporaryDirectory() as d:
            r = runners.PPOTrain({"id": "t1", "kind": "ppo_train", "params": params}, d, "python", {}, os.path.join(d, "log")); r.build(); return r.steps[0]

    def test_ppo_train_scenario_args_and_default_unchanged(self):
        base = {"updates": 3, "envs": 2, "T": 8, "real": True}
        self.assertEqual(self._ppo(base), ["python", "-u", "ofsi/rl2/ppo2.py", "--name", "dist_t1", "--envs", "2", "--T", "8", "--updates", "3", "--real"])
        c = self._ppo({"updates": 3, "maps": "Europe,Pangaea", "difficulties": "Easy,Medium", "bots": "8,12", "nations": "disabled", "max_steps": 300})
        for flag, v in (("--maps", "Europe,Pangaea"), ("--difficulties", "Easy,Medium"), ("--bots", "8,12"), ("--nations", "disabled"), ("--max-steps", "300")): self.assertEqual(c[c.index(flag) + 1], v)
        for bad in ({"maps": "Europe", "real": True}, {"maps": "../x"}, {"maps": "Europe", "bots": "500"}, {"maps": "Europe", "difficulties": "Easy,Nightmare"},
                    {"maps": "Europe", "nations": "all"}, {"bots": "8"}, {"maps": "A,B,C,D,E,F,G"}, {"maps": "Europe;rm"}):
            with self.assertRaises(ValueError, msg=str(bad)): self._ppo(bad)

    def test_micro_plan_runs_through_worker_builders(self):
        from distributed.worker import runners
        r = X.micro(MB()); cmd = self._ppo(r["tasks"][0]["params"]); self.assertIn("--maps", cmd); self.assertNotIn("--real", cmd)
        with tempfile.TemporaryDirectory() as d:
            for t in r["tasks"][1:]:
                e = runners.Eval({"id": "t2", **t}, d, "python", {}, os.path.join(d, "log")); e.build(agent_paths={"agent_a": pathlib.Path(d) / "a.pt", "agent_b": pathlib.Path(d) / "b.pt"})
                self.assertEqual([s[s.index("--agent") + 1] for s in e.steps], ["a.pt", "b.pt"]); self.assertIn("--sample", e.steps[0]); self.assertNotIn("--agent-params", e.steps[0])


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
    def _app(self, App):
        import shutil
        d = tempfile.mkdtemp(prefix="ofsi_strat_"); self.addCleanup(shutil.rmtree, d, True)       # nettoyages en ordre inverse : stop, fermeture de la base, puis dossier
        app = App(d, "admin-token-0123456789abcdef"); self.addCleanup(app.store.db.close); self.addCleanup(app.stop.set); return app

    def test_state_plan_submit_validity(self):
        from distributed.coordinator.server import App
        if True:
            app = self._app(App)          # base fermee AVANT la suppression du dossier (Windows refuse d'effacer un fichier SQLite ouvert)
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


    def test_micro_route_checks_checkpoint_and_never_promotes(self):
        from distributed.coordinator.server import App
        from distributed.coordinator import extensions, promotion
        if True:
            app = self._app(App)          # base fermee AVANT la suppression du dossier (Windows refuse d'effacer un fichier SQLite ouvert)
            with self.assertRaises(ValueError): extensions.dispatch(app, "POST", "/api/v1/x/strategy/micro", {}, MB(), "admin")       # checkpoint inconnu du coordinateur
            with app.store.tx() as db: db.execute("INSERT INTO artifacts(sha,size,kind,name,created) VALUES(?,?,?,?,?)", (SHA, 1, "checkpoint", "ckpt_latest.pt", 0.0))
            code, out = extensions.dispatch(app, "POST", "/api/v1/x/strategy/micro", {}, {**MB(), "submit": True, "held": True}, "admin")
            self.assertEqual(code, 201); self.assertEqual(len(out["created"]), 3); self.assertTrue(out["created"][0].endswith(".train"))
            row = app.store.q1("SELECT init_from,deps FROM tasks WHERE id=?", (out["created"][1],)); self.assertEqual(json.loads(row["deps"]), [out["created"][0]])
            ok, det = promotion.evaluate_promotion(app, out["experiment"], "micro_cible"); self.assertFalse(ok)
            self.assertTrue(any("role=confirmation" in x for x in det["reasons"]))
            _, st = extensions.dispatch(app, "GET", "/api/v1/x/strategy", {}, {}, "read"); self.assertEqual(st["experiments"][0]["meta"]["design"], "micro")


_TORCH = _importable("torch")


@unittest.skipUnless(_TORCH, "PyTorch absent de CET interpreteur (ppo2.py l'importe)")
class PPOScenario(unittest.TestCase):
    def _a(self, **kw):
        import argparse
        return argparse.Namespace(**{"maps": "", "difficulties": "", "bots": "", "nations": "", "real": False, **kw})

    def test_default_unchanged_and_fixed_distribution(self):
        import random
        from ofsi.rl2 import ppo2
        self.assertIsNone(ppo2.scenario_from_args(self._a()))
        c = ppo2.scenario_from_args(self._a(maps="Europe,Pangaea", bots="8,12", nations="disabled")); rng = random.Random(0); S = [c.sample(rng) for _ in range(40)]
        self.assertEqual({s["map"] for s in S}, {"Europe", "Pangaea"}); self.assertEqual({s["difficulty"] for s in S}, {"Easy"}); self.assertEqual({s["bots"] for s in S}, {8, 12})
        self.assertTrue(all(s["nations"] == "disabled" and s["_stage"] == 0 and len(s["_seed"]) == 10 and s["_seed"][0] == "t" and s["_seed"][1:].isdigit() for s in S))   # 8-10 alphanum, jamais 'e...'
        c.report({"cfg": S[0], "win": True}, 1); self.assertEqual((c.stage, c.log), (0, []))
        for bad in (dict(maps="Europe", real=True), dict(bots="8"), dict(maps="Europe", difficulties="Nightmare"), dict(maps="Europe", bots="900"), dict(maps="Europe", nations="x")) + ((dict(maps="Atlantide"),) if SD.engine_maps()[1] == "moteur" else ()):
            with self.assertRaises(SystemExit, msg=str(bad)): ppo2.scenario_from_args(self._a(**bad))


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

    def test_micro_training_from_checkpoint_real_engine(self):
        """Micro-entrainement minuscule (1 MAJ, 1 moteur, 8 decisions, CPU) construit par ext_strategy.micro -> runners.PPOTrain (chemin d'un worker) :
        depart d'un checkpoint de runs/ s'il en existe un (sinon aleatoire), termine et produit un checkpoint verifie. Mecanisme seulement : aucun effet mesure."""
        import shutil, subprocess, hashlib
        from distributed.worker import runners
        src = next((p for p in sorted(ROOT.glob("runs/arm_B_anchor/ckpt_latest.pt")) + sorted(ROOT.glob("runs/*/ckpt_latest.pt")) if p.with_name("ckpt_latest.pt.sha256").exists()), None)
        sha = src.with_name("ckpt_latest.pt.sha256").read_text().strip() if src else "0" * 64
        spec = X.micro({"init": sha, "scenario": SC(cartes=["Pangaea"], budget_decisions=50), "train": {"updates": 1, "envs": 1, "T": 8, "device": "cpu"}})
        tid = "test_micro_" + hashlib.sha256(os.urandom(8)).hexdigest()[:8]; t = {**spec["tasks"][0], "id": tid}
        r = runners.PPOTrain(t, ROOT, sys.executable, {**os.environ, "PYTHONWARNINGS": "ignore"}, str(ROOT / "runs" / f"{tid}.log")); self.addCleanup(shutil.rmtree, r.rd, True)
        self.addCleanup(lambda: (ROOT / "runs" / f"{tid}.log").unlink(missing_ok=True))
        ip = r.place_ckpt(src, "init.pt", sha) if src else None; r.build(init_path=ip)
        p = subprocess.run(r.steps[0], cwd=ROOT, env=r.env, capture_output=True, text=True, timeout=600)       # sans checkpoint dans runs/ : initialisation ALEATOIRE (pas de --init)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:]); self.assertIn("initialise depuis" if src else "architecture", p.stdout)
        ck = r.rd / "ckpt_latest.pt"; self.assertTrue(ck.exists()); self.assertEqual(hashlib.sha256(ck.read_bytes()).hexdigest(), (r.rd / "ckpt_latest.pt.sha256").read_text().strip())
        self.assertEqual(json.loads((r.rd / "config.json").read_text())["args"]["maps"], "Pangaea"); self.assertEqual(r.result()["last"]["env_steps"], 8)


if __name__ == "__main__":
    unittest.main()
