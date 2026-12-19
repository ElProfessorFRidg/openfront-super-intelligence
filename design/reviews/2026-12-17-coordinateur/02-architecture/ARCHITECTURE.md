# Architecture de l'expérience : console du coordinateur OpenFront SI

Date : 17 déc. 2026 · Rôle : ui-ux-architect · Gate G1.
Entrées : `01-audit/AUDIT.md` (constats U01 à U45, parcours T1 à T6), `00-baseline/INVENTAIRE.md` (19 routes, actions, préférences, contrat de tests), `01-audit/REFERENCES.md`, `03-concepts/CONTENU.md` (jeu de données commun).
Ce document fixe le **quoi** (tâches, données, arbre, actions, textes, états, contraintes). Il ne fixe **aucune** disposition : liste ou cartes, maître-détail ou pile d'écrans, barre latérale ou en-tête, tout cela reste aux trois concepteurs.
Vérifié dans le code pour ce document : `planner.py:847-870` (« Relancer » sur une tâche échouée la remet en file avec ses tentatives remises à zéro, sans créer de copie), `realtime.py:182-215` (calcul des alertes), `live.js:45-47` (report local), `server.py:438` (`releases_url` disponible pour un lien de téléchargement).

---

## 1. Objectif principal et critères de succès

**Objectif** : en ouvrant l'app sur iPhone, Aubin sait en une seconde si tout tourne, et chaque problème se traite depuis l'endroit où il est signalé. Les fonctions rares restent atteignables en 2 niveaux au plus, ou par la recherche.

Critères vérifiables (iPhone 390 × 844, Safari, PWA installée, connecté) :
- **C1** Le verdict (« Tout tourne » ou « 2 à traiter ») et le premier élément à traiter sont visibles sans défilement, au-dessus de y = 600 px.
- **C2** Un compteur « à traiter » unique : la même valeur partout (verdict, badge d'onglet, notifications). Traiter un élément le retire partout en moins de 2 s.
- **C3** Toute page actuelle est atteignable sur iPhone en 3 taps maximum depuis l'accueil, ou par la recherche visible dans l'en-tête.
- **C4** Aucun identifiant brut (`t_…`, `w_…`, `exp_…`) comme texte principal, aucun type d'événement technique (`worker_offline`), aucun « (s) », aucun « n/d ».
- **C5** Zéro défilement horizontal de page à 390 px sur les 19 contenus actuels (`scrollWidth <= innerWidth`).
- **C6** Toute action sensible (approuver ou révoquer une version, révoquer une machine ou un jeton, annuler une tâche, arrêter un worker, ménage du stockage, pilotage automatique) passe par une confirmation qui nomme l'objet et la conséquence, partout où l'action existe.
- **C7** Prose d'aide visible par défaut sur les pages des sections Accueil, Tâches, Machines, Résultats : moins de 300 caractères au total (12 600 aujourd'hui, mesure de l'audit).

### Budget d'interactions (depuis l'app ouverte et connectée)

Un « tap » compte chaque appui, confirmation comprise. Les étapes de confirmation qui protègent une opération sensible ne sont pas réduites.

| Tâche | iPhone aujourd'hui | iPhone cible | PC aujourd'hui | PC cible |
|---|---|---|---|---|
| T1 Voir si tout tourne | 0 tap, 2,4 écrans de défilement | **0 tap, 0 défilement** | 0 clic | 0 clic |
| T2 Lire la cause d'un échec | 3 taps (+1 si journal, message tronqué) | **1 tap** (cause en entier à l'ouverture) | 3 clics | 1 clic |
| T2 Relancer la tâche échouée | ≈ 7 taps + 2 à 3 pour « acquitter » ailleurs | **2 taps**, l'alerte disparaît d'elle-même | ≈ 7 + 2 | 2 clics (1 si action dans la ligne) |
| T2 Relancer sur une autre machine | non mesuré séparément (≈ 7) | **4 taps** (ouvrir, Relancer ailleurs, garder la machine proposée, valider) | ≈ 7 | 4 clics |
| T3 Voir l'entraînement en cours | 5 taps, 3 écrans, une impasse | **1 tap** (progression, fin estimée et courbe visibles sans défiler) | 5 clics | 1 clic |
| T3 Résultat d'une éval terminée | 5 taps, page absente de la barre | **2 taps** (onglet Résultats, ligne) | 3 clics | 2 clics |
| T4 Pause ou reprise d'une machine | 4 taps + 1 défilement (3 depuis l'accueil) | **2 taps** sur une machine libre, **3** si occupée (confirmation gardée) | 4 clics + défilement | 2 ou 3 clics |
| T5 Ajouter un ordinateur | 4 taps + 1 saisie, aucun pont vers le PC | **3 taps, 0 saisie** (nom proposé en grisé), puis un geste d'envoi vers le PC | 4 clics + saisie | 3 clics |
| T6 Approuver une version | 3 taps + défilement horizontal, **sans confirmation** | **3 taps** (élément à traiter, Approuver, confirmer) : la confirmation est ajoutée, pas retirée | 2 clics sans confirmation | 3 clics avec confirmation |
| Reconnexion PWA | coller un jeton de 28 caractères + 1 tap | voir §8, décision du propriétaire | idem | idem |

---

## 2. Carte des tâches

Format : objectif | fréquence / risque | parcours actuel | parcours cible | actions avant → après | critère de succès.

