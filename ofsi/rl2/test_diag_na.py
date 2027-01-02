"""Tests des fonctions pures du diagnostic NorthAmerica (diag_na_tableau.py, diag_na_geo.py, diag_na_replay.py) : donnees synthetiques, sans moteur.
Lancer : PYTHONPATH=. python ofsi/rl2/test_diag_na.py   (ou python -m pytest ofsi/rl2/test_diag_na.py -q)"""
import os, sys, pathlib, math, json, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
for _k, _v in {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}.items(): os.environ.setdefault(_k, _v)
import numpy as np
from ofsi.rl2 import diag_na_tableau as T, diag_na_geo as G


def test_fisher_exact_reference_values():
    # valeurs de reference (R : fisher.test) : [[3,1],[1,3]] p = 0.4857 ; [[10,0],[0,10]] p = 1.0825e-05 ; table nulle p = 1
    assert abs(T.fisher_exact(3, 1, 1, 3) - 0.4857142857) < 1e-8
    assert abs(T.fisher_exact(10, 0, 0, 10) - 1.082508822e-05) < 1e-12
    assert abs(T.fisher_exact(2, 2, 2, 2) - 1.0) < 1e-12
    assert abs(T.fisher_exact(4, 22, 24, 40) - T.fisher_exact(24, 40, 4, 22)) < 1e-12      # symetrie lignes


def test_wilson_and_paired():
    lo, hi = T.wilson(5, 10); assert abs(lo - 0.2366) < 1e-3 and abs(hi - 0.7634) < 1e-3 and T.wilson(0, 0) == (None, None)
    x = [1, 1, 0, 0, 1, 0]; y = [1, 0, 1, 1, 0, 0]
    r = T.paired(x, y); assert r["tableau_n11_x_seul_y_seul_n00"] == [1, 2, 2, 1] and r["x"] == 3 and r["y"] == 3 and r["p_mcnemar_exact"] == 1.0
    r2 = T.paired([1] * 10 + [0] * 5, [0] * 10 + [0] * 5); assert r2["tableau_n11_x_seul_y_seul_n00"] == [0, 10, 0, 5] and abs(r2["p_mcnemar_exact"] - 2 / 2 ** 10) < 1e-12


def test_classify_all_branches():
    assert T.classify({"win": True, "end": "win"}) == ("victoire", None)
    assert T.classify({"win": False, "end": "dead", "steps": 120}) == ("mort", "precoce")
    assert T.classify({"win": False, "end": "dead", "steps": 900}) == ("mort", "tardive")
    assert T.classify({"win": False, "end": "horizon"}) == ("horizon", None)
    assert T.classify({"win": False, "end": "loss_winner_other", "survit": False}) == ("mort", "simultanee_fin")
    base = {"win": False, "end": "loss_winner_other", "survit": True}
    assert T.classify({**base, "tuiles_hist": [10, 100, 1000, 1000], "tuiles_finales": 500}) == ("survie_autre_vainqueur", "declin")
    assert T.classify({**base, "tuiles_hist": [10, 100, 1000, 1000, 1000, 1000], "tuiles_finales": 1050}) == ("survie_autre_vainqueur", "stagnation")
    assert T.classify({**base, "tuiles_hist": [10, 100, 200, 400, 800, 1600], "tuiles_finales": 1700}) == ("survie_autre_vainqueur", "croissance")


def test_divergence_persistent_and_padding():
    ref = {"tuiles_hist": [5000, 10000, 20000, 40000, 80000], "end": "win", "survit": True, "tuiles_finales": 80000}
    x = {"tuiles_hist": [5000, 9000, 9000, 9000], "end": "dead", "survit": False, "tuiles_finales": 0}
    d = T.divergence(x, ref); assert d == {"decision": 75, "sens": "ref>x"}                 # k=2 : 20000 >= 2*9000, puis mort -> 0
    y = {"tuiles_hist": [5000, 25000, 9000, 50000, 70000], "end": "win", "survit": True, "tuiles_finales": 70000}
    assert T.divergence(y, ref) is None                                                     # ecarts transitoires, non persistants
    assert T.divergence({"tuiles_hist": [100, 300]}, {"tuiles_hist": [100, 1000]}) is None   # sous le seuil min_tiles
    assert T.padded_hist({"tuiles_hist": [1, 2], "end": "loss_winner_other", "survit": True, "tuiles_finales": 7}, 4) == [1, 2, 7, 7]


