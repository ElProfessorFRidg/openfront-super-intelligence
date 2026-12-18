# Critique G3, cycle 2 : prototype « Noir carbone × matière » (direction 5)

Date : 18 déc. 2026 · Rôle : ui-critic indépendant. Deuxième et dernier passage du gate G3, après `CRITIQUE-G3.md` (77/100, 1 bloquant).
Objet : `05-prototype/directions/5/` dans son état du 18 déc. 10:21, plus `05-prototype/CONTRAT.md`. J'ai tout vérifié dans la page réelle (Playwright, `file://`), sans me fier à `DIRECTION.md`.
Preuves : `04-critique/g3-cycle2/`.
- Scripts du cycle 1, rejoués : `parcours-iphone.js`, `parcours-pc.js`, `glissiere.js`, `defilement.js`, `balayage.js`, `contraste.js`.
- Scripts nouveaux : `cycle2.js`, `cycle2b.js`, `focus.js`, `rail.js`, `verifs.js`.
- Chaque script a son journal `.log`. Captures : `c2-*`, `c2b-*`, `vue-*`, `etat-*`, `feuille-*`, `m-*`, `d-*`.

Limites : police forcée en « Liberation Sans » (SF Pro absente). Aucun iPhone réel. `navigator.share` n'existe pas dans Chromium, donc la feuille de partage d'iOS n'a pas pu être testée.

---

## 1. Verdict (pour Aubin)

1. **Oui, le prototype passe le gate : 87/100, aucun bloquant.** On peut commencer à le porter dans la vraie application, à condition de corriger 3 petits défauts dans le premier lot.
2. Le problème bloquant est réglé. Depuis la fiche d'une machine, on installe ou on répare le moteur, on suit l'installation et on peut l'annuler. On y accède aussi directement depuis la carte de l'échec et depuis la ligne « 3 en file ». Les 7 entrées du menu de la machine fonctionnent.
3. Le reste aussi a été ajouté et marche : Reporter 1 h, Tout classer, fiche d'expérience, filtres et favoris des machines, raccourcis clavier, jetons, journaux, parties, Atelier.
4. Les 6 tâches principales restent dans leur budget, sur iPhone comme sur PC. Aucune erreur dans la console, aucun débordement de page, contraste minimum 4,76:1.
5. Nouveau défaut visible : dans Plus, les noms sont coupés (« Versions d… », « Pilotage au… », « Stockage e… »), sur toutes les tailles d'iPhone. C'est la correction du cycle précédent qui l'a cassé.
6. Pas corrigé : au clavier, après « Relancer », le focus se perd. Et Entrée dans la recherche n'exécute plus le premier résultat (ça marchait au cycle 1).
7. Points de cohérence : « Réparer le moteur » de MSI pendant l'entraînement ne dit pas ce qui arrive à PPO it5. Le préréglage « Dernières valeurs » ne retient rien.
8. `CONTRAT.md` est clair et crédible. Il lui manque surtout des fichiers dans le plan (`live.js`, partage de `operator.js` et `shared.js`) et quelques préférences.

---

## 2. Scores

Repères : baseline 33, mix partiel 64, cycle 1 77. Seuil : 85 sans bloquant.

