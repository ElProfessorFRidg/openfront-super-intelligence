"""Tests deterministes des corrections issues des notes STR : STR-003 (patience apres validation) et STR-001G (budget partage de v5)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.pretrain import patience_stop
from ofsi.rl2 import space as S
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
# STR-003 : simulation de la boucle (validation d'abord, arret ensuite) : une amelioration a la LIMITE de la patience ne doit pas etre perdue
def run(vals, patience):
    best, best_ep, saved = 1e9, -1, []
    for ep, v in enumerate(vals):
        if v < best: best, best_ep = v, ep; saved.append(ep)           # validation + sauvegarde de l'epoque ep
        if patience_stop(ep, best_ep, patience): return ep, saved
    return len(vals) - 1, saved
ep, saved = run([5, 4, 4.5, 4.6, 4.7, 3.0], patience=3)             # meilleure = ep1 ; a l'epoque 4 : 4-1 = 3 -> arret (l'epoque 5 n'est jamais jouee)
check("patience 3 : arret a l'epoque 4 (3 epoques sans amelioration apres la meilleure, ep1)", ep == 4 and saved == [0, 1])
ep, saved = run([5, 4, 4.5, 4.6, 3.9], patience=3)                   # l'epoque 4 ameliore a la limite : elle doit etre SAUVEGARDEE
check("amelioration a la limite de la patience : epoque sauvegardee", 4 in saved)
# STR-001G : budget partage
from ofsi.rl2.teacher_v5 import TeacherV5
def fake(troops=100000, mx=200000, orders=(("ATTACK_NEUTRAL", 0), ("BOAT", 0))):
    t = {n: i for i, n in enumerate(S.TYPES)}
    class Mini(TeacherV5):
        def __init__(self, **k): super().__init__(**k)
    return Mini
class Base:
    pass
import types
def run_v5(shared):
    te = TeacherV5(seed=1, shared_budget=shared)
    # remplace la sortie de v2 par deux ordres (neutre puis bateau) et un etat ou la reserve ne permet qu'un ordre
    te_super = te.__class__.__mro__[1]
    orig = te_super.act
    te_super.act = lambda self, obs, st, costs, cands: [(S.T["ATTACK_NEUTRAL"], 0, 0), (S.T["BOAT"], S.OFF["boat"][0], 0)]
    try:
        st = {"spawnPhase": False, "self": {"troops": 12000.0, "maxTroops": 20000.0}, "incomingAttacks": [], "outgoingAttacks": [], "players": []}
        cands = {"boat": [{"ownerTroops": 0}]}
        return te.act({}, st, {}, cands)
    finally: te_super.act = orig
out_f = run_v5(False); out_t = run_v5(True)
tot = lambda out, tr=12000.0: sum(a[2] * tr for a in out if isinstance(a[2], float))
check("v5 gele : deux ordres vendent chacun le meme budget (somme > stock disponible)", tot(out_f) > 12000 - 0.15 * 20000 + 1)
check("v5 budget partage : la somme des ordres <= stock - reserve", tot(out_t) <= 12000 - 0.15 * 20000 + 1e-6)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
