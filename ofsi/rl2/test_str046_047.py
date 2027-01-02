"""STR-046 (grille non heritee d'un episode precedent) et STR-047 (manifeste : checkpoints des agents composes + SPAWNFEAT)."""
import sys, os, types, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np


def test_manifest_hashes_nested_agents_and_spawnfeat():
    from ofsi.rl2 import eval_resume as R
    d = tempfile.mkdtemp(); f1 = os.path.join(d, "a.pt"); f2 = os.path.join(d, "b.pt"); open(f1, "wb").write(b"A"); open(f2, "wb").write(b"B")
    a = types.SimpleNamespace(agent=f"switch:1:spawngreedy:{f1}|{f2}", horizon=4, seed0=1, maps="Europe", bots="20", difficulties="Medium", games=1)
    os.environ.__setitem__("OFSI_SPAWNFEAT", "share"); m1 = R.make_manifest(a, [])
    assert set(m1["agent_files_sha256"]) == {f1, f2} and m1["spawnfeat"] == "share"
    os.environ.__setitem__("OFSI_SPAWNFEAT", "legacy"); assert R.make_manifest(a, []) != m1
    os.environ.__setitem__("OFSI_SPAWNFEAT", "share"); open(f2, "wb").write(b"C"); assert R.make_manifest(a, [])["agent_files_sha256"][f2] != m1["agent_files_sha256"][f2]
    assert R.agent_files("teacher5") == []


def test_resume_refused_when_checkpoint_replaced_behind_prefixes():
    """STR-044/047 (integration manifeste + reprise) : un checkpoint REMPLACE au meme chemin derriere `spawngreedy:` puis derriere `switch:` (agent A et agent B)
    change le hash du manifeste et la reprise du .partial.jsonl est REFUSEE (code 4) ; sans remplacement, la reprise est acceptee."""
    import json
    from ofsi.rl2 import eval_resume as R
    os.environ["OFSI_SPAWNFEAT"] = "share"
    d = tempfile.mkdtemp(); f1 = os.path.join(d, "spawn.pt"); f2 = os.path.join(d, "gen.pt"); open(f1, "wb").write(b"S1"); open(f2, "wb").write(b"G1")
    for agent, victims in ((f"spawngreedy:{f1}", [f1]), (f"switch:1:spawngreedy:{f1}|{f2}", [f1, f2]), (f"switch:3:teacher5|greedy:{f2}", [f2])):
        for victim in victims:
            open(f1, "wb").write(b"S1"); open(f2, "wb").write(b"G1")
            a = types.SimpleNamespace(agent=agent, horizon=4, seed0=1, maps="Europe", bots="20", difficulties="Medium", games=1)
            out = os.path.join(d, f"o{abs(hash((agent, victim)))}"); part, meta = out + ".partial.jsonl", out + ".partial.meta.json"
            for p in (part, meta):
                if os.path.exists(p): os.remove(p)
            m0 = R.make_manifest(a, [{"_id": 1}]); assert R.load_partial(part, meta, m0) == []
            open(part, "w").write(json.dumps({"spec": {"_id": 1}, "end": "horizon"}) + "\n")
            assert len(R.load_partial(part, meta, R.make_manifest(a, [{"_id": 1}]))) == 1, "reprise identique : doit etre acceptee"
            open(victim, "wb").write(b"REMPLACE")
            m1 = R.make_manifest(a, [{"_id": 1}]); assert m1["agent_files_sha256"][victim] != m0["agent_files_sha256"][victim], (agent, victim)
            assert m1["agent_sha256"] is None and m0["agent_sha256"] is None      # le hash « historique » (agent = fichier) ne voit PAS les prefixes : seul agent_files_sha256 protege
            try: R.load_partial(part, meta, m1); raise AssertionError(f"reprise acceptee malgre {victim} remplace derriere {agent}")
            except SystemExit as e: assert e.code == 4, e.code


def test_start_resets_grid():
    import inspect
    from ofsi.rl2 import env2
    src = inspect.getsource(env2.Session.start).split("r = self.e.reset")[0]
    assert "self.grid = np.zeros" in src


def test_engine_session_reuse_no_grid_leak():
    """STR-046 (moteur reel) : Session reutilisee A->B ; l'observation d'apparition de B doit etre identique a celle d'une Session neuve B."""
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.teacher_v5 import TeacherV5
    cfgA = {"map": "Europe", "bots": 20, "difficulty": "Medium", "overtime": True}; cfgB = {"map": "Iceland", "bots": 20, "difficulty": "Medium", "overtime": True}
    reused = Session(20, 80)
    try:
        obs = reused.start(cfgA, "str046a"); st, costs, cands = reused.cur; A = TeacherV5(seed=1).act(obs, st, costs, cands); reused.apply(A); reused.spawn_wait()
        for _ in range(3): obs = reused.observe(); st, costs, cands = reused.cur; reused.apply(TeacherV5(seed=2).act(obs, st, costs, cands))
        obs = reused.observe(); assert float(np.abs(reused.grid).sum()) > 0, "precondition : la grille de A doit etre non nulle"
        ob = reused.start(cfgB, "str046b")
    finally: pass
    fresh = Session(20, 80)
    try: of = fresh.start(cfgB, "str046b")
    finally: pass
    try:
        assert np.array_equal(ob["grid"], of["grid"]), "fuite de la grille de l'episode precedent au spawn"
        for k in ("self", "players", "bank", "ptr_mask"): assert np.array_equal(ob[k], of[k]), k
    finally: reused.close(); fresh.close()


def test_checkpoint_records_and_checks_spawnfeat():
    """STR-047 : arch enregistre SPAWNFEAT ; un checkpoint entraine avec un autre profil est refuse, un ancien checkpoint sans champ reste chargeable."""
    from ofsi.rl2.model import PolicyV2
    from ofsi.rl2 import space as S
    m = PolicyV2(d=32, layers=1, heads=2, ff=64); assert m.arch["spawnfeat"] == S.SPAWNFEAT
    other = "share" if S.SPAWNFEAT == "legacy" else "legacy"
    try: PolicyV2(**{**m.arch, "spawnfeat": other}); raise SystemExit("refus attendu")
    except AssertionError: pass
    a = dict(m.arch); a.pop("spawnfeat"); PolicyV2(**a)


def test_float16_roundtrip_spawn_fields():
    """STR-047 : le descripteur de masse 'legacy' (~1e-7) se degrade en float16 (shards), le descripteur 'share' non."""
    shares = np.array([0.41, 0.45, 0.49, 0.31, 0.26], np.float32); legacy = shares / 1_000_000
    assert len(set(np.float16(shares).tolist())) == 5, "le descripteur share doit rester discriminant"
    assert len(set(np.float16(legacy).tolist())) < 5, "le descripteur legacy perd de la resolution en float16 (valeurs distinctes fusionnees)"


if __name__ == "__main__":
    for _n in [x for x in list(globals()) if x.startswith("test_")]: globals()[_n](); print("ok", _n)
