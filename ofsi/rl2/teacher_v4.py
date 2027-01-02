"""Professeur v4 : TeacherV2 + MODULES de mecaniques jamais utilisees par v2 (mesure : 11/32 types, `benchmarks/coverage_teacher.json`).
PRINCIPES (revision du 2026-11-30 apres audit) :
- AUCUN module actif par defaut (`mods="none"` = v2 pur) : un module n'est active que s'il a ete valide par comparaison appariee (docs/JOURNAL.md). `mods="all"` n'existe que pour les tests de couverture.
- Profils SPECIALISES : defender, naval, diplomat, nuclear, economist (sous-ensembles de modules) + « all ».
- Les actions des modules ne font JAMAIS evincer une action v2 importante : a trois emplacements pleins, une action defensive urgente ne remplace que ATTACK_NEUTRAL ou BUILD_* de v2 (jamais ATTACK_PLAYER, alliances, defense).
- BUDGET D'OR coherent : le cout cumule des actions retenues dans UNE decision ne depasse pas l'or (les masques sont calcules AVANT l'execution successive des actions).
- Cibles/emplacements CHOISIS par critere (pas au hasard) : SAM au barycentre des actifs coûteux, navires vers le barycentre des ports, bombe H/MIRV selon l'or et la valeur de la cible, cible d'embargo/designation = menace reelle.
- Compteurs par type : `proposed`, `selected` (les niveaux executed/accepted/effective sont mesures par `ofsi/rl2/action_ledger.py` sur l'etat reel).
`emoji` n'a AUCUN effet strategique connu : cosmetique, couverture technique uniquement."""
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.teacher_v2 import TeacherV2

T = S.T
ALL_MODS = ("sam", "silo_nuke", "warship", "cancel_attack", "cancel_boat", "embargo", "target", "ally_extend", "ally_reject", "donate", "betray", "delete", "emoji")
PROFILES = {"none": (), "all": ALL_MODS,
            "defender": ("sam", "cancel_attack"), "naval": ("warship", "cancel_boat"), "diplomat": ("ally_extend", "ally_reject", "target", "donate"),
            "nuclear": ("silo_nuke", "sam"), "economist": ("embargo", "delete")}
KIND_OF = {"BUILD_SAM Launcher": "SAM Launcher", "BUILD_Missile Silo": "Missile Silo", "BUILD_Warship": "Warship", "BUILD_City": "City", "BUILD_Port": "Port", "BUILD_Factory": "Factory", "BUILD_Defense Post": "Defense Post",
           "NUKE_Atom Bomb": "Atom Bomb", "NUKE_Hydrogen Bomb": "Hydrogen Bomb", "NUKE_MIRV": "MIRV"}
EVICTABLE = ("ATTACK_NEUTRAL", "BUILD_City", "BUILD_Port", "BUILD_Factory", "UPGRADE")        # seules actions v2 qu'une action defensive urgente peut remplacer


