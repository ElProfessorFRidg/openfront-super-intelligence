# Critique à l'aveugle des variantes X, Y, Z (gate G2)

Date : 17 déc. 2026 · Rôle : ui-critic, indépendant, sans connaissance des auteurs ni de leurs auto-évaluations.
Matériel regardé (outil Read, PNG en taille réelle, pages longues découpées en tranches de 700 px CSS) : les 15 captures de X, les 15 de Y, les 20 de Z, les 5 planches, et la baseline `00-baseline/shots/m-dark-01-accueil.png`, `d-dark-01-accueil.png`, `m-dark-03-taches.png`, `m-dark-09-machines.png`, `d-dark-09-machines.png`, `00-baseline/states/m-01-tache-tiroir.png`, `d-01-tache-tiroir.png`.
Référentiel : `02-architecture/ARCHITECTURE.md` (T1 à T6, budgets §1, vocabulaire §3.3, matrice §4.2, actions §5, contraintes §9), `01-audit/AUDIT.md`, `03-concepts/CONTENU.md`.

Précautions de lecture :
- **Tout ce qui suit sur les tâches est simulé sur capture, non testé avec un utilisateur.** Les comptes d'actions sont les miens, faits en suivant les écrans dessinés ; quand un écran manque, je le dis et je compte le chemin le plus court plausible en le marquant « non dessiné ».
- Baseline : thème sombre, données réelles du serveur de démonstration (« (démonstration) », identifiants `t_…`), proches mais pas identiques au jeu commun. Ses comptes viennent de l'audit (`AUDIT.md` §3, mesures réelles). Les variantes sont des fils de fer clairs en niveaux de gris : je ne juge ni la couleur ni le thème sombre.
- Contraste : mesuré seulement en approximation (pixel le plus sombre du glyphe contre le fond) : texte secondaire 6,2:1 (X, sur gris #f1f1f1), 9,7:1 (Y), 6,4:1 (Z), lignes grisées des machines incompatibles 5,7 à 6,4:1. Valeurs hautes par construction : à refaire sur le prototype.
- Communs aux trois, et donc neutres dans la comparaison mais pénalisants dans l'absolu : ajout d'ordinateur non dessiné (T5 non vérifiable), états chargement / erreur / hors ligne / lecture seule / données anciennes non dessinés, thème sombre absent, **liste Tâches non dessinée** (aucune variante ne montre l'écran qui doit porter 25 tâches en file, les regroupements `?g=` et « Créer une tâche »), version `ea67dc90` hors du compteur « à traiter ».

---

## 1. Scores par dimension

Barème : tâches/ergonomie 25, composition 15, hiérarchie 15, actions/composants 15, cohérence esthétique 10, personnalisation/états 10, responsive 5, accessibilité 5. Un fil de fer sans états d'erreur dessinés ne dépasse pas 4/10 en « états ».

### Baseline (interface actuelle) : 33/100

| Dimension | Score | Preuve | Défaut principal | Solution |
|---|---|---|---|---|
| Tâches | 7/25 | `m-dark-01-accueil.png` (5 tuiles KPI puis cartes machines ; alertes à y = 1 996 px selon l'audit), `m-01-tache-tiroir.png` | T1 demande 2,4 écrans ; T2 ≈ 7 taps + acquittement ailleurs ; T3 tombe sur une page vide ; T6 sans confirmation | Verdict + À traiter en tête, actions sur l'objet |
| Composition | 5/15 | `d-dark-09-machines.png` : chaque machine deux fois (tableau puis carte), 3 colonnes de cartes de hauteurs inégales | Doublons et cartes imbriquées | Une ligne par objet, détail à la demande |
| Hiérarchie | 4/15 | `m-dark-01-accueil.png` : « Stockage 0 % » au même poids qu'« Échouées 1 » | Rien ne dit quoi faire d'abord | Un verdict, puis l'ordre §3.1 |
| Actions | 5/15 | `m-dark-09-machines.png` : « ⋯ » de 28 px ; `m-01-tache-tiroir.png` : « Relancer sur… » seul, cause sur 2 lignes puis un cadre vide « — » | Pause dans un menu de 12 entrées ; pas de confirmation sur Versions | Boutons visibles près de l'objet, confirmations nommées |
| Cohérence esthétique | 4/10 | `d-dark-01-accueil.png` : turquoise partout, pastilles, cartes bordées sur 3 niveaux | Look tableau de bord générique | Surfaces sobres, une couleur d'action |
| États | 5/10 | bandeau hors ligne réel (`S/m-09-hors-ligne.png` cité par l'audit), lecture seule qui masque au lieu de griser | États réels mais mal formulés (« (s) », « il y a 0 min ») | Formulations §7 de l'architecture |
| Responsive | 1/5 | `m-dark-03-taches.png` : tableau de 570 px dans 362, « Pro… » coupé ; `m-dark-09-machines.png` : « n/dVRAM n/d » | Débordements sur 12 pages | Listes à une colonne sur iPhone |
| Accessibilité | 2/5 | audit U14 : 259 contrôles sur 272 sous 44 px ; focus visible (bon point) | Cibles trop petites, champs à 14 px | 44 px, 16 px |

### Variante X (page continue triée par état, lignes dépliables) : 64/100

| Dimension | Score | Preuve | Défaut principal | Solution |
|---|---|---|---|---|
| Tâches | 18/25 | `m-E1.png` (1re alerte dépliée d'office : cause, Relancer, Relancer ailleurs, Voir le journal, Classer) ; `m-E2.png` (choix de machine dans la ligne) ; `m-E6.png` (version seulement dans Plus) | T6 fait 4 taps et la version n'apparaît ni sur le Fil ni dans À traiter ; T3 : la courbe commence vers y = 700 px, sous la barre d'onglets | Remonter la version sur le Fil ; mettre la courbe à côté du chiffre (comme sur PC) |
| Composition | 10/15 | `d-E1.png` (colonnes alignées état / nom / machine / avancement / action) ; `m-E3.png` (ligne dépliée de 3 écrans de haut) | Sur iPhone, une ligne dépliée devient une page dans la page ; plusieurs lignes peuvent être ouvertes à la fois (`m-E5.png` : 2 résultats ouverts) | Un seul dépli à la fois ; au-delà d'une hauteur d'écran, ouvrir un détail |
| Hiérarchie | 11/15 | `m-E1.png` : « 2 à traiter » 34 px, sections séparées par des filets épais | Le dépli d'office de la 1re alerte écrase la 2e ; filtre « Afficher : À suivre » et « Créer une tâche » avant les problèmes | Alertes repliées avec action primaire dans la ligne ; filtre et création après À traiter |
| Actions | 10/15 | `m-E4.png` : Pause / Reprendre visibles sur chaque machine, confirmation en place nommant la tâche ; zone dangereuse (« Arrêter le worker », « Révoquer MSI ») **au milieu** de la fiche, avant « En ce moment » ; `d-E1.png` : « Relancer » en double (ligne et dépli) ; `d-E2.png` : « ⋯ » passé seul à la ligne | Zone dangereuse mal placée ; aucun accès visible au journal d'une machine ; libellé « Pause » au lieu de « Mettre en pause » | Zone dangereuse en fin de fiche ; « Journal » dans la fiche ; un seul « Relancer » par contexte |
| Cohérence | 7/10 | même gabarit de ligne partout (Fil, Machines, Résultats, Plus) | « Fil » remplace « Accueil » (vocabulaire de l'architecture) ; « À approuver » et « en essai » sur la même version (`m-E6.png`) | Revenir à « Accueil », un seul état de version |
| États | 3/10 | `m-E7.png` (« Tout tourne », « Rien à traiter ») ; `m-E6b.png` (recherche qui propose des actions) | Aucun état d'erreur, chargement, hors ligne, lecture seule | Les 7 états §7 sur Fil, suivi, fiche machine |
| Responsive | 3/5 | `m-E5.png` : segments « Tout / Évaluations / Duels / Parties / Modèles » à environ 71 px CSS chacun, « Évaluations » touche ses bords | Débordement certain en zoom texte ou police plus large | 4 segments max ou défilement de puces |
| Accessibilité | 2/5 | cibles ≥ 44 px partout ; état = forme + mot (▲ Échouée, ◇ Hors ligne) | Dépli en place + mises à jour en direct = contenu qui bouge sous le doigt et focus perdu ; lecteurs d'écran : beaucoup de régions dépliées | Pas de réordonnancement pendant qu'une ligne est ouverte ; `aria-expanded` |

### Variante Y (verdict en titre, actions sur chaque élément, détail en feuille ou panneau) : 74/100

| Dimension | Score | Preuve | Défaut principal | Solution |
|---|---|---|---|---|
| Tâches | 21/25 | `m-E1.png` : cause en clair, Relancer et Relancer ailleurs dans la ligne, mini-courbe de l'entraînement, « Approuver… » de la version, Pause sur chaque machine ; `m-E2.png` : « Première machine disponible » ; `m-E3.png` : progression + fin + courbe sans défiler | Liste Tâches non dessinée ; à 6 éléments à traiter, « En cours » passe au 2e écran (voir §2.4) | Plafonner À traiter à 3 + « 3 autres » |
| Composition | 11/15 | `d-E1.png` : 2 colonnes (problèmes et travail à gauche, machines et résultats à droite) ; `m-E1.png` : chaque alerte fait environ 160 px CSS avec ses boutons | Accueil iPhone dense en boutons (8 boutons visibles sur le 1er écran) ; pas de section Machines, donc les machines vivent seulement sur l'accueil | Section Machines dédiée (voir verdict) ; boutons secondaires derrière « ⋯ » sur iPhone |
| Hiérarchie | 12/15 | `m-E1.png` : « 2 à traiter » 46 px, puis alertes sans titre de section, puis « En cours » | La version (une décision à prendre) est rangée dans « En cours » avec un bouton plus visible que la ligne d'entraînement ; seule « PC salon » porte un chevron parmi les machines (`m-E1.png`, 2e tranche) | Une section unique pour ce qui demande une décision ; chevron sur toutes les lignes ouvrables |
| Actions | 12/15 | `m-E4.png` : fiche machine complète (Mettre en pause en primaire, Créer une tâche sur MSI, Journal de la machine, Renommer, Redémarrer, Console, Recevoir les versions en essai, zone dangereuse **en fin**) ; `m-E4b.png` : confirmation qui nomme la tâche et son avancement ; `d-E6.png` : bouton « Garder d4865a22 » | Actions dangereuses en liens soulignés (`m-E3.png` « Annuler la tâche… ») : cible tactile probablement sous 44 px ; « Classer » absent de la ligne d'alerte (seulement dans la feuille et dans « ⋯ ») | Boutons pleine largeur à contour pour la zone dangereuse ; « Classer » visible dans la ligne sur PC |
| Cohérence | 7/10 | `d-E2.png` (tâche en panneau à droite) contre `d-E4.png` (machine dépliée sur place dans la colonne de droite) | Deux modèles de détail sur PC ; fausse barre d'état iOS dessinée ; « Eval it5 carte Monde » sans accent (`m-E5.png`) | Un seul modèle de détail (panneau) ; corriger l'accent |
| États | 4/10 | `m-E7.png` : « 1 reporté · revient demain à 18:12 s'il l'est toujours » ; `m-E3.png` : « mis à jour il y a 4 s » | Erreur, chargement, hors ligne, lecture seule non dessinés | Idem X |
| Responsive | 4/5 | `d-E3.png` : graduation « 300 mises à jour » coupée au bord du panneau ; `d-E5.png` : 6 vues de Résultats en segments, tiennent à 1 280 px | Libellé de graphique rogné | Unité dans le titre du graphique |
| Accessibilité | 3/5 | cibles ≥ 44 px sauf liens dangereux ; état = forme + mot | Feuilles iOS avec défilement interne au-dessus d'une page qui défile (contrainte §9.3) | Feuille plein écran à hauteur fixe, un seul défilement |

### Variante Z (arbre machines › tâches, pile liste/détail, fil d'Ariane) : 71/100

| Dimension | Score | Preuve | Défaut principal | Solution |
|---|---|---|---|---|
| Tâches | 18/25 | `m-E1-ecran.png` : l'échec est rangé **sous** « cloud-ovh-1 · Libre », sans bouton ; `m-E4-ecran.png` : Pause seulement dans la fiche ; `d-E1.png` : 3 volets, Relancer dans la ligne | Sur iPhone, Relancer = 2 taps, Relancer ailleurs = 3, Pause MSI = 3 : aucune action directe sur l'accueil sauf « Reprendre » | Bouton primaire dans la ligne d'un élément à traiter et sur la ligne machine (comme Y) |
| Composition | 12/15 | `d-E1.png` / `d-E4.png` / `d-E6.png` : rail + liste 400 px + détail, la liste reste visible ; `m-E3-ecran.png` : en-tête, chiffre, onglets Résumé / Journal / Configuration | Arbre lourd sur iPhone (deux niveaux de retrait, filets verticaux) | Garder l'arbre pour « En cours », pas pour les problèmes |
| Hiérarchie | 9/15 | `m-E1-ecran.png` : 1re ligne lue = « cloud-ovh-1 · Libre · aucune tâche compatible », au même corps que l'échec ; les deux éléments à traiter ne sont signalés que par une barre noire à gauche | Le verdict dit « 2 à traiter » mais les 2 éléments ne sont pas regroupés ; un problème sans machine (version, stockage, publication) n'a pas de place dans l'arbre | Section « À traiter » plate en tête, arbre machines dessous |
| Actions | 12/15 | `m-E2.png` : Relancer pleine largeur, puis Relancer ailleurs / Classer ; `m-E4.png` : confirmation nommée, zone dangereuse en fin, bordure pointillée ; « Démarrage automatique », « Mode et performances » présents | « Portable Aubin · En pause · sera reprise » proposé pour la relance (`m-E2.png`) : choisir cette ligne relance aussi une machine mise en pause exprès, effet caché | Griser la machine en pause avec sa raison, ou confirmation dédiée |
| Cohérence | 8/10 | même en-tête de détail partout (fil d'Ariane, ☆, lien, ⋯), mêmes onglets sur PC qu'aujourd'hui (Résumé, Métriques, Journal, Configuration) | « A meilleur » sans nommer A et B (`m-E5-ecran.png`) | Noms des joueurs, comme Y |
| États | 4/10 | `m-E7-ecran.png` : « Reporté jusqu'à demain 18:10 » sur la ligne ; `m-E5.png` : « Pas de résultat · échouée · Ouvrir la tâche » | Mêmes absences que X et Y | Idem |
| Responsive | 4/5 | `m-E5-ecran.png` : « Modèles » touche le bord du dernier segment ; `d-E1.png` : « Classer » passé seul à la ligne | Segments limites | Idem X |
| Accessibilité | 4/5 | cibles ≥ 44 px y compris zone dangereuse ; fil d'Ariane ; une seule zone de défilement par écran | Loupe sans cadre en en-tête (`m-E1-ecran.png`) : cible à vérifier | Cadre 44 px comme Y |

---

## 2. Tests de tâches simulés

**Simulé sur capture, non testé avec un utilisateur.** Compte = taps ou clics, confirmation comprise ; « ctx » = changements de contexte (feuille, nouvel écran, panneau) ; « déf » = défilement nécessaire sur iPhone 390 × 844. Budgets cibles de l'architecture entre parenthèses.

### 2.1 T1 à T6 sur iPhone

| Tâche (cible) | Attendu | X observé | Y observé | Z observé |
|---|---|---|---|---|
| T1 Voir si tout tourne (0 tap, 0 déf) | verdict + 1er problème au-dessus de y = 600 | **0 tap, 0 déf** : « 2 à traiter » à y ≈ 95, 1re alerte à y ≈ 285 (`m-E1.png`). Réussi | **0, 0** : titre à y ≈ 70, 1re alerte à y ≈ 150 (`m-E1.png`). Réussi | **0, 0** : titre à y ≈ 30, échec à y ≈ 205 mais imbriqué sous une machine « Libre » (`m-E1-ecran.png`). Réussi, lecture plus lente |
| T2 Lire la cause (1 tap) | cause entière | **0 tap** (1re alerte dépliée d'office ; 1 tap pour la 2e) | **0 tap**, cause en bloc sur la ligne | **0 tap**, cause en texte sur la ligne |
| T2 Relancer (2 taps) | relance + disparition de l'élément | **1 tap**, 0 ctx (`m-E1.png`) | **1 tap**, 0 ctx | **2 taps**, 1 ctx (ouvrir la tâche, « Relancer », `m-E2.png`) |
| T2 Relancer ailleurs (4 taps) | machine compatible proposée | **2 taps**, 0 ctx (« Relancer ailleurs », « Relancer sur MSI » ; MSI présélectionnée, `m-E2.png`) | **2 taps**, 1 ctx (feuille, `m-E2.png`) | **3 taps**, 1 ctx |
| T3 Suivre l'entraînement (1 tap) | progression, fin, courbe sans défiler | **1 tap** ; progression et fin visibles, courbe entre y ≈ 700 et 860, sous la barre d'onglets : **partiel** (`m-E3.png`) | **0 tap** pour l'essentiel (barre, fin, mini-courbe sur l'accueil) ; **1 tap**, 1 ctx pour la courbe complète, visible sans défiler (`m-E3.png`). Réussi | **1 tap**, 1 ctx, tout visible sans défiler (`m-E3-ecran.png`). Réussi |
| T3 Résultat d'éval (2 taps) | verdict en une ligne | **2 taps** (Résultats, déplier) ; pas d'intervalle de confiance | **1 tap** (Résultats : « 70 % · 45/64 · Easy 14/16… » dans la ligne) ; 2 pour le détail (non dessiné sur iPhone) | **2 taps**, 1 ctx (détail non dessiné sur iPhone, dessiné sur PC `d-E5.png`) |
| T4 Pause MSI occupée (3) | confirmation nommant la tâche | **2 taps**, 0 ctx (« Pause » sur la ligne, confirmation en place, `m-E4.png`) | **2 taps**, 1 ctx (« Mettre en pause » sur la ligne, feuille de confirmation, `m-E4b.png`) | **3 taps**, 1 ctx (ouvrir MSI, Mettre en pause, confirmer, `m-E4-ecran.png`) |
| T4 Reprendre Portable Aubin (2) | sans confirmation | **1 tap** | **1 tap** | **1 tap** |
| T5 Ajouter un ordinateur (3 taps, 0 saisie) | nom proposé, code, envoi au PC | **non dessiné** ; entrée en tête de Machines : onglet + Ajouter + Créer le code + Envoyer = **4 taps**, 0 déf (`m-E4.png`) | **non dessiné** ; entrée sur l'accueil sous les machines : **3 taps + 1 déf** (`m-E1.png`, y ≈ 1 120) | **non dessiné** ; entrée en bas de l'accueil : **3 taps + 1 déf** (`m-E1.png`, y ≈ 1 040) |
| T6 Approuver la version (3, confirmation ajoutée) | empreinte, date, signature, résultat de l'essai, confirmation | **4 taps**, 0 ctx (Plus, déplier Versions, Approuver, confirmer, `m-E6.png`) ; ni date ni signature ni essai | **3 taps**, 1 à 2 ctx (« Approuver… » sur l'accueil, feuille `m-E6b.png`, confirmation dessinée sur PC `d-E6.png`) ; ni date ni signature ni essai | **3 taps + 1 déf**, 2 ctx (ligne ea67dc90 sous la ligne de flottaison, détail, confirmation `d-E6.png`) ; ni date ni signature ni essai |
| **Total T1 à T6** (chemins principaux : T1, T2 relancer, T3 suivi, T4 pause MSI, T5, T6) | | **0 + 1 + 1 + 2 + 4 + 4 = 12** | **0 + 1 + 0/1 + 2 + 3 + 3 = 9 à 10** | **0 + 2 + 1 + 3 + 3 + 3 = 12** |

PC (clics) : T2 relancer 1 / 1 / 1 ; relancer ailleurs 2 / 2 / 3 ; T3 1 / 1 / 1 ; T4 pause MSI 2 / 2 / 3 ; T6 3 (Plus, déplier, approuver, confirmer = 4 ; Versions visible dans le rail = 3) / 3 / 3 (rail Versions, ea67dc90, Approuver, confirmer = 4 ; depuis l'accueil 3). Baseline (audit) : T2 ≈ 7 + 2 à 3, T3 5, T4 4 + défilement, T5 4 + saisie, T6 2 sans confirmation (PC) ou 3 + défilement horizontal (iPhone).

### 2.2 Découverte d'actions secondaires

| Action | X | Y | Z |
|---|---|---|---|
| Changer la priorité d'une tâche en file | Non dessiné. Seul indice : le dépli de « 3 évaluations en file » puis « ⋯ ». Estimation 4 taps. **Non vérifiable** | Non dessiné. « 3 en file › » puis tâche puis « ⋯ ». Estimation 4 taps. **Non vérifiable** | Non dessiné. « File d'attente › » puis tâche puis « ⋯ ». Estimation 4 taps ; seule variante qui expose la **fiche d'expérience** (lien « Expérience it5 » dans l'en-tête de chaque tâche, `m-E2.png`), où vit la priorité d'expérience ex-Admin. **Le plus découvrable** |
| Voir le journal d'une machine | Aucun accès visible : la fiche MSI dépliée (`m-E4.png`) n'a ni « Journal » ni lien ; reste « ⋯ » ou Plus › Journaux + filtre. ≥ 3 taps, **échec de découverte** | Accueil › MSI (1) › défiler la feuille › « Journal de la machine » (2) (`m-E4.png`). **Réussi** | Accueil › MSI (1) : section « Journal de MSI » avec les 2 derniers événements, « Tout le journal » (2) (`m-E4.png`) ; onglet Journal sur PC (`d-E4.png`). **Le meilleur** |

### 2.3 Cas d'erreur : la relance échoue

Aucune variante ne dessine l'erreur. Ce que la structure permet :
- **X** : l'erreur s'affiche naturellement dans la ligne dépliée, près du bouton. Risque : la mise à jour en direct réordonne le Fil (la tâche quitte « Échouée » puis y revient) et la ligne ouverte saute sous le doigt.
- **Y** : depuis l'accueil (« Relancer » dans la ligne), il faut un message dans la ligne ; depuis la feuille, l'architecture garde la feuille ouverte avec l'erreur. Deux endroits à dessiner.
- **Z** : page de détail stable, erreur près du bouton ; c'est la structure la plus sûre pour un état d'erreur récupérable.
Résultat pour les trois : **non vérifiable**, à dessiner avant le prototype (gate de preuve).

### 2.4 Passage à l'échelle : 8 machines, 6 à traiter, 25 en file (estimation sur les hauteurs mesurées)

| | X | Y | Z |
|---|---|---|---|
| Écran d'ouverture iPhone | En-tête 260 px, 1re alerte dépliée 290 px, 5 repliées × 62 px : À traiter finit vers y ≈ 900 ; « 25 évaluations en file » tient en une ligne ; 8 machines × 75 px. Fil ≈ 2 700 px (3,5 écrans). Tenable parce que les machines ont leur onglet | 6 alertes × ≈ 160 px (cause + boutons) : « En cours » commence vers y ≈ 1 080, l'entraînement passe au **2e écran** ; 8 machines × 80 px avec 8 boutons « Mettre en pause » empilés, sans autre endroit pour les gérer. Accueil ≈ 2 600 px. **Tient seulement si À traiter est plafonné à 3 + « 3 autres »** (règle §3.1 que Y ne dessine pas) | Les 6 problèmes sont **dispersés** sous leurs machines (chaque problème coûte sa ligne parente, ≈ 85 + 150 px) ; un problème sans machine (version, stockage, publication) n'a pas de place ; l'ordre des machines change avec leur état. « File d'attente · 25 » tient en une ligne. **Le plus mauvais pour « que dois-je faire ? »** |
| PC 1 280 × 800 | Lignes de 47 px, 6 alertes + 2 en cours + 8 machines tiennent sur 1,5 écran. **Le meilleur** | Colonne gauche : 6 × 100 px ; colonne droite : 8 machines × 80 px. Correct | Liste de 400 px qui défile, détail fixe. Correct, problèmes toujours dispersés |

---

## 3. Défauts P0 à P3 et gates bloquants

Aucune variante n'a de P0 confirmé sur ce qui est dessiné. Les gates de **preuve** (états non dessinés, T5 non dessiné, liste Tâches non dessinée, thème sombre) bloquent la validation du prototype pour les trois, pas le choix du concept.

### X
- **P1** Pas d'écran de détail : les onglets Métriques / Journal / Configuration du tiroir actuel (à conserver selon l'audit §4 et les tests `.drawer`, `[data-tab=metrics]`) n'ont pas d'équivalent dessiné ; un lien profond `#/taches/<id>` ou une notification doit ouvrir… une ligne dépliée au milieu d'une page qui bouge.
- **P1** Résultats sans Classement, Courbes ni Carnet (`m-E5.png`, `d-E5.png` : 5 segments seulement) : trois vues du Comparateur deviennent inatteignables sauf par la recherche (C3, matrice §4.2 ligne 5).
- **P1** Version à approuver absente du Fil et de À traiter : T6 passe par Plus (4 taps).
- **P1** Journal d'une machine non atteignable visiblement (§2.2).
- **P2** Zone dangereuse au milieu de la fiche machine, avant les performances (`m-E4.png`).
- **P2** « Relancer » en double sur PC (`d-E1.png`) ; « ⋯ » orphelin à la ligne (`d-E2.png`).
- **P2** Segments de Résultats à la limite du débordement sur iPhone (`m-E5.png`).
- **P2** Machines révoquées : ni dans Machines ni dans Plus (`m-E4.png`, `m-E6.png`).
- **P3** « Fil » au lieu d'« Accueil » ; « Pause » au lieu de « Mettre en pause » ; « A meilleur » sans noms ; difficultés en anglais (« Easy… », la baseline disait « facile, moyenne… »).
- Gate potentiel : « perte de fonction critique » (détail de tâche à onglets) si le dépli ne reprend pas Configuration et Journal complet. À trancher avant prototype.

### Y
- **P1** Pas de section Machines : la liste ne vit que sur l'accueil ; mises à jour groupées (« 2 machines à mettre à jour », U21) absentes ; à 8 machines, l'accueil déborde (§2.4).
- **P1** Feuille de tâche sans Configuration ni Métriques (`m-E2.png`, `m-E3.png`) : régression par rapport au tiroir actuel.
- **P2** Deux modèles de détail sur PC (panneau pour la tâche, dépli sur place pour la machine).
- **P2** Actions dangereuses en liens soulignés, cibles probablement sous 44 px (`m-E3.png`, `m-E4.png` 2e tranche).
- **P2** Chevron seulement sur PC salon dans la liste des machines de l'accueil : la fiche des autres machines ne s'annonce pas.
- **P2** Version placée dans « En cours » avec un bouton plus fort que la ligne d'entraînement.
- **P3** « Eval » sans accent (`m-E5.png`) ; graduation rognée (`d-E3.png`) ; fausse barre d'état dessinée ; difficultés en anglais.

### Z
- **P1** À traiter non regroupé : les problèmes sont des feuilles de l'arbre, signalés par une barre noire seule (`m-E1-ecran.png`) ; un problème qui n'appartient à aucune machine n'a pas d'emplacement.
- **P1** Aucune action primaire sur les lignes à traiter de l'accueil iPhone (Relancer 2 taps, Pause MSI 3) alors que la règle §9.8 veut Relancer et Pause jamais cachés : ils ne sont pas dans un menu, mais à un écran de distance.
- **P1** Résultats sans Classement, Courbes ni Carnet (`m-E5-ecran.png`, `d-E5.png`), comme X.
- **P2** Relance proposée sur une machine en pause avec reprise implicite (« sera reprise », `m-E2.png`).
- **P2** Ordre des machines qui change avec l'état (E1 : cloud-ovh-1 en tête ; E7 : MSI en tête) : pas de place fixe pour retrouver une machine.
- **P2** « Classer » seul à la ligne sur PC (`d-E1.png`) ; segments limites sur iPhone.
- **P3** « A meilleur » sans noms ; difficultés en anglais ; loupe sans cadre.

### Communs aux trois (à corriger quel que soit le choix)
- **P1** Confirmation d'approbation sans date, signature ni résultat de l'essai (architecture T6, §5) : `m-E6.png` (X), `m-E6b.png` / `d-E6.png` (Y), `d-E6.png` (Z).
- **P1** Liste Tâches, création de tâche, ajout d'ordinateur, 7 états non dessinés (gate de preuve §9.11).
- **P2** Intervalle de confiance absent des évaluations (« 70 % · 58 à 80 % » attendu, §6).

---

## 4. Risques plausibles (au moins 3 par variante)

**X**
1. Contenu qui bouge sous le doigt : Fil trié par état + temps réel + dépli en place. Quand un élément change de section (relance réussie, machine qui revient), la ligne ouverte se déplace ; tap sur le mauvais bouton (Pause d'une autre machine). Preuve : `m-E7.png` montre un ordre de machines différent de `m-E1.png`.
2. Page infinie : rien n'empêche 3 lignes dépliées (`m-E5.png` en montre 2), chacune de 1 à 3 écrans ; le retour en haut et la reprise de lecture deviennent pénibles sur iPhone.
3. Fusion Accueil + Tâches dans « Fil » avec un filtre « Afficher » : si le filtre reste sur « Échecs » ou « Toutes », l'écran d'ouverture n'est plus le même et le verdict perd son contexte.
4. Liens profonds, notifications et bouton retour d'iOS n'ont pas de cible stable (pas d'URL de détail dessinée).

**Y**
1. Accueil saturé de boutons à l'échelle (§2.4) : 8 « Mettre en pause » identiques empilés ; sur une machine libre, pas de confirmation (règle §5) : une mise en pause accidentelle passe inaperçue.
2. Feuilles empilées : depuis la feuille d'une tâche, « Fiche de MSI » ouvre une feuille sur une feuille ; le geste de fermeture et le retour deviennent ambigus ; défilement interne d'une feuille au-dessus d'une page qui défile (§9.3).
3. Absence de section Machines : la gestion (ajout, mises à jour, révoquées) éclate entre l'accueil et Plus ; sur PC, la colonne machines disparaît dès qu'un panneau de tâche s'ouvre (`d-E2.png`).
4. Version dans « En cours » : une décision à risque élevé présentée comme un travail qui avance.

**Z**
1. L'objet d'un échec change de parent : la tâche échouée est sous cloud-ovh-1 ; après « Relancer ailleurs », elle saute sous MSI ou dans la file. Le modèle « une tâche appartient à une machine » est faux pour une file d'attente partagée.
2. Problèmes dispersés à l'échelle (§2.4) : le badge dit 6, l'œil doit parcourir 8 blocs pour les trouver.
3. Effet caché « sera reprise » : relancer sur Portable Aubin annule une pause volontaire.
4. Profondeur de pile sur iPhone (Accueil › machine › tâche › journal) : le fil d'Ariane aide sur PC, mais sur iPhone seul « < Accueil » est affiché.

---

## 5. Ce que chaque variante fait moins bien que la baseline

- **Toutes** : la baseline montre d'un coup d'œil processeur, mémoire, disque de chaque machine (`m-dark-01-accueil.png`, `d-dark-09-machines.png`, tableau avec GPU, charge, échecs 24 h). Les trois variantes cachent ces jauges derrière un tap (choix assumé par §3.1, mais c'est une perte pour qui surveille une surchauffe ou un disque plein). L'activité récente disparaît de l'accueil PC (baseline `d-dark-01-accueil.png`, colonne droite). La baseline donne aussi les 19 pages en 1 clic sur PC ; les variantes en mettent certaines à 2 (Atelier).
- **X** : la baseline a un vrai détail de tâche à onglets (`d-01-tache-tiroir.png` : Résumé, Métriques, Journal, Configuration, lien copiable) ; X le remplace par un dépli sans Configuration visible. La baseline a « Activer le mode canari » et 12 actions machine ; X n'en montre que Renommer, ⋯ et la zone dangereuse.
- **Y** : la feuille de tâche perd les onglets Configuration et Métriques du tiroir ; la page Machines (filtres Toutes / Favoris / En ligne / Occupées / Hors ligne, `m-dark-09-machines.png`) disparaît ; sur PC, la navigation en haut cache les pages de Plus derrière un clic de plus que la barre latérale actuelle.
- **Z** : la baseline regroupe les problèmes dans un bloc « Alertes » (`d-dark-01-accueil.png`) ; Z les disperse dans l'arbre. Les filtres de la page Machines disparaissent aussi.

---

## 6. Verdict

**Variante à retenir : Y**, sous conditions. C'est elle qui tient le mieux les budgets sur iPhone (9 à 10 actions sur T1 à T6 contre 12 pour X et Z), qui met l'action primaire là où le problème est signalé, qui garde la courbe d'entraînement visible dès l'accueil, qui nomme les joueurs (« Professeur meilleur ») et qui est la seule à rendre atteignables Classement, Courbes et Carnet (`m-E5.png`, `d-E5.png`). Elle n'est pas prête telle quelle : sans section Machines et sans détail à onglets, elle ne porte pas toute l'application.

Écart avec Z faible (74 contre 71) : Z est meilleure en structure de détail et sur PC, moins bonne sur l'écran d'ouverture, qui est la raison d'être de la refonte. X est la plus faible pour porter les 19 pages (pas de détail, trois vues de Résultats perdues, version cachée).

### Greffes à faire sur Y

De **Z** :
1. Le **détail à onglets** pour la tâche (Résumé, Métriques, Journal, Configuration) et pour la machine (Résumé, Performances, Journal, Mises à jour), avec l'en-tête ☆ / lien / ⋯ et la ligne « Identifiant · Copier » (`d-E1.png`, `d-E4.png`). Sur iPhone : feuille pleine hauteur avec URL propre (`#/taches/<id>`), un seul défilement.
2. Le **PC en 3 volets** (rail avec le second niveau de Plus, liste qui reste visible, détail) à la place de la navigation en haut de Y (`d-E1.png` de Z) : il règle aussi l'incohérence panneau / dépli de Y.
3. Les **objets liés** : « Expérience it5 » en tête de tâche (accès à la fiche d'expérience et à sa priorité), bloc « Bloque aussi · 3 évals en file », « Liée à » (`m-E2.png`, `d-E1.png`), et la raison d'attente dans la ligne de file : « 3 en file · attendent le moteur réparé ».
4. Dans la fiche machine : « Journal de MSI » avec les 2 derniers événements, « Résultats produits ici », « Démarrage automatique », « Mode et performances », zone dangereuse en boutons à contour de 44 px (`m-E4.png`).
5. La mini-barre sous chaque pourcentage d'évaluation dans Résultats (`m-E5-ecran.png`).

De **X** :
1. Une **section Machines** propre (voir barre d'onglets ci-dessous), avec en tête « Ajouter un ordinateur », le groupe « À mettre à jour · 2 machines · Mettre à jour » (`m-E4.png`, `d-E4.png`) et « Révoquées » en fin de liste.
2. La **recherche qui propose des actions** (« Mettre MSI en pause · Machine occupée, confirmation demandée », `m-E6b.png`) et le champ de recherche visible en tête sur iPhone.
3. Sur PC, les **colonnes alignées** des listes (état / nom / machine / avancement / action, `d-E1.png`) pour la liste Tâches et la liste Machines.
4. « Créer une évaluation » en tête de Résultats (`m-E5.png`).

À ne **pas** greffer : le dépli sur place de X (contenu instable en direct), l'arbre de Z pour l'écran d'ouverture (problèmes dispersés).

### À corriger absolument avant le prototype haute fidélité

1. **Plafonner À traiter à 3** éléments + « N autres », chaque élément à 1 bouton primaire visible sur iPhone (Relancer, Voir la machine, Approuver), le reste dans « ⋯ » ; « Classer » visible dans la ligne sur PC.
2. **Dessiner les écrans manquants** : liste Tâches (regroupements `?g=`, 25 en file, favoris, « Créer une tâche » avec valeurs en grisé), ajout d'ordinateur en 2 étapes, les 7 états §7 pour Accueil, suivi de tâche et fiche machine (dont « la relance a échoué », hors ligne, lecture seule grisée), thème sombre.
3. **Confirmation d'approbation complète** : empreinte, date, signature, résultat de l'essai, conséquence (« toutes les machines l'exécuteront à leur prochaine tâche, à la place de d4865a22 », bonne formule de Y `d-E6.png`).
4. Un seul modèle de détail par plateforme ; zone dangereuse en boutons de 44 px, en fin de fiche ; chevron sur toute ligne qui s'ouvre.
5. Relance : machines en pause grisées avec leur raison (pas de reprise implicite) ; option « Première machine disponible » conservée.
6. Vocabulaire : « Mettre en pause » partout, « En essai » ou « À approuver » (jamais les deux), difficultés en français, accents (« Éval »), noms des joueurs au lieu de A et B, intervalle de confiance sur les évaluations.
7. Ne jamais réordonner une liste pendant qu'un élément est ouvert ou qu'un tap est en cours (mise à jour différée de l'ordre, valeurs mises à jour en place).

### Barre d'onglets iPhone : 5 entrées

**Accueil, Tâches, Machines, Résultats, Plus.** Raisons : 4 entrées obligent à sacrifier soit les tâches (X les noie dans un filtre du Fil), soit les machines (Y et Z les laissent sur l'accueil, qui ne tient plus à 8 machines, et éclatent leur gestion entre l'accueil et Plus). Cinq onglets est le maximum iOS standard, la contrainte §9.5 l'autorise, et la section Machines a des actions propres et fréquentes (pause hebdomadaire, ajout mensuel, mises à jour). L'accueil garde une ligne par machine (état + action), la section Machines porte la gestion.

### La version à approuver dans « à traiter » : oui, avec une règle

Compter la version **quand elle attend une décision** : état « À approuver », ou « En essai » dont l'essai a produit un résultat (au moins une tâche terminée sur la machine en essai). Tant que l'essai tourne sans résultat, elle reste dans « En cours » et ne compte pas. Raisons : l'architecture §3.2 l'inclut déjà, C2 exige un compteur unique, et c'est l'action la plus risquée de l'application (T6, risque élevé) ; la laisser hors compteur, comme les trois variantes, fait dire « Tout tourne » à un écran qui attend une décision. Elle se range en dernier (moins urgente qu'un échec) et accepte « Reporter ».

### Conclusion

Y mérite d'être prototypée, **à condition** d'intégrer les greffes ci-dessus (détail à onglets et PC en 3 volets de Z, section Machines et recherche d'actions de X) et les 7 corrections. Sans la section Machines et le détail à onglets, elle ne porte pas les 19 pages de la matrice §4.2 et serait une régression sur le tiroir de tâche actuel.
