---
name: openfront-scientific-integrity
description: Règles d'intégrité scientifique et de représentativité pour tout travail d'entraînement, d'évaluation, de benchmark ou de dashboard du projet OpenFront Super Intelligence. À appliquer avant de lancer une expérience, de conclure sur un résultat, de modifier un benchmark, ou de présenter une capacité comme acquise.
---

# Intégrité scientifique OpenFront SI

Ces règles viennent d'erreurs RÉELLES de ce projet (docs/JOURNAL.md). Elles sont impératives.

## 1. Rien n'est inventé, rien n'est simulé
- Aucun chiffre, aucune capacité, aucune partie, aucun affichage fictifs. Une information indisponible s'écrit « indisponible ».
- Un test unitaire ne prouve pas une capacité d'intelligence. Un scénario qui s'exécute ne prouve pas la maîtrise stratégique.
- Ne jamais écrire une estimation comme une mesure ; marquer ESTIMÉ / MESURÉ / OBJECTIF.

## 2. Représentativité AVANT résultat (priorité absolue)
- Les évaluations et entraînements doivent refléter les VRAIES parties OpenFront : cartes officielles (priorité : World, World4000, Europe, NorthAmerica, SouthAmerica, Asia, Africa et grandes cartes), configuration publique officielle (`profile: "public_ffa"` : 400 bots, nations par défaut, overtime), tailles de populations réalistes.
- Une amélioration sur Onion à 8-12 bots n'est PAS une preuve de supériorité sur World à 200 joueurs. Toujours rapporter par carte, difficulté, nombre de joueurs, type d'adversaire, position initiale, durée.
- Aucune limite structurelle arbitraire (ex. 24 joueurs observés) : représentation scalable (`OFSI_OBS=v3`) ou justification mesurée.

## 3. Vérifier ce qu'on a réellement exécuté
- Après toute génération de benchmark : relire les fichiers de sortie et COMPTER (cartes, nombre de bots, difficultés, graines). Le bug `make_specs` (2 512 parties toutes à 12 bots alors que le protocole annonçait 8 et 12) est passé inaperçu parce que cette vérification n'a pas été faite.
- Enregistrer la configuration complète dans chaque résultat ; ne jamais décrire dans un journal une configuration qu'on n'a pas relue.

## 4. Protocole avant résultats
- Écrire hypothèse, critères de succès, jeu d'évaluation, test statistique et limites AVANT de lancer. Pas de critère ajusté après coup.
- Comparaisons APPARIÉES sur les mêmes parties, mêmes graines, même machine/décodage. McNemar exact pour les victoires ; IC de Wilson ; bootstrap par partie pour les métriques continues.
- Calculer la PUISSANCE (`ofsi/power.py`) : 96 parties n'ont que 29 % de puissance pour +10 points. Un résultat non significatif n'est PAS une preuve d'absence d'effet.
- Un gain observé sur le jeu qui a servi à choisir est suspect (malédiction du vainqueur mesurée : 46/96 → 36/96). Toute amélioration doit être CONFIRMÉE sur des parties/graines/configurations INÉDITES, jamais utilisées pour choisir ni pour entraîner.
- Évaluer les politiques entraînées en mode ÉCHANTILLONNÉ (le glouton a fait chuter un agent de 31/48 à 6/48) ; justifier le mode.

## 4bis. Séparation entraînement / évaluation
- Les données d'évaluation ne servent JAMAIS à entraîner le modèle évalué ; dossiers et manifestes séparés (`data/live/` entraînement, `data/live_eval/` évaluation). Ne pas mélanger trajectoires en politique (avec log-probs) et hors politique.
- Garder des cartes, configurations et graines inédites pour la validation finale ; ne pas y toucher pendant le développement.

## 5. Pièges déjà rencontrés (ne pas les répéter)
- Un test destructif (`glob` + suppression sur le vrai `runs/`) a détruit des checkpoints : tout test travaille dans un dossier temporaire et ne supprime que ce qu'il a créé.
- Chronométrer sur une charge simplifiée (petite carte) ne se transporte pas à la charge réelle : benchmarker sur la distribution réelle.
- Pools de processus utilisant PyTorch : `torch.set_num_threads(1)` par travailleur.
- Un résultat positif doit être répliqué ; un résultat négatif doit être consigné avec la même rigueur.
- Versionner (`git add -f`) les checkpoints qui servent de preuve ; vérifier les SHA-256.

## 6. Avant de déclarer une capacité « maîtrisée »
Distinguer : (a) action techniquement exécutable, (b) action utilisée, (c) action utilisée utilement (effet mesuré), (d) maîtrise stratégique démontrée contre des adversaires variés sur parties inédites. Seul (d) autorise le mot « maîtrisé ».
