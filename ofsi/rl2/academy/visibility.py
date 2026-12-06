"""Catalogue de VISIBILITE : quels champs de l'etat (`state2`, `cands`, etat interne du professeur) le RESEAU voit-il, selon le profil d'observation ?

Sert a la validation des SkillSpec (STR-080B : « les experts ne doivent pas acceder a une observation interdite au reseau : soit enrichir
legalement le profil, soit marquer l'etiquette oracle hors ligne »). Un champ utilise par une fiche et absent du profil declare oblige la fiche a
se declarer `oracle` (labels hors ligne uniquement, jamais compares comme performance equitable).

Chaque entree : champ -> (profils ou le reseau le voit, source du FAIT). Profils : v2 (24 joueurs), v3 (64 joueurs + agregat), v4 (v3 + vues + jetons navals).
`memoire_professeur:*` = etat INTERNE d'un professeur (historique, compteurs, minuteries) : le reseau n'a pas de memoire (docs/NEURAL_LAB_PLAN.md:12),
donc jamais visible ; une etiquette qui en depend n'est pas une fonction de l'observation (bruit d'imitation irreductible)."""

V2, V3, V4 = "v2", "v3", "v4"
ALL = frozenset({V2, V3, V4})
V3UP = frozenset({V3, V4})
NONE = frozenset()

FIELDS = {
    # --- soi (space.py:98-101) ---
    "self.gold": (ALL, "space.py:98"), "self.troops": (ALL, "space.py:98"), "self.maxTroops": (ALL, "space.py:98 (troops/max)"),
    "self.tiles": (ALL, "space.py:98"), "self.borderTiles": (ALL, "space.py:98"), "self.tick": (ALL, "space.py:98"),
    "self.allies_count": (ALL, "space.py:99"), "self.tradingPartners": (ALL, "space.py:99"), "self.boats": (ALL, "space.py:99"),
    "self.boatsMax": (ALL, "space.py:99"), "self.canEmbargoAll": (ALL, "space.py:99"), "self.tradeGold": (ALL, "space.py:99"),
    "self.trainGold": (ALL, "space.py:99"), "self.unit_counts": (ALL, "space.py:101"), "self.afford": (ALL, "space.py:97,101"),
    "self.goldEarned": (NONE, "adapter/state2.mts:32 (fourni, non encode par build_obs)"),
    "self.targets": (NONE, "adapter/state2.mts:33 (non encode)"),
    # --- attaques (space.py:113-115) ---
    "incoming.troops": (ALL, "space.py:115 (8 premieres)"), "incoming.retreating": (ALL, "space.py:115"),
    "incoming.from": (NONE, "adapter/state2.mts:27 fourni, jete par space.py:115 (registre R-03)"),
    "outgoing.troops": (ALL, "space.py:114"), "outgoing.retreating": (ALL, "space.py:114"),
    "outgoing.target_is_player": (ALL, "space.py:114 (booleen seulement)"),
    "outgoing.target_id": (NONE, "adapter/state2.mts:26 fourni ; space.py:114 ne garde que target is not None"),
    # --- joueurs listes (space.py:79-86) ---
    "players.tiles": (ALL, "space.py:83"), "players.troops": (ALL, "space.py:83"), "players.relation": (ALL, "space.py:80-81 (MA relation envers eux)"),
    "players.type": (ALL, "space.py:82"), "players.flags": (ALL, "space.py:84 (allied, border, canAttack, canTrade, embargo*, incomingRequest, can*)"),
    "players.theirRelation": (NONE, "adapter/state2.mts:58 fourni, non encode par player_feat"),
    "players.allianceInfo": (NONE, "adapter/state2.mts:61 fourni, non encode"),
    "players.position": (NONE, "aucun champ de coordonnees joueur (AUDIT_R&D §2)"),
    "players.beyond_list": (frozenset({V3, V4}), "agregat othersSummary space.py:102-104 (v3/v4 seulement)"),
    # --- mes unites (space.py:108-112) ---
    "my_units.type_level_xy": (ALL, "space.py:112"), "my_units.upgradable": (ALL, "space.py:112"),
    "my_units.transport_positions": (ALL, "space.py:136-137 (banque myboat)"),
    "my_units.transport_destination": (NONE, "non encode (aucun champ de destination)"),
    # --- candidats (space.py:122-139) ---
    "cands.boat_basic": (ALL, "space.py:122-125"), "cands.boat_route_danger": (frozenset({V4}), "space.py:191-199, 215-217 (BOATX, v4)"),
    "cands.tiles": (ALL, "space.py:126-127"), "cands.upgrade": (ALL, "space.py:128-131"), "cands.nuke": (ALL, "space.py:132-133"),
    "cands.warship": (ALL, "space.py:134"), "cands.spawn": (ALL, "space.py:139"),
    # --- unites adverses ---
    "enemy_units.naval": (frozenset({V4}), "space.py:63-66, 208-214 (jetons navals visibles, v4)"),
    "enemy_units.structures": (frozenset({V4}), "space.py:67-68 (canaux hostile_struct/hostile_port, v4)"),
    "enemy_units.land": (NONE, "adapter/state2.mts:24 me.units() seulement ; aucune unite adverse en v2/v3"),
    "world.trade_ships": (NONE, "nombre de navires de commerce : non encode (DIAGNOSTIC_REVENUS le lit via replay_view, hors observation)"),
    # --- etat interne des professeurs (jamais visible) ---
    "memoire_professeur:historique_tuiles": (NONE, "teacher_v2.py:52 (stalled sur 6 decisions), teacher_v3.py:57 (12)"),
    "memoire_professeur:minuteries": (NONE, "teacher_v2.py:64 (asked, 160), :80 (i % 4), :82 (last_boat, 5), :108 (i % 3) ; teacher_v3.py:19-22 (_gap) ; teacher_v4.py:33-35 (_due)"),
    "memoire_professeur:age_transport": (NONE, "teacher_v4.py:97 (boat_seen)"),
    "memoire_professeur:tuiles_bombardees": (NONE, "teacher_v4.py:74"),
    "hasard_professeur:placement": (NONE, "teacher_v2.py:95 (rng.choice), :48 (departage d'apparition)"),
}

PROFILES = (V2, V3, V4)


def visible(field, profile):
    """True si le reseau du profil voit le champ ; KeyError si le champ est inconnu du catalogue (refus explicite plutot que supposition)."""
    return profile in FIELDS[field][0]


def hidden_fields(fields, profile):
    """Champs NON visibles dans le profil (ordre conserve). Leve KeyError sur un champ inconnu."""
    return [f for f in fields if not visible(f, profile)]
