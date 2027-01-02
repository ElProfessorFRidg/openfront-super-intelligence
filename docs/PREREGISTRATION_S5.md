# Pré-enregistrement S5 — criblage d'OPEN avec réserve de troupes

Statut : **gelé le 2027-01-01, par le commit qui ajoute ce fichier, avant toute partie du bloc 203 M et avant toute lecture de P1.** Toute modification ultérieure sera un amendement daté. Choix de l'expérience délégué par Aubin.

Empreinte du `PLAN` (`ofsi/rl2/s5_verdict.py`) : **34bfb73500406506514da6d310be21fb6cf1cc9b8ba40bfbe6c64079ac252322**.

## 1. Pourquoi
- C1 : OPEN (v5 pendant 300 décisions, puis it5) gagne plus que v5 (+10,2 pts) mais survit moins (−6,9 pts). L'écart de morts apparaît après la bascule, surtout entre les décisions 601 et 1000.
- R2 : pour v5, une réserve de troupes plus grande (0,30 au lieu de 0,15) améliore la survie (+5,4 pts).
- Hypothèse : le réseau meurt parce qu'il engage trop de troupes. L'empêcher d'entamer une réserve rapprocherait sa survie de celle de v5 sans effacer son gain de victoires. R2 portait sur v5, pas sur le réseau : le transfert n'est pas acquis.

## 2. Bras (mêmes 540 graines)
- **V** `teacher5`. **O** `open5:300:<it5>`, identique à C1. it5 = `runs/_snap/spawn_it5_last.pt` (SHA-256 d0533cf1…).
- **G300** `openres5:300:0.30:300:<it5>` et **G600** `openres5:300:0.30:600:<it5>` : comme O, avec la réserve imposée dès la décision 301, ou dès la 601.
- Réserve = max(1,3 × troupes ennemies en attaque, 0,30 × troupes maximales). Attaques, bateaux et dons de troupes du réseau sont réduits au surplus, partagé entre les ordres d'une même décision ; l'ordre est retiré s'il reste moins de 1 500 troupes, ou moins de 1,22 fois celles de la cible. Un ordre qui tient dans le surplus n'est pas modifié. 0,30 vient de R2, sans réglage ici.

## 3. Exécution
- **Bloc neuf bg203000001–540** (réservé `s5_open_reserve`), NorthAmerica Medium, 270 × 20 bots puis 270 × 100 bots, horizon 2500, CPU.
- 36 paquets de 15 graines × 4 bras = 144 tâches (`ops/s5/s5_coord.py`) sur le **MSI**, version signée 41401a317d14, priorité 45 (avant la collecte it7). P1 reste seul sur le cloud.
- Les quatre bras d'un paquet viennent de la même machine, sinon refus ; le paquet entier est alors rejoué, choix sur statuts seulement. Après un plantage, `eval_resume` garde les parties finies.
- **Avant la soumission**, contrôle technique sur le MSI (graines bg99990001-04 et bg95500001-02) : V et O identiques à S1, réserve jamais active = O, G300 modifie au moins un ordre, aucune erreur. Un seul écart arrête tout.
- Aucune issue lue avant que les 2 160 parties soient complètes. Une seule analyse.

## 4. Décision (criblage, estimations ponctuelles)
- **PROMETTEUR** : survie ≥ v5 − 2 pts **et** victoires ≥ v5 + 4 pts.
- **ABANDON** : survie < O + 1 pt (la réserve n'aide pas) **ou** victoires < v5. Sinon **AMBIGU**.
- Un seul candidat retenu : plus grande somme des deux écarts contre v5, puis plus de survie, puis G600. Il passe en confirmation contre v5 (bloc neuf, nouveau pré-enregistrement). Sans PROMETTEUR, la piste « réserve imposée à it5 » s'arrête là.
- McNemar exact et IC 95 % de Newcombe : descriptifs, sans correction de multiplicité.

## 5. Puissance approchée (loi normale, critères supposés indépendants ; discordances de C1 : environ 20 % en survie, 37 % en victoires)
Erreur type contre v5 : 1,9 pt en survie, 2,6 pts en victoires. Chance qu'un candidat soit PROMETTEUR : environ 80 % si l'effet vrai est 0 en survie et +8 en victoires ; 39 % pour −2 et +6 ; moins de 1 % s'il ressemble à OPEN (−7 et +10).

## 6. Ce que S5 ne pourra pas dire
- Ni « G bat v5 », ni « la réserve à 300 vaut mieux qu'à 600 » : c'est un criblage, et l'effet du candidat choisi sera surestimé.
- G300 et G600 mélangent v5, le réseau et une règle écrite à la main : même un succès ne serait **pas** un progrès neuronal pur.
- Le nombre d'ordres réduits ou retirés sera publié. Rien hors NorthAmerica Medium, ni contre des humains ou des modèles publics.
