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

---

## 1. Portes de fidélité

Source : `reports/diag_recuperation/summary.json`, produit par `ofsi/rl2/diag_recup_summary.py`.
- **P1 : 7/7.** Les rejeux fidèles des ids 1, 8, 15, 17, 21, 54 et 58 reproduisent la fin, le nombre de décisions, le tick final et `tuiles_hist` du benchmark.
- **P2 : 7/7.** Les rejeux tracés reproduisent les mêmes quatre éléments. Pour l'id 1, le journal léger du rejeu tracé est en plus identique au journal du rejeu fidèle sur les 382 décisions.
- **P3 : 90/90.** Dans tous les rejeux d'intervention (18 pour l'id 1, 72 pour la confirmation), les états vus aux décisions s ≤ K (tick, tuiles, troupes, or, unités) sont identiques à ceux du rejeu fidèle.
- **Points de prise de main** (§ 0.6, calculés sur les rejeux fidèles) :
  - id 8 : `K_A` 430, `K_bas` 484 ;
  - id 15 : 280, 330 ;
  - id 17 : 127, 177 ;
  - id 21 : 638, 694 (territoire minimal de 41 tuiles) ;
  - id 54 : 44, 94 ;
  - id 58 : 239, 289.

  Pour les ids 15, 17, 54 et 58, `K_bas` = `S_chute`. Pour l'id 8, `K_bas` est 4 décisions après `S_chute`, et pour l'id 21, 6 décisions après.

## 2. bg74000001 (id 1) : la chute et les 100 dernières décisions (trace, P2 OK)

Source : `reports/diag_recuperation/trace_1.json` (décisions 220 → 381). Le journal léger de ce rejeu tracé est identique à celui du rejeu fidèle sur les 382 décisions (tick, tuiles, troupes, or, unités, ordres).

**FAIT : la chute (décisions 277 → 282).** À la décision 276, e08 a 6 772 tuiles et 590 k troupes, et aucune attaque n'arrive. Une attaque de la nation `ymsspx3h` (695 k troupes engagées vues à la décision 278) prend ensuite 6 772 → 5 456 → 2 566 → 866 → 270 → 2 tuiles en 5 décisions (environ 100 ticks). Pendant ce temps, e08 émet 4 `BUILD_Defense Post` et 1 `ALLY_REQUEST`, et aucune contre-attaque. Il ne reste alors que 2 tuiles côtières, des points de débarquement de transports situés dans la nation alliée `cdgfj0f7`. Les troupes tombent à 14,7 k.

**FAIT : les décisions 282 → 324 (2 à 3 tuiles).**
- **Voisins.** Les seuls voisins sont `cdgfj0f7`, alliée jusqu'à la décision 315, puis le bot allié `53nnwk3x`. Aucune tuile de terre neutre n'est adjacente (0 aux 43 décisions).
- **`ATTACK_PLAYER`.** Il est masqué de 282 à 315 (0/34 décisions), car tous les voisins sont alliés. Il est autorisé de 316 à 324 (9/9), contre `cdgfj0f7`, qui n'est plus alliée et a 1,1 M troupes et 79 k tuiles, alors qu'e08 a 640 k à 765 k troupes.
- **`ATTACK_NEUTRAL`.** Il est autorisé à toutes les décisions : le masque ne teste pas l'adjacence de terre neutre. e08 l'émet 11 fois avec 3,9 k à 12 k troupes, sans aucun effet sur les tuiles (E-a : retraite immédiate, troupes rendues).
- **Transports.**
  - Le transport de 17 k troupes lancé avant la chute débarque sur la tuile (2615, 275), prise au bot allié `53nnwk3x`, ce qui fait passer le territoire de 2 à 3 tuiles à la décision 302.
  - Les `BOAT` vers `glwx4tz4` en (1822, 1018), à la décision 301 avec 246 k troupes et à la décision 302 avec 27 k, ne créent aucun transport.
  - Les `BOAT` des décisions 303, 304 et 307 lancent 3 transports (28,8 k, 28,2 k et 86,5 k troupes) vers (2298, 1626) et (2298, 1656), de petites îles de 370 et 584 tuiles. Ces destinations passent ensuite à `6nb6yaxk`, alliée d'e08, et à `z3te3udc`.
  - À partir de la décision 308, `BOAT` est masqué (3/3 transports). Les 3 transports sont encore en mer à la mort, 74 décisions plus tard : leur position passe de (2022, 464) à (1106, 784), une route qui contourne le continent.
- **Distribution des types (1re sous-action, moyenne).**
  - Décisions 282 à 315 : `ALLY_REQUEST` 0,40, `STOP` 0,28, `ATTACK_NEUTRAL` 0,23, `BOAT` 0,04.
  - Décisions 316 à 324 : `ATTACK_PLAYER` 0,002, alors qu'il est autorisé. e08 n'émet aucun `ATTACK_PLAYER`.
