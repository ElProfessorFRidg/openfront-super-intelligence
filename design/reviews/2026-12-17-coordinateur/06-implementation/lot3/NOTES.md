# Lot 3 : Machines, notes d'implémentation

Worktree : `/home/user/openfront-super-intelligence/.claude/worktrees/agent-a1fc1ae51dc157094` (branche `worktree-agent-a1fc1ae51dc157094`), base `c4f1b0c0` (reset de MA branche, le worktree était parti d'un `main` sans `distributed/`).
Fichiers écrits : `js/pages/machines.js` (réécrit, 3 tiers : liste, fiche, moteur ; dialogues Mode et Console conservés), `js/pages/fleet.js`, `css/machines.css`, et une ligne de `distributed/tests/ui_browser_check.js` (voir plus bas).
Scripts et captures (dépôt principal) : `shot.js`, `ev.js`, `capture-all.sh`, `parcours.js` (76 vérifications), `parcours-out.json`, `shots/p2-*` (2e passe, 390 / 768 / 1280 × sombre / clair), `avant/` (état d'avant).

## Liste avant / après (tout vérifié dans l'application réelle par `parcours.js`, sauf mention)
Liste
- [x] Filtres `#mf` Toutes, En ligne, Occupées, Hors ligne, Favoris (ajout des comptes) ; favoris (`data-act=fav`, tri : favoris puis problèmes d'abord) ; `#fl` ; `.pc`.
- [x] `#gt` « Parties : X/h… » gardé ; `gamesLine(w)` gardé (ligne sous la raison sur PC, dans l'onglet Performances sur iPhone).
- [x] « Ajouter un ordinateur » `#am` en tête (rangée citron du prototype) ; état vide « Aucun ordinateur » + bouton.
- [x] Vue d'ensemble (tableau) : **retirée** (U20, une seule vue par machine). Ses mesures vivent dans la fiche › Performances (carte « Disponibilité » : depuis quand, échecs 24 h, quarantaine, charge, RAM libre). `drawOverview` est conservé en export de `fleet.js` (un test de `test_training_view` le lit) mais dessine désormais cette carte.
- [x] Charge moyenne du parc `#tr` gardée (courbe de la session, 3 mesures minimum).
- [x] Mises à jour du worker `#au` : carte toujours visible (un test attend « Mises à jour du worker »), « N machines à mettre à jour » ou « Tout est à jour », une ligne par machine en retard avec « Mettre à jour » (une seule pilule citron), « Mise à jour automatique » `#auauto` en interrupteur. Prose retirée.
- [x] Révoquées (nouveau, lecture de `state.status.revoked_workers`), « Réautoriser » = `POST /api/v1/workers/{id}/control {action:'allow'}` (même appel que `admin.js` `wallow`). Section absente s'il n'y en a pas.
- [x] Tuile iPhone = `machineCard` (shared.js) : état, interrupteur, nom (bouton qui ouvre la fiche), étoile, raison ; mesures, étiquettes et débit masqués par CSS. Le « … » de la tuile est masqué sur iPhone (la place manque) : il est dans l'en-tête de la fiche. Ligne PC (≥ 900 px) construite dans `machines.js` : état, nom, raison ou tâche, jauges Processeur / Mémoire / GPU, interrupteur, étoile, « … ».
- [x] Bandeau Moteur dans la liste (`.rt-lines`, `[data-rt-state]`, `[data-act=rt]`) : **seulement** si l'installation est en cours ou si le moteur est en échec ou dégradé (évite les 3 « moteur inconnu » de U21). Bouton : « Suivre l'installation » (`rt`, ouvre le suivi) ou « Réparer » / « Installer le moteur » (`rt-fix`, confirmation directe : 1 action).
Fiche (tiroir ; `openMachine(id)` exporté, `?m=<id>` dans l'adresse l'ouvre)
- [x] Onglets Résumé, Performances, Journal (événements de la machine, `GET /api/v1/events` filtré sur `worker_id`), Mises à jour.
- [x] Résumé : état en grand + tâche (lien) ; ligne Moteur (Installer / Réparer / Suivre l'installation / Détails / Mettre à jour, voir P2-1 plus bas) ; interrupteurs Recevoir des tâches (pause sans confirmation si libre, avec la tâche et l'avancement si occupée), Démarrage automatique (`pc-as-on` / `pc-as-off`, « Annuler la demande » si en attente), Recevoir les versions en essai (`pc-canary-*`, confirmations existantes) ; Matériel (lignes vides masquées) ; Agent ; zone dangereuse : Arrêter le worker (si en ligne), Révoquer.
- [x] Menu « … » (liste et fiche) : Détails de la machine, Installer/Réparer/Réinstaller/Suivre le moteur, Créer une tâche pour cette machine, Mettre en pause / Reprendre, Mode et performances, Console à distance, Redémarrer le worker, Mettre à jour le worker, Renommer…, Recevoir / Ne plus recevoir les versions en essai, Copier le lien. En lecture seule : Copier le lien seulement.
- [x] Où sont passées les entrées de l'ancien menu : « Désactiver / Activer le démarrage automatique » et « Annuler la demande » → interrupteur et lien de la fiche ; « Arrêter le worker » et « Révoquer » → zone dangereuse de la fiche ; « Moteur : statut… » → ligne Moteur ; « Détails » → tuile.
- [x] Moteur (tiroir) : étapes Python / PyTorch / Node / Moteur / Dépendances, journal en direct `[data-rtlog]`, statut rapporté (pilote 581.15…), précédentes, Variante, Réparer, Installer (« Réinstaller le moteur » si le moteur est sain), Annuler la demande. Un seul bouton de fermeture.
- [x] Mode et performances (dialogue, `data-cancel`), Console à distance (dialogue, `button[data-copy=cmd|out|both|all]`, PIN, Désactiver, historique) : logique inchangée, styles en ligne remplacés par des classes, prose raccourcie.
- [x] Ajout d'un ordinateur en 2 étapes : nom proposé en grisé (« Ordinateur 5 », rien d'obligatoire), « Créer le code » ; code, « Envoyer au PC » (seulement si `navigator.share`, sinon Copier seul), « Copier », « Terminé » ; « Autres façons de brancher » (nom d'EXE, adresse, jeton, ligne de commande) ; lien OFSI-Setup seulement si `releases_url` est renseigné (vide en démonstration : non vu).

## Choix et écarts
- **P2-1** : réparer ou réinstaller le moteur d'une machine occupée annonce « <tâche> (212/300) est remise en file et reprendra depuis son point de reprise », bouton « Mettre en pause et réinstaller » ; l'effet est une pause de la machine (`pause`) puis la demande (le worker refuse d'installer pendant une tâche). Sur un moteur sain l'action s'appelle « Réinstaller le moteur » et n'est plus un bouton de la ligne Moteur (menu et pied du suivi seulement).
- **P2-6** : « Envoyer au PC » par `navigator.share({title:'Code OFSI', text: code})` ; aucun service tiers.
- `#au` garde le titre « Mises à jour du worker » (et non « À mettre à jour ») parce qu'un test navigateur le lit ; le compte « 2 machines à mettre à jour » est dans la même carte.
- L'état « sans nouvelles depuis 3 min » de l'architecture n'est pas fait (aucun seuil partagé dans le code ; le serveur bascule `online`).
- Textes : « Non rapporté » remplace « Inconnu : agent trop ancien » quand l'agent est récent (l'ancien texte était faux pour un agent 3.3 sans rapport système) ; « Agent trop ancien » seulement sous 1.8.
- La page n'est plus redessinée pendant qu'une fiche, un menu ou une feuille est ouvert (reprise sous 3 s) ; la fiche se ferme toute seule si la machine disparaît (révocation).
- Le clic sur l'interrupteur de la tuile est intercepté par la page (phase de capture) pour ne pas passer par la confirmation systématique de `workerControl`.

## Test `distributed/tests/ui_browser_check.js` : lignes changées
- Ligne 57 : `p.click('text=Activer le mode canari')` → `p.click('text=Recevoir les versions en essai')`. Rupture assumée (CONTRAT §4) : l'entrée du menu (machine éteinte) s'appelle maintenant ainsi ; allumée elle s'appelle « Ne plus recevoir les versions en essai ». Aucune autre ligne changée.
- `.pc [data-rt-state]` (ligne 59) : **la ligne n'est pas fausse**. Dans l'ancien code l'élément existait (`runtimeLines` de `shared.js`, `<span data-rt-state>`, rendu avec `full:true`) ; c'est l'inventaire qui se trompait. Le nouveau code le produit lui-même dans le bandeau Moteur de la liste (`machines.js`, `engineStrip`), avec le même libellé (`runtimeState`), et `.rt-lines` contient « Démarrage auto ». Test non modifié sur ce point.
- `test_training_view` lit `fleet.js` et exige `export async function drawOverview` : conservé (voir plus haut), test non modifié.

## Tests (exécutés dans le worktree)
- `NODE_PATH=$(npm root -g) python3 -m unittest distributed.tests.test_ui_browser distributed.tests.test_training_view distributed.tests.test_stats_js distributed.tests.test_realtime distributed.tests.test_replay distributed.tests.test_trace distributed.tests.test_rcmd_copy_browser distributed.tests.test_live_gph` : **Ran 73 tests in 98.2 s, OK (skipped=2)**. (Première exécution : 1 échec, `drawOverview` absent de `fleet.js` ; corrigé.)
- `parcours.js` (serveur de démonstration neuf) : **76/76 OK**. Il couvre : filtres et comptes, une seule vue par machine, favori, T4 (pause d'une machine libre : 1 clic sans confirmation, effet serveur ; machine occupée : confirmation avec la tâche et 212/300, Garder sans effet, puis effet), les 4 onglets, les 3 interrupteurs (canary confirmé, annulé, effet serveur), P2-1 (conséquence, Garder, effet : pause + demande, suivi, Annuler la demande, effet), les 11 entrées du menu et leur ouverture, Mode et performances (envoi, annulation de la demande, effet serveur), Console (`data-copy=all`), Redémarrer (confirmation), Mettre à jour le worker, Copier le lien, Renommer (effet), lien `?m=`, PC salon (hors ligne, moteur en installation, journal et pilote 581.15), Arrêter et Révoquer (confirmations qui nomment la conséquence, Garder), Révoquer réel puis Révoquées et Réautoriser (effet), `#auauto` (effet serveur), groupe « 2 machines à mettre à jour » (réponse de `/x/agent` simulée : la démonstration n'a aucun retard), T5 (3 actions, 0 saisie, jeton créé côté serveur, presse-papiers), `navigator.share` simulé, lecture seule, débordement et cibles ≥ 44 px à 360 / 390 / 430.
- Console : 0 erreur de page ; 1 ligne « 400 Bad Request » = refus de `POST /api/v1/x/agent/update` par le serveur de démonstration (« aucune version approuvée ne contient d'agent ») quand le parcours clique « Mettre à jour le worker » ; la page l'affiche en toast. Exclue explicitement du compte dans `parcours.js`.
- Captures `shots/p2-*` : 0 erreur JS, 0 débordement (390, 768, 1280, sombre et clair). Comparées au prototype (`m-machines`, `m-machine-moteur`, `m-machine-installation`, `m-machine-menu`, `m-confirmer-pause`, `m-ajouter-ordinateur`, `d-machines`) : mêmes rangée d'ajout, carte de mises à jour, segments, tuiles, état en grand, ligne Moteur, interrupteurs, zone dangereuse, feuille de pause. Corrections de la 2e passe : nom de tuile qui se coupait lettre à lettre (« … » masqué sur iPhone), barre de progression de la tuile (style en ligne, `!important`), quatre onglets qui tiennent à 360 px, « Agent trop ancien » affiché à tort sur un agent 3.3, entrée « Installer le moteur » sur un moteur détecté.

## Mesures
- T4 : machine libre 1 action (interrupteur), occupée 2 (interrupteur + confirmation). Depuis l'accueil : même interrupteur sur la tuile.
- T5 : « Ajouter un ordinateur », « Créer le code », « Copier » = 3 actions, 0 saisie (Terminé ferme).
- Réparer le moteur : 1 action (bouton du bandeau de la liste ou de la fiche) + confirmation.
- Débordement : 0 à 360, 390, 430 (liste et fiche), 768, 1280. Cibles interactives de la liste et de la fiche : toutes ≥ 44 px (interrupteurs : 56 × 44).

## Pas fait / limites
- Safari / iPhone réels non vus (Chromium seulement) ; `:has()` (tuile pleine largeur quand le bandeau Moteur est présent) : Safari ≥ 15.4, sans lui la tuile reste à demi-largeur.
- « Sans nouvelles depuis N min » (architecture §3.3) ; interrupteur Démarrage automatique non testé en bascule réelle (la démonstration n'a aucun agent qui rapporte un mode, l'interrupteur y est désactivé) ; lien OFSI-Setup non vu (`releases_url` vide) ; états du tableau `RT_LABEL` « degraded », « refused », « expired » écrits, non vus.
- Mode et performances et Console à distance gardent leur structure (formulaires longs) : seulement nettoyés.
- Pas de glisser pour confirmer sur Arrêter / Révoquer : les confirmations existantes (`workerControl`) sont gardées.

## Demandes aux autres lots (diffs proposés)
1. **Lot 2 (`operator.js`)** : `workerControl('pc-pause')` demande toujours une confirmation, même pour une machine libre (utilisé par l'accueil et `app.js`). Proposition : au début de `ops`, avant `ask` :
   ```js
   if (action === 'pc-pause' && !w.task) { try { await api(base, { action: 'pause' }); toast(w.name + ' est en pause.', 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') } return }
   ```
   et, si occupée, texte : `${w.task.name} (${step}/${total}) s'arrête à son prochain point de reprise, puis retourne en file.` Alternative sans toucher à `operator.js` : `app.js` appelle `toggleReceive(id)` exporté de `machines.js` pour `data-act=pc-sw`.
2. **Lot 2 (`operator.js`)** : `addMachine` / `showEnroll` gardent l'ancien flux (nom obligatoire, une seule étape) pour l'accueil, le « + » et Plus › Accès et jetons. Remplacer le corps de `addMachine` par le flux de `machines.js` (`addComputer` et `showCode`, 40 lignes, n'utilisent que `dialog`, `api`, `copy`, `connectCode`, `refreshAll`) et exporter `addMachine = addComputer` ; `showEnroll(token)` (bouton « Afficher » d'un jeton) peut appeler `showCode(token, label)`. Sinon l'accueil garde l'ancien flux en 4 actions avec saisie.
3. **Lot 1 (accueil)** : « Réparer le moteur » d'une carte d'échec de moteur absent : `import { repairRuntime } from './machines.js'` (exporté, confirmation qui annonce la conséquence si la machine est occupée, ouvre ensuite le suivi). `openMachine(id)` et `openRuntime(id)` gardés.
4. **Lot 0 (`shared.js`)** : rien d'obligatoire. Souhaitable : `machineCard` pourrait masquer son « … » selon la largeur au lieu de le laisser au CSS de chaque page, et `runtimeLines` (`full:true`) n'est plus utilisé par Machines (l'accueil n'utilise pas `full`) : candidat à suppression.
5. **Lot 5 (`admin.js`)** : la section « Machines révoquées » peut quitter Admin (affichée et réautorisable dans Machines).
