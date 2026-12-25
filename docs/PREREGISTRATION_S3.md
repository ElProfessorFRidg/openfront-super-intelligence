# Pré-enregistrement S3 — d'où vient le retard d'ouverture d'it6 ?

Statut : **gelé le 2026-12-25, par le commit qui ajoute ce fichier, avant toute partie du bloc 88 M et avant toute lecture de C1.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/s3_verdict.py`) : **4227212f9dab4ae87ba4a6e37f5e8e14e2e15e361a6122391d44e1798c86e9ea**.

## 1. Pourquoi
- S2 (bloc 87 M) : it6, entraîné sur environ 8 fois plus de décisions qu'it5, n'a pas montré de progrès net en jeu. Faire ouvrir v5 pendant 300 décisions donne +10 pts de victoires par rapport à it6 seul (108 contre 81, calcul fait après coup).
- Observation exploratoire de S2 : le territoire médian d'it6 vaut environ la moitié de celui de v5 à la décision 100 (14 092 contre 26 348 tuiles), et 73 % à la décision 300. L'apparition diffère dans 264 parties sur 270.
- Question : ce retard vient-il du **lieu d'apparition** ou du **jeu d'ouverture** ? La réponse choisit le prochain entraînement. Avec it3 (E3), un déficit de survie restait à apparition égale ; it6 n'a pas été testé.

## 2. Bras (mêmes 270 graines, checkpoint it6 5fa7af59…)
- **K0** : it6 seul. **K1** : v5 choisit l'apparition, puis it6 joue tout. **K100**, **K300** : v5 joue les 100 ou 300 premières décisions, puis it6 (K300 = OPEN6 de S2).
- Aucun réglage, aucune variante ajoutée ensuite.

## 3. Graines et exécution
- **Bloc neuf bg88000001–270** (réservé `s3_ablation_ouverture`), NorthAmerica Medium, 135 × 20 bots puis 135 × 100 bots, horizon 2500, CPU, 18 paquets de 15 graines × 4 bras = 72 tâches (`ops/s3/s3_coord.py`), version signée dee251fbeed4, cloud-principal, priorité 55.
- Les quatre bras d'un paquet viennent de la même machine, sinon refus et paquet entier rejoué (choix sur statuts seulement).
- **Avant la soumission** : `open5:0` doit rejouer it6 seul à l'identique (graines bg99990001-04) et K1, K100 tourner sans erreur (bg95500001-02). Un écart arrête tout.
- Aucune issue lue avant les 1 080 parties. Une seule analyse.

## 4. Lecture (sur les victoires ; G = K300 − K0, P = K1 − K0)
- **GAIN_NON_REPRODUIT** : G < 5 pts. Aucun entraînement n'est lancé sur cette base.
- **APPARITION** : P ≥ 2/3 de G. Prochain essai : corriger le choix d'apparition de l'élève.
- **JEU_OUVERTURE** : P ≤ 1/3 de G. Prochain essai : collecte et entraînement concentrés sur les 300 premières décisions.
- **MIXTE** : entre les deux. Les deux corrections, dans un plan séparé.
- Aussi publiés : survie, McNemar exact, IC 95 % de Newcombe, Holm sur 6 tests (3 contrastes × victoires et survie), cellules 20/100 bots, K100 à titre descriptif, et stabilité de la lecture par bootstrap (10 000 tirages). **Si la classe retenue a moins de 60 % des tirages, la lecture est dite FRAGILE** et ne suffit pas à elle seule à engager un gros entraînement.

## 5. Ce que S3 ne pourra pas dire
- Rien contre v5 : ce bras n'est pas joué. Aucune supériorité, aucun progrès neuronal.
- À 270 paires, l'incertitude est d'environ ± 7 à 8 pts : la part P/G sera imprécise.
- K1 à K300 mélange lieu et jeu si leurs effets interagissent. Rien hors NorthAmerica Medium.
