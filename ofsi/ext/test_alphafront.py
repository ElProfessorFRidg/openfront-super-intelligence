"""Tests de ofsi/ext/alphafront.py (spec : docs/SPEC_ALPHAFRONT.md). Sans moteur, sauf le test de fumee (1 partie courte) active par OFSI_ALPHAFRONT_SMOKE=1.
Les poids reels (hors depot) sont utilises quand ils sont presents ; sinon les tests qui en dependent sont sautes. La logique (observation, masques,
traduction, legalite, determinisme) est aussi testee avec des poids ALEATOIRES (graine fixe) injectes, independamment des fichiers tiers."""
import sys, os, json, pathlib, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
import pytest
import torch

torch.set_num_threads(1)
from ofsi.rl2 import space as S
from ofsi.ext import alphafront as AF

HAVE_W = all(os.path.isfile(os.path.join(AF.WEIGHTS_DIR, rel)) for rel, _ in AF.VARIANTS.values())
needs_w = pytest.mark.skipif(not HAVE_W, reason="poids josh-freeman absents (hors depot)")


def rand_sd(seed=0):
    g = torch.Generator().manual_seed(seed)
    return {k: torch.randn(*shp, generator=g) * 0.1 for k, shp in AF.SHAPES.items()}


def agent(seed=0, greedy=False, sd_seed=0):
    return AF.AlphaFrontAgent(seed=seed, greedy=greedy, state_dict=rand_sd(sd_seed))


# ------------------------------------------------------------------ etats synthetiques (format state2 + candidats) construits a la main
W = H = 64       # blk = ceil(64 / 32) = 2 tuiles par cellule, grille 32 x 32


def make_grid(mine=((10, 15), (10, 15)), foe=((10, 15), (15, 19)), water_cols=()):
    """Grille [4, 32, 32] : toute la carte en terre ; bloc a moi (lignes y0:y1, colonnes x0:x1), bloc ennemi ; colonnes d'eau optionnelles."""
    g = np.zeros((4, 32, 32), np.float32); g[0] = 1.0
    for c in water_cols: g[0, :, c] = 0.0
    (y0, y1), (x0, x1) = mine; g[1, y0:y1, x0:x1] = 1.0
    (y0, y1), (x0, x1) = foe; g[3, y0:y1, x0:x1] = 1.0
    return g


def player(pid, tiles, troops, border, allied=False, relation=2, ptype="BOT", can_attack=True):
    return {"id": pid, "type": ptype, "tiles": tiles, "troops": troops, "relation": relation, "allied": allied, "traitor": False, "immune": False, "theirRelation": 2,
            "border": border, "canAttack": can_attack, "canTrade": True, "embargoedByMe": False, "embargoesMe": False, "incomingRequest": False, "canAlly": False,
            "canEmoji": False, "canDonateGold": False, "canDonateTroops": False, "canTarget": False, "canBreak": False, "canEmbargo": False, "allianceInfo": None}


def make_state(tick=1000, gold=0, troops=50_000, units=None, players=None, out_att=None, inc_att=None, n_others=None):
    units = units or []
    cnt = {}
    for u in units: cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    players = players if players is not None else [player("A", 300, 20_000, True), player("B", 900, 80_000, False), player("C", 100, 5_000, True, allied=True)]
    me = {"id": "ME", "alive": True, "spawned": True, "immune": False, "traitor": False, "decaying": False, "gold": gold, "troops": troops, "maxTroops": 100_000, "tiles": 100,
          "borderTiles": 40, "tradeGold": 0, "trainGold": 0, "piracyGold": 0, "goldEarned": 0, "allies": [p["id"] for p in players if p["allied"]], "targets": [],
          "tradingPartners": 0, "canEmbargoAll": False, "boatsMax": 3, "boats": 0, "units": cnt, "incomingAllianceRequests": []}
    return {"tick": tick, "spawnPhase": False, "map": {"w": W, "h": H}, "win": {"landTiles": W * H, "thresholdTenths": 800, "canDeleteUnit": True}, "self": me, "units": units,
            "outgoingAttacks": out_att or [], "incomingAttacks": inc_att or [], "players": players, "nOthersAlive": len(players) if n_others is None else n_others,
            "othersSummary": {"count": 0, "tiles": 0, "troops": 0, "maxTroops": 0, "maxTiles": 0, "nations": 0}}


def unit(uid, t, x=20, y=20, upg=False): return {"id": uid, "type": t, "x": x, "y": y, "level": 1, "upgradable": upg}