- **Décision 324 (tick 6 681).** Le moteur signale une conquête d'e08 par `cdgfj0f7` (`conquerPlayer`, 294 850 or transféré). Les 2 tuiles contiguës à `cdgfj0f7` lui sont données (E-c), et e08 reste vivant sur la tuile isolée (2615, 275). Ses troupes passent de 765 k à 352 k, soit exactement le nouveau `maxTroops` (INFÉRÉ : plafonnement par la capacité de 1 tuile + 1 ville). Aucune attaque entrante n'était visible aux décisions, l'attaque ayant commencé et fini entre deux décisions.

**FAIT : les décisions 325 → 381 (1 tuile, côte océanique).**
- **Décisions 325 à 350.** Le seul voisin est le bot allié `53nnwk3x` (72 k troupes, 3,9 k tuiles), sur 3 tuiles adjacentes. `ATTACK_PLAYER` est masqué (0/26), alors que `ALLY_BREAK` est autorisé (26/26). Après une rupture, `ATTACK_PLAYER` contre ce bot deviendrait légal : e08 a 352 k troupes, soit 4,9 fois les 72 k du bot. e08 n'émet aucun `ALLY_BREAK`. Probabilités moyennes : `STOP` 0,54, `ALLY_REQUEST` 0,28, `ATTACK_NEUTRAL` 0,18.
- **Décisions 351 à 381.** Le voisin est devenu la nation `1w4lldwr` (non alliée ; 878 k → 1,29 M troupes, 158 k → 175 k tuiles), qui a pris le bot. `ATTACK_PLAYER` est autorisé (31/31) et les 3 tuiles adjacentes sont conquérables sans annexion prévisible (`conquetes_sans_annexion` = 3), car la tuile d'e08 a une côte océanique, ce qui exclut E-b.
  - Probabilité moyenne d'`ATTACK_PLAYER` : 0,013. Le reste se répartit entre `ALLY_REQUEST` 0,63 (20 émissions), `STOP` 0,24 et `ATTACK_NEUTRAL` 0,11 (4 émissions sans effet).
  - Troupes d'e08 : 352 k → 594 k, après l'`UPGRADE` de sa ville (`maxTroops` 602 k).
- **Décision 381.** e08 émet `ALLY_REQUEST` vers `idns092o` et `ATTACK_PLAYER` contre `1w4lldwr` avec la fraction 0,684, soit 406 647 troupes contre 1,29 M (`ATTACK_PLAYER` avait une probabilité de 0,067). Au tick 7 819, 17 ticks plus tard, le moteur signale la conquête d'e08 par `1w4lldwr` (42 650 or), et e08 meurt au tick 7 822. Au moment de la mort, il a 6 navires de commerce, 3 transports (143 k troupes en mer) et environ 203 k troupes au compteur.

**FAIT : code du moteur (lecture seule) lié à la décision 381.** Une nation de difficulté Medium qui a des réserves répond à une attaque entrante par `retaliate()`, qui appelle `sendAttack(attaquant)` (`NationAttackBehavior.ts`, l. 390 et 613–626). Selon E-c, la prise d'une seule tuile d'un défenseur qui a moins de 100 tuiles appelle `conquerPlayer`. **INFÉRÉ** : à 1 tuile, attaquer une nation Medium plus forte provoque une riposte, et une riposte qui prend 1 tuile est fatale. Le traceur n'enregistre pas les ticks 7 802 à 7 822 un par un, donc l'enchaînement exact de ces ticks n'est pas observé.

## 3. Q1 : une sortie est-elle légalement possible à 1 tuile ?

FAIT (code du moteur et masques observés), pour l'id 1 :
1. **Attaque terrestre.** Elle est possible pendant les décisions 351 à 381 contre `1w4lldwr` : action autorisée, conquête non vide, pas d'annexion E-b à cause de la côte océanique. Pendant les décisions 325 à 350, elle demande deux actions légales successives : `ALLY_BREAK` du bot `53nnwk3x`, puis `ATTACK_PLAYER` contre lui (72 k troupes). Selon E-e, une attaque à partir d'une frontière de 1 tuile avance lentement, avec une vitesse proportionnelle à la taille de la frontière. L'issue d'un combat n'est pas prévisible par la seule lecture du code.
2. **Terre neutre.** Elle est impossible : aucune tuile neutre adjacente, à aucune des 100 décisions (E-a).
3. **Nouveau transport.** Il est impossible tant que 3 transports sont en mer : `BOAT` est masqué à 74/74 décisions à partir de 308. `CANCEL_BOAT` est autorisé à toutes les décisions et ferait revenir un transport. Le code `TransportShipExecution` (l. 251–256) dit qu'un transport qui revient sur une tuile d'e08 rend ses troupes, moins le malus de retraite, et libère une place. Le délai de retour n'est pas mesuré. e08 n'émet aucun `CANCEL_BOAT`.
4. **Transports en mer.** À l'arrivée, le moteur conquiert la tuile de destination, même alliée (l. 273–275 : `conquer(dst)`, puis ajout des troupes si la cible est amie), ce qui donnerait des tuiles hors de la tuile isolée. Ces transports n'arrivent pas avant la mort.