| Dimension | Cycle 1 | Cycle 2 | Preuve | Points retirés |
|---|---|---|---|---|
| Tâches, ergonomie | 20/25 | **24/25** | `parcours-*.log`, `cycle2.log` : T1 à T6 dans le budget ; moteur réparable par 3 chemins | −1 : « Envoyer au PC » ouvre une feuille de copies et n'appelle jamais `navigator.share` (0 occurrence dans le code) |
| Composition | 12/15 | **12/15** | `vue-m-sombre-plus.png`, `cycle2.log` | −2 : libellés de Plus tronqués (régression, P1-1). −1 : après toute confirmation lancée depuis une fiche (démarrage automatique, renommer, mode, redémarrer), la fiche se ferme et on revient à la liste (P2-3) |
| Hiérarchie | 12/15 | **13/15** | `c2-accueil.png` | −1 : sur la carte de l'échec, « Relancer » reste en citron alors qu'il échouera tant que le moteur n'est pas réparé ; la réparation est en verre (P3-1). −1 : les segments « Favoris » (Tâches, Machines) restent hors écran à 390 px |
| Actions et composants | 10/15 | **13/15** | `cycle2.log`, `cycle2b.log`, `focus.log` | −1 : « Réparer le moteur » est proposé sur un moteur présent et sur une machine occupée, sans conséquence pour la tâche en cours (P2-1). −1 : recherche : Entrée ne lance plus le premier résultat (régression, P2-2) ; « renommer », « reporter », « tout classer » et « expérience » ne trouvent rien |
| Cohérence esthétique | 9/10 | **9/10** | `c2-moteur-suivi.png`, `c2b-horsligne-machines-clair.png` | −1 : deux boutons « Fermer » (× et pilule) dans la feuille de suivi ; sinon cohérent dans les deux thèmes, interrupteurs désactivés bien grisés |
| Personnalisation et états | 7/10 | **9/10** | `cycle2.log` (hors ligne, ancien, chargement, vues enregistrées) | −1 : état contradictoire après « Réparer » sur MSI occupée (« Occupée », PPO « En cours » et moteur « Installation en cours » en même temps, `cycle2b.log` §2) ; et « Dernières valeurs » ne mémorise rien (`verifs.log`) |
| Responsive | 4/5 | **4/5** | `balayage.log` : 0 débordement sur 19 vues × 2 thèmes × 360/390/430/1280 ; rognage « Télécharger » réglé | −1 : les ellipses de Plus aux 3 largeurs iPhone |
| Accessibilité | 3/5 | **3/5** | `contraste.log` (3 852 textes actifs, minimum 4,76:1, 0 sous le seuil) ; flèches dans les onglets, rail, `inert` : corrigés | −1 : le focus tombe sur `BODY` après « Relancer » au clavier comme au toucher (`focus.log`), alors que `DIRECTION.md` dit l'avoir corrigé. −1 : Entrée dans la recherche (P2-2), qui casse aussi le parcours clavier « / , taper, Entrée » |
| **Total** | 77 | **87/100** | | |

---

## 3. Tâches exécutées (comptes réels)