def tile_cand(x, y, cost=100_000, shore=False): return {"tile": int(y * W + x), "x": x / W, "y": y / H, "shore": shore, "mag": 0.1, "border": False, "railOverlap": False, "cost": cost}


def full_obs(st, cands, grid, costs):
    ctx = {"land_total": W * H, "n_start": 1 + st["nOthersAlive"], "grid": grid}
    return S.build_obs(st, costs, cands, ctx)


COSTS = {"City": 125_000, "Port": 125_000, "Defense Post": 50_000, "Factory": 125_000, "SAM Launcher": 1_500_000, "Missile Silo": 1_000_000, "Warship": 250_000,
         "Atom Bomb": 750_000, "Hydrogen Bomb": 5_000_000, "MIRV": 35_000_000}


# ------------------------------------------------------------------ 1. formes, chargement sur, SHA
def test_shapes_constants():
    assert AF.OBS_DIM == 16 + 16 * 5 == 96 and AF.N_TYPE == 17 and AF.N_SLOT == 16 and AF.N_TROOP == 5
    assert AF.SHAPES["backbone.0.weight"] == (512, 96) and AF.SHAPES["action_type_head.weight"] == (17, 256)
    out = AF.Net(rand_sd()).forward(np.zeros(96, np.float32))
    assert out["action_type"].shape == (17,) and out["target"].shape == (16,) and out["troop"].shape == (5,) and isinstance(out["value"], float)


@needs_w
@pytest.mark.parametrize("variant", sorted(AF.VARIANTS))
def test_real_weights_load_and_sha(variant):
    rel, sha = AF.VARIANTS[variant]; p = os.path.join(AF.WEIGHTS_DIR, rel)
    assert AF.sha256_file(p) == sha
    sd = AF.load_weights(p, sha); assert {k: tuple(v.shape) for k, v in sd.items()} == AF.SHAPES
    a = AF.AlphaFrontAgent(variant=variant, seed=1); assert a.weights_sha256 == sha
    assert not str(pathlib.Path(a.weights_path).resolve()).startswith(str(pathlib.Path(__file__).resolve().parents[2]))      # jamais dans le depot


@needs_w
def test_sha_mismatch_refused_before_unpickling(monkeypatch):
    rel, sha = AF.VARIANTS["v19b"]; p = os.path.join(AF.WEIGHTS_DIR, rel)
    called = []
    monkeypatch.setattr(torch, "load", lambda *a, **k: called.append(1))
    AF._W_CACHE.clear()
    with pytest.raises(AF.WeightsRefused, match="SHA-256"): AF.load_weights(p, "0" * 64)
    assert not called, "torch.load ne doit PAS etre appele quand l'empreinte differe"


def test_sha_refused_on_other_file(tmp_path):
    f = tmp_path / "evil.pt"; f.write_bytes(b"not the weights")
    with pytest.raises(AF.WeightsRefused): AF.load_weights(f, AF.VARIANTS["v19b"][1])
    with pytest.raises(AF.WeightsRefused, match="introuvables"): AF.load_weights(tmp_path / "absent.pt", AF.VARIANTS["v19b"][1])


def test_wrong_shapes_refused(tmp_path):
    sd = rand_sd(); sd["backbone.0.weight"] = torch.zeros(512, 80)          # ancien format 80 entrees (log_training_obs.py) : refuse
    f = tmp_path / "w.pt"; torch.save(sd, f); sha = hashlib.sha256(f.read_bytes()).hexdigest()
    with pytest.raises(AF.WeightsRefused, match="forme"): AF.load_weights(f, sha)


# ------------------------------------------------------------------ 2. observation (§2) sur etats construits a la main
def test_observation_self_block():
    units = [unit(1, "Port"), unit(2, "Warship"), unit(3, "Warship"), unit(4, "Atom Bomb"), unit(5, "City")]
    st = make_state(tick=5000, gold=2_000_000, troops=30_000, units=units, out_att=[{"id": "a1", "target": "A", "troops": 10, "retreating": False}],
                    inc_att=[{"from": "A", "troops": 5, "retreating": False}, {"from": "B", "troops": 5, "retreating": True}])
    mem = {"tick0": 1000, "last_build": -1, "last_ok": True}
    v, nb, geo = AF.build_observation(st, {}, make_grid(), mem)
    assert v.shape == (96,) and v.dtype == np.float32
    np.testing.assert_allclose(v[:7], [100 / 4096, 0.3, 2.0, 100 / 4096, 0.2, 0.1, 5 / 20], rtol=1e-6)
    np.testing.assert_allclose(v[8:16], [0, 1, 0, 2 / 5, 1 / 5, 4000 / 1e5, -1, 1], rtol=1e-6)
    n_wild = sum(1 for n in nb if n["kind"] == "wild"); assert v[7] == pytest.approx((3 + n_wild) / 16)


