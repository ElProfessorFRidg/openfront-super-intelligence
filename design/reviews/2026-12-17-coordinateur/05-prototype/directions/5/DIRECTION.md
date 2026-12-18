# Direction 5 : Noir carbone × matière (prototype complet)

**Intention.** L'identité de la 5 : noir carbone, citron `#C6F432`, chiffres énormes et serrés, libellés techniques en monospace, anneau épais, interrupteurs, glisser pour approuver. Posée dans la matière de la 9 : une lueur teintée par l'état, le verdict en grand titre, des cartes qui flottent, du verre sur 3 surfaces au plus.
Décisions d'Aubin : bouton principal citron, lueur gardée, bloc « En cours » clair dans le thème clair.

## Fichiers
- `index.html` : icônes SVG, puis 5 scripts classiques. Pas de modules ES, pour que la page marche en `file://`.
- `js/donnees.js` : données et état en mémoire.
- `js/composants.js` : calculs d'état, anneau, courbe, lignes, segments.
- `js/vues.js` : les 19 vues.
- `js/feuilles.js` : détails, formulaire, confirmations, recherche, lecteur.
- `js/app.js` : routage par hash, rendu, focus, actions, glissière, états.
- `style.css` : base du futur `app.css`. Sections : jetons, base, coque iPhone, coque PC, composants, vues.
- `capture.js` : captures, contrôles automatiques, parcours scripté.
- `contraste.js` : contraste mesuré sur le rendu.

## Jetons
- **Sombre.**
  - Surfaces : fond `#0A0A0A`, carte `rgba(26,26,26,.80)`, carte pleine `#1A1A1A`.
  - Texte : `#F4F4F0`, discret `#A9A9A3`.
  - Couleurs d'état : échec `#FF7D62`, à surveiller `#F2C14E`.
  - Vedette : olive `#1D2410` vers `#121608`, anneau et courbe citron.
- **Clair.**
  - Surfaces : fond pierre `#E6E3DB`, carte `rgba(252,251,247,.84)`.
  - Texte : `#0F0F0E`, discret `#4E4D47`.
  - Couleurs d'état : échec `#B02E17`, à surveiller `#8A5A00`.
  - Vedette : citron pâle `#F5F9E6` vers `#E8F0CF`, encre `#121409`. Anneau et courbe en olive vif `#4F6B00` (5,2:1). Pilule citron avec contour olive.
- **Communs.**
  - Rayons : 28, 24, 22, 18, 14, 13, et 30 pour les feuilles.
  - Espacements : 4, 8, 12, 16, 20 et 28 ; marge 16 ; 150 sous la page.
  - Tailles : cible 44, bouton 50, grand bouton 56, rond « … » 48, champ 52 (texte 17 px).
  - Typographie : verdict 46, page 40, sous-page 32, détail 28, section 22, carte 18, texte 16, méta 14, mono 12. Approche −0,065 em sur les grands chiffres.
  - Flou : `blur(24px) saturate(160%)` sur le dock et l'en-tête condensé, `blur(6px)` sur le voile des feuilles.
- **Contraste mesuré** : 2 500 textes sur 86 écrans (19 vues × 2 thèmes, feuilles, états, PC), minimum **4,78:1**.

