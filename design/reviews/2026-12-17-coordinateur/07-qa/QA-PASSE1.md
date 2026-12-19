# QA visuelle indépendante, passe 1

Application réelle (serveur de démonstration relancé à neuf, ports 8791, 8795 pour les parcours, 8797 pour la variante « moteur en panne »). Chromium seulement. Scripts, captures et mesures : `07-qa/passe1/` (`sweep.js`, `states.js`, `journey.js`, `runj.sh`, `texte.js`, `search*.js`, `kb.js`, `veil.js`, `engine.js`, `a11y.js`, `shots/`, `sheets/`, `fid/`, `mesures/`). Tout ce qui est écrit « exécuté » a été joué dans un navigateur ; « déduit » est lu dans le code ou conclu d'une capture.

## Verdict (8 lignes)
1. L'application est nettement au-dessus de l'ancienne : l'accueil répond à « est-ce que ça tourne ? » en 0 tap, et les actions courantes se font en 1 à 3 taps, confirmations comprises.
2. Aucun défaut P0. Aucun débordement horizontal, aucune erreur de console, aucune requête en échec, aucun texte sous le contraste voulu, sur 33 routes × 4 largeurs × 2 thèmes.
3. Un défaut P1 : après « Relancer ailleurs » ou « Relancer » depuis la fiche de la tâche, un élément fantôme « Tâche échouée / Erreur » reste à l'accueil et le verdict affiche toujours « 3 à traiter » alors que tout est traité.
4. P2 : la recherche ne trouve aucune tâche tant qu'on n'a pas visité Tâches, et affiche les états bruts de l'API (« ready », « failed ») ; la carte de PC salon montre une ligne brute du journal d'installation ; avec 3 éléments à traiter, « En cours » est sous le pli (T3 non tenu à 390 px).
5. T1, T2, T4, T5, T6 tiennent ou battent leur budget ; T3 n'est tenu que si l'accueil est calme (point signalé par le lot 6, confirmé).
6. Fidélité à la maquette : bonne sur l'accueil, Plus, Versions, connexion ; écarts gênants sur Tâches (lignes « En file » sans raison) et Machines (carte du PC hors ligne pleine largeur, pas de « depuis 14:02 »).
7. Textes : plus de « (s) », de « n/d », de tiret cadratin ni d'identifiant brut dans l'interface ; restent des accords faux (« 1 échouées », « 1 versions approuvées ») et des textes serveur sans accents (signalés à part).
8. Score indicatif 83/100 (interface d'origine 33, maquette 87). À corriger avant de déployer : le P1 et les trois P2 ; le reste peut attendre.

## Défauts (ordonnés)

### P1
**D1. Élément fantôme à l'accueil après certaines relances** (vues : Accueil, Tâches)
- Reproduction : serveur neuf, 390 × 844 ou 1280 × 800. (a) Accueil › « … » de la carte « Éval it5 carte Monde » › « Relancer ailleurs » › « Relancer sur la première disponible ». Ou (b) Tâches › Éval it5 carte Monde › « Relancer » dans la fiche. Retour à l'accueil, attendre 3 s.
- Observé : la tâche n'est plus échouée (0 échouée côté serveur), mais l'accueil affiche une carte « Tâche échouée · Erreur · cloud-ovh-1 · Voir le journal » (sans nom de tâche) et le verdict reste « 3 à traiter ». Seul « Relancer » depuis la carte de l'accueil donne bien 2 à traiter (exécuté : `journey.js` parties a, b, o ; captures `shots/j-b-m-apres.png`, `shots/j-o-m-apres.png`, `shots/j-a-m-apres.png`).
- Cause probable (déduit du code) : `todo.js`, `orphanEvents` recrée un élément pour l'événement `task_failed` non acquitté dès que la tâche n'est plus « échouée » ; seule `retryTask` depuis la carte acquitte l'événement. Contredit C2 de l'architecture (« traiter un élément le retire partout »).
- Correction attendue : acquitter l'événement `task_failed` de la tâche dans tous les chemins de relance (fiche, liste, Relancer ailleurs), ou ne pas faire remonter par `orphanEvents` un `task_failed` dont la tâche existe et n'est plus échouée. Donner aussi à tout élément orphelin le nom de l'objet (aujourd'hui « Tâche échouée » seul, contraire à C4).

