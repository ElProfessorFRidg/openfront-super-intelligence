"""Professeur v5 : TeacherV2 (« threats ») + DIMENSIONNEMENT DYNAMIQUE des troupes envoyees, derive des REGLES EXACTES du moteur officiel (packages/engine/src/configuration/EngineConfig.ts, Config.ts) :
- regeneration de troupes par tick = (10 + T^0,73/4)(1 - T/max) : maximale vers 0,42*max (plateau 0,30-0,55) -> envoyer le SURPLUS au-dessus de ~0,42*max ne coute presque rien ;
- ATTAQUE SUR TERRITOIRE NEUTRE : perte par tuile = mag/5 (constante, independante du nombre de troupes) ; vitesse = clamp(2000*tileCost/troupes, 5, 100)/(2*frontiere) : plafonnee des que troupes >= 400*tileCost
  (tileCost : plaine 16,5, hautes terres 20, montagne 25 -> 6 600 a 10 000) : envoyer davantage n'accelere pas, il IMMOBILISE seulement des troupes ;
- ATTAQUE SUR UN JOUEUR : perte/tuile ∝ clamp(D/A, 0,6, 2) -> minimale pour A >= D/0,6 = 1,67 D ; vitesse maximale pour A >= D/0,82 = 1,22 D (D = troupes du defenseur, A = troupes d'attaque) ;
- les troupes engagees sont debitees immediatement et ne se regenerent pas : la RESERVE de defense ne doit pas etre engagee.
Les fractions sont CONTINUES (float) : space.decode accepte un float ; le reseau neuronal garde ses 5 fractions discretes (aucun changement d'architecture avant validation par comparaison appariee).
Modes (ablation) : neutral_mode / player_mode / boat_mode in {"fixed", "dyn"}. "fixed" = comportement v2 exact."""
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.teacher_v2 import TeacherV2

T = S.T
NEUTRAL_SAT = 8500.0          # ~ 400 * tileCost moyen (plaine 16,5 ; montagne 25) : troupes a partir desquelles la vitesse d'expansion neutre plafonne


class TeacherV5(TeacherV2):
    name = "teacher_v5"

    def __init__(self, seed=0, neutral_mode="dyn", player_mode="dyn", boat_mode="dyn", def_mult=1.3, floor_frac=0.15, shared_budget=False, **kw):
        kw.setdefault("ally_mode", "threats"); super().__init__(seed=seed, **kw)
        self.neutral_mode, self.player_mode, self.boat_mode, self.def_mult, self.floor_frac = neutral_mode, player_mode, boat_mode, def_mult, floor_frac
        self.shared_budget = shared_budget          # STR-001G : decrementer `avail` entre les ordres d'une MEME decision (v5 gele = False : chaque ordre voyait le meme budget, le moteur ecretait ensuite au stock reel)
        self.stats = {"neutral": 0, "player": 0, "boat": 0, "dropped": 0}

    def act(self, obs, st, costs, cands):
        out = super().act(obs, st, costs, cands)
        if st.get("spawnPhase") or "self" not in st: return out
        s = st["self"]; troops, mx = float(s["troops"]), float(max(1, s["maxTroops"])); po = S.OFF["players"][0]; pl = st["players"]
        threat = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"]); committed = sum(a["troops"] for a in st["outgoingAttacks"] if not a["retreating"])
        reserve = max(self.def_mult * threat, self.floor_frac * mx)           # jamais engager la reserve necessaire a la defense
        avail = troops - reserve
        res = []
        for t, ptr, par in out:
            name = S.TYPES[t]
            if name == "ATTACK_NEUTRAL" and self.neutral_mode == "dyn":
                amt = min(avail, NEUTRAL_SAT)
                if amt < 1500: self.stats["dropped"] += 1; continue
                par = float(min(0.95, amt / troops)); self.stats["neutral"] += 1
                if self.shared_budget: avail -= amt
            elif name == "ATTACK_PLAYER" and self.player_mode == "dyn":
                D = float(pl[ptr - po]["troops"]); amt = min(avail, 1.67 * D)
                if amt < 1.22 * D: self.stats["dropped"] += 1; continue          # pas assez pour une attaque efficace sans entamer la defense : ne pas attaquer
                par = float(min(0.95, amt / troops)); self.stats["player"] += 1
                if self.shared_budget: avail -= amt
            elif name == "BOAT" and self.boat_mode == "dyn":
                bo = S.OFF["boat"][0]; bc = cands["boat"][ptr - bo]; D = float(bc.get("ownerTroops") or 0)
                amt = min(avail, max(NEUTRAL_SAT, 1.67 * D))
                if amt < 1500 or (D > 0 and amt < 1.22 * D): self.stats["dropped"] += 1; continue
                par = float(min(0.95, amt / troops)); self.stats["boat"] += 1
                if self.shared_budget: avail -= amt
            elif self.shared_budget and name in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT") and isinstance(par, (int, np.integer)):      # STR-015 : les ordres en mode « fixed » decomptent AUSSI leur quantite (fraction discrete x troupes) du budget partage
                avail -= float(S.FRACS[int(par)]) * troops
            res.append((t, ptr, par))
        return res
