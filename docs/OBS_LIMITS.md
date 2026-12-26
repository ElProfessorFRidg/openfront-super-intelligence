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

---

# Profil v4 (OPT-IN : `OFSI_OBS=v4`) — ajoute le 2026-12-02

Tout ce qui precede (v3) est **inchange** : la sortie de `OFSI_OBS=v3 python ofsi/rl2/audit_obs_limits.py` est identique octet pour octet a la partie ci-dessus.
Le tableau ci-dessous est la sortie de `OFSI_OBS=v4 OFSI_FRACS=fine python ofsi/rl2/audit_obs_limits.py` (section ajoutee) :

| Vue | Forme | Emprise | Rafraichissement |
|---|---|---|---|
| V1 `grid` (elargie) | 23x32x32 | canaux 0-3 = grille v3 ; 19 canaux V4 sur le meme reseau de cellules (proportions de la carte, masque `onmap`) | 0-3 : 5 pas ; autres : 1 pas |
| V2 `grid_reg` | 19x32x32 | carre centre sur mon territoire + 50 % (cote >= 64 tuiles) | 1 pas |
| V3 `grid_loc` | 19x32x32 | 64x64 tuiles autour du front visible / de la cote du 1er candidat boat | 1 pas |
| V4 `naval` | 32x16 (+ `nmask`) | navires de guerre, transports, marchands, ports VISIBLES de tous les joueurs | 1 pas |
| banque `boat` enrichie | colonnes 10-15 | distance depart->cible, navires de guerre adverses/propres a portee | avec les candidats (TTL 8) |

