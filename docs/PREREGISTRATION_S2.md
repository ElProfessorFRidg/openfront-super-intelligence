# Pré-enregistrement S2 — criblage d'it6 et de son hybride OPEN6

Statut : **gelé le 2026-12-24, par le commit qui ajoute ce fichier, avant toute partie du bloc 87 M et avant toute lecture de C1.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/s2_verdict.py`) : **cd7f29552ca98e4a8da8761adee4a64f5d3d787fb47d9f027b4c742ec91a6ccb**.

## 1. Pourquoi
- it5 gagne un peu plus que v5 mais survit nettement moins (D2bis, −19,26 pts). it6 suit la même recette avec environ 8 fois plus de décisions et 2 fois plus de pas (`docs/PREREGISTRATION_IT6.md`).
- Deux questions : la nouvelle recette joue-t-elle mieux qu'it5 ? Un candidat (it6 seul, ou v5 pendant 300 décisions puis it6) mérite-t-il une confirmation contre v5 ?
- it6 : 24 époques, meilleure validation = dernière époque (val_total 1,5126). Cette perte n'est pas comparable à celle d'it5 et ne prouve rien en jeu. Comme elle baissait encore, l'entraînement n'est peut-être pas arrivé à son plancher.

## 2. Bras (mêmes 270 graines)
- **A** `spawngreedy:runs/_snap/spawn_it5_last.pt` (SHA-256 d0533cf1…) ; **B** `teacher5`.
- **IT6** `spawngreedy:runs/_snap/spawn_it6_last.pt` (SHA-256 5fa7af59…) ; **OPEN6** `open5:300:<it6>`, même seuil que dans S1 et C1.
- Aucun réglage, aucune variante ajoutée ensuite.

## 3. Graines et exécution
- **Bloc neuf bg87000001–270** (réservé `s2_criblage_it6`), NorthAmerica Medium, 135 × 20 bots puis 135 × 100 bots, horizon 2500, CPU.
- 18 paquets de 15 graines × 4 bras = 72 tâches (`ops/s2/s2_coord.py`), version signée dee251fbeed4, sur **cloud-principal** (le MSI est en veille prolongée). Priorité 55 : après C1.
- **Les quatre bras d'un paquet viennent de la même machine**, sinon le script refuse ; le paquet entier est alors rejoué, choix sur statuts seulement. Après un plantage, `eval_resume` garde les parties finies.
- **Avant la soumission** : identité technique du cloud avec le pipeline local de D2bis (it5, teacher5, `open5` toujours actif = teacher5 ; graines bg99990001-04), et fumée d'IT6 et OPEN6 sur bg95500001-02 (absence d'erreur seulement). Un seul écart arrête tout.
- Aucune issue lue avant que les 1 080 parties soient complètes. Une seule analyse.

## 4. Décision (criblage : estimations ponctuelles, règles de S1 inchangées)
- **PROMETTEUR** : survie ≥ v5 − 5 pts **et** victoires ≥ it5 − 3 pts **et** victoires ≥ v5. **ABANDON** : survie < v5 − 10 pts **ou** victoires < v5 − 5 pts. Entre les deux : **AMBIGU**.
- Un seul candidat retenu contre v5 : le plus de victoires, puis le plus de survie, puis IT6. Il passe en confirmation (bloc neuf, 1 080 paires, nouveau pré-enregistrement).
- **Progrès neuronal à confirmer** : it6 seul a une survie ≥ it5 + 5 pts **et** au moins autant de victoires. Cela ouvre une confirmation it6 contre it5, même si it6 est ABANDON contre v5.
- McNemar exact, IC 95 % de Newcombe et p de Holm sur les 8 comparaisons, à titre descriptif.

## 5. Ce que S2 ne pourra pas dire
- Ni « it6 bat v5 », ni « it6 > it5 » : à 270 paires, l'incertitude est d'environ ± 7 pts.
- Ni l'effet du volume de données seul : données, pas et mélange ont changé ensemble.
- OPEN6 contient une part de décisions de v5 (publiée) : ce ne serait pas un progrès neuronal pur.
- Rien hors NorthAmerica Medium, ni contre des humains ou des modèles publics.
