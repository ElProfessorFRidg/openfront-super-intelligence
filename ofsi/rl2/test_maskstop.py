"""Phase d'apparition, sur observation REELLE du moteur : apres SPAWN il ne reste aucun type valide -> STOP force (OFSI_MASKSTOP=1) ;
en mode legacy (=0) le masque vide donne un tirage uniforme parasite (EMBARGO_ALL_ON etc.). Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/test_maskstop.py [CKPT]"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import torch
from ofsi.rl2 import model as Mo, space as S, ckpt as C
from ofsi.rl2.env2 import Session
ck = sys.argv[1] if len(sys.argv) > 1 else None
m = (C.build_model(C.load(ck, "cpu"), "cpu") if ck else (torch.manual_seed(0), Mo.PolicyV2())[1]).eval()
sess = Session(20, 60); obs = sess.start({"map": "Europe", "bots": 20, "difficulty": "Medium", "overtime": True}, "maskstop-1")
try:
    assert sess.cur[0].get("spawnPhase"), "1re observation = phase d'apparition"
    tm = obs["type_mask"]; assert tm.sum() == 1 and tm[S.T["SPAWN"]], "seul SPAWN est legal"
    def draw(maskstop, n=40):
        Mo.MASKSTOP = maskstop; seen = set()
        for sd in range(n):
            torch.manual_seed(sd)
            with Mo.infer_ctx(): out = m.act(Mo.collate([obs], "cpu"))
            seen.add(tuple(int(out["types"][0, k]) for k in range(S.M_SUB)))
        return seen
    on = draw(True); off = draw(False)
    assert on == {(S.T["SPAWN"],) + (S.T["STOP"],) * (S.M_SUB - 1)}, on
    assert any(t[1] != S.T["STOP"] for t in off), "le legacy doit montrer le defaut (sous-actions parasites)"
    print("test_maskstop : OK ; legacy parasites :", sorted({S.TYPES[t[1]] for t in off}))
finally:
    sess.close()
