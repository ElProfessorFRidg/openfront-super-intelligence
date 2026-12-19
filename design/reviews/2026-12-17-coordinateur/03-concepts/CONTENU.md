# Contenu commun aux concepts (données synthétiques, mêmes pour A, B et C)

Instant : jeudi 17 déc. 2026, 18:10. Utilisateur : Aubin, rôle administrateur, sur iPhone (390 × 844) puis sur PC (1280 × 800).

## Machines (4)
| nom | état | matériel | activité | agent |
|---|---|---|---|---|
| MSI | en ligne, occupée | Intel Core i7-13700H, 16 cœurs, 32 Go, RTX 4070 12 Go | Entraînement PPO it5, 212/300 mises à jour (71 %), démarré il y a 1 h 30, fin estimée 18:47. Processeur 71 %, mémoire 22,6/32 Go, GPU 88 %, VRAM 7,9/12 Go | 3.3 |
| cloud-ovh-1 | en ligne, libre | AMD EPYC 7543, 8 cœurs, 16 Go, sans GPU | aucune tâche compatible (les 3 tâches en file demandent le moteur réparé). Processeur 12 % | 3.3 |
| Portable Aubin | en ligne, en pause | AMD Ryzen 7 5800U, 8 cœurs, 16 Go | en pause par Aubin depuis 14:02 | 3.2 (3.3 disponible) |
| PC salon | hors ligne depuis 26 h | Intel Core i5-10400F, 6 cœurs, 16 Go, RTX 3060 12 Go | moteur absent, installation interrompue à « Collecting torch » | 1.8 (obsolète) |

## À traiter (2 alertes)
1. **Éval it5 carte Monde a échoué** il y a 30 min sur cloud-ovh-1, 3 tentatives sur 3. Raison : « Moteur introuvable : node a quitté avec le code 1 (tsconfig) ». Actions possibles : relancer, relancer sur une autre machine, voir le journal, ignorer.
2. **PC salon hors ligne depuis 26 h.** Actions possibles : voir la machine, reporter 24 h.

## Tâches (9)
| nom | type | état | machine | détail |
|---|---|---|---|---|
| Entraînement PPO it5 | entraînement | en cours | MSI | 212/300, taux de victoire 0,59 (meilleur 0,62), perte 0,33 |
| Éval it5 lot 1, lot 2, lot 3 | évaluation | en file (3) | aucune | 64 parties chacune, cartes de validation |
| Éval it5 carte Monde | évaluation | échouée | cloud-ovh-1 | voir alerte 1 |
| Éval professeur | évaluation | réussie il y a 2 h | MSI | 45/64 victoires (70 %) : Easy 14/16, Medium 12/16, Hard 8/16, Impossible 3/16 |
| Éval élève it4 | évaluation | réussie il y a 2 h | MSI | 22/64 (34 %) |
| Éval aléatoire | évaluation | réussie il y a 2 h | cloud-ovh-1 | 12/64 (19 %) |
| Professeur contre aléatoire | comparaison appariée | réussie | MSI | 60 paires, A gagne 52, B gagne 17, A seul 38, B seul 3, p < 0,001 : A meilleur |
| Replay A/B it4 contre it3 | comparaison appariée | réussie | MSI | 4 paires, replay image par image disponible |

## Résultat en cours d'expérience
D1 « it4 contre it3 », NorthAmerica : it4 263/1080 (24,4 %), it3 154/1080 (14,3 %), verdict « it4 meilleur ». Historique : D1 succès, E6 non confirmé, E5 succès, E4 succès, E2 non confirmé.

## Versions du code
`d4865a22` approuvée (toutes les machines) ; `ea67dc90` en essai (1 machine), à approuver ou révoquer.
Détail de `ea67dc90` (synthétique, ajouté pour la confirmation d'approbation) : déposée le 17 déc. à 15:38 ; signature vérifiée ; en essai sur MSI depuis 16:05 ; résultat de l'essai : 1 tâche réussie (« Professeur contre aléatoire »), 0 échec ; remplacerait `d4865a22`.

## Stockage
275 Ko sur 5 Go. 8 artefacts (4 traces, 3 évals, 1 checkpoint `ckpt_latest.pt`, 1 jeu de données `demos.npz`).

## Activité récente (journal)
18:08 tâche réussie « Professeur contre aléatoire » (MSI) · 17:40 tâche échouée « Éval it5 carte Monde » (cloud-ovh-1) · 16:40 entraînement PPO it5 démarré (MSI) · 16:10 PC salon hors ligne · 14:02 Portable Aubin mis en pause.

## Les 19 pages actuelles à faire tenir dans la nouvelle structure
Accueil, Entraînements, Tâches, Expériences, Comparateur, Parties (replay), Modèles, Données, Machines, Journaux, Versions, Pilotage (automatique), Campagnes, Calcul (débits, ETA), Suivi (lots de livraison du projet), Studio (registre, lignage, pipelines), Stratégie (variantes du professeur), Diagnostics, Administration (jetons, machines révoquées, stockage, publication).
Rien ne doit devenir inatteignable ; tout n'a pas à être au premier niveau.
