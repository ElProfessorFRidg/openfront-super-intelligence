"""STR-181 : graine du PROFESSEUR scripte = f(graine moteur). Deux paquets d'une meme campagne (eval_big appele une fois par paquet, `_id` remis a 1) ne doivent plus rejouer le meme flux aleatoire de v5."""
import os, sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import eval_big as E
os.environ.pop("OFSI_TEACHER_SEED", None)


def paquets(agent, n=270, pack=15):
    """Graine reellement recue par TeacherV5/TeacherV2 dans play() (moteur remplace : seule la construction de l'agent est executee)."""
    import types; vus = []
    class Stop(Exception): pass
    def faux(cls):
        def f(self, seed=0, **kw): vus.append(seed); raise Stop
        return f
    from ofsi.rl2 import env2, teacher_v2, teacher_v5
    class Sess:
        def __init__(self, *a): self.e = types.SimpleNamespace()
        def close(self): pass
    old = (env2.Session, teacher_v2.TeacherV2.__init__, teacher_v5.TeacherV5.__init__)
    env2.Session = Sess; teacher_v5.TeacherV5.__init__ = faux(5); teacher_v2.TeacherV2.__init__ = faux(2)
    try:
        for k0 in range(0, n, pack):
            for sp in E.specs(["NorthAmerica"], [20], ["Medium"], pack, 85000000 + k0): E.play((sp, agent, 10))
    finally: env2.Session, teacher_v2.TeacherV2.__init__, teacher_v5.TeacherV5.__init__ = old
    return vus


def test_flux_v5_distincts_entre_paquets():
    for agent in ("teacher5", "open5:300:x.pt", "guard5:0.3:1.5:10:x.pt", "teacher_none", "teacher"):
        v = paquets(agent); assert len(v) == 270 and len(set(v)) == 270, (agent, len(v), len(set(v)))
    assert paquets("teacher5") == paquets("open5:300:x.pt") == paquets("teacher5", pack=270)      # commun aux bras, independant du decoupage


def test_mode_historique():
    os.environ["OFSI_TEACHER_SEED"] = "game"
    try: assert paquets("teacher5", 30) == list(range(1, 16)) * 2                                  # rejeu des bruts existants
    finally: os.environ.pop("OFSI_TEACHER_SEED")
