"""Categorie 07 : replays en images reelles (format de trace 2), inspecteur propose/transmis/accepte/rejete/inconnu, retrocompatibilite avec le format 1,
decodage JS identique au Python, tournois round-robin (ext_arena) classes sur des resultats reels, et -- si le moteur est installe -- une vraie evaluation courte.
Lancer : python -m unittest distributed.tests.test_replay -v"""
import base64, json, os, pathlib, shutil, struct, subprocess, sys, tempfile, unittest, zlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
FIX = pathlib.Path(__file__).with_name("fixtures")
from ofsi.rl2 import replay_trace as RT

STATUSES = set(RT.STATUS)


def check_v1_contract(tc, d):
    """Contrat du format 1 (decisions) : doit rester vrai pour le format 2 (retrocompatibilite des lecteurs existants)."""
    tc.assertEqual(len(d["types"]), 32); tc.assertEqual(len(d["fracs"]), 5)
    for gid, g in d["games"].items():
        tc.assertEqual(g["cfg"]["_id"], int(gid)); prev = -1
        for step, prog, acts in g["steps"]:
            tc.assertGreater(step, prev); prev = step; tc.assertTrue(0 <= prog <= 1.2)
            for t, ptr, p in acts: tc.assertTrue(0 <= t < 32 and ptr >= 0 and p >= 0)


def check_v2(tc, d):
    tc.assertEqual(d["format"], 2); m = d["replay_meta"]; tc.assertEqual(m["v"], 1); tc.assertEqual(m["unit_types"], RT.UNIT_TYPES)
    s = m["surcout"]; tc.assertGreater(s["images"], 0); tc.assertLess(s["part_du_temps_mur"], 0.25)          # surcout mesure et borne
    for gid, g in d["games"].items():
        rp = g["replay"]; fr = rp["frames"]; tc.assertGreater(len(fr), 2); tc.assertLessEqual(len(fr), m["max_frames"] + 1)          # quota (+ image finale)
        tc.assertEqual([f["d"] for f in fr], sorted(f["d"] for f in fr)); tc.assertIsNotNone(rp["self"])
        for f in fr:
            own = RT.decode_owners(f["own"], rp["gw"], rp["gh"]); codes = set(own); tc.assertTrue(codes <= {0, 1} | {p[0] for p in f["p"]} | {int(k) for k in rp["names"]})
            for code, tiles, troops, gold, alive, allied in f["p"]: tc.assertTrue(str(code) in rp["names"] and tiles >= 0 and troops >= 0 and gold >= 0 and alive in (0, 1) and allied in (0, 1))
            for code, t, x, y, lvl in f["u"]: tc.assertTrue(0 <= t < len(RT.UNIT_TYPES) and 0 <= x < rp["W"] and 0 <= y < rp["H"])
        last = fr[-1]; me = [p for p in last["p"] if p[0] == rp["self"]]
        if me and me[0][1] > 0: tc.assertIn(rp["self"], set(RT.decode_owners(last["own"], rp["gw"], rp["gh"])))    # l'agent est visible sur sa carte
        tc.assertEqual(len(g["inspect"]), len(g["steps"]))
        for (ins, ctx), (_, _, acts) in zip(g["inspect"], g["steps"]):
            tc.assertEqual(len(ins), len(acts))
            for e in ins: tc.assertIn(e["s"], STATUSES); tc.assertEqual(e["tx"] == 0, e["s"] == "non_transmis"); tc.assertTrue(e["why"])
        sp = [e for ins, _ in g["inspect"] for e in ins if (e.get("it") or {}).get("type") == "spawn"]
        tc.assertTrue(all(e["s"] in ("accepte", "rejete") for e in sp))                                       # l'apparition est toujours tranchee (joueur cree ou non)
        if d["agent"] == "teacher": tc.assertEqual(sp[0]["s"], "accepte")


class Format(unittest.TestCase):
    def test_fixtures_v2_real(self):
        tot = 0
        for nm in ("trace_replay_teacher.json", "trace_replay_random.json"):
            p = FIX / nm; tot += p.stat().st_size; d = json.loads(p.read_text(encoding="utf-8")); check_v1_contract(self, d); check_v2(self, d)
        self.assertLess(tot, 300_000)

    def test_backward_compat_v1(self):
        d = json.loads((FIX / "trace_real_sample.json").read_text(encoding="utf-8")); check_v1_contract(self, d)
        self.assertNotIn("format", d); self.assertTrue(all("replay" not in g and "inspect" not in g for g in d["games"].values()))   # lecteurs : format absent = 1

    def test_paired_fixture_same_games(self):
        a, b = (json.loads((FIX / f"trace_replay_{x}.json").read_text()) for x in ("teacher", "random"))
        self.assertEqual(set(a["games"]), set(b["games"]))
        for k in a["games"]: self.assertEqual(a["games"][k]["cfg"], b["games"][k]["cfg"]); self.assertEqual(a["games"][k]["replay"]["gw"], b["games"][k]["replay"]["gw"])