## Composants
- **Pilule citron** : une seule par carte ou par feuille.
- **Boutons secondaires** : pilule en verre et rond « … » de 48 px, nommé « Autres actions ».
- **Zone dangereuse** : en fin de fiche, toujours confirmée. On sort d'une confirmation par « Garder » ou « Fermer ».
- **Pastille d'état** : forme + mot, partout.
- **Listes** : la ligne entière s'ouvre, avec chevron. L'étoile (favori) et l'épingle sont des boutons de 44 px.
- **Segments** : défilants quand ils débordent.
- **Champs** : valeurs par défaut affichées en grisé, jamais de champ vide.
- **Squelettes** : aux dimensions finales.
- **Bandeau hors ligne** : en haut de chaque vue (sur l'accueil, la ligne de fraîcheur le remplace).
- **Mention « Lecture seule »** : une seule fois, dans l'en-tête.
- **Écritures bloquées** (marquées `data-w`) : hors ligne et en lecture seule, elles sont grisées, jamais masquées.

### Composants ajoutés au cycle 2
- **Moteur** : ligne « Moteur » en tête de la fiche machine, forme + mot (Présent, Absent, À réparer, Installation en cours, Installation demandée).
  - L'action est près de l'objet : Installer, Réparer, Suivre ou Annuler la demande.
  - Une machine hors ligne passe en « Installation demandée », qui démarre à sa reconnexion.
- **Accès direct à la réparation** :
  - depuis la carte « Éval it5 carte Monde » (bouton en verre « Réparer le moteur de cloud-ovh-1 ») ;
  - depuis la ligne « 3 en file » (bouton « Réparer ») ;
  - depuis la recherche.
- **Suivi d'installation** : 3 étapes, dernières lignes du journal (marquées « démonstration »), « Annuler la demande ».
- **Menu « … » de la fiche machine** : Réparer ou installer le moteur, Créer une tâche pour cette machine (formulaire prérempli), Mode et performances, Console à distance, Redémarrer le worker, Mettre à jour le worker, Renommer, Copier le lien.
  - Les entrées impossibles sont grisées avec leur raison : « Agent trop ancien », « Hors ligne ».
- **Interrupteurs à libellé visible** dans la fiche : Recevoir des tâches, Démarrage automatique, Recevoir les versions en essai. Les deux derniers passent par une confirmation.
- **« Mise à jour automatique »** : dans le groupe « À mettre à jour » et l'onglet Mises à jour.
- **Zone dangereuse de la fiche machine** : Arrêter et Révoquer seulement.
- **Fiche Entraînement** : « Suspendre » seul en pied, « Annuler l'entraînement » en zone dangereuse.
- **Machines** :
  - filtres Toutes, En ligne, Occupées, Hors ligne, Favoris ;
  - étoile favori par machine ;
  - sur PC, une ligne par machine avec jauges processeur, mémoire et GPU.
- **À traiter** :
  - menu « … » du verdict : « Tout classer », avec confirmation ;
  - « Reporter 1 h » et « Reporter 24 h » sur chaque élément, avec « Défaire » dans le message.
- **Fiche d'expérience** : statut, tâches, priorité, Mettre en pause ou Reprendre, Annuler en zone dangereuse. Elle s'ouvre depuis les tâches liées et le regroupement « Par expérience ».
- **Tâche** :
  - « Version du code » avec « Changer », dans Configuration, masquée sur une tâche réussie ;
  - « Copier la configuration ».
- **Création de tâche** :
  - préréglages (Dernières valeurs, Rapide, Complet), interrupteur « Créer en pause » ;
  - « Vérifier les machines » : le résultat s'affiche sous le bouton ;
  - champ Machine présent dans les 3 scénarios.
- **Ajout d'ordinateur, étape 2** : « Envoyer au PC » (feuille avec Copier le code et Copier le lien, la feuille de partage système n'étant pas disponible ici) et « OFSI-Setup pour Windows ».
- **Jetons** : Afficher ou Masquer, Révoquer avec double confirmation (le jeton, puis ses machines : « Révoquer aussi » ou « Garder »), Réautoriser.
- **Versions** : « Mettre en essai sur une autre machine ».
- **PC** :
  - `g` puis une lettre (a, t, m, r, j, v, i, d, x, p, o, e), Ctrl K, `/` et `?` (feuille « Raccourcis clavier ») ;
  - dans la recherche : Actualiser maintenant, Copier le lien de cette vue, Enregistrer cette vue ;
  - vues enregistrées sous la clé `ofsi-views` (try/catch), listées dans Préférences avec Supprimer.
- **Journaux** : filtres Période, Type et Machine ; Pause du direct ; Exporter (copie dans le presse-papiers) ; Plus ancien.
- **Parties** : segments Replays, Tournois (« Créer le tournoi »), Direct ; inspecteur de décisions marqué « démonstration », avec filtre par type d'action.
- **Résultats** : « … » contient aussi Exporter en CSV et Exporter en PNG ; Classement a 3 segments, Ligue, Champions et Qualité et coût.
- **Atelier** : boutons d'action en tête qui ouvrent une feuille de maquette (champs principaux, valeurs en grisé). Le contenu des 5 pages est repris tel quel à l'intégration.
  - Campagnes : « Nouvelle campagne » (Aperçu, Lancer la campagne).
  - Calcul : « Simuler ».
  - Stratégie : « Valider le scénario » et « Planifier ».
  - Studio : 6 onglets (Registre, Lignage, Actions, Pipelines, Qualité des données, Export et import).
- **Corrections** :
  - la glissière s'ouvre au `click` (simple toucher, Entrée, Espace), jamais au `pointerup` ;
  - « Se déconnecter » est actif dans la feuille Compte ;
  - hors ligne, les tuiles disent « Inconnu · depuis 18:02 » et les interrupteurs désactivés sont gris ;
  - bandeau « Données de 18:02 » sur Tâches et Machines ;
  - focus rendu à la carte suivante quand une carte disparaît ;
  - flèches gauche et droite dans les onglets ;
  - contour de focus sur le rail ;
  - le bouton du message s'appelle « Défaire » ;
  - le badge est masqué pendant le chargement ;
  - `#entrainements` ouvre la fiche sur iPhone.
