"""Tests E1/E3 (STR-088 §A) : decodage d'apparition (spawn_decode), evaluateur (eval_e1e3), verdict pre-enregistre (e1e3_verdict).
Aucun moteur, aucune partie (donnees synthetiques ; checkpoint it3 reel si present, en lecture seule).
Lancer : PYTHONPATH=. python ofsi/rl2/test_spawn_decode.py"""
import os, sys, pathlib, json, copy, random as _random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
for _k, _v in {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}.items(): os.environ.setdefault(_k, _v)
import numpy as np
from ofsi.rl2 import spawn_decode as D, space as S

ROOT = pathlib.Path(__file__).resolve().parents[2]
CK = ROOT / "runs/_snap/spawn_it3_last.pt"


def synth_cands(n=64, W=2000, H=1000, seed=0, n_max=30):
    r = _random.Random(seed); tiles = sorted(r.sample(range(W * H), n)); out = []
    for k, t in enumerate(tiles): out.append((t % W, t // W, 0.4 if k % 2 == 0 and k < 2 * n_max else 0.01 * (1 + k % 5), t))
    return out, W, H


def spawn_obs(cands, W, H):
    from ofsi.rl2.env2 import Session
    s = Session.__new__(Session); s.W, s.H, s.land_total = W, H, 10 ** 6
    st = s._blank_state({"tick": 1}); ctx = {"land_total": 10 ** 6, "n_start": 1, "grid": np.zeros((4, S.G, S.G), np.float32)}
    return S.build_obs(st, {}, {"spawn": cands}, ctx), st


# ------------------------------------------------------------------ fonctions pures

def test_parse_spec():
    ck = "spawngreedy:runs/x.pt"
    assert D.parse_spec(f"spawndec:sample:{ck}") == ("sample", None, ck)
    assert D.parse_spec("spawndec:forced:reports/f.json:teacher5") == ("forced", "reports/f.json", "teacher5")
    assert D.parse_spec("spawndec:native:teacher5") == ("native", None, "teacher5")
    for bad in ("sample:" + ck, "spawndec:bogus:" + ck, "spawndec:sample:teacher5", "spawndec:argmax:runs/x.pt", "spawndec:forced:teacher5", "spawndec:tie_uniform:", "spawndec:tie_uniform:spawndec:argmax:" + ck):
        try: D.parse_spec(bad); raise AssertionError(bad)
        except ValueError: pass


def test_spawn_u_deterministic_uniform():
    assert D.spawn_u("bg91000001") == D.spawn_u("bg91000001") and D.spawn_u("bg91000001") != D.spawn_u("bg91000002")
    assert D.spawn_u("bg91000001") != D.spawn_u("bg91000001", salt="autre")
    u = np.array([D.spawn_u(f"bg{91000000 + k:08d}") for k in range(20000)]); assert 0 <= u.min() and u.max() < 1
    assert abs(u.mean() - 0.5) < 0.01 and all(abs((np.floor(u * 10) == b).mean() - 0.1) < 0.012 for b in range(10))


def test_softmax_matches_torch_categorical():
    import torch
    r = np.random.default_rng(1); sc = r.normal(size=64).astype(np.float32); valid = r.random(64) < 0.7
    m = np.where(valid, sc, np.float32(-1e9)); pt = torch.distributions.Categorical(logits=torch.tensor(m)).probs.double().numpy()
    p = D.softmax_valid(sc, valid); assert np.abs(p - pt).max() < 1e-6 and p[~valid].sum() == 0 and abs(p.sum() - 1) < 1e-12


def test_pick_cdf_exact_frequencies():
    p = np.array([0.0, 0.1, 0.0, 0.25, 0.65]); N = 100000; cnt = np.zeros(5)
    for k in range(N): cnt[D.pick_cdf(p, (k + 0.5) / N)] += 1
    assert np.abs(cnt / N - p).max() <= 1.0 / N + 1e-12 and cnt[0] == 0 and cnt[2] == 0


def test_tie_set_and_tie_uniform():
    c, W, H = synth_cands(); valid = np.ones(64, bool); valid[0] = False
    T = D.tie_set(c, valid); assert 0 not in T and all(c[i][2] == 0.4 for i in T) and len(T) == 29
    picks = [D.choose("tie_uniform", c, valid, (k + 0.5) / 2900)[0] for k in range(2900)]
    assert set(picks) == set(T) and all(picks.count(i) == 100 for i in T)


def test_argmax_and_forced_and_geo():
    c, W, H = synth_cands(); valid = np.ones(64, bool); sc = np.full(64, -1e9, np.float32); sc[:64] = np.linspace(0, 1, 64, dtype=np.float32); sc[5] = 3.0
    assert D.choose("argmax", c, valid, 0.3, scores=sc)[0] == 5
    assert D.choose("forced", c, valid, 0.3, forced_tile=c[7][3])[0] == 7
    try: D.choose("forced", c, valid, 0.3, forced_tile=-5); raise AssertionError("tuile absente acceptee")
    except RuntimeError: pass
    T = D.tie_set(c, valid); geo = {i: (1.0 if i in (T[3], T[9]) else 0.5) for i in T}
    got = {D.choose("geo_generic", c, valid, u, geo=geo)[0] for u in (0.1, 0.9)}; assert got == {T[3], T[9]}


def test_fast_geo_identical_to_diag_geo():
    """Cache par composante (iles sans nation) : memes descripteurs que diag_na_geo.Geo.features, y compris sur des tuiles d'iles."""
    from ofsi.rl2 import diag_na_geo as G
    g0 = G.Geo("NorthAmerica"); g1 = D.fast_geo("NorthAmerica"); land = g0.m["land"]; r = np.random.default_rng(2)
    ys, xs = np.nonzero(land); isl = np.nonzero(g0.dnat[ys, xs] < 0)[0]; main = np.nonzero(g0.dnat[ys, xs] >= 0)[0]
    pick = list(r.choice(isl, 6, replace=False)) + list(r.choice(main, 6, replace=False)); assert len(isl) > 0
    for k in pick:
        x, y = int(xs[k]) * G.SCALE + 1, int(ys[k]) * G.SCALE + 2; a, b = g0.features(x, y), g1.features(x, y)
        for f in ("vor_terre", "nat_r200", "nat_r400", "d_nation"): assert a[f] == b[f], (f, a, b)
        for f in ("cout_moy", "rivage"): assert (a[f] is None and b[f] is None) or abs(a[f] - b[f]) < 1e-9, (f, a, b)


# ------------------------------------------------------------------ separation des generateurs (deterministe)

def test_neural_modes_same_rng_and_legacy_argmax():
    """Pour chaque mode, l'etat RNG torch apres la decision d'apparition est IDENTIQUE a celui de l'agent legacy `spawngreedy` seul, et le tirage suivant aussi ;
    argmax == pointeur legacy ; native == pointeur legacy ; aucun mode ne consomme de tirage supplementaire."""
    if not CK.exists(): print("  (checkpoint it3 absent : test saute)"); return
    import torch
    from ofsi.rl2.league import make_agent
    c, W, H = synth_cands(); obs, st = spawn_obs(c, W, H); spec = "spawngreedy:" + str(CK)
    base = make_agent(spec, seed=4242); ref_acts = base.act(obs, st, {}, {"spawn": c}); ref_state = torch.get_rng_state().clone(); ref_next = torch.rand(8)
    forced = {"bgX": c[11][3]}; res = {}
    orig = D.geo_scores; D.geo_scores = lambda m, cands, idx: {i: float(i % 7) for i in idx}      # geo synthetique (pas de carte)
    try:
        for mode in ("native", "argmax", "sample", "tie_uniform", "geo_generic", "forced"):
            a = D.SpawnDecodeAgent(make_agent(spec, seed=4242), mode, "bgX", map_name="synth", forced=forced)
            acts = a.act(obs, st, {}, {"spawn": c}); assert torch.equal(torch.get_rng_state(), ref_state), mode
            assert torch.equal(torch.rand(8), ref_next), mode
            assert [x for j, x in enumerate(acts) if j != 0] == [x for j, x in enumerate(ref_acts) if j != 0], mode      # ordres hors SPAWN inchanges
            res[mode] = acts[0][1] - S.OFF["spawn"][0]; assert a.log["indice_choisi"] == res[mode] and a.log["tuile_choisie"] == c[res[mode]][3]
            assert a.act(obs, st, {}, {"spawn": c}) is not None and a.log["indice_choisi"] == res[mode]           # une seule decision d'apparition journalisee
    finally: D.geo_scores = orig
    legacy = ref_acts[0][1] - S.OFF["spawn"][0]
    assert res["argmax"] == legacy and res["native"] == legacy and res["forced"] == 11
    assert res["tie_uniform"] in D.tie_set(c, np.ones(64, bool))


def test_teacher_rng_no_shift():
    from ofsi.rl2.league import TeacherAgent
    from ofsi.rl2.teacher_v5 import TeacherV5
    c, W, H = synth_cands(); obs, st = spawn_obs(c, W, H)
    nat = TeacherAgent(TeacherV5, 17); a0 = nat.act(obs, st, {}, {"spawn": c}); s0 = nat.t.rng.getstate()
    for mode, kw in (("native", {}), ("tie_uniform", {}), ("forced", {"forced": {"bgY": c[3][3]}})):
        w = D.SpawnDecodeAgent(TeacherAgent(TeacherV5, 17), mode, "bgY", **kw); a = w.act(obs, st, {}, {"spawn": c})
        assert w.t.rng.getstate() == s0, mode
        if mode == "native": assert a == a0
    try: D.SpawnDecodeAgent(TeacherAgent(TeacherV5, 1), "sample", "bgY"); raise AssertionError("sample accepte sans reseau")
    except ValueError: pass


def test_permutation_invariance_real_checkpoint():
    if not CK.exists(): print("  (checkpoint it3 absent : test saute)"); return
    from ofsi.rl2.e1_spawn_offline import Model, permute_obs
    m = Model(str(CK)); c, W, H = synth_cands(seed=3); obs, _ = spawn_obs(c, W, H); sc = D.neural_spawn_scores(m, obs)
    perm = np.random.default_rng(5).permutation(64); op, cp = permute_obs(obs, c, perm); sc2 = D.neural_spawn_scores(m, op)
    assert np.abs(sc2[:64] - sc[perm]).max() < 1e-5                         # score de l'emplacement j = score de l'ancien candidat perm[j]
    assert cp[int(np.argmax(sc2[:64]))][3] == c[int(np.argmax(sc[:64]))][3]


# ------------------------------------------------------------------ evaluateur

def test_eval_e1e3_seed_guard_and_manifest():
    from ofsi.rl2 import eval_e1e3 as E, eval_resume as R, eval_big as EB
    try: E.main(["--agent", "spawndec:native:teacher5", "--maps", "Asia", "--bots", "20", "--games", "1", "--seed0", "78000000", "--out", "/nonexistent/x.json"]); raise AssertionError("bloc 78 M accepte")
    except SystemExit as e: assert "non autorise" in str(e)
    try: E.main(["--agent", "spawndec:sample:teacher5", "--maps", "Asia", "--bots", "20", "--games", "1", "--seed0", "91000000", "--out", "/nonexistent/x.json"]); raise AssertionError("spec invalide acceptee")
    except ValueError: pass
    assert not any("SPAWN" in k for k in R.PERF_DEFAULTS)                   # le mode d'apparition n'est PAS un drapeau d'environnement (identite H6 inchangee)
    class A_: pass
    a = A_(); a.horizon, a.seed0, a.maps, a.bots, a.difficulties, a.games = 2500, 91000000, "Asia", "20", "Medium", 1
    sp = EB.specs(["Asia"], [20], ["Medium"], 1, 91000000)
    a.agent = "spawndec:sample:spawngreedy:" + str(CK); m1 = R.make_manifest(a, sp)
    a.agent = "spawndec:argmax:spawngreedy:" + str(CK); m2 = R.make_manifest(a, sp)
    assert m1["agent"] != m2["agent"] and (not CK.exists() or str(CK) in m1["agent_files_sha256"])        # changer de mode = manifeste different = reprise refusee
    ids = E.module_ids(); assert len(ids["spawn_decode_sha256"]) == 64 and ids["schema"] == E.SCHEMA


# ------------------------------------------------------------------ verdict pre-enregistre (synthetique)

def _arm_report(V, bras, bloc, fwin, fsurv, tile_fn):
    sp = V.bloc_specs(bloc); mode = V.PLAN["bras"][bras].split(":")[1]; parties = []
    for sd, s in sp.items():
        t = tile_fn(bras, sd); parties.append({"spec": dict(s), "win": fwin(bras, s), "survit": fsurv(bras, s), "end": "win", "tuiles_hist": [10, 20, 30, 40, 50, 60, 70, 80], "part_territoire": 0.2, "rang": 2, "secondes": 100,
                                               "spawn_decodage": {"mode": mode, "tuile_choisie": t}, "integrite": {"agent": V.PLAN["bras"][bras], "spawn_choisie": {"tile": t, "x": t % 1000, "y": t // 1000}}})
    return {"agent": V.PLAN["bras"][bras], "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine", "code": {"git_dirty": False, "engine_commit": "e", "adapter_sha256": "a"},
            "profil": {"perf": {**V.PLAN["perf_requis"]}}, "spawn_decode": {"schema": "x"}, "parties": parties}


class _Geo:
    m = {"W_full": 1000, "H_full": 1000}
    def features(self, x, y): return {"nat_r400": (x // 10) % 30, "vor_terre": 0.01, "cout_moy": 17.0}


def _tiles(bras, sd):
    k = int(sd[2:]) % 1000
    return {"A0": 1000 + k, "B2": 1000 + k, "B0": 2000 + k, "B3": 2000 + k, "A1": 3000 + k, "B1": 3000 + k, "A2": 4000 + k, "A3": 5000 + k}[bras]


def test_verdict_success_guard_refusals_futility():
    from ofsi.rl2 import e1e3_verdict as V
    h = lambda s: int(s["_seed"][2:]) % 100
    win = lambda b, s: (h(s) < 40) if b == "A2" else (h(s) < 15)                # A2 : +25 pts partout
    surv = lambda b, s: h(s) < 70
    mk = lambda fw=win, fs=surv, tf=_tiles: (lambda b, bl: _arm_report(V, b, bl, fw, fs, tf))
    r = V.run({"stage": "final"}, loader=mk(), geo_factory=lambda m: _Geo())
    assert r["E1"]["par_mode"]["A2"]["succes"] and not r["E1"]["par_mode"]["A1"]["succes"] and "A2" in r["E1"]["conclusion"]
    assert r["E3"]["conclusion"].startswith("E3_AUCUN") and r["secondaire"]["echange_2x2_NA"]["n"] == 300
    assert r["secondaire"]["couverture"]["A0"]["NorthAmerica"]["n"] == 300
    # garde-fou CTRL : A2 meilleur sur NA mais survie CTRL degradee de > 5 pts -> pas de succes
    surv2 = lambda b, s: (h(s) < 60) if (b == "A2" and s["map"] != "NorthAmerica") else h(s) < 70
    r2 = V.run({"stage": "final"}, loader=mk(fs=surv2), geo_factory=lambda m: _Geo()); assert not r2["E1"]["par_mode"]["A2"]["succes"] and "CTRL" in " ".join(r2["E1"]["par_mode"]["A2"]["motifs"])
    # REFUS : agent different, paire absente, tuile P_c incoherente, git sale
    def bad_agent(b, bl): d = mk()(b, bl); d["agent"] = "x" if b == "A1" else d["agent"]; return d
    def missing(b, bl): d = mk()(b, bl); d["parties"] = d["parties"][:-1] if b == "B1" else d["parties"]; return d
    def dirty(b, bl): d = mk()(b, bl); d["code"]["git_dirty"] = (b == "A0"); return d
    tiles_bad = lambda b, sd: _tiles(b, sd) + (1 if b == "B1" else 0)
    for ld in (bad_agent, missing, dirty, mk(tf=tiles_bad)):
        try: V.run({"stage": "final"}, loader=ld, geo_factory=lambda m: _Geo()); raise AssertionError("pas de refus")
        except V.Refus: pass
    # plan de tuiles hors ligne : conforme -> accepte ; une tuile differente -> REFUS
    import tempfile
    allseeds = {sd for bl in V.PLAN["blocs"] for sd in V.bloc_specs(bl)}
    plan = {sd: {b: _tiles(b, sd) for b in V.PLAN["bras"]} for sd in allseeds}
    with tempfile.TemporaryDirectory() as td:
        pf = pathlib.Path(td) / "plan.json"; pf.write_text(json.dumps({"tuiles": plan}))
        V.run({"stage": "futilite", "plan_tuiles": str(pf)}, loader=mk())
        sd0 = sorted(V.bloc_specs("NA1"))[5]; plan[sd0]["A2"] += 7; pf.write_text(json.dumps({"tuiles": plan}))
        try: V.run({"stage": "futilite", "plan_tuiles": str(pf)}, loader=mk()); raise AssertionError("tuile hors plan acceptee")
        except V.Refus: pass
    # futilite : A1 et A2 <= A0 sur NA1 -> arret ; A2 meilleur -> pas d'arret
    f = V.run({"stage": "futilite"}, loader=mk(fw=lambda b, s: h(s) < 15)); assert f["arret_futilite"]
    f2 = V.run({"stage": "futilite"}, loader=mk()); assert not f2["arret_futilite"]
    # E1 arrete : A2 non requis
    r3 = V.run({"stage": "final", "e1_arrete": True}, loader=mk(), geo_factory=lambda m: _Geo()); assert r3["E1"]["conclusion"].startswith("E1_ARRETE")
    assert len(V.PLAN_SHA256) == 64


if __name__ == "__main__":
    fails = 0
    for k, f in list(globals().items()):
        if k.startswith("test_") and callable(f):
            try: f(); print("OK  ", k)
            except Exception as e:
                import traceback; fails += 1; print("FAIL", k, repr(e)); traceback.print_exc()
    print(f"{sum(1 for k in globals() if k.startswith('test_')) - fails}/{sum(1 for k in globals() if k.startswith('test_'))} tests OK"); sys.exit(1 if fails else 0)