Conclusion de lecture (FAIT) : à `K_bas` (décision 325), aucune action directement légale n'a de conquête non vide sans annexion. Une sortie demande une séquence de 2 actions légales (`ALLY_BREAK` puis `ATTACK_PLAYER`) ou un `CANCEL_BOAT`. À partir de 351, une action directement légale à conquête non vide sans annexion existe à 31/31 décisions. Le pronostic d'une telle attaque contre un voisin de 1,3 M troupes n'est pas établi ici (voir § 4).

## 4. Interventions sur l'id 1 (CONTREFACTUEL ; 18 rejeux, P3 18/18)

Source : `reports/diag_recuperation/cf_1_k<K>_<bras>.json` et `summary.json`, avec le rejeu d'origine pour référence. « surv. » = vivant à la fin du suivi (K + 300). « reconq. » = ≥ 100 tuiles pendant 25 décisions consécutives. « chute évitée » = jamais ≤ 100 tuiles.

| point (état à K) | bras | surv. | reconq. | chute évitée | mort à la décision | tuiles fin | tuiles max après K | troupes engagées (M) |
|---|---|---|---|---|---|---|---|---|
| `K_A` = 232 (16 643 tuiles, 1,44 M) | origine e08 | 0/1 | – | 0/1 | 382 | 0 | 16 807 | 2,15 |
| | témoin e08 (reseed 1, 2, 3) | 3/3 | – | 2/3 | –, –, – | 16 994 ; 226 236 ; 2 645 | 59 197 ; 226 236 ; 16 643 | 19,7 ; 35,9 ; 2,3 |
| | v5 (graines 1, 2, 3) | 3/3 | – | 3/3 | –, –, – | 269 ; 2 010 ; 68 647 | 65 368 ; 16 643 ; 68 647 | 9,0 ; 5,0 ; 10,2 |
| `K_B` = 272 (6 772 tuiles, 508 k) | origine e08 | 0/1 | – | 0/1 | 382 | 0 | 6 772 | 1,02 |
| | témoin e08 | 0/3 | – | 0/3 | 365, 352, 541 | 0 ; 0 ; 0 | 6 772 ; 6 772 ; 19 956 | 1,1 ; 0,5 ; 4,4 |
| | v5 | 2/3 | – | 0/3 | 565, –, – | 0 ; 54 553 ; 19 441 | 23 923 ; 55 767 ; 36 277 | 9,1 ; 15,9 ; 9,6 |
| `K_bas` = 325 (1 tuile, 352 k) | origine e08 | 0/1 | 0/1 | – | 382 | 0 | 1 | 0,49 |
| | témoin e08 | 0/3 | **1/3** | – | 355, 410, 420 | 0 ; 0 ; 0 | 154 ; 20 ; 852 | 0,34 ; 0,20 ; 1,07 |
| | v5 | 0/3 | 0/3 | – | 451, 451, 451 | 0 ; 0 ; 0 | 1 ; 1 ; 1 | 0,38 ; 0,38 ; 0,38 |

Variations de troupes et d'or pour les rejeux vivants à la fin du suivi :
- `K_A`, témoin : Δtroupes −490 k, +2,96 M, +358 k ; Δor −430 k, +349 k, −351 k.
- `K_A`, v5 : Δtroupes −815 k, −631 k, −481 k ; Δor −434 k, +127 k, +486 k.
- `K_B`, v5 (2 rejeux vivants) : Δtroupes +409 k, −117 k ; Δor +840 k, +780 k.

Les secondes de calcul par rejeu (61 à 135 s) sont dans `summary.json`.

FAITS tirés des journaux de rejeu :
- **`K_bas`, témoins e08 (RNG réinitialisé à 325).** e08 émet de lui-même le même coup que dans la partie d'origine, `ATTACK_PLAYER` contre `1w4lldwr` avec environ 68 % de ses troupes, mais à d'autres décisions.
  - Graine 1, décision 351 : 297 k troupes contre 1,21 M. Le territoire passe de 1 à 45, 119 puis 154 tuiles. Une attaque entrante de 246 k suit, et e08 meurt à la décision 355.
  - Graine 3, décision 382 : 408 k troupes contre 1,14 M. Le territoire passe de 1 à 69, 205 puis 340 tuiles. Après une attaque entrante de 54 k, il redescend à 244 tuiles et s'y maintient 30 décisions. Une 2e attaque, à la décision 416 (436 k troupes), porte le territoire à 852 tuiles. Une attaque entrante de 282 k suit, et e08 meurt à la décision 420.
  - Dans le rejeu d'origine, la même attaque, à la décision 381, est suivie de la mort d'e08 17 ticks plus tard (§ 2).