def test_wilderness_components_and_sorting():
    st = make_state(); g = make_grid()
    geo = AF.grid_geometry(g, W, H); wild = AF.wilderness(geo)
    # bloc a moi : lignes 10..14, colonnes 10..14 ; ennemi a droite (colonnes 15..18) -> frange neutre en 4-voisinage : gauche, haut, bas = 3 composantes (coins non 4-connexes)
    assert len(wild) == 3
    for w in wild: assert w["tiles"] == 20       # 5 cellules x 4 tuiles neutres (min(20, 4 x 2 x 5 contacts = 40))
    v, nb, _ = AF.build_observation(st, {}, g, {"tick0": 1000})
    kinds = [(n["kind"], n["land"], n["tiles"]) for n in nb]
    assert [k[1] for k in kinds] == sorted([k[1] for k in kinds], reverse=True)       # voisins terrestres d'abord
    land = [k for k in kinds if k[1]]; assert [k[2] for k in land] == sorted([k[2] for k in land], reverse=True)       # puis tuiles decroissantes
    assert nb[0]["id"] == "A" and nb[1]["id"] == "C" and nb[-1]["id"] == "B"
    # slot 0 = A (300 tuiles, 20k troupes, relation 2, terrestre)
    np.testing.assert_allclose(v[16:20], [300 / 4096, 0.2, 2 / 3, 1.0], rtol=1e-6)
    w0 = 16 + 5 * 2; np.testing.assert_allclose(v[w0:w0 + 5], [20 / 4096, 0, 0, 1, 0], rtol=1e-6)      # pseudo-voisin sauvage : troupes 0, relation 0, terrestre, distance 0
    assert v[7] == pytest.approx((3 + 3) / 16)


def test_distance_feature():
    st = make_state(); g = make_grid()
    v, nb, geo = AF.build_observation(st, {"boat": [{"tile": 0, "x": 60, "y": 60, "owner": "B", "ownerType": "BOT", "landmass": 0, "landmassSize": 1, "src": 0, "ownerTiles": 9, "ownerTroops": 9}]}, g, {"tick0": 0})
    cents = AF.my_centroids(geo); assert len(cents) == 1
    cx, cy = cents[0]; assert cx == pytest.approx(25.0) and cy == pytest.approx(25.0)      # centre des cellules frontiere du bloc 10..14 (tuiles 20..29)
    A = next(n for n in nb if n["id"] == "A"); B = next(n for n in nb if n["id"] == "B")
    assert A["distance"] == pytest.approx((abs(31 - 25) + 0) / 128)        # cellule ennemie au contact la plus proche : colonne 15 -> x = 31
    assert B["distance"] == pytest.approx((35 + 35) / 128)                 # B : seul indice = candidat boat (60, 60)
    st2 = make_state(players=[player("Z", 10, 10, False)])
    _, nb2, _ = AF.build_observation(st2, {}, g, {"tick0": 0}); assert next(n for n in nb2 if n["id"] == "Z")["distance"] == 1.0      # rien de connu -> 1,0 (valeur par defaut de la reference)


def test_no_grid_no_wilderness():
    v, nb, geo = AF.build_observation(make_state(), {}, np.zeros((4, 32, 32), np.float32), {"tick0": 0})
    assert geo is None and all(n["kind"] == "player" for n in nb) and all(n["distance"] == 1.0 for n in nb)


def test_slot_truncation_and_count():
    pl = [player(f"P{i}", 10 + i, 100, i % 2 == 0) for i in range(30)]
    st = make_state(players=pl, n_others=45)       # 45 vivants, 30 listes par state2
    v, nb, _ = AF.build_observation(st, {}, make_grid(), {"tick0": 0})
    assert v[7] == pytest.approx((45 + 3) / 16)   # compte COMPLET (non borne a 1, comme la reference)
    assert all(np.isfinite(v)) and v[16 + 5 * 15 + 4] <= 1.0


