# Concept A : « la réponse d'abord »

Rôle : ui-layout-a · 17 déc. 2026 · Fil de fer en niveaux de gris, données de `03-concepts/CONTENU.md`.

## Mini-croquis de l'écran d'ouverture (iPhone)

```
1 Fil unique à actions intégrées    2 Boîte de réception plein écran   3 Machines d'abord
  2 à traiter            [loupe]      À traiter (2)                      MSI        Occupée  [Pause]
  ▲ Éval it5 a échoué                 ▲ Éval it5 ...  ← balayer           └ PPO it5 71 % fin 18:47
    « Moteur introuvable… »           ◌ PC salon ...  ← balayer         cloud-ovh-1 Libre   [Pause]
    [Relancer][Ailleurs][⋯]           (le reste dans les onglets)         └ ▲ Éval it5 échouée [Relancer]
  ◌ PC salon hors ligne [Voir]                                          Portable   En pause [Reprendre]
  En cours : PPO it5 ███▒ 18:47                                         PC salon   Hors ligne
  Machines : 4 lignes + bouton
4 Pile de cartes, une à la fois     5 Chronologie                       6 Phrase-verdict
  ┌──────────────────────┐            passé ── 17:40 ▲ Éval échouée      « MSI entraîne PPO it5 (71 %,
  │ Éval it5 a échoué    │            maintenant ── PPO it5 71 %          fin 18:47). Une éval a échoué :
  │ [Relancer] [Suivant] │            futur ── 18:47 fin, 3 en file       [Relancer]. PC salon est hors
  └──────────────────────┘                                                ligne : [Voir]. »
7 Grille 2 × 2 de machines          8 Liste + barre d'action fixe en bas
  [MSI][ovh][Port.][Salon]            (comme 1) + dock « Prochaine action : Relancer Éval it5 »
  + « Relancer l'échec »
```

Éliminés : 7 (c'est une rangée de tuiles KPI déguisée) ; 4 (cache le reste, on ne voit plus si tout tourne) ; 2 (doublon de 1 en plus pauvre, et le balayage seul est interdit) ; 6 (joli, mais illisible dès 4 problèmes et impossible à scanner) ; 5 (le temps n'est pas la question que pose Aubin) ; 8 (le dock répète la ligne et couvre le contenu) ; 3 (bon pour T4, mais un échec ou une version n'appartient pas toujours à une machine).
**Choisi : 1.** C'est le seul où les trois questions (est-ce que ça tourne, quoi faire, où en est l'entraînement) ont leur réponse ET leur bouton sur le même écran, sans geste caché. Il garde la lecture de haut en bas d'une liste ordinaire, qui tient à 2 comme à 12 éléments. Et il permet de supprimer un niveau de navigation entier (la page Machines) au lieu d'en ajouter.

## Intention

L'écran d'ouverture **est** la réponse : son titre n'est pas « Accueil », c'est le verdict (« 2 à traiter », « Tout tourne »). Sous le verdict, chaque problème arrive avec sa cause écrite en entier et ses boutons ; l'entraînement arrive avec sa progression, sa fin estimée et sa mini-courbe ; chaque machine arrive avec son bouton Pause ou Reprendre. Les actions les plus probables se font sans quitter l'écran ; tout détail s'ouvre **par-dessus** (feuille sur iPhone, panneau latéral sur PC) et se referme sur le même endroit.

## Structure

- **Accueil** (une seule colonne iPhone, deux colonnes PC) :
  1. Verdict en titre + fraîcheur (« En direct · jeu. 17 déc., 18:10 ») + loupe.
  2. À traiter, sans en-tête (le verdict en fait office) : une ligne par élément, forme + titre nommé + contexte + cause en entier + boutons (Relancer, Relancer ailleurs, Autres actions ; Voir la machine, Reporter 24 h).
  3. En cours : la tâche active (barre, « 212/300 · 71 % », « fin vers 18:47 », mini-courbe du taux de victoire), puis « 3 en file », puis la version en essai avec « Approuver… ».
  4. Machines · 4 : problèmes d'abord (hors ligne, en pause, occupée, libre), mot d'état + complément, bouton Pause / Reprendre dans la ligne ; « Ajouter un ordinateur » en fin de liste.
  5. Terminé récemment : 2 résultats (3 sur PC) avec leur verdict, lien vers Résultats.
- **Tâches** (onglet, non dessiné ici) : la liste par regroupement de l'architecture.
- **Résultats** : verdict en tête de chaque ligne ; Duels puis Évaluations ; vues secondaires en liste (Parties, Modèles, Classement, Courbes, Carnet). PC : liste à gauche, détail à droite.
- **Plus** : liste groupée (Code et automatisme, Données et accès, Atelier, Application, Se déconnecter à part). PC : liste à gauche, page à droite.
- **Machines n'est plus une section** : la liste complète des 4 machines vit sur l'accueil (c'est l'information « est-ce que tout tourne »), la fiche s'ouvre par-dessus, « Machines révoquées » passe dans Plus.

