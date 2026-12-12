"""Registre d'actions par type : PROPOSEES (regle declenchee) / SELECTIONNEES (retenues dans la liste finale) / EXECUTEES (decodees en intent moteur) /
ACCEPTEES (effet observable dans l'etat suivant : le moteur rejette silencieusement les intents invalides, aucun retour direct) / EFFICACES (mesure par type quand elle est definie).
Les niveaux « acceptee » et « efficace » sont des MESURES D'ETAT (jamais supposees) ; pour les types sans effet observable individuel (TARGET_PLAYER, EMOJI, ...) la valeur est None, pas 0.
SURESTIMATIONS CONNUES (a ne jamais lire comme effet) : `efficaces` des attaques = gain de tuiles apres LATE decisions SANS exiger l'acceptation (cle `efficaces_acceptees` = les deux, 2026-12-07) ;
`acceptees` reste un PROXY d'etat. Deplacements de navires (2026-12-07) : un ordre ecrase par un ordre posterieur de la meme decision n'est plus credite, et l'acceptation exige un rapprochement de la destination.
Usage : ledger = Ledger(); a chaque pas : ledger.step(st_avant, costs, cands, actions, st_apres) ; ledger.summary()."""
import collections
from ofsi.rl2 import space as S

BUILDS = {"BUILD_" + k: k for k in ("City", "Port", "Defense Post", "Factory", "SAM Launcher", "Missile Silo")}
NUKES = {"NUKE_Atom Bomb": "Atom Bomb", "NUKE_Hydrogen Bomb": "Hydrogen Bomb", "NUKE_MIRV": "MIRV"}
MOVES = ("MOVE_WARSHIPS", "MOVE_WARSHIPS_N")
WINDOW, LATE = 3, 12                     # fenetre d'acceptation (decisions) ; delai de mesure d'efficacite (decisions)