class FakeE:
    def __init__(self): self.n = 0
    def call(self, cmd, **kw):
        self.n += 1; runs = struct.pack("<HHHH", 50, 0, 50, 2 + self.n % 3)
        return {"gw": 10, "gh": 10, "width": 100, "height": 100, "self": 2, "owners": base64.b64encode(runs).decode(),
                "stats": [[2, "moi", 50, 1000, 10, True, False, "a"], [3, "x", 0, 0, 0, False, False, "b"], [4, "y", 5, 7, 1, True, True, "c"]],
                "units": [[2, "Transport", 5, 5, 1], [4, "Trade Ship", 1, 1, 1]]}


class FakeSess:
    def __init__(self): self.e = FakeE(); self.last = {"state": {"tick": 42}}


class Recorder(unittest.TestCase):
    def test_quota_decimation_and_final(self):
        r = RT.Recorder(every=1, max_frames=8, size=40); s = FakeSess()
        for d in range(100):
            if r.due(d): r.capture(s, d)
        self.assertLessEqual(len(r.frames), 8); self.assertGreater(r.every, 1); self.assertGreater(r.dropped, 0)
        r.capture(s, 100, final=True); self.assertEqual(r.frames[-1]["fin"], 1); self.assertLessEqual(len(r.frames), 9)
        f = r.frames[0]; self.assertEqual(len(RT.decode_owners(f["own"], 10, 10)), 100); self.assertEqual([p[0] for p in f["p"]], [2, 4])     # joueur sans case exclu
        self.assertEqual(f["u"], [[2, RT.UT["Transport"], 5, 5, 1]]); self.assertEqual(r.to_json()["names"], {"2": "moi", "4": "y"})          # navires marchands exclus


def st(troops=1000, gold=500, tiles=10, atk=(), units=(), allies=(), targets=(), players=()):
    return {"self": {"troops": troops, "gold": gold, "tiles": tiles, "boats": sum(u["type"] == "Transport" for u in units), "allies": list(allies), "targets": list(targets), "spawned": True},
            "outgoingAttacks": list(atk), "units": list(units), "players": list(players)}


class Inspect(unittest.TestCase):
    def test_statuses(self):
        pre = st(); post = st(troops=600, atk=[{"id": "a1", "target": None, "troops": 300, "retreating": False}], units=[{"id": 9, "type": "Transport", "x": 3, "y": 4, "level": 1}])
        sent = [(1, 0, 2, {"type": "attack", "targetID": None, "troops": 300}), (3, 0, 1, {"type": "boat", "dst": 5, "troops": 150}), (2, 4, 1, None), (24, 1, 1, {"type": "donate_gold", "recipient": "p", "gold": 10})]
        ins, ctx = RT.inspect(sent, pre, post)
        self.assertEqual([e["s"] for e in ins], ["accepte", "accepte", "non_transmis", "inconnu"]); self.assertEqual(ins[0]["fx"]["troupes_observees"], 300)
        self.assertEqual(ins[1]["fx"]["transport"], 9); self.assertEqual(ctx, {"dT": -400, "dG": 0, "dC": 0})
        self.assertEqual(RT.inspect([(30, 0, 0, {"type": "spawn", "tile": 3})], {}, {"tick": 1})[0][0]["s"], "rejete")
        self.assertEqual(RT.inspect([(1, 0, 2, {"type": "attack", "targetID": None, "troops": 3})], pre, pre, ok=False)[0][0]["s"], "rejete")
        ally = RT.inspect([(19, 0, 0, {"type": "allianceRequest", "recipient": "q"})], pre, st(allies=["q"]))[0][0]; self.assertEqual(ally["s"], "accepte")
        same = RT.inspect([(23, 0, 0, {"type": "targetPlayer", "target": "q"})], st(targets=["q"]), st(targets=["q"]))[0][0]; self.assertEqual(same["s"], "inconnu")   # deja marque : pas un effet


class JSDecode(unittest.TestCase):
    def test_js_decoder_matches_python(self):
        if not shutil.which("node"): self.skipTest("Node absent")
        src = (ROOT / "distributed/coordinator/web/js/pages/arena.js").read_text(encoding="utf-8"); a = src.index("export async function decodeOwners"); b = src.index("async function ownersOf")
        fn = src[a:b].replace("export ", ""); d = json.loads((FIX / "trace_replay_teacher.json").read_text()); g = next(iter(d["games"].values())); rp = g["replay"]; f = rp["frames"][-1]
        py = RT.decode_owners(f["own"], rp["gw"], rp["gh"])
        code = fn + f"(async()=>{{const o=await decodeOwners({json.dumps(f['own'])},{rp['gw']},{rp['gh']});const fr={json.dumps([{'d': x['d']} for x in rp['frames']])};" \
            f"console.log(JSON.stringify({{sum:o.reduce((a,b)=>a+b,0),n:o.length,first:Array.from(o.slice(0,50)),at:[frameAt(fr,-5),frameAt(fr,{rp['frames'][3]['d']}),frameAt(fr,{rp['frames'][3]['d'] + 1}),frameAt(fr,1e9)]}}))}})()"
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30); r = json.loads(out.stdout or "null") if out.returncode == 0 else self.fail(out.stderr)
        self.assertEqual((r["sum"], r["n"], r["first"]), (sum(py), len(py), py[:50])); self.assertEqual(r["at"], [0, 3, 3, len(rp["frames"]) - 1])