- **Identifiants du contrat repris dans le prototype** : `#tabbar`, `#fresh`, `#nt`, `#grp`, `.pc`, `#pmode`, `#am`, `#auauto`, `[data-act=fav]`.

## Correspondance avec les 19 anciennes pages
Les anciennes routes `#/<clé>` restent valides et redirigent.

| Ancienne page | Nouvelle place |
|---|---|
| Accueil | Accueil |
| Entraînements | Tâches › fiche de l'entraînement (`#entrainements` ouvre PPO it5) |
| Tâches | Tâches |
| Expériences | Tâches (regroupements) et Résultats › Carnet |
| Comparateur | Résultats : Évaluations, Duels, Classement, Courbes |
| Parties | Résultats › Parties |
| Modèles et Données | Résultats › Modèles (Checkpoints, Jeux de données, Traces) et Plus › Stockage |
| Machines | Machines |
| Journaux | Plus › Journaux |
| Versions | Plus › Versions du code |
| Pilotage | Plus › Pilotage automatique |
| Campagnes, Calcul, Suivi, Studio, Stratégie | Plus › Atelier |
| Diagnostics | Plus › Diagnostics |
| Administration | Plus › Accès et jetons, Machines › Révoquées, Plus › Stockage |

## Ajouts synthétiques du prototype (absents de CONTENU.md)
- **Calculés, pas inventés** : intervalles de confiance à 95 % (Wilson, à partir de k/n), soit 58 à 80 %, 24 à 47 % et 11 à 30 %.
- **Repris des captures de l'existant (`00-baseline`)** :
  - Portable Aubin : processeur 4 %, mémoire 8,9/16 Go, 120,3 Go libres.
  - Lots du suivi et registre des décisions (13, dont 11 acceptées). Le titre du lot 02-A est complété : « Tableau de bord temps réel ».
  - Variantes de stratégie, réglages par défaut des campagnes, liste des diagnostics, proposition du pilotage, budget de 6 actions par heure, reste à calculer (384 parties, 60 s).
  - Studio : demos.npz (4 Ko) et ckpt_latest.pt.
- **Inventés pour la démonstration** :
  - Disque : MSI 682 Go libres sur 1 To, cloud-ovh-1 61 Go libres sur 100 Go, total de 512 Go pour le portable.
  - Noms des 4 traces (une par tâche réussie).
  - Priorité « Normale » des tâches en file.
  - Code d'enrôlement `DEMO-7K4P-2QX9`, marqué « démonstration ».
  - Valeurs par défaut du formulaire : 300 mises à jour et 64 parties (repris des tâches) ; 4 moteurs et 64 décisions (repris de la campagne) ; 60 paires ; noms proposés.
  - Lecteur de replay : aplat marqué « Aperçu de démonstration ».
  - Heures « Relancée 18:10 », « Démarré 16:40 » pour la fiche, « Mise en file » des lots.
- **Inventés au cycle 2 (démonstration)** :
  - États du moteur par machine : MSI et Portable présents, cloud-ovh-1 à réparer, PC salon absent.
  - Étapes et lignes du journal d'installation.
  - Démarrage automatique : actif sauf sur le portable. Versions en essai : MSI seule (cohérent avec « en essai sur MSI »).
  - Profils et valeurs de « Mode et performances » : 1 place, 4 Go.
  - Sortie de la console.
  - Second jeton `DEMO-3H8M-7TW1`, utilisé par Portable Aubin.
  - « Expérience it5 » (regroupe PPO it5, les lots 1 à 3 et la carte Monde) et sa priorité « Normale ».
  - Préréglages Rapide (100 mises à jour, 16 parties, 20 paires) et Complet.
  - Décisions de l'inspecteur.
  - Champs des feuilles d'Atelier, sauf ceux repris des captures de l'existant.
- **Écarts relevés dans les sources** :
  - CONTENU.md annonce 9 tâches mais en liste 10.
  - Les 8 artefacts se décomposent en 9.
  - L'existant disait « aucune clé de signature configurée » alors que CONTENU.md dit « signature vérifiée ». Le prototype suit CONTENU.md ; le point à surveiller des Diagnostics devient les notifications refusées.

## Limites
- Rendu complet à chaque action : à remplacer à l'intégration.
- Le lecteur de replay et le formulaire « Créer une tâche » sont des maquettes, sans serveur.
- La courbe est illustrative : seuls 0,59 et 0,62 viennent des données.
- Le flou coûte sur un vieil iPhone.
- Les images 2× sont faites en `zoom:2` (Chromium sans écran ne capture pas `backdrop-filter` à `deviceScaleFactor 2`) et rendues en Liberation Sans ; sur iPhone et Mac, ce sera SF Pro.