class Ledger:
    def __init__(self):
        self.c = collections.defaultdict(lambda: collections.Counter()); self.pending = []; self.i = 0; self.hist = collections.deque(maxlen=LATE + 2)

    def proposed(self, name): self.c[name]["proposees"] += 1
    def selected(self, name): self.c[name]["selectionnees"] += 1

    def step(self, st, costs, cands, actions, st_after):
        self.i += 1; self.hist.append((self.i, st_after))
        for t, ptr, par in actions[:S.M_SUB]:
            name = S.TYPES[t]
            if name in ("STOP", "SPAWN"): continue
            try: it = S.decode(t, ptr, par, st, cands, st["units"])
            except Exception: it = None
            self.c[name]["selectionnees_ledger"] += 1
            if it is None: continue
            self.c[name]["executees"] += 1; self.pending.append({"i": self.i, "name": name, "before": st, "costs": costs, "it": it, "acc": None, "eff": None, "ptr": ptr})
        # Deplacements de navires (2026-12-07) : le moteur applique le DERNIER ordre move_warship d'un navire dans un meme pas ; un ordre anterieur n'est credite que pour ses navires
        # non repris par un ordre posterieur de la meme decision (avant : les deux etaient « acceptes » des que les navires bougeaient, 46/46 contre 17 reels, JOURNAL 2026-12-03).
        later = set()
        for p in reversed([p for p in self.pending if p["i"] == self.i and p["name"] in MOVES]):
            ids = set(p["it"].get("unitIds", [])); p["ids_eff"] = ids - later; later |= ids
        self.credit = self._credits(st, st_after)           # effets observes ce pas : chaque effet n'est attribue qu'a UN ordre (pas de double attribution)
        for p in self.pending:
            age = self.i - p["i"]
            if p["acc"] is None and age <= WINDOW:
                ok = self._accepted(p, st_after)
                if ok is True: p["acc"] = True; self.c[p["name"]]["acceptees"] += 1
                elif ok is None: p["acc"] = None; p["na"] = True
            if age == WINDOW and p["acc"] is None and not p.get("na"): p["acc"] = False; self.c[p["name"]]["rejetees_ou_sans_effet"] += 1
            if age == LATE and p["eff"] is None:
                e = self._effective(p, st_after)
                if e is not None:
                    p["eff"] = e; self.c[p["name"]]["efficaces" if e else "inefficaces"] += 1
                    if e and p["acc"] is True: self.c[p["name"]]["efficaces_acceptees"] += 1      # STR-035/036/074 : « efficaces » (attaques) n'exige PAS l'acceptation (gain de tuiles quelle qu'en soit la cause) ; celle-ci l'exige
        self.pending = [p for p in self.pending if self.i - p["i"] <= LATE]

    def _credits(self, before, after):
        """Credits d'attribution par pas : hausse du nombre d'attaques sortantes, de transports, d'unites par type, baisse d'or. Un ordre ne peut etre 'accepte' que s'il consomme un credit."""
        if "self" not in after or "self" not in before: return {}
        cr = {"attack": max(0, len(after["outgoingAttacks"]) - len(before["outgoingAttacks"])), "boat": max(0, self._units(after).get("Transport", 0) - self._units(before).get("Transport", 0)),
              "gold": max(0.0, before["self"]["gold"] - after["self"]["gold"])}
        cr["boat_gone"] = max(0, self._units(before).get("Transport", 0) - self._units(after).get("Transport", 0)); cr["troops"] = max(0.0, before["self"]["troops"] - after["self"]["troops"])
        for k in set(BUILDS.values()) | {"Warship"}: cr["u_" + k] = max(0, self._units(after).get(k, 0) - self._units(before).get(k, 0))
        for k in NUKES.values():                                   # bombes : unites en vol, comptees dans la liste globale des unites (hausse du nombre d'unites de ce type)
            cnt = lambda st: sum(1 for u in st.get("units", []) if u.get("type") == k); cr["n_" + k] = max(0, cnt(after) - cnt(before))
        return cr

    def _take(self, key, n=1):
        if self.credit.get(key, 0) >= n: self.credit[key] -= n; return True
        return False

    @staticmethod
    def _units(st): return st["self"]["units"] if "self" in st else {}

    def _accepted(self, p, after):
        if "self" not in after: return None
        b, name, it = p["before"], p["name"], p["it"]; sb, sa = b["self"], after["self"]
        if name in BUILDS or name in NUKES or name == "BUILD_Warship":
            k = BUILDS.get(name) or NUKES.get(name) or "Warship"; cost = p["costs"].get(k, 0)
            if name in NUKES: return self._take("n_" + k) or (cost > 0 and self._take("gold", 0.9 * cost))      # une bombe de plus en vol (un credit par bombe) ; sinon l'or ne baisse pas sous infiniteGold
            if self._take("u_" + k):
                self.credit["gold"] = max(0.0, self.credit.get("gold", 0.0) - cost)      # l'achat confirme par l'unite consomme aussi son debit : il ne peut pas valider un 2e ordre sans unite
                return True
            return self._take("gold", 0.9 * cost) if cost > 0 else False
        if name in ("ATTACK_NEUTRAL", "ATTACK_PLAYER"): return self._take("attack")      # seul critere : une attaque sortante de plus (la baisse de troupes seule n'est pas attribuable : attaques adverses, regeneration)
        if name == "BOAT": return self._take("boat")
        if name == "UPGRADE": uid = it.get("unitId"); return any(u["id"] == uid and u["level"] > next((x["level"] for x in b["units"] if x["id"] == uid), 99) for u in after["units"])
        if name == "CANCEL_ATTACK": aid = it.get("attackID"); return any(a["id"] == aid and a["retreating"] for a in after["outgoingAttacks"]) or all(a["id"] != aid for a in after["outgoingAttacks"])
        if name == "CANCEL_BOAT": return self._take("boat_gone")
        if name == "DELETE_UNIT": return all(u["id"] != it.get("unitId") for u in after["units"])
        if name in MOVES:                                      # PROXY : un navire que CET ordre commande encore (ids_eff) a bouge ; un ordre ecrase par un ordre posterieur n'est jamais credite
            # (un critere « rapprochement de la destination » a ete essaye : 10/28 faux negatifs sur test_escort.py game, routes contournant les iles ; ecarte.) Limite : une patrouille bouge aussi sans ordre.
            ids = p.get("ids_eff", set(it.get("unitIds", []))); mv = lambda st: {u["id"]: (u["x"], u["y"]) for u in st["units"] if u["id"] in ids}
            return bool(ids) and mv(b) != mv(after)
        pid = it.get("recipient") or it.get("targetID") or it.get("requestor") or it.get("target"); q = next((x for x in after["players"] if x["id"] == pid), None); q0 = next((x for x in b["players"] if x["id"] == pid), None)
        if name == "EMBARGO_ON": return None if q is None else bool(q["embargoedByMe"])
        if name == "EMBARGO_OFF": return None if q is None else (not q["embargoedByMe"])
        if name in ("ALLY_REQUEST",): return None            # acceptation par l'autre partie : suivie par le professeur (events), pas ici
        if name == "ALLY_BREAK": return None if q is None else (not q["allied"])
        if name == "ALLY_EXTEND": return None
        if name == "DONATE_GOLD": return self._take("gold", 1e-9)          # baisse d'or non deja attribuee a un achat/une bombe ; PROXY (depense concurrente indiscernable)
        if name == "DONATE_TROOPS": return self._take("troops", 1e-9)
        return None                                          # TARGET_PLAYER, EMOJI, ALLY_REJECT, EMBARGO_ALL : aucun effet observable individuel

    def _effective(self, p, after):
        """Efficacite MESUREE, uniquement quand elle est definie. ATTAQUE : gain de tuiles apres LATE decisions ; STRUCTURE : toujours presente apres LATE decisions."""
        if "self" not in after: return False if p["name"].startswith(("BUILD_", "ATTACK")) else None
        b = p["before"]["self"]; a = after["self"]; name = p["name"]
        if name in ("ATTACK_NEUTRAL", "ATTACK_PLAYER"): return a["tiles"] > b["tiles"]
        if name in BUILDS: k = BUILDS[name]; return self._units(after).get(k, 0) >= self._units(p["before"]).get(k, 0) + 1 if p.get("acc") else None
        return None

    def summary(self):
        out = {}
        for n, c in self.c.items():
            out[n] = dict(c)
        return out
