"""Professeur v6 = v5 GELE + PLACEMENT deterministe des constructions (les professeurs v2/v5 choisissent l'emplacement AU HASARD : `rng.choice`, cf. diag_conc.py : aucune information a imiter).
place_mode : "random" = v5 exact | "interior" = City/Factory sur tuile NON frontaliere de preference, puis recouvrant un rail, puis premier indice (deterministe).
Aucune autre decision de v5 n'est modifiee ; v5 reste la reference tant que v6 ne la bat pas en comparaison appariee."""
from ofsi.rl2 import space as S
from ofsi.rl2.teacher_v5 import TeacherV5

T = S.T


class TeacherV6(TeacherV5):
    name = "teacher_v6"

    def __init__(self, seed=0, place_mode="interior", place_kinds=("City", "Factory"), **kw):
        super().__init__(seed=seed, **kw); self.place_mode, self.place_kinds = place_mode, tuple(place_kinds); self.stats["placed"] = 0

    def act(self, obs, st, costs, cands):
        out = super().act(obs, st, costs, cands)
        if self.place_mode == "random" or st.get("spawnPhase") or "self" not in st: return out
        res = []
        for t, ptr, par in out:
            name = S.TYPES[t]
            if name.startswith("BUILD_") and name[6:] in self.place_kinds:
                k = name[6:]; o = S.OFF["tiles_" + k][0]; c = cands["tiles_" + k]; sl = [j for j in range(o, o + len(c)) if obs["ptr_mask"][t][j]]
                if sl:
                    best = min(sl, key=lambda j: (bool(c[j - o]["border"]), not c[j - o]["railOverlap"], j)); ptr = int(best); self.stats["placed"] += 1
            res.append((t, ptr, par))
        return res
