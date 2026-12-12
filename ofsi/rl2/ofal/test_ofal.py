"""Tests OFAL-lite : chaque scanner est teste avec un DEFAUT INJECTE (doit le signaler) et un TEMOIN sans defaut (ne doit rien signaler).
Aucun moteur, aucun fichier ecrit. Lancer : nice -n 19 python -m pytest -q ofsi/rl2/ofal/test_ofal.py"""
import json, pathlib
import numpy as np
import pytest
from ofsi.rl2.ofal import scanners as SC

ROOT = pathlib.Path(__file__).resolve().parents[3]
T = SC.T


def test_types_match_space():
    from ofsi.rl2 import space as S
    assert SC.TYPES == list(S.TYPES[:32]) and SC.NO_PTR == set(S.NO_PTR) and SC.M_SUB == S.M_SUB


# ---------------- A : decision d'apparition ----------------
def party(exec_n, ledger, end="win", fin_acts=None, inval=0, pid=1):
    p = {"spec": {"_id": pid, "_seed": f"bg{pid}", "map": "Europe", "bots": 20}, "end": end, "exec_n": exec_n, "invalid_exec": inval, "ledger": ledger, "fin_trace": None}
    if fin_acts is not None: p["fin_trace"] = [{"step": 9, "tiles": 5, "troops": 10, "maxTroops": 100, "gold": 0, "units": {}, "acts": fin_acts}]
    return p


LED = {"ATTACK_NEUTRAL": {"selectionnees_ledger": 5, "executees": 5, "acceptees": 2, "rejetees_ou_sans_effet": 3}}


def test_a_bench_witness_and_defect():
    clean = [party(6, LED), party(8, LED, end="dead", fin_acts=["ALLY_REQUEST", "BOAT"], pid=2)]          # 1 + 5 (+2 derniere decision)
    r = SC.a_spawn_orders_bench(clean); assert r["n_anomalies"] == 0 and r["stats"]["distribution_extras"] == {"0": 2}
    bad = [party(8, LED, inval=1), party(10, LED, end="dead", fin_acts=["ALLY_REQUEST", "BOAT"], pid=2)]   # 2 ordres parasites a l'apparition
    r = SC.a_spawn_orders_bench(bad); assert r["n_anomalies"] == 2 and all(a["extras"] == 2 for a in r["anomalies"])
    r = SC.a_spawn_orders_bench([party(4, LED)]); assert r["anomalies"][0]["code"] == "A_comptabilite_incoherente"


def test_a_traj():
    ok = ("ok", {"trajectoire": [{"d": 0, "spawnPhase": True, "acts": ["SPAWN"]}, {"d": 1, "acts": ["EMBARGO_ALL_ON"]}]})        # embargo HORS apparition : pas une anomalie A
    bad = ("bad", {"decisions": [{"decision": 0, "spawnPhase": True, "actions": [{"type": "SPAWN"}, {"type": "EMBARGO_ALL_ON"}]}]})
    assert SC.a_spawn_orders_traj([ok])["n_anomalies"] == 0
    r = SC.a_spawn_orders_traj([ok, bad]); assert r["n_anomalies"] == 1 and r["anomalies"][0]["extras"] == ["EMBARGO_ALL_ON"]


# ---------------- A/B shard ----------------
NB = 8


def shard(rows):
    """rows = [(type_mask_set, {t: [ptr legaux]}, labels[(t,p)*3], executes[(t,p)*3], src, ep, step)] -> dict au format collect_v2 (masques compresses)."""
    N = len(rows); tm = np.zeros((N, SC.NT), np.uint8); pm = np.zeros((N, SC.NT, NB), np.uint8)
    for i, r in enumerate(rows):
        for t in r[0]: tm[i, t] = 1
        for t, ps in r[1].items(): pm[i, t, ps] = 1
    z = {"type_mask": np.packbits(tm, axis=1), "ptr_mask": np.packbits(pm.reshape(N, -1), axis=1),
         "types": np.array([[a[0] for a in r[2]] for r in rows]), "ptrs": np.array([[a[1] for a in r[2]] for r in rows]),
         "x_types": np.array([[a[0] for a in r[3]] for r in rows]), "x_ptrs": np.array([[a[1] for a in r[3]] for r in rows]),
         "src": np.array([[r[4]] * 3 for r in rows], np.int8), "ep": np.array([r[5] for r in rows], np.int32), "step": np.array([r[6] for r in rows], np.int32)}
    return z


S0 = (T["STOP"], 0)
SPAWN_ROW = ({T["SPAWN"]}, {T["SPAWN"]: [1, 2]}, [(T["SPAWN"], 1), S0, S0])
GAME_MASK = ({T["STOP"], T["ATTACK_NEUTRAL"], T["BOAT"]}, {T["BOAT"]: [3]})


