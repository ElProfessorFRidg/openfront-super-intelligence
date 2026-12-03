# Récupération à très petit territoire : e08 à 1 tuile avec 99 % de ses troupes (STR-074, 2026-12-03)

Statut : **diagnostic**. Comptes bruts, aucune statistique inférentielle, aucune conclusion de force. Parties du benchmark de sélection `benchmarks/sel74_e08_maskstop1_n108.json` (graines 74 000 001+, déjà consommées pour la sélection). Aucune graine ≥ 82 000 001, aucune carte réservée (GiantWorldMap, Australia, MiddleEast). Niveaux de preuve : **FAIT** (mesuré dans un rejeu fidèle ou lu dans le code du moteur), **INFÉRÉ**, **CONTREFACTUEL** (intervention à partir d'états identiques), **HYPOTHÈSE**.

## 0. Protocole pré-enregistré (écrit et commité AVANT toute intervention)

Ce paragraphe est figé au commit qui l'introduit. Les résultats viennent dans les sections suivantes ; tout écart au protocole y sera signalé comme tel.

### 0.1 Ce qui a été regardé avant d'écrire ce protocole
- Le benchmark (`fin_trace`, `tuiles_hist`, ledger) de toutes les parties mortes.
- Un rejeu fidèle de bg74000001 (`reports/diag_recuperation/fidele_1.json`, drapeaux du benchmark) : il reproduit la fin du benchmark (mort, 382 décisions, tick 7 822, `tuiles_hist` identique). Sa trajectoire (tuiles, troupes, or, unités, ordres) a été lue pour fixer les points de prise de main ci-dessous.
- Le code du moteur (lecture seule) : `AttackExecution`, `PlayerExecution.removeClusters`, `TransportShipExecution`, `TransportShipUtils`, `EngineConfig.attackLogic`, `EmbargoAllExecution`, `GameImpl.conquerPlayer`.
- Aucune intervention (relais v5, témoin) n'a été lancée avant ce commit.

### 0.2 Questions
- **Q1** À 1 tuile avec ≈ 594 k / 602 k troupes, une reconquête est-elle **légalement possible** dans le moteur officiel, et par quelle action (attaque terrestre d'un voisin, attaque de terre neutre, transport) ?
- **Q2** Si oui, e08 l'a-t-il tentée, et pourquoi ses attaques n'ont-elles pas d'effet ? Séparer **(M) le modèle n'exploite pas la ressource** de **(E) le moteur ne permet plus de sortie**.
- **Q3** Le professeur v5, prenant la main à partir d'états identiques (avant la chute, puis à 1 tuile), reconquiert-il / survit-il, et à quel coût ?
- **Q4** Les 2 `EMBARGO_ALL_ON` du benchmark (ids 15 Europe, 58 NorthAmerica) : phase, sous-action, masque, cible, état commercial avant / après. On décrit ; on ne propose pas d'interdire un embargo stratégique.
- **Q5** Le même schéma se retrouve-t-il dans 6 autres parties mortes du même benchmark ?

### 0.3 Mécanismes du moteur à vérifier dans les traces (lus dans le code avant les traces)
- **E-a (attaque sans cible adjacente)** `AttackExecution.init` : si aucune tuile adjacente à ma frontière n'appartient à la cible (terre neutre pour `targetID = null`), l'attaque est annulée immédiatement et les troupes reviennent (`toConquer.size() === 0 → retreat()`), sans message.
- **E-b (enclave annexée sans combat)** `PlayerExecution.removeClusters`, passe 0 : si l'amas principal n'a ni côte océanique, ni bord de carte, ni voisin non possédé (terre neutre ou eau), et qu'il est entouré par **un seul** joueur non ami, cet amas est donné à ce joueur, **quel que soit le nombre de troupes**. Ce test ne tourne que si mes tuiles ont changé depuis le dernier calcul (`lastTileChange() >= lastCalc`) ; sous 100 tuiles il est évalué à chaque tick.
- **E-c (défenseur < 100 tuiles)** `AttackExecution.handleDeadDefender` : dès qu'un attaquant prend une tuile d'un défenseur qui a moins de 100 tuiles, `conquerPlayer` est appelé (or transféré) et toutes les tuiles du défenseur contiguës à l'attaquant lui sont données.
- **E-d (transports)** au plus 3 transports par joueur (`boatMaxNumber`) ; un départ exige une tuile côtière à moi atteignable par l'eau (`canBuildTransportShip`, `closestShoreByWater`). Le masque `BOAT` d'OFSI exige `boats < boatsMax` et `troops > 5 000`.
- **E-e (attaque d'un joueur)** légale si non ami (et non immunisé pour un attaquant humain) et si une tuile du joueur touche ma frontière ; pertes par tuile ∝ `clamp(D/A, ·, 2)` × (base + densité du défenseur) ; vitesse ∝ taille de frontière (1 tuile → frontière ≤ 4).

### 0.4 Rejeux et portes de fidélité
- Agent : `spawngreedy:runs/_snap/spawn_it1_e08.pt` (SHA-256 `d2eb2767…e3caf`, vérifié), drapeaux du benchmark (`OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_MASKSTOP=1`, voie rapide par défaut), spécification reconstruite par `eval_big.specs(Europe,NorthAmerica,Asia ; 20,100 ; Medium ; 18 ; 74 000 000)`.
- **Porte P1 (rejeu fidèle)** : même fin, même nombre de décisions, même tick final et `tuiles_hist` identique à celui du benchmark.
- **Rejeu tracé** : le traceur `ofsi/rl2/diag_recup.py` lit l'état complet du moteur par la commande existante `viewer` (lecture seule), incompatible avec l'optimisation de présentation `view` de la voie rapide. Les rejeux tracés tournent donc avec `OFSI_FAST=border,inter,land,grid,build,spawn,boat,ghost` et `OFSI_TICKS=1` (toutes les autres optimisations conservées). **Porte P2** : même critère que P1 contre le benchmark. Une trace qui échoue à P2 n'est pas utilisée.
- **Interventions** : rejeu déterministe depuis le début, agent changé à la décision K (relais `relay:K:K2:A|B` de `diag_deaths.py`), sans restauration de snapshot. **Porte P3** : les états enregistrés avant K (tick, tuiles, troupes, or, unités) sont identiques à ceux du rejeu fidèle.
- Indices : « décision s » = indice `step` d'`eval_big` (0 = apparition) ; l'état d'une décision est celui que voit l'agent avant d'agir. Avec le relais, B joue les décisions K … K2−1.

### 0.5 Trace de bg74000001 (id 1)
Fenêtre tracée : décisions 220 à la mort (382). À chaque décision : état (tuiles, troupes, max, or, transports, attaques entrantes / sortantes) ; types autorisés par `type_mask` ; nombre de pointeurs autorisés par type ; candidats `ATTACK_PLAYER` (joueur, type, troupes, tuiles, `border`, `canAttack`, allié) ; nombre de candidats `BOAT` ; probabilités de la 1re sous-action de types d'e08 ; ordres décodés (type, cible, fraction, troupes demandées, intent) ; positions, destinations, troupes de mes transports ; quand j'ai ≤ 200 tuiles : coordonnées de mes tuiles, propriétaires de leurs 4 voisins, côte océanique, bord de carte, nombre de voisins de terre neutre, prédicat « enclave d'un seul ennemi » (E-b), ensemble des cibles d'attaque **à conquête non vide** (E-a/E-e) ; événements du moteur me concernant (conquêtes, messages).

### 0.6 Points de prise de main (règles, puis valeurs pour id 1)
Définis sur le rejeu fidèle, sans regarder d'intervention :
- `S_chute` = première décision, après le pic territorial, dont l'état a **≤ 100 tuiles** (seuil du moteur pour E-b à chaque tick et pour E-c). id 1 : décision 282 (2 tuiles, 14,7 k troupes).
- `K_A` = `S_chute − 50` (≈ 1 000 ticks avant). id 1 : 232 (16 643 tuiles, 1,44 M troupes, attaque entrante de 632 k).
- `K_B` = `S_chute − 10`. id 1 : 272 (6 772 tuiles, 508 k troupes, pas d'attaque entrante).
- `K_bas` = première décision où le territoire atteint le minimum des 14 dernières décisions du benchmark (`fin_trace`). id 1 : 325 (1 tuile, 352 k troupes).

### 0.7 Bras, graines, suivi
- Bras **v5** : `relay:K:100000:e08|teacher5` (v5 jusqu'à la fin du suivi), graines du professeur 1, 2, 3 (`--teacher-seed` ; elles ne changent que les tirages internes de v5 : choix des tuiles de construction et départage d'apparition). v5 démarre avec un historique interne vide.
- Bras **témoin e08** : e08 continue, RNG torch réinitialisé à K (`relay:K:K:e08|reseed<N>`, N = 1, 2, 3).
- id 1 : 3 points (`K_A`, `K_B`, `K_bas`) × 2 bras × 3 graines = **18 rejeux**.
- Suivi : jusqu'à K + 300 décisions, la fin de la partie ou l'horizon 2 500, au premier atteint.

### 0.8 Mesures et critères (fixés d'avance)
- **Survie** : vivant à la fin du suivi (une partie terminée par la victoire d'un autre avec l'agent vivant compte comme survie, signalée).
- **Reconquête** (points où l'état de départ a < 100 tuiles) : atteindre **≥ 100 tuiles et y rester 25 décisions consécutives** pendant le suivi.
- **Chute évitée** (points `K_A`, `K_B`) : ne jamais passer à ≤ 100 tuiles pendant le suivi.
- **Coût** : troupes engagées (somme des troupes demandées par ATTACK_*, BOAT, DONATE_TROOPS), variation de troupes et d'or, décisions jusqu'à la mort, secondes de calcul. Rapportés bruts.
- Comptes par bras sur 3 graines ; pas de test (n = 3).

### 0.9 Règles d'interprétation (fixées d'avance)
- **(M) le modèle n'exploite pas la ressource** si, à `K_bas`, la trace montre au moins une action légale à conquête non vide **sans annexation immédiate prévisible** (E-b faux après la conquête de la tuile visée) qu'e08 n'utilise pas ou utilise sans effet, **ou** si v5 reconquiert dans ≥ 1 graine sur 3.
- **(E) le moteur ne permet plus de sortie** si, à toutes les décisions tracées au territoire minimal, aucune action légale n'a de conquête non vide, ou si toute conquête possible déclenche E-b, **et** si v5 et les témoins reconquièrent 0 fois sur 3.
- Sinon : **indéterminé**, avec les faits observés. Aucune conclusion sur la force d'e08 ou de v5.

### 0.10 Audit des 2 EMBARGO_ALL_ON (ids 15 et 58)
Rejeu fidèle (P1) de chaque partie pour localiser la décision d'émission, puis rejeu tracé (P2) de ±15 décisions autour : phase (`spawnPhase`), indice de sous-action (0, 1 ou 2), `type_mask` (EMBARGO_ALL_ON autorisé ⇔ `canEmbargoAll`), probabilité de la 1re sous-action, autres ordres de la décision, joueurs visés par le moteur (non bots, non alliés), embargos d'e08 et contre e08, partenaires commerciaux, or commercial et navires de commerce avant / après (−15 … +15 décisions). Le ledger compte « 0 accepté » parce qu'il n'attribue aucun effet à EMBARGO_ALL ; l'effet réel est mesuré ici.

### 0.11 Confirmation sur 6 autres parties mortes (choisies avant les interventions)
Règle : parties **mortes** du benchmark, autres que l'id 1, **sans aucune attaque entrante** dans les 14 dernières décisions enregistrées (`fin_trace`, `inc_n = 0` partout) — la même anomalie (mort sans assaillant visible). La règle sélectionne exactement **6 parties : ids 8, 15, 17 (Europe/20), 21 (Europe/100), 54 (NorthAmerica/20), 58 (NorthAmerica/100)** ; ids 15 et 58 recoupent l'audit d'embargo. Pour chacune : rejeu fidèle (P1), rejeu tracé de `S_chute − 10` à la mort (P2), points `K_A` et `K_bas` (mêmes règles qu'en 0.6, calculés sur le rejeu fidèle), bras v5 et témoin × 3 graines (12 rejeux par partie, 72 au total), mêmes mesures et règles d'interprétation. Si `K_bas ≤ S_chute`, seul `K_A` est un point « avant la chute ».

### 0.12 Ressources
Au plus 2 processus de rejeu à la fois. Fichiers produits : `reports/diag_recuperation/*.json`, scripts `ofsi/rl2/diag_recup*.py`. Rien n'est écrit dans `runs/`, `data/`, `benchmarks/`, `vendor/`.