class TeacherV4(TeacherV2):
    name = "teacher_v4"

    def __init__(self, seed=0, mods="none", **kw):
        super().__init__(seed=seed, **kw)
        self.mods = set(PROFILES[mods]) if isinstance(mods, str) and mods in PROFILES else (set(mods.split(",")) if isinstance(mods, str) and mods else set(mods or ()))
        bad = self.mods - set(ALL_MODS); assert not bad, f"modules inconnus {bad}"
        self.last, self.boat_seen, self.bombed = {}, {}, {}; self.used, self.proposed, self.selected, self.dropped = {}, {}, {}, {}

    def _due(self, key, every):
        if self.i - self.last.get(key, -10**9) >= every: self.last[key] = self.i; return True
        return False

    def act(self, obs, st, costs, cands):
        out = self._act4(obs, st, costs, cands)
        for a in out: n = S.TYPES[a[0]]; self.used[n] = self.used.get(n, 0) + 1
        return out

    @staticmethod
    def _dist(a, b): return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2

    def _act4(self, obs, st, costs, cands):
        out = super().act(obs, st, costs, cands)
        if st.get("spawnPhase") or not self.mods: return out
        tm = obs["type_mask"]; s = st["self"]; pl = st["players"]; po = S.OFF["players"][0]; u = s["units"]; gold, troops = s["gold"], s["troops"]
        W, H = st["map"]["w"], st["map"]["h"]; units = st["units"]; extra = []; used = {a[0] for a in out}

        def slots(t): return np.flatnonzero(obs["ptr_mask"][T[t]])
        def want(t, ptr, par=0, high=False):
            self.proposed[t] = self.proposed.get(t, 0) + 1
            if tm[T[t]] and T[t] not in used: extra.append((T[t], int(ptr), int(par), high)); used.add(T[t]); return True
            return False
        incoming = [a for a in st["incomingAttacks"] if not a["retreating"]]; threat = sum(a["troops"] for a in incoming)
        n_city, n_port = u.get("City", 0), u.get("Port", 0); byid = {p["id"]: p for p in pl}
        assets = [(x["x"] / W, x["y"] / H) for x in units if x["type"] in ("City", "Port", "Missile Silo", "Factory")]
        centroid = (np.mean([a[0] for a in assets]), np.mean([a[1] for a in assets])) if assets else None
        # --- SAM : au barycentre des actifs couteux, hors frontiere (protege l'interieur), apres 3 villes ; urgence si menace
        if "sam" in self.mods and n_city >= 3 and u.get("SAM Launcher", 0) < 1 + n_city // 4 and tm[T["BUILD_SAM Launcher"]] and self._due("sam", 6):
            sl = list(slots("BUILD_SAM Launcher")); c = cands["tiles_SAM Launcher"]; o = S.OFF["tiles_SAM Launcher"][0]
            inner = [j for j in sl if not c[j - o]["border"]] or sl
            best = min(inner, key=lambda j: self._dist((c[j - o]["x"], c[j - o]["y"]), centroid)) if centroid else inner[0]; want("BUILD_SAM Launcher", best, high=threat > 0)
        # --- armes nucleaires : silo ; puis bombe choisie par l'or et la valeur de la cible (jamais un allie)
        if "silo_nuke" in self.mods:
            if n_city >= 4 and u.get("Missile Silo", 0) == 0 and tm[T["BUILD_Missile Silo"]] and self._due("silo", 8):
                c = cands["tiles_Missile Silo"]; o = S.OFF["tiles_Missile Silo"][0]; sl = list(slots("BUILD_Missile Silo")); inner = [j for j in sl if not c[j - o]["border"]] or sl
                want("BUILD_Missile Silo", min(inner, key=lambda j: self._dist((c[j - o]["x"], c[j - o]["y"]), centroid)) if centroid else inner[0])
            elif u.get("Missile Silo", 0) > 0 and "nuke" in cands and self._due("nuke", 5):
                nc = cands["nuke"]; no = S.OFF["nuke"][0]
                for nk, mult in (("MIRV", 1.2), ("Hydrogen Bomb", 1.3), ("Atom Bomb", 1.5)):          # la plus puissante que l'on peut PAYER avec marge
                    if tm[T["NUKE_" + nk]] and gold >= mult * costs.get(nk, 1e18):
                        ok = [j for j in slots("NUKE_" + nk) if j - no < len(nc) and not (byid.get(nc[j - no]["owner"]) or {}).get("allied") and self.i - self.bombed.get(nc[j - no]["tile"], -10**9) > 20]     # jamais deux fois la meme tuile en 20 decisions (v2 bombardait la meme tuile en boucle)
                        if ok:
                            j = max(ok, key=lambda j: nc[j - no]["ownerTiles"]); self.bombed[nc[j - no]["tile"]] = self.i; want("NUKE_" + nk, j); break
        # --- marine de guerre : construire pres des ports ; deplacer vers le barycentre des ports (defense du littoral)
        if "warship" in self.mods and n_port >= 1:
            nw = u.get("Warship", 0)
            if nw < 1 + n_port and tm[T["BUILD_Warship"]] and gold > 2 * costs.get("Warship", 1e18) and self._due("warship", 10):
                c = cands["warship"]; o = S.OFF["warship"][0]; ports = [(x["x"] / W, x["y"] / H) for x in units if x["type"] == "Port"]; pc = (np.mean([p[0] for p in ports]), np.mean([p[1] for p in ports]))
                want("BUILD_Warship", min(slots("BUILD_Warship"), key=lambda j: self._dist((c[j - o]["x"], c[j - o]["y"]), pc)))
            elif nw > 0 and tm[T["MOVE_WARSHIPS"]] and self._due("move", 25):
                c = cands["warship"]; o = S.OFF["warship"][0]; ports = [(x["x"] / W, x["y"] / H) for x in units if x["type"] == "Port"]; pc = (np.mean([p[0] for p in ports]), np.mean([p[1] for p in ports]))
                want("MOVE_WARSHIPS", min(slots("MOVE_WARSHIPS"), key=lambda j: self._dist((c[j - o]["x"], c[j - o]["y"]), pc)))
        # --- annulations
        if "cancel_attack" in self.mods and tm[T["CANCEL_ATTACK"]] and threat > 0.5 * troops and self._due("cancel", 10):
            ao = S.OFF["myatt"][0]
            for j in slots("CANCEL_ATTACK"):
                a = st["outgoingAttacks"][j - ao]; tgt = byid.get(a["target"])
                if tgt is not None and a["troops"] < 0.3 * tgt["troops"]: want("CANCEL_ATTACK", j, high=True); break
        if "cancel_boat" in self.mods and tm[T["CANCEL_BOAT"]]:
            bo = S.OFF["myboat"][0]; boats = [x for x in units if x["type"] == "Transport"]
            for j in slots("CANCEL_BOAT"):
                b = boats[j - bo] if j - bo < len(boats) else None
                if b is None: continue
                first = self.boat_seen.setdefault(b["id"], self.i)
                if first >= 0 and self.i - first > 60: self.boat_seen[b["id"]] = -1; want("CANCEL_BOAT", j); break          # UNE annulation par bateau (v4a : boucle de 495)
        # --- diplomatie / economie
        if "embargo" in self.mods and tm[T["EMBARGO_ON"]] and self._due("embargo", 80):
            cand = [j for j in slots("EMBARGO_ON") if not pl[j - po]["allied"]]
            if cand: want("EMBARGO_ON", max(cand, key=lambda j: pl[j - po]["tiles"] * (2 if pl[j - po]["border"] else 1)))
        if "target" in self.mods and tm[T["TARGET_PLAYER"]] and self._due("target", 40):
            sl = list(slots("TARGET_PLAYER")); atk = {a["from"] for a in incoming}
            pick = [j for j in sl if pl[j - po]["id"] in atk] or sl                  # designer ceux qui NOUS attaquent d'abord
            if pick: want("TARGET_PLAYER", max(pick, key=lambda j: pl[j - po]["troops"]))
        if "ally_extend" in self.mods and tm[T["ALLY_EXTEND"]] and self._due("extend", 15): want("ALLY_EXTEND", min(slots("ALLY_EXTEND"), key=lambda j: -pl[j - po]["troops"]))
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
            mo = S.OFF["myunit"][0]; dp = [j for j in slots("DELETE_UNIT") if j - mo < len(units) and units[j - mo]["type"] == "Defense Post"]
            if dp: want("DELETE_UNIT", dp[0])
        if "emoji" in self.mods and tm[T["EMOJI"]] and self._due("emoji", 150): want("EMOJI", slots("EMOJI")[0], 0)
        # --- fusion avec budget d'or ; une action defensive urgente ne remplace que les actions v2 evincables
        budget = gold - sum(costs.get(KIND_OF.get(S.TYPES[a[0]], ""), 0) for a in out)
        for t, ptr, par, high in extra:
            name = S.TYPES[t]; cost = costs.get(KIND_OF.get(name, ""), 0)
            if cost > budget: self.dropped["or:" + name] = self.dropped.get("or:" + name, 0) + 1; continue
            if len(out) >= S.M_SUB:
                ev = [k for k, a in enumerate(out) if S.TYPES[a[0]] in EVICTABLE]
                if not high or not ev: self.dropped["place:" + name] = self.dropped.get("place:" + name, 0) + 1; continue
                out.pop(ev[-1])
            out.append((t, ptr, par)); budget -= cost; self.selected[name] = self.selected.get(name, 0) + 1
        return out
