# Pré-enregistrement S1 — criblage de deux hybrides it5 + v5 (GELÉ le 22/12)

Statut : **gelé le 2026-12-22 à 13:40 UTC, avant toute partie du bloc 85 M.** Toute modification ultérieure sera un amendement daté.

Décision d'Aubin (22/12) : choix de l'expérience délégué, protocole habituel. Empreinte du `PLAN` (`ofsi/rl2/s1_verdict.py`) : **284db238f130f0a5a6cc6d8e17fafbb2241a6bf43bb36dbb3a3de1ec4f3ca095**.

## 1. Pourquoi
- D2bis : it5 gagne un peu plus que v5 (+3,98 pts, fragile) mais survit nettement moins (−19,26 pts). v5 non battu.
- Lecture **exploratoire** des bruts D2bis (déjà levés de l'aveugle), qui a servi à concevoir les candidats :
  - territoire médian d'it5 contre v5 : 13,5 k contre 26,7 k tuiles à la décision 100 ; 31 k contre 49 k à 200 ; 135 k contre 182 k à 400. Le retard naît à l'ouverture ;
  - morts d'it5 : médiane à la décision 615 ; dans les 14 dernières décisions it5 n'a déjà plus que ~3 k tuiles. Un garde-fou déclenché seulement par une attaque arriverait trop tard, d'où le déclencheur « voisin nettement plus fort ».

## 2. Bras (mêmes 270 graines)
- **A** `spawngreedy:runs/_snap/spawn_it5_last.pt` (SHA-256 d0533cf1…, D2bis) ; **B** `teacher5`.
- **OPEN** `open5:300:<it5>` : v5 joue l'apparition et les 300 premières décisions, puis it5.
- **GUARD** `guard5:0.3:1.5:10:<it5>` : it5 joue, sauf en état fragile (attaques reçues ≥ 0,3 × mes troupes, ou voisin frontalier non allié ≥ 1,5 × mes troupes) où v5 décide, et pendant les 10 décisions suivantes.
- Seuils fixés a priori, sans réglage sur des résultats. Aucune variante ajoutée ensuite.

## 3. Graines et exécution
- **Bloc neuf bg85000001–270** (réservé `s1_criblage_hybrides`), NorthAmerica Medium, 135 × 20 bots puis 135 × 100 bots, horizon 2500, CPU.
- **Les quatre bras sur le MSI** (coordinateur, CPU, priorité 60, au-dessus de la collecte), paquets de 15 graines : 18 paquets × 4 bras = 72 tâches (`ops/s1/s1_coord.py`). Version signée **dee251fbeed4** = 0fabd38ff740 + agents hybrides ; agent 3.4 inchangé (autorisation d'Aubin du 22/12 pour toute modification du MSI). Machine perdue : les quatre bras du paquet sont rejoués ensemble ailleurs, choix sur statuts seulement.
- **Identité technique exigée avant le gel** (graines bg99990001-04, MSI contre pipeline local de D2bis) : A = it5, B = teacher5, `open5` toujours actif = teacher5, `guard5` jamais actif = it5. **Résultat (13:35 UTC) : 8/8 identiques, 16 parties** (`reports/s1/identite/`). Fumée des deux candidats sur bg95500001-02 (100 bots) : absence d'erreur seulement ; vu à cette occasion : v5 y prend 55 à 61 % des décisions de GUARD. Les seuils ne sont pas retouchés ; GUARD est donc à moitié un script.
- Aucune issue lue avant que les 1 080 parties soient complètes.

## 4. Décision (une seule analyse, estimations ponctuelles : c'est un criblage)
- **PROMETTEUR** : survie ≥ v5 − 5 pts **et** victoires ≥ it5 − 3 pts **et** victoires ≥ v5.
- **ABANDON** : survie < v5 − 10 pts **ou** victoires < v5 − 5 pts. Entre les deux : **AMBIGU**.
- Un seul candidat retenu : le plus de victoires, puis le plus de survie, puis OPEN. Il passe en confirmation (bloc neuf, 1 080 paires, nouveau pré-enregistrement).
- McNemar exact, IC 95 % de Newcombe et p corrigés par Holm sur les 8 comparaisons, publiés à titre descriptif. À 270 paires, l'incertitude sur la survie est d'environ ± 7 pts : un PROMETTEUR peut échouer en confirmation, un AMBIGU ne prouve rien.

## 5. Ce que S1 ne pourra pas dire
- Ni « hybride > v5 », ni un progrès **neuronal** : une partie des décisions vient du script v5 (part publiée, `part_decisions_v5`).
- Rien hors NorthAmerica Medium, ni contre des humains ou des modèles publics.
