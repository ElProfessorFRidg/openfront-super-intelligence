# Pré-enregistrement R1 — v5 avec une réserve de défense plus grande (criblage)

Statut : **gelé le 2026-12-27, par le commit qui ajoute ce fichier, avant toute partie du bloc 200 M.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience et publication de la version signée délégués par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/r1_verdict.py`) : **5e9cafced7c9892f9dc7c1a08ac1548649627f8874182068fa9a257dd44f4c58**.

## 1. Pourquoi
- Analyse exploratoire du 27/12 (`reports/it7/morts_professeur.json`) : la plupart des morts viennent d'empires jamais passés au-dessus de 250 k tuiles : 64 des 71 morts de v5 (E4), 106 des 169 du professeur (E5). Les règles ajoutées au professeur n'y changent rien.
- v5 garde en réserve `max(def_mult × menace, floor_frac × troupes max)`, réglé à 1,3 et 0,15. Aucun essai de ce réglage n'a été retrouvé dans le dépôt.
- Hypothèse, non démontrée : une réserve plus grande évite une partie de ces morts. Risque connu : elle peut freiner l'expansion et coûter des victoires.

## 2. Bras (mêmes 270 graines)
- **V** : v5 (`teacher5`).
- **M** : `reserve5:2.0:0.15`, réserve plus grande seulement face à une menace.
- **F** : `reserve5:1.3:0.30`, plancher de réserve doublé en permanence.
- Aucun autre réglage ajouté ensuite.

## 3. Graines et exécution
- **Bloc neuf bg200000001–270** (réservé `r1_reserve_v5`), NorthAmerica Medium, 135 × 20 bots puis 135 × 100 bots, horizon 2500, CPU, 18 paquets de 15 graines × 3 bras = 54 tâches (`ops/r1/r1_coord.py`), cloud-principal, priorité 55 (avant la collecte it7, 30).
- Version signée **0eca405c7ed7** (branche `release/v34-reserve`) = code de dee251fbeed4 repris à l'identique + l'agent `reserve5`.
- Les trois bras d'un paquet viennent de la même machine, sinon refus et paquet entier rejoué.
- **Avant la soumission** : auto-test de la version réussi ; sur bg99990001-04, `reserve5:1.3:0.15` et `teacher5` redonnent exactement le v5 de `reports/s2/identite` ; M et F tournent sans erreur et changent le jeu. Un écart arrête tout.
- Aucune issue lue avant les 810 parties. Une seule analyse.

## 4. Lecture (criblage, jamais une preuve de supériorité)
Écarts candidat − V, en points :
- **PROMETTEUR** : survie ≥ +3 **et** victoires ≥ −4.
- **ABANDON** : survie ≤ 0 **ou** victoires < −8.
- **AMBIGU** : sinon. Pas de confirmation, la piste est fermée pour ce réglage.
- S'il y a deux PROMETTEUR : plus de survie, puis plus de victoires, puis M. Un seul candidat passe en confirmation (bloc neuf, 1 080 paires, nouveau pré-enregistrement).
- Aussi publiés : McNemar exact, IC 95 % de Newcombe, Holm sur 4, cellules 20/100 bots, fins de partie. Descriptif seulement.

## 5. Puissance et limites
- Simulation (discordance supposée 12 % en survie, 35 % en victoires, indépendantes) : un réglage passe avec probabilité 6 % sans effet réel, 40 % pour +3 pts de survie, 70 % pour +5, 84 % pour +7 ; 39 % pour +5 pts de survie et −4 de victoires. Un petit gain réel peut donc être manqué.
- Rien hors NorthAmerica Medium.
- Un succès donnerait un meilleur professeur scripté, **pas un progrès du réseau**, et ne changerait rien au fait que l'élève n'a pas battu v5.
