"""STR-082 (reste « non fait ») : compteur `mask_viol_param` SEPARE des echecs de decodage (`invalid_exec`). Verifie :
(1) space.param_violation : EMOJI 0..4 legaux, 5..23 hors domaine ; types a fractions 0..23 legaux, 24 hors domaine ; flottant (professeur) / None / type sans parametre : jamais ;
(2) ppo2.integ_scan compte mask_viol_param a partir des parametres echantillonnes (sans parametres : compteur absent, comportement historique) ;
(3) [moteur] Session.apply : EMOJI indice 10 -> mask_viol_param 1 ET invalid_exec 1 ; ATTACK_PLAYER indice 10 -> 0 ; parametre flottant -> 0.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=. python ofsi/rl2/test_mask_viol_param.py [--no-engine]"""
import sys, pathlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S

E, A, B, STOP = S.T["EMOJI"], S.T["ATTACK_PLAYER"], S.T["BUILD_City"], S.T["STOP"]; NF = len(S.FRACS)
assert [S.param_violation(E, i) for i in range(NF)] == [i >= len(S.EMOJI_IDX) for i in range(NF)]
assert not any(S.param_violation(A, i) for i in range(NF)) and S.param_violation(A, NF) and S.param_violation(A, -1)
assert not S.param_violation(E, 0.37) and not S.param_violation(E, None) and not S.param_violation(B, 17)
from ofsi.rl2.ppo2 import integ_scan
o = {"type_mask": np.ones(S.NT, bool), "ptr_mask": np.ones((S.NT, S.NB), bool)}
types = np.array([[E, A, STOP], [E, STOP, STOP]]); ptrs = np.zeros((2, 3), int); params = np.array([[9, 3, 0], [2, 0, 0]])
c = collections.Counter(); integ_scan([o, o], types, ptrs, c, params); assert c["mask_viol_param"] == 1 and c["subactions"] == 3, c
c2 = collections.Counter(); integ_scan([o, o], types, ptrs, c2); assert "mask_viol_param" not in c2, c2
print("PASS param_violation + integ_scan (EMOJI 5/24 legaux, fractions 24/24, flottant/None exclus)", flush=True)
if "--no-engine" not in sys.argv:
    from ofsi.rl2.env2 import Session
    s = Session(20, 20)
    try:
        obs = s.start({"map": "Europe", "bots": 20, "difficulty": "Medium", "overtime": True}, "maskviol-1")
        pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); s.apply([(S.T["SPAWN"], int(pl[0]), 0)]); s.spawn_wait(); s.observe()
        p0 = S.OFF["players"][0]; v0, i0 = getattr(s, "mask_viol_param", 0), s.invalid_exec
        s.apply([(E, p0, 10)]); s.observe(); assert (s.mask_viol_param - v0, s.invalid_exec - i0) == (1, 1), (s.mask_viol_param, s.invalid_exec)
        s.apply([(A, p0, 10)]); s.observe(); s.apply([(A, p0, 0.05)]); s.observe(); assert s.mask_viol_param - v0 == 1, s.mask_viol_param
    finally: s.close()
    print("PASS Session.apply : EMOJI hors domaine compte a part (mask_viol_param 1, invalid_exec 1) ; fractions et flottants non comptes", flush=True)