- **`K_bas`, v5 (3 graines, trajectoires identiques).** Les graines de v5 ne changent que ses tirages internes. v5 n'émet aucun `ATTACK_PLAYER` (sa règle exige troupes > 1,5 × le voisin le plus faible). Il émet 36 `ATTACK_NEUTRAL` de 8,5 k, sans effet car aucune terre neutre n'est adjacente, et 9 `BOAT` de 8,5 k. Il ne dépasse jamais 1 tuile. Il accumule 810 k troupes (`maxTroops` 852 k après des `UPGRADE`), puis meurt à la décision 451 sous une attaque entrante de 2,06 M.
- **`K_A`.** Les 6 rejeux d'intervention (3 témoins, 3 v5) survivent jusqu'à la fin du suivi, alors que le rejeu d'origine meurt à la décision 382. Comme les témoins e08 survivent aussi (3/3), la survie à `K_A` n'est pas attribuable au changement d'agent : un autre tirage du même e08 suffit ici.
- **`K_B`.** Les 3 témoins meurent. 2 rejeux v5 sur 3 survivent, mais tous passent par ≤ 100 tuiles (aucune chute évitée).

## 5. Application des règles d'interprétation (§ 0.9) à l'id 1

- **(M), 1re clause.** Elle demande, « à `K_bas` », une action légale à conquête non vide sans annexion prévisible. À la décision 325 elle-même, il n'y en a pas : le seul voisin est allié, et la sortie demande `ALLY_BREAK` puis `ATTACK_PLAYER`. Une telle action existe en revanche aux décisions 351 à 381 (31/31), et e08 ne l'utilise qu'une fois, à la décision 381. Lue strictement (la décision 325), la clause n'est pas remplie. Lue sur la phase à 1 tuile, elle l'est.
- **(M), 2e clause.** v5 reconquiert dans 0 graine sur 3 : non remplie.
- **(E).** Elle exige qu'aucune action légale n'ait de conquête non vide à toutes les décisions au territoire minimal (faux : 31 décisions sur 57 en ont une) et que les témoins reconquièrent 0 fois sur 3 (faux : 1/3). **(E) est donc rejeté.**
- **Verdict selon les règles pré-enregistrées : indéterminé** si l'on retient la lecture stricte de (M) ; (M) sinon. L'écart de lecture est signalé ici et n'a pas été tranché après coup en faveur de l'une ou l'autre.
- **FAIT (contrefactuel), hors des critères.** À 1 tuile avec ≥ 300 k troupes, le moteur permet de sortir. Le même e08, avec un autre tirage, a conquis jusqu'à 154 et 852 tuiles par une attaque terrestre contre `1w4lldwr`. Dans les 3 cas observés (origine, témoins 1 et 3), cette sortie est suivie d'une attaque du voisin et de la mort, en 0 à 38 décisions. Aucune des 6 continuations à `K_bas` ne survit jusqu'à K + 300.

## 6. Confirmation sur les 6 autres parties mortes (ids 8, 15, 17, 21, 54, 58)

### 6.1 Traces (P2 6/6) : décisions à ≤ 100 tuiles

Source : `reports/diag_recuperation/chutes.json`, produit par `ofsi/rl2/diag_recup_chutes.py`. Chaque compte est un nombre de décisions tracées à ≤ 100 tuiles.

| id | carte / bots | décisions à ≤ 100 t. | `ATTACK_PLAYER` autorisé | conquête sans annexion possible | voisins seulement alliés | terre neutre adjacente | `BOAT` autorisé | attaque entrante visible | p̄(`ATTACK_PLAYER`) si autorisé | `ATTACK_PLAYER` émis | `ATTACK_NEUTRAL` émis | `ALLY_BREAK` émis |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Europe/20 | 100 | 40 | 40 | 60 | 0 | 26 | 0 | 0,011 | 1 | 22 | 0 |
| 8 | Europe/20 | 68 | 31 | 31 | 37 | 2 | 15 | 0 | 0,004 | 0 | 19 | 0 |
| 15 | Europe/20 | 34 | 0 | 0 | 34 | 0 | 22 | 0 | – | 0 | 7 | 0 |
| 17 | Europe/20 | 62 | 2 | 2 | 60 | 0 | 0 | 0 | 0,003 | 0 | 19 | 0 |
| 21 | Europe/100 | 16 | 7 | 16 | 0 | 11 | 16 | 0 | 0,004 | 0 | 5 | 0 |
| 54 | NorthAmerica/20 | 44 | 40 | 40 | 4 | 0 | 0 | 0 | 0,026 | 1 | 10 | 0 |
| 58 | NorthAmerica/100 | 119 | 41 | 41 | 78 | 0 | 66 | 0 | 0,005 | 0 | 37 | 0 |