## Navigation

- iPhone : barre d'onglets de **4** entrées (Accueil avec badge = compteur à traiter, Tâches, Résultats, Plus), icône + mot, collée en bas, safe area comprise. Loupe dans l'en-tête de chaque section.
- PC : barre supérieure (OFSI, 4 sections, recherche « Ctrl K », fraîcheur). Pas de barre latérale : la largeur sert aux deux colonnes de l'accueil.
- Détails : feuille montante sur iPhone (le verdict reste visible, grisé, en haut) ; panneau de 480 px à droite sur PC, qui recouvre la colonne Machines mais laisse À traiter et En cours visibles. Exception PC : la fiche machine se **déplie dans sa ligne** (accordéon), pour garder la liste visible.
- Raccourcis : `g m` fait défiler l'accueil jusqu'au bloc Machines ; `#/machines` redirige vers `#/accueil#machines`.

## Composants

| Composant | Usage | Règles |
|---|---|---|
| Ligne à traiter | échec, machine hors ligne | forme + titre nommé, contexte, cause en police fixe avec filet gauche, 2 ou 3 boutons de 44 px ; ligne de titre tapable (ouvre le détail) |
| Ligne en cours | tâche active | barre pleine/vide, chiffres tabulaires, mini-courbe 112 × 30 avec étiquette directe |
| Ligne machine | 4 machines | forme d'état (disque plein, cercle, deux barres, cercle pointillé barré), nom, état mot pour mot, qualificatif en gris ; bouton à droite |
| Feuille / panneau | détail tâche, entraînement, machine, version | en-tête titre + état + Fermer ; blocs séparés par filets ; zone dangereuse en fin, soulignée, confirmée |
| Choix radio | Relancer sur | compatible en noir, incompatibles grisées avec leur raison ; la machine proposée est présélectionnée et nommée dans le bouton (« Relancer sur MSI ») |
| Dialogue de confirmation | pause d'une machine occupée, approbation | nomme l'objet et la conséquence ; « Garder » pour refermer |
| Boutons | primaire noir plein, secondaire contour noir, tertiaire contour gris ; état appuyé gris | 44 px sur iPhone, 36 px sur PC |

Aucune carte, aucune tuile, aucun badge hormis le compteur de l'onglet Accueil. Hiérarchie par la taille (30/22/17/15/13 px), la graisse et des filets noirs sous les intitulés de section.

## Tâches (comptes faits sur ces écrans)

