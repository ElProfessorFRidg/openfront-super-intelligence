# Pré-enregistrement I7 — le réseau it7, élève du professeur à réserve 0,30

Statut : **gelé le 2027-01-01, par le commit qui ajoute ce fichier, avant le premier pas d'entraînement d'it7 et avant toute partie du bloc 204 M.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/i7_verdict.py`) : **0cc437a10c5d6e0a1f61cb7880c1d2506513fdd4660d88c948c8c53d22dcee1b**.

## 1. Pourquoi
- S4 : it6 gagne plus que v5 (+9,07 pts) mais survit moins (−6,85). P1 : le professeur à réserve 0,30 gagne plus que v5 (+11,33) **et** survit plus (+7,44).
- Porte it7 (`PREREGISTRATION_IT7.md`) : ENTRAINER (rapport 1,111).
- Hypothèse : un élève de ce professeur, entraîné sur les situations où it6 conduit seul, garde les victoires et perd moins en survie. Rien ne garantit que l'élève hérite de la réserve.

## 2. Données
- 271 tâches `dagger_it7` (environ 2,7 M de décisions, graines 1201 à 1471, β = 0), étiquettes ramenées à la réserve 0,30 par `relabel_reserve.py`.
- Validation contre deux vraies collectes (`reports/it7r/relabel_1201.json`, `relabel_1350.json`) : états identiques ; accord 99,97 % et 99,96 % (contre 93,1 % et 91,9 % sans correction), 2 étiquettes abîmées à tort sur 20 993.
- Ces deux graines restent dans les données, avec l'étiquette **calculée**, comme les autres.
- Ni les données d'it4 à it6 (autre professeur), ni la nouvelle collecte `dagger_it7r` n'entrent dans cet entraînement. Manifeste sha256 : `reports/it7r/manifeste.json`.

## 3. Entraînement
- Recette d'it6 à l'identique, depuis zéro (`perf/run_bc_it7.sh`) : 24 époques, meilleure validation. Une seule graine, un seul essai. CPU du cloud.
- **Aucune partie jouée pour choisir un checkpoint.** Le sha du réseau est écrit dans `reports/i7/checkpoint.json` et commité avant la première partie.
- Limite connue : la validation d'it6 baissait encore à la 24e époque. On garde ce budget pour comparer à coût égal.
- Arrêt technique seulement : perte non finie ou données non conformes.

## 4. Évaluation
- Bras, mêmes 900 graines : **V** = v5 ; **A** = it6 ; **N** = it7. A et N tirent leur apparition (agent = chemin du checkpoint), comme le bras E de S4, seule référence d'it6 contre v5 dans ce décodage. S4 avait gardé l'argmax par défaut ; ce choix vaut ici pour les deux réseaux et ne teste pas l'apparition.
- **Bloc neuf bg204000001–900** (`i7_evaluation_it7`), NorthAmerica Medium, 450 × 20 bots puis 450 × 100 bots, horizon 2500, CPU, 60 paquets de 15 graines × 3 bras, version signée bdb0513eedae, même machine par paquet.
- **Identité avant de lancer** (graines bg99990001-04) : V = celui de P1, A = le bras E de S4, N rejoué deux fois identique, sans erreur. Sinon, on ne lance pas.
- **Hôte** (leçon de P1) : processeur et heure de démarrage notés à chaque contrôle. S'ils changent, identité refaite avant de continuer, et paquets à cheval signalés.
- Aucune issue lue avant les 2 700 parties. Une seule analyse, puis contradicteur neuf.

## 5. Critères (écarts appariés, IC 95 % de Newcombe)
« Survie » = vivant quand la partie s'arrête. Dans cet ordre :
1. **BAT_V5_A_CONFIRMER** : N − V, victoires borne basse > 0 **et** survie borne basse > −3 pts.
2. **PROGRES** : sinon, N survit plus qu'A (borne basse > 0) **et** écart observé de victoires N − A ≥ −5 pts.
3. **SANS_PROGRES** : sinon.

## 6. Conséquences décidées d'avance
- **BAT_V5_A_CONFIRMER** : même comparaison N contre V sur un bloc neuf, au moins aussi grand. Aucune annonce « un réseau bat v5 » avant.
- **PROGRES** : it7 devient l'élève qui conduit la collecte suivante, même professeur.
- **SANS_PROGRES** : pas de nouvelle collecte du même genre. On passe à la réserve appliquée aux ordres du réseau, ou à l'apprentissage sur le résultat des parties.

## 7. Puissance et limites
- `i7_verdict.py --puissance`, avec +9 pts de victoires sur v5 (critères supposés indépendants) : BAT_V5 dans 92 % des cas si it7 survit 3 pts de plus que v5, 60 % pour +1, 17 % pour −1, 2 % pour −3. Un échec n'exclura donc pas un réseau à peu près égal à v5 en survie.
- Professeur, états de collecte et composition des données changent ensemble entre it6 et it7 : un gain ne dira pas lequel agit.
- Une seule graine d'entraînement. Rien hors NorthAmerica Medium. Rien sur les humains.
