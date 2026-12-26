"""Tests synthetiques du verificateur H5 (STR-086 A/B) : regle de Holm, garde-fou -5 pp, refus (269 paires, doublon, graine etrangere, agent, erreur)."""
import sys, copy, math; sys.path.insert(0, ".")
from ofsi.rl2 import h5_verdict as H


def arm(agent, wins, surv):
    """wins/surv : fonction (index 0..269) -> bool."""
    sp = H.plan_specs(); perf = {k: v for k, v in H.PLAN["perf_requis"].items()}
    parts = [{"spec": dict(sp[s]), "win": bool(wins(i)), "survit": bool(surv(i))} for i, s in enumerate(sorted(sp))]
    return {"agent": agent, "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine",
            "code": {"git_dirty": False, "engine_commit": "e", "adapter_sha256": "a"}, "profil": {"perf": perf}, "parties": parts}


def pair(bw, cw, bs, cs):
    """Construit (it3, it2b) avec bw/cw = paires victoire discordantes cand-seul/ref-seul, bs/cs idem survie ; le reste concordant (gagne tout)."""
    def mk(b, c):
        # indices 0..b-1 : cand seul ; b..b+c-1 : ref seul ; reste : concordant vrai
        return (lambda i: True if i < b or i >= b + c else False), (lambda i: True if (b <= i < b + c) or i >= b + c else False)
    cw_it3, cw_ref = mk(bw, cw); cs_it3, cs_ref = mk(bs, cs)
    return arm(H.PLAN["agents"]["it3"], cw_it3, cs_it3), arm(H.PLAN["agents"]["it2b"], cw_ref, cs_ref)


def verdict_of(bw, cw, bs, cs):
    a, b = pair(bw, cw, bs, cs); return H.run({"it3": a, "it2b": b})


def test_holm_aucun_rejet():
    # p ~ .03 et .04 -> Holm : min p * 2 > .05 -> aucun rejet
    r = verdict_of(15, 5, 14, 5)   # p_vic = .0414 ; p_surv = .0636
    assert r["verdict"].startswith("H5_NON_CONFIRMEE"), r["verdict"]
    pa = [r["it3_vs_it2b"][k]["p_exact"] for k in ("victoires", "survie")]
    assert all(0.025 < x < 0.07 for x in pa), pa


def test_succes_garde_fou_ok():
    r = verdict_of(30, 8, 3, 5)   # victoires nettement meilleures ; survie -2/270 = -0,7 pp
    assert r["verdict"] == "H5_CONFIRMEE", r


def test_echec_garde_fou():
    r = verdict_of(30, 8, 0, 17)  # survie -17/270 = -6,3 pp
    assert r["verdict"].startswith("H5_NON_CONFIRMEE"), r
    assert any("garde-fou" in m for m in r["motifs"]), r["motifs"]


def test_sens_inverse_jamais_succes():
    r = verdict_of(8, 30, 5, 3)   # it3 PIRE en victoires : rejet dans le mauvais sens
    assert r["verdict"].startswith("H5_NON_CONFIRMEE"), r


def refuse(a, b, exp):
    try: H.run({"it3": a, "it2b": b})
    except H.Refus as e: assert exp in str(e), str(e); return
    raise AssertionError("Refus attendu : " + exp)


def test_refus():
    a, b = pair(30, 8, 3, 5)
    a269 = copy.deepcopy(a); a269["parties"].pop(); refuse(a269, b, "absentes")
    adup = copy.deepcopy(a); adup["parties"][-1] = copy.deepcopy(adup["parties"][0]); refuse(adup, b, "double")
    aseed = copy.deepcopy(a); aseed["parties"][0]["spec"]["_seed"] = "bg99999999"; refuse(aseed, b, "HORS PLAN")
    aerr = copy.deepcopy(a); aerr["parties"][3] = {"spec": aerr["parties"][3]["spec"], "error": "crash"}; refuse(aerr, b, "erreur technique")
    aag = copy.deepcopy(a); aag["agent"] = "teacher5"; refuse(aag, b, "agent")
    ahz = copy.deepcopy(a); ahz["horizon"] = 1000; refuse(ahz, b, "horizon")
    aflag = copy.deepcopy(a); aflag["profil"]["perf"]["OFSI_DECODE_SEED"] = ""; refuse(aflag, b, "drapeau")
    aid = copy.deepcopy(a); aid["code"]["adapter_sha256"] = "autre"; refuse(aid, b, "identite")


def test_puissance_exacte():
    # STR-086 B : valeurs independantes de la note (somme binomiale exacte, bilatere, bon sens)
    for d, a05, a025 in ((0.20, .9576, .9242), (0.32, .8081, .7241), (0.45, .6599, .5531)):
        assert abs(H.power_exact(270, d, .10, .05) - a05) < 2e-3, (d, H.power_exact(270, d, .10, .05))
        assert abs(H.power_exact(270, d, .10, .025) - a025) < 2e-3, (d, H.power_exact(270, d, .10, .025))


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK", n)