| Tâche | Budget iPhone / PC | Concept A iPhone | Concept A PC | Écran |
|---|---|---|---|---|
| T1 Voir si tout tourne | 0 / 0, sans défilement | **0 tap, 0 défilement** : verdict à y ≈ 60 px, premier élément complet (cause et boutons) avant y ≈ 290 px, entraînement avant y ≈ 560 px | 0 clic | m-E1, d-E1 |
| T2 Lire la cause | 1 / 1 | **0 tap** (cause entière dans la ligne) ; journal : 1 tap | 0 clic | m-E1 |
| T2 Relancer | 2 / 2 | **1 tap** (Relancer dans la ligne ; l'élément disparaît, le badge passe à 1) | 1 clic | m-E1 |
| T2 Relancer ailleurs | 4 / 4 | **2 taps** (Relancer ailleurs, puis « Relancer sur MSI », MSI déjà choisie) | 2 clics | m-E2, d-E2 |
| T3 Voir l'entraînement | 1 / 1 | **0 tap** pour avancement, fin estimée et mini-courbe ; **1 tap** pour la courbe complète et les métriques | 0 / 1 clic | m-E1, m-E3, d-E3 |
| T3 Résultat d'une éval terminée | 2 / 2 | **0 tap** pour les 2 plus récents (Terminé récemment) ; sinon onglet Résultats : 1 tap, verdict dans la liste | 0 / 1 clic | m-E1, m-E5, d-E5 |
| T4 Pause ou reprise | 2 libre / 3 occupée | **1 tap** (cloud-ovh-1 ou Reprendre Portable Aubin) ; **2 taps** pour MSI occupée (bouton + confirmation) ; depuis la fiche : +1 | 1 / 2 clics | m-E1, m-E4b, d-E4 |
| T5 Ajouter un ordinateur | 3 + 0 saisie | 3 taps prévus (Ajouter un ordinateur, Créer le code, Envoyer au PC) mais il faut **défiler** jusqu'au bas du bloc Machines ; la feuille d'ajout n'est **pas dessinée** | 3 clics (lien en tête du bloc Machines) | non rendu |
| T6 Approuver une version | 3 / 3 | **3 taps** (Approuver… sur la ligne de la version, Approuver ea67dc90, confirmer) ; par Plus : Plus, Versions du code, Approuver, confirmer = 4 | 3 clics (par l'accueil ou par Plus, où Versions est la page ouverte par défaut) | m-E1, m-E6b, d-E6 |

## Captures

Dans `03-concepts/a/shots/` (générées par `build.js` puis `capture.js`, tout à 390 px vérifié `scrollWidth = 390`, aucune cible de moins de 44 px relevée par le script) :
- `m-E1.png` / `d-E1.png` : accueil avec les données du jour (2 à traiter).
- `m-E2.png` / `d-E2.png` : détail de l'échec de Éval it5 carte Monde, choix de machine, « Relancer sur MSI ».
- `m-E3.png` / `d-E3.png` : suivi de l'entraînement PPO it5.
- `m-E4.png` (fiche MSI en feuille ; la liste est celle de m-E1) / `m-E4b.png` (confirmation de pause de MSI occupée) / `d-E4.png` (liste + fiche MSI dépliée dans sa ligne).
- `m-E5.png` / `d-E5.png` : résultats, duel « Professeur contre aléatoire » et son verdict.
- `m-E6.png` (Plus) / `m-E6b.png` (feuille de la version ea67dc90) / `d-E6.png` (Plus + Versions du code avec la confirmation d'approbation).
- `m-E7.png` : accueil quand tout va bien.

Fichiers HTML sources : `m-E*.html`, `d-E*.html` dans ce dossier (CSS intégré, police système, aucune dépendance).

## Compromis

- **L'accueil est long** (≈ 1 420 px sur iPhone, 1,7 écran). Tout ce qui sert à agir tient dans le premier écran, mais « Ajouter un ordinateur » et Terminé récemment demandent un défilement ; avec 10 machines, la liste pousserait les résultats loin.
- **Plus de boutons visibles à la fois** : 9 boutons sur l'accueil iPhone. C'est le prix des actions près de l'objet ; la page est plus chargée qu'un tableau de bord de lecture, et un tap accidentel sur « Mettre en pause » d'une machine libre agit sans confirmation (conforme à l'architecture, mais plus exposé ici).
- **PC salon apparaît deux fois** (À traiter et Machines). Assumé : l'un dit quoi faire, l'autre dit l'état.
- **Deux façons d'ouvrir un détail sur PC** (panneau à droite pour tâches et versions, accordéon pour les machines) : moins cohérent, choisi pour ne pas cacher la liste des machines.
- **Le panneau PC recouvre la colonne Machines** pendant qu'on lit un échec : on ne voit plus les machines au moment de choisir où relancer (le choix radio le compense en reprenant leur état).
- **Supprimer la section Machines** rend la gestion du parc (révoquées, mises à jour groupées, Accès et jetons) moins visible ; elle passe par Plus et par la recherche.
- **La mini-courbe sur l'accueil iPhone** est petite (112 × 30) : elle dit « monte, stagne ou baisse », rien de plus précis.

## Écarts par rapport à l'architecture et aux contraintes §9

1. **4 onglets au lieu de 5, sans section Machines** (§4.1) : la liste des machines est sur l'accueil, la fiche en feuille. Conséquences : `#/machines` devient une redirection, « Machines › Révoquées » devient « Plus › Machines révoquées », `g m` fait défiler. Les tests qui ouvrent la page Machines (`#mb`, `.pc [data-act=pc-menu]`, `#rn`) devront viser l'accueil ou la fiche (rupture à lister en implémentation).
2. **La version en essai n'est pas comptée dans « À traiter »** (§3.2 la prévoit dans la liste) : CONTENU.md fixe 2 éléments à traiter, donc je l'ai placée dans En cours avec son bouton « Approuver… ». Si l'implémentation suit §3.2 à la lettre, le verdict passe à « 3 à traiter » et la ligne remonte sous les deux autres, sans autre changement.
3. **Relancer est dans la ligne aussi sur iPhone** (l'architecture ne l'exige que sur PC) : rien de cassé, mais T2 tombe à 1 tap au lieu de 2.
4. **§9.12 thèmes clair et sombre** : seul le clair est dessiné (fil de fer en niveaux de gris demandé). **§9.11 sept états** : seul « tout va bien » (E7) est dessiné, pas le chargement, l'erreur, le hors ligne ni la lecture seule.
5. **Feuille d'ajout d'un ordinateur (T5) et onglet Tâches** non dessinés.
6. **Tracé de la courbe illustratif** : seuls les points 0,59 (actuel) et 0,62 (meilleur) viennent de CONTENU.md ; la forme de la montée est inventée pour le fil de fer.
7. Libellés hors données : « mis à jour il y a 4 s » (fraîcheur de la progression) et « démarre après Entraînement PPO it5, vers 18:47 » (déduit de la fin estimée) sont des exemples de formulation, pas des valeurs fournies.
8. Contraste : texte grisé #666 sur blanc ≈ 5,7:1 et sur #f3f3f3 ≈ 5,2:1 ; texte des choix désactivés au même gris, donc lisible. Formes d'état toujours suivies d'un mot.