Canaux V4 (par cellule, dans [0, 1], quantifies sur 8 bits) : `onmap`, `land`, `shore`, `mine`, `ally`, `hostile`, `neutral`, `my_landmass` (terre d'une masse ou j'ai du territoire), `my_water` (eau d'une composante touchant mes cotes, `getWaterComponent` du moteur), `my_struct`, `hostile_struct`, `my_port`, `hostile_port`, `my_ships`, `hostile_warship`, `hostile_transport` (comptes, echelle log), `map_x`, `map_y` (centre de la cellule en coordonnees de CARTE, meme repere que x/W, y/H des unites et candidats), `scale` (taille de cellule / max(W,H)).
Jeton naval (16) : type one-hot (navire de guerre, transport, marchand, port), relation one-hot (moi, allie, autre), x/W, y/H, niveau/5, proprietaire liste dans les jetons joueurs, rang de ce jeton (lien vers le joueur), distance a mon territoire, 0, 1.
Colonnes `boat` enrichies (6) : distance euclidienne tuile de depart (choisie par le moteur, `src`) -> cible / max(W,H) ; navires de guerre adverses a portee de la cible ; adverses a portee du segment depart->cible ; propres a portee du segment ; propres a portee de la cible ; 1 (present). Portee = `warshipTargettingRange()` du moteur (130), distance euclidienne (comme `WarshipExecution`).

## Ce que v4 N'EXPOSE PAS (information cachee a un humain, ou non calculee)

* troupes a bord des transports adverses, sante des navires, destination / route des unites adverses, ordres des autres joueurs ;
* la **vraie longueur de route** d'un transport : la colonne 1 est une distance euclidienne (borne inferieure) ; le chemin du moteur n'est pas calcule (recherche de chemin par candidat trop couteuse, non mesuree) ;
* les unites des ALLIES ne sont pas tramees dans les vues (seulement dans les jetons navals) ; trains, bombes en vol et obus ignores ;
* au-dela de 32 unites navales visibles, les plus lointaines (apres tri adverses d'abord) sont tronquees (`navalTotal` donne le nombre reel).

## Garanties verifiees (ofsi/rl2/test_obs_v4.py, perf/diff_engine.py)

* Adaptateur : commandes `views4` et `boat_track` NOUVELLES ; aucune commande existante modifiee. `perf/diff_engine.py --fast-dir <copie> --cases Iceland:20 --horizon 80 --snaphash` : IDENTIQUE a l'adaptateur de reference (1f4f004), snapshot complet compris, 80 decisions.
* Jeu inchange : empreinte du snapshot COMPLET du moteur identique a chaque decision entre une partie v3 et la meme partie en v4 (views4 + boat_track appeles a chaque decision), 120 decisions Britannia.
* v3 inchange : observations et sorties du reseau identiques au bit entre le code de reference (1f4f004) et le code courant, meme partie, 120 decisions.
* Un checkpoint v3 n'est jamais charge comme v4 (et inversement) : champs `arch` (`obs`, `views`, `grid_ch`, `nv`, `n_naval`, `fn`, `boatx`) verifies a la construction ; `arch_from_state` reconnait un etat v4 sans `arch`.
* Demarrage depuis v3 (`ofsi/rl2/obs_v4.py warm`) : logits/valeur identiques au bit (inference et chemin avec gradients) sur 64 etats de validation et sur 120 observations v4 reelles.

## Cout (micro-banc indicatif, machine chargee par une collecte 4 coeurs, `nice -n 19`, 1 fil, medianes de 15 appels a la decision 60 du professeur v5)

| Carte | views4 (aller-retour demon) | decodage Python | extension de l'observation | grid2 v3 (reference) |
|---|---|---|---|---|
| World (100 bots) | 1,36 ms | 0,15 ms | 0,57 ms | 2,08 ms |
| Britannia (20 bots) | 1,60 ms | 0,18 ms | 0,44 ms | 3,03 ms |

Reseau (CPU, 1 fil, d=128, 4 couches) : 7,9 ms -> 15,7 ms par decision (batch 1), 298 -> 786 ms (batch 64) quand toutes les vues sont ouvertes (305 jetons max contre 193) ; 1,65 M parametres. Ces chiffres ne remplacent pas une mesure de debit de bout en bout (impossible pendant la collecte) ; la grande carte n'a ete mesuree qu'en debut de partie (territoire de 17 774 tuiles).

## Limites connues du profil v4

* Les shards existants (4x32x32) ne contiennent aucune vue v4 : une nouvelle collecte est necessaire (non faite). `collect_v2.pack/unpack` et `pretrain.Data` gerent les cles v4 (test pack/unpack seulement, aucun entrainement lance).
* `MultiSession` (env2_multi) calcule les vues v4 mais n'appelle pas le suivi des transports (le pas de jeu n'y passe pas par `Session.apply`).
* La V3 locale est centree par une regle simple (front le plus dense de la grille v3, sinon 1er candidat boat) : la cote que la politique choisira n'est pas connue au moment de l'observation.
* Le suivi des transports ne voit pas un transport lance ET termine entre deux decisions (20 ticks) ; l'ecart est mesure (`non_vus_estimes` = envoyes selon le moteur - vus). Issue « coule » implementee (`wasDestroyedByEnemy`) mais NON exercee en test (aucun navire de guerre adverse dans les parties de test).


---

# Escorte navale (OPT-IN : `OFSI_OBS=v4` + `OFSI_ESCORT=1`) — ajoute le 2026-12-03

Section redigee a la main (le script `audit_obs_limits.py` n'est pas modifie : ses sorties v3 et v4 restent celles ci-dessus). Detail, tests et resultats : `docs/PLAN_VISION_ET_INVASION.md` § « ETAT D'AVANCEMENT (2026-12-03) ».

| Element | v3 / v4 | v4 + escorte |
|---|---|---|
| Types d'action | 32 | 33 (`MOVE_WARSHIPS_N` en fin de liste) |
| Banque de candidats | 352 | 368 (`warship_dst` : 16, en fin de banque) |
| Destinations des navires de guerre | 8 points pres de MES cotes, TOUS les navires | + 16 destinations : position / cote cible de mes transports actifs, cote cible et milieu de route des 6 premiers candidats `boat`, pres de mes cotes ; N navires les plus proches (part de la flotte = grille FRACS) |

* Legalite : identique au test du moteur (`MoveWarshipExecution.init` : meme composante d'eau) ; chaque destination porte la liste exacte des navires deplacables.
* Rafraichissement : a chaque decision (une requete `warship_dst` en lecture seule) des que j'ai >= 1 navire de guerre ; derive des candidats `boat` VUS (cache de 8 decisions).
* Limites : milieu de route = milieu du segment euclidien (pas le chemin du moteur) ; seuls les 6 premiers candidats `boat` derivent des destinations ; `MOVE_WARSHIPS` et `MOVE_WARSHIPS_N` dans la meme decision : le dernier ordre l'emporte pour les navires communs ; en profil `fine`, 19 des 24 niveaux de parametre donnent N = 1 pour une flotte <= 5.
* Suivi des transports : cas d'erreur consignes (transport coule avant la 1re observation -> non vu ; danger en route absent des covariables de depart) dans le meme document.
