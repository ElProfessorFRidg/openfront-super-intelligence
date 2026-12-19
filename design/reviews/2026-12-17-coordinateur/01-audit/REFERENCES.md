# Références et conventions pour la refonte du coordinateur

Date : 2026-12-17. Rôle : ui-reference.

Statut des sources :
- **[vérifié]** : page consultée en ligne le 2026-12-17 (WebFetch). Ce n'est pas une capture de l'interface elle-même, c'est sa documentation.
- **[connu, non vérifié]** : convention connue, non vérifiée en ligne (la page Apple n'a rien rendu, la page Tailscale testée était hors sujet, les autres produits n'ont pas été consultés).
- Aucune observation n'est tirée d'une capture d'écran. Rien n'est copié, tout est décrit.

Règles du propriétaire (elles priment sur toute convention) : pas de texte d'aide superflu, valeurs connues en grisé, mobile d'abord, pas de look IA, français sans tiret cadratin.

---

## 1. Produits examinés

### 1.1 Buildkite (pipelines, builds, agents)
URL : https://buildkite.com/docs/pipelines/dashboard-walkthrough (2026-12-17) [vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | La liste des pipelines montre, pour chacun, une icône de statut du dernier build et une mini-frise des 30 derniers builds. La hauteur d'une barre donne la durée, sa couleur donne le statut. | Oui. Une ligne de tâche ou de lignée de modèle gagne une frise de 10 à 30 dernières exécutions. On voit la tendance sans ouvrir. Sur mobile, 10 barres suffisent. |
| 2 | Indicateurs par pipeline : vitesse moyenne, fiabilité sur 30 jours (réussis contre échoués), nombre par semaine. | Oui, mais une seule valeur par ligne sur mobile (fiabilité, ou durée). Le reste va dans le détail. |
| 3 | Recherche en haut, raccourci `/` pour la focaliser. Filtres : actif ou archivé, par équipe, favoris épinglés en haut au survol. | Partiel. Recherche unique et épingles : oui. Équipes : non transférable, un seul utilisateur. `/` : bureau seulement. |
| 4 | La page d'un build liste tous ses jobs. Le bouton principal change selon l'état : « Retry failures » si des jobs échoués sont relançables, « Rebuild » si échec sans job relançable, « New build » sinon. | **Très transférable.** Une seule action principale, calculée d'après l'état (Relancer l'échec, Relancer tout, Nouvelle tâche). Pas une rangée de boutons identiques. |
| 5 | Chaque job affiche son code de sortie en pied, et dit si l'agent s'est arrêté ou si le job a été annulé. Le menu Filter filtre par branche, état, « mes builds ». | Oui. La cause de l'échec est attribuée sans ambiguïté : le code de la tâche, ou la machine qui s'est arrêtée. Filtre par état en segments. |

### 1.2 Weights & Biases (runs, workspace)
URL : non consultée. [connu, non vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | Le tableau des runs a le nom et l'état en tête, puis des colonnes de métriques choisies par l'utilisateur. Il se filtre et se trie. Un œil par ligne affiche ou masque la courbe du run. | Oui. Table de comparaison avec 3 ou 4 colonnes de métriques fixes, case de sélection pour superposer les courbes. |
| 2 | Le workspace est une grille de panneaux de courbes par métrique, avec les runs superposés, un lissage réglable et un survol qui montre les valeurs à un pas donné. | Partiel. Sur iPhone : une courbe par écran, pleine largeur, métrique choisie en segments. La grille est réservée au bureau. |
| 3 | Les rapports mêlent texte et graphiques figés pour une conclusion. | Non transférable : le propriétaire ne veut pas de texte. Mais une fiche de verdict d'expérience (valeur, intervalle, conclusion en une ligne) joue ce rôle. |
| 4 | L'application mobile est surtout un fil de runs avec statut et courbes simples. | Sert à confirmer que le mobile montre état, une courbe, et rien d'autre. |

### 1.3 GitHub Actions (file de jobs, runners)
URL : non consultée. [connu, non vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | La liste des exécutions : une ligne par exécution avec icône d'état (forme différente par état : coche, croix, cercle qui tourne, point), titre, branche, durée, date relative. | Oui. L'état est donné par la forme et le mot, pas par la couleur seule. |
| 2 | Le détail d'une exécution est un graphe de jobs, avec le journal dépliable par étape. Un échec ouvre l'étape fautive. | Oui : un journal qui s'ouvre directement sur la ligne en erreur. Sur mobile, liste verticale d'étapes, pas de graphe. |
| 3 | Les runners ont une page à part avec en ligne, occupé, hors ligne. | Oui, mais fusionné avec les machines (voir 4.3). |
| 4 | « Re-run failed jobs » est séparé de « Re-run all jobs ». | Même idée que Buildkite : l'action la moins destructive en premier. |

### 1.4 Linear (densité, triage, palette de commandes)
URL : non consultée. [connu, non vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | Une boîte de réception (Inbox) distincte des listes : chaque élément est à traiter, et se supprime d'un geste une fois fait. | **Très transférable.** Les alertes, les versions à approuver et les échecs forment une seule file « À traiter », avec compteur, qui se vide. |
| 2 | Palette de commandes ouverte par Ctrl ou Cmd + K : recherche floue, navigation et actions dans le même champ. | Oui sur bureau. C'est la réponse à 19 pages : on y va en tapant. Non sur iPhone (pas de clavier physique), remplacé par la recherche. |
| 3 | Densité : lignes de 32 à 40 px sur bureau, état en icône à gauche, titre, puis métadonnées grisées à droite. | Bureau : oui. Mobile : lignes de 56 à 64 px pour respecter les 44 pt. |
| 4 | Panneau de détail à droite d'une liste (maître-détail), sur mobile écran plein avec retour. | Oui, c'est le modèle des écrans 2 et 3 ci-dessous. |

### 1.5 Tailscale (admin, liste de machines)
URL : https://tailscale.com/kb/1324/machines consultée, hors sujet (traite des Grants). Rien de la page Machines n'est vérifié. [connu, non vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | Une table de machines : nom, adresse, système, version, dernière connexion. Un point vert marque « connectée ». Pour une machine hors ligne, l'heure de dernière connexion est affichée. | Oui. Hors ligne = « vue il y a 2 h », pas seulement un point gris. |
| 2 | Recherche et filtres par propriétaire, système, étiquette (tags). | Un parc de 2 à 6 machines : recherche inutile. Pas de filtres. |
| 3 | Menu « … » par ligne pour les actions (renommer, désactiver). | Sur mobile : actions dans le détail, ou feuille d'actions, pas de « … » de 20 px. |
| 4 | Alertes de mise à jour affichées sur la ligne concernée. | Oui : l'alerte se lit sur l'objet concerné, pas dans une page d'alertes seule. |

### 1.6 Home Assistant / UniFi (supervision d'appareils sur mobile)
URL : non consultées. [connu, non vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | Home Assistant : un tableau de bord par défaut organisé par zones, avec des tuiles d'état et des commandes. Un changement d'état est rendu par la tuile qui se remplit. | Partiel. Les tuiles par machine : oui si c'est une liste de 2 à 6 lignes. Le remplissage décoratif : non. |
| 2 | UniFi : l'écran d'accueil de l'appli résume le réseau (nombre d'appareils en ligne, débit) et ouvre la liste des appareils. Un appareil hors ligne remonte en tête. | Oui : le problème d'abord, le reste ensuite. |
| 3 | Les deux ont une barre d'onglets inférieure de 4 à 5 entrées sur mobile. | Confirme le modèle d'onglets. |

### 1.7 Vercel (déploiements, mobile)
URL : non consultée. [connu, non vérifié]

| # | Observation | Transfert |
|---|---|---|
| 1 | La liste des déploiements : pastille d'état, nom du commit, environnement, durée, date. Une seule ligne par déploiement. | Oui, comme GitHub Actions. |
| 2 | « Promote » et « Rollback » sont des actions explicites avec confirmation, et le déploiement en production est repérable d'un coup d'œil. | Oui pour l'approbation d'une version signée : « Approuver » + confirmation en feuille modale, verbe précis, rappel de l'empreinte. |
| 3 | Les journaux sont un flux avec filtre de niveau et recherche. | Oui pour les journaux : niveau en segments (Erreurs, Tout), recherche. |

Non retenus (sans observation à produire, faute de vérification) : Ray Dashboard, Grafana/Netdata, Dagster/Prefect. Idées connues, non vérifiées : Dagster sépare « Runs » (exécutions) et « Assets » (artefacts avec leur fraîcheur et leur dernière matérialisation), ce qui correspond bien à notre séparation tâches / artefacts. Grafana et Netdata montrent des séries par machine avec seuils d'alerte tracés sur la courbe.

---

## 2. Conventions de plateforme

### 2.1 iOS Safari / PWA (Apple HIG : connu, page non rendue donc non vérifié)
- **Barre d'onglets** : 5 entrées maximum, libellé court (1 mot), icône + libellé. Des actions n'y vont pas. Un badge numérique seulement pour ce qui attend l'utilisateur.
- **Feuille modale (bottom sheet)** : pour choisir, confirmer ou créer sans quitter le contexte. Elle se ferme par glissement et par un bouton explicite. Les confirmations destructrices y vont, avec le verbe de l'action sur le bouton.
- **Safe areas** : `env(safe-area-inset-bottom)` sous la barre d'onglets et les feuilles, `inset-top` pour l'en-tête en mode standalone. Prévoir `viewport-fit=cover`.
- **Retour** : un bouton « Retour » visible en haut à gauche dans les détails. Le geste de bord gauche doit fonctionner (gérer l'historique d'URL, un écran = une URL). Le PWA installé n'a pas de barre d'URL, donc pas de bouton retour navigateur.
- **Champs** : taille de police 16 px minimum (sinon Safari zoome). Cibles tactiles de 44 pt.
- **Pull to refresh** : à ne pas détourner. Afficher « mis à jour il y a 12 s » plutôt qu'un bouton Actualiser.
- Notifications push : possibles dans un PWA installé (iOS 16.4 ou plus). [connu, non vérifié] Utile pour « tâche échouée » et « machine hors ligne ».

### 2.2 Web bureau
- **Sidebar groupée** : 3 à 5 groupes, étiquettes de groupe en petit grisé, entrées de 1 à 2 mots, pas plus de 7 entrées par groupe.
- **Maître-détail** : liste à gauche (360 à 420 px), détail à droite, l'URL change avec la sélection.
- **Palette de commandes** : Ctrl/Cmd + K, navigation et actions.
- **Tables** : état en première colonne, nombres alignés à droite en chiffres tabulaires, tri sur l'en-tête, ligne cliquable en entier.

### 2.3 Accessibilité WCAG 2.2 AA utile ici
- **Taille de cible 2.5.8 [vérifié]** : 24 × 24 px CSS minimum, avec exceptions (espacement, équivalent, en ligne, contrôle navigateur, essentiel). Notre exigence de 44 pt dépasse ce minimum, on la garde.
- **Contraste 1.4.3 [connu]** : 4,5:1 pour le texte, 3:1 pour le grand texte. 1.4.11 : 3:1 pour les composants et les éléments graphiques (courbes, bordures de champ). Attention au texte grisé : une valeur « connue en grisé » doit rester à 4,5:1 sur le fond.
- **Focus 2.4.7, 2.4.11 [connu]** : focus visible, jamais entièrement caché par une barre fixe. Pour nous : décaler le contenu sous l'en-tête et la barre d'onglets collés (scroll-padding).
- **Couleur seule 1.4.1 [connu]** : tout état porte aussi une forme et un mot (Échec, En cours, Hors ligne). Courbes : style de trait ou étiquette directe en plus de la couleur.
- **Entrée de données 3.3.7 [connu]** : ne pas redemander une information déjà saisie (cadre pour les valeurs connues préremplies).
- **Texte** : redimensionnable jusqu'à 200 % sans perte, pas de hauteur fixe pour les lignes de texte.

---

## 3. Patterns candidats pour nos écrans clés

### 3.1 Accueil : « tout va bien, et que dois-je faire ? »
Tirés d'UniFi et Linear (non vérifiés), et Buildkite (vérifié pour le résumé par ligne).
- **A. Un verdict, puis une file.** En haut une seule phrase d'état en grand (« Tout va bien » ou « 2 choses à traiter »), forme + mot, pas seulement la couleur. Dessous la liste « À traiter » (échecs, machine hors ligne, version à approuver), une ligne par élément avec son action principale. Si la liste est vide, une seule ligne grisée « Rien à traiter ».
- **B. Le problème d'abord.** Sous la file : « En cours » (tâches actives avec avancement), puis une ligne par machine. Les éléments sains sont repliés en un compteur (« 4 machines en ligne »).
- **C. Aucun KPI décoratif.** Seulement des nombres qui déclenchent une action ou une décision.
- Chaque ligne ouvre l'objet. Aucun texte explicatif : l'état et l'action suffisent.

### 3.2 File de tâches + détail d'une tâche
- **Liste** : segments « En cours / À venir / Terminées / Échecs » (compteurs sur Échecs seulement). Ligne = icône d'état (forme), nom court, machine, durée écoulée ou date relative, frise des 10 dernières exécutions seulement si utile. Type de tâche (entraînement, évaluation, A/B) en texte grisé, pas en badge coloré.
- **Détail** (feuille plein écran sur mobile, panneau à droite sur bureau) : en-tête avec état + machine + durée ; **une action principale** qui dépend de l'état (Buildkite, vérifié) ; onglets internes à 3 entrées au plus : Résumé (courbe + valeurs clés), Journal (ouvert sur la première erreur), Artefacts.
- Les paramètres connus (jeu de données, version du code, graine) s'affichent en grisé sous forme d'une liste clé/valeur, pas en champs vides.
- Création d'une tâche : feuille modale, champs préremplis en grisé avec la dernière valeur utilisée.

### 3.3 Parc de machines + détail d'une machine
- **Liste** : 2 à 6 lignes. Ligne = état (forme + mot), nom, tâche en cours ou « libre », charge GPU en une valeur, « vue il y a X » si hors ligne (Tailscale, non vérifié). Les machines hors ligne remontent en tête.
- **Détail** : état, tâche courante, trois jauges simples (GPU, mémoire, disque) en nombres avec une courbe de 1 h, dernières tâches exécutées. Actions rares (redémarrer l'agent, mettre en pause) dans une feuille d'actions, avec confirmation.
- Variante de regroupement : une machine = une section sur l'accueil, sans écran « parc » séparé (voir 3.5).

### 3.4 Résultats et comparaisons d'expériences
- **Table de comparaison** (W&B, non vérifié) : une ligne par version, colonnes limitées (taux de victoire, intervalle, nombre de parties, date). Sélection de 2 lignes → « Comparer ».
- **Comparaison A/B** : une fiche de verdict en haut (« B bat A : 57 % [52 – 62], 400 parties »), forme + mot + valeur, jamais la couleur seule. Dessous : courbe superposée, puis le détail par carte ou adversaire. L'intervalle compte plus que le pourcentage : l'afficher à côté.
- **Mobile** : une métrique à la fois, choisie en segments ; courbes en pleine largeur avec étiquette directe, pas de légende séparée.
- **Replay** : lancé depuis une ligne de partie, plein écran, contrôles de 44 pt, vitesse en segments.
- Artefacts (checkpoints, jeux de données) : liste simple avec taille, date, tâche d'origine. Séparation runs / artefacts de Dagster (non vérifié).

### 3.5 Regrouper 19 pages (propositions observées, sans trancher)
- **R1. Barre d'onglets mobile de 5 + sidebar desktop de même structure** (UniFi, Home Assistant, iOS HIG, non vérifiés) : Accueil, Tâches, Machines, Résultats, Plus. « Plus » ouvre une liste groupée (Artefacts, Versions de code, Journaux, Réglages). Avantage : conforme HIG. Risque : « Plus » devient un fourre-tout, il faut le limiter à 5 à 8 entrées.
- **R2. Par objet, à la Dagster** (non vérifié) : Accueil (À traiter), Exécutions (tâches + journaux + alertes), Machines, Artefacts (checkpoints, datasets, versions de code), Expériences (comparaisons + replay). Les journaux et les alertes deviennent des vues dans l'objet concerné, plus de pages à part.
- **R3. Inbox + recherche** (Linear, non vérifié) : 3 onglets seulement (À traiter, Tout, Réglages), le reste est atteint par la recherche et la palette de commandes (bureau) et par des filtres d'objet. Le plus radical : bon si le propriétaire cherche plutôt qu'il ne navigue. Risque : moins de découvrabilité sur iPhone.
- Dans les trois cas : alertes et approbations montent dans l'accueil (3.1) et dans le badge d'un onglet, pas dans leurs pages dédiées seules.

---

## 4. Anti-patterns à éviter (observés dans des dashboards de ce type, [connu, non vérifié] sauf mention)

1. **Navigation plate de 15 à 20 entrées** (le cas actuel). Elle force à connaître le vocabulaire interne. Grouper ou chercher.
2. **Mur de cartes identiques** : chaque donnée dans une carte arrondie bordée, de même poids. Rien ne ressort. Préférer des lignes de liste séparées par des filets.
3. **Statut par la couleur seule** (point vert/rouge) : illisible pour le daltonisme et au soleil sur iPhone. Forme + mot.
4. **Paragraphes d'aide et sous-titres sous chaque titre** : bruit permanent. Aide seulement si l'interface ne peut pas être évidente, sur demande (icône d'info en feuille).
5. **Champs vides alors que la valeur est connue** : forcer à retaper. Préremplir en grisé (WCAG 3.3.7).
6. **Tableaux larges réduits à l'échelle sur mobile** ou défilement horizontal : remplacer par une ligne à deux niveaux (titre, valeur clé + métadonnée grisée).
7. **Courbes à 8 séries avec légende externe** : l'œil fait des allers-retours. Étiqueter directement, limiter à 2 ou 3 séries superposées.
8. **Boutons d'action tous au même poids** (Relancer, Annuler, Supprimer, Exporter côte à côte). Une action principale, les autres en feuille, les destructrices avec confirmation (Buildkite et Vercel, voir 1.1 et 1.7).
9. **Alertes dans une page à part, sans lien avec l'objet** : on voit « échec » sans savoir sur quelle tâche. L'alerte vit sur l'objet et remonte à l'accueil.

---

*Limites : les URL Apple HIG et Tailscale ont été interrogées sans contenu utilisable. Seules Buildkite (documentation) et WCAG 2.5.8 sont vérifiées. Les autres sections sont de la connaissance générale, à confirmer par capture si elles deviennent décisives.*