# ------------------------------------------------------------------ 3. traduction (§5)
def _setup(**kw):
    st = make_state(**kw); g = make_grid()
    cands = {"boat": [{"tile": 3, "x": 40, "y": 40, "owner": "B", "ownerType": "BOT", "landmass": 0, "landmassSize": 10, "src": 1, "ownerTiles": 9, "ownerTroops": 9},
                      {"tile": 4, "x": 44, "y": 40, "owner": "C", "ownerType": "BOT", "landmass": 0, "landmassSize": 10, "src": 1, "ownerTiles": 9, "ownerTroops": 9}],
             "tiles_City": [tile_cand(20 + k, 20 + k) for k in range(10)], "tiles_Defense Post": [tile_cand(20 + k, 22) for k in range(10)],
             "tiles_Port": [tile_cand(20, 28, shore=True)], "upgrade": [{"id": 5, "type": "City", "level": 1, "x": 20, "y": 20, "cost": [100_000]}]}
    obs = full_obs(st, cands, g, COSTS)
    v, nb, geo = AF.build_observation(st, cands, g, {"tick0": 0})
    return st, cands, obs, AF.Translator(obs, st, cands, nb, geo, np.random.default_rng(0)), nb


def test_translate_attacks_and_fractions():
    st, cands, obs, tr, nb = _setup()
    iA = next(i for i, n in enumerate(nb) if n["id"] == "A"); iC = next(i for i, n in enumerate(nb) if n["id"] == "C"); iw = next(i for i, n in enumerate(nb) if n["kind"] == "wild")
    t, p, f = tr.translate(AF.A_ATTACK, iA, 4); assert t == S.T["ATTACK_PLAYER"] and p == S.OFF["players"][0] + 0 and f == pytest.approx(1.0)
    assert tr.translate(AF.A_ATTACK, iw, 0) == (S.T["ATTACK_NEUTRAL"], 0, pytest.approx(0.2))
    assert [round(tr.translate(AF.A_ATTACK, iA, b)[2], 6) for b in range(5)] == [0.2, 0.4, 0.6, 0.8, 1.0]
    assert tr.translate(AF.A_ATTACK, iC, 0) is None                     # allie : jamais attaque
    assert S.decode(*tr.translate(AF.A_ATTACK, iA, 1), st, cands, st["units"]) == {"type": "attack", "targetID": "A", "troops": 20_000}


def test_translate_boat_requires_port():
    st, cands, obs, tr, nb = _setup()
    iB = next(i for i, n in enumerate(nb) if n["id"] == "B")
    assert tr.translate(AF.A_BOAT, iB, 0) is None and not tr.target_ok(AF.A_BOAT, iB)        # pas de port -> refuse (executeur de reference)
    st, cands, obs, tr, nb = _setup(units=[unit(1, "Port")])
    iB = next(i for i, n in enumerate(nb) if n["id"] == "B")
    assert tr.translate(AF.A_BOAT, iB, 2) == (S.T["BOAT"], S.OFF["boat"][0] + 0, pytest.approx(0.6))


def test_translate_retreat_upgrade_delete_build():
    out = [{"id": "x1", "target": "A", "troops": 10, "retreating": False}, {"id": "x2", "target": None, "troops": 10, "retreating": False}]
    st, cands, obs, tr, nb = _setup(gold=300_000, units=[unit(1, "City"), unit(2, "Defense Post"), unit(3, "Transport")], out_att=out)
    assert tr.translate(AF.A_RETREAT, 0, 0) == (S.T["CANCEL_ATTACK"], S.OFF["myatt"][0] + 1, 0)        # DERNIERE attaque
    assert tr.translate(AF.A_UPGRADE, 0, 0) == (S.T["UPGRADE"], S.OFF["upgrade"][0], 0)
    assert tr.translate(AF.A_DELETE, 0, 0) == (S.T["DELETE_UNIT"], S.OFF["myunit"][0] + 1, 0)        # derniere unite SUPPRIMABLE (le transport ne l'est pas chez nous)
    t, p, _ = tr.translate(AF.A_CITY, 0, 0); j = p - S.OFF["tiles_City"][0]
    # ville : quintile le plus ELOIGNE de l'ennemi (contact a x = 31) -> parmi les 2 derniers apres tri par distance croissante
    d = sorted(range(10), key=lambda k: (min(abs((20 + k) - r[0]) + abs((20 + k) - r[1]) for r in AF.foe_contact_points(AF.grid_geometry(make_grid(), W, H))), k))
    assert t == S.T["BUILD_City"] and j in d[8:]
    t, p, _ = tr.translate(AF.A_DEFENSE, 0, 0); j = p - S.OFF["tiles_Defense Post"][0]; assert t == S.T["BUILD_Defense Post"]
    assert tr.translate(AF.A_SILO, 0, 0) is None                             # pas assez d'or / aucun candidat


