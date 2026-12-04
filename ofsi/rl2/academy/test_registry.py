"""Tests du registre : temoin (les 6 fiches se chargent, chaque generateur a un evaluateur distinct de meme famille) et defauts injectes
(doublon, evaluateur absent / de mauvais role / d'une autre famille, statut `active` sous verrou, fiche invalide dans un repertoire)."""
import json, pathlib
import pytest
from ofsi.rl2.academy import registry as R, skillspec as SS

D = pathlib.Path(__file__).resolve().parent / "specs"


def spec(name, **chg):
    d = json.loads((D / name).read_text(encoding="utf-8")); d.update(chg); return SS.from_dict(d)


def test_load_dir_witness():
    r = R.load_dir()
    assert len(r.specs) == 6 and len(r.generators()) == 3 and r.cross_check() == []
    assert r.planned_types() == sorted(["ALLY_BREAK", "ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "BUILD_City", "BUILD_Port", "BUILD_Warship",
                                        "CANCEL_ATTACK", "CANCEL_BOAT", "MOVE_WARSHIPS", "MOVE_WARSHIPS_N", "UPGRADE"])
    for g in r.generators():
        ev = r.by_id(g.evaluator); assert ev.role == "evaluator" and ev.family == g.family and ev.id != g.id


def test_no_active_spec_and_lock_is_closed():
    assert R.ACTIVE_ALLOWED is False
    assert all(s.status != "active" for s in R.load_dir().specs.values())


def test_duplicate_refused():
    r = R.Registry(); r.register(spec("reserve_eval_survie_locale.json"))
    with pytest.raises(ValueError, match="deja enregistree"): r.register(spec("reserve_eval_survie_locale.json"))


def test_new_version_accepted_and_latest_wins():
    r = R.Registry(); r.register(spec("reserve_eval_survie_locale.json")); r.register(spec("reserve_eval_survie_locale.json", version="0.10.0"))
    assert r.by_id("reserve.eval_survie_locale").version == "0.10.0"


def test_active_refused_under_lock_and_allowed_when_unlocked():
    with pytest.raises(ValueError, match="R9"): R.Registry().register(spec("reserve_engagement_sous_menace.json", status="active"))
    R.Registry(active_allowed=True).register(spec("reserve_engagement_sous_menace.json", status="active"))


def test_missing_evaluator():
    r = R.Registry(); r.register(spec("reserve_engagement_sous_menace.json"))
    assert any("non enregistre" in e for e in r.cross_check())


def test_evaluator_must_be_an_evaluator():
    r = R.Registry(); r.register(spec("reserve_engagement_sous_menace.json", evaluator="economie.amelioration_structures"))
    r.register(spec("economie_amelioration_structures.json"))
    assert any("n'est pas un evaluateur" in e for e in r.cross_check())


def test_evaluator_of_other_family():
    r = R.Registry(); r.register(spec("reserve_engagement_sous_menace.json", evaluator="naval.eval_issue_transports"))
    r.register(spec("naval_eval_issue_transports.json"))
    assert any("famille" in e for e in r.cross_check())


def test_invalid_spec_in_dir_blocks_loading(tmp_path):
    for p in D.glob("*.json"): (tmp_path / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    d = json.loads((D / "naval_transport_slots_escorte.json").read_text(encoding="utf-8")); d["visibility"]["profile"] = "v3"   # MOVE_WARSHIPS_N sans escorte
    (tmp_path / "naval_transport_slots_escorte.json").write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(ValueError, match="v4\\+escort"): R.load_dir(tmp_path)
