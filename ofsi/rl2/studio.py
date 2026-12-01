"""Strategy Studio : professeur PARAMETRE qui joue une variante (numpy, moteur). La validation et les definitions sont dans distributed/common/strategy_spec.py."""
import random
import numpy as np
from ofsi.rl2 import space as S
from distributed.common.strategy_spec import *          # noqa: F401,F403  (API historique : studio.validate_params, studio.load_variants...)
from distributed.common import strategy_spec as _spec

T = S.T
assert _spec.N_FRACS == len(S.FRACS), "N_FRACS (strategy_spec) doit egaler len(space.FRACS)"


class StudioTeacher:
    """Enveloppe : professeur de base inchange + extras optionnels. Sans extras, les actions sont EXACTEMENT celles de la base."""
    def __init__(self, seed=0, **params):
        p = validate_params(params); self.params = p; base = p["studio"]
        kw = {k: v for k, v in p.items() if k in SCHEMA[base]}
        if base == "v2":
            from ofsi.rl2.teacher_v2 import TeacherV2 as C
        elif base == "v3":
            from ofsi.rl2.teacher_v3 import TeacherV3 as C
            if "rules" in kw: kw["rules"] = tuple(x for x in kw["rules"].split(",") if x)
        elif base == "v4":
            from ofsi.rl2.teacher_v4 import TeacherV4 as C
        else:
            from ofsi.rl2.teacher_v5 import TeacherV5 as C
        self.base = C(seed=seed, **kw); self.name = f"studio_{base}"; self.rng = random.Random(seed * 7919 + 17)
        self.spawn = p.get("spawn", "largest"); self.fst = float(p.get("finish_small_tiles", 0.0)); self.fsr = float(p.get("finish_small_ratio", 1.5)); self.boat = p.get("boat_target", "base")
        self.stats = {"spawn_override": 0, "finish_small": 0, "boat_retarget": 0}

    def act(self, obs, st, costs, cands):
        out = list(self.base.act(obs, st, costs, cands)); tm = obs["type_mask"]
        if st.get("spawnPhase"):
            if self.spawn != "largest" and out and out[0][0] == T["SPAWN"]:
                sl = np.flatnonzero(obs["ptr_mask"][T["SPAWN"]]); sp = cands["spawn"]; o = S.OFF["spawn"][0]
                if len(sl):
                    j = int(self.rng.choice(list(sl))) if self.spawn == "random" else int(min(sl, key=lambda j: (sp[j - o][2], self.rng.random())))
                    out = [(T["SPAWN"], j, 0)]; self.stats["spawn_override"] += 1
            return out
        if "self" not in st: return out
        s = st["self"]; troops, mx = s["troops"], max(1, s["maxTroops"]); pl = st["players"]; po = S.OFF["players"][0]
        # Finir un petit voisin : cible prioritaire si son territoire <= fst x le mien et mes troupes hors reserve > fsr x les siennes
        if self.fst > 0 and tm[T["ATTACK_PLAYER"]]:
            avail = troops - getattr(self.base, "reserve", 0.3) * mx
            sl = [j for j in np.flatnonzero(obs["ptr_mask"][T["ATTACK_PLAYER"]]) if not pl[j - po].get("allied") and pl[j - po]["tiles"] <= self.fst * s["tiles"] and avail > self.fsr * pl[j - po]["troops"]]
            if sl:
                j = int(min(sl, key=lambda j: pl[j - po]["tiles"])); send = getattr(self.base, "send", 3); types = [a[0] for a in out]
                if T["ATTACK_PLAYER"] in types: i = types.index(T["ATTACK_PLAYER"]); out[i] = (out[i][0], j, out[i][2])
                elif T["ATTACK_NEUTRAL"] in types: out[types.index(T["ATTACK_NEUTRAL"])] = (T["ATTACK_PLAYER"], j, send)
                elif len(out) < S.M_SUB: out.append((T["ATTACK_PLAYER"], j, send))
                else: j = None
                if j is not None: self.stats["finish_small"] += 1
        # Cible des invasions navales (ne cree pas de bateau : ne change que la destination choisie par la base)
        types = [a[0] for a in out]
        if self.boat != "base" and T["BOAT"] in types and cands.get("boat"):
            bo = S.OFF["boat"][0]; bc = cands["boat"]; ok = [j for j in np.flatnonzero(obs["ptr_mask"][T["BOAT"]]) if bc[j - bo]["owner"] is None or bc[j - bo]["ownerTroops"] < 0.8 * troops]
            if ok:
                key = (lambda j: (-bc[j - bo]["landmassSize"], bc[j - bo]["owner"] is not None)) if self.boat == "largest_landmass" else (lambda j: (bc[j - bo]["owner"] is None, bc[j - bo]["ownerTroops"]))
                i = types.index(T["BOAT"]); j = int(min(ok, key=key))
                if j != out[i][1]: out[i] = (out[i][0], j, out[i][2]); self.stats["boat_retarget"] += 1
        return out


# ---------------------------------------------------------------- scenarios
