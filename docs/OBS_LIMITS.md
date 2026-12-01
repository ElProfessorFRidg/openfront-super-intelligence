# Limites de l'observation et des actions (extraites du code, profil OFSI_OBS=v3, OFSI_FRACS=fine)

| Element | Capacite | Remarque |
|---|---|---|
| Joueurs observes | 64 (+ agregat des autres : True) | tri par pertinence stricte ; les autres joueurs ne sont visibles que via l'agregat |
| Unites propres | 48 | |
| Attaques (tenseur) | 16 | |
| Grille spatiale | 32x32, 4 canaux | rafraichie tous les 5 pas (`env2._grid`) |
| Types d'action | 32 | M_SUB = 3 ordres par decision, un seul ordre par type |
| Fractions de troupes | 24 niveaux (0.0005 a 0.95) | profil `fine` |

## Banques de candidats (pointeurs)

| Domaine | Taille |
|---|---|
| players | 64 |
| boat | 24 |
| tiles_City | 16 |
| tiles_Port | 16 |
| tiles_Defense Post | 16 |
| tiles_Factory | 16 |
| tiles_SAM Launcher | 16 |
| tiles_Missile Silo | 16 |
| upgrade | 16 |
| nuke | 16 |
| warship | 8 |
| myatt | 8 |
| myboat | 8 |
| myunit | 48 |
| spawn | 64 |

## Duree de vie des caches de candidats (decisions)

| Requete | TTL |
|---|---|
| boat | 8 |
| tiles | 4 |
| upgrade | 4 |
| nuke | 3 |
| warship | 6 |

## Limites connues (code, non mesurees en jeu)

- La banque nucleaire n'est construite que pour l'Atom Bomb ; H/MIRV reutilisent ces tuiles (voir docs/AUDIT_ACTIONS.md).
- MOVE_WARSHIPS envoie TOUS les navires vers un point unique.
- Les masques d'actions viennent de l'observation initiale ; le budget residuel apres un premier ordre n'est pas recalcule (STR-020).
- Une action legale peut etre absente des banques (candidats tronques) ; l'ampleur de cette perte n'est pas mesuree.
