"""OFAL-lite (audit R&D STR-075/076, programme P0) : scanners d'invariants HORS LIGNE sur des resultats deja produits.

Aucun moteur lance, aucune partie jouee : lecture de JSON de benchmark (format ofsi/rl2/eval_big.py), de trajectoires de diagnostic
(reports/diag_*), de traces de decisions et de shards .npz (format ofsi/rl2/collect_v2.py). Chaque scanner : entree, regle, seuil,
sortie JSON (dict serialisable), test unitaire avec defaut injecte + temoin sans defaut (ofsi/rl2/ofal/test_ofal.py).

Modules : scanners.py (regles pures), loaders.py (lecture des fichiers), run.py (application et rapport : reports/ofal_lite/).
Resultats commentes : docs/OFAL_LITE.md.
"""
