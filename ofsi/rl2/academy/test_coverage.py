"""Tests de couverture des 32 types : temoins sur les mesures existantes (OFAL-lite sel74) et sur la lecture statique du code des professeurs,
defauts injectes (type inconnu, compte invalide, univers faux, type emis absent du code). Lecture seule."""
import json, pathlib
import pytest
from ofsi.rl2.academy import coverage as C

ROOT = pathlib.Path(__file__).resolve().parents[3]
OFAL = ROOT / "reports" / "ofal_lite" / "C_couverture_sel74.json"
NEVER_SEL74 = ["BUILD_SAM Launcher", "NUKE_Hydrogen Bomb", "NUKE_MIRV", "BUILD_Warship", "MOVE_WARSHIPS", "CANCEL_ATTACK", "ALLY_REJECT", "ALLY_EXTEND",
               "ALLY_BREAK", "TARGET_PLAYER", "EMBARGO_ON", "EMBARGO_ALL_OFF"]


def test_universe():
    assert len(C.BASE) == 32 and C.BASE[0] == "STOP" and "SPAWN" in C.BASE and "MOVE_WARSHIPS_N" not in C.BASE


def test_compare_witness():
    r = C.compare({"ATTACK_NEUTRAL": 5, "UPGRADE": 1, "EMOJI": 0})
    assert r["emis"] == ["ATTACK_NEUTRAL", "UPGRADE"] and r["n_actionnables"] == 30 and r["n_emis"] == 2 and r["erreurs"] == []
    assert "EMOJI" in r["jamais"] and "STOP" not in r["jamais"] and "SPAWN" not in r["jamais"]


def test_compare_defects():
    assert any("type inconnu" in e for e in C.compare({"BUILD_Castle": 3})["erreurs"])
    assert any("compte invalide" in e for e in C.compare({"BOAT": -1})["erreurs"])
    assert any("compte invalide" in e for e in C.compare({"BOAT": 2.5})["erreurs"])
    assert any("compte invalide" in e for e in C.compare({"BOAT": True})["erreurs"])
    with pytest.raises(ValueError): C.compare({}, universe=C.BASE[:31])


@pytest.mark.skipif(not OFAL.exists(), reason="rapport OFAL-lite absent")
def test_sel74_measured_coverage():
    per = C.from_ofal(OFAL)
    v5, e08 = C.compare(per["v5"]), C.compare(per["e08_corrige"])
    assert v5["erreurs"] == [] and e08["erreurs"] == []
    assert v5["n_emis"] == 11 and len(v5["jamais"]) == 19
    assert e08["n_emis"] == 18
    assert per["v5"]["UPGRADE"] == 1116 and per["e08_corrige"]["UPGRADE"] == 220
    assert C.union_never(per) == NEVER_SEL74


def test_static_teacher_code():
    st = {k: C.static_types(k) for k in C.TEACHERS}
    assert st["v2"] == st["v5"] == st["v6"] and len(st["v2"]) == 12 and "SPAWN" in st["v2"]
    assert len(st["v3"]) == 23 and len(st["v4"]) == 27
    never_in_code = [t for t in C.BASE if t not in set().union(*map(set, st.values())) and t not in C.NON_ORDERS]
    assert never_in_code == ["EMBARGO_OFF", "EMBARGO_ALL_ON", "EMBARGO_ALL_OFF"]


@pytest.mark.skipif(not OFAL.exists(), reason="rapport OFAL-lite absent")
def test_v5_emitted_within_its_code_and_injected_inconsistency():
    per = C.from_ofal(OFAL); emitted = C.compare(per["v5"])["emis"]
    assert C.consistency(emitted, C.static_types("v5")) == []
    assert C.consistency(emitted + ["BUILD_Warship"], C.static_types("v5")) == ["BUILD_Warship"]           # defaut injecte : mauvais professeur/ledger
    # e08 emet des types que le code v5 ne contient pas : c'est attendu (e08 n'est pas v5) et la fonction le montre
    assert "EMBARGO_ALL_ON" in C.consistency(C.compare(per["e08_corrige"])["emis"], C.static_types("v5"))


def test_static_parser_on_fake_teacher(tmp_path):
    (tmp_path / "teacher_v2.py").write_text('add("ATTACK_NEUTRAL")\nbuild("City")\nadd("NUKE_" + nk)\nx = "Hello World"\n', encoding="utf-8")
    got = C.static_types("v2", root=tmp_path)
    assert got == ["ATTACK_NEUTRAL", "BUILD_City", "NUKE_Atom Bomb", "NUKE_Hydrogen Bomb", "NUKE_MIRV"]


def test_union_never_empty_input():
    assert len(C.union_never({})) == 30