FAITS :
- **Attaques entrantes.** Aucune n'est visible à aucune des 443 décisions tracées à ≤ 100 tuiles, ce qui est conforme à la règle de sélection. Chaque mort est pourtant une conquête par une nation voisine, signalée par le moteur entre deux décisions.
  - id 8 : `ks06fix3` (5,7 M troupes).
  - id 15 : `gxj3ezl9`, alliée à la décision 363 et conquérante au tick 7 447, 5 ticks plus tard.
  - id 17 : `ltmwi5kz`.
  - id 21 : `lzozifkf`.
  - id 54 : `goje5nc1`.
  - id 58 : `5o8mnn0i`, alliée pendant 78 décisions puis non alliée pendant 41.

  **INFÉRÉ** : à 1 ou 2 tuiles, une attaque est lancée et achevée en moins de 20 ticks, donc entre deux observations. Pour l'id 15, l'alliance a dû prendre fin entre le tick 7 442 et le tick 7 447 (non observé tick par tick).
- **Ordres jamais émis.** `ALLY_BREAK` est autorisé à toutes ces décisions et n'est émis dans aucune partie. `ALLY_EXTEND` n'est émis dans aucune partie.
- **`ATTACK_NEUTRAL`.** C'est l'ordre offensif le plus émis (119 fois sur les 7 parties). Il n'a d'effet que si de la terre neutre est adjacente, ce qui n'arrive qu'à 13 décisions sur 443 (ids 8 et 21).
- **`ATTACK_PLAYER`.** Quand il est autorisé, la probabilité moyenne qu'e08 lui donne en 1re sous-action va de 0,003 à 0,026. Il est émis 2 fois en tout (ids 1 et 54).
- **id 21.** Ce n'est pas une mort à 1 tuile : e08 meurt à 86 tuiles, avec de la terre neutre adjacente à 11 décisions sur 16.

### 6.2 Interventions (72 rejeux, P3 72/72)

Comptes sur 3 graines par bras. Pour `K_A`, on donne la chute évitée et la survie. Pour `K_bas`, on donne la reconquête et la survie. Les morts sont des numéros de décision ; « – » signifie vivant à K + 300. Le rejeu d'origine est mort dans les 7 parties (règle de sélection).

| id | `K_A` (tuiles, troupes) | témoin e08 : chute évitée / survie (morts) | v5 : chute évitée / survie (morts) | `K_bas` (tuiles, troupes) | témoin e08 : reconquête / survie (morts) | v5 : reconquête / survie (morts) |
|---|---|---|---|---|---|---|
| 1 | 232 (16 643 ; 1,44 M) | 2/3 ; 3/3 (–, –, –) | 3/3 ; 3/3 (–, –, –) | 325 (1 ; 352 k) | 1/3 ; 0/3 (355, 410, 420) | 0/3 ; 0/3 (451 ×3) |
| 8 | 430 (48 430 ; 2,55 M) | 0/3 ; 0/3 (524, 515, 522) | 1/3 ; 0/3 (519, 514, 501) | 484 (1 ; 27 k) | 0/3 ; 0/3 (563, 557, 576) | 0/3 ; 0/3 (585 ×3) |
| 15 | 280 (52 328 ; 947 k) | 1/3 ; 1/3 (392, 392, –) | 3/3 ; 1/3 (566, 429, –) | 330 (1 ; 3,9 k) | 0/3 ; 0/3 (367, 402, 361) | 0/3 ; 0/3 (499 ×3) |
| 17 | 127 (10 752 ; 723 k) | 3/3 ; 1/3 (208, 334, –) | 3/3 ; 3/3 (–, –, –) | 177 (2 ; 81 k) | 0/3 ; 0/3 (242, 264, 247) | 0/3 ; 0/3 (253 ×3) |
| 21 | 638 (76 969 ; 5,05 M) | 2/3 ; 1/3* (775, 704, –*) | 3/3 ; 1/3 (–, 765, 766) | 694 (41 ; 62 k) | 0/3 ; 0/3 (704, 701, 704) | 0/3 ; 0/3 (701 ×3) |
| 54 | 44 (3 047 ; 193 k) | 3/3 ; 2/3 (92, –, –) | 3/3 ; 3/3 (–, –, –) | 94 (3 ; 24 k) | 0/3 ; 0/3 (106, 106, 154) | 0/3 ; 0/3 (234 ×3) |
| 58 | 239 (16 953 ; 871 k) | 2/3 ; 0/3 (411, 309, 491) | 3/3 ; 3/3 (–, –, –) | 289 (1 ; 19 k) | **2/3** ; 1/3 (–, 385, 516) | **3/3** ; 1/3 (545, 504, –) |
| **total** | | **13/21 ; 8/21** | **19/21 ; 14/21** | | **3/21 ; 1/21** | **3/21 ; 1/21** |

\* id 21, témoin 3 : la partie se termine par la victoire d'un autre joueur, e08 étant vivant avec 34 691 tuiles. Ce cas est compté comme survie, conformément au § 0.8.

Coûts : les troupes engagées, les variations et les secondes de chaque rejeu sont dans `summary.json`, qui contient aussi la référence « origine ».
- Troupes engagées à `K_A` : témoins de 1,2 M à 35,9 M, v5 de 5,0 M à 30,6 M.
- Secondes de calcul : 18 à 272 s par rejeu.