# ------------------------------------------------------------------ 4. determinisme, glouton, legalite
def _random_world(rng):
    np_ = int(rng.integers(0, 20))
    pl = [player(f"P{i}", int(rng.integers(1, 5000)), int(rng.integers(0, 200_000)), bool(rng.random() < 0.5), allied=bool(rng.random() < 0.15),
                 relation=int(rng.integers(0, 4)), can_attack=bool(rng.random() < 0.8)) for i in range(np_)]
    units = [unit(k, str(rng.choice(["City", "Port", "Warship", "Missile Silo", "Transport", "Defense Post", "SAM Launcher", "Factory"])), int(rng.integers(0, 64)), int(rng.integers(0, 64))) for k in range(int(rng.integers(0, 8)))]
    out = [{"id": f"o{k}", "target": None, "troops": 5, "retreating": bool(rng.random() < 0.3)} for k in range(int(rng.integers(0, 4)))]
    st = make_state(tick=int(rng.integers(500, 20_000)), gold=int(rng.integers(0, 40_000_000)), troops=int(rng.integers(0, 300_000)), units=units, players=pl, out_att=out)
    ids = [p["id"] for p in pl] + [None]
    cands = {"boat": [{"tile": k, "x": int(rng.integers(0, 64)), "y": int(rng.integers(0, 64)), "owner": ids[int(rng.integers(len(ids)))], "ownerType": "BOT", "landmass": 0, "landmassSize": 5, "src": 0, "ownerTiles": 1, "ownerTroops": 1} for k in range(int(rng.integers(0, 6)))] if st["self"]["troops"] > 5000 else [],
             "nuke": [{"tile": k, "x": rng.random(), "y": rng.random(), "owner": ids[int(rng.integers(max(1, len(ids) - 1)))] if pl else None, "ownerTiles": 1, "kind": "City", "cost": 750_000} for k in range(int(rng.integers(0, 4)))],
             "warship": [{"tile": k, "x": rng.random(), "y": rng.random(), "cost": 250_000} for k in range(int(rng.integers(0, 4)))],
             "upgrade": [{"id": u["id"], "type": u["type"], "level": 1, "x": u["x"], "y": u["y"], "cost": [int(rng.integers(1, 2_000_000))]} for u in units if u["type"] in S.UPG_T]}
    for k in S.BUILD_KINDS:
        if st["self"]["gold"] >= COSTS[k]: cands["tiles_" + k] = [tile_cand(int(rng.integers(0, 64)), int(rng.integers(0, 64)), shore=bool(rng.random() < 0.3)) for _ in range(int(rng.integers(0, 16)))]
    y0, x0 = int(rng.integers(0, 28)), int(rng.integers(0, 28))
    g = make_grid(mine=((y0, y0 + 4), (x0, x0 + 4)), foe=((y0, y0 + 4), (min(31, x0 + 4), min(32, x0 + 7))), water_cols=[int(rng.integers(0, 32))] if rng.random() < 0.5 else [])
    return st, cands, full_obs(st, cands, g, COSTS)


def _run(ag, worlds):
    return [ag.act(o, st, COSTS, c) for st, c, o in worlds]


def test_determinism_seeded_and_greedy():
    rng = np.random.default_rng(123); worlds = [_random_world(rng) for _ in range(40)]
    a1, a2, a3 = _run(agent(seed=7), worlds), _run(agent(seed=7), worlds), _run(agent(seed=8), worlds)
    assert a1 == a2
    assert a1 != a3 or all(not x for x in a1)          # une autre graine change les tirages (sauf si tout est masque)
    # glouton : les 3 tetes sont deterministes (independantes de la graine) ; seule la tuile de construction (bande + tirage, comme la reference) en depend
    ga, gb = agent(seed=1, greedy=True), agent(seed=99, greedy=True)
    for st, c, o in worlds:
        ga.act(o, st, COSTS, c); la = (ga.last["type"], ga.last["target"], ga.last["troop"])
        gb.act(o, st, COSTS, c); lb = (gb.last["type"], gb.last["target"], gb.last["troop"])
        assert la == lb


@needs_w
def test_determinism_real_weights():
    rng = np.random.default_rng(5); worlds = [_random_world(rng) for _ in range(25)]
    for spec in ("ext:alphafront", "ext:alphafront:best"):
        from ofsi.rl2.league import make_agent
        assert _run(make_agent(spec, seed=11), worlds) == _run(make_agent(spec, seed=11), worlds)