def test_chutes_brutales_and_mirv_events():
    p = {"tuiles_hist": [100, 300, 400, 250, 260, 100, 90]}
    assert T.chutes_brutales(p, land=1000) == [100, 150]                  # 400 -> 250 (k=2 -> decision 100) ; 260 -> 100 (decision 150) ; 300 -> 400 non
    assert T.chutes_brutales(p, land=1500) == [100]                       # seuil 375 : 400 compte, 260 ignore
    assert T.chutes_brutales(p, land=2000) == []                          # seuil 500 : aucun
    from ofsi.rl2 import diag_na_replay as R
    sv = [{"i": 0, "tick": 1, "tuiles": 10, "ma_part_pm": 1, "part_meneur_pm": 2, "plus_gros_que_moi_listes": 0, "recensement": {"mirv_lances": 0, "irradiees": 5}},
          {"i": 5, "tick": 2, "tuiles": 9},
          {"i": 25, "tick": 3, "tuiles": 4, "recensement": {"mirv_lances": 1, "irradiees": 11}}]
    e = R.mirv_events(sv); assert len(e) == 1 and e[0]["mes_tuiles_avant"] == 10 and e[0]["mes_tuiles_apres"] == 4 and e[0]["delta_irradiees"] == 6 and e[0]["j_etais_le_plus_gros"]


def test_strate_and_auc():
    assert [T.strate(v) for v in (0, 6, 7, 21, 22)] == ["<=6", "<=6", "7-21", "7-21", ">21"]
    assert T.auc([3, 4], [1, 2]) == 1.0 and T.auc([1], [1]) == 0.5 and T.auc([], [1]) is None


def test_standardize_decomposition():
    ref = [{"strate": "<=6", "win": 1}] * 6 + [{"strate": "<=6", "win": 0}] * 4 + [{"strate": ">21", "win": 1}] * 2 + [{"strate": ">21", "win": 0}] * 8
    cand = [{"strate": ">21", "win": 1}] * 1 + [{"strate": ">21", "win": 0}] * 19
    r = T.standardize(ref, cand, B=200)
    assert r["ref_obs"] == 8 and r["cand_obs"] == 1 and abs(r["attendu"] - 4.0) < 1e-12           # 20 x 0,2
    assert abs(r["comp_position"] - 4.0) < 1e-12 and abs(r["comp_politique"] - 3.0) < 1e-12
    assert abs(r["comp_position"] + r["comp_politique"] - (r["ref_obs"] - r["cand_obs"])) < 1e-12 and r["strates_ref_vides"] == []
    lo, hi = r["attendu_ic95"]; assert lo <= 4.0 <= hi


def test_ledger_rates_ratio_of_sums():
    p1 = {"steps": 100, "ledger": {"BOAT": {"executees": 10, "acceptees": 5}, "ATTACK_PLAYER": {"executees": 20, "acceptees": 10, "efficaces": 15, "inefficaces": 5}}}
    p2 = {"steps": 300, "ledger": {"BOAT": {"executees": 30, "acceptees": 5}}}
    r = T.ledger_rates([p1, p2], types=("BOAT", "ATTACK_PLAYER", "UPGRADE"))
    assert r["decisions"] == 400 and abs(r["BOAT"]["par_100_dec"] - 10.0) < 1e-12 and abs(r["BOAT"]["acceptation"] - 0.25) < 1e-12 and r["BOAT"]["efficacite"] is None
    assert abs(r["ATTACK_PLAYER"]["par_100_dec"] - 5.0) < 1e-12 and abs(r["ATTACK_PLAYER"]["efficacite"] - 0.75) < 1e-12
    assert r["UPGRADE"]["par_100_dec"] == 0.0 and r["UPGRADE"]["acceptation"] is None


def test_death_profile():
    p = {"fin_trace": [{"tiles": 100, "troops": 50, "maxTroops": 100, "inc_troops": 0, "inc_from": [], "out_n": 1, "units": {}},
                       {"tiles": 10, "troops": 20, "maxTroops": 100, "inc_troops": 500, "inc_from": [{"type": "NATION"}, {"type": "BOT"}], "out_n": 0, "units": {}}]}
    d = T.death_profile(p); assert d["reserve_debut"] == 0.5 and d["inc_max_sur_troupes"] == 10.0 and d["attaquants"] == {"NATION": 1, "BOT": 1} and d["attaque_visible"]
    assert T.death_profile({"fin_trace": None}) is None


def _fake_map(tmp, land_rows, nations):
    d = pathlib.Path(tmp) / "fake"; d.mkdir(parents=True)
    H, W = len(land_rows), len(land_rows[0]); raw = np.zeros((H, W), np.uint8)
    for y, row in enumerate(land_rows):
        for x, ch in enumerate(row):
            if ch in "#M": raw[y, x] = (1 << 7) | (25 if ch == "M" else 3)
    (d / "map16x.bin").write_bytes(raw.tobytes())
    (d / "manifest.json").write_text(json.dumps({"map": {"width": W * 4, "height": H * 4, "num_land_tiles": int((raw >> 7).sum()) * 16},
                                                 "map16x": {"width": W, "height": H, "num_land_tiles": int((raw >> 7).sum())}, "nations": [{"coordinates": list(c)} for c in nations]}))
    return pathlib.Path(tmp)


