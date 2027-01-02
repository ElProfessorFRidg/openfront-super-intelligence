"""Professeur E2 (STR-088 §B) = TeacherV5 INCHANGE + une regle de « gestion de la domination » CONDITIONNELLE, activee seulement quand l'agent MENE et detient une part
de terre >= trig_share. Sans parametre (e2_mode="none"), comportement STRICTEMENT identique a TeacherV5 (teste : test_teacher_e2.py). Pre-enregistrement : docs/PREREGISTRATION_E2.md.

Informations utilisees : UNIQUEMENT l'observation de l'agent (state2 : mes tuiles/unites/or, tuiles des joueurs listes + resume des non listes, terre hors retombees et seuil de victoire).
La terre TOTALE (denominateur de la regle « deni de victoire » des nations, retombees comprises) est la terre hors retombees observee au debut de partie (aucune retombee a ce moment),
memorisee comme maximum observe : aucune information omnisciente.

Modes (une modification a la fois) :
  none : v5 exact (temoin).
  hold : sous declenchement, ne construit plus de villes et n'ameliore plus de villes (or conserve = reserve) ; tout le reste de v5 inchange.
         Mecanisme vise : regle « anti-rouleau-compresseur » des nations (villes > 10 et >= 1,5 x le second, NationMIRVBehavior.ts:378-405).
  cap  : sous declenchement, plafonne l'EXPANSION (ATTACK_NEUTRAL, ATTACK_PLAYER, BOAT retires) quand mes tuiles >= cap_pct % de la terre totale, SAUF si je depasse deja
         le seuil de victoire courant (la partie serait gagnee) ; mecanisme vise : « deni de victoire » (>= 65 % de la terre totale, NationMIRVBehavior.ts:332-376).
  hold_cap : hold + cap (combinaison, secondaire).
  sam  : sous declenchement, l'or que v5 aurait mis dans les villes/ameliorations de villes va aux SAM (construction pres du barycentre de mes villes, puis amelioration du plus faible) ;
         SECONDAIRE / controle mecanique : le moteur rend le SAM quasi inefficace contre le MIRV (<= 1 ogive interceptee par niveau et par MIRV, docs/E2_MOTEUR_ET_INSTRUMENTATION.md).
Jamais de SAM « force » hors de ce mode ; aucune frequence cible."""
from ofsi.rl2 import space as S
from ofsi.rl2.teacher_v5 import TeacherV5

T = S.T
MODES = ("none", "hold", "cap", "hold_cap", "sam", "pression", "sam_pression")


