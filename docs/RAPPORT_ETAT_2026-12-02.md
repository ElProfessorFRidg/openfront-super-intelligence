# Rapport d'état — OpenFront Super Intelligence (2026-12-02)

**Statut honnête : VALIDATION PARTIELLE. Le critère « battre les professeurs » n'est PAS atteint.** Tout ce qui suit est reproductible depuis `benchmarks/`, `perf/*.sh` et `docs/JOURNAL.md` ; aucune carte de confirmation (GiantWorldMap, Australia, MiddleEast) ni graine 82 000 001+ n'a été consommée.

## 1. Force mesurée (30 parties de sélection appariées, graines 72 000 001+, horizon 2 500, 0 censure)
| agent | victoires | défaites par victoire adverse | morts | survie |
|---|---|---|---|---|
| **professeur v5 (référence gelée)** | **19/30** | 7 | 4 | 26/30 |
| PPO ancré depuis dagger3 (40 192 décisions) | 8/30 (p=0,019 vs v5) | 11 | 11 | 19/30 |
| BC DAgger3 (107 736 décisions) | 5/30 (p=0,0013 vs v5) | 13 | 12 | 18/30 |
PPO vs dagger3 : 8 vs 5 victoires, p=0,45 (non significatif). **Aucun modèle neuronal n'égale v5.**

## 2. Enseignements mesurés
- **L'horizon court sous-estime tout le monde** : v5 passe de 10/30 (horizon 1 000) à 19/30 (2 500) ; la survie seule ne mesure pas la force (STR-039/041).
- **La loss de validation ne prédit pas la force** : e05 → e11 : loss 2,81 → 2,05, survie 6/30 → 18/30 puis plateau ; dagger3 (+39 % de données) = dagger2 en force.
- **Les fréquences d'actions sont reproduites** par le réseau (diag_ranks/diag_types) ; l'écart vient de la qualité des choix/boucle fermée, pas de l'omission.
- **Les emplacements de construction du professeur sont aléatoires** (`rng.choice`) : rien à imiter ; un placement « intérieur » déterministe (v6) n'améliore pas v5 (10/30 = 10/30 à 1 000).
- **World (parties complètes, 6 par agent)** : 0/18 victoires ; v5/PPO/dagger3 finissent 2ᵉ (5/6) derrière une NATION (0 bot vivant à la fin).
- **Optimisation de paramètres du professeur (ES)** : aucun gain (malédiction du vainqueur mesurée, 77/192 vs 83/192).

## 3. Intégrité et outillage (corrigés dans cette phase)
Attribution du ledger par crédits (STR-035/036), graines moteur d'entraînement uniques (STR-042), façonnage de récompense actualisé en option (STR-043), manifeste de reprise des évaluations (STR-044), notes ChatGPT suivies par `ofsi/notes_tracker.py` (STR-001…044 répondues, aucune « validée expérimentalement »).

## 4. Non démontré / non fait (MISSION.txt)
Aucun modèle neuronal > professeur ; self-play/ligues/curriculum adaptatif sans gain démontré ; tableau de bord et UX un clic partiellement vérifiés ; comparaison aux références publiques non exécutée (agents publics non exécutables localement ou sans licence) ; maîtrise tactique des mécaniques non établie (couverture technique 30/30 types) ; calcul distribué : coordinateur en ligne mais worker Windows bloqué (nouvelle version SIGNÉE à publier par le propriétaire de la clé).

## 5. Contraintes de calcul (chiffres)
Cloud : 4 cœurs, ≈ 4–10 décisions/s en parties réelles ; une évaluation de 30 parties à horizon 2 500 ≈ 1–2 h par agent ; un PPO de 40 k décisions ≈ 2 h. Le PC (i7-10700 16 threads, RTX 5060) ferait ≈ ×3–4 de débit CPU et un entraînement GPU, mais exige la release signée du worker. **Sans cela, les prochaines expériences cloud sont lentes et, jusqu'ici, négatives.**

## 6. Décisions utiles pour la suite (proposées, non engagées)
1. Publier la release signée du worker (débloque le PC/GPU).
2. Apprentissage à signal de victoire (reward plus informatif, parties complètes, troncature correcte) plutôt que plus de décisions de la même recette.
3. Snapshots appariés sur World (nation dominante) pour des leviers ciblés à état égal.
4. Seulement après un candidat qui bat v5 en parties appariées : confirmation sur cartes/graines réservées.

## Addendum (même jour) — PPO avec façonnage actualisé (STR-043)
À horizon 2 500 sur les mêmes 30 parties : **PPO d3b 6/30 victoires** (v5 19/30, p=0,0023 ; PPO d3 8/30 et dagger3 5/30 : différences non significatives). Le façonnage actualisé (avec horizon d'entraînement 2 500 et graine 1, confondus ; une reprise après redémarrage) n'améliore pas la conversion en victoires. v5 reste la référence ; aucun modèle neuronal ne l'égale.