FAITS (journaux de rejeu, `K_bas`) :
- **La capacité de troupes.** À 1 tuile sans ville, `maxTroops` vaut environ 102 k. Chaque `BUILD_City` réussi ajoute 250 k, par exemple 102 000 → 352 000 (id 58), et les `UPGRADE` l'augmentent encore.
- **Ce qui sépare les rejeux qui reprennent du terrain.** On compte les 42 rejeux d'intervention à `K_bas`, d'après le journal de chaque rejeu.
  - **9 rejeux dépassent 100 tuiles** :
    - id 1 : témoins 1 et 3 ;
    - id 8 : témoin 3, qui monte jusqu'à 3 007 tuiles sans tenir 25 décisions ;
    - id 58 : les 6 rejeux.

    Dans les 9 cas, c'est 1 à 2 décisions après le premier `ATTACK_PLAYER`, émis alors que la capacité était de 602 k à 1,1 M (troupes de 435 k à 1,02 M).
  - **4 rejeux attaquent un joueur avec une capacité de 102 k à 104 k** (id 1 témoin 2, id 54 témoins 1 à 3). Ils atteignent au plus 79 tuiles.
  - **Les 29 autres rejeux n'émettent aucun `ATTACK_PLAYER`.** Aucun ne dépasse 98 tuiles. Parmi eux, 16 avaient une capacité de 353 k à 852 k (v5 aux ids 1, 8, 15, 17 et 54, ainsi que le témoin 1 de l'id 8).
- **id 58.**
  - **Origine.** e08 garde environ 1,1 M d'or. Il construit un port, pas de ville, et reste plafonné à 102 k troupes pendant 119 décisions à 1 tuile, jusqu'à sa mort.
  - **Interventions.** Dans les 6 rejeux, un `BUILD_City` est émis à la décision 296. Le premier `ATTACK_PLAYER` vient aux décisions 366 à 368, avec 529 k à 882 k troupes, contre un voisin de 436 k à 629 k troupes (`5o8mnn0i` ou `8ze4tsb7`). Le territoire passe alors de 1 tuile à 523 tuiles au plus pour le témoin 2, et à plus de 15 000 tuiles pour les 5 autres rejeux (v5 3/3, témoins 1 et 3).
- **v5 aux ids 1 et 8.** Il construit et améliore jusqu'à une capacité de 852 k (810 k et 846 k troupes), n'émet aucun `ATTACK_PLAYER` (règle « troupes > 1,5 × le voisin le plus faible ») et meurt à 1 tuile sous une attaque entrante (id 1 : 2,06 M).
- **v5 aux ids 15, 17 et 54.** Il construit une ville (capacité 353 k à 373 k), n'émet aucun `ATTACK_PLAYER`, et atteint au plus 59, 2 et 7 tuiles.

### 6.3 Règles d'interprétation (§ 0.9) appliquées partie par partie

Deux entrées sont calculées sur la trace (`chutes.json`, puis le calcul de ce paragraphe) :
- « légale à K » : une action directement autorisée à la décision `K_bas` a une conquête non vide sans annexion prévisible ;
- « décisions au min » : décisions au territoire minimal du benchmark, dont celles où une telle action existe.

| id | légale à `K_bas` | décisions au min (dont légale) | v5 reconquiert | témoins reconquièrent | verdict selon les règles |
|---|---|---|---|---|---|
| 1 | non | 57 (31) | 0/3 | 1/3 | indéterminé (lecture stricte ; voir § 5) |
| 8 | non | 64 (27) | 0/3 | 0/3 | indéterminé |
| 15 | non | 19 (0) | 0/3 | 0/3 | **(E)** |
| 17 | non | 62 (2) | 0/3 | 0/3 | indéterminé |
| 21 | oui (23 conquêtes possibles, dont de la terre neutre) | 3 (3) | 0/3 | 0/3 | **(M)** |
| 54 | non | 41 (37) | 0/3 | 0/3 | indéterminé |
| 58 | non | 119 (41) | **3/3** | 2/3 | **(M)** |

Limites de ces verdicts :
- Les règles ne comptent pas les séquences de 2 actions. Il s'agit de `ALLY_BREAK` puis `ATTACK_PLAYER` (`ALLY_BREAK` était autorisé à 443 décisions sur 443), et de la séquence construire / améliorer, puis attaquer, qui est précisément ce qui sépare les rejeux de l'id 58.
- Les règles ne comptent pas non plus les transports, ni `CANCEL_BOAT`.
- Pour l'id 15, (E) signifie qu'aucune action directe n'avait de conquête, ce qui ne veut pas dire qu'aucune séquence légale n'en avait. Tous les voisins étaient alliés, et `BOAT` était autorisé à 22 décisions sur 34.

## 8. Synthèse (faits / inférences / hypothèses ; aucune conclusion de force)