### P2
**D2. Recherche : tâches introuvables tant que Tâches n'a pas été ouverte** (palette, `#pal`)
- Reproduction : ouvrir l'app sur l'accueil, `#pal`, taper « lot 3 » ou « it5 » : « Aucun résultat ». Aller sur Tâches puis refaire : « Éval it5 lot 3 » apparaît. Exécuté (`search.js`, `search2.js`, `shots/j-h-m-tache.png`).
- Cause (déduit) : `commands()` lit `state.tasks`, rempli seulement par la page Tâches. Correction : charger les tâches à l'ouverture de la palette.

**D3. Recherche : états bruts de l'API et actions absentes** (palette)
- Observé : les lignes de tâches affichent « failed », « ready » comme complément (`shots/s-dark-390-recherche.png`) ; contraire à §3.3 et C4. « journal » ne trouve pas « Journaux » ; « pause » et « relancer » ne trouvent rien (aucune action de machine ou de tâche dans la palette, seulement Créer, Ajouter, Actualiser, thème, etc.). « Ajouter » + Entrée ouvre bien « Ajouter un ordinateur » (exécuté).
- Correction : libellés français de `STATUS` pour le complément ; ajouter les verbes (Mettre en pause une machine, Relancer une tâche) ou au moins la recherche par radical.

**D4. Cause d'installation brute sur la carte de PC salon** (Accueil, Machines)
- Observé : la carte d'accueil montre « Collecting torch==2.15.0+cu132 » comme message, là où la maquette dit « Installation du moteur interrompue à « Collecting torch » » (`shots/dark-390-accueil.png` contre `05-prototype/.../m-accueil-sombre.png`). Même ligne brute dans Machines et dans la fiche.
- Correction : composer la phrase côté client à partir de l'étape (« Installation du moteur interrompue à l'étape PyTorch »), garder la ligne brute dans le détail.

**D5. T3 non tenu avec 3 éléments à traiter** (Accueil, 390 × 844)
- Mesuré : `.hero` (« En cours ») à y = 836 à 1192 pour un écran de 844 (`journey.js` a et c) ; à 1280 il est à y = 132. Progression, fin estimée et courbe demandent donc un défilement. Le lot 6 le signalait ; confirmé.
- Correction (décision de conception) : réduire les cartes « À traiter » au-delà de la première à une ligne ou afficher une ligne « En cours · 71 % · fin vers 18:47 » avant les cartes.

**D6. Lignes « En file » sans raison** (Tâches, fidélité)
- Observé : la maquette dit « En file · Aucune machine · attend le moteur réparé » ; l'app affiche « En file » seul (`fid/cmp-taches.png`). La raison n'est visible qu'à l'accueil.
- Correction : afficher la raison serveur sur la ligne (une ligne, tronquée).