| Tâche | Budget | iPhone | PC | Résultat |
|---|---|---|---|---|
| T1 Voir si tout tourne | 0 | 0 (verdict en bas à 142 px, « Relancer » en bas à 404 px) | 0 (en bas à 406 px) | Réussi |
| T2 Lire la cause | 1 | 0 (sur l'accueil), 1 (fiche) | 0 ou 1 | Réussi |
| T2 Relancer | 2 | 1 ou 2 | 1 ou 2 | Réussi |
| T2 Relancer ailleurs | 4 | 3 | 3 | Réussi |
| T3 Voir l'entraînement | 1 | 1 (18:47 entier) | 1 | Réussi |
| T3 Résultat d'éval | 2 | 2 | 2 | Réussi |
| T4 Pause d'une machine libre / occupée | 2 / 3 | 1 / 2 | 1 / 2 | Réussi |
| T5 Ajouter un ordinateur | 3 + envoi | 3 jusqu'au code, + 1 « Envoyer au PC », + 1 « Copier le code » | 3 | Réussi ; le partage iOS n'est pas branché |
| T6 Approuver | 3 | 2 (glisser, ou **toucher le pouce : corrigé**) | 2 | Réussi |
| Réparer le moteur depuis l'échec | – | 2 (Réparer, confirmer), suivi en 3 étapes, puis « Moteur de cloud-ovh-1 prêt » ; le bouton disparaît, la file dit « partent sur cloud-ovh-1 » | – | Réussi |
| Annuler la demande d'installation | – | 3 depuis l'accueil | – | Réussi, le moteur revient à « À réparer » |
| Installer sur PC salon (hors ligne) | – | « Installation demandée », démarrera à la reconnexion, « Annuler la demande » | – | Réussi |
| Menu machine (7 entrées sur MSI) | – | chaque entrée ouvre sa feuille et aboutit (mode et performances, demande en attente puis annulée ; console : sortie de démonstration ; renommer ; redémarrer ; créer une tâche avec MSI présélectionnée ; copier le lien) ; sur PC salon, 3 entrées grisées avec « Hors ligne » ou « Agent trop ancien » | – | Réussi |
| Démarrage automatique, versions en essai | – | interrupteur puis confirmation | – | Réussi ; la fiche se ferme ensuite |
| Reporter 1 h puis Défaire | – | 2 taps, verdict 3 → 2 → 3 | – | Réussi |
| Tout classer | – | 3 taps, « Tout tourne », Défaire ; grisé en lecture seule | – | Réussi |
| Fiche d'expérience | – | Tâches › Par expérience › Expérience it5 : priorité, pause et reprise, annulation confirmée ; lien depuis le lot 1 | – | Réussi |
| Jetons | – | Afficher, Révoquer puis « Révoquer aussi Portable Aubin » ou « Garder Portable Aubin », Réautoriser | – | Réussi |
| Raccourcis PC | – | – | `g` `m` → Machines ; Ctrl K et `/` → recherche ; `?` → aide | Réussi |
| Se déconnecter depuis la feuille Compte | – | 3 taps | – | Réussi (corrigé) |
| Créer une tâche en pause, après vérification | – | Tâches › Créer › Vérifier (MSI peut, les 3 autres non, avec leur raison) › Créer en pause › Créer | – | Réussi |

Console : 0 erreur et 0 avertissement sur tous les scripts. Flou : au plus 2 surfaces visibles au repos ou avec une petite feuille, 3 en défilant avec une feuille. 7 anciennes routes redirigées ; `#entrainements` ouvre maintenant la fiche PPO it5 sur iPhone.

---

## 4. Suivi des défauts du cycle 1

| Défaut (CRITIQUE-G3) | Statut | Preuve |
|---|---|---|
| P0-1 Actions de la fiche machine, moteur | **Corrigé, vérifié** | `cycle2.log`, `c2-fiche-cloud.png`, `c2-menu-pcsalon.png` |
| P1-1 Envoyer au PC, OFSI-Setup | **Partiel** | Feuille « Envoyer au PC » et ligne OFSI-Setup présentes ; `navigator.share` jamais appelé |
| P1-2 Toucher le pouce | **Corrigé, vérifié** | `glissiere.log` : couche finale `approve` ; défilement depuis la glissière OK (`defilement.log`) |
| P1-3 Raccourcis clavier | **Corrigé, vérifié** | `parcours-pc.log` |
| P2-1 Bouton mort de la feuille Compte | **Corrigé, vérifié** | `parcours-iphone.log` |
| P2-2 Hors ligne : état ancien, interrupteurs citron | **Corrigé, vérifié** | Tuiles « Inconnu · depuis 18:02 », en-tête « dernier état connu », interrupteurs à 38 % d'opacité (`c2-horsligne-machines.png`) |
| P2-3 Fraîcheur sur Tâches et Machines | **Corrigé, vérifié** | Bandeau « Données de 18:02 » |
| P2-4 « Annuler » collé à « Suspendre » | **Corrigé, vérifié** | Pied : « Suspendre » seul ; « Annuler l'entraînement PPO it5 » en zone dangereuse (`verifs.log`) |
| P2-5 « Redémarrer » en zone dangereuse | **Corrigé** | Zone : Arrêter et Révoquer seulement |
| P2-6 Trois pilules citron | **Corrigé** | « Voir la machine » en verre |
| P2-7 Focus, flèches, rail, `inert` | **Partiel** | Flèches, rail et `inert` corrigés (`rail.log` : plus d'arrêt de focus sans contour). **Focus après « Relancer » : toujours `BODY`** (`focus.log`) |
| P2-8 Contrat de tests | **Partiel** | `#tabbar`, `#fresh`, `#nt`, `#grp`, `.pc`, `#pmode`, `#am`, `#auauto` présents ; `[data-act=pc-menu]` absent alors que `CONTRAT.md` §4 le garde |
| P3-1 « Annuler » du message | **Corrigé** | « Défaire » |
| P3-2 Libellés de Plus sur 2 lignes | **Régression** | Remplacé par une ellipse, voir P1-1 ci-dessous |
| P3-3 Segments hors écran | **Partiel** | Le segment actif défile dans la vue ; « Favoris » reste caché au repos |
| P3-4 « Télécharger » rogné à 360 px | **Corrigé** | Plus signalé dans `balayage.log` |
| P3-5 Recherche (thème, notifications, déconnexion) | **Corrigé** | Mais d'autres actions restent introuvables (P2-2) |
| P3-6 Badge pendant le chargement | **Corrigé** | « aucun » |
| P3-7 `#entrainements` sur iPhone | **Corrigé** | Couche `detail`, id `ppo` |
| P3-8 « Matériel » sur 2 lignes | **Corrigé** | Valeur sous l'intitulé |
| §5.2 Fonctions manquantes | **Corrigé pour la plupart, vérifié** | Fiche d'expérience, Tout classer, Reporter 1 h, version du code, copier la configuration, préréglages, Vérifier, Créer en pause, mise à jour automatique, filtres et favoris des machines, jauges sur PC, Mettre en essai, jetons, journaux (période, type, machine, pause, export, plus ancien), Parties (tournois, direct), exports et classements de Résultats, feuilles d'Atelier, vues enregistrées (`ofsi-views` écrit puis supprimé). **Reste : mémoire des dernières valeurs (P2-4), « Installer l'application » introuvable (normal sans `beforeinstallprompt`)** |
| §7 Gate « perte de fonctionnalité » | **Levé** | |

---

## 5. Nouveaux défauts et défauts restants

### P1
**P1-1. Plus : les noms des pages sont tronqués par une ellipse (régression).**
Où : vue `#plus`, `.cr-row` (correction P3-2 du cycle 1).
Mesure (`verifs.log`, 390 px) : le libellé dispose de 109 px. « Versions du code » demande 141 px, « Pilotage automatique » 172, « Stockage et publication » 191, « Accès et jetons » 125. Même chose à 360 et 430 px (`balayage.log`).
Pourquoi : c'est le hub de navigation de l'iPhone, et le nom de page est l'information principale de la ligne.
Correction : mettre la valeur **sous** le libellé (`.cr-row .mr-t` avec `<b>` puis `<span>` en `--fs-meta`, comme `NC.row`), sans `text-overflow: ellipsis`. Ou, a minima, `white-space: normal` sur le libellé et `flex: 0 1 auto; max-width: 38%` sur `.row-v`.

### P2
**P2-1. « Réparer le moteur » sur une machine occupée ou un moteur sain.**
Où : `js/composants.js` (`engineCard`, cas `ok`), `js/feuilles.js` (`machineMenu`, l. 395, et feuille `engine`).
Observé : MSI reste « Occupée », PPO it5 « En cours » et le moteur « Installation en cours », tous en même temps (`cycle2b.log` §2). La confirmation ne parle pas de la tâche en cours.
Correction : si `S.m[id] === 'busy'`, la conséquence dit « PPO it5 s'arrête à son prochain point de reprise (212/300) pendant la réparation », et la validation suspend la tâche ; sur un moteur `ok`, renommer l'action en « Réinstaller le moteur » et la sortir de la ligne Moteur (garder seulement l'entrée du menu).

**P2-2. Recherche : Entrée ne lance plus le premier résultat (régression).**
Où : `js/app.js:428`. Le `return` du test `typing` (l. 416) passe avant ; « approuver » + Entrée laisse la recherche ouverte (`focus.log`).
Correction : traiter `e.key === 'Enter' && e.target.id === 'sr-in'` (et `add-name`) **avant** la ligne `if (!S.logged || S.layer || typing …) return;`. Ajouter aussi aux actions cherchables : Renommer, Reporter, Tout classer, Expérience it5.

**P2-3. La fiche se ferme après chaque confirmation lancée depuis elle.**
Où : `finish()` (`js/app.js`) appelé par `do-autostart`, `do-canary`, `do-rename`, `perf-apply`, `do-restart-m`, `do-engine` (vers le suivi).
Correction : mémoriser la couche d'origine (`S.back = S.layer` à l'ouverture d'une confirmation depuis une fiche) et la rouvrir dans `finish()` au lieu de `S.layer = null`.

**P2-4. « Dernières valeurs » ne retient pas les dernières valeurs.**
Où : formulaire de création. Après une tâche créée avec 123 mises à jour, le préréglage actif « Dernières valeurs » réaffiche « 300 », et rien n'est écrit dans `localStorage` (`verifs.log`).
Correction : écrire la saisie validée dans une clé `ofsi-last-task` (try/catch) et la relire comme valeurs grisées. Sinon, renommer le préréglage « Par défaut ».

**P2-5. Focus perdu après « Relancer » (non corrigé).**
Où : `render()` (`js/app.js:124`) : `focusKey` échoue en silence quand la carte a disparu.
Correction : `if (fk && !focusKey(fk)) { const n = $('.todo .c-title') || $('#app h1'); if (n) n.focus({ preventScroll: true }); }`.

**P2-6. « Envoyer au PC » n'utilise pas la feuille de partage d'iOS.**
Correction : `if (navigator.share) navigator.share({ title: 'Code OFSI', text: code }).catch(() => {}); else openLayer({ k: 'send' })`. La question Q3 de l'architecture (faire passer le code par un service tiers) doit être tranchée dans `CONTRAT.md`.

### P3
- **P3-1.** Carte de l'échec : « Relancer » (citron) échouera tant que le moteur est cassé. Mettre « Réparer le moteur » en citron tant que `engine.cloud === 'broken'`, et « Relancer » en verre.
- **P3-2.** Feuille de suivi d'installation : deux « Fermer » (× et pilule). Garder le × seul, et « Terminé » en citron une fois l'installation finie.
- **P3-3.** Segments Tâches et Machines : « Favoris » hors écran à 390 px. Le compte des favoris pourrait apparaître dans le titre, ou le segment passer dans le menu.
- **P3-4.** `[data-act=pc-menu]` absent du prototype alors que `CONTRAT.md` §4 le garde : l'ajouter sur le rond « … » de la fiche machine (`data-act="pc-menu"`).

---

## 6. Gates bloquants

| Gate | État |
|---|---|
| Perte de fonctionnalité critique | **Levé** : moteur et menu machine présents et fonctionnels ; le reste est dessiné ou déclaré dans `CONTRAT.md` |
| Données ou permissions altérées | OK : en lecture seule, 9 écritures sur 9 grisées sur iPhone ; Tout classer, Réparer et Classer grisés ; Reporter reste permis (classement local, comme dans l'existant) |
| Tâche impossible | OK |
| Action inaccessible | OK |
| Débordement critique | OK (0 débordement de page ; ellipses de Plus = P1, lisibilité, pas de perte d'accès) |
| Erreur non récupérable | OK (relance refusée → « Réessayer » réussit) |
| Absence de preuve | OK |

**Gate G3 : franchi, 87/100 sans bloquant.**

---

## 7. Avis sur `CONTRAT.md`

**Suffisant et crédible sur l'essentiel.**
- Les trois niveaux de traitement sont nets.
- Les 19 pages ont chacune leur place et leur traitement.
- Les groupes d'actions de l'inventaire ont chacun leur place.
- Les ids du contrat de tests sont listés, avec les ruptures assumées.
- Le plan en 7 lots a des propriétaires de fichiers.
- La déclaration « repris tel quel » couvre bien ce que je demandais : Comparateur, Parties, Pilotage, extensions de l'Atelier, Diagnostics.

**Ce qui manque ou est imprécis :**
1. **Fichiers oubliés ou partagés dans le plan.**
   - `live.js` (WebSocket, report local `ofsi-ack`, fraîcheur), `api.js` et `labels.js` côté données n'appartiennent à aucun lot, alors que `todo.js` (lot 1) dépend de `live.js`.
   - `operator.js` est donné au lot 2, mais il porte aussi les actions des machines (renommer, canari, arrêt, redémarrage, démarrage automatique, pause : inventaire §2.1) dont le lot 3 a besoin.
   - `shared.js` (carte machine) sert à l'Accueil (lot 1) et à Machines (lot 3).
   - Les lots 1 à 5 ne sont donc pas « disjoints ». Il faut attribuer `live.js` au lot 0 ou 1, et soit découper `operator.js` (tâches / machines), soit le figer au lot 0.
2. **Préférences.**
   - §3 dit `ofsi-ack` « gardé tel quel », alors que l'architecture §8 demande un schéma versionné (clé + date de début), relu sans perte.
   - Il manque la nouvelle clé des dernières valeurs du formulaire.
   - Le prototype écrit le thème sous `nc-theme` : préciser que l'application garde `ofsi-theme`.
3. **Décisions ouvertes non tranchées** : Q1 (jeton dans la PWA), Q2 (classement local non synchronisé), Q3 (partage du code d'enrôlement). Le contrat devrait reprendre le défaut retenu pour chacune.
4. **Critères d'acceptation par lot** : le contrat demande « tests existants, captures, zéro erreur ». Il ne reprend pas les budgets T1 à T6 ni les critères C1 à C7 de l'architecture (dont C2 : un compteur « à traiter » unique partout). Ajouter ces critères au lot 1 et au lot 6.
5. **Écarts entre le contrat et le prototype** : `[data-act=pc-menu]` (gardé dans le contrat, absent du prototype) ; `table.t` / `tr.rw` sur PC (gardés dans le contrat, alors que le prototype montre des lignes sur PC aussi) ; à aligner.
6. **Risques** (§6) : ajouter la PWA et le jeton (`sessionStorage` effacé par iOS), la compatibilité Safari (`color-mix`, `inert`, `dvh`, `mask-image`) et les clics fantômes (règle : ouvrir une couche au `click`, jamais au `pointerup`).

---

## 8. À corriger pendant l'intégration

**Dans le lot 0 (coque), en premier :**
1. P1-1 : libellés de Plus lisibles en entier.
2. P2-2 : Entrée dans la recherche.
3. P2-5 : focus de repli après une action qui retire l'élément.
4. `CONTRAT.md` : attribuer `live.js`, découper `operator.js` et `shared.js`, compléter les préférences et les critères d'acceptation.

**Dans les lots concernés :**
5. P2-1 (lot 3) : réparation du moteur sur machine occupée, avec conséquence et suspension.
6. P2-3 (lot 0, `ui.js`) : revenir à la fiche après une confirmation.
7. P2-4 (lot 2) : mémoire réelle des dernières valeurs.
8. P2-6 (lot 3) : `navigator.share` avec repli, après décision Q3.
9. P3-1 à P3-4.
10. Lot 6 : rejouer les scripts de `04-critique/g3-cycle2/` sur l'application réelle (mêmes comptes d'actions, mêmes 4 largeurs, 2 thèmes, 7 états), et tester sur un iPhone réel le flou, la glissière et la feuille de partage.