- **FAIT : id 1, comment e08 en arrive à 1 tuile.**
  - Le territoire de 6 772 tuiles est pris en 5 décisions par `ymsspx3h`, sans contre-attaque.
  - Il reste 2 tuiles de débarquement dans une nation alliée, puis 1 tuile isolée.
  - `cdgfj0f7`, devenue non alliée, l'exécute une première fois (`conquerPlayer`, à la décision 324), mais e08 survit sur la tuile isolée.
  - Les troupes (352 k, puis 594 k) sont plafonnées par la capacité de 1 tuile et 1 ville.
- **FAIT : pourquoi les attaques d'e08 sont sans effet.**
  - Les 22 `ATTACK_NEUTRAL` sont annulés par le moteur, faute de terre neutre adjacente (E-a). Le masque autorise ce type sans tester l'adjacence.
  - `BOAT` est masqué pendant 74 décisions par 3 transports partis sur une route de plus de 1 500 ticks.
  - `ATTACK_PLAYER` est masqué tant que le seul voisin est allié, et `ALLY_BREAK` n'est jamais émis.
  - Quand `ATTACK_PLAYER` devient légal (31 décisions), e08 lui donne une probabilité moyenne de 0,013 et ne l'émet qu'une fois, à la décision 381, juste avant sa mort.
- **CONTREFACTUEL : le moteur permet une sortie à 1 tuile (id 1).** Le même e08, avec un autre tirage, reconquiert jusqu'à 852 tuiles par la même attaque. **(E) est rejeté pour l'id 1**, et le verdict pré-enregistré est « indéterminé » en lecture stricte de (M).
- **CONTREFACTUEL : confirmation.**
  - À `K_bas`, la reconquête est rare : témoins 3/21, v5 3/21, toutes aux ids 1 et 58. La survie l'est aussi : 1/21 dans chaque bras.
  - À `K_A`, environ 50 décisions avant la chute, le seul changement de tirage d'e08 évite la chute dans 13 rejeux sur 21, et v5 dans 19 sur 21. La survie est de 8/21 pour les témoins et de 14/21 pour v5, alors que l'origine meurt dans 7 parties sur 7.
- **FAIT : capacité de troupes et attaque d'un joueur à `K_bas` (42 rejeux).** La capacité est d'environ 102 k à 1 tuile sans ville.
  - Les 9 rejeux qui dépassent 100 tuiles ont tous émis `ATTACK_PLAYER` avec une capacité de 602 k à 1,1 M (villes, améliorations).
  - Les 4 rejeux qui ont attaqué avec une capacité d'environ 102 k atteignent au plus 79 tuiles.
  - Les 29 qui n'attaquent pas ne dépassent pas 98 tuiles, même quand leur capacité atteint 353 k à 852 k (16 rejeux).
- **HYPOTHÈSE (non testée ici)** : une partie de la mortalité après la chute tient à l'ordre « construire une ville / améliorer, puis attaquer un voisin non allié », qu'e08 réalise rarement, avec un `ATTACK_PLAYER` à faible probabilité et sans `ALLY_BREAK`. Rien n'indique que forcer cette séquence suffise : v5, qui construit, meurt aux ids 1 et 8 sans attaquer.
- **FAIT : EMBARGO_ALL_ON.** Les 2 émissions viennent d'un même tirage extrême à la décision 345. Le bruit de décodage d'`eval_big` est identique d'une partie à l'autre à décision égale (graine 0 à chaque partie, 9 tirages de taille fixe par décision ; prédiction exacte 438/439). **Conséquence pour l'évaluation (INFÉRÉ)** : les parties d'un même benchmark partagent leur bruit de décodage. Un tirage rare frappe toutes les parties vivantes au même indice de décision, et les comptes du benchmark ne sont pas indépendants vis-à-vis de ce bruit.
- **Écarts au protocole.**
  - (a) La lecture « à `K_bas` » de la règle (M) est ambiguë : les deux lectures sont données pour l'id 1.
  - (b) Le test d'alignement du flux aléatoire (`diag_recup_rng.py`) est post hoc.
  - (c) La sonde scriptée `sortie:` (`ExitProbe` dans `diag_recup.py`), préparée comme test post hoc d'une sortie légale, n'a **pas** été exécutée : les témoins e08 de l'id 1 ont montré directement qu'une sortie existe.
  - (d) La règle de reconquête compte aussi l'état final (`post`), en plus des décisions suivies.

## 7. Audit des 2 EMBARGO_ALL_ON (ids 15 et 58)

Source : `reports/diag_recuperation/embargo_audit.json`, construit par `ofsi/rl2/diag_recup_embargo.py` à partir des traces `trace_15.json` et `trace_58.json` (P2 OK). Les fenêtres tracées couvrent ±15 décisions autour de chaque émission.

**Contexte commun.** Les deux émissions ont lieu **à la même décision, s = 345 (tick 7 082)**, hors phase d'apparition, en **sous-action 0**, comme seul ordre de la décision. Le moteur n'a pas de cible à pointer pour cette action : `EmbargoAllExecution` vise tous les joueurs non bots et non alliés. Dans les deux cas, `EMBARGO_ALL_ON` est autorisé par le masque (`canEmbargoAll` = vrai) et e08 est à 1 ou 2 tuiles, après la chute.

