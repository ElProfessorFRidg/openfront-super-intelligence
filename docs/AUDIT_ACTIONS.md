# Audit des 32 types d'action (2026-11-30) — niveau 1 : couverture TECHNIQUE
Source : `ofsi/rl2/audit_actions.py` → `benchmarks/audit_actions.json` (Europe, 20 bots, 700 décisions, scénario de **TEST** : overrides moteur `infiniteGold` + `instantBuild`, interdits pour l'entraînement et l'évaluation ; professeur v2 de base + injection d'actions non encore testées, pointeur tiré dans le masque).
Trois niveaux à ne pas confondre : **(1) couverture technique** = l'action s'exécute et le moteur l'accepte (ce document) ; **(2) maîtrise tactique** = bon usage dans la bonne situation (à faire : scénarios ciblés) ; **(3) maîtrise stratégique** = amélioration démontrée de la performance globale (comparaisons appariées, cf. JOURNAL).

## Résultats mesurés
- **Disponibilité** : les 30 types jouables ont un masque vrai à un moment de la partie de test ; aucun n'est inaccessible à l'agent (SPAWN et STOP exclus).
- **Exécution** (décodage en intent moteur) : toutes les tentatives injectées s'exécutent sans exception de décodage.
- **Acceptation par le moteur** (le moteur rejette silencieusement les intents invalides : l'acceptation est INFÉRÉE de l'état, jamais lue) :
  accepté avec effet d'état net : ATTACK_PLAYER (82/82), BUILD_City (256/268), Port (24/24), Defense Post (36/47), Factory (40/42), SAM Launcher (3/3), Missile Silo (9/10), UPGRADE (298/300), BUILD_Warship, MOVE_WARSHIPS, CANCEL_ATTACK (3/3), ALLY_BREAK, DONATE_GOLD/TROOPS, EMBARGO_ON/OFF (3/3 chacun).
  **non observable individuellement** (valeur « 0 » = pas de mesure, pas un échec) : ALLY_REQUEST/REJECT/EXTEND, TARGET_PLAYER, EMBARGO_ALL_ON/OFF, EMOJI.
  **rejetés ou sans effet détecté** : CANCEL_BOAT (0/3), DELETE_UNIT (0/3), NUKE_MIRV (0/3), NUKE_Hydrogen Bomb (1/3), ATTACK_NEUTRAL (23/56 : critère « attaque sortante ou baisse de troupes » discutable pour de petites attaques).
- **Bombe atomique** : le critère initial (baisse de l'or) était **invalide sous `infiniteGold`** (131 « rejets » apparents). Sonde dédiée : la bombe **est acceptée** (une unité « Atom Bomb » apparaît ~1 décision) ; le critère du registre a été corrigé (unité en vol OU baisse d'or). **Efficacité non mesurée** : les tuiles de la cible n'ont pas baissé (14 513 → 15 031 sur 4 tirs) ; il faut mesurer les troupes/structures de la cible (non fait).
- **Défauts de v2 mis en évidence** : la règle nucléaire de v2 vise la même tuile en boucle (cible = max `ownerTiles`) ; corrigé dans v4 (mémoire de 20 décisions). `cands["nuke"]` n'est construit que pour l'Atom Bomb ; les bombes H et MIRV réutilisent ces tuiles (à vérifier si le moteur les accepte : H 1/3, MIRV 0/3 dans cette mesure).

## Limites de cet audit
Une seule partie, une carte, 3 injections par type, scénario à or infini (les contraintes économiques réelles ne sont pas testées) ; l'acceptation des actions diplomatiques n'est pas observable ; l'efficacité n'est mesurée que pour les attaques et les structures. À étendre : scénarios ciblés par mécanique (niveau 2), puis comparaisons appariées par module (niveau 3 : voir `benchmarks/t4prof_*.json`).
