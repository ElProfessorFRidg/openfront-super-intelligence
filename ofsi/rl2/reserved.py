"""Registre CENTRAL des cartes et graines reservees (separation developpement / confirmation finale ; skill openfront-scientific-integrity §4bis).
Contexte (JOURNAL 2026-12-03, PROTOCOLE_COMPARAISON §8) : `realistic.HOLDOUT_MAPS` melange deux notions : des cartes EXCLUES DE L'ENTRAINEMENT mais deja consommees en evaluation
de developpement (Asia, SouthAmerica : sel75/sel78/H6/E1E3) et les cartes de CONFIRMATION FINALE jamais jouees (GiantWorldMap, Australia, MiddleEast). Ce module les separe SANS modifier
`HOLDOUT_MAPS` (son contenu sert d'exclusion d'entrainement au curriculum : le changer modifierait les specs des entrainements/evaluations en cours).
- FINAL_RESERVED_MAPS / FINAL_SEED_BLOCK : confirmation finale ; tout outil d'evaluation doit les REFUSER sauf decision explicite (`allow_final=True`, option --final-confirmation).
- DEV_EVAL_MAPS : exclues de l'entrainement, utilisables en evaluation de developpement (deja consommees : jamais « inedites »).
- PREREG_SEED_BLOCKS : blocs attribues a des experiences pre-enregistrees (lecture seule ici : sert a refuser leur reutilisation fortuite par un outil de diagnostic)."""

FINAL_RESERVED_MAPS = ("GiantWorldMap", "Australia", "MiddleEast")
DEV_EVAL_MAPS = ("Asia", "SouthAmerica")
FINAL_SEED_BLOCK = (82_000_001, 82_999_999)               # graines bg82000001+ (eval_big : bg{seed0 + k}, k >= 1)
PREREG_SEED_BLOCKS = {                                     # bornes INCLUSES ; source : JOURNAL / PREREGISTRATION_* (blocs consommes ou attribues)
    "sel72_sel73_selection": (72_000_001, 73_999_999), "sel74_maskstop": (74_000_001, 74_999_999), "it2_regards": (75_000_001, 77_999_999),
    "it3_h5": (78_000_001, 78_999_999), "zero_smoke_dev": (79_000_001, 79_999_999), "zero_criblage": (80_000_001, 80_999_999), "zero_confirmation": (81_000_000, 81_999_999),
    "h6": (90_000_001, 90_999_999), "e1e3": (91_000_001, 91_999_999), "e2": (92_000_001, 92_999_999), "perception_pilote": (93_000_001, 93_999_999), "ref_publique": (94_000_001, 94_999_999), "fumee_technique_95": (95_000_001, 95_999_999), "e4_sam_vs_v5": (96_000_001, 96_999_999), "e5_pression": (97_000_001, 97_999_999), "e6_sans_rupture": (98_000_001, 98_999_999), "d1_distillation": (99_000_001, 99_999_999), "d2_it4_vs_v5": (83_000_001, 83_999_999), "d2bis_it5_vs_v5": (84_000_001, 84_999_999), "s1_criblage_hybrides": (85_000_001, 85_999_999), "c1_open_vs_v5": (86_000_001, 86_999_999), "s2_criblage_it6": (87_000_001, 87_999_999),  "s3_ablation_ouverture": (88_000_001, 88_999_999), "s4_apparition_tiree": (89_000_001, 89_999_999), "r1_reserve_v5": (200_000_001, 200_999_999), "r2_confirmation_reserve": (201_000_001, 201_999_999), "p1_professeur_reserve": (202_000_001, 202_999_999), "s5_open_reserve": (203_000_001, 203_999_999), "i7_evaluation_it7": (204_000_001, 204_999_999),
}


class ReservedRefused(SystemExit):
    def __init__(self, msg): print("REFUS (reserve) : " + msg, flush=True); super().__init__(10)


def _overlap(lo, hi, block): return not (hi < block[0] or lo > block[1])


def final_violations(maps, seed_lo, seed_hi):
    """Liste des violations de la reserve FINALE pour des cartes et une plage de graines numeriques [seed_lo, seed_hi] (incluse)."""
    v = [f"carte reservee a la confirmation finale : {m}" for m in maps if m in FINAL_RESERVED_MAPS]
    if seed_hi >= seed_lo and _overlap(seed_lo, seed_hi, FINAL_SEED_BLOCK): v.append(f"graines {seed_lo}-{seed_hi} chevauchent le bloc final {FINAL_SEED_BLOCK[0]}-{FINAL_SEED_BLOCK[1]}")
    return v


def prereg_overlaps(seed_lo, seed_hi):
    """Blocs pre-enregistres chevauches par [seed_lo, seed_hi] (informatif : un outil de diagnostic doit les refuser, un pipeline pre-enregistre les cite)."""
    return sorted(k for k, b in PREREG_SEED_BLOCKS.items() if _overlap(seed_lo, seed_hi, b))


def check_eval(maps, seed0, n_games, allow_final=False):
    """Garde d'eval_big : graines bg{seed0+1}..bg{seed0+n_games}. Refuse (code 10) la reserve finale sauf allow_final ; ne refuse PAS les blocs pre-enregistres (les pipelines les utilisent)."""
    lo, hi = seed0 + 1, seed0 + max(0, n_games); v = final_violations(maps, lo, hi)
    if v and not allow_final: raise ReservedRefused("; ".join(v) + " — relancer avec --final-confirmation UNIQUEMENT pour la confirmation finale decidee et pre-enregistree")
    if v: print("ATTENTION CONFIRMATION FINALE (forcee par --final-confirmation) : " + "; ".join(v), flush=True)
    return v