### P3
- D7. Accords faux : bandeau hors ligne « 1 échouées » (`shots/s-dark-390-hors-ligne.png`), Diagnostics « 1 versions approuvées » (`shots/dark-390-diagnostics.png`).
- D8. Date au format ISO « 2026-12-18 15:37:44 UTC » dans Diagnostics et durées en secondes brutes (« prête depuis 956 s », « il y a 84 s ») : à passer en minutes et au format de date de l'interface.
- D9. Les feuilles (`dialog`) ne se ferment pas en touchant le voile, y compris la confirmation d'approbation ; seul le tiroir le fait (`veil.js`, `ui.js` : `layer(el, false)`). Voulu pour les formulaires, discutable pour les confirmations. Échap ferme et rend bien le focus (exécuté).
- D10. Barre d'onglets du tiroir de tâche rognée sans repère : « Configurati… » à 390 px (`shots/s-dark-390-tache-echouee.png`), idem « Échecs », « Hors li… » dans les puces de Tâches et Machines.
- D11. Tuile machine à 390 px : « cloud-ovh-1 » se coupe en « cloud-ovh- / 1 » ; « En pause » n'affiche pas « depuis 14:02 » (maquette) ; carte du PC hors ligne en pleine largeur avec le bloc moteur, alors que la maquette garde une tuile et un bouton « Voir ».
- D12. Tâches (mobile) empile quatre niveaux avant la liste (onglets de section, sous-onglets Tâches / Entraînements / Expériences, puces, champ de recherche) : le bouton « Créer une tâche » est à y = 190 contre 135 sur la maquette, la liste démarre plus bas.
- D13. Résultats › Évaluations : le tableau « Taux par difficulté » a deux lignes nommées « Aléatoire » (`fid/real-resultats.png`) ; ambigu. L'en-tête « Protocole » ajoute une carte absente de la maquette.
- D14. Anciennes routes : `#/entrainements` reste sur la page Entraînements (liste « Autres tâches en cours ») au lieu d'ouvrir la tâche en cours (architecture §4.2 ligne 2) ; `#/comparateur?t=curves|league|notes|pareto` ouvrent Résultats sans onglet sélectionné. Rien n'est cassé (exécuté, `journey.js` k).
- D15. Cibles tactiles < 44 px à 390 : titres de cartes de l'accueil (24 px de haut), « Actualiser » (38 px de large), liens de Modèles et Données (20 px), lignes de Journaux (20 à 41 px, 24 cibles), cases de Campagnes (22 px). Le reste des vues principales est à 44 px ou plus (`mesures/dark-390.json`).
- D16. Plusieurs `h1` dans le DOM sur chaque vue (3 à l'accueil), certains masqués (exécuté, `a11y.js`) : un seul titre de page par vue.
- D17. Pages longues : Stratégie 6,8 écrans, Suivi 6,5, Journaux 5,3 à 390 px (`mesures/dark-390.json`) ; l'Accueil fait 2,1.
- D18. Ajout d'ordinateur : le nouveau jeton « Ordinateur 5 » n'apparaît pas dans Machines après « Terminé » (il apparaît dans Accès et jetons) ; le critère « la machine apparaît dans la liste » ne peut se juger qu'avec un vrai PC. Pas de bouton « Envoyer » (feuille de partage) vu dans Chromium bureau ; non testable ici.

### Hors périmètre (serveur Python, sans accents, non comptés)
Pilotage (« prete depuis … sans machine eligible »), Qualité et coût (« meme tache », « evalues »), Suivi, Stratégie, Calcul, Studio (« entree », « aucune » dans les chaînes), délai d'installation (« expire apres 15 min »). Source : `mesures/textes.json`, `texte.js`.

## Tests exécutés

| Test | Viewport | Fixture | Attendu | Observé | Résultat | Preuve | Limite |
|---|---|---|---|---|---|---|---|
| Débordement horizontal, 33 routes | 360, 390, 768, 1280 × 2 thèmes | démo neuve | 0 | 0 partout | OK | `mesures/*.json`, `sweep.js` | méthode d'`overflow.js` (largeur demandée) |
| Textes rognés | idem | idem | 0 sans ellipse | seulement du texte réservé aux lecteurs d'écran (faux positif) | OK | `mesures/*.json` | |
| Champs < 16 px | mobile | idem | 0 | 0 à 360, 390, 768 ; 14 à 14,5 px à 1280 seulement | OK | `summ.js` | |
| Cibles < 44 px | 390 | idem | 0 | voir D15 | Partiel | `mesures/dark-390.json` | seules les vues visibles au chargement |
| Contraste rendu réel | 390 et 1280, 2 thèmes | idem | ≥ 4,5:1 | sombre : min 4,96:1 ; clair 390 : 4,52:1 ; clair 1280 : 4,48:1 (glyphe décoratif « ━ » de la frise) | OK | `mesures/contraste-*.log` | tiroirs, feuilles et menus non mesurés |
| Surfaces floutées | 390, 1280 | idem | ≤ 3 | 1 au plus en visibilité par vue (mesuré) ; voile + barre en plus avec une feuille (déduit du code, non mesuré) | OK | `mesures/*.json` | |
| Console, requêtes | 33 routes × 6 | idem | 0 | 0 erreur, 0 avertissement, 0 requête ≥ 400 ou en échec | OK | `sweep.js` | |
| Nom accessible des contrôles | 390, 11 vues | idem | 0 sans nom | 0 | OK | `a11y.js` | pas de lecteur d'écran |
| T1 voir si tout tourne | 390 / 1280 | démo | 0 tap | verdict y 112 à 160, 1er élément y 174 à 392 | OK | `journey a` | |
| T2 lire la cause | 390 | démo | 1 tap | 0 tap (sur la carte) | OK | idem | |
| T2 relancer (carte) | 390 / 1280 | démo neuve | 2 taps | 1 tap, verdict 2, focus sur la carte suivante | OK | `shots/j-a-m-apres.png` | |
| T2 relancer ailleurs | 390 / 1280 | idem | 4 taps | 3 taps, présélection « première disponible » ; fantôme D1 | KO partiel | `shots/j-b-m-*.png` | |
| T3 entraînement | 390 | 3 à traiter | visible sans défiler | y 836 > 844 | KO | `journey c` | calme : non rejoué |
| T3 résultat d'éval | 390 | démo | 2 taps | 1 tap (onglet Résultats) | OK | `journey c` | |
| T4 pause libre | 390 / 1280 | démo | 2 taps | 1 tap + message « Annuler » qui rétablit | OK | `journey d` | |
| T4 pause occupée | idem | idem | 3 taps | 2 taps, confirmation nomme la tâche et « 212/300 », « Garder » sans effet | OK | idem | |
| T5 ajout d'ordinateur | 390 | idem | 3 taps, 0 saisie | 3 taps, nom « Ordinateur 5 » proposé, 4 avec « Copier » | OK | `journey e` | 1280 : bouton `#create` non rejoué ; partage iOS non testé |
| T6 approuver | 390 / 1280 | idem | 3 taps | 2 taps (glissière puis « Approuver ») ; glisser réel à la souris ouvre la confirmation, rien n'est approuvé avant | OK | `journey f` | glisser au doigt non testé |
| Révoquer | 390 / 1280 | idem | confirmation | feuille nommant la version et la conséquence ; « Retour » sans effet ; confirmer révoque | OK | `journey f` | |
| Créer une tâche | 390 / 1280 | idem | 2 taps | 2 taps, tâche créée (10 puis 11), message « Tâche créée » | OK | `journey g` | |
| Recherche + Entrée | 390 / 1280 | idem | lance l'action | « Ajouter » ouvre l'ajout ; tâches D2, D3 | Partiel | `search*.js` | |
| Thème | 390 | idem | change, persiste | change par Préférences et par le menu, valeur écrite ; persistance au rechargement non vérifiée (mon script réécrit le thème à chaque chargement) | Partiel | `journey i` | |
| Déconnexion, lecture seule | 390 | jeton de lecture | aucun contrôle d'écriture | 0 contrôle d'écriture sur 16 vues ; `#fab`, `#create`, `#nt` absents | OK | `journey j`, `sheets/ro390.png` | repère « lecture seule » discret |
| Anciennes routes | 390 / 1280 | idem | redirigent | `#/admin` › Accès et jetons ; `?s=attention` › Accueil ; `?s=experiments` › Expériences ; D14 | OK | `journey k` | |
| Raccourcis g a t m r j v i d x p o e, Ctrl K, /, ? | 1280 | idem | actifs | tous actifs | OK | `journey l`, `kb.js` | |
| Clavier seul | 1280 | idem | atteindre Relancer | 20e Tab, ordre logique ; contour de focus visible (2 px clair en inset) | OK | `kb.js` | |
| Échap, voile, retour du focus | 390 / 1280 | idem | ferme, focus rendu | Échap ferme et rend le focus ; voile : tiroir oui, feuille non (D9) | Partiel | `veil.js` | |
| Réparer le moteur | 390 | `seed_engine.py` | depuis l'accueil et la fiche | bouton sur la carte d'échec, confirmation « Installer le moteur de PC salon » ; fiche : bloc moteur + « Suivre l'installation » | OK | `shots/e-*.png` | installation réelle non lancée |
| Hors ligne | 390 | `setOffline` | bandeau, actions inactives | bandeau « dernier état connu… Consultation seule », badge « Hors ligne », Relancer grisé ; D7 | OK | `shots/s-dark-390-hors-ligne.png` | |
| Chargement | 390 | réponses retardées 2,5 s | squelette | Tâches montre un bloc vide ; Accueil et Machines gardent les données déjà chargées | Partiel | `shots/j-n-m-*.png` | premier chargement à froid non capturé |
| Accueil sans rien à traiter | 390 | — | état calme | non exécuté | — | | voir « Non testé » |
| WebKit | — | — | refaire le parcours | WebKit indisponible (`Executable doesn't exist`) | Non exécuté | | |

## Comptes T1 à T6 (390 × 844, tactile, serveur neuf ; un tap = un appui, confirmation comprise)

| Tâche | Budget | Mesuré | Verdict |
|---|---|---|---|
| T1 Voir si tout tourne | 0 tap, 0 défilement | 0 tap, 0 défilement (verdict + 1er élément sous y = 600) | atteint |
| T2 Lire la cause | 1 tap | 0 tap | mieux |
| T2 Relancer | 2 taps | 1 tap | mieux |
| T2 Relancer ailleurs | 4 taps | 3 taps (mais fantôme D1) | atteint avec défaut |
| T3 Entraînement en cours | 1 tap, sans défiler | 0 tap mais sous le pli à 3 éléments (y = 836) ; 1 tap pour ouvrir le suivi | non atteint (D5) |
| T3 Résultat d'éval | 2 taps | 1 tap | mieux |
| T4 Pause libre | 2 taps | 1 tap | mieux |
| T4 Pause occupée | 3 taps | 2 taps | mieux |
| T5 Ajouter un ordinateur | 3 taps, 0 saisie | 3 taps, 0 saisie | atteint |
| T6 Approuver | 3 taps | 2 taps, confirmation présente | mieux |

À 1280 × 800 (souris), mêmes comptes pour T1, T2, T4, T6 (`runj-d.out`). Clavier seul : Relancer à la 20e tabulation.

## Mesures (résumé)
- Largeurs 360 / 390 / 768 / 1280, thèmes sombre et clair, 33 routes : 0 débordement, 0 erreur de console, 0 requête en échec.
- Contraste : sombre 390 788 textes, min 4,96:1 ; sombre 1280 1 463 textes, min 4,96:1 ; clair 390 min 4,52:1 ; clair 1280 min 4,48:1 (seul le glyphe « ━ » de la frise de Parties).
- Hauteurs de page à 390 px, en écrans : Accueil 2,1 · Tâches 1,1 · Machines 1,5 · Résultats 2,1 · Plus 1,4 · Versions 2,3 · Pilotage 2,9 · Journaux 5,3 · Suivi 6,5 · Stratégie 6,8.
- Textes rendus (30 vues à 1280) : « — » 0, « (s) » 0, « n/d » 0, identifiants `t_`/`w_` 0, « winrate » 0, « canari » 0, HTML brut 0, états bruts dans les pages 0 (mais 2 dans la palette, D3).

## Fidélité à la maquette (390 sombre, captures pleine page côte à côte dans `fid/`)
| Vue | Écart | Classe |
|---|---|---|
| Accueil | ligne brute « Collecting torch… » au lieu de la phrase (D4) ; « essai 3/3 » au lieu de « 3 sur 3 » ; « En essai » sans « sur MSI » ; pas de bouton « Réparer le moteur » sur la démo d'origine (voulu : le moteur de cloud-ovh-1 est présent) | gênant (D4), mineur |
| Tâches | pas de « 10 tâches », sous-onglets en plus, raison des « En file » absente (D6, D12) | gênant |
| Fiche de tâche | conforme : cause en tête, tentatives, expérience liée, action primaire fixe ; onglet rogné (D10) | mineur |
| Machines | carte hors ligne pleine largeur, « depuis 14:02 » absent, pas de « Voir » sur la tuile, pas de section « Révoquées » vide, bloc « Mises à jour » dit « Tout est à jour » parce que la démo n'a pas de version d'agent de référence (donnée, pas interface) | gênant (D11) |
| Résultats | carte « Protocole » et tableau ajoutés, « Autres vues » à la place de « … » | mineur |
| Plus, Versions, connexion | conformes (regroupement, confirmations, zone dangereuse) | — |
| Amélioration | afficher le nombre de tâches dans l'en-tête de Tâches ; mettre « sur MSI » sur la version en essai | amélioration |

## Régressions par rapport à l'interface d'origine
Aucune fonction de `INVENTAIRE.md` §2 constatée manquante dans ce que j'ai parcouru : exports CSV, JSON, heatmaps (Résultats), Classement SVG/PNG, Carnet, Pilotage (mode, pause, observer), Journaux (filtres, pause du direct, export, lien de la vue), Jetons, Stockage et publication, Diagnostics, Atelier (5 pages), Préférences (thème, notifications, vues, raccourcis) existent. Je n'ai pas rejoué l'inventaire ligne à ligne (voir « Non testé »).

## Suivi des 45 constats de l'audit
R = réglé, P = partiel, T = toujours là, N = non revérifié. Preuves : captures et mesures citées ci-dessus.

| # | État | Remarque |
|---|---|---|
| U01 | R | 5 entrées, recherche visible sur téléphone, Parties et Modèles dans Résultats |
| U02 | R | rail groupé |
| U03 | R | une seule liste (accueil), plus d'« acquitter » ailleurs |
| U04 | R | cartes avec action et lien d'objet |
| U05 | R | confirmation partout (exécuté) |
| U06 | R | aucun HTML brut dans le texte rendu (filtre de décisions non ouvert à la main) |
| U07 | N | pas de HTML brut, section non rouverte |
| U08 | R | Journaux lisible à 390 (cibles 20 à 41 px : D15) |
| U09 | R | 0 débordement |
| U10 | R | Entraînements liste la tâche en cours (D14) |
| U11 | R | un seul vocabulaire d'état |
| U12 | P | champ mot de passe avec identifiant caché ; reconnexion PWA non testable |
| U13 | R | champs ≥ 16 px sur mobile |
| U14 | P | D15 |
| U15 | R | verdict y 112 |
| U16 | R | liste, plus de tableau rogné |
| U17 | R | 0 débordement de page (tableaux dans un conteneur défilant) |
| U18 | P | D17 |
| U19 | R | pause sur la machine |
| U20 | R | une vue par machine |
| U21 | P | qualificatifs groupés non démontrables avec la démo (D11) |
| U22 | R | cause entière à l'ouverture |
| U23 | R | « Relancer ailleurs », raisons d'incompatibilité justes |
| U24 | R | pas de prose d'aide sur Accueil, Tâches, Machines, Résultats (hors « Protocole » et la ligne « Parties : 0/h… ») |
| U25 | P | types français ; états bruts dans la palette (D3) |
| U26 | R | 0 identifiant brut |
| U27 | P | « (s) » et « — » à 0 ; accords faux D7 |
| U28 | R | « 2 points à surveiller » sur une ligne |
| U29 | P | Créer une tâche par préréglage ; Campagnes garde un long formulaire |
| U30 | R | 3 taps, nom proposé ; partage iOS non testé |
| U31 | R | Atelier |
| U32 | R | hiérarchie verdict, à traiter, en cours |
| U33 | R | nouveau design |
| U34 | N | échelle non mesurée, lisible aux captures |
| U35 | R | clair ≥ 4,48:1 |
| U36 | N | contours non mesurés |
| U37 | R | thème « Système » disponible |
| U38 | P | aucune commande d'écriture ; repère « Lecture seule » seulement dans le menu du compte et Accès et jetons |
| U39 | P | bandeau correct, « 1 échouées » (D7) |
| U40 | R | règles `:active` présentes (déduit du code) |
| U41 | R | `safe-area` haut, bas, côtés et `dvh` présents (déduit du code) |
| U42 | R | 0 contrôle sans nom, focus visible ; D16 |
| U43 | R | graduations arrondies (« 0,2 · 0,4 · 0,6 ») |
| U44 | R | 0 erreur JS |
| U45 | R | Accès et jetons : 2 segments |

Bilan : 31 réglés, 9 partiels, 0 toujours là, 5 non revérifiés.

## Score indicatif (grille 25 / 15 / 15 / 15 / 10 / 10 / 5 / 5)
| Dimension | /max | Justification |
|---|---|---|
| Réussite des tâches, ergonomie | 21 / 25 | T1 à T6 tenus sauf T3 ; D1 |
| Composition | 12 / 15 | accueil et fiches proches de la maquette ; D11, D12 |
| Hiérarchie | 13 / 15 | verdict puis traiter ; D5 |
| Pertinence des actions et composants | 12 / 15 | actions au bon endroit, confirmations ; recherche D2, D3 |
| Cohérence esthétique | 9 / 10 | un système, clair et sombre cohérents |
| Personnalisation, états | 8 / 10 | hors ligne, lecture seule, erreur, installation ; chargement à froid et état calme non vus |
| Responsive | 4 / 5 | 0 débordement ; cibles D15 |
| Accessibilité | 4 / 5 | contrastes, noms, focus ; D16, D9 |
| **Total** | **83 / 100** | repères : interface d'origine 33, maquette 87 |

## À corriger avant de déployer
1. D1 (élément fantôme et verdict faux après relance ailleurs ou depuis la fiche).
2. D2 et D3 (recherche : tâches introuvables, états bruts).
3. D4 (ligne brute d'installation sur la carte et la fiche).
4. D5 (T3 : « En cours » sous le pli à 3 éléments), décision de conception.
5. D6 (raison des tâches « En file »).

## Peut attendre
D7 à D18, la reprise des textes serveur, la pagination ou le repli des pages Suivi, Stratégie et Journaux, la sélection d'onglet des anciennes routes.

## Non testé
- Vrai iPhone, Safari et WebKit (indisponible ici), PWA installée, feuille de partage iOS, glisser de la glissière au doigt (testé à la souris), clavier virtuel et zoom iOS.
- Vraies machines : installation du moteur de bout en bout, apparition d'une nouvelle machine, mise à jour d'agent (la démo n'a pas de version de référence).
- Accueil sans rien à traiter, chargement à froid de l'accueil, contraste des tiroirs et feuilles, lecteur d'écran, `prefers-reduced-motion`, persistance du thème après rechargement.
- Inventaire `INVENTAIRE.md` §2 non rejoué ligne à ligne ; U07, U34, U36 non revérifiés ; 360 et 768 vus seulement par captures de contrôle.
- Plusieurs manipulations ont modifié les données de démonstration (jeton « Ordinateur 5 » sur le port 8791, relances et approbations sur les ports 8795) ; relancer le serveur pour repartir de zéro.

## Résumé en 20 lignes
1. Verdict : refonte réussie, déployable après correction d'un P1 et de trois P2.
2. Aucun P0 ; 0 débordement, 0 erreur console, 0 requête en échec sur 33 routes, 4 largeurs, 2 thèmes.
3. Contraste mesuré : sombre ≥ 4,96:1, clair ≥ 4,48:1 (un glyphe décoratif).
4. T1 : verdict et 1er élément sans défiler (y 112 à 392).
5. T2 : relancer en 1 tap ; relancer ailleurs en 3 taps.
6. T3 : résultat d'éval en 1 tap ; entraînement en cours sous le pli (y 836) avec 3 éléments.
7. T4 : pause 1 tap (libre, avec Annuler) ou 2 taps (occupée, confirmation qui nomme la tâche).
8. T5 : 3 taps, 0 saisie. T6 : 2 taps avec confirmation ; révocation confirmée.
9. P1 : après « Relancer ailleurs » ou « Relancer » depuis la fiche, une carte « Tâche échouée » fantôme reste, verdict 3 au lieu de 2.
10. P2 : recherche sans tâches avant d'avoir visité Tâches, états bruts « ready » / « failed ».
11. P2 : ligne brute « Collecting torch… » sur la carte de PC salon.
12. P2 : lignes « En file » sans raison dans Tâches.
13. Lecture seule : 0 contrôle d'écriture sur 16 vues ; hors ligne : bandeau correct (« 1 échouées » à accorder).
14. Clavier : raccourcis g, Ctrl K, /, ? actifs ; Relancer à la 20e tabulation ; Échap rend le focus.
15. Les feuilles ne se ferment pas au toucher du voile (le tiroir oui).
16. Textes : plus de « (s) », « n/d », « — », identifiant brut ; restent accords faux et textes serveur sans accents (hors périmètre).
17. 45 constats : 31 réglés, 9 partiels, 0 toujours là, 5 non revérifiés.
18. Score indicatif 83/100 (origine 33, maquette 87).
19. Non testé : iPhone, Safari / WebKit (indisponible), feuille de partage, vraies machines, accueil calme, chargement à froid.
20. Rapport : `07-qa/QA-PASSE1.md`.
