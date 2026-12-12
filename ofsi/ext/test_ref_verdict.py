"""Tests du verificateur pre-enregistre (donnees SYNTHETIQUES uniquement ; aucune partie jouee)."""
import json, copy
import pytest
from ofsi.ext import ref_verdict as RV

PLAN, _ = RV.load_plan()
SPECS = RV.plan_specs(PLAN)
CODE = {"git_head": "x", "git_dirty": False, "engine_commit": "db8bf7c4", "adapter_sha256": "abc"}
PERF = dict(PLAN["perf_requis"])


def arm(agent, win_fn, diag=None, err=()):
    parts = []
    for i, sd in enumerate(sorted(SPECS)):
        sp = {k: v for k, v in SPECS[sd].items() if k != "_strate"}
        if sd in err: parts.append({"spec": sp, "error": "boom"}); continue
        p = {"spec": sp, "win": bool(win_fn(i)), "survit": bool(win_fn(i) or i % 2)}
        if diag is not None: p["agent_diag"] = dict(diag)
        parts.append(p)
    return {"agent": agent, "horizon": PLAN["horizon"], "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine", "code": dict(CODE), "profil": {"perf": PERF}, "parties": parts}


def write(tmp_path, name, d):
    p = tmp_path / name; p.write_text(json.dumps(d)); return str(p)


def run(tmp_path, ref, p1, p2):
    class A: pass
    a = A(); a.plan = None
    a.ref = [write(tmp_path, "ref.json", ref)]; a.p1 = [write(tmp_path, "p1.json", p1)]; a.p2 = [write(tmp_path, "p2.json", p2)]
    return RV.run(a)


DIAG_OK = {"decisions": 100, "null_action": 10, "ref_allowed_ours_not": 3}


def test_plan_270_paires_et_graines_autorisees():
    assert len(SPECS) == 270
    n = sorted(int(s[2:]) for s in SPECS)
    assert n[0] == 94000001 and n[-1] == 94100180
    assert not any(SPECS[s]["map"] in PLAN["cartes_interdites"] for s in SPECS)
    assert sum(SPECS[s]["_strate"] == "S-ref" for s in SPECS) == 90
    assert all(SPECS[s].get("nations") == "disabled" for s in SPECS if SPECS[s]["_strate"] == "S-ref")
    assert all("nations" not in SPECS[s] for s in SPECS if SPECS[s]["_strate"] == "S-ofsi")


def test_refus_nations_differentes(tmp_path):
    ref = arm(PLAN["reference"], lambda i: False, diag=DIAG_OK)
    p1 = arm(PLAN["candidats"]["P1"], lambda i: True); p2 = arm(PLAN["candidats"]["P2"], lambda i: True)
    p1["parties"][0]["spec"].pop("nations", None)        # graine S-ref jouee AVEC les nations de la carte
    with pytest.raises(RV.Refus): run(tmp_path, ref, p1, p2)


def test_specs_ordre_identique_a_eval_big():
    from ofsi.rl2 import eval_big as EB
    for st in PLAN["strates"]:
        got = EB.specs(st["maps"], st["bots"], st["difficulties"], st["games"], st["seed0"], nations=st.get("nations"))
        for g in got: assert {k: v for k, v in SPECS[g["_seed"]].items() if k != "_strate"} == g


def test_confirmee_quand_candidat_nettement_meilleur(tmp_path):
    ref = arm(PLAN["reference"], lambda i: i % 10 == 0, diag=DIAG_OK)
    p1 = arm(PLAN["candidats"]["P1"], lambda i: i % 2 == 0); p2 = arm(PLAN["candidats"]["P2"], lambda i: i % 10 == 0)
    out = run(tmp_path, ref, p1, p2)
    assert out["verdicts"]["P1"] == "P1_CONFIRMEE" and out["verdicts"]["P2"] == "P2_NON_CONFIRMEE"


def test_sens_contraire(tmp_path):
    ref = arm(PLAN["reference"], lambda i: i % 2 == 0, diag=DIAG_OK)
    p1 = arm(PLAN["candidats"]["P1"], lambda i: i % 10 == 0); p2 = arm(PLAN["candidats"]["P2"], lambda i: i % 2 == 0)
    assert run(tmp_path, ref, p1, p2)["verdicts"]["P1"] == "P1_SENS_CONTRAIRE"


def test_garde_fou_actions_nulles(tmp_path):
    ref = arm(PLAN["reference"], lambda i: False, diag={"decisions": 100, "null_action": 60})
    p1 = arm(PLAN["candidats"]["P1"], lambda i: True); p2 = arm(PLAN["candidats"]["P2"], lambda i: True)
    out = run(tmp_path, ref, p1, p2)
    assert set(out["verdicts"].values()) == {"NON_INTERPRETABLE"}


def test_garde_fou_diag_absent(tmp_path):
    ref = arm(PLAN["reference"], lambda i: False, diag=None)
    out = run(tmp_path, ref, arm(PLAN["candidats"]["P1"], lambda i: True), arm(PLAN["candidats"]["P2"], lambda i: True))
    assert set(out["verdicts"].values()) == {"NON_INTERPRETABLE"}


def test_garde_fou_erreurs_reference(tmp_path):
    errs = set(sorted(SPECS)[:10])                       # 10/270 = 3,7 % > 2 %
    ref = arm(PLAN["reference"], lambda i: False, diag=DIAG_OK, err=errs)
    out = run(tmp_path, ref, arm(PLAN["candidats"]["P1"], lambda i: True), arm(PLAN["candidats"]["P2"], lambda i: True))
    assert out["garde_fou"]["erreurs_techniques_reference"] == 10 and set(out["verdicts"].values()) == {"NON_INTERPRETABLE"}


@pytest.mark.parametrize("mut", ["agent", "dirty", "seed", "missing", "perf", "ident", "cand_err"])
def test_refus(tmp_path, mut):
    ref = arm(PLAN["reference"], lambda i: False, diag=DIAG_OK)
    p1 = arm(PLAN["candidats"]["P1"], lambda i: True); p2 = arm(PLAN["candidats"]["P2"], lambda i: True)
    if mut == "agent": p1["agent"] = "teacher4"
    elif mut == "dirty": p2["code"]["git_dirty"] = True
    elif mut == "seed": p1["parties"][0]["spec"]["_seed"] = "bg82000001"
    elif mut == "missing": p2["parties"].pop()
    elif mut == "perf": p1["profil"] = {"perf": dict(PERF, OFSI_FAST="0")}
    elif mut == "ident": p2["code"]["adapter_sha256"] = "autre"
    elif mut == "cand_err": p1["parties"][5] = {"spec": p1["parties"][5]["spec"], "error": "x"}
    with pytest.raises(RV.Refus): run(tmp_path, ref, p1, p2)


def test_plan_interdit_refuse():
    bad = copy.deepcopy(PLAN); bad["strates"][0]["seed0"] = 82000000
    with pytest.raises(RV.Refus): RV.plan_specs(bad)
    bad = copy.deepcopy(PLAN); bad["strates"][0]["maps"] = ["Australia"]
    with pytest.raises(RV.Refus): RV.plan_specs(bad)
