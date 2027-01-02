# Pré-enregistrement P1 — quel professeur pour it7 : réserve 0,30 ou réserve actuelle ?

Statut : **gelé le 2026-12-30, par le commit qui ajoute ce fichier, avant toute partie du bloc 202 M.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/p1_verdict.py`) : **5f592e51a45ccdc8355eabb400af40024566e8c67a55bd956fe95f50d8b825f2**.

## 1. Pourquoi
- R2 (confirmé) : v5 avec un plancher de réserve de 0,30 survit plus (+5,4 pts) et ne perd pas plus de 5 pts de victoires, de peu. Le protocole R2 fixait cette suite.
- Le professeur d'it7 (`sam_pression`) gagne plus que v5 mais survit un peu moins : environ +10,9 et −2,9 pts, **par une chaîne indirecte** (`reports/it7/professeur_contre_v5.json`), jamais mesuré face à face.
- Un élève qui copie un professeur moins solide que v5 ne peut pas battre v5 sur les deux critères. R2 ne dit rien de `sam_pression` : il faut le mesurer.

## 2. Bras (mêmes 900 graines)
- **V** : v5 (`teacher5`). **P** : professeur actuel (`profres:1.3:0.15`, réglages `sam_pression_complet` de la collecte). **R** : le même à réserve 0,30 (`profres:1.3:0.30`). Seul ce plancher change entre P et R.

## 3. Graines et exécution
- **Bloc neuf bg202000001–900** (réservé `p1_professeur_reserve`), NorthAmerica Medium, 450 × 20 bots puis 450 × 100 bots, horizon 2500, CPU, 60 paquets de 15 graines × 3 bras = 180 tâches (`ops/p1/p1_coord.py`), cloud-principal, priorité 55. Environ 51 h.
- Version signée attendue : **bdb0513eedae** (branche `release/v34-reserve`) = version de R2 + l'agent `profres`, rien d'autre.
- **Identité avant de lancer** (4 graines techniques, `reports/p1/identite`) : V doit redonner le v5 de S2, P l'ancien chemin de code du professeur, R doit en différer, sans erreur. Sinon, on ne lance pas. Refaite si le conteneur change.
- Les trois bras d'un paquet viennent de la même machine, sinon refus. Paquets repris (`secondes` < 300) listés, verdict alors aussi publié sans eux.
- Aucune issue lue avant les 2 700 parties. Une seule analyse.

## 4. Critères (écarts appariés, IC 95 % de Newcombe)
« Survie » = vivant quand la partie s'arrête, même si un autre gagne.
- **R bat v5** : victoires, borne basse > 0 **et** survie, borne basse > **−3 pts**.
- **RESERVE_RETENUE** : R bat v5, **et** R survit plus que P (borne basse > 0), **et** écart observé de victoires R − P ≥ −5 pts.
- **PROFESSEUR_ACTUEL** sinon.
- Conditions toutes exigées ensemble : pas de correction de multiplicité. La limite de −5 pts sur R − P porte sur l'écart observé : c'est un garde-fou de choix, **pas une preuve de non-infériorité**.

## 5. Conséquences décidées d'avance
- **RESERVE_RETENUE** : R devient le professeur d'it7. Les collectes it7 déjà faites (étiquetées par P) sont ré-étiquetées ou écartées, jamais mélangées telles quelles. La recette et l'évaluation d'it7 sont ensuite pré-enregistrées.
- **PROFESSEUR_ACTUEL** : P reste le professeur. Si R ne survit pas plus que P, la piste de la réserve est close pour le professeur. Si R perd trop de victoires, un seul essai suivant : réserve qui baisse quand l'agent mène, en criblage séparé.
- Formulations permises si R bat v5 : « ce bot à règles gagne plus que v5 et ne perd pas plus de 3 points de survie, sur NorthAmerica Medium ». Ce n'est **pas** « un réseau bat v5 ».

## 6. Descriptif seulement
P contre v5 (même calcul), cellules 20/100 bots, McNemar exact, fins de partie, territoire, rangs 1 et 2, morts avant la décision 320 et par tranche, survie à horizon commun.

## 7. Puissance et limites
- `p1_verdict.py --puissance` (critères supposés indépendants) : RESERVE_RETENUE dans 92 % des cas si R vaut +2,5 de survie et +9 de victoires contre v5 ; 62 % avec +1 et +8 ; 23 % avec 0 et +6. Sans gain sur P ou sans gain de victoires sur v5 : 1 % ou moins.
- Rien hors NorthAmerica Medium. Un succès améliore un professeur à règles : **pas un progrès du réseau**.