def _check_legal(acts, st, cands, obs):
    assert len(acts) <= 1
    for t, p, par in acts:
        assert obs["type_mask"][t], f"type masque emis : {S.TYPES[t]}"
        if t not in S.NO_PTR: assert obs["ptr_mask"][t, p], f"pointeur masque emis : {S.TYPES[t]} {p}"
        assert S.decode(t, p, par, st, cands, st["units"]) is not None
        if S.USES_PARAM[t]: assert isinstance(par, float) and 0.1 <= par <= 1.0


@pytest.mark.parametrize("greedy", [False, True])
def test_never_illegal(greedy):
    rng = np.random.default_rng(2024); ag = agent(seed=3, greedy=greedy, sd_seed=4)
    for _ in range(300):
        st, c, o = _random_world(rng); _check_legal(ag.act(o, st, COSTS, c), st, c, o)
    d = ag.diag; assert d["decisions"] == 300 and d["emitted"] + d["noop"] + d["null_action"] == 300
    assert d["null_action"] == 0, d          # masques (reference ET exprimable) : aucune action nulle attendue sur ces etats


@needs_w
def test_never_illegal_real_weights():
    rng = np.random.default_rng(77)
    from ofsi.rl2.league import make_agent
    for spec in ("ext:alphafront:v19b", "ext:alphafront:best:greedy"):
        ag = make_agent(spec, seed=5)
        for _ in range(150):
            st, c, o = _random_world(rng); _check_legal(ag.act(o, st, COSTS, c), st, c, o)


def test_spawn_phase_uniform_legal():
    ag = agent(seed=0); pm = np.zeros((S.NT, S.NB), bool); o0 = S.OFF["spawn"][0]; pm[S.T["SPAWN"], o0 + 3] = pm[S.T["SPAWN"], o0 + 9] = True
    acts = [ag.act({"ptr_mask": pm, "type_mask": None}, {"spawnPhase": True}, {}, {})[0] for _ in range(20)]
    assert {a[1] for a in acts} <= {o0 + 3, o0 + 9} and all(a[0] == S.T["SPAWN"] for a in acts)


def test_feedback_memory():
    ag = agent(seed=0)
    st, cands, obs, tr, nb = _setup(gold=300_000)
    ag.act(obs, st, COSTS, cands); assert ag.mem["tick0"] == st["tick"]
    a = ag.last["type"]; assert ag.mem["last_ok"] == (a == AF.A_NOOP or ag.last["act"] is not None)
    assert ag.mem["last_build"] in ((1 if ag.last["act"] else -1) if (a in AF.BUILD_OF or a == AF.A_WARSHIP) else 0,)


def test_make_agent_registration_and_spec():
    from ofsi.rl2 import league
    assert AF.parse_spec("ext:alphafront") == ("v19b", False) and AF.parse_spec("ext:alphafront:best:greedy") == ("best", True)
    from ofsi.ext import make_ext_agent
    for bad in ("ext:alphafront:v20", "ext:other"):
        with pytest.raises(ValueError): make_ext_agent(bad)
    with pytest.raises(ValueError): AF.parse_spec("alphafront")
    if HAVE_W:
        a = league.make_agent("ext:alphafront:best:greedy", seed=3); assert isinstance(a, AF.AlphaFrontAgent) and a.variant == "best" and a.greedy and a.seed == 3


# ------------------------------------------------------------------ 5. fumee : 1 partie courte (moteur requis ; resultat NON interprete)
SMOKE = os.environ.get("OFSI_ALPHAFRONT_SMOKE") == "1"


@pytest.mark.skipif(not (SMOKE and HAVE_W), reason="fumee moteur : OFSI_ALPHAFRONT_SMOKE=1 (et poids presents)")
def test_smoke_one_short_game():
    from ofsi.rl2 import eval_big
    spec = {"map": "Iceland", "bots": 2, "difficulty": "Easy", "overtime": True, "_seed": "alphafront-smoke-0", "_id": 1}
    r = eval_big.play((spec, "ext:alphafront", 150))
    print("FUMEE", json.dumps({k: r.get(k) for k in ("end", "steps", "tick", "invalid_exec", "exec_n", "joueurs_depart", "secondes", "error")}, ensure_ascii=False))
    assert "error" not in r, r.get("error")
    assert r["steps"] <= 150 and r["invalid_exec"] == 0 and r["end"] != "spawn_failed"