**FAIT : id 15 (Europe/20).** Probabilité du type en sous-action 0 : **0,0008**. Les types les plus probables étaient `STOP` 0,547, `ATTACK_NEUTRAL` 0,244, `ALLY_REQUEST` 0,102 et `BOAT` 0,100. État commercial de −15 à +15 décisions (330 → 360) :

| | décision 344 (avant) | 346 (après) | 360 |
|---|---|---|---|
| embargos d'e08 / contre e08 | 4 / 0 | 13 / 0 | 13 / 0 |
| partenaires commerciaux | 29 | 20 | 20 |
| navires de commerce | 14 | 7 | 3 |
| or commercial cumulé (moteur `tradeGold`) | 0 | 0 | 0 |

- `tradeGold` vaut 0 sur toute la fenêtre : e08 n'a pas de port et ne gagne rien du commerce.
- Les navires de commerce passent de 17 à 11 avant l'embargo, puis à 3 au moment de la conquête de la décision 350 (tick 7 187).
- L'or gagné progresse de +2 000 par décision avant comme après.

**FAIT : id 58 (NorthAmerica/100).** La probabilité du type en sous-action 0 est **≤ 0,001** : il est absent des 8 types les plus probables, dont le dernier pèse 0,001. Les types les plus probables étaient `ATTACK_NEUTRAL` 0,551, `ALLY_REQUEST` 0,222 et `STOP` 0,213. e08 a 1 tuile, 1 port, 16 navires de commerce et 1,09 M d'or.

| | décision 344 (avant) | 346 (après) | 360 |
|---|---|---|---|
| embargos d'e08 / contre e08 | 3 / 0 | 15 / 0 | 15 / 0 |
| partenaires commerciaux | 25 | 13 | 12 |
| navires de commerce | 16 | 7 | 8 |
| or commercial cumulé (moteur) | 9 416 758 | 9 645 255 | 9 752 152 |

- L'or commercial gagne **+852 597** sur les 15 décisions précédentes (330 → 345) et **+106 897** sur les 15 suivantes (345 → 360).
- e08 meurt à la décision 408, toujours à 1 tuile.

**FAIT (post hoc, non pré-enregistré) : origine des deux tirages.** Le test est `ofsi/rl2/diag_recup_rng.py`, et ses résultats sont dans `rng_alignement.json`.
- **Ce que dit le code.** `eval_big` crée l'agent par `make_agent(agent)`, avec la graine 0 et le RNG global, ce qui revient à faire `torch.manual_seed(0)` au début de chaque partie. `model.act` échantillonne toujours 3 sous-actions × (type [32], pointeur [352], paramètre [24]), même après un `STOP`. `Categorical.sample` revient à prendre argmax(p / E) avec E ~ Exp(1) par catégorie, ce qui a été vérifié 200/200 sur torch 2.15 CPU. Le vecteur de bruit E d'une décision s dépend donc seulement de s, et pas de la partie.
- **Vérification.** On régénère E avec la graine 0 et on prédit le type de la 1re sous-action par argmax(p_top8 / E). Les prédictions concordent avec le type émis à **162/162 (id 1), 78/78 (id 8), 44/44 (id 15), 26/26 (id 21) et 128/129 (id 58)** décisions tracées. L'unique désaccord est id 58 à s = 345, où la probabilité d'`EMBARGO_ALL_ON` manque du top 8.
- **Témoins.** Avec les graines 1 et 2, ou un décalage de ±1 ou ±2 décisions, l'accord tombe entre 19/44 et 81/162.
- **La décision 345.** À s = 345, E[`EMBARGO_ALL_ON`] = 0,00165, la plus petite des 32 composantes, et la plus petite valeur de cet indice sur les 400 premières décisions à une exception près (s = 31 : 0,00126). Toute partie où e08 est vivant à la décision 345 avec une probabilité d'`EMBARGO_ALL_ON` de l'ordre de 10⁻³ l'émet donc. Pour l'id 1 à s = 345, p(`EMBARGO_ALL_ON`) = 0,0005 donne un rapport p/E de 0,302, contre 0,309 pour `STOP` : l'embargo n'a pas été émis, de justesse.
- **INFÉRÉ.** Les 2 `EMBARGO_ALL_ON` du benchmark ne sont pas deux choix indépendants : c'est **un même tirage extrême, partagé par toutes les parties à la décision 345**. Plus généralement, dans ce benchmark le bruit de décodage est **identique d'une partie à l'autre à décision égale** : les 108 parties ne sont pas 108 tirages indépendants du décodage.
- Conformément à la consigne, aucune interdiction d'embargo n'est proposée. Le fait rapporté concerne le flux aléatoire de l'évaluation, pas la règle d'embargo.
