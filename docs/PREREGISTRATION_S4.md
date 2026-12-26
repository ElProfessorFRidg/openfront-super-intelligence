# Pré-enregistrement S4 — it6 qui tire lui-même son apparition

Statut : **gelé le 2026-12-26, par le commit qui ajoute ce fichier, avant toute partie du bloc 89 M et avant toute lecture de C1.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/s4_verdict.py`) : **5f45d267165e2ae59046579e79242aa26677a8ec224eaef0e6b7bd1c4c99394b**.

## 1. Pourquoi
- S3 (bloc 88 M, criblage) : laisser v5 choisir seulement l'apparition donne +11,1 pts de victoires à it6 (109 contre 79 sur 270), autant que 300 décisions de v5.
- v5 ne choisit pas un « bon » endroit : il tire au hasard parmi les candidats situés sur la plus grande terre.
- Mesure hors ligne (54 graines de S3, aucune partie) : it6 met 100 % de sa probabilité sur ces mêmes candidats, avec une entropie normalisée de 0,998. Il a appris la règle de v5. Le décodage `spawngreedy:` (score maximal) la remplace par un choix figé : 260 apparitions distinctes sur 270 avec v5, 193 avec it6, concentrées au sud-est de la carte.
- Correction testée : tirer l'apparition selon les probabilités du réseau. Aucun réentraînement, aucun ordre de v5.
- Antécédent défavorable à rappeler : E1 (it3, 300 paires) n'avait **pas** confirmé cette idée (+3,7 pts de victoires, Holm 0,545 ; survie +9,0 pts, Holm 0,079).

## 2. Bras (mêmes 540 graines)
- **E** : it6 (5fa7af59…), apparition tirée par le réseau (agent = chemin du checkpoint).
- **R** : le même it6, apparition au score maximal (`spawngreedy:`), comme dans S2 et S3.
- **V** : v5 (`teacher5`).
- E et R ont le même réseau, la même graine de décodage et le même décodage pour tout le reste. Aucune variante ajoutée ensuite.

## 3. Graines et exécution
- **Bloc neuf bg89000001–540** (réservé `s4_apparition_tiree`), NorthAmerica Medium, 270 × 20 bots puis 270 × 100 bots, horizon 2500, CPU, 36 paquets de 15 graines × 3 bras = 108 tâches (`ops/s4/s4_coord.py`), version signée dee251fbeed4, cloud-principal, priorité 55.
- Les trois bras d'un paquet viennent de la même machine, sinon refus et paquet entier rejoué (choix sur statuts seulement).
- **Avant la soumission** : E rejoué deux fois doit être identique (graines bg99990001-04), sur la masse maximale, avec une apparition différente de R. Un écart arrête tout.
- Aucune issue lue avant les 1 620 parties. Une seule analyse.

## 4. Lecture
- **Test principal, unique** : victoires E − R, McNemar exact bilatéral, seuil 0,05.
  - **SURVIE_DEGRADEE** : survie E − R négative avec p < 0,05, quelles que soient les victoires.
  - **CORRECTION_CONFIRMEE** : p < 0,05 et écart positif. Le tirage devient le décodage par défaut des élèves.
  - **CORRECTION_NUISIBLE** : p < 0,05 et écart négatif.
  - **NON_CONFIRMEE** : sinon. On garde l'argmax par défaut et on ne relance pas le même essai.
- **Contre v5** : victoires et survie E − V, Holm sur 2. `bat_v5` exige des victoires significativement supérieures **et** une borne basse de l'IC 95 % de survie d'au moins −5 pts. Même dans ce cas, une confirmation sur un bloc neuf sera nécessaire avant toute annonce.
- Aussi publiés : IC 95 % de Newcombe, cellules 20/100 bots, fins de partie, R − V, nombre d'apparitions distinctes.

## 5. Puissance et limites
- Puissance simulée (46 % de paires discordantes) : 93 % pour un écart réel de 10 pts, 78 % pour 8, 54 % pour 6, 27 % pour 4. L'écart de S3 est probablement surestimé (sélection) : un résultat NON_CONFIRMEE n'exclura pas un petit gain.
- Rien hors NorthAmerica Medium. E1 avait montré, à titre descriptif, un signal inverse sur Europe et Asia pour le tirage uniforme.
- Un gain ici corrige un défaut de décodage ; ce n'est pas un progrès d'apprentissage.

## Amendement 1 — 26/12, 11:25 UTC, avant toute lecture d'issue
- **Constat :** le conteneur cloud (`w_b820a1a1`) a été remplacé vers 10:50 UTC et son disque est perdu. S4 en était à 4 tâches réussies : le paquet 00 complet et `s4_E_p01`. La nouvelle machine (`w_7f4dd1bc`, même processeur, PyTorch 2.15.0, même moteur) a forcément une autre identité.
- **Paquet 00** : gardé, ses trois bras viennent de l'ancienne machine.
- **Paquet 01** : coupé, donc rejoué en entier. Le résultat de `s4_E_p01` est écarté sans être lu.
- **Paquets 01 à 35** : tâches d'origine en attente annulées et resoumises sous le nom `s4b_*`, mêmes graines, mêmes agents, même version signée.
- **Machines** : cloud **ou** MSI, pour finir plus vite. Le coordinateur lie chaque paquet à une seule machine (`group`, `allow`, `sticky`). Le verdict refuse toujours un paquet partagé.
- **Identité par machine** : E et R rejouent bg99990001-04 et doivent donner exactement les résultats de `reports/s4/identite`. Le cloud le fait avant de jouer S4. Le MSI le fait à son retour ; en cas d'écart, ses paquets sont écartés sans être lus et rejoués sur le cloud.
- PLAN, empreinte, graines, bras, tests et seuils inchangés.