def test_geo_voronoi_geodesic():
    rows = ["########",          # bande de terre 8 x 1 relie a une ile separee par l'eau
            "........",
            "###M...."]
    with tempfile.TemporaryDirectory() as tmp:
        md = _fake_map(tmp, rows, nations=[(7 * 4, 0)])          # nation a l'extremite droite de la bande (16x : x=7, y=0)
        g = G.Geo("fake", maps_dir=md)
        f = g.features(0, 0)                                      # apparition a gauche : cellule = x 0..3 (x=4 est a egale distance 4/3 ? d_agent(4)=4, d_nat(4)=3 -> nation)
        assert abs(f["vor_terre"] - 4 / 12) < 1e-12 and f["d_nation"] == 7 * 4 and f["nat_r200"] == 1
        f2 = g.features(0, 8)                                      # ile sans nation (y=2 en 16x) : toute l'ile (4 tuiles), montagne incluse
        assert abs(f2["vor_terre"] - 4 / 12) < 1e-12 and f2["d_nation"] is None and abs(f2["cout_moy"] - (16.5 * 3 + 25) / 4) < 1e-12
        cells, unr = g.nation_cells(); assert abs(cells[0] - 8 / 12) < 1e-12 and abs(unr - 4 / 12) < 1e-12


def test_forced_spawn_wrapper():
    from ofsi.rl2 import diag_na_replay as R
    from ofsi.rl2 import space as S
    calls = []
    class Base:
        t = "attr"
        def act(self, obs, st, costs, cands): calls.append(st.get("spawnPhase")); return [(S.T["SPAWN"], S.OFF["spawn"][0] + 0, 0)] if st.get("spawnPhase") else [(S.T["STOP"], None, None)]
    cands = {"spawn": [(1, 1, 0.5, 111), (2, 2, 0.5, 222), (3, 3, 0.5, 333)]}
    w = R.ForcedSpawn(Base(), 333, S)
    a = w.act({}, {"spawnPhase": True}, {}, cands); assert a == [(S.T["SPAWN"], S.OFF["spawn"][0] + 2, 0)] and w.applied and not w.missing
    assert w.act({}, {"spawnPhase": False}, {}, cands) == [(S.T["STOP"], None, None)] and calls == [True, False] and w.t == "attr"
    w2 = R.ForcedSpawn(Base(), 999, S); a2 = w2.act({}, {"spawnPhase": True}, {}, cands); assert a2[0][1] == S.OFF["spawn"][0] and w2.missing and not w2.applied
    assert R.compare_native({"end": "win", "tick": 5}, {"end": "win", "tick": 6}) == {**{k: True for k in R.COMPARE}, "tick": False}
    w3 = R.ForcedSpawn(Base(), None, S, every=2); assert w3.act({}, {"spawnPhase": True}, {}, cands)[0][1] == S.OFF["spawn"][0] and not w3.applied   # natif : ordres intacts
    st = {"spawnPhase": False, "tick": 100, "self": {"tiles": 50, "troops": 10, "maxTroops": 20, "gold": 3, "allies": ["a"]}, "nOthersAlive": 3,
          "players": [{"tiles": 80, "type": "NATION", "troops": 9, "border": True}, {"tiles": 40, "type": "BOT", "troops": 1, "border": False}],
          "othersSummary": {"maxTiles": 120, "maxTroops": 77}, "win": {"landTiles": 1000, "thresholdTenths": 600}, "incomingAttacks": [{"troops": 5, "retreating": False}, {"troops": 9, "retreating": True}], "outgoingAttacks": []}
    for _ in range(3): w3.act({}, st, {}, cands)
    assert [x["i"] for x in w3.suivi] == [0, 2]
    row = w3.suivi[0]
    assert row["meneur_tuiles"] == 120 and row["meneur_type"] == "NON_LISTE" and row["meneur_troupes"] == 77 and row["plus_gros_que_moi_listes"] == 2 and row["second_tuiles"] == 40
    w4 = R.ForcedSpawn(Base(), None, S, every=1, census=lambda: {"units": {"MIRV": 1}, "mirvs": 2, "fallout": 9, "alive": 5}, census_every=2)
    for _ in range(3): w4.act({}, st, {}, cands)
    assert [("recensement" in x) for x in w4.suivi] == [True, False, True] and w4.suivi[0]["recensement"] == {"unites": {"MIRV": 1}, "mirv_lances": 2, "irradiees": 9, "vivants": 5}
    def boom(): raise RuntimeError("x")
    w5 = R.ForcedSpawn(Base(), None, S, census=boom); w5.act({}, st, {}, cands); assert w5.suivi[0]["recensement"] == {"erreur": "RuntimeError"}
    assert row["ma_part_pm"] == 50.0 and row["part_meneur_pm"] == 120.0 and row["inc_n"] == 1 and row["inc_troupes"] == 5 and row["voisins_n"] == 1 and row["voisins_nations"] == 1 and row["allies_n"] == 1


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f): f(); n += 1; print("OK", k)
    print(f"{n}/{n} tests OK")