class TeacherV5E2(TeacherV5):
    name = "teacher_v5_e2"

    def __init__(self, seed=0, e2_mode="none", trig_share=0.40, cap_pct=63.0, sam_max_levels=60, pression_seuil=0.60, pression_bateau=False, pression_rupture=False, **kw):
        super().__init__(seed=seed, **kw)
        assert e2_mode in MODES, f"e2_mode inconnu {e2_mode}"
        self.e2_mode, self.trig_share, self.cap_pct, self.sam_max_levels = e2_mode, float(trig_share), float(cap_pct), int(sam_max_levels)
        self.pression_seuil, self.pression_bateau, self.pression_rupture = float(pression_seuil), bool(pression_bateau), bool(pression_rupture)
        self.land_all = 0; self.e2 = {"decisions_declenchees": 0, "premiere_decision_declenchee": None, "retirees": {}, "ajoutees": {}, "n_decisions": 0}

    # ---------- observables ----------
    def trigger(self, st):
        """(declenche, part hors retombees, je_mene) a partir de l'observation seule."""
        s = st["self"]; land_nf = max(1, int((st.get("win") or {}).get("landTiles") or 1)); self.land_all = max(self.land_all, land_nf)
        others = max([p["tiles"] for p in st.get("players", [])] + [int((st.get("othersSummary") or {}).get("maxTiles") or 0)])
        lead = s["tiles"] > others; share = s["tiles"] / land_nf
        return bool(lead and share >= self.trig_share), share, lead

    def act(self, obs, st, costs, cands):
        out = super().act(obs, st, costs, cands)                      # v5 decide d'abord, avec la MEME consommation d'aleatoire que v5
        if st.get("spawnPhase") or "self" not in st: return out
        self.e2["n_decisions"] += 1
        trig, share, lead = self.trigger(st)                         # appele aussi en mode none (memorise la terre totale ; aucun effet sur les actions)
        if trig:                                                     # compte AUSSI en mode none (declenchement « fantome » du temoin : selection pre-enregistree des graines des bras)
            self.e2["decisions_declenchees"] += 1
            if self.e2["premiere_decision_declenchee"] is None: self.e2["premiere_decision_declenchee"] = self.i
        if self.e2_mode == "none" or not trig: return out
        res = list(out)
        if self.e2_mode in ("hold", "hold_cap", "sam", "sam_pression"): res = self._drop_city_spending(res, cands)
        if self.e2_mode in ("cap", "hold_cap"): res = self._cap_expansion(res, st)
        if self.e2_mode in ("sam", "sam_pression"): res = self._sam(res, obs, st, costs, cands)
        if self.e2_mode in ("pression", "sam_pression"): res = self._pression(res, obs, st, cands)
        return res

    def _count(self, k, name):
        d = self.e2.setdefault(k, {}); d[name] = d.get(name, 0) + 1

    def _drop_city_spending(self, acts, cands):
        keep = []
        for t, ptr, par in acts:
            name = S.TYPES[t]
            if name == "BUILD_City": self._count("retirees", name); continue
            if name == "UPGRADE":
                uo = S.OFF["upgrade"][0]; uc = cands.get("upgrade") or []
                if 0 <= ptr - uo < len(uc) and uc[ptr - uo]["type"] == "City": self._count("retirees", "UPGRADE_City"); continue
            keep.append((t, ptr, par))
        return keep

    def _cap_expansion(self, acts, st):
        s = st["self"]; win = st.get("win") or {}; land_nf = max(1, int(win.get("landTiles") or 1)); thr = int(win.get("thresholdTenths") or 800)
        if s["tiles"] < self.cap_pct / 100.0 * self.land_all: return acts
        if s["tiles"] * 1000 > land_nf * thr: return acts                 # deja au-dessus du seuil de victoire : ne rien retenir
        keep = []
        for a in acts:
            if S.TYPES[a[0]] in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT"): self._count("retirees", S.TYPES[a[0]]); continue
            keep.append(a)
        return keep

    def _sam(self, acts, obs, st, costs, cands):
        """Remplace la depense de villes retiree par un SAM (construction) ou une amelioration de SAM, dans la limite de sam_max_levels niveaux et de l'or disponible."""
        tm = obs["type_mask"]; units = st["units"]; gold = st["self"]["gold"]
        sams = [u for u in units if u["type"] == "SAM Launcher"]; levels = sum(u.get("level", 1) for u in sams)
        if levels >= self.sam_max_levels or len(acts) >= S.M_SUB or any(S.TYPES[a[0]] in ("BUILD_SAM Launcher",) for a in acts): return acts
        spent = sum(costs.get(k, 0) for k in [S.TYPES[a[0]][6:] for a in acts if S.TYPES[a[0]].startswith("BUILD_")])
        W, H = st["map"]["w"], st["map"]["h"]; cities = [(u["x"] / W, u["y"] / H) for u in units if u["type"] == "City"]
        cx = (sum(c[0] for c in cities) / len(cities), sum(c[1] for c in cities) / len(cities)) if cities else None
        if tm[T["BUILD_SAM Launcher"]] and gold - spent >= costs.get("SAM Launcher", 1e18):
            o, c = S.OFF["tiles_SAM Launcher"][0], cands.get("tiles_SAM Launcher") or []
            sl = [j for j in range(o, o + min(len(c), S.OFF["tiles_SAM Launcher"][1])) if obs["ptr_mask"][T["BUILD_SAM Launcher"]][j]]  # A1 : borne au bloc de pointeurs
            far = [j for j in sl if all((c[j - o]["x"] * W - u["x"]) ** 2 + (c[j - o]["y"] * H - u["y"]) ** 2 >= 30 ** 2 for u in sams)] or sl
            if far:
                j = min(far, key=lambda j: ((c[j - o]["x"] - cx[0]) ** 2 + (c[j - o]["y"] - cx[1]) ** 2) if cx else j)
                self._count("ajoutees", "BUILD_SAM Launcher"); return acts + [(T["BUILD_SAM Launcher"], int(j), 0)]
        if tm[T["UPGRADE"]] and not any(S.TYPES[a[0]] == "UPGRADE" for a in acts):
            uo = S.OFF["upgrade"][0]; uc = cands.get("upgrade") or []
            js = [j for j in range(uo, uo + min(len(uc), S.OFF["upgrade"][1])) if obs["ptr_mask"][T["UPGRADE"]][j] and uc[j - uo]["type"] == "SAM Launcher" and uc[j - uo]["cost"] and gold - spent >= uc[j - uo]["cost"][0]]
            if js:
                j = min(js, key=lambda j: uc[j - uo]["level"]); self._count("ajoutees", "UPGRADE_SAM"); return acts + [(T["UPGRADE"], int(j), 0)]
        return acts

    def _pression(self, acts, obs, st, cands=None):
        """E5 (exploratoire E4 : l'agent depasse thesaurise ses troupes) : sous declenchement, si troupes / maximum >= pression_seuil
        et qu'aucune attaque de joueur n'est deja ordonnee, attaquer le voisin attaquable le plus faible, avec la regle de dosage de v5
        (jusqu'a 1,67 x ses troupes, au moins 1,22 x, sans entamer la reserve de defense)."""
        s = st["self"]; troops, mx = float(s["troops"]), float(max(1, s["maxTroops"]))
        if troops / mx < self.pression_seuil: self._count("pression_rejets", "troupes_sous_seuil"); return acts
        if any(S.TYPES[a[0]] == "ATTACK_PLAYER" for a in acts): self._count("pression_rejets", "deja_attaque"); return acts
        if len(acts) >= S.M_SUB: self._count("pression_rejets", "m_sub"); return acts
        po, sz = S.OFF["players"]; pl = st["players"]; m = obs["ptr_mask"][T["ATTACK_PLAYER"]]
        js = [j for j in range(po, po + min(len(pl), sz)) if m[j]]
        if not js:
            fr = [p for p in pl if p.get("border")]
            why = "sans_voisin_frontalier" if not fr else ("voisins_frontaliers_tous_allies" if all(p.get("allied") for p in fr) else "voisins_frontaliers_non_attaquables")
            self._count("pression_rejets", "aucun_voisin_attaquable"); self._count("pression_sans_cible", why)
            if fr and any(p.get("allied") for p in fr): self._count("pression_sans_cible", "au_moins_un_allie_frontalier")
            if self.pression_bateau and not fr: return self._pression_bateau(acts, obs, st, cands_boat=(cands or {}).get("boat"))
            if self.pression_rupture and fr and all(p.get("allied") for p in fr): return self._pression_rupture(acts, obs, st)
            return acts
        threat = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"])
        avail = troops - max(self.def_mult * threat, self.floor_frac * mx)
        j = min(js, key=lambda j: float(pl[j - po]["troops"])); D = float(pl[j - po]["troops"]); amt = min(avail, 1.67 * D)
        if amt < 1.22 * D or amt < 1500: self._count("pression_rejets", "dosage_insuffisant"); return acts
        self._count("ajoutees", "ATTACK_PLAYER_pression")
        return acts + [(T["ATTACK_PLAYER"], int(j), float(min(0.95, amt / troops)))]

    def _pression_bateau(self, acts, obs, st, cands_boat=None):
        """Pression sans voisin frontalier : bateau vers le JOUEUR atteignable le plus faible (dosage de v5 pour les bateaux)."""
        if any(S.TYPES[a[0]] == "BOAT" for a in acts) or not cands_boat: self._count("pression_rejets", "bateau_impossible"); return acts
        s = st["self"]; troops, mx = float(s["troops"]), float(max(1, s["maxTroops"])); bo, bsz = S.OFF["boat"]; m = obs["ptr_mask"][T["BOAT"]]
        js = [j for j in range(bo, bo + min(len(cands_boat), bsz)) if m[j] and cands_boat[j - bo].get("owner") is not None]
        if not js: self._count("pression_rejets", "bateau_sans_cible_joueur"); return acts
        threat = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"])
        avail = troops - max(self.def_mult * threat, self.floor_frac * mx)
        j = min(js, key=lambda j: float(cands_boat[j - bo].get("ownerTroops") or 0)); D = float(cands_boat[j - bo].get("ownerTroops") or 0); amt = min(avail, max(1500.0, 1.67 * D))
        if amt < 1500 or amt < 1.22 * D: self._count("pression_rejets", "bateau_dosage_insuffisant"); return acts
        self._count("ajoutees", "BOAT_pression"); return acts + [(T["BOAT"], int(j), float(min(0.95, amt / troops)))]

    def _pression_rupture(self, acts, obs, st):
        """Pression quand tous les voisins frontaliers sont allies : rompre l'alliance avec le plus faible (l'attaque suit aux decisions suivantes)."""
        if any(S.TYPES[a[0]] == "ALLY_BREAK" for a in acts): return acts
        po, sz = S.OFF["players"]; pl = st["players"]; m = obs["ptr_mask"][T["ALLY_BREAK"]]
        js = [j for j in range(po, po + min(len(pl), sz)) if m[j] and pl[j - po].get("border") and pl[j - po].get("allied")]
        if not js: self._count("pression_rejets", "rupture_impossible"); return acts
        j = min(js, key=lambda j: float(pl[j - po]["troops"])); self._count("ajoutees", "ALLY_BREAK_pression")
        return acts + [(T["ALLY_BREAK"], int(j), 0)]
