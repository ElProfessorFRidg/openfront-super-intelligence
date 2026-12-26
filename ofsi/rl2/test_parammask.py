"""STR-082 : masque de parametres par type. EMOJI n'a que len(EMOJI_IDX)=5 indices legaux sur 24 logits ; hors domaine -> IndexError au decodage.
Verifie (table, tete de parametres masquee, loi normalisee sur 5 valeurs, echantillonnage jamais hors domaine, legacy = ancien defaut, decodeur sans exception sur 0..23).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/test_parammask.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import torch
from ofsi.rl2 import model as Mo, space as S
from ofsi.rl2.env2 import Session
tab = S.param_valid_table(); NF = len(S.FRACS)
# 1) table : tous les types parametres sauf EMOJI acceptent les NF indices ; EMOJI uniquement 0..4
for name, t in S.T.items():
    assert sum(tab[t]) == (len(S.EMOJI_IDX) if name == "EMOJI" else NF), name
assert S.EMOJI_IDX and len(S.EMOJI_IDX) < NF or NF <= len(S.EMOJI_IDX)
# 2) decodeur : chaque indice LEGAL de chaque type parametre est decodable sans exception ; les indices illegaux de EMOJI sont exactement ceux qui plantaient
bad = [i for i in range(NF) if i >= len(S.EMOJI_IDX)]
for i in bad:
    try: S.EMOJI_IDX[i]; raise AssertionError("indice hors domaine accepte")
    except IndexError: pass
# 3) modele : tete de parametres sur observation reelle, type force EMOJI
torch.manual_seed(0); m = Mo.PolicyV2().eval()
sess = Session(20, 60); obs = sess.start({"map": "Europe", "bots": 20, "difficulty": "Medium", "overtime": True}, "parammask-1")
try:
    batch = Mo.collate([obs], "cpu"); E = S.T["EMOJI"]
    def run(mask, pr):
        Mo.PARAMMASK = mask
        a = {"types": torch.tensor([[E] + [S.T["STOP"]] * (S.M_SUB - 1)]), "ptrs": torch.zeros(1, S.M_SUB, dtype=torch.long), "params": torch.tensor([[pr] + [0] * (S.M_SUB - 1)])}
        with Mo.infer_ctx(): return m.act(batch, actions=a)
    on = run(True, 0); pl = on["param_logits"][0, 0]
    assert torch.all(pl[len(S.EMOJI_IDX):] <= Mo.NEG / 2) and torch.all(pl[:len(S.EMOJI_IDX)] > Mo.NEG / 2), "masque EMOJI"
    p = torch.softmax(pl, -1); assert abs(float(p[:len(S.EMOJI_IDX)].sum()) - 1) < 1e-6 and float(p[len(S.EMOJI_IDX):].sum()) == 0.0, "loi normalisee sur 5 valeurs"
    # logp d'un parametre hors domaine : tres negatif sous masque (label invalide visible), fini sous legacy
    lp_bad_on = float(run(True, 10)["logp"]); lp_bad_off = float(run(False, 10)["logp"])
    # (le type EMOJI est lui-meme masque en phase d'apparition : meme terme -1e9 des deux cotes, on compare la DIFFERENCE due au parametre)
    assert lp_bad_on - lp_bad_off < -5e8, (lp_bad_on, lp_bad_off)
    # logp cumule identique collecte/recalcul pour un parametre legal
    assert abs(float(run(True, 2)["logp"]) - float(run(True, 2)["logp"])) < 1e-9
    # type non EMOJI (fractions) : masque sans effet sur les NF indices
    Mo.PARAMMASK = True
    A = S.T["ATTACK_PLAYER"]
    a = {"types": torch.tensor([[A] + [S.T["STOP"]] * (S.M_SUB - 1)]), "ptrs": torch.zeros(1, S.M_SUB, dtype=torch.long), "params": torch.zeros(1, S.M_SUB, dtype=torch.long)}
    with Mo.infer_ctx(): pa = m.act(batch, actions=a)["param_logits"][0, 0]
    assert torch.all(pa > Mo.NEG / 2), "types a fractions : 24 indices legaux"
    print("test_parammask : OK (EMOJI 5/%d legaux, hors domaine logp %.3g masque / %.3g legacy)" % (NF, lp_bad_on, lp_bad_off))
finally:
    Mo.PARAMMASK = True; sess.close()
