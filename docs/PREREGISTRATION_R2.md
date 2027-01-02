# Pré-enregistrement R2 — confirmation : v5 à plancher de réserve doublé (F) contre v5

Statut : **gelé le 2026-12-28, par le commit qui ajoute ce fichier, avant toute partie du bloc 201 M.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/r2_verdict.py`) : **82588bf9f4cfd8286b830467c8a52e6909bea534b54a41034512287cd0ee33c1**.

## 1. Pourquoi
- Criblage R1 (`reports/r1/verdict.json`, 270 paires) : F retenu par la règle gelée. Survie +9,63 pts [4,56 ; 14,84] ; victoires −0,74 pt [−8,28 ; 6,81]. Un criblage n'est pas une preuve, et le gain est sans doute un peu surestimé.
- Point faible relevé par le contradicteur : 40 % des paires changent de vainqueur, donc une vraie perte de victoires reste possible.

## 2. Bras (mêmes 1 260 graines)
- **V** : v5 (`teacher5`). **F** : `reserve5:1.3:0.30`. Aucun autre réglage.
- R1 n'est pas fusionné avec R2.

## 3. Graines et exécution
- **Bloc neuf bg201000001–1260** (réservé `r2_confirmation_reserve`), NorthAmerica Medium, 630 × 20 bots puis 630 × 100 bots, horizon 2500, CPU, 84 paquets de 15 graines × 2 bras = 168 tâches (`ops/r2/r2_coord.py`), cloud-principal, priorité 55. Environ 46 h.
- R1 annonçait 1 080 paires. Porté à **1 260 avant toute partie**, car les discordances observées (18,5 % et 40 %) dépassent celles supposées (12 % et 35 %).
- Version signée **0eca405c7ed7**, la même que R1, identité déjà vérifiée (`reports/r1/identite`). Si le conteneur redémarre ou change, l'identité est refaite avant de continuer.
- Les deux bras d'un paquet viennent de la même machine, sinon refus et paquet entier rejoué.
- **Reprise après incident** : une tâche relancée peut reprendre ses parties déjà finies (même version, même machine). Ces paquets (`secondes` < 300) sont listés dans le verdict, qui est alors aussi publié sans eux.
- Aucune issue lue avant les 2 520 parties. Une seule analyse.

## 4. Critères
Écarts F − V. « Survie » = vivant quand la partie s'arrête, même si un autre gagne.
- **Survie** : borne basse de l'IC 95 % (Newcombe) > 0 **et** écart ≥ +3 pts.
- **Victoires, non-infériorité** : borne basse de l'IC 95 % > **−5 pts**. Marge large : environ un sixième des victoires de v5.
- **CONFIRMEE** : les deux. **SURVIE_SEULE** : la survie seulement. **NON_CONFIRMEE** : sinon.
- Les deux critères sont exigés ensemble, donc pas de correction de multiplicité.

## 5. Conséquences décidées d'avance
- **CONFIRMEE** : F devient la référence scriptée à battre, en plus de v5. Prochaine étape : la même réserve dans le professeur d'it7 (`sam_pression`), avec son propre pré-enregistrement. Formulation permise : « F survit plus que v5 et ne perd pas plus de 5 points de victoires, sur NorthAmerica Medium ». Pas « F gagne plus ».
- **SURVIE_SEULE** : « victoires non conclues », et non « F perd des victoires ». F ne remplace pas v5.
- **NON_CONFIRMEE** : réglage abandonné, it7 reprend avec le professeur actuel.

## 6. Descriptif seulement
Cellules 20/100 bots, McNemar exact, fins de partie, part de territoire, rangs 1 et 2, morts avant la décision 320, survie à horizon commun par paire.

## 7. Puissance et limites
- Simulation avec les discordances de R1 (survie et victoires supposées indépendantes) : CONFIRMEE dans 0,6 % des cas sans effet réel ; 65 % pour +4 pts de survie à victoires égales, 78 % pour +5, 81 % pour +8 ; 67 % si F perd vraiment 0,7 pt de victoires, 36 % s'il en perd 2,2, 2 % s'il en perd 5.
- Rien hors NorthAmerica Medium. Un succès améliore un bot à règles : **pas un progrès du réseau**.