class Tournament(unittest.TestCase):
    def test_standings_only_real_results(self):
        from distributed.coordinator.ext_arena import standings
        duels = [{"a": "A", "b": "B", "status": "succeeded", "result": {"n": 10, "a_wins": 6, "b_wins": 2}}, {"a": "A", "b": "C", "status": "running", "result": None},
                 {"a": "B", "b": "C", "status": "succeeded", "result": {"n": 10, "a_wins": 3, "b_wins": 3}}, {"a": "A", "b": "C", "status": "failed", "result": {"n": 10, "a_wins": 0, "b_wins": 9}}]
        rows = {r["agent"]: r for r in standings(["A", "B", "C"], duels)}
        self.assertEqual((rows["A"]["points"], rows["A"]["rang"], rows["A"]["en_attente"]), (1, 1, 2)); self.assertEqual(rows["B"]["points"], .5); self.assertEqual(rows["C"]["victoires"], 3)
        self.assertIsNone(standings(["X", "Y"], [{"a": "X", "b": "Y", "status": "queued", "result": None}])[0]["rang"])     # aucun resultat reel : aucun rang

    def test_round_robin_from_existing_paired_eval(self):
        from distributed.coordinator.server import App
        from distributed.coordinator import manual, extensions as EXT
        tmp = tempfile.mkdtemp(prefix="ofsi_arena_"); self.addCleanup(shutil.rmtree, tmp, True); app = App(pathlib.Path(tmp) / "c", "t" * 32)
        app.store.add_version({"version": "v1", "commit": "c" * 40, "compat": {}, "bundle_sha256": "b" * 64}, status="approved")
        base = app.planner.submit(manual.task_from_form({"preset": "paired", "params": {"agent_a": "teacher", "agent_b": "random", "maps": "heldout", "difficulties": "Easy", "per": 2, "seed0": 3000000, "trace": 2}}, app.store))["created"][0]
        with self.assertRaises(ValueError): EXT.dispatch(app, "POST", "/api/v1/x/arena/tournaments", {}, {"base_task": base, "agents": ["teacher"]}, "admin")
        code, r = EXT.dispatch(app, "POST", "/api/v1/x/arena/tournaments", {}, {"name": "T", "base_task": base, "agents": ["teacher", "random"]}, "admin")
        self.assertEqual((code, r["duels"]), (201, 1))
        rows = app.store.q("SELECT id,params FROM tasks WHERE experiment_id=?", (r["id"],)); p = json.loads(rows[0]["params"])
        self.assertEqual((p["seed0"], p["trace"], p["per"], p["maps"]), (3000000, 2, 2, "heldout"))                                        # memes parametres que la tache de base
        code, lst = EXT.dispatch(app, "GET", "/api/v1/x/arena/tournaments", {}, {}, "read"); t = lst["tournaments"][0]
        self.assertEqual((t["termines"], [x["rang"] for x in t["classement"]]), (0, [None, None]))
        with app.store.lock: app.store.db.execute("UPDATE tasks SET status='succeeded', result=? WHERE id=?", (json.dumps({"n": 8, "a_wins": 5, "b_wins": 1, "a_only": 4, "b_only": 0, "p": 0.125}), rows[0]["id"])); app.store.db.commit()
        code, t = EXT.dispatch(app, "GET", f"/api/v1/x/arena/tournaments/{r['id']}", {}, {}, "read"); self.assertEqual(code, 200)
        self.assertEqual([(x["agent"], x["rang"], x["points"]) for x in t["classement"]], [("teacher", 1, 1.0), ("random", 2, 0.0)])


@unittest.skipUnless((ROOT / "vendor/openfront-engine/node_modules").is_dir() and (ROOT / ".venv").is_dir(), "moteur non installe (./ofsi.sh setup)")
class RealEngine(unittest.TestCase):
    def test_real_evaluation_produces_frames_and_inspection(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, True); py = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
        env = {**os.environ, "PATH": str(ROOT / "tools/node24/node_modules/.bin") + os.pathsep + os.environ["PATH"]}
        r = subprocess.run([str(py), "-u", "ofsi/rl2/eval2.py", "--agent", "teacher", "--per", "1", "--difficulties", "Easy", "--maps", "heldout", "--bots", "12", "--envs", "4", "--max-steps", "40", "--seed0", "3100000",
                            "--trace", "1", "--frame-every", "3", "--frames-max", "6", "--frame-size", "48", "--trace-out", str(tmp / "t.json"), "--out", str(tmp / "e.json")], cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-800:] + r.stderr[-800:])
        d = json.loads((tmp / "t.json").read_text()); check_v1_contract(self, d); check_v2(self, d)
        g = next(iter(d["games"].values())); self.assertTrue(g["replay"]["frames"][-1].get("fin")); self.assertLessEqual(max(g["replay"]["gw"], g["replay"]["gh"]), 48)


if __name__ == "__main__":
    unittest.main()