def test_shard_witness_clean():
    z = shard([(*SPAWN_ROW, [(T["SPAWN"], 1), S0, S0], 1, 1, 0), (*GAME_MASK, [(T["BOAT"], 3), (T["ATTACK_NEUTRAL"], 0), S0], [(T["BOAT"], 3), S0, S0], 1, 1, 1)])
    res, oa, ob = SC.a_b_shard("t", z)
    assert oa == [] and ob == [] and res["lignes_apparition"] == 1 and res["F_src0_execute_vs_etiquette"]["divergentes"] == 0


def test_shard_defects():
    z = shard([(*SPAWN_ROW, [(T["SPAWN"], 1), (T["EMBARGO_ALL_ON"], 0), (T["ALLY_EXTEND"], 5)], 1, 1, 0),          # A + B : parasites a l'apparition
               (*GAME_MASK, [(T["BOAT"], 3), S0, S0], [(T["BOAT"], 4), S0, S0], 1, 1, 1),                              # B : pointeur hors masque
               (*GAME_MASK, [(T["BOAT"], 3), S0, S0], [(T["ATTACK_NEUTRAL"], 0), (T["ATTACK_NEUTRAL"], 0), S0], 1, 1, 2),   # B : doublon
               (*GAME_MASK, [(T["BOAT"], 3), S0, S0], [(T["UPGRADE"], 0), S0, S0], 0, 1, 3)])                          # B (type hors masque) + F (src 0 != etiquette)
    res, oa, ob = SC.a_b_shard("t", z)
    assert res["A_execute"]["lignes"] == 1 and res["A_etiquette"]["lignes"] == 0 and len(oa) == 1
    d = res["B_execute"]["detail"]
    assert d["EMBARGO_ALL_ON|hors_masque|apparition|1"] == 1 and d["ALLY_EXTEND|hors_masque|apparition|1"] == 1
    assert d["BOAT|pointeur|jeu|1"] == 1 and d["ATTACK_NEUTRAL|doublon|jeu|1"] == 1 and d["UPGRADE|hors_masque|jeu|0"] == 1
    assert res["B_etiquette"]["violations"] == 0 and res["F_src0_execute_vs_etiquette"]["divergentes"] == 1


def test_coverage_shard():
    z = shard([(*GAME_MASK, [(T["BOAT"], 3), S0, S0], [(T["ATTACK_NEUTRAL"], 0), S0, S0], 1, 1, 1)])
    c = SC.c_coverage_shard([SC.shard_rows(z)])
    assert c["par_type"]["BOAT"]["etiquettes"] == 1 and c["par_type"]["ATTACK_NEUTRAL"]["executes_eleve"] == 1 and c["legaux_jamais_etiquetes"] == ["ATTACK_NEUTRAL"]


def test_self_embargo_shard():
    N, P = 20, 30
    def mk(frac_emb, ep):
        pl = np.zeros((N, P, 28), np.float16); k = int(round(frac_emb * P)); pl[:, :k, SC.EMB_BY_ME] = 1
        return {"players": pl, "pmask": np.packbits(np.ones((N, 64), np.uint8)[:, :64] * np.r_[np.ones(P), np.zeros(64 - P)].astype(np.uint8), axis=1),
                "ep": np.full(N, ep, np.int32), "step": np.arange(N, dtype=np.int32)}
    r = SC.f_self_embargo_shard([("ok", mk(0.0, 1)), ("bad", mk(1.0, 2))])
    assert r["n_unites"] == 2 and [a["episode"] for a in r["anomalies"]] == [2]


# ---------------- B benchmark / trace ----------------
def test_b_decode_bench():
    assert SC.b_decode_bench([party(6, LED)])["n_anomalies"] == 0
    bad = party(6, {"EMOJI": {"selectionnees_ledger": 1}}, inval=1)
    r = SC.b_decode_bench([bad]); assert r["n_anomalies"] == 1 and r["stats"]["non_executes_par_type"] == {"EMOJI": 1}


def test_b_mask_trace():
    ok = ("ok", {"decisions": [{"decision": 3, "actions": [{"type": "BOAT", "type_disponible": True, "statut": "execute"}]}]})
    bad = ("bad", {"decisions": [{"decision": 0, "spawnPhase": True, "actions": [{"type": "ALLY_EXTEND", "type_disponible": False, "statut": "invalide"}]}]})
    assert SC.b_mask_trace([ok])["n_anomalies"] == 0
    assert SC.b_mask_trace([ok, bad])["stats"]["par_type_phase_statut"] == {"ALLY_EXTEND|apparition|invalide": 1}


# ---------------- C ----------------
def test_c_coverage_bench():
    a = [party(6, {"BOAT": {"selectionnees_ledger": 2}, "UPGRADE": {"selectionnees_ledger": 1}})]
    b = [party(6, {"BOAT": {"selectionnees_ledger": 3}, "UPGRADE": {"selectionnees_ledger": 0}})]
    r = SC.c_coverage_bench({"a": a, "b": b})
    assert r["agents"]["a"]["n_hors_apparition"] == 2 and r["agents"]["b"]["n_hors_apparition"] == 1 and r["differences"]["a_sans_b"] == ["UPGRADE"]
    assert "BUILD_Warship" in r["jamais_emis_par_aucun"] and "BOAT" not in r["jamais_emis_par_aucun"]


