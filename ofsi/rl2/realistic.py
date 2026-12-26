"""Curriculum REPRESENTATIF (MISSION §47) : vraies cartes officielles, populations croissantes (20 -> 400 bots + nations par defaut), overtime des FFA publics.
Separation STRICTE entreprise/validation : les cartes de VALIDATION ne sont jamais echantillonnees a l'entrainement. Poids de carte : rang « vedette » et taille issus de registry/maps_official.json (metadonnees officielles ;
les poids de rotation du serveur officiel sont inaccessibles hors ligne et aucun serveur n'est contacte)."""
import json, pathlib, collections
import numpy as np

REG = pathlib.Path(__file__).resolve().parents[2] / "registry" / "maps_official.json"
# Cartes de VALIDATION (INEDITES a l'entrainement) : 2 cartes vedettes continentales + 1 monde alternatif + 2 grandes cartes variees.
HOLDOUT_MAPS = ["Asia", "SouthAmerica", "GiantWorldMap", "Australia", "MiddleEast"]
# ATTENTION (2026-12-07) : HOLDOUT_MAPS = exclusion d'ENTRAINEMENT, pas « cartes inedites ». Asia et SouthAmerica sont deja CONSOMMEES en evaluation de developpement (sel75/sel78/H6/E1E3) ;
# seules FINAL_RESERVED_MAPS (ofsi/rl2/reserved.py) restent reservees a la confirmation finale. La liste n'est PAS modifiee (specs des entrainements/evaluations en cours inchangees).
from ofsi.rl2.reserved import FINAL_RESERVED_MAPS, DEV_EVAL_MAPS
assert set(HOLDOUT_MAPS) == set(DEV_EVAL_MAPS) | set(FINAL_RESERVED_MAPS), "HOLDOUT_MAPS doit rester l'union des cartes d'evaluation de developpement et des cartes finales"
# Cartes d'ENTRAINEMENT : vedettes (World, Europe, NorthAmerica, Africa) + cartes continentales/grandes variees ; World4000 inclus quand le debit le permet (cout mesure : voir journal).
TRAIN_MAPS = ["World", "Europe", "NorthAmerica", "Africa", "Britannia", "Oceania", "Iceland", "BlackSea", "Aegean", "Pangaea", "Caucasus", "Canada"]
# Etapes : (nombre de bots, poids des cartes grandes). Les bots s'ajoutent aux nations par defaut de la carte.
STAGES = [dict(bots=(20, 50)), dict(bots=(50, 100)), dict(bots=(100, 200)), dict(bots=(200, 400)), dict(bots=(400, 400))]


def _reg():
    return {m["id"]: m for m in json.loads(REG.read_text(encoding="utf-8"))}


def validate_disjoint():
    assert not (set(HOLDOUT_MAPS) & set(TRAIN_MAPS)), "cartes de validation presentes dans l'entrainement"
    R = _reg(); missing = [m for m in HOLDOUT_MAPS + TRAIN_MAPS if m not in R]; assert not missing, f"cartes inconnues du moteur : {missing}"


def map_weights(maps):
    R = _reg(); w = []
    for m in maps:
        r = R[m]; feat = 3.0 if r["featuredRank"] else 1.0; w.append(feat * (1.0 + np.log10(max(1, r["tiles"]) / 1e6 + 1.0)))      # vedette x3 ; legerement plus de poids aux grandes cartes
    w = np.array(w); return (w / w.sum()).tolist()


class RealCurriculum:
    """Meme interface que ppo2.Curriculum : monte d'etape quand la SURVIE glissante depasse le seuil (la victoire est trop rare a grande echelle) ; 25 % de consolidation."""
    def __init__(self, win=40, up=0.6, maps=None):
        validate_disjoint(); self.stage, self.hist, self.win, self.up, self.log = 0, collections.deque(maxlen=win), win, up, []; self.maps = maps or TRAIN_MAPS; self.w = map_weights(self.maps)

    def sample(self, rng):
        st = self.stage if rng.random() > 0.25 else rng.randrange(0, self.stage + 1); lo, hi = STAGES[st]["bots"]
        return {"map": rng.choices(self.maps, self.w)[0], "bots": rng.choice([lo, hi]) if lo != hi else lo, "difficulty": "Medium", "overtime": True, "_stage": st}

    def report(self, info, upd):
        if info["cfg"].get("_stage") != self.stage: return
        self.hist.append(1.0 if (info["win"] or info["end"] in ("timeout",)) else 0.0)        # survie jusqu'a l'horizon ou victoire
        if len(self.hist) == self.win and sum(self.hist) / len(self.hist) >= self.up and self.stage < len(STAGES) - 1:
            self.log.append({"update": upd, "from": self.stage, "to": self.stage + 1, "survie": sum(self.hist) / len(self.hist), "n": self.win}); self.stage += 1; self.hist.clear()