| Tâche | Fréquence / risque | Parcours actuel | Parcours cible | Actions | Succès |
|---|---|---|---|---|---|
| **T1** Savoir si tout tourne | Plusieurs fois par jour / nul | Accueil : 5 tuiles KPI au même poids, alertes à 1 996 px (U15, U32) ; « En direct » contredit Pilotage (U11) | Accueil : verdict + fraîcheur, puis « À traiter », puis « En cours », puis une ligne par machine | 0 + 2,4 écrans → 0 + 0 | C1 ; état des machines identique sur toutes les vues |
| **T2** Comprendre et traiter un échec | 1 à 5 fois par semaine / faible | Alerte sans lien (U04) → Tâches › Échouées → ligne → Journal (tronqué, U22) → Relancer sur… (fenêtre « Attribuer », 4 PC « Hors ligne », U23) → puis acquitter dans Expériences ou Admin (U03) | Élément à traiter → détail de la tâche : cause en entier en tête, action primaire « Relancer » ; « Relancer ailleurs » propose la machine libre et compatible ; journal ouvert sur la première erreur | ≈ 9 → 2 | T2 ≤ 2 taps ; élément retiré de « À traiter » sans geste supplémentaire |
| **T3** Où en est l'entraînement ou l'éval, quel résultat | Quotidien / nul | Entraînements vide (U10) → Tâches › En cours → ligne → Métriques ; résultat d'éval dans Comparateur absent sur iPhone (U01) | Accueil › ligne « En cours » → suivi de la tâche (progression, fin estimée, métrique principale, courbe). Éval terminée : Résultats › Évaluations, verdict en une ligne avec intervalle | 5 → 1 ; 5 → 2 | Jamais « aucun entraînement » quand une tâche d'entraînement tourne |
| **T4** Pause / reprise d'une machine | Hebdomadaire / moyen si occupée (tâche remise en file) | Machines › défilement 1 124 px › « ⋯ » 28 px › 4e entrée sur 12 › confirmer (U19) | Machines › Pause visible sur la machine (ou fiche depuis l'accueil) › confirmation seulement si une tâche tourne, avec son nom et son avancement | 4 + défil. → 2 ou 3 | Pause et Reprendre jamais dans un menu |
| **T5** Ajouter un ordinateur | Mensuel / moyen (crée un jeton d'accès) | Machines › Ajouter › nom (zoom iOS) › Créer › Copier le code (copié sur le téléphone, pas sur le PC) (U30) | Machines › Ajouter un ordinateur › nom proposé « Ordinateur 5 » en grisé › Créer le code › Envoyer au PC (feuille de partage iOS) ou Copier ; lien de téléchargement d'OFSI-Setup si `releases_url` est renseigné | 4 + saisie → 3 + 0 | La nouvelle machine apparaît « En ligne » dans la liste sans recharger |
| **T6** Approuver une version | Mensuel / élevé (toutes les machines l'exécutent) | Admin › Versions › défilement horizontal › Approuver, sans confirmation sur la page Versions (U05) | Élément à traiter « Version ea67dc90 à approuver » → détail : empreinte, date, signature, résultat de l'essai sur 1 machine → Approuver → confirmation nommant la version | 3 → 3 (confirmation ajoutée) | Un seul endroit implémente l'approbation ; confirmation partout |
| Comparer deux modèles | Hebdomadaire / nul | Comparateur › 7 onglets, absent de la barre mobile | Résultats › Duels : verdict « A meilleur » + chiffres, puis détail | 3+ → 2 | Verdict lisible sans défilement |
| Regarder un replay | Rare / nul | Parties (absent sur iPhone, filtre cassé U06) | Résultats › Parties › partie → replay plein écran | ≥ 3 → 3 | Contrôles ≥ 44 px |
| Lancer une tâche | Hebdomadaire / faible | Tâches › Créer (10 champs à plat, U29) | Tâches › Créer une tâche : préréglage, dernière valeur en grisé, avancés repliés ; aussi depuis une machine et depuis un modèle (« Évaluer ») | 2 + saisies → 2 + 0 si défauts acceptés | Aucun champ vide dont la valeur est connue |
| Fouiller les journaux | Rare / nul | Journaux illisibles sur iPhone (U08) | Plus › Journaux (liste d'événements, détail au tap) ; onglet Journal filtré dans chaque tâche et machine | 1 → 2 | Une ligne par événement lisible à 390 px |
| Régler le pilotage automatique | Rare / élevé en mode automatique | Pilotage absent sur iPhone, `i` sans entrée | Plus › Pilotage automatique | ∞ → 2 | Mode visible en un mot |
| Jetons, révocations, stockage | Rare / élevé | Admin, 7 onglets dont 3 doublons (U45) | Plus › Accès et jetons ; Machines › Révoquées ; Plus › Stockage | 2 → 2 | Une seule implémentation par action |

---

## 3. Données prioritaires et vocabulaire unique

### 3.1 Ordre à l'ouverture (accueil)

1. **Verdict** : un mot et un nombre. « Tout tourne », ou « 2 à traiter ». Accompagné de la fraîcheur (« En direct », « Données de 18:12 », « Hors ligne »).
2. **À traiter** : les éléments, les plus graves d'abord ; chacun porte son objet nommé, son âge et son action primaire. Au-delà de 3, « 2 autres ».
3. **En cours** : une ligne par tâche active (nom, machine, avancement « 212/300 · 71 % », fin estimée « vers 18:47 »). Puis « 3 en file » en une ligne.
4. **Machines** : une ligne par machine, problèmes d'abord (hors ligne, en pause, à mettre à jour), avec le mot d'état et la tâche ou la raison (« Libre, aucune tâche compatible »).

Secondaire (1 tap) : 3 derniers résultats d'éval, version approuvée, activité récente. Détail à la demande : jauges processeur, mémoire, GPU, disque, matériel, versions d'agent, configuration de tâche, identifiants, journal complet.
Retiré de l'accueil : tuiles « Stockage 0 % » et « Réussies 5 depuis le début », bloc « Référence » (va dans Résultats › Classement), « Activité récente » complète (va dans Journaux). Stockage ne remonte que s'il dépasse 85 % (alerte serveur existante).

### 3.2 « À traiter » : une seule source de vérité

Un module client unique calcule la liste ; tout le reste la lit. Composition :
- **Tâches échouées** (24 h) : une entrée **par tâche**, tirée de `GET /api/v1/tasks?status=failed`, et non l'alerte serveur groupée « N tâche(s) échouée(s) » (qui reste 24 h même après relance). L'entrée disparaît dès que la tâche quitte l'état « Échouée » (Relancer la remet en file) ; Relancer acquitte aussi l'événement `task_failed` correspondant (`POST /api/v1/events/ack {seqs}`) pour garder le serveur propre.
- **Alertes serveur** de `GET /api/v1/alerts` hors `failed:*` : machine hors ligne, disque, mémoire, GPU inutilisé, stockage, tâches bloquées, publication, événements d'attention. Titres **recomposés côté client** à partir de la clé et du compte (le titre serveur contient « (s) » et le type brut, U25, U27).
- **Versions à approuver** : versions « En essai » ou « À approuver » lues dans l'état.
Interdits : liste d'interventions propre à une autre page (Expériences, Admin, Pilotage, Journaux). Les autres vues montrent l'état **sur l'objet** (une machine « Hors ligne » dans Machines, une tâche « Échouée » dans Tâches), sans bouton d'acquittement.

**Verbes** : un seul verbe pour clore, **« Classer »** ; un seul pour différer, **« Reporter »** (1 h ou 24 h). « Acquitter », « Marquer comme traité » et « Tout acquitter » disparaissent (« Tout classer » les remplace, avec confirmation, réservé à l'administrateur).
Effet de « Classer » : événement d'attention → `POST /api/v1/events/ack` (partagé entre appareils) ; alerte calculée (hors ligne, disque…) → classement local `ofsi-ack` indexé par clé **et** date de début, donc une nouvelle panne réapparaît. Limite assumée (API figée) : ce classement local n'est pas synchronisé entre iPhone et PC (question Q2).

### 3.3 Vocabulaire d'état (libellé exact, un seul par état, partout)

Machines (un seul calcul `pcState` partagé, une seule source : `online` du serveur ; la fraîcheur s'affiche à côté, jamais à la place) :

| Clé | Libellé | Complément affiché |
|---|---|---|
| busy | Occupée | nom de la tâche |
| partial | Occupée, 1 place libre | nombre de places libres |
| free | Libre | raison d'inactivité si connue (« aucune tâche compatible ») |
| paused | En pause | « depuis 14:02 » |
| stopping | Arrêt demandé | |
| offline | Hors ligne | « vue il y a 26 h » |
| (révoquée) | Révoquée | date |
| en ligne sans signal depuis plus de 90 s | état inchangé + « sans nouvelles depuis 3 min » | seuil unique, le même que Diagnostics |

Qualificatifs (jamais présentés comme un état) : « Moteur absent », « Installation du moteur », « Mise à jour 3.3 disponible », « Agent trop ancien ». Ils sont groupés quand plusieurs machines les partagent (« 2 machines à mettre à jour », U21). La fenêtre de relance n'affiche jamais « Hors ligne » pour une machine en ligne : elle donne la raison d'incompatibilité du serveur (« moteur absent »).

Tâches (les clés API ne changent pas) : running **En cours** · leased **Démarrage** (au lieu d'« Attribuée ») · suspending **Suspension…** · ready **En file** (au lieu de « Prête ») · waiting **En attente** · blocked **Bloquée** · suspended **Suspendue** · held **En pause** · succeeded **Réussie** · failed **Échouée** · cancelled **Annulée**.
Regroupements de la liste (clés `?g=` conservées) : `follow` **À suivre** (défaut) · `running` **En cours** · `ready` **En file** · `failed` **Échecs** · `done` **Terminées** · `fav` **Favoris** · `all` **Toutes**.
Versions : approved **Approuvée** · canary **En essai** (« canari » disparaît de l'interface) · pending **À approuver** · revoked **Révoquée**.
Expériences : **En cours**, **En pause**, **Terminée**, **Annulée**.
Pilotage : off **Arrêté** · dry **Propose seulement** · auto **Automatique** (valeurs de `#pmode` inchangées).
Fraîcheur (`#fresh`) : **En direct** · **Mise à jour toutes les 5 s** (mode secours) · **Données de 18:12** (plus de 25 s) · **Hors ligne**.
Métriques : un seul libellé par métrique, celui de `METRIC_FR` (« Taux de victoire », jamais « winrate », U43).

---

## 4. Arbre d'information : sections et matrice des 19 pages

### 4.1 Cinq sections par intention

| Section (libellé d'onglet) | Intention | Contenu |
|---|---|---|
| **Accueil** | « Ça tourne ? Qu'est-ce que je dois faire ? » | verdict, À traiter, En cours, machines en une ligne |
| **Tâches** | « Lancer et suivre le travail » | liste par regroupement, suivi d'une tâche (résumé, métriques, journal, configuration), fiche d'expérience, création |
| **Machines** | « Gérer mes ordinateurs » | liste, fiche machine (état, tâche, performances, moteur, mises à jour, journal), ajout, révoquées |
| **Résultats** | « Juger les modèles » | Évaluations (défaut), Duels, Parties, Modèles ; vues secondaires : Classement, Courbes, Carnet |
| **Plus** | « Régler et administrer » | Versions du code, Pilotage automatique, Journaux, Stockage et publication, Accès et jetons, Diagnostics, Atelier (5 pages), Préférences, Se déconnecter |

iPhone : ces 5 entrées sont les seules de premier niveau (badge numérique uniquement sur Accueil = compteur « à traiter »). La recherche (palette actuelle) est **visible sur iPhone** dans l'en-tête de chaque section : elle couvre pages, machines, tâches, vues enregistrées et actions. PC : même arbre ; le second niveau de « Plus » peut être exposé directement (décision des concepteurs), Ctrl K et `g` + lettre conservés.
Raccourcis `g` (conservés ou réaffectés sans conflit) : a Accueil, t Tâches, m Machines, r Résultats (était Expériences), j Journaux, v Versions, i Pilotage, d Diagnostics, x Accès et jetons, p Parties, o Modèles, e (suivi de l'entraînement en cours). `g c` n'ouvre plus rien (conflit Comparateur/Campagnes supprimé) ; les touches `short` des extensions restent ignorées.
Pages d'extension : la place dans l'arbre est une table client clé → section ; toute clé d'extension inconnue atterrit dans Plus › Atelier, donc rien ne disparaît si le serveur en ajoute une.

### 4.2 Matrice des 19 pages

| # | Page (clé) | Décision | Destination | Raison |
|---|---|---|---|---|
| 1 | Accueil (`accueil`) | Remplacer | Accueil | Ordre §3.1 ; KPI sans décision retirés (U15, U32) |
| 2 | Entraînements (`entrainements`) | Fusionner | Tâches › suivi d'une tâche d'entraînement (courbes + matériel de la machine) | Impasse U10. La route reste : `#/entrainements` ouvre la tâche d'entraînement en cours, sinon Tâches filtrées sur le type ; `?t=` conservé |
| 3 | Tâches (`taches`) | Garder, recentrer | Tâches | Modèle de détail conservé (tiroir à onglets, audit §4) |
| 4 | Expériences (`experiences`) | Éclater | Interventions → À traiter ; Bloquées / en reprise → Tâches › En file ; barres par expérience → Tâches, regroupement « Par expérience » + fiche d'expérience (priorité, pause, annuler) ; Échecs définitifs → Tâches › Échecs ; verdicts → Résultats › Évaluations | Doublon de 4 autres pages (U03) |
| 5 | Comparateur (`comparateur`) | Fusionner | Résultats : Évaluations (`evals`), Duels (`paired`), Parties évaluées dans Parties (`games`), Classement (`league` + `pareto`), Courbes (`curves`), Carnet (`notes`) | 7 onglets ramenés à 4 vues exposées + 3 secondaires ; clés `data-t` réutilisables |
| 6 | Parties (`arene`) | Déplacer | Résultats › Parties (replay, décisions, tournois, direct) | Inaccessible sur iPhone (U01) |
| 7 | Modèles (`modeles`) | Fusionner avec 8 | Résultats › Modèles : une liste d'artefacts, filtre par type (checkpoints par défaut) | `ckpt_latest.pt` listé 3 fois (audit §5) |
| 8 | Données (`donnees`) | Éclater | Artefacts → Résultats › Modèles (filtre « Jeux de données », « Traces ») ; Stockage et Stockage privé → Plus › Stockage | Stockage présent sur 4 pages |
| 9 | Machines (`machines`) | Garder, recentrer | Machines | Une seule vue par machine au lieu de 6 (U20) ; agents des machines de Versions et « pourquoi inactive » de Pilotage rejoignent la fiche |
| 10 | Journaux (`journaux`) | Reléguer | Plus › Journaux ; onglet Journal filtré dans la tâche et la machine ; `/` sur PC | Usage rare, illisible sur mobile (U08) |
| 11 | Versions (`versions`) | Déplacer | Plus › Versions du code ; approbation aussi depuis À traiter ; « Agents des machines » → Machines › mises à jour | Deux implémentations divergentes (U05) |
| 12 | Pilotage (`pilotage`) | Reléguer, alléger | Plus › Pilotage automatique (mode, pause, observer, propositions, décisions + « Décisions d'attribution » de l'Admin, reste à calculer) ; Incidents → À traiter ; « Pourquoi chaque machine est (in)active » → raison sur la ligne machine ; stockage → Plus › Stockage | Rare, mais réglage à risque |
| 13 | Campagnes (`campagnes`, ext) | Reléguer | Plus › Atelier | Outil de session Claude (U31) |
| 14 | Calcul (`calcul`, ext) | Reléguer | Plus › Atelier ; mesures par machine visibles aussi dans la fiche machine › Performances | Simulateur d'ETA = outil interne |
| 15 | Suivi (`suivi`, ext) | Reléguer | Plus › Atelier › Suivi du projet | Lots, ADR : documentation projet |
| 16 | Studio (`studio`, ext) | Reléguer | Plus › Atelier | Registre doublon de Modèles |
| 17 | Stratégie (`strategie`, ext) | Reléguer | Plus › Atelier | Plan d'ablation, chemins de fichiers |
| 18 | Diagnostics (`diagnostics`) | Reléguer | Plus › Diagnostics ; atteint aussi en touchant l'indicateur de fraîcheur | Utile en cas de doute seulement |
| 19 | Administration (`admin`) | Éclater, supprimer la page | Interventions → À traiter ; Jetons d'enrôlement → Plus › Accès et jetons (et Machines › Ajouter) ; Machines révoquées → Machines (section « Révoquées » en fin de liste) ; Versions → Plus › Versions ; Expériences → fiche d'expérience ; Stockage & publication → Plus › Stockage ; Décisions d'attribution → Pilotage | Fourre-tout créé par U01 (U45) ; `#/admin` redirige vers Plus |

Toutes les anciennes routes `#/<clé>` restent valides (redirection vers leur nouvelle place) : liens profonds et vues enregistrées `ofsi-views` continuent de marcher.

### 4.3 Ruptures de tests imposées par cette architecture

Évitables (à préserver par l'implémentation, coût nul) : `#tabbar`, `#fresh` et son texte « ● En direct », `#nt` (Créer une tâche), `#grp [data-g]`, `.drawer` et `[data-tab=metrics]`, `#lr #lq #lgf #lc`, `.pal input` (la palette existe aussi sur iPhone), `.chk`, `#mb`, `#db`, `#vb`, `#pmode` (valeurs `dry`/`off`), ids de l'arène (`#tl #av #at #rps #rpp #rzi #arows #atn`), `#ct [data-t=…]` et `#cv` (garder ces ids pour la vue Résultats), `.pc [data-act=fav]`, `.pc [data-act=pc-menu]` (sur le bouton « Autres actions »), `#rn input[name=name]`, `#au`, chaînes `entrainements: ['Entraînements'` et `experiences: ['Expériences'` dans la table `PAGES` (`test_training_view.py`, garder les clés comme routes de redirection), marqueurs de source d'`arena.js`.
**Imposées** (le test doit être réécrit) :
1. Admin › onglets `#at button`, `#at [data-t=experiments]`, `#av [data-do=ack1]`, `#av [data-do=eprio]`, `#ep` : la page Admin disparaît ; le test devra classer un élément dans À traiter et changer la priorité dans la fiche d'expérience (assertions `attention ack1`, `experiment priority`).
2. `#pw tr:has(.nm)` (« pilot workers rows ») : la section « Pourquoi chaque machine… » quitte Pilotage pour la ligne machine.
3. Accueil `.pc` compté à 1 : si les lignes machines de l'accueil ne portent plus la classe `.pc`, le compte change (évitable si la classe est gardée).
4. Libellé « Renommer… » et « Activer le mode canari » attendus en texte : « Activer le mode canari » devient « Recevoir les versions en essai » (assertion `machine canary`).
5. `tr.rw` dans Tâches : imposée seulement si un concept remplace le tableau aussi sur PC ; sur iPhone la liste n'est plus un tableau (le test tourne-t-il en 390 px pour ces assertions : à vérifier).
6. Libellés de statut « Attribuée » et « Prête » s'ils sont lus par un test (non trouvés dans l'inventaire).
Préexistant : `.pc [data-rt-state]` n'existe pas dans le code (INVENTAIRE §6.3) ; à régler pendant l'implémentation, pas à cause de l'architecture.

---

## 5. Inventaire des actions

Une action primaire par contexte, en gras. « Zone dangereuse » = groupe séparé en fin de menu ou de fiche, libellé en rouge, toujours confirmé. Les boutons de fermeture des confirmations disent **« Garder »** ou **« Fermer »**, jamais « Annuler » (qui est aussi une action sur les tâches et campagnes).

| Action | Contexte | Fréq. | Risque | Placement cible | Composant | États | Accessibilité | Raison |
|---|---|---|---|---|---|---|---|---|
| Ouvrir l'élément à traiter | ligne À traiter | quotidienne | nul | ligne entière | lien | appuyé, lu | lien nommé par le titre | U04 |
| **Relancer** | tâche échouée | hebdo | faible | primaire du détail ; aussi dans la ligne À traiter sur PC | bouton principal | envoi (désactivé, anti double tap), succès (état « En file »), erreur en ligne | verbe seul + objet en titre | `control placement` remet la même tâche en file |
| Relancer ailleurs | tâche échouée ou en file | mensuelle | faible | menu « Autres actions » du détail | feuille : machines compatibles, la libre présélectionnée, incompatibles grisées avec leur raison | aucune compatible → raison affichée | liste de choix radio | U11, U23 |
| **Relancer une copie** | tâche réussie ou annulée | rare | faible | primaire du détail terminé | bouton | idem | | le serveur refuse `placement` sur une tâche terminée |
| Suspendre | tâche en cours | rare | moyen | menu du détail | confirmation : « La tâche s'arrête à son prochain point de reprise » | | | progression interrompue |
| Annuler la tâche | tâche active ou en file | rare | élevé | zone dangereuse du détail | confirmation nommant la tâche | | | irréversible |
| Changer la priorité | tâche en file, expérience | rare | faible | menu du détail / fiche d'expérience | feuille, valeur actuelle préremplie | | champ numérique 16 px | |
| Changer la version du code | tâche non terminée | rare | moyen | menu du détail | feuille, version actuelle préremplie, raison facultative | masquée sur tâche réussie (test) | | |
| Créer une tâche | Tâches ; fiche machine ; modèle (« Évaluer ») ; recherche | hebdo | faible | en tête de Tâches (`#nt`) | feuille plein écran : préréglage, dernières valeurs en grisé, réglages avancés repliés, vérification des machines automatique | « Créer en pause » si demandé | champs ≥ 16 px | U29 |
| Favori | ligne et détail tâche / machine | hebdo | nul | près du nom | bouton étoile à bascule | `aria-pressed` | nom « Favori » | conservé |
| Copier le lien | détail tâche, machine, vue | rare | nul | menu | | toast « Lien copié » | | conservé |
| **Mettre en pause** / **Reprendre** | machine | hebdo | moyen si occupée | visible sur la ligne machine et primaire de la fiche | bouton à bascule | confirmation **seulement si occupée** (nom et avancement de la tâche remise en file) | libellé change avec l'état | U19 |
| Redémarrer le worker | fiche machine | rare | moyen | menu « Autres actions » | confirmation | masqué si hors ligne | | |
| Démarrage automatique (activer, désactiver, annuler la demande) | fiche machine | rare | faible | section de la fiche | interrupteur + confirmation | « demandé » en attente | | conservé |
| Renommer | fiche machine | rare | nul | appui sur le nom ou menu | feuille, nom actuel prérempli comme valeur | | | test `#rn` |
| Mode et performances | fiche › Performances | rare | faible | section de la fiche | feuille | demande en attente annulable | | |
| Console à distance | fiche machine | rare | élevé | menu | feuille avec code PIN | désactivée si agent trop ancien (mot court) | | exécution de code |
| Installer / réparer le moteur | fiche machine, ligne « Moteur absent » | rare | moyen | près de l'état du moteur | bouton + confirmation, suivi de l'installation | en cours, échec avec dernière ligne du journal | | près de l'objet |
| Mettre à jour le worker | Machines (groupe « 2 à mettre à jour ») et fiche | mensuelle | faible | près du qualificatif | bouton ; « Mise à jour automatique » en interrupteur | | | U21 |
| Recevoir les versions en essai | fiche machine | rare | moyen | menu | confirmation | | | « canari » retiré |
| Arrêter le worker | fiche machine | rare | élevé | zone dangereuse | confirmation avec conséquence | | | |
| Révoquer la machine | fiche machine | très rare | élevé | zone dangereuse | confirmation : « MSI ne pourra plus se connecter. Réversible dans Machines › Révoquées » ; bouton « Révoquer MSI » | | | réversible, pas de saisie exigée |
| Réautoriser | Machines › Révoquées ; Accès et jetons | rare | moyen | sur la ligne | bouton (+ confirmation si des machines suivent) | | | conservé |
| **Ajouter un ordinateur** | Machines ; recherche ; Accès et jetons | mensuelle | moyen | en tête de Machines | feuille en 2 étapes : nom proposé en grisé, puis code + « Envoyer au PC » (partage iOS) / « Copier » + lien OFSI-Setup si `releases_url` | lecture seule : grisé + « Lecture seule » | | U30 |
| Révoquer un jeton | Plus › Accès et jetons | rare | élevé | zone dangereuse de la ligne | double confirmation actuelle conservée (jeton, puis ses N machines) | | | conservé |
| **Approuver la version** | À traiter ; Plus › Versions | mensuelle | élevé | primaire du détail de version | confirmation : empreinte, date, signature, résultat de l'essai ; bouton « Approuver ea67dc90 » | envoi, succès, erreur | | U05 |
| Mettre en essai | détail de version | rare | moyen | menu | confirmation | | | |
| Révoquer la version | détail de version | rare | très élevé | zone dangereuse | confirmation ; si c'est la seule approuvée : « Plus aucune version approuvée : les machines s'arrêteront de calculer » | | | U05 |
| **Classer** | élément À traiter | quotidienne | faible | dans la ligne et en pied de détail | bouton ; balayage en complément seulement, jamais seul | disparaît partout | équivalent bouton du geste | §3.2 |
| Reporter 1 h / 24 h | élément À traiter | hebdo | nul | menu de l'élément | 2 choix | « reporté jusqu'à 19:10 » | | conservé |
| Tout classer | en-tête À traiter | rare | moyen | menu | confirmation | admin seulement (bug actuel corrigé) | | |
| Épingler / Désépingler | artefact | rare | faible (désépinglé = supprimable par le ménage) | détail artefact et ligne | interrupteur | | | |
| Télécharger | artefact | rare | nul | détail | bouton avec taille (« Télécharger · 48 Mo ») | progression | | |
| Évaluer ce modèle | artefact checkpoint | rare | faible | primaire du détail | ouvre Créer une tâche prérempli | | | |
| Lancer le ménage / Publier maintenant | Plus › Stockage | rare | élevé / faible | section Stockage | bouton + confirmation (ménage) | | | |
| Mode du pilotage | Plus › Pilotage | rare | élevé vers « Automatique » | en tête | sélecteur 3 choix + confirmation vers Automatique | désactivé en lecture seule avec mot | | conservé |
| Pause du pilotage, Observer maintenant, Annuler une décision | Pilotage | rare | moyen | près de l'objet | boutons | | | conservé |
| Expérience : pause, reprise, annuler | fiche d'expérience | rare | moyen / élevé | primaire pause/reprise ; annuler en zone dangereuse | | | | ex-Admin |
| Filtrer, pause du direct, plus ancien, exporter, lien de la vue | Journaux | rare | nul | barre d'outils de la page | segments niveau + recherche ; reste en menu | | | conservé |
| Exports CSV / PNG / SVG / rapports | Résultats | rare | nul | menu « Exporter » de chaque vue | menu | | | conservé |
| Ajouter une note | Résultats (duel, éval) | rare | nul | pied du détail | feuille | | | carnet conservé |
| Replay : lecture, vitesse, zoom, direct, tournoi | Résultats › Parties | rare | nul | sur le lecteur | contrôles ≥ 44 px | | libellés accessibles | |
| Thème | Plus › Préférences ; recherche | rare | nul | Préférences | segments Système / Clair / Sombre | | | U37 |
| Notifications | Plus › Préférences | rare | nul | Préférences | interrupteur | « Bloquées dans les réglages d'iOS » si refus | | conservé |
| Vues enregistrées | recherche ; Préférences | rare | nul | liste dans Préférences | ligne + supprimer | | | accessible sur iPhone |
| Installer l'application | Préférences | une fois | nul | si l'invite existe | ligne | | | conservé |
| Se déconnecter | Plus, dernière ligne, séparée | rare | moyen (jeton à recoller) | loin du thème | ligne + confirmation légère | | | U12 |
| Rechercher | en-tête de chaque section | quotidienne sur PC | nul | en-tête, iPhone compris | champ ou bouton loupe ; Ctrl K | | | U01 |

Atelier (Campagnes, Calcul, Suivi, Studio, Stratégie) : actions inchangées sur place, mais les boutons d'écriture sans `admin-only` relevés (INVENTAIRE §8 : Créer le tournoi, Ajouter la note, Transformer, Vérifier et importer, Lancer la campagne) passent en lecture seule désactivée comme les autres.

---

## 6. Politique de texte

**Supprimé** (par défaut) : paragraphes d'introduction de page et de section ; « Ce que fait cette tâche » en tête du tiroir (replié sous les métadonnées) ; légendes répétées des graphiques de Parties (3 fois) ; explications de la fenêtre de relance (2 paragraphes) ; consignes shell de Calcul ; « superviseur déterministe… » ; paragraphes de l'ajout d'ordinateur (6 lignes réduites à une phrase) ; textes de connexion sur la sécurité ; « Que faire : ouvrez la tâche puis ses journaux » (le lien le remplace).
**Devient un libellé ou une valeur** : « En pause, ne prend pas de nouvelle tâche » → état « En pause » ; « Moteur : inconnu (agent trop ancien…) » ×3 → qualificatif groupé « 3 machines à mettre à jour » ; « Télémétrie périmée » → « sans nouvelles depuis 3 min » ; « 1 tâche(s) échouée(s) (24 h) » → l'élément nommé ; légende de courbe → étiquette directe.
**Reste**, une phrase au plus, parce que l'écran ne peut pas le dire seul : la **raison d'un échec** (message d'erreur complet, retour à la ligne, et « Cause probable » du serveur) ; la **conséquence** dans chaque confirmation sensible (révocation, approbation, arrêt, annulation, ménage, pilotage automatique, pause d'une machine occupée) ; l'**étape à faire sur le PC** lors de l'ajout d'un ordinateur ; la **raison d'inactivité** d'une machine libre ; la raison d'une action désactivée (« Lecture seule », « Agent trop ancien »).

Règles de libellés :
- **Identifiants** : jamais en texte principal ; toujours le nom (machine, tâche, expérience). L'identifiant est une ligne « Identifiant » copiable dans le détail, en police fixe. Exception : l'empreinte courte d'une version (`ea67dc90`) est son nom.
- **Valeur inconnue** : jamais « n/d », « — » ou `{}`. On masque la ligne ; si l'absence est l'information, on l'écrit (« Moteur absent », « Jamais vue »).
- **Événements** : libellés de `labels.js` (`EVENTS`), complétés pour les types manquants ; un type inconnu s'affiche « Événement système » avec le type dans le détail. Jamais de JSON brut en liste.
- **Jargon remplacé** : canari → essai ; bail → attribution ; dry-run → « propose seulement » ; backoff → « nouvel essai dans 2 min » ; ETA → « fin estimée » ; shards → lots ; rollback → retour arrière ; winrate → taux de victoire. McNemar, SPRT et Pareto restent dans les vues secondaires de Résultats.
- **Pluriels** : fonction de pluriel, aucun « (s) ». Majuscule au premier mot seulement. Aucun tiret cadratin. Accents restaurés côté client quand la chaîne vient du client ; les chaînes serveur sans accents (Pilotage, Calcul, Stratégie, Suivi) restent une limite connue de l'API figée.
- **Dates** : heure « 18:10 » le jour même ; « il y a 30 min » sous 1 h ; « hier 16:10 » ; « 15 déc. » au-delà ; année seulement si différente. Durées « 1 h 30 », « 26 h », « 3 j ».
- **Nombres** : `fr-FR`, espace insécable avant `%` et les unités, virgule décimale (« 22,6/32 Go », « 0,33 »), milliers séparés (« 1 080 »). Taux de victoire en pourcentage entier avec intervalle quand il existe (« 70 % · 58 à 80 % ») ; graduations de graphiques arrondies (U43).

---

## 7. États par écran clé

| Écran | Premier chargement | Vide réel | Erreur | Hors ligne | Lecture seule | Données anciennes |
|---|---|---|---|---|---|---|
| Accueil | squelette aux dimensions finales du verdict et de 3 lignes ; jamais « Tout tourne » avant la première réponse | « Tout tourne » + « Rien à traiter » ; aucune machine : « Aucun ordinateur » + Ajouter un ordinateur | bannière globale, dernier état gardé | verdict depuis `ofsi-last` : « Hors ligne · données de 18:12 » en une ligne ; actions désactivées | actions grisées ; mention « Lecture seule » dans l'en-tête | « Données de 18:12 » ; le verdict ne dit jamais « Tout tourne » sur des données de plus de 2 min |
| Tâches (liste + suivi) | squelette de lignes | par regroupement : « Aucun échec », « Rien en file » ; création proposée si tout est vide | erreur en ligne + Réessayer ; un échec d'action garde la fiche ouverte | liste du cache si présente, sinon message ; Relancer désactivé | création et actions grisées, pas masquées (U38) | fraîcheur sur la progression |
| Suivi d'entraînement | courbe en squelette | « Pas encore de point mesuré » avant la 1re mise à jour | courbe indisponible, valeurs gardées | dernière valeur connue + heure | normal | « mise à jour il y a 3 min » à côté de l'avancement |
| Machines (liste + fiche) | squelette | « Aucun ordinateur » + Ajouter | erreur en ligne | état « inconnu depuis 18:12 », jamais l'état ancien présenté comme actuel | Pause, Ajouter grisés | « sans nouvelles depuis » par machine |
| Résultats | squelette | « Aucune évaluation terminée » + Créer une évaluation | erreur par vue | consultation du cache seulement | notes et exports permis selon serveur | date de chaque résultat |
| Versions | squelette | « Aucune version déposée » | erreur en ligne | lecture | Approuver grisé | |
| Journaux | squelette | « Aucun événement pour ces filtres » + réinitialiser | erreur + Réessayer | direct suspendu, « Plus ancien » désactivé | normal | « direct en pause » visible |
| Connexion | | | jeton refusé : message sous le champ, saisie conservée | « Hors ligne : connexion impossible » | rôle affiché après connexion | |
| Toute action | | | erreur du serveur affichée près du bouton, texte serveur traduit si connu | action désactivée, jamais mise en file silencieuse | désactivée + mot | |

Jeton expiré en cours de session : retour à la connexion avec l'écran courant mémorisé pour y revenir.

---

## 8. Personnalisation et persistance

| Clé | Décision |
|---|---|
| `ofsi-theme` | ajouter la valeur `system` et la prendre par défaut ; `dark` et `light` existants relus tels quels (aucune perte) |
| `ofsi-fav` | conservé ; les favoris remontent en tête de Machines et de Tâches ; filtre « Favoris » conservé |
| `ofsi-views` | conservé ; liste visible dans Plus › Préférences (aujourd'hui seulement dans la palette, donc invisible sur iPhone) ; anciens hash redirigés (§4.2) |
| `ofsi-ack` | schéma versionné : clé + date de début ; anciennes entrées relues comme des reports |
| `ofsi-notif`, `ofsi-notified` | conservés ; source = la liste « À traiter » unique |
| `ofsi-last` | conservé (verdict hors ligne) |
| Filtres dans l'URL | conservés (`?g=`, journaux) et étendus : vue de Résultats (`?v=evals`), filtre de Machines, type d'artefact |
| Dernières valeurs de création de tâche | nouvelle préférence locale, préremplie en grisé (règle du propriétaire) |

**Jeton dans la PWA** (U12). Aujourd'hui `sessionStorage` : iOS l'efface à chaque fermeture de la PWA, il faut recoller 28 caractères. Options, sans trancher :
1. **Statu quo** + `autocomplete="current-password"` et un identifiant fixe pour que le trousseau iCloud propose le jeton avec Face ID. Coût : 2 taps + Face ID par relance. Sécurité inchangée. Peut s'ajouter à toutes les autres options.
2. **« Rester connecté sur cet appareil »** (case décochée par défaut) : jeton en `localStorage`. Reconnexion à 0 tap. Risques : un script injecté (XSS) lit le jeton administrateur ; un iPhone déverrouillé donne un accès complet ; pas d'expiration côté client. Atténuations possibles côté interface seulement : proposer de stocker de préférence le jeton **lecture seule** et demander le jeton administrateur au moment d'une action sensible.
3. **Persistance chiffrée par passkey** (WebAuthn, extension PRF) : le jeton chiffré en local, déverrouillé par Face ID. Le plus sûr sans changer l'API, mais prise en charge Safari partielle et complexité réelle ; à prototyper avant de promettre.
4. **Cookie de session côté serveur** : écarté ici, il change l'API.

---

## 9. Contraintes pour les concepteurs et questions ouvertes

Contraintes vérifiables (sur capture et mesure, pas sur le DOM seul) :
1. Cibles tactiles ≥ 44 × 44 px sur iPhone, ≥ 8 px entre deux actions, y compris le favori et « Autres actions ».
2. Champs ≥ 16 px de police sur mobile, connexion comprise.
3. `scrollWidth <= innerWidth` à 390 px sur chaque vue, Atelier compris ; aucun bloc à défilement interne vertical imbriqué dans la page.
4. Verdict et premier élément à traiter au-dessus de y = 600 px à 390 × 844 (safe areas et barre d'onglets déduites).
5. Barre d'onglets iPhone : 5 entrées au plus, icône + mot, badge uniquement sur Accueil ; 5 icônes distinctes.
6. Recherche atteignable en 1 tap sur iPhone depuis chaque section.
7. Toute page actuelle à 3 taps au plus de l'accueil ; ancienne route = redirection.
8. Une action primaire par contexte ; Pause / Reprendre, Relancer et Approuver jamais seulement dans un menu ; destructrices en zone séparée, confirmées, jamais au survol seul.
9. État = forme + mot, jamais couleur seule ; contraste texte ≥ 4,5:1 (texte grisé compris) et contours de champs ≥ 3:1 dans les deux thèmes.
10. Aucun texte d'aide hors §6 « Reste » ; aucun identifiant brut ni « n/d » ; vocabulaire §3.3 mot pour mot.
11. Les 7 états du §7 dessinés pour Accueil, suivi de tâche et fiche machine au minimum.
12. Les concepts montrent le jeu de données `03-concepts/CONTENU.md` à 390 × 844 et 1280 × 800, thèmes clair et sombre, sans grille de tuiles KPI, sans cartes imbriquées.
13. Safe areas haut, bas, gauche, droite ; hauteurs en `dvh` ; état appuyé visible sur chaque contrôle.
14. Ids et classes de §4.3 « évitables » conservés, ou rupture listée dans le concept.

Questions ouvertes à la charge du propriétaire (le reste a un défaut dans ce document) :
- **Q1 Jeton** : quelle option du §8 (1 seule, 1 + 2, 1 + 3) ? Défaut sans réponse : option 1, qui ne baisse pas la sécurité.
- **Q2 Classement des alertes calculées** : un classement fait sur l'iPhone ne se voit pas sur le PC (API figée). Accepter cette limite, ou prévoir plus tard un petit ajout serveur ? Défaut : accepter, la plupart des éléments disparaissent d'eux-mêmes (relance, machine revenue).
- **Q3 Code d'ajout d'ordinateur** : l'envoyer au PC par la feuille de partage iOS (Messages, AirDrop, mail à soi-même) fait transiter un secret d'enrôlement par un service tiers. L'autoriser, ou s'en tenir à « Copier » et à l'affichage du code ? Défaut : proposer le partage, le code étant révocable dans Accès et jetons.