# ---------------- D ----------------
def test_d_attribution():
    ok = [party(6, {"ATTACK_PLAYER": {"selectionnees_ledger": 4, "executees": 4, "acceptees": 3, "rejetees_ou_sans_effet": 1, "efficaces": 2, "inefficaces": 1}})]
    assert SC.d_attribution_bench(ok)["n_anomalies"] == 0
    bad = [party(6, {"ATTACK_PLAYER": {"selectionnees_ledger": 4, "executees": 4, "acceptees": 1, "rejetees_ou_sans_effet": 3, "efficaces": 4}, "ALLY_REQUEST": {"selectionnees_ledger": 5, "executees": 5}})]
    codes = sorted(a["code"] for a in SC.d_attribution_bench(bad)["anomalies"])
    assert codes == ["D_acceptation_non_attribuable", "D_efficacite_sans_acceptation"]


# ---------------- E ----------------
def rec(d, tiles, troops, mx, gold=0, units=None, acts=()):
    return {"d": d, "tiles": tiles, "troops": troops, "maxTroops": mx, "gold": gold, "units": units or {}, "acts": list(acts)}


def test_e_absurd():
    ok = [rec(i, 100, 50, 100, gold=1000, units={"Port": 1, "Trade Ship": 2}, acts=["BUILD_City"]) for i in range(12)]
    assert SC.e_absurd_states([("ok", ok)])["n_anomalies"] == 0
    bad = [rec(i, 1, 95, 100, gold=600_000, units={"Port": 1}, acts=["ATTACK_NEUTRAL"]) for i in range(12)]
    codes = sorted(a["code"] for a in SC.e_absurd_states([("bad", bad)])["anomalies"])
    assert codes == ["E1_une_tuile_reserve_pleine", "E2_or_non_depense", "E3_port_sans_commerce"]
    spend = [rec(i, 1, 10, 100, gold=600_000, acts=(["UPGRADE"] if i % 5 == 0 else [])) for i in range(12)]          # depense reguliere : pas de E2 ; reserve basse : pas de E1
    assert SC.e_absurd_states([("s", spend)])["n_anomalies"] == 0


# ---------------- F ----------------
def test_f_bench():
    led = {"BUILD_Port": {"selectionnees_ledger": 1, "executees": 1, "acceptees": 1}, "BOAT": {"selectionnees_ledger": 2, "executees": 2, "acceptees": 1, "rejetees_ou_sans_effet": 1}}
    ok = party(4, led); ok["fin_trace"] = [{"acts": ["BOAT"], "units": {"Port": 1, "Transport": 1}}, {"acts": ["BOAT"], "units": {"Port": 1}}]
    assert SC.f_ledger_vs_obs_bench([ok])["n_anomalies"] == 0
    bad = party(4, {"BOAT": {"selectionnees_ledger": 1, "executees": 1, "acceptees": 2}}); bad["fin_trace"] = [{"acts": ["BOAT", "UPGRADE"], "units": {"Port": 1}}]
    codes = sorted(a["code"] for a in SC.f_ledger_vs_obs_bench([bad])["anomalies"])
    assert codes == ["F1_ledger_incoherent", "F2_trace_hors_ledger", "F3_unite_sans_ordre_accepte"]


def test_f_traj():
    led = {"BOAT": {"selectionnees_ledger": 2}}
    ok = ("ok", {"resultat": {"ledger": led}, "trajectoire": [{"acts": ["BOAT"]}, {"acts": ["BOAT"]}, {"spawnPhase": True, "acts": ["SPAWN", "BOAT"]}]})
    bad = ("bad", {"resultat": {"ledger": led}, "trajectoire": [{"acts": ["BOAT"]}]})
    assert SC.f_ledger_vs_traj([ok])["n_anomalies"] == 0 and SC.f_ledger_vs_traj([bad])["anomalies"][0]["trajectoire_moins_ledger"] == {"BOAT": -1}


# ---------------- regression sur les donnees publiees (lecture seule, ignore si absentes) ----------------
@pytest.mark.parametrize("name,expected", [("sel74_v5_n108.json", 0), ("sel74_e08_maskstop1_n108.json", 0), ("sel74_e08_maskstop0_n108.json", 108)])
def test_sel74_spawn_identity(name, expected):
    f = ROOT / "benchmarks" / name
    if not f.exists(): pytest.skip("benchmark absent")
    r = SC.a_spawn_orders_bench(json.loads(f.read_text())["parties"])
    assert r["stats"]["incoherentes"] == 0 and r["stats"]["parties_avec_extras"] == expected
