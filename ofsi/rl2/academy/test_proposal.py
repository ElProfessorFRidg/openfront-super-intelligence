"""Tests de l'interface de proposition (abstention, legalite par masques exacts, doublons, prefixe) et de la provenance (lignee `teacher`,
graines reservees, drapeaux de decodage). Observations synthetiques : aucun moteur."""
import pathlib
import numpy as np
import pytest
from ofsi.rl2 import space as S, lineage as LIN
from ofsi.rl2.academy import skillspec as SS, proposal as P, provenance as PV

SPEC = SS.load(pathlib.Path(__file__).resolve().parent / "specs" / "reserve_engagement_sous_menace.json")
PO = S.OFF["players"][0]


def obs():
    tm = np.zeros(S.NT, bool); pm = np.zeros((S.NT, S.NB), bool)
    tm[S.T["STOP"]] = tm[S.T["ATTACK_NEUTRAL"]] = True
    tm[S.T["ATTACK_PLAYER"]] = True; pm[S.T["ATTACK_PLAYER"], PO + 2] = True
    tm[S.T["ALLY_BREAK"]] = True; pm[S.T["ALLY_BREAK"], PO + 5] = True
    return {"type_mask": tm, "ptr_mask": pm}


def ps(*opts, **kw): return P.ProposalSet(SPEC.id, SPEC.version, tuple(opts), **kw)


def errs(p, prefix=()): return P.check(p, SPEC, obs(), prefix)


def has(E, frag): return any(frag in e for e in E)


def test_witness_legal_options_and_abstention():
    assert errs(ps(P.Option("ATTACK_PLAYER", PO + 2, 0.4), P.Option("ATTACK_NEUTRAL", None, 0.1)), ) == []
    assert errs(ps(abstain=True, abstain_reason="adjacence_inconnue")) == []
    assert errs(ps(P.Option("ALLY_BREAK", PO + 5)), prefix=("ATTACK_PLAYER",)) == []


def test_illegal_pointer_and_type():
    assert has(errs(ps(P.Option("ATTACK_PLAYER", PO + 3, 0.4))), "pointeur")
    assert has(errs(ps(P.Option("ATTACK_PLAYER", None, 0.4))), "pointeur")
    assert has(errs(ps(P.Option("ATTACK_PLAYER", S.NB + 4, 0.4))), "pointeur")
    assert has(errs(ps(P.Option("CANCEL_ATTACK", S.OFF["myatt"][0]))), "illegal (type_mask)")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL", PO, 0.1))), "ne prend pas de pointeur")


def test_type_outside_spec_and_duplicates():
    assert has(errs(ps(P.Option("UPGRADE", S.OFF["upgrade"][0]))), "hors de la fiche")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL"), P.Option("ATTACK_NEUTRAL"))), "en double")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL")), prefix=("ATTACK_NEUTRAL",)), "en double")


def test_prefix_full_allows_only_abstention():
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL")), prefix=("BOAT", "UPGRADE", "EMOJI")), "prefixe plein")


def test_params():
    assert has(errs(ps(P.Option("ALLY_BREAK", PO + 5, 0.5))), "ne prend pas de parametre")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL", None, 1.5))), "hors ]0, 1]")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL", None, 0.0))), "hors ]0, 1]")


def test_abstention_contract():
    assert has(errs(ps(abstain=True)), "sans motif")
    assert has(errs(ps(abstain=True, abstain_reason="flemme")), "absent de la fiche")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL"), abstain=True, abstain_reason="adjacence_inconnue")), "abstention avec options")
    assert has(errs(ps()), "ni option ni abstention")
    assert has(errs(ps(P.Option("ATTACK_NEUTRAL"), confidence=1.5)), "confiance")
    assert has(P.check(P.ProposalSet("autre.id", "0.1.0", (P.Option("ATTACK_NEUTRAL"),)), SPEC, obs()), "!= fiche")


def test_mask_digest_changes_with_masks():
    a, b = obs(), obs(); assert P.mask_digest(a) == P.mask_digest(b)
    b["ptr_mask"][S.T["ATTACK_PLAYER"], PO + 3] = True; assert P.mask_digest(a) != P.mask_digest(b)


# ------------------------------------------------------------------ provenance / lignee
def rec(**chg):
    r = PV.record(ps(P.Option("ATTACK_NEUTRAL", None, 0.1)), SPEC, obs(), seed="c79000001", tick=300, decision=15, obs_profile="v3", prefix=(),
                  split="dev", flags={"OFSI_MASKSTOP": "1", "OFSI_DECODE_SEED": "hash"}, engine_commit="db8bf7c4", code="abc123")
    r.update(chg); return r


def test_academy_lineage_is_teacher_never_zero():
    assert PV.ACADEMY_ROOT in LIN.TEACHER_ROOTS
    assert PV.lineage_class() == "teacher"
    assert any(p.search("runs/academy_reserve_v1/ckpt.pt") for p in LIN._TP)                       # un chemin Academy est refuse par motif
    assert [p["ref"] for p in PV.lineage_parents(SPEC)] == [PV.ACADEMY_ROOT]


def test_record_witness():
    assert PV.check_record(rec()) == []


@pytest.mark.parametrize("seed", ["bg74000001", 75000001, "c77999999", 80100001, "81000002", 82000001, 99000000])
def test_reserved_seeds_refused(seed):
    assert has(PV.check_record(rec(seed=seed)), "bloc reserve")


@pytest.mark.parametrize("seed", ["c79000001", 79000003, "dev-0001"])
def test_dev_seeds_accepted(seed):
    assert PV.check_record(rec(seed=seed)) == []


def test_record_defects():
    assert has(PV.check_record(rec(lineage="zero")), "toujours 'teacher'")
    assert has(PV.check_record(rec(parents=[])), "non tracable")
    assert has(PV.check_record(rec(split="test")), "split")
    assert has(PV.check_record(rec(seed="sans-chiffre")), "illisible")
    assert has(PV.check_record(rec(abstain=True)), "XOR")
    assert has(PV.check_record(rec(flags={"OFSI_MASKSTOP": "0", "OFSI_DECODE_SEED": "hash"})), "OFSI_MASKSTOP")
    assert has(PV.check_record(rec(flags={"OFSI_MASKSTOP": "1"})), "OFSI_DECODE_SEED")
    assert has(PV.check_record(rec(engine_commit="")), "commit moteur")
    r = rec(); del r["masks_sha256"]; assert has(PV.check_record(r), "champ manquant")
