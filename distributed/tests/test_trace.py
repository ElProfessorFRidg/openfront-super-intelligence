"""Traces de decisions (inspecteur de parties) : format du fichier REEL produit par le moteur, branchement worker (arguments, artefact `trace`), validation du formulaire coordinateur,
divergence A/B (fonction JS), et -- si le moteur est installe (`./ofsi.sh setup`) -- une vraie evaluation tracee de bout en bout.
Lancer : python -m unittest distributed.tests.test_trace -v"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
FIX = pathlib.Path(__file__).with_name("fixtures") / "trace_real_sample.json"


class Format(unittest.TestCase):
    def test_real_fixture_is_consistent(self):
        d = json.loads(FIX.read_text(encoding="utf-8")); self.assertEqual(len(d["types"]), 32); self.assertEqual(len(d["fracs"]), 5); self.assertNotIn("EMOJI", d["fraction_types"])
        self.assertEqual(len(d["games"]), 3)
        for gid, g in d["games"].items():
            self.assertEqual(g["cfg"]["_id"], int(gid)); self.assertGreater(len(g["steps"]), 50); self.assertIn(g["end"], ("timeout", "win", "dead", "loss") if g["end"] else (None,))
            prev = -1
            for step, prog, acts in g["steps"]:
                self.assertGreater(step, prev); prev = step; self.assertTrue(0 <= prog <= 1)
                for t, ptr, p in acts: self.assertTrue(0 <= t < 32 and ptr >= 0 and 0 <= p < 64)
        first = next(iter(d["games"].values()))["steps"][0]; self.assertEqual(d["types"][first[2][0][0]], "SPAWN")           # toute partie commence par le choix du point d'apparition

    def test_worker_builds_trace_arguments_and_uploads_artifact(self):
        from distributed.worker import runners
        tmp = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, True)
        t = {"id": "t_x", "kind": "paired_eval", "params": {"agent_a": "teacher", "agent_b": "random", "maps": "heldout", "difficulties": "Easy", "per": 1, "trace": 2}}
        run = runners.Eval.__new__(runners.Eval); run.t = t; run.vdir = tmp; run.py = sys.executable; run.steps = []; run.build(None, False, {})
        cmds = [" ".join(map(str, s)) for s in run.steps]; self.assertEqual(len(cmds), 2)
        for c, w in zip(cmds, ("agent_a", "agent_b")): self.assertIn("--trace 2", c); self.assertIn(f"trace_{w}.json", c); self.assertIn("--trace-out", c)
        for _, p in run.traces: p.parent.mkdir(parents=True, exist_ok=True); p.write_text("{}")
        self.assertEqual([k for _, k in run.artifacts() if k == "trace"], ["trace", "trace"])
        t0 = dict(t, params={**t["params"], "trace": 0}); r0 = runners.Eval.__new__(runners.Eval); r0.t = t0; r0.vdir = tmp; r0.py = sys.executable; r0.steps = []; r0.build(None, False, {})
        self.assertNotIn("--trace-out", " ".join(map(str, r0.steps[0]))); self.assertEqual(r0.traces, [])                                    # sans trace : comportement inchange

    def test_coordinator_accepts_trace_field_with_bounds(self):
        from distributed.coordinator.manual import PRESETS
        f = next(x for x in PRESETS["eval"]["fields"] if x["key"] == "trace"); self.assertEqual((f["min"], f["max"], f["default"]), (0, 20, 0))

    def test_divergence_js(self):
        mod = ROOT / "distributed/coordinator/web/js/pages/arena.js"
        if not shutil.which("node"): self.skipTest("Node absent")
        code = "const firstDivergence=(sa,sb)=>{const n=Math.min(sa.length,sb.length);for(let i=0;i<n;i++)if(sa[i][0]!==sb[i][0]||JSON.stringify(sa[i][2])!==JSON.stringify(sb[i][2]))return i;return sa.length===sb.length?null:n};"
        src = mod.read_text(encoding="utf-8"); a = src.index("export function firstDivergence"); b = src.index("function timeline")
        self.assertIn(code[:60], code); fn = src[a:b].replace("export ", "")
        out = subprocess.run(["node", "-e", fn + "console.log(JSON.stringify([firstDivergence([[0,0,[[1,0,0]]],[1,0,[]]],[[0,0,[[1,0,0]]],[1,0,[]]]),firstDivergence([[0,0,[[1,0,0]]],[1,0,[]]],[[0,0,[[1,0,0]]],[1,0,[[2,3,1]]]]),firstDivergence([[0,0,[]]],[[0,0,[]],[1,0,[]]]),firstDivergence([],[])]))"], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(out.stdout), [None, 1, 1, None], out.stderr)


@unittest.skipUnless((ROOT / "vendor/openfront-engine/node_modules").is_dir() and (ROOT / ".venv").is_dir(), "moteur non installe (./ofsi.sh setup)")
class RealEngine(unittest.TestCase):
    def test_real_evaluation_produces_trace(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, True); py = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
        env = {**os.environ, "PATH": str(ROOT / "tools/node24/node_modules/.bin") + os.pathsep + os.environ["PATH"]}
        r = subprocess.run([str(py), "-u", "ofsi/rl2/eval2.py", "--agent", "teacher", "--per", "1", "--difficulties", "Easy", "--maps", "heldout", "--bots", "12", "--envs", "4", "--max-steps", "60", "--seed0", "3100000", "--trace", "2",
                            "--trace-out", str(tmp / "t.json"), "--out", str(tmp / "e.json")], cwd=ROOT, env=env, capture_output=True, text=True, timeout=600); self.assertEqual(r.returncode, 0, r.stdout[-800:] + r.stderr[-800:])
        d = json.loads((tmp / "t.json").read_text()); e = json.loads((tmp / "e.json").read_text()); self.assertEqual(len(d["games"]), 2)
        self.assertTrue(all(int(k) in {p["cfg"]["_id"] for p in e["parties"]} for k in d["games"]))                                           # les parties tracees sont bien des parties evaluees
        self.assertTrue(all(len(g["steps"]) >= 30 for g in d["games"].values()))


if __name__ == "__main__":
    unittest.main()
