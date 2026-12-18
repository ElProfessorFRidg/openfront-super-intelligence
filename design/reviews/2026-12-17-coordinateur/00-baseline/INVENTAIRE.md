# Inventaire factuel — console « coordinateur » OpenFront SI (baseline)

Date : 2026-12-17 · Périmètre : `distributed/coordinator/web/` (index.html, app.css, js/*.js, js/pages/*.js), serveur `distributed/coordinator/` (server.py, realtime.py, ext_*.py, extensions.py), tests `distributed/tests/`.
Sans jugement ni recommandation. Lignes citées = numéros de ligne des fichiers sources (lignes très longues : cités au mieux). « non vérifié » = point non contrôlé.

---

## 1. Pages / routes

Routeur : hash `#/<clé>[/<id>][?params]` (app.js:52-61). Clé inconnue → `accueil`. Les 5 pages « ext » sont injectées par `loadExtensions()` (app.js:108-114) depuis `GET /api/v1/extensions` (server.py:423, extensions.py:38) ; elles sont insérées avant Diagnostics.

Barre mobile = `#tabbar` (app.js:29) : exclut `diagnostics, comparateur, donnees, versions, modeles, arene, pilotage, experiences` + toutes les pages ext (`window.__ofsiExtPages`). Restent : Accueil, Entraîn. (libellé court), Tâches, Machines, Journaux, Admin.

Raccourci `g` + lettre (app.js:96) : a=accueil, e=entrainements, r=experiences, t=taches, c=comparateur, o=modeles, p=arene, n=donnees, v=versions, i=pilotage, m=machines, j=journaux, d=diagnostics, x=admin. Aucun raccourci pour les 5 pages ext. Les champs `short` déclarés par ext_campaigns.py:416 (`"g c"`) et ext_registry.py:575 (`"g s"`) ne sont lus par aucun fichier web (grep `short` : seulement `dateStyle: 'short'`). Conflit déclaré : `g c` = Campagnes (ext) mais `g c` = Comparateur (app.js:96). Aide « Raccourcis » (app.js:89) : liste 13 libellés, n'inclut pas Pilotage (`i`).

| Clé | Libellé (PAGES) | Fichier (mount) | Sous-onglets / segments / sections | Endpoints appelés (méthode) | Barre mobile | `g` |
|---|---|---|---|---|---|---|
| accueil | Accueil | pages/home.js (l.36) | aucun ; KPI, Machines (`#mcount`, `#fl`), Activité (`#ac`), Alertes (`#al`), Expériences (`#ex`), Référence (`#inf`) | aucun appel direct (données via `state`, fournies par live.js) | oui | a |
| entrainements | Entraînements | pages/training.js (l.61) | filtre `#tf` : Toutes (all) / En cours (active) / Terminées (done) ; liste `.tr-item` ; paramètre `?t=` pré-sélectionne (l.62) | GET /api/v1/x/training?days=14&limit=40 ; GET /api/v1/x/training/{id}/series?points=500 ; GET /api/v1/x/machines/{wid}/hw-history?hours=N | oui (« Entraîn. ») | e |
| taches | Tâches | pages/tasks.js (l.22 ; tiroir openTask l.45) | groupes `#grp` (labels.js:15-18) : À suivre (follow), En cours (running), Prêtes (ready), Favoris (fav), Réussies (done), Échouées (failed), Toutes (all) ; recherche `#tq` ; tiroir : onglets Résumé / Métriques / Journal / Configuration (tasks.js:47) | GET /api/v1/tasks?status=…&limit=400 ; GET /api/v1/tasks/{id} ; GET /api/v1/tasks/{id}/metrics?n=600 | oui | t |
| experiences | Expériences | pages/experiments.js (l.51) | aucun onglet ; sections « Interventions requises », « Bloquées, en pause ou en reprise », « Expériences », « Échecs définitifs » (`#xa #xb #xe #xf #xk #xr #xu`) | GET /api/v1/x/experiments/overview ; POST /api/v1/events/ack {seqs} | non (exclu) | r |
| comparateur | Comparateur | pages/compare.js (l.16) | `#ct` : Courbes d’entraînement (curves), Évaluations (evals), Parties évaluées (games), Comparaisons appariées (paired), Ligue et champions (league), Qualité / coût (pareto), Carnet (notes) ; select coût `total/cpu/gpu` (`ui.cost`) | GET /api/v1/tasks?limit=500 ; GET /api/v1/tasks/{id}/metrics?n=800 ; GET /api/v1/aggregate/{eid} ; GET /api/v1/x/sequential/protocols ; GET /api/v1/x/reports/strata/{eid}/{key} ; GET /api/v1/x/reports/comparison/{eid}/{key} ; GET /api/v1/x/reports/league ; GET /api/v1/x/reports/pareto?cost= ; GET /api/v1/x/reports/checkpoints ; GET et POST /api/v1/x/notebook ; POST /api/v1/x/sequential/preregister ; GET /api/v1/artifacts ; GET /api/v1/artifacts/{sha} | non (exclu) | c |
| arene | Parties | pages/arena.js (l.152) | filtre type d’action `#ty` (Tous + types ATTACK…) ; sections « Comparaison des deux agents sur la même partie », « Duels et tournois » (`#atn`), « Décisions », « En direct » (`#lv*`), « Replay » (`#rp*`, canvas `canvas.rpc`, sélecteur de replay `#at`), « Parties et décisions » (`#arows`) | GET /api/v1/artifacts ; GET /api/v1/artifacts/{sha} ; GET /api/v1/tasks?limit=500 ; GET et POST /api/v1/x/arena/tournaments ; GET /api/v1/x/live/{id} ; POST /api/v1/x/live/{id}/start ; POST /api/v1/x/live/{id}/stop | non (exclu) | p |
| modeles | Modèles | pages/models.js (l.12) | aucun onglet ; recherche `#mq`, table `#mb` ; bouton téléchargement (fonction `download`, exportée) | GET /api/v1/artifacts ; GET /api/v1/champions ; GET /api/v1/tasks?limit=500 ; POST /api/v1/artifacts/{sha}/pin ; GET /api/v1/artifacts/{sha} (fetch Bearer, téléchargement) | non (exclu) | o |
| donnees | Données | pages/data.js (l.8) | filtre type d’artefact `#kf` (Tous + kinds) ; recherche `#dq` ; sections « Stockage » (`#sto`), « Stockage privé » (`#prv`) ; table `#db` | GET /api/v1/artifacts ; GET /api/v1/private-store ; POST /api/v1/artifacts/{sha}/pin ; téléchargement via models.js `download` | non (exclu) | n |
| machines | Machines | pages/machines.js (l.110) | filtre `#mf` : Toutes (all) / Favoris (fav) / En ligne (on) / Occupées (busy) / Hors ligne (off) ; blocs `#au` (mises à jour du worker), `#ov` (vue d’ensemble, fleet.js drawOverview), `#tr` (charge moyenne, sparkline) ; cartes `#fl` | GET /api/v1/x/agent ; POST /api/v1/x/agent/update ; POST /api/v1/x/agent/settings ; GET /api/v1/x/runtime/{id}?lines=300 ; POST /api/v1/x/runtime/{id}/install ; POST /api/v1/x/runtime/{id}/cancel ; GET /api/v1/x/perf/{id} ; POST /api/v1/x/perf/{id} ; POST /api/v1/x/perf/{id}/cancel ; GET /api/v1/x/rcmd/{id} ; POST /api/v1/x/rcmd/{id} ; POST /api/v1/x/rcmd/{id}/enable ; GET /api/v1/x/machines/overview ; GET /api/v1/x/machines/{id}/hw-history?hours= ; POST /api/v1/workers/{id}/control (via operator.js) | oui | m |
| journaux | Journaux | pages/logs.js (l.9) | formulaire `#lgf` : Niveau (`level`), Période (`period`, défaut 86400), Type, Tâche, Machine, Texte `#lq` ; pagination « Plus ancien » `#lo` ; pause `#lp` ; liste `#lr`, compteur `#lc` | GET /api/v1/logs?limit=300 ; GET /api/v1/logs?limit=300&before=… | oui | j |
| versions | Versions | pages/versions.js (l.7) | titres relevés : « Versions du code » (`#vb`), « Déploiement des EXE » (`#vfb`), « Agents des machines », « Historique » | GET /api/v1/versions ; GET /api/v1/tasks?limit=500 ; GET /api/v1/events?type=version_control&latest=1&limit=30 ; GET /api/v1/events?type=new_version&latest=1&limit=30 ; GET /api/v1/x/fleet ; POST /api/v1/versions/{id}/control | non (exclu) | v |
| pilotage | Pilotage | pages/pilot.js (l.13) | sections « Pilotage automatique » (select `#pmode`, `#ppause`, `#ptick`), « Propositions du superviseur », « Décisions enregistrées » (`#pd`), « Incidents » (`#pi`), « Pourquoi chaque machine est (in)active » (`#pw`), « Reste à calculer », « Stockage privé et publication » (`#ps`) | GET /api/v1/pilot ; GET /api/v1/incidents ; GET /api/v1/private-store ; POST /api/v1/pilot/control ; POST /api/v1/pilot/tick ; POST /api/v1/pilot/decisions/{id}/undo | non (exclu) | **aucun** dans la map (la touche `i` existe, app.js:96) |
| campagnes | Campagnes | pages/campaigns.js (l.15) — ext_campaigns.py:416 | aucun onglet ; « Nouvelle campagne » (champs `f_base`, `f_init`, `f_maps`…), « Campagnes scientifiques » (`#cl`), détail (`#cd`), aperçu (`#cp`) | GET /api/v1/x/campaigns/model ; GET /api/v1/x/campaigns ; GET /api/v1/x/campaigns/{id} ; POST /api/v1/x/campaigns/preview ; POST /api/v1/x/campaigns ; POST /api/v1/x/campaigns/{id}/cancel | non (ext) | aucun |
| calcul | Calcul | pages/compute.js (l.10) — ext_compute.py:7 | aucun onglet ; « Machines, mesures et recommandations », « Plusieurs tâches par PC (multi-slots) », « Simulateur d’ETA et de débit total » (`#cm #cs #cx`) | GET /api/v1/x/compute | non (ext) | aucun |
| suivi | Suivi | pages/governance.js (l.8) — ext_governance.py:25 | aucun onglet ; « Lots de livraison », « Registre ADR », « Suggestions » (formulaire `#ga…#gs`) | GET /api/v1/x/governance ; POST /api/v1/x/governance/suggestions | non (ext) | aucun |
| studio | Studio | pages/studio.js (l.23) — ext_registry.py:575 | onglets `#st` : Registre, Lignage, Actions, Pipelines, Qualité des données, Export / import ; filtre type `data-kind` (Tout + kinds) | GET /api/v1/x/registry?kind=&q= ; GET …/entry?sha= ; GET …/lineage?sha= ; GET …/actions ; GET …/presets ; GET …/quality?sha= ; GET …/export?sha= ; POST …/preset/submit ; POST …/preset/preview ; POST …/status ; POST …/action ; POST …/transform ; POST …/import (R = /api/v1/x/registry) | non (ext) | aucun |
| strategie | Stratégie | pages/strategy.js (l.13) — ext_strategy.py:16 | aucun onglet ; sections « Aperçu », « Expériences Studio », « Plan d'ablation », « Scénario », « Variantes du professeur », « Résultat réel enregistré (fixture) » | GET /api/v1/x/strategy ; POST /api/v1/x/strategy/validate ; POST /api/v1/x/strategy/plan ; POST /api/v1/x/strategy/confirm | non (ext) | aucun |
| diagnostics | Diagnostics | pages/diag.js (l.7) | aucun ; état général `#sc`, listes serveur `#ds` / session `#dn` | GET /api/v1/diagnostics ; ping WebSocket (live.js ping) | non (exclu) | d |
| admin | Administration | pages/admin.js (l.12) | onglets `#at` (admin.js:13) : Interventions (attention), Jetons d’enrôlement (tokens), Machines révoquées (revoked), Versions (versions), Expériences (experiments), Stockage & publication (storage), Décisions d’attribution (decisions) | GET /api/v1/events?attention=1&limit=500 ; GET /api/v1/enroll-tokens ; GET /api/v1/events?type=decision&latest=1&limit=40 ; + actions (§2) | oui (« Admin ») | x |

Page « fleet » : `pages/fleet.js` n’a pas de clé de route ; il exporte `drawOverview` (l.27) et `hwPanel` (l.39), utilisés par machines.js.

---

## 2. Actions

Règles transverses :
- Classe `admin-only` masquée en lecture seule à deux niveaux : CSS injecté `.admin-only{display:none!important}` (app.js:122) + `hidden=true` en JS (compteurs par fichier : admin 8, compare 6, studio 7, pilot 4, campaigns 4, machines 5, strategy 3, tasks 3, experiments 2, data 2, models 2, versions 2, shared 1, operator/app 1).
- `session.write` (écriture) conditionne aussi des menus et formulaires (29 occurrences).
- Toutes les opérations POST passent par `api()` (api.js:7-13, Bearer).
- « Confirmation » = `confirmDialog` (ui.js:41) sauf mention contraire.

### 2.1 Opérateur (js/operator.js)

| Libellé exact | Action / endpoint (méthode) | Réservé admin | Confirmation | Réf. |
|---|---|---|---|---|
| Ajouter un ordinateur / Créer le jeton | POST /api/v1/enroll-tokens {label} puis dialogue « Brancher un ordinateur » (code OFSI1-…) | oui (bouton `#am` admin-only ; palette si write) | non | operator.js:163-168 |
| Créer une tâche… / Créer une tâche | GET /api/v1/console (presets) ; POST /api/v1/console/preview (vérification PC, bouton « Vérifier les PC » `#chk`) ; POST /api/v1/console/tasks (bouton « Mettre en file » ou « Créer en pause » si `held`) | oui | non | operator.js:115-161 |
| Vérifier les PC | POST /api/v1/console/preview | oui (dans le formulaire) | non | operator.js:125, 141-150 |
| Renommer… (pc-rename) | POST /api/v1/workers/{id}/control {action:'rename', value} | oui (menu machine) | non (formulaire « Renommer ») | operator.js:20-25 |
| Mode canari : Activer / Désactiver le mode canari | POST …/workers/{id}/control {action:'canary', value} | oui | **oui** (texte d’avertissement canari) | operator.js:26-30 |
| Arrêter le worker (pc-stop) | POST …/control {action:'stop'} | oui | oui (danger) | operator.js:32 |
| Redémarrer le worker (pc-restart) | POST …/control {action:'restart'} | oui | oui | operator.js:33 |
| Activer / Désactiver le démarrage automatique (pc-as-on / pc-as-off) | POST …/control {action:'autostart_on' | 'autostart_off'} | oui | oui | operator.js:34-35 |
| Annuler la demande de démarrage auto (pc-as-cancel) | POST …/control {action:'autostart_cancel'} | oui | oui | operator.js:36 |
| Mettre ce PC en pause / Reprendre sur ce PC (pc-pause / pc-resume) | POST …/control {action:'pause' | 'resume'} | oui | oui (la fonction `confirmDialog` est appelée pour toutes les entrées de `ops`, l.42) | operator.js:37-38, 42 |
| Révoquer ce PC (pc-revoke) | POST …/control {action:'revoke'} | oui | oui (danger) | operator.js:39 |
| Limites (pc-limits → limitsDialog) | POST …/control {action:'limits', value} | — | — | **non atteignable** : `pc-limits` n’apparaît que dans operator.js:19 (aucun item de menu ne l’appelle) |
| Relancer une copie | POST /api/v1/tasks/{id}/copy {placement} (dialogue placement) | oui (tiroir tâche) | non | operator.js:90-101 ; tasks.js:60 |
| Déplacer… / Relancer sur… / Attribuer… | POST /api/v1/tasks/{id}/control {action:'placement', value} (dialogue placement, candidats GET /api/v1/tasks/{id}/placement?retry=1) | oui | non | tasks.js:61 ; operator.js:90-102 |
| Priorité | POST /api/v1/tasks/{id}/control {action:'priority', value} | oui | non | tasks.js:62 ; operator.js:57-62 |
| Version du code… | POST /api/v1/tasks/{id}/control {action:'version', value, why} | oui | non | tasks.js:63 ; operator.js:63-71 |
| Suspendre | POST /api/v1/tasks/{id}/control {action:'suspend', value:null} | oui | oui | tasks.js:64 ; operator.js:72, 74-75 |
| Annuler (tâche) | POST /api/v1/tasks/{id}/control {action:'cancel', value:null} | oui | oui (danger) | tasks.js:65 ; operator.js:72 |
| Copier le lien | copie presse-papiers (URL) | non | — | tasks.js:66 |
| Copier (config) | copie client de la configuration | non | — | tasks.js:86 |

### 2.2 Menu contextuel machine (`menu()`, ui.js:48 ; machines.js:18-24)

Déclenché par `data-act="pc-menu"` (bouton ⋯ dans `machineCard`, pages/shared.js:48-70 ; délégation app.js:103).

| Libellé exact | Action | Réservé admin (`session.write`) | Confirmation |
|---|---|---|---|
| Détails de la machine | drawer machine (openMachine) | non | — |
| Moteur : statut, installer, réparer… | drawer moteur (openRuntime) | non | — |
| Créer une tâche pour ce PC | createTask(id) | oui | non |
| Reprendre / Mettre en pause | workerControl pc-resume / pc-pause | oui | oui |
| Mode et performances… | perfDialog | oui | non |
| Console à distance… | consoleDialog | oui | non |
| Redémarrer le worker | pc-restart (si online et non stopping) | oui | oui |
| Désactiver / Activer le démarrage automatique | pc-as-off / pc-as-on (selon mode) | oui | oui |
| Annuler la demande de démarrage auto | pc-as-cancel (si `autostart_want`) | oui | oui |
| Arrêter le worker | pc-stop (danger) | oui | oui |
| Mettre à jour le worker | agentUpdate → POST /api/v1/x/agent/update {worker} | oui | non |
| Renommer… | pc-rename | oui | non |
| Activer / Désactiver le mode canari | pc-canary-on / off | oui | oui |
| Révoquer | pc-revoke (danger) | oui | oui |

(Tous les items sauf « Détails » et « Moteur » sont poussés dans un seul `if (session.write)`, machines.js:21-22.)

### 2.3 Tiroirs et dialogues machine (machines.js)

| Libellé exact | Action / endpoint | Réservé admin | Confirmation | Réf. |
|---|---|---|---|---|
| Ajouter un ordinateur (`#am`, `data-act="add"`) | addMachine (POST /api/v1/enroll-tokens) | oui | non | machines.js:112, 117, 122 |
| Installer le moteur / Réparer (carte `data-act="rt"`, tiroir `data-rti=0/1`) | POST /api/v1/x/runtime/{id}/install {variant, repair} | oui (carte) | **oui** (confirmDialog l.42) | machines.js:37-44, 89 |
| Suivre l’installation | ouvre le tiroir moteur | oui | non | shared.js:44 |
| Annuler la demande (tiroir moteur, `data-rtc`) | POST /api/v1/x/runtime/{id}/cancel | oui (pied `.admin-only`) | non | machines.js:86, 90 |
| Mettre à jour maintenant (`data-au`) | POST /api/v1/x/agent/update {worker} | oui | non | machines.js:105, 108 |
| Mise à jour automatique (case `#auauto`) | POST /api/v1/x/agent/settings {auto} | case `admin-only` | non | machines.js:103, 107 |
| Mode et performances (dialogue) : « Appliquer au PC » | POST /api/v1/x/perf/{id} {profile, slots…} | oui (menu) | non | machines.js:134-158 |
| Annuler la demande (dialogue perf, `data-cancel`) | POST /api/v1/x/perf/{id}/cancel | oui (menu) | non | machines.js:151 |
| Console à distance : « Activer » (formulaire #en, PIN) | POST /api/v1/x/rcmd/{id}/enable {on:true, pin} | oui (menu) | non | machines.js:186-210 |
| Désactiver (`data-off`) | POST /api/v1/x/rcmd/{id}/enable {on:false} | oui (menu) | non | machines.js:211 |
| Exécuter sur le PC (submit, désactivé si console non activée ou agent non supporté) | POST /api/v1/x/rcmd/{id} {kind, code, timeout} | oui (menu) | non | machines.js:195, 208 |
| Fermer / Retour | fermeture | — | — | machines.js:150, 195 |
| Copier la commande / Copier le résultat / Copier les deux / Copier tout l’historique / Copier | presse-papiers (clés `cmd`, `out`, `both`, `all`, retour « Copié ») | non | — | machines.js:162-206 |
| Détails : bouton Moteur dans le tiroir machine | ouvre tiroir moteur | non | — | machines.js:31 |

### 2.4 Tiroir tâche (tasks.js:45-111)

Libellés listés en §2.1 ; ajouts : « Copier le lien » (non admin-only) et « Copier » (config). Onglets : Résumé (`resume`), Métriques (`metrics` ; sélecteur `#mk`, graphique), Journal (`logs`), Configuration (`config`, lecture seule).

### 2.5 Accueil (home.js)

| Libellé | Action | Réservé admin | Confirmation |
|---|---|---|---|
| Reporter 1 h / 24 h (`data-act="snooze"`) | écrit `localStorage ofsi-ack` (live.js:46) | non | non |
| Cartes KPI cliquables (lien `#/machines`, `#/taches?g=failed`) | navigation | non | — |

### 2.6 Interventions, expériences, administration (admin.js, experiments.js)

| Libellé exact | Action / endpoint (méthode) | Réservé admin | Confirmation | Réf. |
|---|---|---|---|---|
| Acquitter les interventions (`#ack`) | POST /api/v1/events/ack {all:true} | **non** (pas de classe admin-only, bouton `#ack` admin.js:13-42) | oui « Tout acquitter » | admin.js:42 |
| Acquitter (`ack1`) | POST /api/v1/events/ack {seqs:[id]} | oui | non | admin.js:50 |
| Marquer comme traité (experiments.js) | POST /api/v1/events/ack {seqs:[n]} | oui | non | experiments.js (data-ack) |
| Nouveau jeton | addMachine → POST /api/v1/enroll-tokens | oui | non | admin.js:45 (`newtok`) |
| Afficher (jeton) | showEnroll (dialogue code de connexion, client) | non | — | admin.js:45 (`showtok`) |
| Révoquer (jeton) | POST /api/v1/enroll-tokens/{id}/control {action:'revoke', machines} ; second dialogue « Révoquer aussi les N machines » si N>0 | oui | **oui** (danger, 1 ou 2) | admin.js:46 |
| Réautoriser (jeton) | POST /api/v1/enroll-tokens/{id}/control {action:'allow', machines} ; dialogue si N>0 | oui | oui (si N>0) | admin.js:47 |
| Réautoriser (machine révoquée) | POST /api/v1/workers/{id}/control {action:'allow'} | oui | non | admin.js:48 |
| Approuver / Canari / Révoquer (version, admin) | POST /api/v1/versions/{id}/control {action:'approve'|'canary'|'revoke'} | oui | revoke : oui | admin.js:49 |
| Approuver / Canari / Révoquer (page Versions) | POST /api/v1/versions/{id}/control {action: data-do} | oui | **non** (aucune confirmation dans le gestionnaire) | versions.js:31 |
| Priorité (expérience) → « Enregistrer » | POST /api/v1/experiments/{id}/control {action:'priority', value} | oui | non | admin.js:52-53 |
| Annuler (expérience) | POST /api/v1/experiments/{id}/control {action:'cancel', why} | oui | oui (danger) | admin.js:56 |
| Mettre en pause / Reprendre (expérience) | POST /api/v1/experiments/{id}/control {action:'pause'|'resume'} | oui | non | admin.js:57 |
| Lancer le ménage | POST /api/v1/gc {} | oui | oui | admin.js:58 |
| Publier maintenant | POST /api/v1/publish/flush {} | oui | non | admin.js:59 |
| Épingler / Désépingler (artefact, données et modèles) | POST /api/v1/artifacts/{sha}/pin {pinned} | oui | non | data.js:34 ; models.js |
| Copier l’empreinte | copie client | non | — | data.js ; models.js |
| Télécharger (icône, libellé non vérifié) | fetch GET /api/v1/artifacts/{sha} (models.js `download`) | non | — | data.js:34 ; models.js |
| Évaluer (modèle) | createTask préréglé « eval » (dialogue, puis POST /api/v1/console/tasks) | oui | non | models.js (data-do=eval) |

### 2.7 Journaux (logs.js)

| Libellé | Action | Réservé admin | Confirmation |
|---|---|---|---|
| Filtrer (submit `#lgf`) | GET /api/v1/logs?… | non | — |
| Plus ancien (`#lo`) | GET /api/v1/logs?before=… | non | — |
| Pause (`#lp`) | suspend l’ajout en direct (WebSocket events, live.js onEvents) | non | — |
| Exporter (JSONL expurgé) (`#le`) | export client | non | — |
| Lien de la vue (`#ll`) | copie URL avec filtres | non | — |

### 2.8 Comparateur (compare.js)

| Libellé exact | Action / endpoint | Réservé admin | Confirmation |
|---|---|---|---|
| Corriger (note) | POST /api/v1/x/notebook (avec `corrige`) | oui (admin-only) | non |
| Préenregistrer le protocole | POST /api/v1/x/sequential/preregister {experiment, group, alpha, beta, p1, max_discordant} | oui | non |
| Ajouter la note / Ajouter la correction (`#na`) | POST /api/v1/x/notebook {kind, ref, text, corrige?} | **non** (bouton sans admin-only) | non |
| Annuler la correction (`#nc`) | état client | non | — |
| Noter dans le carnet | ouvre l’onglet Carnet pré-rempli | non | — |
| Heatmap / Classement / Graphique PNG et SVG | export client | non | — |
| Rapport HTML / Rapport Markdown | export client (endpoint non vérifié) | non | — |
| Exporter CSV / Exporter JSON (`#xc #xe #xg #xj #xp`) | export client | non | — |
| Afficher plus (`#gmore`) | pagination client | non | — |

### 2.9 Parties (arena.js)

| Libellé | Action / endpoint | Réservé admin | Confirmation |
|---|---|---|---|
| Créer le tournoi (`#tc`) | POST /api/v1/x/arena/tournaments {name, base_task, agents} | **non** (pas de classe admin-only) | non |
| Lancer en direct (`lvgo`) | POST /api/v1/x/live/{id}/start | désactivé si lecture seule (`disabled`, arena.js inline) | non |
| Arrêter le direct (`#lvx`) | POST /api/v1/x/live/{id}/stop | non vérifié | non |
| Afficher plus (`#am`), CSV (`#ax`), lecture/pause/vitesse/zoom (`#rpp #rz0 #rzi #rzo`) | client | non | — |

### 2.10 Pilotage (pilot.js)

| Libellé | Action / endpoint | Réservé admin | Confirmation |
|---|---|---|---|
| Mode automatique (select `#pmode`) | POST /api/v1/pilot/control | `disabled` si lecture seule (pilot.js) | **oui** si passage à « auto » (pilot.js:50) |
| Mettre l’automatisme en pause / Reprendre l’automatisme (`#ppause`) | POST /api/v1/pilot/control {paused} | oui | non |
| Observer maintenant (`#ptick`) | POST /api/v1/pilot/tick | oui | non |
| Annuler (décision, `data-undo`) | POST /api/v1/pilot/decisions/{id}/undo | oui | non |

### 2.11 Stratégie (strategy.js)

| Libellé | Action / endpoint | Réservé admin | Confirmation |
|---|---|---|---|
| Valider le scénario (`#sc-val`) | POST /api/v1/x/strategy/validate {scenario} | non | non |
| Prévisualiser (`#ab-prev`) | POST /api/v1/x/strategy/plan (sans soumission) | non | non |
| Créer les tâches (`#ab-sub`) | POST /api/v1/x/strategy/plan (submit) | oui | **oui** |
| Confirmer ce bras (`data-confirm`) | POST /api/v1/x/strategy/confirm {arm, base, seeds, submit, held, scenario?} | oui | **oui** |

### 2.12 Studio (studio.js)

| Libellé | Action / endpoint | Réservé admin | Confirmation |
|---|---|---|---|
| Lancer (`#ago`) | POST /api/v1/x/registry/action {…} (type d’action : Retry, Reproduction, Prolongation, Warm-start, Extension d’évaluation) | oui | **oui** (« Créer la tâche ») |
| Ajouter au journal de statut (`#nset`) | POST /api/v1/x/registry/status {sha, status, why} | oui | non |
| Aperçu et budget (`#pvw`) | POST /api/v1/x/registry/preset/preview | **non** | non |
| Soumettre la campagne (`#psub`) | POST /api/v1/x/registry/preset/submit | oui | **oui** |
| Transformer (nouvel artefact versionné) (`#tgo`) | POST /api/v1/x/registry/transform {sha, params} | **non** (sans classe admin-only) | non |
| Vérifier et importer (`#igo`) | POST /api/v1/x/registry/import {manifest, file_b64?} | **non** (sans classe admin-only) | non |
| Exporter le manifeste (`#xgo`) | GET /api/v1/x/registry/export?sha= | non | non |

### 2.13 Campagnes (campaigns.js) et Suivi (governance.js)

| Libellé | Action / endpoint | Réservé admin | Confirmation |
|---|---|---|---|
| Aperçu (sans rien créer) (`#cprev`) | POST /api/v1/x/campaigns/preview | non | non |
| Lancer la campagne (`#cgo`, actif après aperçu valide) | POST /api/v1/x/campaigns | non (sans classe) | **oui** |
| Détail (`data-open`) | GET /api/v1/x/campaigns/{id} | non | non |
| Annuler la campagne (`data-cancel`) | POST /api/v1/x/campaigns/{id}/cancel | oui | **oui** |
| Déposer la suggestion (submit) | POST /api/v1/x/governance/suggestions | non vérifié | non |

### 2.14 Diagnostics et calcul

| Libellé | Action | Réservé admin | Confirmation |
|---|---|---|---|
| Relancer les tests (`#dr`) | GET /api/v1/diagnostics + ping WebSocket | non | non |
| Copier le rapport (`#dc`) | copie JSON sans jeton | non | — |
| Copier la recommandation (limits.json) (compute.js) | copie client | non | — |

### 2.15 Menus globaux et palette (app.js)

Boutons de l’en-tête : recherche « Rechercher ou commander » `#pal` (Ctrl K), cloche `#bell` (→ accueil), thème `#th`, déconnexion `#out`.

Palette (app.js:65-75) — entrées : « Aller à <page> » (toutes les pages, ext incluses) ; « Erreurs des dernières 24 h » (→ journaux?level=error) ; « Tâches échouées » (→ taches?g=failed) ; « Interventions requises » (→ experiences) ; « Actualiser maintenant » (événement ofsi:refresh + alertes) ; « Basculer le thème clair / sombre » ; « Activer / Désactiver les notifications » ; « Copier le lien de cette vue » ; « Enregistrer cette vue… » (prompt, `ofsi-views`) ; « Afficher les raccourcis clavier » ; « Se déconnecter » ; **si écriture** : « Créer une tâche… », « Ajouter un ordinateur… » ; « Machine : <nom> » (openMachine) ; « Tâche : <nom> » (60 premières) ; « Vue : <nom> » et « Supprimer la vue : <nom> » ; « Installer l’application » (si beforeinstallprompt).

Palette : input `#pq` (`.pal input`), liste `#pl` (`role=listbox`), 40 résultats max, flèches/Entrée/Échap.

Raccourcis : Ctrl/⌘ K ; `g`+lettre (§1) ; `/` → journaux + focus `#lq` ; `?` → aide ; Échap (ferme tiroir/dialogue/menu/palette).

---

## 3. Composants partagés

**js/ui.js** — `closeAll` (l.25) ferme toutes les couches ; `drawer({title, sub, badges, tabs, body, footer})` (l.26) tiroir droit `aside.drawer` avec onglets optionnels, retourne `body/footer/setBadges/setSub/onTab` ; `dialog({title, body, footer, wide})` (l.36) fenêtre `section.dlg` ; `confirmDialog({title, text, ok, danger})` (l.41) → Promise<boolean> ; `menu(anchor, items)` (l.48) menu contextuel avec flèches et fermeture au clic extérieur. Interne : piège de focus et Échap (l.5-24).

**js/util.js** — `$`, `$$` (l.2-3) sélecteurs ; `esc` (l.5) échappement HTML ; `raw` / `Raw` (l.6-7) contenu non échappé ; `h` (l.9-16) template tagué qui échappe les valeurs ; `LS` (l.17-20) get/set JSON sur localStorage ; `num`, `pct` (l.22-23) formats fr-FR ; `dt`, `hm` (l.24-25) Intl dates ; `ago` (l.26) « il y a … » ; `dur` (l.35) durée ; `bytes` (l.41) taille ; `icon(name)` (l.58) SVG inline ; `toast(msg, kind)` (l.59) ; `copy(text, msg)` (l.64) presse-papiers ; `debounce` (l.67) ; `paint(el, html)` (l.70) rendu avec conservation du focus (`data-k`) et court-circuit si HTML identique ; `clearPaint` (l.78) ; `favs`, `isFav`, `toggleFav` (l.82-84) favoris par type ; `star(kind, id)` (l.85) bouton favori.

**js/charts.js** — `spark(vals, opts)` (l.5) sparkline SVG ; `gauge(label, frac, text, opts)` (l.12) jauge ; `lineChart(el, pts, opts)` (l.17) courbe SVG ; `SERIES` (l.40) palette de séries ; `multiLine(el, series, opts)` (l.42) ; `chartSvgText(el)` (l.64) ; `exportChart(el, fmt, name)` (l.70) export PNG/SVG ; `scatter(el, pts, opts)` (l.80) nuage de points.

**js/pages/shared.js** — `badge(s, label)` (l.8) pastille d’état ; `progressOf(t)` (l.9) ; `progressBar(t, compact)` (l.16) ; `taskLabel` (l.23) ; `kindLabel` (l.24) ; `RT_ACTIVE` (l.26) ; `runtimeState(w)` (l.27) ; `autostartShort(w)` (l.39) ; `machineCard(w, {full, write})` (l.48, classe `card pc`) ; `empty(msg, icon, action)` (l.71) ; `perfLine(w)` (l.74) ; `METRIC_FR` (l.81) ; `fmtMetric(k, v)` (l.96) ; `explainTask(t)` (l.116) ; `trendText(k, first, last)` (l.145) ; `explainCard(t, trend)` (l.150).

**js/live.js** — `f()` (l.5) état fraîcheur ; `onEvents(fn)` (l.7) abonnement aux événements ; `start()` (l.9) ; `stop()` (l.13) ; `ping()` (l.28) ; `loadAlerts()` (l.40) ; `ackMap()` (l.45) ; `snooze(key, sec)` (l.46) ; `visibleAlerts()` (l.47) ; `notifOn()` (l.49) ; `toggleNotifications()` (l.63).

**js/api.js** — `session` (l.2) ; `setToken` (l.4) ; `onAuthLost` (l.6) ; `api(path, body, {timeout, method})` (l.7-13) ; `state` (l.15) ; `subscribe` / `emit` (l.16-17) bus de rafraîchissement ; `setStatus(s)` (l.18) historique 120 points ; `loadOf(w)` (l.29).

**js/labels.js** — `STATUS` (l.2) ; `KINDS` (l.7) ; `PC_STATES` (l.8) ; `DEVICE_MODES` (l.9) ; `deviceModeText(t)` (l.11) ; `DEVICES` (l.12) ; `ACTIVE`, `TERMINAL` (l.13-14) ; `GROUPS` (l.15-18) ; `EVENTS` (l.20) ; `eventInfo(e)` (l.31) ; `sevFamily(e)` (l.32) ; `pcState(w)` (l.33).

**js/stats.js** — `Z95` (l.2) ; `wilson(k, n)` (l.4) intervalle de Wilson ; `mcnemarExact(b, c)` (l.10) ; `pairedDiff(b, c, n)` (l.17) ; `ema(vals, w)` (l.23) ; `mean` (l.27) ; `protocolKey(p)` (l.29) ; `toCsv(rows, cols)` (l.32) ; `parseProtocol(k)` (l.37) ; `filterProtocols(keys, f)` (l.39) ; `paretoFront(points)` (l.43) ; `inlineVars(text, getVar)` (l.48) ; `svgStandalone(svg, opts)` (l.52) ; `heatFill(p)` (l.62) ; `tableSvg(opts)` (l.70) ; `sprtBounds(alpha, beta)` (l.91) ; `sprt(b, c, opts)` (l.94) ; `dagSvg(nodes)` (l.101).

---

## 4. Tokens de design (app.css, 113 lignes)

**Variables** (`:root`, l.2-9, sombre par défaut) : `--bg #0a0e13`, `--bg2 #0e141b`, `--card #121a23`, `--card2 #17212c`, `--line #1f2b38`, `--line2 #2c3b4c`, `--fg #e9eff6`, `--fg2 #a9b7c7`, `--fg3 #7a8a9d`, `--acc #4fd1c5`, `--acc2 #2fa99e`, `--accink #04201d`, `--accbg`, `--ok #4ade9a`, `--okbg`, `--warn #f5b955`, `--warnbg`, `--err #ff7a88`, `--errbg`, `--info #7db9ff`, `--infobg`, `--vio #b8a1ff`, `--shadow`, rayons `--r 12px`, `--r2 8px`, `--r3 6px`, `--side 244px` (l.9 ; 68px ≤900px, l.98).

**Clair** : `:root[data-theme=light]` (l.11) redéfinit bg, cartes, texte (`--fg #122033`), accent `--acc #0b7f76`, etc. Bloc `@media(prefers-color-scheme:light){:root[data-theme=system]…}` (l.13) : le thème « system » existe en CSS, mais l’interface ne bascule qu’entre clair et sombre (app.js:34).

**Polices** : `--font` = ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto… (aucune ressource externe, commentaire l.1) ; `--mono` = ui-monospace, Cascadia Code, SF Mono, Menlo, Consolas.

**Breakpoints** (`@media`) : `max-width:1100px` (l.97, grilles 2 colonnes, split 1 colonne) ; `900px` (l.98, rail latéral 68px, libellés masqués) ; `700px` (l.99, barre latérale masquée, `.tabbar` visible en bas, `.view` padding-bottom 84px ; l.113 : tr-list, table.ov colonne 6 masquée) ; `420px` (l.101, KPI 2 colonnes) ; `prefers-reduced-motion:reduce` (l.102).

**Classes de premier niveau (familles)** :
- Base : `body`, `h1–h4`, `p`, `a`, `code, .mono`, `:focus-visible`, `[hidden]`, `.sr`, `.mut .dim .ok .warn .err .info`.
- Shell : `#login`, `.login-card`, `.shell`, `.side`, `.logo`, `.nav` (`a`, `[aria-current=page]`, `.n`, `.n.hot`), `.main`, `.top` (`.crumb`, `.sp`), `.view`, `.banner`, `.tabbar`, `.search`, `.foot`.
- Boutons : `.btn` (`.pri`, `.dng`, `.ghost`, `.sm`, `.ic`), `.ico`.
- Badges / états : `.badge` (`.ok .warn .err .info`), `.dot`, `.alert` (`.al-warning .al-info .al-error`), `.stack`, `.bar` (`>i`), `.gauge`, `.live`, `.hot`.
- Cartes / grilles : `.card` (`.card-h`, `.card>header`), `.grid`, `.g2 .g3 .g4 .g5`, `.split`, `.fleet`, `.kpi` (`.l .v`), `.kpis`, `.pc` (`.meta`), `.tags`, `.task-line`, `.score` (`.big`), `.empty`, `.sk` (squelette), `.tl` (`.e`, `.ev-i`), `.trp`, `.why`, `.tip`.
- Tableaux : `.tbl-wrap`, `table.t` (`th`, `td`, `tbody tr.rw`), `table.ov` (`tr[data-machine-row]`, `.ov-m`), `td[style*=background]`.
- Formulaires : `input, select, textarea`, `input[type=checkbox]`, `label.f`, `.ff`, `.row`, `.bar-tools`, `.seg` (`button`, `[aria-pressed]`), `#tq`, `.chk` (diagnostic), `.nm`, `.sub`, `.mono`.
- Tiroir / dialogue / menu / toasts / palette : `.scrim`, `.drawer` (`>header`, `.body`, `footer`), `.tabs` (`button`), `.dlg` (`>header`, `.body`, `footer`), `.menu`, `.toasts`, `.toast`, `.pal` (`input`).
- Divers : `pre.json`, `dl.facts`, `.chart` (`svg`, `.tip`), `kbd`, `.spark`, `.tr-list`, `.tr-item[aria-pressed]`, `.tr-charts`, `.tr-chart` (`figcaption`), `.rpi`? (classe utilisée dans arena.js, non vérifiée en CSS), `.admin-only` (injecté par JS, app.js:122).
- Animations : `@keyframes in, pulse, fade, sk`.

Note : la grille `.g5`/`.kpis` et `.fleet` sont des classes génériques, pas de tokens par composant.

---

## 5. Préférences et persistance

**localStorage** (`LS` = JSON, util.js:17-20 ; accès directs notés) :

| Clé | Contenu | Écrit / lu | Réf. |
|---|---|---|---|
| `ofsi-theme` | `'dark'` ou `'light'` (`data-theme` sur `<html>`) ; lu aussi par un script inline avant le rendu | app.js:33 ; index.html:5 | — |
| `ofsi-fav` | objet `{ <type>: [ids] }` ; types utilisés : `machines`, `tasks` | util.js:81-84 | — |
| `ofsi-last` | `{ t, summary }` : dernier état connu pour la bannière hors ligne | app.js:47, 50 | — |
| `ofsi-views` | tableau `[{ name, hash }]` : vues enregistrées (hash `#/page?…`) | app.js:73, 77 | — |
| `ofsi-ack` | `{ <clé alerte>: expiration (s) }` : alertes reportées | live.js:45-47 | — |
| `ofsi-notif` | booléen : notifications navigateur activées | live.js:49, 65-67 | — |
| `ofsi-notified` | `{ <clé>: horodatage }` : anti-doublon des notifications (cooldown 1800 s) | live.js:55-61 | — |

**sessionStorage** : `ofsi_tok` — jeton Bearer, effacé à la déconnexion (api.js:3-4). Le jeton n’est jamais dans l’URL (realtime.py:4 ; sous-protocole WebSocket).

**Paramètres d’URL / hash** :
- `#/<page>/<id>` : `taches/<id>` ouvre le tiroir tâche (app.js:60 ; tasks.js:45).
- `?g=` : groupe de tâches (tasks.js:23 ; valeurs de GROUPS : follow, running, ready, fav, done, failed, all) — utilisé par KPI « Échouées » (home.js) et palette.
- Journaux (logs.js:10) : `level`, `period` (défaut 86400), `type`, `task`, `worker`, `q`.
- Entraînements (training.js:62) : `t` = identifiant de tâche sélectionnée.
- Journaux depuis la palette : `level=error`.
- `go()` (app.js:53) reconstruit le hash ; `taches` sans id remplace le hash à la fermeture du tiroir (tasks.js:49).
- Les autres pages (comparateur, arène, studio…) ne lisent pas de paramètre d’URL (non vérifié hors ceux listés).

---

## 6. Tests existants liés à l’UI — contrat

### 6.1 `distributed/tests/test_ui_browser.py` + `ui_browser_check.js` (Chromium/Playwright, ignoré si absent)

Données injectées par le test (serveur réel, fixtures) : machine « PC-demo », tâches « Tâche de démonstration », « Éval professeur », « Éval aléatoire », « Replay A/B », « A contre B », artefacts, version `abcdef12`, moteur en cours d’installation.

**Sélecteurs / id / classes (`ui_browser_check.js`)** :
- Connexion : `#tok`, `#lf button[type=submit]`, `#lerr` (texte d’erreur), `#app:not([hidden])`.
- En-tête : `#fresh` (texte « ● En direct »), `#banner` (hors ligne), `#th` (thème), `#tabbar` (visible), `#nt` (bouton « créer » absent en lecture seule).
- Accueil : `.pc` (cartes machine, compte = 1).
- Clavier : séquences `g t`, `g j`, `Control+k`, `Enter`, `Escape`, `/`.
- Journaux : `#lr` (liste, texte « Tâche échouée », « SECRET » absent), `#lq` (champ texte), `#lgf button[type=submit]`, `#lc` (compteur).
- Palette : `.pal input`.
- Diagnostics : `.chk` (éléments de diagnostic).
- Tâches : `tr.rw` (texte « démonstration », « Éval professeur »), `#grp [data-g=all]`, `#grp [data-g=fav]`, `tr.rw [data-act=fav]`, `.drawer`, `.drawer [data-tab=metrics]`, `.drawer .chart svg`, `.drawer .tip`, `.drawer [data-do=version]` (attendu 0 sur tâche réussie).
- Comparateur : `#mc svg`, `#ct [data-t=evals | paired | notes | games]`, `table.t tbody tr`, `.kpi .v`, `#cv > section.card`, `#cv summary` (texte « Protocole séquentiel »), `#na`, `#nt` (carnet), `#cv table.t`, `#cv .card`, `#cv .gauge`.
- Studio : `[data-tab=pipelines]`, `#pvw`, `#pp option`.
- Modèles / Données / Versions / Pilotage : `#mb tr:has(.mono)`, `#db tr:has(.mono)`, `#vb tr:has(.mono)`, `#pw tr:has(.nm)`, `#pmode` (valeurs `dry`, `off`).
- Machines : `.pc [data-act=fav]` (`[aria-pressed=true]`), `.pc [data-act=pc-menu]`, texte « Renommer… », « Activer le mode canari », `#rn input[name=name]`, `#rn button[type=submit]`, `#fl` (texte « PC-renommé »), `#au:not([hidden])` (texte « Mises à jour du worker »), `.pc [data-rt-state]` (**voir §6.3**), `.pc .rt-lines` (texte « Démarrage auto »), `.pc [data-act=rt]`, `.drawer [data-rtlog]` (texte « Collecting torch », « pilote 581.15 »), `.dlg button.pri` / `dialog button.pri` / `[role=dialog] button.pri`.
- Arène : `#tl svg`, `#av svg` (≥3), `#av table.t tbody tr` (>5), `#av` (texte « Première divergence à la décision 3 », « accepté », « inconnu », « troupes demandées »), `#at` (sélecteur de replay, option « Replay A/B »), `canvas.rpc` (≥2, couleurs), `.rpi` (texte « décision 40 »), `#rps` (curseur), `#rpp` (lecture/pause), `.rpt` (infobulle), `#rzi` (zoom), `#arows tr` (attribut `data-d`), `#atn .card-h` (texte « Duels et tournois »).
- Admin : `#at button` (onglets), `#at [data-t=experiments]`, `#av [data-do=ack1]`, `#av [data-do=eprio]`, `#ep input[name=p]`, `#ep button[type=submit]`.
- Thème / PWA : `document.documentElement.dataset.theme` (= light après clic), `link[rel=manifest]`, `navigator.serviceWorker.getRegistration()`.
- Hors ligne : `ctx.setOffline` ; texte `#fresh`.
- Mobile (390×844) : `document.documentElement.scrollWidth` (pas de défilement horizontal), `#tabbar`.
- Lecture seule : contexte avec jeton lecture, `#nt` non visible.
- Sortie finale : `js errors: []` (aucune erreur JS / console hors 401).

**Textes attendus par `test_ui_browser.py` (l.71, assertions `assertIn`)** : `fresh: ● En direct`, `machines on home: 1`, `hash: #/taches`, `live row ok`, `filtered: 1`, `secret leaked: false`, `diag items:`, `tooltip:`, `drawer closed: 0`, `theme: light`, `sw: true`, `offline: true`, `hscroll: false`, `tabbar visible: true`, `read-only create button visible: false`, `compare curves: 1`, `compare eval rows: 2`, `compare paired cards: 2`, `compare sequential block: 2`, `compare notebook form: 1`, `studio pipelines presets: 2`, `compare heatmap rows: 4`, `compare usage bars: 3`, `models rows: 1`, `data rows: 7`, `versions rows: 1`, `pilot workers rows: 1`, `pilot mode: dry`, `pilot mode saved: off`, `favorites machine: true`, `favorites tasks filter: 1`, `arena timeline: ok`, `arena rows: ok`, `arena divergence: ok`, `replay canvases: 2`, `replay colors: ok`, `replay seek: ok`, `replay play: ok`, `replay hover: ok`, `inspector statuses: ok`, `inspector seek: ok`, `tournaments section: ok`, `attention ack1: ok`, `experiment priority: ok`, `machine renamed: ok`, `agent card: ok`, `machine canary: ok`, `runtime card: ok`, `runtime drawer log: ok`, `task version button on succeeded task: 0`, `js errors: []`. Plus `bad token:` et `manifest:` (imprimés, non assertés).

### 6.2 Autres tests UI

| Fichier | Dépendances UI |
|---|---|
| `test_rcmd_copy_browser.py` + `rcmd_copy_check.js` | `button[data-copy="cmd" | "out" | "both" | "all"]`, `#app:not([hidden])`, `consoleDialog` importé depuis `/web/js/pages/machines.js`, libellés « Copié », « Sélectionné : Ctrl C », `isDisabled` sur `data-copy="out"` sans sortie ; contenu copié : `=== Commande … ===`, `PC : PC-RTX5060 (…)`, `Type : cmd`, `Statut : sent`, `--- Commande ---`, `(aucune sortie)`, `Horodatage : `, ordre chronologique ; sessionStorage `ofsi_tok`, localStorage `ofsi-theme`. |
| `test_stats_js.py` | Exports de `js/stats.js` : `wilson`, `mcnemarExact`, `pairedDiff`, `ema`, `protocolKey`, `toCsv`, `paretoFront`, `parseProtocol`, `filterProtocols`, `heatFill`, `inlineVars`, `tableSvg`, `sprt`, `svgStandalone`, `dagSvg`. |
| `test_training_view.py` (l.88-91) | `/web/js/pages/training.js` contient `export function mount` ; `/web/js/pages/fleet.js` contient `export async function drawOverview` ; `/web/js/pages/experiments.js` contient `export function mount` ; **`app.js` doit contenir `entrainements: ['Entraînements'` et `experiences: ['Expériences'`** (chaîne exacte de la table PAGES) ; aucune URL `http(s)://` externe dans ces fichiers. |
| `test_replay.py` (l.105) | `arena.js` : marqueurs `export async function decodeOwners` et `async function ownersOf` (extraction de source). |
| `test_trace.py` (l.38-44) | `arena.js` : marqueurs `export function firstDivergence` et `function timeline` (extraction de source). |
| `test_governance.py` (l.95) | le fichier `pages/governance.js` existe. |
| `test_prod_image.py` (l.30-37) | chaque `module` déclaré par une extension (`PAGE`) doit exister sous `web/js/`. |
| `test_realtime.py` (l.146-160) | routes servies : `/manifest.webmanifest` (manifest+json), `/sw.js` (javascript), `/icon.svg`, `/web/js/app.js`, `/web/app.css`, `/` (html) ; rejet des chemins `..` ; ETag + 304 sur `/web/app.css` ; le SW contient `/web/js/app.js`. |
| `test_live.py`, `test_console.py` | présents dans le dépôt ; contrat UI direct non vérifié. |

### 6.3 Points de contrat à vérifier (constatés par lecture)

- `ui_browser_check.js:58` attend `.pc [data-rt-state]` avec le texte « installation en cours (étape pip) » : **aucun attribut `data-rt-state` dans le code web** (grep). Présent : `data-rt-status` (machines.js:66, sur le badge du moteur, dans le tiroir), `.rt-lines` (shared.js:42). Le test dépend donc d’un élément absent du code source actuel ; statut réel à l’exécution : non vérifié (test non lancé ici).
- `#lr`, `#lc`, `#lq` sont des id de `pages/logs.js` (l.15-17) ; `#nt` est réutilisé par `tasks.js` (bouton « Créer une tâche ») et `compare.js` (textarea du carnet) ; `#at` est réutilisé par `admin.js` (onglets) et `arena.js` (sélecteur de replay) ; `#pp` par `studio.js` et `pilot.js` (non vérifié) — pages non montées simultanément.
- `.drawer [data-do=version]` : le bouton est généré par `A('version', …)` (tasks.js:58) ; l’attribut est dynamique (`data-do="${a}"`), donc absent des recherches statiques.

---

## 7. PWA / hors ligne / temps réel

**Manifeste** : `distributed/coordinator/realtime.py:306-307` (MANIFEST) : name « OpenFront SI - Console », short_name « OFSI », start_url `/#/accueil`, scope `/`, display `standalone`, background_color `#10151d`, theme_color `#10151d`, lang `fr`, icône `/icon.svg` (any, maskable). Servi par server.py:251-252 (`application/manifest+json`). Lié dans index.html:4.

**Icône** : `ICON_SVG` (realtime.py:308-309), fond `#10151d`.

**Service worker** : `SW_TEMPLATE` (realtime.py:310-318), servi par server.py:253-256 (`Service-Worker-Allowed: /`, `Cache-Control: no-cache`).
- Install : cache versionné `ofsi-shell-<sha1 de la liste>` avec la liste SHELL = `/`, `/web/…` (tous les fichiers web), `/icon.svg`, `/manifest.webmanifest` ; `skipWaiting`.
- Activate : suppression des anciens caches, `clients.claim`.
- Fetch : uniquement GET same-origin hors `/api/` et `/healthz` ; **réseau d’abord**, mise en cache de la réponse OK, repli sur le cache, sinon 503 « Hors ligne ».
- notificationclick : focus de la fenêtre ou ouverture de `/#/accueil`.
- Enregistrement : app.js:139, seulement en HTTPS ou localhost.

**WebSocket** (live.js) :
- URL `ws(s)://<host>/api/v1/stream` (live.js:8), sous-protocoles `['ofsi.v1', 'bearer.<jeton>']` (live.js:20) ; côté serveur : realtime.py:4, 9, 67 et server.py `_stream` (route l.256).
- Serveur → client : `hello` {proto, t, cursor, role, gap, status} (realtime.py:267) → client : live.js:31-33 ; `events` {t, events, cursor} (realtime.py:273) → live.js:34-35 ; `status` {t, changed, keys} (realtime.py:299) → live.js:36-37 ; `tick` {t} (realtime.py:300) → **non géré par le client** (aucune branche dans live.js:30-39) ; `pong` {t, n} (server.py:329) → live.js:38.
- Client → serveur : `{op:'ping', n}` (live.js:28) ; server.py:329 répond `pong`.
- Reprise : `cursor` (live.js:23, 32, 35) ; détection de trou : champ `gap` du `hello` présent côté serveur, non utilisé côté client (non vérifié).
- Reconnexion : backoff exponentiel 1 s → 30 s avec jitter ±20 % (live.js:24).

**Mode secours (polling)** : `fallback()` (live.js:14-17) interroge `GET /api/v1/status` toutes les 5 s (live.js:10) si WebSocket absent ou sans message depuis 30 s ; passe `mode='poll'`. Rafraîchissement de sécurité toutes les 30 s quand connecté (live.js:11). Alertes : `GET /api/v1/alerts` (live.js:40-43) au démarrage, toutes les 30 s, et 600 ms après événements (live.js:29). Rafraîchissement global `ofsi:refresh` : GET /api/v1/status (app.js:137), déclenché aussi au retour de visibilité (app.js:138).

**Indicateur de fraîcheur** `#fresh` (app.js:42-46) : « Hors ligne » (erreur) ; « ● En direct » (ok) ou « Données anciennes (N s) » (warn si >25 s) ; « Mode secours » (warn). Titre : « WebSocket actif · dernier message il y a N s · R ms » ou « WebSocket indisponible : actualisation toutes les 5 s ».

**Hors ligne** : `navigator.onLine` + événements `online`/`offline` (app.js:49) ; bannière `#banner` (app.js:47) : « Hors ligne · dernier état connu il y a N min : … — consultation seule. » (données `ofsi-last`).

**Notifications navigateur** : opt-in via palette ou (`toggleNotifications`, live.js:63-69) ; alertes hors `info` et événements `error` / `task_failed` (live.js:54-62) ; cooldown 1800 s ; via service worker si disponible.

---

## 8. Rôles (admin / lecture seule) côté interface

- Source : `GET /api/v1/console` → `c.write` (app.js:119). Mise en état : `session.write = c.write` (app.js:119) ; `session.role = 'admin' | 'read'` (app.js:119) — **`session.role` n’est lu nulle part ailleurs** (grep) ; `document.body.dataset.write` (app.js:120) — non lu (aucune règle CSS `data-write`, grep 0).
- Affichage : `#role` = « Administrateur » ou « Lecture seule » (app.js:120) ; en lecture seule injection `.admin-only{display:none!important}` (app.js:122).
- Diagnostics : ligne « role » (diag.js) : « administrateur (écriture) » / « lecture seule ».
- Menus et palette : création de tâche / machine et menu machine conditionnés à `session.write` (app.js:70 ; machines.js:21, 112 ; tasks.js:26).
- Désactivation plutôt que masquage : select `#pmode` (`disabled`, pilot.js), bouton « Lancer en direct » (`disabled` + titre « Réservé aux administrateurs », arena.js), bouton « Exécuter sur le PC » (`disabled` si console non activée).
- Boutons **sans** classe `admin-only` qui appellent une écriture (relevé, non exhaustif) : « Acquitter les interventions » (admin.js:13-42), « Ajouter la note / la correction » (compare.js), « Créer le tournoi » (arena.js), « Aperçu et budget », « Transformer », « Vérifier et importer » (studio.js), « Aperçu (sans rien créer) » et « Lancer la campagne » (campaigns.js), « Déposer la suggestion » (governance.js, non vérifié), « Relancer les tests » (lecture). La protection effective repose donc côté serveur (non vérifié ici).

---

## 9. Non vérifié / limites de l’inventaire

- Exécution des tests navigateur (non lancée) : résultats réels inconnus.
- Libellés exacts des boutons « Télécharger » (modèles/données) et de certaines icônes ; endpoints des exports client (« Rapport HTML / Markdown »).
- Gating côté serveur des endpoints d’écriture listés comme « non admin-only » : non vérifié.
- Sections exactes de `versions.js` (titres relevés par grep, non relus en entier) ; contenus de `experiments.js`, `governance.js`, `compute.js`, `campaigns.js` lus par grep, pas intégralement.
- Champ `gap` du `hello` : non utilisé côté client (non vérifié plus avant).
- Le fichier `shots/` et `states/` du dossier `00-baseline` existent déjà (non modifiés par cet inventaire).
