"""Professeur v4 : TeacherV2 + modules de MECANIQUES ABSENTES du v2 (mesure : 11/32 types utilises, `benchmarks/coverage_teacher.json`).
Chaque module est un INTERRUPTEUR (`mods`) : on n'affirme JAMAIS qu'un module ameliore le jeu ; il n'est actif par defaut que s'il a ete valide par comparaison appariee
(voir docs/JOURNAL.md). Seuls des (type, pointeur) autorises par les masques EXACTS du moteur sont emis (legalite garantie ; l'efficacite, elle, est a mesurer).
Modules : sam, silo_nuke, warship, cancel_attack, cancel_boat, embargo, target, ally_extend, ally_reject, donate, betray, delete, emoji.
`emoji` n'a AUCUN effet strategique connu (cosmetique) : il ne sert qu'a la couverture technique."""
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.teacher_v2 import TeacherV2

T = S.T
ALL_MODS = ("sam", "silo_nuke", "warship", "cancel_attack", "cancel_boat", "embargo", "target", "ally_extend", "ally_reject", "donate", "betray", "delete", "emoji")


class TeacherV4(TeacherV2):
    name = "teacher_v4"

    def __init__(self, seed=0, mods="all", nuke_gold_mult=1.5, **kw):
        super().__init__(seed=seed, **kw)
        self.mods = set(ALL_MODS) if mods == "all" else (set() if mods in ("", "none") else set(mods.split(",") if isinstance(mods, str) else mods))
        bad = self.mods - set(ALL_MODS); assert not bad, f"modules inconnus {bad}"
        self.nuke_gold_mult = nuke_gold_mult; self.last = {}; self.boat_seen = {}; self.count = {}; self.used = {}

    def _due(self, key, every):
        if self.i - self.last.get(key, -10**9) >= every: self.last[key] = self.i; return True
        return False

    def act(self, obs, st, costs, cands):
        out = self._record(self._act4(obs, st, costs, cands)); return out

    def _record(self, out):
        for a in out: n = S.TYPES[a[0]]; self.used[n] = self.used.get(n, 0) + 1
        return out

    def _act4(self, obs, st, costs, cands):
        out = super().act(obs, st, costs, cands)
        if st.get("spawnPhase") or not self.mods: return out
        tm = obs["type_mask"]; s = st["self"]; pl = st["players"]; po = S.OFF["players"][0]; u = s["units"]; gold, troops = s["gold"], s["troops"]
        used = {a[0] for a in out}; extra = []

        def slots(t): return np.flatnonzero(obs["ptr_mask"][T[t]])
        def want(t, ptr, par=0, high=False):
            if tm[T[t]] and T[t] not in used and (len(out) + len(extra) < S.M_SUB or high):
                extra.append((T[t], int(ptr), int(par), high)); used.add(T[t]); self.count[t] = self.count.get(t, 0) + 1; return True
            return False
        threat = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"])
        n_city, n_port = u.get("City", 0), u.get("Port", 0)
        # --- defense : SAM (apres 3 villes, 1 + villes/4), poste de defense deja gere par v2
        if "sam" in self.mods and n_city >= 3 and u.get("SAM Launcher", 0) < 1 + n_city // 4 and gold > 1.5 * costs.get("SAM Launcher", 1e18) and tm[T["BUILD_SAM Launcher"]] and self._due("sam", 6):
            sl = slots("BUILD_SAM Launcher"); want("BUILD_SAM Launcher", self.rng.choice(list(sl)), high=threat > 0)
        # --- armes nucleaires : silo des qu'on est riche, bombe sur le plus gros ennemi voisin
        if "silo_nuke" in self.mods:
            if n_city >= 4 and u.get("Missile Silo", 0) == 0 and gold > 2 * costs.get("Missile Silo", 1e18) and tm[T["BUILD_Missile Silo"]] and self._due("silo", 8):
                want("BUILD_Missile Silo", self.rng.choice(list(slots("BUILD_Missile Silo"))))
            elif u.get("Missile Silo", 0) > 0 and self._due("nuke", 5):
                for nk in ("Atom Bomb",):
                    if tm[T["NUKE_" + nk]] and gold >= self.nuke_gold_mult * costs.get(nk, 1e18):
                        sl = slots("NUKE_" + nk); no = S.OFF["nuke"][0]; nc = cands["nuke"]; want("NUKE_" + nk, max(sl, key=lambda j: nc[j - no]["ownerTiles"])); break
        # --- marine de guerre
        if "warship" in self.mods and n_port >= 1:
            nw = u.get("Warship", 0)
            if nw < 1 + n_port and tm[T["BUILD_Warship"]] and gold > 2 * costs.get("Warship", 1e18) and self._due("warship", 10):
                want("BUILD_Warship", self.rng.choice(list(slots("BUILD_Warship"))))
            elif nw > 0 and tm[T["MOVE_WARSHIPS"]] and self._due("move", 25):
                want("MOVE_WARSHIPS", self.rng.choice(list(slots("MOVE_WARSHIPS"))))
        # --- annulations
        if "cancel_attack" in self.mods and tm[T["CANCEL_ATTACK"]] and threat > 0.5 * troops and self._due("cancel", 10):
            byid = {p["id"]: p for p in pl}; sl = slots("CANCEL_ATTACK"); ao = S.OFF["myatt"][0]
            for j in sl:
                a = st["outgoingAttacks"][j - ao]; tgt = byid.get(a["target"])
                if tgt is not None and a["troops"] < 0.3 * tgt["troops"]: want("CANCEL_ATTACK", j, high=True); break
        if "cancel_boat" in self.mods and tm[T["CANCEL_BOAT"]]:
            sl = slots("CANCEL_BOAT"); bo = S.OFF["myboat"][0]; boats = [x for x in st["units"] if x.get("type") == "Transport"] if isinstance(st.get("units"), list) else []
            for j in sl:
                b = boats[j - bo] if j - bo < len(boats) else None
                if b is None: continue
                first = self.boat_seen.setdefault(b["id"], self.i)
                if first >= 0 and self.i - first > 60:
                    self.boat_seen[b["id"]] = -1                      # UNE seule annulation par bateau (v4a : 495 annulations en 8 parties = boucle)
                    want("CANCEL_BOAT", j); break
        # --- diplomatie / economie
        if "embargo" in self.mods and tm[T["EMBARGO_ON"]] and self._due("embargo", 80):
            cand = [j for j in slots("EMBARGO_ON") if not pl[j - po]["allied"]]
            if cand: want("EMBARGO_ON", max(cand, key=lambda j: pl[j - po]["tiles"]))
        if "target" in self.mods and tm[T["TARGET_PLAYER"]] and self._due("target", 40):
            sl = slots("TARGET_PLAYER")
            if len(sl): want("TARGET_PLAYER", max(sl, key=lambda j: pl[j - po]["tiles"]))
        if "ally_extend" in self.mods and tm[T["ALLY_EXTEND"]] and self._due("extend", 15): want("ALLY_EXTEND", self.rng.choice(list(slots("ALLY_EXTEND"))))
        if "ally_reject" in self.mods and tm[T["ALLY_REJECT"]]:
            weak = [j for j in slots("ALLY_REJECT") if pl[j - po]["troops"] <= troops]
            if weak: want("ALLY_REJECT", weak[0])
        if "donate" in self.mods and tm[T["DONATE_TROOPS"]] and threat == 0 and troops > 0.8 * max(1, s["maxTroops"]) and self._due("donate", 120):
            al = [j for j in slots("DONATE_TROOPS") if pl[j - po]["allied"]]
            if al: want("DONATE_TROOPS", min(al, key=lambda j: pl[j - po]["troops"]), 0)
        if "betray" in self.mods and tm[T["ALLY_BREAK"]] and self._due("betray", 200):
            weak = [j for j in slots("ALLY_BREAK") if pl[j - po]["troops"] < 0.35 * troops and pl[j - po]["border"]]
            if weak: want("ALLY_BREAK", weak[0])
        if "delete" in self.mods and tm[T["DELETE_UNIT"]] and u.get("Defense Post", 0) > 14 and self._due("delete", 100):
            sl = slots("DELETE_UNIT"); mo = S.OFF["myunit"][0]; mu = st["units"] if isinstance(st.get("units"), list) else []
            dp = [j for j in sl if j - mo < len(mu) and mu[j - mo].get("type") == "Defense Post"]
            if dp: want("DELETE_UNIT", dp[0])
        if "emoji" in self.mods and tm[T["EMOJI"]] and self._due("emoji", 150): want("EMOJI", self.rng.choice(list(slots("EMOJI"))), 0)
        # fusion : les actions defensives prioritaires remplacent la derniere action de v2 si les 3 emplacements sont pris
        for t, ptr, par, high in extra:
            if len(out) >= S.M_SUB:
                if not high: continue
                out.pop()
            out.append((t, ptr, par))
        return out
