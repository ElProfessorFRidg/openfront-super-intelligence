"""Tests des fonctions pures de diag_bc_par_type.py (donnees synthetiques, sans checkpoint ni moteur).
Lancer : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=. python -m pytest ofsi/rl2/test_diag_bc_par_type.py -q"""
import os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
os.environ.setdefault("OFSI_OBS", "v3"); os.environ.setdefault("OFSI_FRACS", "fine"); os.environ.setdefault("OFSI_SPAWNFEAT", "share")
import numpy as np
import torch
from ofsi.rl2 import diag_bc_par_type as D


def test_alive_from_labels():
    stop = 0
    t = np.array([[3, 4, 0], [0, 5, 6], [3, 0, 7], [1, 2, 3]])
    al = D.alive_from_labels(t, stop)
    assert al.tolist() == [[True, True, True], [True, False, False], [True, True, False], [True, True, True]]


def test_light_split_matches_rule_and_is_deterministic():
    eps = [np.array([1, 1, 2, 2, 3]), np.array([4, 5, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21])]
    v1, h1 = D.light_split(eps); v2, h2 = D.light_split(eps)
    assert v1 == v2 and h1 == h2
    n = len(np.unique(np.concatenate(eps))); assert len(v1) == max(1, int(n * 0.15))
    rng = np.random.default_rng(0); u = np.unique(np.concatenate(eps)); rng.shuffle(u); assert v1 == set(u[:len(v1)].tolist())


def test_cluster_ratio_value_and_ci():
    ep = np.repeat(np.arange(50), 4); rng = np.random.default_rng(3); den = rng.integers(0, 2, size=200).astype(float); num = den * (rng.random(200) < 0.3)
    v, lo, hi = D.cluster_ratio(ep, num, den, B=300)
    assert abs(v - num.sum() / den.sum()) < 1e-12 and lo <= v <= hi and 0 <= lo and hi <= 1
    v0, lo0, hi0 = D.cluster_ratio(ep, np.zeros(200), np.zeros(200)); assert v0 is None and lo0 is None


def test_type_masks_matches_policy_decoding_rule():
    from ofsi.rl2 import space as S
    NT, stop = S.NT, S.T["STOP"]; tm = torch.zeros(3, NT, dtype=torch.bool); tm[0, 1] = True; tm[0, stop] = True; tm[1, 2] = True; tm[2, :] = False   # ligne 2 : aucun type valide
    used = torch.zeros(3, NT, dtype=torch.bool); used[0, 1] = True
    m = D.type_masks(tm, None, None, used, stop, True)
    assert m[0].tolist() == [i == stop for i in range(NT)]          # seul STOP (type 1 deja utilise)
    assert m[1, 2] and not m[1, stop] or m[1, stop] == bool(tm[1, stop])   # STOP ouvre seulement si le moteur le permet (ou forcage)
    assert m[2, stop] and m[2].sum() == 1                                  # MASKSTOP : aucun type valide -> STOP FORCE
    m0 = D.type_masks(tm, None, None, used, stop, False); assert not m0[2].any()


def test_agg_by_type_confusion_and_calibration():
    nt, stop = 4, 0; names = ["STOP", "A", "B", "C"]
    lab = np.array([1, 1, 1, 2, 2, 0]); probs = np.array([[.1, .7, .1, .1], [.6, .2, .1, .1], [.1, .5, .2, .2], [.1, .1, .7, .1], [.7, .1, .1, .1], [.7, .1, .1, .1]], np.float32)
    lt = np.log(probs[np.arange(6), lab]); legal = np.ones((6, nt), bool)
    r = D.agg_by_type(lab, probs, lt, legal, nt, stop, names)
    assert r["A"]["n_prof"] == 3 and abs(r["A"]["top1"] - 2 / 3) < 1e-9 and abs(r["A"]["p_moy_correct"] - (0.7 + 0.2 + 0.5) / 3) < 1e-6
    assert r["A"]["argmax_dist"] == {"A": 2, "STOP": 1} and abs(r["A"]["precision_argmax"] - 1.0) < 1e-9
    assert r["B"]["top1"] == 0.5 and r["B"]["argmax_dist"] == {"B": 1, "STOP": 1}
    assert abs(r["STOP"]["freq_argmax"] - 3 / 6) < 1e-9 and abs(sum(v["freq_echant_attendue"] for v in r.values()) - 1) < 1e-6
    assert abs(r["A"]["nll_type"] + np.log(probs[[0, 1, 2], 1]).mean()) < 1e-6
