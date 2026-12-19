# Textes envoyés par le serveur : accents, accords, durées

Périmètre : `distributed/coordinator/*.py` (sauf `realtime.py`), plus les lignes de tests qui vérifiaient mot pour mot un texte corrigé. `web/`, `worker/`, `exe/`, git : non touchés.

## Méthode

1. Lecture de toutes les chaînes non docstring de chaque module (extraction `ast`), puis relecture des lignes concernées.
2. Pour chaque chaîne : recherche d'un fragment distinctif dans `distributed/` (py, js, html, json, md, tests) ; si du code hors tests la compare ou l'analyse, elle est laissée (liste plus bas).
3. Remplacement littéral avec contrôle du nombre d'occurrences, puis lancement des modules de test voisins à chaque fichier.
4. Un helper `dur_fr(sec)` a été ajouté dans `store.py` (« 45 s », « 16 min », « 2 h 05 », « 1 j 2 h ») et réutilisé dans `pilot.py` et `planner.py` pour les secondes brutes affichées (« pas de nouvelles depuis 16 min », « télémétrie périmée (2 min) », « quarantaine temporaire (10 min) », « reprise différée (backoff 30 s) », « prête depuis 16 min », « la plus ancienne : 1 h »).
5. Les « (s) » interpolés ont été remplacés par des expressions conditionnelles (`1 tâche prête` / `2 tâches prêtes`, `1 emplacement libre` / `2 emplacements libres`, `1 shard` / `2 shards`, `1 publication` / `2 publications`, etc.). Quand le « (s) » ne portait pas sur un nombre (ex. « fragment(s) hors CPU fp32 »), la phrase a été reformulée au minimum (« au moins un fragment hors CPU fp32 »).
6. Tirets cadratins : 2 supprimés dans des phrases affichées (`pilot.py` incident « classe — note » devient « classe : note » ; `ext_diag.py` « cause — instruction » devient « cause : instruction »).

## Nombre de lignes modifiées par fichier (entrées du tableau ci-dessous ; une entrée peut couvrir 2 occurrences identiques)

- `ext_agent.py` : 17
- `pilot.py` : 31
- `planner.py` : 51
- `ext_fleet.py` : 3
- `ext_compute.py` : 17
- `ext_diag.py` : 32
- `ext_runtime.py` : 22
- `ext_registry.py` : 60
- `ext_campaigns.py` : 52
- `ext_autonomy.py` : 14
- `ext_arena.py` : 1
- `ext_governance.py` : 3
- `ext_notebook.py` : 12
- `ext_perf.py` : 3
- `ext_rcmd.py` : 7
- `ext_training.py` : 8
- `ext_reports.py` : 24
- `promotion.py` : 10
- `ext_strategy.py` : 30
- `server.py` : 12
- `store.py` : 1
- `instances.py` : 3
- `privstore.py` : 4
- `publisher.py` : 10
- `incidents.py` : 11
- `sequential.py` : 1
- `store.py` : + fonction `dur_fr` (1 ajout), `store.py` : 1 chaîne (journal) déjà comptée ci-dessus

Total : 439 entrées de chaînes dans le code (hors tests).

## Détail de chaque chaîne modifiée (avant | après, extraits littéraux du code)


### distributed/coordinator/ext_agent.py

| avant | après |
|---|---|
| `"Mises a jour de l'agent des workers"` | `"Mises à jour de l'agent des workers"` |
| `f"Mise a jour de l'agent ({w['agent']` | `f"Mise à jour de l'agent ({w['agent']` |
| `f"Met a jour l'agent du worker depuis la version signee {vid} (sauvegarde + retour arriere automatique) ; {why}"` | `f"Met à jour l'agent du worker depuis la version signée {vid} (sauvegarde + retour arrière automatique) ; {why}"` |
| `"demandee depuis l'interface"` | `"demandée depuis l'interface"` |
| `n'a pas redemarre avec le nouvel agent` | `n'a pas redémarré avec le nouvel agent` |
| `lance hors de son lanceur, ou retour arriere ? Machine reprise ; relancer le worker a la main pour finir la mise a jour` | `lancé hors de son lanceur, ou retour arrière ? Machine reprise ; relancer le worker à la main pour finir la mise à jour` |
| `mise a jour de l'agent {st}` | `mise à jour de l'agent {st}` |
| `mise a jour de l'agent {p.get('from')} -> {p.get('to')} appliquee, puis plus aucune nouvelle depuis` | `mise à jour de l'agent {p.get('from')} -> {p.get('to')} appliquée, puis plus aucune nouvelle depuis` |
| `(jamais confirmee). Verifier le PC : OFSI-Setup status, worker-data/agent_update.json ; le gardien restaure l'ancien agent apres 5 min` | `(jamais confirmée). Vérifier le PC : OFSI-Setup status, worker-data/agent_update.json ; le gardien restaure l'ancien agent après 5 min` |
| `idle_reason='redemarrage pour mise a jour de l agent'` | `idle_reason='redémarrage pour mise à jour de l''agent'` |
| `mise a jour de l'agent en echec :` | `mise à jour de l'agent en échec :` |
| `aucune version approuvee ne contient d'agent` | `aucune version approuvée ne contient d'agent` |
| `est deja a jour (agent` | `est déjà à jour (agent` |
| `une tache de mise a jour est deja en file pour cette machine` | `une tâche de mise à jour est déjà en file pour cette machine` |
| `tache de mise a jour creee (` | `tâche de mise à jour créée (` |
| `elle demarre des que la machine est libre` | `elle démarre dès que la machine est libre` |
| `f"mise a jour {w['agent']} -> {target} envoyee a la prochaine connexion de {w['name']} (sans tache en cours)"` | `f"mise à jour {w['agent']} -> {target} envoyée à la prochaine connexion de {w['name']} (sans tâche en cours)"` |

### distributed/coordinator/pilot.py

| avant | après |
|---|---|
| `"arret ou redemarrage demande"` | `"arrêt ou redémarrage demandé"` |
| `"pas de nouvelles depuis " + (f"{int(now - (w['last_seen'] or now))} s" if w["last_seen"] else "toujours")` | `"pas de nouvelles depuis " + (dur_fr(now - (w['last_seen'] or now)) if w["last_seen"] else "toujours")` |
| `f"telemetrie perimee ({int(now - w['last_seen'])} s) : capacite libre inconnue"` | `f"télémétrie périmée ({dur_fr(now - w['last_seen'])}) : capacité libre inconnue"` |
| `f"disjoncteur : encore {int(w['quarantine_until'] - now)} s"` | `f"disjoncteur : encore {dur_fr(w['quarantine_until'] - now)}"` |
| `"pause locale ou distante (respectee)"` | `"pause locale ou distante (respectée)"` |
| `emplacements occupes (` | `emplacements occupés (` |
| `emplacements occupes, {SL.free_slots(n, len(act))} libre(s) : " + (w["idle_reason"] or "capacite restante disponible")` | `emplacements occupés, {SL.free_slots(n, len(act))} {'libre' if SL.free_slots(n, len(act)) == 1 else 'libres'} : " + (w["idle_reason"] or "capacité restante disponible")` |
| `"inconnu : aucune mesure de debit"` | `"inconnu : aucune mesure de débit"` |
| `f"{len(rates)} machine(s) mesuree(s)"` | `f"{len(rates)} {'machine mesurée' if len(rates) == 1 else 'machines mesurées'}"` |
| `"fourchette = toutes les machines mesurees en parallele (borne basse) / la plus lente seule (borne haute) ; le debit mesure est celui d'UNE tache : les emplacements supplementaires ne sont PAS comptes comme gain de debit tant qu'il n'est pas mesure"` | `"fourchette = toutes les machines mesurées en parallèle (borne basse) / la plus lente seule (borne haute) ; le débit mesuré est celui d'UNE tâche : les emplacements supplémentaires ne sont PAS comptés comme gain de débit tant qu'il n'est pas mesuré"` |
| `{'est libre' if w['state'] == 'free' else 'a ' + str(w['free_slots']) + ' emplacement(s) libre(s)'} alors que {snap['ready']} tache(s) sont pretes : {w['why']}` | `{'est libre' if w['state'] == 'free' else 'a ' + str(w['free_slots']) + (' emplacement libre' if w['free_slots'] == 1 else ' emplacements libres')} alors que {snap['ready']} {'tâche est prête' if snap['ready'] == 1 else 'tâches sont prêtes'} : {w['why']}` |
| `{t['name']} prete depuis {t['since_s']} s sans machine eligible` | `{t['name']} prête depuis {dur_fr(t['since_s'])} sans machine éligible` |
| `cible la version revoquee {t['version']} : {pr['to']} a des cles de compatibilite egales (preuve : manifestes)` | `cible la version révoquée {t['version']} : {pr['to']} a des clés de compatibilité égales (preuve : manifestes)` |
| `cible la version revoquee {t['version']} : aucune version approuvee de compatibilite egale prouvee (decision humaine)` | `cible la version révoquée {t['version']} : aucune version approuvée de compatibilité égale prouvée (décision humaine)` |
| `{t['name']} a echoue pour cause {t['error_class']} (transitoire)` | `{t['name']} a échoué pour cause {t['error_class']} (transitoire)` |
| `{t['error_class']} — {pol.get('note', '')}` | `{t['error_class']} : {pol.get('note', '')}` |
| `f"{p.get('pending', 0)} publication(s) en attente (la plus ancienne : {p.get('oldest_pending_s', 0)} s)"` | `f"{p.get('pending', 0)} {'publication en attente' if p.get('pending', 0) == 1 else 'publications en attente'} (la plus ancienne : {dur_fr(p.get('oldest_pending_s', 0))})"` |
| `f"{p[k]} publication(s) en {k} : verification humaine requise"` | `f"{p[k]} {'publication' if p[k] == 1 else 'publications'} en {k} : vérification humaine requise"` |
| `f"{snap['private']['error']} artefact(s) non confirme(s) dans le stockage prive"` | `f"{snap['private']['error']} {'artefact non confirmé' if snap['private']['error'] == 1 else 'artefacts non confirmés'} dans le stockage privé"` |
| `la version de la tache a change depuis l'observation` | `la version de la tâche a changé depuis l'observation` |
| `superviseur : version revoquee {t['version']} -> {act['value']} (cles de compatibilite egales :` | `superviseur : version révoquée {t['version']} -> {act['value']} (clés de compatibilité égales :` |
| `superviseur : relance unique apres panne transitoire` | `superviseur : relance unique après panne transitoire` |
| `[dry-run : non applique]` | `[dry-run : non appliqué]` |
| `[auto en pause/budget epuise]` | `[auto en pause/budget épuisé]` |
| `raise ValueError("decision inconnue")` | `raise ValueError("décision inconnue")` |
| `"decision non appliquee ou deja annulee"` | `"décision non appliquée ou déjà annulée"` |
| `tache deja en execution : impossible de restaurer l'ancienne version` | `tâche déjà en exécution : impossible de restaurer l'ancienne version` |
| `annulation de la decision #` | `annulation de la décision #` |
| `une relance deja effectuee ne s'annule pas : annulez la tache depuis l'interface` | `une relance déjà effectuée ne s'annule pas : annulez la tâche depuis l'interface` |
| `cette decision n'est pas annulable` | `cette décision n'est pas annulable` |
| `« repare verifie » = une tache de meme genre a reussi ensuite sur la meme machine ; jamais deduit d'un simple redemarrage` | `« réparé vérifié » = une tâche de même genre a réussi ensuite sur la même machine ; jamais déduit d'un simple redémarrage` |

### distributed/coordinator/planner.py

| avant | après |
|---|---|
| `f"type de tache inconnu :` | `f"type de tâche inconnu :` |
| `f"dependance inconnue {did}"` | `f"dépendance inconnue {did}"` |
| `f"le modele source {init['task']} n'est pas disponible ({src['status']}) et aucun repli n'est autorise"` | `f"le modèle source {init['task']} n'est pas disponible ({src['status']}) et aucun repli n'est autorisé"` |
| `f"attend le modele de {init['task']} ({src['status']}) au lieu de partir d'une version anterieure"` | `f"attend le modèle de {init['task']} ({src['status']}) au lieu de partir d'une version antérieure"` |
| `f"profil different du modele source {init['task']} :` | `f"profil différent du modèle source {init['task']} :` |
| `return None, "aucune version approuvee"` | `return None, "aucune version approuvée"` |
| `f"aucune version approuvee compatible avec le checkpoint d'entree (cles {need_keys})"` | `f"aucune version approuvée compatible avec le checkpoint d'entrée (clés {need_keys})"` |
| `f"reprise differee (backoff {int(nb - now)} s, derniere erreur :` | `f"reprise différée (backoff {dur_fr(nb - now)}, dernière erreur :` |
| `"a deja echoue sur cette machine"` | `"a déjà échoué sur cette machine"` |
| `f"type {t['kind']} refuse par la machine"` | `f"type {t['kind']} refusé par la machine"` |
| `f"{req.get('cores')} coeurs requis > {cap['cores']}"` | `f"{req.get('cores')} cœurs requis > {cap['cores']}"` |
| `) : retelechargez le paquet worker` | `) : retéléchargez le paquet worker` |
| `masquage du GPU sans effet) : mise a jour de l'agent proposee automatiquement` | `masquage du GPU sans effet) : mise à jour de l'agent proposée automatiquement` |
| `pour un calcul CPU sur ce PC Windows a GPU (cette machine` | `pour un calcul CPU sur ce PC Windows à GPU (cette machine` |
| `coeurs demandes au total >` | `cœurs demandés au total >` |
| `Go de RAM demandes au total >` | `Go de RAM demandés au total >` |
| `admission : GPU deja occupe par une autre tache (une seule tache GPU par GPU)` | `admission : GPU déjà occupé par une autre tâche (une seule tâche GPU par GPU)` |
| `Go de VRAM demandes >` | `Go de VRAM demandés >` |
| `admission : VRAM demandee` | `admission : VRAM demandée` |
| `f"duree estimee {hours:.1f} h > limite {cap['max_h']} h"` | `f"durée estimée {hours:.1f} h > limite {cap['max_h']} h"` |
| `GPU reserve aux taches GPU en attente x0,1` | `GPU réservé aux tâches GPU en attente x0,1` |
| `why.append(f"{t['attempts']} echec(s) x0,7^n")` | `why.append(f"{t['attempts']} {'échec' if t['attempts'] == 1 else 'échecs'} x0,7^n")` |
| `{w['name']} : demarrage automatique {want} impossible ({reported['detail'] or reported['mode']}) - a faire sur le PC (administrateur requis ?)` | `{w['name']} : démarrage automatique {want} impossible ({reported['detail'] or reported['mode']}) : à faire sur le PC (administrateur requis ?)` |
| `{w['name']} : demarrage automatique {'active' if on else 'desactive'}` | `{w['name']} : démarrage automatique {'activé' if on else 'désactivé'}` |
| `why = f"quarantaine temporaire ({int(w['quarantine_until'] - time.time())} s) apres echecs repetes"` | `why = f"quarantaine temporaire ({dur_fr(w['quarantine_until'] - time.time())}) après échecs répétés"` |
| `f"tache {mine[0]['id']} deja en cours sur cette machine"` | `f"tâche {mine[0]['id']} déjà en cours sur cette machine"` |
| `f"{len(mine)}/{slots} emplacements occupes sur cette machine"` | `f"{len(mine)}/{slots} emplacements occupés sur cette machine"` |
| `"reservee a sa machine d'origine (reprise apres coupure)"` | `"réservée à sa machine d'origine (reprise après coupure)"` |
| `"experience en pause"` | `"expérience en pause"` |
| `("aucune tache prete" + (f", {waiting} en attente de dependances" if waiting else ""))` | `("aucune tâche prête" + (f", {waiting} en attente de dépendances" if waiting else ""))` |
| `checkpoint declare mais absent/incomplet cote coordinateur : non retenu comme point de reprise` | `checkpoint déclaré mais absent/incomplet côté coordinateur : non retenu comme point de reprise` |
| `f"result_id {rid} deja utilise pour un autre resultat (tache, bail ou contenu differents) : refuse"` | `f"result_id {rid} déjà utilisé pour un autre résultat (tâche, bail ou contenu différents) : refusé"` |
| `if t is None: raise ValueError("tache inconnue")` | `if t is None: raise ValueError("tâche inconnue")` |
| `if not t: raise ValueError("tache inconnue")` | `if not t: raise ValueError("tâche inconnue")` |
| `out.append(f"resultat tronque ({res.get('bytes')} octets > {self.MAX_RESULT_BYTES})")` | `out.append(f"résultat tronqué ({res.get('bytes')} octets > {self.MAX_RESULT_BYTES})")` |
| `out.append("resultat non serialisable ou valeur non finie")` | `out.append("résultat non sérialisable ou valeur non finie")` |
| `out.append(f"artefact obligatoire {kind} : {have}/{k} confirme(s)")` | `out.append(f"artefact obligatoire {kind} : {have}/{k} {'confirmé' if have == 1 else 'confirmés'}")` |
| `(echec rapporte pendant l'arret demande :` | `(échec rapporté pendant l'arrêt demandé :` |
| `checkpoint declare a la fin mais non confirme : conserve l'ancien point de reprise` | `checkpoint déclaré à la fin mais non confirmé : conservé l'ancien point de reprise` |
| `"resultat non serialisable ou contenant NaN/Infini"` | `"résultat non sérialisable ou contenant NaN/Infini"` |
| `un worker ne peut pas declarer de champion : promotion uniquement par /api/v1/promote (evaluation appariee)` | `un worker ne peut pas déclarer de champion : promotion uniquement par /api/v1/promote (évaluation appariée)` |
| `f"aucun PC autorise restant (tous ont echoue : {cls}) ; "` | `f"aucun PC autorisé restant (tous ont échoué : {cls}) ; "` |
| `echecs repetes de classe machine ; la machine reste visible et se reessaie seule` | `échecs répétés de classe machine ; la machine reste visible et se réessaie seule` |
| `"coordinateur (adresse par contenu)"` | `"coordinateur (adressé par contenu)"` |
| `tache en cours d'execution : suspendre ou attendre sa fin avant de changer sa version` | `tâche en cours d'exécution : suspendre ou attendre sa fin avant de changer sa version` |
| `"bail expire (machine eteinte ou coupure reseau)"` | `"bail expiré (machine éteinte ou coupure réseau)"` |
| `why = "machine redemarree" if state != "failed" else "machine redemarree : limite de tentatives atteinte (la tache fait-elle redemarrer la machine ?)"` | `why = "machine redémarrée" if state != "failed" else "machine redémarrée : limite de tentatives atteinte (la tâche fait-elle redémarrer la machine ?)"` |
| `reason="redemarrage de la machine"` | `reason="redémarrage de la machine"` |
| `> N autorises (cœurs/RAM, 4 occurrences)` | `> N autorisés` |
| `~N h (mesure\|estime)` | `~N h (mesuré\|estimé)` |
| `conservé l'ancien point de reprise` | `conserve l'ancien point de reprise` |

### distributed/coordinator/ext_fleet.py

| avant | après |
|---|---|
| `"non rapportee"` | `"non rapportée"` |
| `"non rapporte"` | `"non rapporté"` |
| `Les machines sans telemetrie (anciens workers) sont comptees « non rapportee » ; « en retard » = version rapportee inferieure a la plus recente rapportee.` | `Les machines sans télémétrie (anciens workers) sont comptées « non rapportée » ; « en retard » = version rapportée inférieure à la plus récente rapportée.` |

### distributed/coordinator/ext_compute.py

| avant | après |
|---|---|
| `f"{len(v)} taches mesurees"` | `f"{len(v)} tâches mesurées"` |
| `"le nombre de coeurs a change depuis le benchmark : relancer"` | `"le nombre de cœurs a changé depuis le benchmark : relancer"` |
| `f"debit total {spread['median']} Mit/s a {pick['procs']} processus (min {spread['min']}, max {spread['max']}, n={spread['n']}) contre {top} au maximum mesure ({best['procs']} processus) ; efficacite par processus {pick['efficiency']}"` | `f"débit total {spread['median']} Mit/s à {pick['procs']} processus (min {spread['min']}, max {spread['max']}, n={spread['n']}) contre {top} au maximum mesuré ({best['procs']} processus) ; efficacité par processus {pick['efficiency']}"` |
| `"microbenchmark CPU pur : valider sur la charge reelle (ticks/s moteur) avant/apres a workload identique"` | `"microbenchmark CPU pur : valider sur la charge réelle (ticks/s moteur) avant/après à workload identique"` |
| `"ne mesure pas le PPO complet ; AMP/compile non recommandes sans validation scientifique"` | `"ne mesure pas le PPO complet ; AMP/compile non recommandés sans validation scientifique"` |
| `g.get('reason', 'non mesure')` | `g.get('reason', 'non mesuré')` |
| `(une seule mesure, pas d'etendue)` | `(une seule mesure, pas d'étendue)` |
| `"le nombre d'envs optimal n'est PAS mesure : lancer perf/scaling_probe.py (liste blanche) puis comparer le debit total ; aucune valeur recommandee sans cette courbe"` | `"le nombre d'envs optimal n'est PAS mesuré : lancer perf/scaling_probe.py (liste blanche) puis comparer le débit total ; aucune valeur recommandée sans cette courbe"` |
| `"moteur : non mesure sur cette machine (envs non recommandables)"` | `"moteur : non mesuré sur cette machine (envs non recommandables)"` |
| `"batch : aucun benchmark de taille de lot sur la charge reelle (non recommande)"` | `"batch : aucun benchmark de taille de lot sur la charge réelle (non recommandé)"` |
| `"incertitude estimee depuis des taches reelles"` | `"incertitude estimée depuis des tâches réelles"` |
| `"au moins une machine n'a qu'une mesure : fourchette sous-estimee"` | `"au moins une machine n'a qu'une mesure : fourchette sous-estimée"` |
| `scenario("Toutes les machines mesurees", ws)` | `scenario("Toutes les machines mesurées", ws)` |
| `"ordonnancement glouton (plus longue tache d'abord) ; un slot par machine ; temps de transfert/attente et pannes non modelises ; machines sans mesure du genre exclues"` | `"ordonnancement glouton (plus longue tâche d'abord) ; un slot par machine ; temps de transfert/attente et pannes non modélisés ; machines sans mesure du genre exclues"` |
| `plafonne par coeurs, RAM (2 Go/emplacement) et VRAM ; un GPU par tache sauf vram_gb declaree ; modifiable sans redemarrer le worker.` | `plafonné par cœurs, RAM (2 Go/emplacement) et VRAM ; un GPU par tâche sauf vram_gb déclarée ; modifiable sans redémarrer le worker.` |
| `"gain de debit non mesure sur vrais ppo_train/eval ; isolation des ports/caches du moteur non verifiee ; aucun essai sur un vrai PC (voir roadmap 04)."` | `"gain de débit non mesuré sur vrais ppo_train/eval ; isolation des ports/caches du moteur non vérifiée ; aucun essai sur un vrai PC (voir roadmap 04)."` |
| `"tache `script` existante (liste blanche) ; le resultat JSON est ensuite transmis a POST` | `"tâche `script` existante (liste blanche) ; le résultat JSON est ensuite transmis à POST` |

### distributed/coordinator/ext_diag.py

| avant | après |
|---|---|
| `Liberer de l'espace (ou verifier les droits d'ecriture) dans le dossier du worker sur cette machine.` | `Libérer de l'espace (ou vérifier les droits d'écriture) dans le dossier du worker sur cette machine.` |
| `Reparer le runtime de la machine (Updater / Setup, action locale ou administrateur).` | `Réparer le runtime de la machine (Updater / Setup, action locale ou administrateur).` |
| `Reparer le runtime du moteur (Updater / Setup) puis relancer un test.` | `Réparer le runtime du moteur (Updater / Setup) puis relancer un test.` |
| `Verifier reseau/proxy/pare-feu de la machine ; aucun contournement TLS ou proxy n'est tente.` | `Vérifier réseau/proxy/pare-feu de la machine ; aucun contournement TLS ou proxy n'est tenté.` |
| `Fermer des applications ou baisser les limites de memoire du worker.` | `Fermer des applications ou baisser les limites de mémoire du worker.` |
| `Cache de version corrompu : reparation bornee disponible (voir l'action proposee).` | `Cache de version corrompu : réparation bornée disponible (voir l'action proposée).` |
| `"machine inconnue ou revoquee"` | `"machine inconnue ou révoquée"` |
| `"diagnostics hors liste fermee : "` | `"diagnostics hors liste fermée : "` |
| `"reparation hors liste fermee : "` | `"réparation hors liste fermée : "` |
| `une reparation a deja ete demandee pour cette machine il y a moins d'une heure : verifier d'abord qu'une tache reussit` | `une réparation a déjà été demandée pour cette machine il y a moins d'une heure : vérifier d'abord qu'une tâche réussit` |
| `machine hors ligne : la demande attend son retour (expire apres 15 min)` | `machine hors ligne : la demande attend son retour (expire après 15 min)` |
| `"aucun resultat apres 3 livraisons"` | `"aucun résultat après 3 livraisons"` |
| `"detail illisible apres expurgation"` | `"détail illisible après expurgation"` |
| `"resultat trop volumineux"` | `"résultat trop volumineux"` |
| `"echec scientifique ou donnees invalides"` | `"échec scientifique ou données invalides"` |
| `Decision requise : ne pas relancer a l'identique (voir politique de la classe).` | `Décision requise : ne pas relancer à l'identique (voir politique de la classe).` |
| `Reparation bornee proposee : purge de cette version puis re-telechargement verifie (aucune tache ne doit tourner).` | `Réparation bornée proposée : purge de cette version puis re-téléchargement vérifié (aucune tâche ne doit tourner).` |
| `Pas de panne locale detectee : comparer aux autres machines (bug commun possible) ou traiter comme echec de tache ; ne pas relancer en boucle.` | `Pas de panne locale détectée : comparer aux autres machines (bug commun possible) ou traiter comme échec de tâche ; ne pas relancer en boucle.` |
| `f"une chaine est deja active sur cette machine (incident {other}) : attendre sa fin ou l'annuler"` | `f"une chaîne est déjà active sur cette machine (incident {other}) : attendre sa fin ou l'annuler"` |
| `"aucune reparation proposee par le verdict de cette chaine"` | `"aucune réparation proposée par le verdict de cette chaîne"` |
| `reparation deja demandee pour cette chaine : verifier qu'une tache reussit` | `réparation déjà demandée pour cette chaîne : vérifier qu'une tâche réussit` |
| `"pas de chaine pour cet incident (POST /api/v1/x/diag/chain)"` | `"pas de chaîne pour cet incident (POST /api/v1/x/diag/chain)"` |
| `"une tache de meme genre a reussi ensuite sur cette machine"` | `"une tâche de même genre a réussi ensuite sur cette machine"` |
| `reparation executee, PAS ENCORE verifiee : attendre qu'une tache de meme genre reussisse sur cette machine` | `réparation exécutée, PAS ENCORE vérifiée : attendre qu'une tâche de même genre réussisse sur cette machine` |
| `"chaine annulee (decision du superviseur annulee) : aucune nouvelle demande automatique pour cet incident"` | `"chaîne annulée (décision du superviseur annulée) : aucune nouvelle demande automatique pour cet incident"` |
| `lancer la chaine de diagnostic {CHAINS[cls]}` | `lancer la chaîne de diagnostic {', '.join(CHAINS[cls])}` |
| `f"chaine {seq} : {v['verdict']['cause']} -> reparation bornee {a['type']} ({a['version']})"` | `f"chaîne {seq} : {v['verdict']['cause']} -> réparation bornée {a['type']} ({a['version']})"` |
| `f"chaine {seq} ({v['state']}) : {v['verdict'].get('cause') or v['note']} — {v['verdict'].get('instruction') or v['note']}"` | `f"chaîne {seq} ({v['state']}) : {v['verdict'].get('cause') or v['note']} : {v['verdict'].get('instruction') or v['note']}"` |
| `"pas de chaine pour cet incident"` | `"pas de chaîne pour cet incident"` |
| `f"annulee par {actor}"` | `f"annulée par {actor}"` |
| `"aucune demande annulable : deja executee ou expiree"` | `"aucune demande annulable : déjà exécutée ou expirée"` |
| `"aucune reponse de la machine dans le delai : intervention distante impossible"` | `"aucune réponse de la machine dans le délai : intervention distante impossible"` |

### distributed/coordinator/ext_runtime.py

| avant | après |
|---|---|
| `"runtime installe/repare depuis le tableau de bord"` | `"runtime installé/réparé depuis le tableau de bord"` |
| `return "mettez a jour le pilote NVIDIA (version recente) puis relancez « Installer le moteur » en variante automatique"` | `return "mettez à jour le pilote NVIDIA (version récente) puis relancez « Installer le moteur » en variante automatique"` |
| `"aucune roue PyTorch CUDA pour ce Python/ce pilote : mettez a jour le pilote NVIDIA, sinon signalez-le (verrou torch a revoir)"` | `"aucune roue PyTorch CUDA pour ce Python/ce pilote : mettez à jour le pilote NVIDIA, sinon signalez-le (verrou torch à revoir)"` |
| `"la disponibilite des roues CUDA n'a pas pu etre verifiee (reseau/proxy) : relancez l'installation une fois le reseau OK"` | `"la disponibilité des roues CUDA n'a pas pu être vérifiée (réseau/proxy) : relancez l'installation une fois le réseau OK"` |
| `return "mettez a jour le pilote NVIDIA puis relancez « Installer le moteur » en variante automatique"` | `return "mettez à jour le pilote NVIDIA puis relancez « Installer le moteur » en variante automatique"` |
| `" present mais PyTorch installe en CPU"` | `" présent mais PyTorch installé en CPU"` |
| `raise ValueError("machine inconnue ou revoquee")` | `raise ValueError("machine inconnue ou révoquée")` |
| `raise ValueError("une installation est deja en cours ou en attente pour cette machine")` | `raise ValueError("une installation est déjà en cours ou en attente pour cette machine")` |
| `"machine hors ligne : la demande attend son retour (expire apres 15 min)"` | `"machine hors ligne : la demande attend son retour (expire après 15 min)"` |
| `"rien a annuler : aucune demande en attente (une installation commencee se termine sur la machine)"` | `"rien à annuler : aucune demande en attente (une installation commencée se termine sur la machine)"` |
| `"annulee par l'administrateur"` | `"annulée par l'administrateur"` |
| `"aucune reponse de la machine apres 3 livraisons (agent trop ancien ?)"` | `"aucune réponse de la machine après 3 livraisons (agent trop ancien ?)"` |
| `le worker a redemarre pendant l'installation (arret, plantage ou coupure) : relancer` | `le worker a redémarré pendant l'installation (arrêt, plantage ou coupure) : relancer` |
| `f"worker revenu {int((now - j.get('finished', now)) // 60)} min apres le redemarrage"` | `f"worker revenu {int((now - j.get('finished', now)) // 60)} min après le redémarrage"` |
| `f"apres redemarrage le worker utilise le runtime « {got} » et non « {want} » installe (worker.json non relu ? runtime_root modifie a la main ?) : relancer « Réparer »"` | `f"après redémarrage le worker utilise le runtime « {got} » et non « {want} » installé (worker.json non relu ? runtime_root modifié à la main ?) : relancer « Réparer »"` |
| `f"runtime {want} installe mais PyTorch ne voit pas le GPU apres le redemarrage (GPU desactive, en veille ou mode graphique integre ?)"` | `f"runtime {want} installé mais PyTorch ne voit pas le GPU après le redémarrage (GPU désactivé, en veille ou mode graphique intégré ?)"` |
| `str(b.get("reason") or "refusee par la machine")` | `str(b.get("reason") or "refusée par la machine")` |
| `"echec du test reel (voir le detail)"` | `"échec du test réel (voir le détail)"` |
| `"aucune reponse de la machine dans le delai (hors ligne ?) : intervention distante impossible"` | `"aucune réponse de la machine dans le délai (hors ligne ?) : intervention distante impossible"` |
| `le worker ne s'est pas reconnecte {RETURN_S // 60} min apres le redemarrage qui suit l'installation : sur le PC,` | `le worker ne s'est pas reconnecté {RETURN_S // 60} min après le redémarrage qui suit l'installation : sur le PC,` |
| `(« worker PID None » = worker bloque ou plante)` | `(« worker PID None » = worker bloqué ou planté)` |
| `"resultat trop volumineux"` | `"résultat trop volumineux"` |

### distributed/coordinator/ext_registry.py

| avant | après |
|---|---|
| `"racine (aucun parent declare)"` | `"racine (aucun parent déclaré)"` |
| `"inconnu : tache productrice introuvable"` | `"inconnu : tâche productrice introuvable"` |
| `"inconnu : init_from declare mais non resolu"` | `"inconnu : init_from déclaré mais non résolu"` |
| `"parents connus (entrees de la tache)"` | `"parents connus (entrées de la tâche)"` |
| `"racine (aucune entree declaree)"` | `"racine (aucune entrée déclarée)"` |
| `"statut initial (aucune decision enregistree)"` | `"statut initial (aucune décision enregistrée)"` |
| `(curriculum officiel, non journalise par tache)` | `(curriculum officiel, non journalisé par tâche)` |
| `"v2 (defaut)"` | `"v2 (défaut)"` |
| `non confirme sur le coordinateur (fichier absent) : action refusee.` | `non confirmé sur le coordinateur (fichier absent) : action refusée.` |
| `"compatibilite du checkpoint inconnue : la version sera choisie au moment du bail"` | `"compatibilité du checkpoint inconnue : la version sera choisie au moment du bail"` |
| `"Aucune version approuvee n'est compatible avec ce checkpoint : action refusee."` | `"Aucune version approuvée n'est compatible avec ce checkpoint : action refusée."` |
| `raise ValueError("Tache source introuvable.")` | `raise ValueError("Tâche source introuvable.")` |
| `"Attendez la fin de la tache source."` | `"Attendez la fin de la tâche source."` |
| `Cette tache a reussi : un retry n'a pas de sens. Utilisez la reproduction (nouvelles graines) ou l'extension d'evaluation.` | `Cette tâche a réussi : un retry n'a pas de sens. Utilisez la reproduction (nouvelles graines) ou l'extension d'évaluation.` |
| `"Reproduire suppose une tache reussie (sinon : retry)."` | `"Reproduire suppose une tâche réussie (sinon : retry)."` |
| `"Une reproduction exige une graine differente."` | `"Une reproduction exige une graine différente."` |
| `"Ces graines ont deja servi a ces agents avec cette configuration."` | `"Ces graines ont déjà servi à ces agents avec cette configuration."` |
| `Ce type de tache n'a pas de graine : reproduction impossible.` | `Ce type de tâche n'a pas de graine : reproduction impossible.` |
| `"Prolonger exige un entrainement PPO reussi qui a produit un checkpoint."` | `"Prolonger exige un entraînement PPO réussi qui a produit un checkpoint."` |
| `"Indiquez le nombre de mises a jour supplementaires (1 a 100000)."` | `"Indiquez le nombre de mises à jour supplémentaires (1 à 100000)."` |
| `L'extension d'evaluation part d'une evaluation reussie.` | `L'extension d'évaluation part d'une évaluation réussie.` |
| `f"Paires deja jouees (graines deja utilisees par {conf[:3]}) : seules de nouvelles graines sont autorisees."` | `f"Paires déjà jouées (graines déjà utilisées par {conf[:3]}) : seules de nouvelles graines sont autorisées."` |
| `"aucune graine deja jouee pour ces agents et cette configuration"` | `"aucune graine déjà jouée pour ces agents et cette configuration"` |
| `raise ValueError("Tache introuvable.")` | `raise ValueError("Tâche introuvable.")` |
| `Une seule execution par cote : un ecart n'est pas une preuve (cf. promotion appariee) ; les parametres differents ci-dessus sont les seuls changements.` | `Une seule exécution par côté : un écart n'est pas une preuve (cf. promotion appariée) ; les paramètres différents ci-dessus sont les seuls changements.` |
| `raise ValueError("Entree introuvable.")` | `raise ValueError("Entrée introuvable.")` |
| `f"produit par la tache {t['id']} ({t['kind']})" if t else "tache productrice inconnue"` | `f"produit par la tâche {t['id']} ({t['kind']})" if t else "tâche productrice inconnue"` |
| `SHA-256 recalcule {'identique' if h.hexdigest() == sha else 'DIFFERENT'} ; taille` | `SHA-256 recalculé {'identique' if h.hexdigest() == sha else 'DIFFÉRENT'} ; taille` |
| `"fichier absent du coordinateur (nettoye ou stocke en prive) : verification impossible"` | `"fichier absent du coordinateur (nettoyé ou stocké en privé) : vérification impossible"` |
| `aucun split declare dans les metadonnees de l'artefact` | `aucun split déclaré dans les métadonnées de l'artefact` |
| `f"{len(both)} partie(s) a la fois en train et en test"` | `f"{len(both)} {'partie' if len(both) == 1 else 'parties'} à la fois en train et en test"` |
| `"hashes de parties train/test non declares"` | `"hashes de parties train/test non déclarés"` |
| `f"graines de collecte {seeds[0]}..{seeds[1]} ; {len([l for l in leaks if l['type'] == 'graines'])} recouvrement(s) avec des evaluations de modeles entraines dessus"` | `f"graines de collecte {seeds[0]}..{seeds[1]} ; {len([l for l in leaks if l['type'] == 'graines'])} {'recouvrement' if len([l for l in leaks if l['type'] == 'graines']) == 1 else 'recouvrements'} avec des évaluations de modèles entraînés dessus"` |
| `"graines de collecte non declarees (seed0 absent des parametres de la tache)"` | `"graines de collecte non déclarées (seed0 absent des paramètres de la tâche)"` |
| `f"groupes de cartes : {maps} ({MAP_GROUPS.get(maps, '?')} cartes)" if maps else "cartes non declarees dans les parametres"` | `f"groupes de cartes : {maps} ({MAP_GROUPS.get(maps, '?')} cartes)" if maps else "cartes non déclarées dans les paramètres"` |
| `"difficultes non declarees"` | `"difficultés non déclarées"` |
| `professeur mesure : {w}/{n} victoires ({rate:.0%}) ; seuil d'alerte {teacher_min:.0%}. Un professeur faible produit un dataset faible.` | `professeur mesuré : {w}/{n} victoires ({rate:.0%}) ; seuil d'alerte {teacher_min:.0%}. Un professeur faible produit un dataset faible.` |
| `"aucune evaluation du professeur disponible : detecteur inactif"` | `"aucune évaluation du professeur disponible : détecteur inactif"` |
| `"Transformation inconnue (disponible : subsample_lines = 1 ligne sur k, ou N premieres lignes, pour les datasets en lignes de texte)."` | `"Transformation inconnue (disponible : subsample_lines = 1 ligne sur k, ou N premières lignes, pour les datasets en lignes de texte)."` |
| `"Le dataset n'est pas un fichier texte en lignes : transformation refusee."` | `"Le dataset n'est pas un fichier texte en lignes : transformation refusée."` |
| `Rejouer chaque etape (parametres, graines, env, version de code) dans l'ordre ; chaque sortie doit avoir le SHA-256 indique.` | `Rejouer chaque étape (paramètres, graines, env, version de code) dans l'ordre ; chaque sortie doit avoir le SHA-256 indiqué.` |
| `"manifest_hash incorrect : manifeste modifie ou corrompu"` | `"manifest_hash incorrect : manifeste modifié ou corrompu"` |
| `"SHA du modele invalide"` | `"SHA du modèle invalide"` |
| `"fichier du modele absent du coordinateur (fournir file_b64)"` | `"fichier du modèle absent du coordinateur (fournir file_b64)"` |
| `"le fichier stocke ne correspond pas au SHA-256"` | `"le fichier stocké ne correspond pas au SHA-256"` |
| `"importe (lignage declare par le manifeste, non verifie)"` | `"importé (lignage déclaré par le manifeste, non vérifié)"` |
| `PARTIAL = "importe, provenance partielle"` | `PARTIAL = "importé, provenance partielle"` |
| `f"champ {k} incoherent avec le chemin"` | `f"champ {k} incohérent avec le chemin"` |
| `"result_id incoherent avec le nom du fichier"` | `"result_id incohérent avec le nom du fichier"` |
| ``dir` doit etre un dossier contenant results/ (clone de la branche des resultats).` | ``dir` doit être un dossier contenant results/ (clone de la branche des résultats).` |
| `"aucun checkpoint a enregistrer (issue non reussie ou sans checkpoint)"` | `"aucun checkpoint à enregistrer (issue non réussie ou sans checkpoint)"` |
| `"le fichier du checkpoint ne correspond pas au SHA-256 publie"` | `"le fichier du checkpoint ne correspond pas au SHA-256 publié"` |
| `{PARTIAL} : parent declare par le fichier public, non verifie` | `{PARTIAL} : parent déclaré par le fichier public, non vérifié` |
| `{PARTIAL} : aucun parent declare` | `{PARTIAL} : aucun parent déclaré` |
| `Preenregistre ({name}) : le checkpoint {sha[:12]} depasse la reference sur des graines neuves ; sinon l'ecart n'est pas etabli.` | `Préenregistré ({name}) : le checkpoint {sha[:12]} dépasse la référence sur des graines neuves ; sinon l'écart n'est pas établi.` |
| `Couts = ESTIMATIONS declaratives du planificateur (jeux, decisions, secondes), jamais des mesures ; budget = estimation x` | `Coûts = ESTIMATIONS déclaratives du planificateur (jeux, décisions, secondes), jamais des mesures ; budget = estimation x` |
| `"campagne refusee : "` | `"campagne refusée : "` |
| `Registre en ajout seul : le noyau d'une entree ne change jamais ; statuts en journal ; inconnu = jamais devine.` | `Registre en ajout seul : le noyau d'une entrée ne change jamais ; statuts en journal ; inconnu = jamais deviné.` |
| `"Statut ou entree invalide."` | `"Statut ou entrée invalide."` |
| `lignage, code et materiel sont ceux DECLARES par le fichier public, sans fichier de checkpoint le contenu n'est pas verifie.` | `lignage, code et matériel sont ceux DÉCLARÉS par le fichier public, sans fichier de checkpoint le contenu n'est pas vérifié.` |

### distributed/coordinator/ext_campaigns.py

| avant | après |
|---|---|
| `"scenarios"` | `"scénarios"` |
| `"traces ciblees"` | `"traces ciblées"` |
| `"agregation par worker (l'agregation est faite par le coordinateur)"` | `"agrégation par worker (l'agrégation est faite par le coordinateur)"` |
| `"publication (deja automatique par tache)"` | `"publication (déjà automatique par tâche)"` |
| `raise ValueError("modele de campagne invalide")` | `raise ValueError("modèle de campagne invalide")` |
| `"campagne identique ou meme identifiant deja enregistree :` | `"campagne identique ou même identifiant déjà enregistrée :` |
| `"titre obligatoire (1 a 120 caracteres)"` | `"titre obligatoire (1 à 120 caractères)"` |
| `"hypothese obligatoire (au moins 10 caracteres, preenregistree)"` | `"hypothèse obligatoire (au moins 10 caractères, préenregistrée)"` |
| `errors.append("etapes obligatoires")` | `errors.append("étapes obligatoires")` |
| `besoin d'implementation : aucun runner worker pour` | `besoin d'implémentation : aucun runner worker pour` |
| `"evaluation appariee : etape « train » ou candidat {sha} requis"` | `"évaluation appariée : étape « train » ou candidat {sha} requis"` |
| `"confirmation independante : etape « paired » requise"` | `"confirmation indépendante : étape « paired » requise"` |
| `"pilote : etape « train » requise"` | `"pilote : étape « train » requise"` |
| `"au moins une etape de mesure (collect ou paired) requise"` | `"au moins une étape de mesure (collect ou paired) requise"` |
| `"aucune version approuvee disponible"` | `"aucune version approuvée disponible"` |
| `f"version {version} non approuvee"` | `f"version {version} non approuvée"` |
| `"reference (baseline) obligatoire"` | `"référence (baseline) obligatoire"` |
| `"entree exacte de l'entrainement (init)"` | `"entrée exacte de l'entraînement (init)"` |
| `"init : un checkpoint {sha} est requis (entree exacte)"` | `"init : un checkpoint {sha} est requis (entrée exacte)"` |
| `f"{label} : compatibilite du checkpoint {sha[:12]} inconnue (verifiee a l'attribution)"` | `f"{label} : compatibilité du checkpoint {sha[:12]} inconnue (vérifiée à l'attribution)"` |
| `f"{label} : aucune version approuvee compatible (cles {keys})"` | `f"{label} : aucune version approuvée compatible (clés {keys})"` |
| `raise ValueError("bots : 1 a 8 valeurs")` | `raise ValueError("bots : 1 à 8 valeurs")` |
| `f"graines au-dela de {SEED_MAX}"` | `f"graines au-delà de {SEED_MAX}"` |
| `deja utilisees par la campagne {c['id']} : reutilisez ses resultats ou etendez sur de nouvelles graines` | `déjà utilisées par la campagne {c['id']} : réutilisez ses résultats ou étendez sur de nouvelles graines` |
| `"criteres d'arret obligatoires : stop = {max_failed_shards: entier >= 0, max_hours: > 0}"` | `"critères d'arrêt obligatoires : stop = {max_failed_shards: entier >= 0, max_hours: > 0}"` |
| `"criteres de promotion obligatoires : promotion = {alpha: ]0 ; 0,2], min_net_wins: entier >= 1}"` | `"critères de promotion obligatoires : promotion = {alpha: ]0 ; 0,2], min_net_wins: entier >= 1}"` |
| `errors.append("priorite entre -20 et 50")` | `errors.append("priorité entre -20 et 50")` |
| `"budget obligatoire : {games, decisions, seconds} (unites estimees)"` | `"budget obligatoire : {games, decisions, seconds} (unités estimées)"` |
| `f"budget.{u} manquant (cout estime {c:g})"` | `f"budget.{u} manquant (coût estimé {c:g})"` |
| `f"cout estime {c:g} {u} > budget declare {b:g}"` | `f"coût estimé {c:g} {u} > budget déclaré {b:g}"` |
| `optimisation PPO deja active sur ce checkpoint ({', '.join(busy[:3])}) : l'entrainement attendra sa fin` | `optimisation PPO déjà active sur ce checkpoint ({', '.join(busy[:3])}) : l'entraînement attendra sa fin` |
| `"aucune machine en ligne : la campagne attendra l'arrivee d'un PC"` | `"aucune machine en ligne : la campagne attendra l'arrivée d'un PC"` |
| `"shards non tous reussis"` | `"shards non tous réussis"` |
| `"graines dupliquees"` | `"graines dupliquées"` |
| `"nombre de parties different de l'attendu (shard incomplet)"` | `"nombre de parties différent de l'attendu (shard incomplet)"` |
| `f"{len(shard_failed)} shard(s) en echec definitif > {plan['stop']['max_failed_shards']}"` | `f"{len(shard_failed)} {'shard' if len(shard_failed) == 1 else 'shards'} en échec définitif > {plan['stop']['max_failed_shards']}"` |
| `f"duree maximale {plan['stop']['max_hours']} h depassee"` | `f"durée maximale {plan['stop']['max_hours']} h dépassée"` |
| `f"etape {stage(core_failed[0]['id'])} en echec ({core_failed[0]['status']}) : intervention requise"` | `f"étape {stage(core_failed[0]['id'])} en échec ({core_failed[0]['status']}) : intervention requise"` |
| `f"campagne arretee : {why}"` | `f"campagne arrêtée : {why}"` |
| `"campagne : nouvelle tentative du shard (meme graine)"` | `"campagne : nouvelle tentative du shard (même graine)"` |
| `"campagne : optimisation PPO liberee (aucune autre sur ce checkpoint)"` | `"campagne : optimisation PPO libérée (aucune autre sur ce checkpoint)"` |
| `"criteres de promotion non atteints")` | `"critères de promotion non atteints")` |
| `f"campagne : shard libere ({active + 1}/{cap})"` | `f"campagne : shard libéré ({active + 1}/{cap})"` |
| `"confirmation incomplete (shards manquants) : non promouvable"` | `"confirmation incomplète (shards manquants) : non promouvable"` |
| `"confirmee : candidate a la promotion manuelle (/api/v1/promote)"` | `"confirmée : candidate à la promotion manuelle (/api/v1/promote)"` |
| `"non confirmee sur graines independantes"` | `"non confirmée sur graines indépendantes"` |
| `"criteres de promotion non atteints (resultat negatif conserve)"` | `"critères de promotion non atteints (résultat négatif conservé)"` |
| `"criteres atteints, sans confirmation independante prevue : non promouvable en l'etat"` | `"critères atteints, sans confirmation indépendante prévue : non promouvable en l'état"` |
| `"mesures terminees"` | `"mesures terminées"` |
| `"terminee sans agregation valide"` | `"terminée sans agrégation valide"` |
| `"campagne annulee")` | `"campagne annulée")` |
| `"reference (baseline)"` | `"référence (baseline)"` |

### distributed/coordinator/ext_autonomy.py

| avant | après |
|---|---|
| `"Confirmation independante"` | `"Confirmation indépendante"` |
| `Rapport PRIVE. Un resultat non concluant ou negatif est rapporte tel quel. Aucune promotion, aucun lancement automatique.` | `Rapport PRIVÉ. Un résultat non concluant ou négatif est rapporté tel quel. Aucune promotion, aucun lancement automatique.` |
| `Resume public filtre. Resultats non concluants ou negatifs inclus ; aucune promotion automatique.` | `Résumé public filtré. Résultats non concluants ou négatifs inclus ; aucune promotion automatique.` |
| `f"porte de publication : {len(g['findings'])} constat(s) ; resume non publie"` | `f"porte de publication : {len(g['findings'])} {'constat' if len(g['findings']) == 1 else 'constats'} ; résumé non publié"` |
| `"checkpoint du candidat introuvable (etape train non reussie ou sans checkpoint confirme)"` | `"checkpoint du candidat introuvable (étape train non réussie ou sans checkpoint confirmé)"` |
| `f"Meme comparaison que {cid} sur des graines disjointes : l'ecart observe est-il reel ? "` | `f"Même comparaison que {cid} sur des graines disjointes : l'écart observé est-il réel ? "` |
| `f"Confirmation independante de {cid} (criteres atteints) sur des graines disjointes. "` | `f"Confirmation indépendante de {cid} (critères atteints) sur des graines disjointes. "` |
| `f"mesure appariee non concluante (net {res['net_wins']}, p={res['p']}, IC95 {res['ic95_part_candidat']}) : etendre sur des graines disjointes"` | `f"mesure appariée non concluante (net {res['net_wins']}, p={res['p']}, IC95 {res['ic95_part_candidat']}) : étendre sur des graines disjointes"` |
| `"criteres de promotion atteints sans confirmation independante : mesurer sur des graines disjointes"` | `"critères de promotion atteints sans confirmation indépendante : mesurer sur des graines disjointes"` |
| `PROPOSITION : aucune tache creee. Seule la validation humaine (accept) la cree, apres revalidation complete.` | `PROPOSITION : aucune tâche créée. Seule la validation humaine (accept) la crée, après revalidation complète.` |
| `" Non lancable en l'etat (voir erreurs)."` | `" Non lançable en l'état (voir erreurs)."` |
| `f"proposition deja {p['status']}"` | `f"proposition déjà {p['status']}"` |
| `"proposition non lancable : "` | `"proposition non lançable : "` |
| `"refus a la revalidation : "` | `"refus à la revalidation : "` |

### distributed/coordinator/ext_arena.py

| avant | après |
|---|---|
| `f"Tournoi round-robin ({len(keys)} agents, {len(tasks)} duels) depuis {b['base_task']}"` | `f"Tournoi round-robin ({len(keys)} agents, {len(tasks)} {'duel' if len(tasks) == 1 else 'duels'}) depuis {b['base_task']}"` |

### distributed/coordinator/ext_governance.py

| avant | après |
|---|---|
| `"titre requis (1 a 200 caracteres)"` | `"titre requis (1 à 200 caractères)"` |
| `"texte requis (1 a 5000 caracteres)"` | `"texte requis (1 à 5000 caractères)"` |
| `"categorie inconnue (01 a 09)"` | `"catégorie inconnue (01 à 09)"` |

### distributed/coordinator/ext_notebook.py

| avant | après |
|---|---|
| `"reference obligatoire (1 a 200 caracteres)"` | `"référence obligatoire (1 à 200 caractères)"` |
| `f"texte trop long (max {MAX_TEXT} caracteres)"` | `f"texte trop long (max {MAX_TEXT} caractères)"` |
| `"note refusee (donnee sensible detectee : "` | `"note refusée (donnée sensible détectée : "` |
| `") : rien n'a ete enregistre"` | `") : rien n'a été enregistré"` |
| `"note corrigee introuvable"` | `"note corrigée introuvable"` |
| `"les protocoles se preenregistrent par /api/v1/x/sequential/preregister"` | `"les protocoles se préenregistrent par /api/v1/x/sequential/preregister"` |
| `"experience et groupe de comparaison obligatoires"` | `"expérience et groupe de comparaison obligatoires"` |
| `"un protocole est deja preenregistre pour cette comparaison : il ne peut pas etre remplace"` | `"un protocole est déjà préenregistré pour cette comparaison : il ne peut pas être remplacé"` |
| `f"Protocole sequentiel SPRT preenregistre (sha {sha[:12]})` | `f"Protocole séquentiel SPRT préenregistré (sha {sha[:12]})` |
| `"aucun protocole preenregistre : aucun arret anticipe n'est autorise (test a effectif fixe seulement)"` | `"aucun protocole préenregistré : aucun arrêt anticipé n'est autorisé (test à effectif fixe seulement)"` |
| `"b et c doivent etre positifs"` | `"b et c doivent être positifs"` |
| `"Carnet en ajout seul : une correction est une nouvelle note. Aucun secret n'est accepte."` | `"Carnet en ajout seul : une correction est une nouvelle note. Aucun secret n'est accepté."` |

### distributed/coordinator/ext_perf.py

| avant | après |
|---|---|
| `raise ValueError("aucun reglage")` | `raise ValueError("aucun réglage")` |
| `raise LookupError("PC inconnu ou revoque")` | `raise LookupError("PC inconnu ou révoqué")` |
| `"Reglage envoye : applique au prochain contact du PC (~20 s s'il est en ligne)."` | `"Réglage envoyé : appliqué au prochain contact du PC (~20 s s'il est en ligne)."` |

### distributed/coordinator/ext_rcmd.py

| avant | après |
|---|---|
| `"trop de codes faux : activation bloquee 15 min"` | `"trop de codes faux : activation bloquée 15 min"` |
| `"PC inconnu ou revoque"` | `"PC inconnu ou révoqué"` |
| `"activation a distance interdite par le serveur (OFSI_RCMD_ENABLE / OFSI_RCMD_PIN absents de la configuration Coolify)"` | `"activation à distance interdite par le serveur (OFSI_RCMD_ENABLE / OFSI_RCMD_PIN absents de la configuration Coolify)"` |
| `l'activation a distance demande l'agent 2.8` | `l'activation à distance demande l'agent 2.8` |
| `("Activation" if on else "Desactivation") + " envoyee : appliquee en ~1 s (agent >= 3.3), sinon au prochain contact du PC (~20 s)."` | `("Activation" if on else "Désactivation") + " envoyée : appliquée en ~1 s (agent >= 3.3), sinon au prochain contact du PC (~20 s)."` |
| `"duree invalide"` | `"durée invalide"` |
| `"Commande envoyee : recue en ~1 s par un agent >= 3.3, sinon au prochain contact du PC (~20 s)."` | `"Commande envoyée : reçue en ~1 s par un agent >= 3.3, sinon au prochain contact du PC (~20 s)."` |

### distributed/coordinator/ext_training.py

| avant | après |
|---|---|
| `La force se mesure par une evaluation appariee (paired_eval) sur des parties tenues a l'ecart.` | `La force se mesure par une évaluation appariée (paired_eval) sur des parties tenues à l'écart.` |
| `Taux de victoire interne (200 dernieres parties d'entrainement, adversaires et cartes du curriculum) : indicateur d'entrainement,` | `Taux de victoire interne (200 dernières parties d'entraînement, adversaires et cartes du curriculum) : indicateur d'entraînement,` |
| `echantillons pris par le coordinateur a la reception des heartbeats (aucun point quand la machine est hors ligne)` | `échantillons pris par le coordinateur à la réception des heartbeats (aucun point quand la machine est hors ligne)` |
| `f"mesure sur {len(pts) - 1 - i} updates (env_steps / wall_s)"` | `f"mesuré sur {len(pts) - 1 - i} {'update' if len(pts) - 1 - i == 1 else 'updates'} (env_steps / wall_s)"` |
| `"moyenne de decisions_per_s (10 dernieres updates)"` | `"moyenne de decisions_per_s (10 dernières updates)"` |
| `return None, "aucune mesure de debit"` | `return None, "aucune mesure de débit"` |
| `Temps restant = (cible - avancement) / debit mesure ; estimation lineaire, sans les pauses ni les reprises a venir.` | `Temps restant = (cible - avancement) / débit mesuré ; estimation linéaire, sans les pauses ni les reprises à venir.` |
| `return 404, {"error": "tache inconnue"}` | `return 404, {"error": "tâche inconnue"}` |

### distributed/coordinator/ext_reports.py

| avant | après |
|---|---|
| `centre par composante connexe ; IC95 = percentiles 2,5/97,5 de {boot} reechantillonnages bootstrap parametriques (graine {seed}) ; regularisation {prior} pseudo-victoire par sens et par couple.` | `centré par composante connexe ; IC95 = percentiles 2,5/97,5 de {boot} rééchantillonnages bootstrap paramétriques (graine {seed}) ; régularisation {prior} pseudo-victoire par sens et par couple.` |
| `Les strates fines ont un faible effectif : lecture descriptive, aucune correction pour comparaisons multiples (ne pas conclure sur une strate isolee).` | `Les strates fines ont un faible effectif : lecture descriptive, aucune correction pour comparaisons multiples (ne pas conclure sur une strate isolée).` |
| `Seules les evaluations appariees reelles (paires discordantes) entrent dans le classement ; une evaluation seule ne produit aucune note.` | `Seules les évaluations appariées réelles (paires discordantes) entrent dans le classement ; une évaluation seule ne produit aucune note.` |
| `Les notes ne sont comparables qu'a l'interieur d'une composante connexe du graphe de comparaisons et d'un meme protocole.` | `Les notes ne sont comparables qu'à l'intérieur d'une composante connexe du graphe de comparaisons et d'un même protocole.` |
| `cout = cpu_seconds + gpu_seconds reels de la tache d'entrainement source ET de la tache d'evaluation ; un cout inconnu ou nul rend le point « indisponible » (hors front), jamais 0.` | `coût = cpu_seconds + gpu_seconds réels de la tâche d'entraînement source ET de la tâche d'évaluation ; un coût inconnu ou nul rend le point « indisponible » (hors front), jamais 0.` |
| `Le front utilise les taux observes : des IC qui se chevauchent n'etablissent pas la dominance.` | `Le front utilise les taux observés : des IC qui se chevauchent n'établissent pas la dominance.` |
| `Indisponible tant qu'une meme tache n'a pas au moins deux checkpoints distincts evalues au meme protocole. Les taux sont independants (non apparies) : comparez les IC de Wilson, ou lancez une evaluation appariee.` | `Indisponible tant qu'une même tâche n'a pas au moins deux checkpoints distincts évalués au même protocole. Les taux sont indépendants (non appariés) : comparez les IC de Wilson, ou lancez une évaluation appariée.` |
| `"fichiers d'evaluation par partie indisponibles sur le coordinateur"` | `"fichiers d'évaluation par partie indisponibles sur le coordinateur"` |
| `IC de Wilson 95 % par agent ; IC de l'ecart B - A = approximation normale sur les paires discordantes (peu fiable si peu de paires discordantes).` | `IC de Wilson 95 % par agent ; IC de l'écart B - A = approximation normale sur les paires discordantes (peu fiable si peu de paires discordantes).` |
| `p = McNemar exact bilateral, sans correction pour comparaisons multiples (une seule comparaison pre-enregistree est interpretable).` | `p = McNemar exact bilatéral, sans correction pour comparaisons multiples (une seule comparaison préenregistrée est interprétable).` |
| `f"Resultat PARTIEL : {g.get('done')}/{g.get('shards')} fragments termines."` | `f"Résultat PARTIEL : {g.get('done')}/{g.get('shards')} {'fragment terminé' if g.get('done') == 1 else 'fragments terminés'}."` |
| `("Experience", d["experiment"])` | `("Expérience", d["experiment"])` |
| `("Agent A (reference)", d["a"])` | `("Agent A (référence)", d["a"])` |
| `IC95 {_pc(wa[0])} a {_pc(wa[1])}` | `IC95 {_pc(wa[0])} à {_pc(wa[1])}` |
| `IC95 {_pc(wb[0])} a {_pc(wb[1])}` | `IC95 {_pc(wb[0])} à {_pc(wb[1])}` |
| `("Ecart B - A", f"{_pp(diff['d'])} (IC95 {_pp(diff['lo'])} a {_pp(diff['hi'])})")` | `("Écart B - A", f"{_pp(diff['d'])} (IC95 {_pp(diff['lo'])} à {_pp(diff['hi'])})")` |
| `"ecart etabli (p < 0,05)" if n and p < .05 else "ecart NON etabli"` | `"écart établi (p < 0,05)" if n and p < .05 else "écart NON établi"` |
| `"eligible" if pr.get("eligible") else "non eligible : "` | `"éligible" if pr.get("eligible") else "non éligible : "` |
| `sh = ["Carte", "Difficulte", "n", "B seul/A seul", "Ecart B - A", "p exact", "faible effectif"]` | `sh = ["Carte", "Difficulté", "n", "B seul/A seul", "Écart B - A", "p exact", "faible effectif"]` |
| `f"aucune evaluation appariee '{compare_key}' dans {experiment}"` | `f"aucune évaluation appariée '{compare_key}' dans {experiment}"` |
| `raise ValueError("cost doit etre total, cpu ou gpu")` | `raise ValueError("cost doit être total, cpu ou gpu")` |
| `Stratification carte x difficulte` | `Stratification carte x difficulté` |
| `non calculee` | `non calculée` |
| `"Parties appariees (n)"` | `"Parties appariées (n)"` |

### distributed/coordinator/promotion.py

| avant | après |
|---|---|
| `f"aucune evaluation appariee '{compare_key}' dans {experiment}"` | `f"aucune évaluation appariée '{compare_key}' dans {experiment}"` |
| `f"fragments non termines : {not_done[:10]}"` | `f"fragments non terminés : {not_done[:10]}"` |
| `f"{len(rows)} fragment(s) < {MIN_SHARDS} requis"` | `f"{len(rows)} {'fragment' if len(rows) == 1 else 'fragments'} < {MIN_SHARDS} requis"` |
| `parties appariees < {MIN_N} requises (puissance insuffisante)` | `parties appariées < {MIN_N} requises (puissance insuffisante)` |
| `"fragment(s) hors CPU fp32 : appariement non reproductible"` | `"au moins un fragment hors CPU fp32 : appariement non reproductible"` |
| `"fragment(s) a device_mode autre que cpu, ou executes sur GPU : appariement fp32 non garanti"` | `"au moins un fragment à device_mode autre que cpu, ou exécuté sur GPU : appariement fp32 non garanti"` |
| `f"reference non unique : {sorted(ref)}"` | `f"référence non unique : {sorted(ref)}"` |
| `f"la reference {sorted(ref)} n'est pas le champion courant {champ['sha'][:12]}"` | `f"la référence {sorted(ref)} n'est pas le champion courant {champ['sha'][:12]}"` |
| `"fragments non marques role=confirmation (parties de confirmation inedites exigees)"` | `"fragments non marqués role=confirmation (parties de confirmation inédites exigées)"` |
| `f"graines de confirmation deja utilisees en selection par {[t['id'] for t in used][:5]}"` | `f"graines de confirmation déjà utilisées en sélection par {[t['id'] for t in used][:5]}"` |

### distributed/coordinator/ext_strategy.py

| avant | après |
|---|---|
| `"McNemar exact bilateral alpha=0.05 sur les parties appariees (memes cartes/graines/bots/difficultes). Un bras retenu en developpement doit etre "` | `"McNemar exact bilatéral alpha=0.05 sur les parties appariées (mêmes cartes/graines/bots/difficultés). Un bras retenu en développement doit être "` |
| `"CONFIRME sur des graines independantes, sans regression significative sur le protocole de base (controle d'oubli). Sinon : hypothese non confirmee."` | `"CONFIRMÉ sur des graines indépendantes, sans régression significative sur le protocole de base (contrôle d'oubli). Sinon : hypothèse non confirmée."` |
| `raise ValueError("facteurs : 1 a 3 parametres")` | `raise ValueError("facteurs : 1 à 3 paramètres")` |
| `f"facteur {k} : 2 a 4 niveaux distincts"` | `f"facteur {k} : 2 à 4 niveaux distincts"` |
| `se chevauchent : validation non independante` | `se chevauchent : validation non indépendante` |
| `protocole de base eval2 (8/12 bots, petites cartes) : non representatif d'un lobby public` | `protocole de base eval2 (8/12 bots, petites cartes) : non représentatif d'un lobby public` |
| `conflit : le bras et le handicap du scenario fixent tous deux` | `conflit : le bras et le handicap du scénario fixent tous deux` |
| `"ESTIME : taux de desaccord suppose, pas mesure"` | `"ESTIMÉ : taux de désaccord supposé, pas mesuré"` |
| `f"{len(tasks)} taches > {MAX_TASKS}"` | `f"{len(tasks)} {'tâche' if len(tasks) == 1 else 'tâches'} > {MAX_TASKS}"` |
| `"parametres non transportables vers un worker"` | `"paramètres non transportables vers un worker"` |
| `"Hypothese : le(s) bras differe(nt) de la base en taux de victoire apparie. Aucun gain revendique avant confirmation independante."` | `"Hypothèse : les bras diffèrent de la base en taux de victoire apparié. Aucun gain revendiqué avant confirmation indépendante."` |
| `"choisissez une variante differente de la base"` | `"choisissez une variante différente de la base"` |
| `"aucune cellule differente de la base"` | `"aucune cellule différente de la base"` |
| `"le bras retenu est identique a la base"` | `"le bras retenu est identique à la base"` |
| `"Micro-entrainement = HYPOTHESE. B (checkpoint micro-entraine) contre A (checkpoint source EXACT) en paired_eval CPU, McNemar exact bilateral alpha=0.05 : "` | `"Micro-entraînement = HYPOTHÈSE. B (checkpoint micro-entraîné) contre A (checkpoint source EXACT) en paired_eval CPU, McNemar exact bilatéral alpha=0.05 : "` |
| `"(1) scenario cible, graines 'cible' ; (2) controle d'oubli sur le protocole de base, graines 'oubli' disjointes. Graines d'entrainement 't...' "` | `"(1) scénario cible, graines 'cible' ; (2) contrôle d'oubli sur le protocole de base, graines 'oubli' disjointes. Graines d'entraînement 't...' "` |
| `"disjointes par construction des graines d'evaluation 'e...'. Gain cible non retenu si l'oubli montre une regression significative. "` | `"disjointes par construction des graines d'évaluation 'e...'. Gain cible non retenu si l'oubli montre une régression significative. "` |
| `"JAMAIS de promotion automatique : les taches portent role='micro' (refusees par la promotion, qui exige role='confirmation' sur graines inedites)."` | `"JAMAIS de promotion automatique : les tâches portent role='micro' (refusées par la promotion, qui exige role='confirmation' sur graines inédites)."` |
| `"init : SHA-256 (64 hexadecimaux) d'un checkpoint du coordinateur (depart EXACT obligatoire)"` | `"init : SHA-256 (64 hexadécimaux) d'un checkpoint du coordinateur (départ EXACT obligatoire)"` |
| `"scenario obligatoire pour un micro-entrainement cible"` | `"scénario obligatoire pour un micro-entraînement ciblé"` |
| `"handicap de spawn : regle du PROFESSEUR, sans effet sur un agent neuronal -> refuse pour un micro-entrainement"` | `"handicap de spawn : règle du PROFESSEUR, sans effet sur un agent neuronal -> refusé pour un micro-entraînement"` |
| `f"train : cles permises {sorted(` | `f"train : clés permises {sorted(` |
| `"train.value_warmup doit etre < train.updates"` | `"train.value_warmup doit être < train.updates"` |
| `"Strategy Studio · micro-entrainement cible (ppo_train court, depart EXACT)"` | `"Strategy Studio · micro-entraînement ciblé (ppo_train court, départ EXACT)"` |
| `f"Strategy Studio · micro-entrainement · {'scenario cible' if ph == 'cible' else 'controle d oubli (protocole de base)'}"` | `"Strategy Studio · micro-entraînement · " + ("scénario cible" if ph == "cible" else "contrôle d'oubli (protocole de base)")` |
| `entrainees ici mais JAMAIS VUES du protocole de base : le controle d'oubli n'est plus « hors distribution » sur ces cartes` | `entraînées ici mais JAMAIS VUES du protocole de base : le contrôle d'oubli n'est plus « hors distribution » sur ces cartes` |
| `f"micro-entrainement de {md or budget} decisions : effet attendu faible, puissance non estimee (non concluant par defaut)"` | `f"micro-entraînement de {md or budget} décisions : effet attendu faible, puissance non estimée (non concluant par défaut)"` |
| `"Hypothese : un micro-entrainement cible ameliore le taux de victoire apparie sur le scenario sans regression sur le protocole de base. Aucun gain revendique."` | `"Hypothèse : un micro-entraînement ciblé améliore le taux de victoire apparié sur le scénario sans régression sur le protocole de base. Aucun gain revendiqué."` |
| `f"Micro-entrainement {sp['maps']} depuis {init[:12]}"` | `f"Micro-entraînement {sp['maps']} depuis {init[:12]}"` |
| `raise ValueError("fournir variant, params ou scenario")` | `raise ValueError("fournir variant, params ou scénario")` |

### distributed/coordinator/server.py

| avant | après |
|---|---|
| `"versions de code differentes entre fragments : comparer avec prudence"` | `"versions de code différentes entre fragments : comparer avec prudence"` |
| `"stockage prive non configure (OFSI_PRIVATE_BACKEND) : les artefacts restent sur le VPS uniquement"` | `"stockage privé non configuré (OFSI_PRIVATE_BACKEND) : les artefacts restent sur le VPS uniquement"` |
| `b.get("why", "experience annulee")` | `b.get("why", "expérience annulée")` |
| `{"error": "SHA-256 du bundle different du manifeste"}` | `{"error": "SHA-256 du bundle différent du manifeste"}` |
| `"version revoquee")` | `"version révoquée")` |
| `{"error": "stockage prive non configure"}` | `{"error": "stockage privé non configuré"}` |
| `{"error": "publication GitHub non configuree"}` | `{"error": "publication GitHub non configurée"}` |
| `why="auto-test en echec pour une raison propre a la machine : version laissee en canari (ni approuvee ni revoquee)"` | `why="auto-test en échec pour une raison propre à la machine : version laissée en canari (ni approuvée ni révoquée)"` |
| `by="selftest canari en echec"` | `by="selftest canari en échec"` |
| `"canal instantane desactive (OFSI_INSTANT_CONTROL=0)"` | `"canal instantané désactivé (OFSI_INSTANT_CONTROL=0)"` |
| `"trop de PC en attente sur le canal instantane : heartbeat seul"` | `"trop de PC en attente sur le canal instantané : heartbeat seul"` |
| `"non authentifie"` | `"non authentifié"` |

### distributed/coordinator/store.py

| avant | après |
|---|---|
| `why="artefacts non references conserves : pas encore verifies dans le stockage prive"` | `why="artefacts non référencés conservés : pas encore vérifiés dans le stockage privé"` |

### distributed/coordinator/instances.py

| avant | après |
|---|---|
| `workers tournent en meme temps avec la meme identite (agents` | `workers tournent en même temps avec la même identité (agents` |
| `seule la premiere session recoit des taches. Arreter les autres (OFSI-Setup stop dans chaque dossier, ou fermer les fenetres)` | `seule la première session reçoit des tâches. Arrêter les autres (OFSI-Setup stop dans chaque dossier, ou fermer les fenêtres)` |
| `f"deuxieme session vivante pour cette identite (session {sid[:8]} ; une autre session tourne deja) : claim refuse"` | `f"deuxième session vivante pour cette identité (session {sid[:8]} ; une autre session tourne déjà) : claim refusé"` |

### distributed/coordinator/privstore.py

| avant | après |
|---|---|
| `huggingface_hub n'est pas installe sur le coordinateur (pip install huggingface_hub==<version epinglee>)` | `huggingface_hub n'est pas installé sur le coordinateur (pip install huggingface_hub==<version épinglée>)` |
| `why="visibilite du depot prive non confirmee (publique ou inconnue) : AUCUN envoi"` | `why="visibilité du dépôt privé non confirmée (publique ou inconnue) : AUCUN envoi"` |
| `error="depot non confirme prive : envoi refuse"` | `error="dépôt non confirmé privé : envoi refusé"` |
| `error="re-telechargement different de l'original (corruption)"` | `error="re-téléchargement différent de l'original (corruption)"` |

### distributed/coordinator/publisher.py

| avant | après |
|---|---|
| `"fetch de controle impossible"` | `"fetch de contrôle impossible"` |
| `f"contenu different sur le distant : {r['path']}"` | `f"contenu différent sur le distant : {r['path']}"` |
| `why="verification distante impossible apres essais bornes"` | `why="vérification distante impossible après essais bornés"` |
| `why="visibilite du depot GitHub inconnue : aucune publication (aucune hypothese favorable)"` | `why="visibilité du dépôt GitHub inconnue : aucune publication (aucune hypothèse favorable)"` |
| `"contenu sensible detecte : non publie"` | `"contenu sensible détecté : non publié"` |
| `"fichier existant avec un contenu different (jamais ecrase)"` | `"fichier existant avec un contenu différent (jamais écrasé)"` |
| `why="branche distante absente : recree depuis l'etat local"` | `why="branche distante absente : recréée depuis l'état local"` |
| `RuntimeError("push refuse apres 4 essais")` | `RuntimeError("push refusé après 4 essais")` |
| `"note": "branche distante absente : rien a auditer"` | `"note": "branche distante absente : rien à auditer"` |
| `"aucun nettoyage automatique ; revoquer tout secret expose, puis decision du proprietaire sur l'historique"` | `"aucun nettoyage automatique ; révoquer tout secret exposé, puis décision du propriétaire sur l'historique"` |

### distributed/coordinator/incidents.py

| avant | après |
|---|---|
| `note="profil de la tache (env OFSI_OBS/OFSI_FRACS/OFSI_SPAWNFEAT) incompatible avec le checkpoint, ou peripherique vu par la tache contraire a son device_mode (GPU visible en mode cpu, GPU absent en mode gpu) : corriger puis relancer une copie"` | `note="profil de la tâche (env OFSI_OBS/OFSI_FRACS/OFSI_SPAWNFEAT) incompatible avec le checkpoint, ou périphérique vu par la tâche contraire à son device_mode (GPU visible en mode cpu, GPU absent en mode gpu) : corriger puis relancer une copie"` |
| `note="augmenter la RAM demandee (x1,5) et eviter cette machine"` | `note="augmenter la RAM demandée (x1,5) et éviter cette machine"` |
| `note="eviter cette machine ; repli CPU seulement si la tache l'autorise"` | `note="éviter cette machine ; repli CPU seulement si la tâche l'autorise"` |
| `note="libere de l'espace sur la machine (action locale)"` | `note="libérer de l'espace sur la machine (action locale)"` |
| `note="coupure reseau : reprise automatique, pas de contournement TLS/proxy"` | `note="coupure réseau : reprise automatique, pas de contournement TLS/proxy"` |
| `note="reparation ciblee du runtime (Updater/Setup) puis nouveau test"` | `note="réparation ciblée du runtime (Updater/Setup) puis nouveau test"` |
| `note="attendre/repointer vers une version compatible approuvee"` | `note="attendre/repointer vers une version compatible approuvée"` |
| `note="bail expire : reprise au dernier checkpoint confirme"` | `note="bail expiré : reprise au dernier checkpoint confirmé"` |
| `note="donnees ou checkpoint invalides : ne pas relancer a l'identique"` | `note="données ou checkpoint invalides : ne pas relancer à l'identique"` |
| `note="echec scientifique : decision requise, jamais de retry aveugle"` | `note="échec scientifique : décision requise, jamais de retry aveugle"` |
| `note="crash non classe : limite de tentatives"` | `note="crash non classé : limite de tentatives"` |

### distributed/coordinator/sequential.py

| avant | après |
|---|---|
| `(probabilite que B gagne parmi les paires discordantes sous H1)` | `(probabilité que B gagne parmi les paires discordantes sous H1)` |

### distributed/tests/fixtures/device_mode_legacy_golden.json

| avant | après |
|---|---|
| `coeurs demandes au total / emplacements occupes sur cette machine (8 occurrences, attente du test golden)` | `c\u0153urs demand\u00e9s au total / emplacements occup\u00e9s sur cette machine` |

### distributed/tests/test_multislot.py

| avant | après |
|---|---|
| `1 emplacement(s) libre(s)` | `1 emplacement libre` |

### distributed/tests/test_fleet.py

| avant | après |
|---|---|
| `"non rapportee"/"non rapporte" (attente)` | `"non rapportée"/"non rapporté"` |

### distributed/tests/test_compute.py

| avant | après |
|---|---|
| `Toutes les machines mesurees / sous-estimee (attentes)` | `Toutes les machines mesurées / sous-estimée` |
| `estimee depuis (attente)` | `estimée depuis` |

### distributed/tests/test_runtime_remote.py

| avant | après |
|---|---|
| `assertIn("reconnecte")` | `assertIn("reconnecté")` |

### distributed/tests/test_registry.py

| avant | après |
|---|---|
| `"result_id incoherent"` | `"result_id incohérent"` |

### distributed/tests/test_campaigns.py

| avant | après |
|---|---|
| `hypothese/reference (baseline)/criteres d'arret/criteres de promotion; budget declare; deja utilisees; confirmee; aucune version approuvee (disponible\|compatible); besoin d'implementation` | `accentués à l'identique` |

### distributed/tests/test_autonomy.py

| avant | après |
|---|---|
| `"compatibilite egale prouvee" (attente)` | `"compatibilité égale prouvée"` |

### distributed/tests/test_notebook.py

| avant | après |
|---|---|
| `"aucun arret anticipe" (attente)` | `"aucun arrêt anticipé"` |

### distributed/tests/test_publishing.py

| avant | après |
|---|---|
| `"contenu different" / "revoquer" (attentes)` | `"contenu différent" / "révoquer"` |

### distributed/tests/test_infra.py

| avant | après |
|---|---|
| `"attend le modele" / "profil different" / "parties appariees" / "deja utilisees" (attentes)` | `"attend le modèle" / "profil différent" / "parties appariées" / "déjà utilisées"` |

### distributed/tests/test_live_gph.py

| avant | après |
|---|---|
| `"deuxieme session vivante" (2 attentes)` | `"deuxième session vivante"` |

### distributed/tests/test_coordinator03.py

| avant | après |
|---|---|
| `"different" (attente, re-téléchargement différent)` | `"différent"` |

## Chaînes laissées volontairement (dépendance trouvée ou affichage non établi)

| fichier | chaîne | raison |
|---|---|---|
| `planner.py` (l.473, l.568) | `idle_reason` « arret demande » / « redemarrage demande » (+ `reason` « arret demande » renvoyé au worker) | `server.py` l.148 compare `idle_reason in ("arret demande", "redemarrage demande")` pour calculer `stopping`. Aussi des lignes déjà en base avec l'ancienne valeur. |
| `planner.py` | `reason` « machine en pause » | `worker/worker.py` (l.830, l.909) teste `r.get("reason") == "machine en pause"`. |
| `planner.py` l.676 | `error` « donnees invalides (validation du resultat) : … » | `incidents.py` classe les erreurs par expression régulière (`donnees invalides` → classe `data`). Accentuer ferait passer l'erreur en `crash`. Les éléments qui suivent (« résultat tronqué… ») sont, eux, accentués. |
| `store.py` | « espace disque du VPS sous la marge de securite… » (réponse à l'envoi d'artefact) | `incidents.py` : motif `espace disque` (classe `disk`). Non touché. |
| `pilot.py`, `ext_diag.py`, `ext_autonomy.py` | valeurs d'état `repare verifie`, `echec definitif`, `en cours de reprise` | Comparées par `ext_diag.py`, `ext_autonomy.py`, `web/js/pages/pilot.js` (table `INC`) et des tests. Seule la note de `stats` qui les cite a été accentuée (« réparé vérifié »). |
| `ext_fleet.py` | clés de mode `tache`, `inconnu` | Valeurs d'état (`MODES`, aussi `ext_runtime.LAUNCH`, `worker/deploy.MODES`). |
| `ext_runtime.py` | `variante choisie : …`, `publiee`, `ancien`, `exige`, `hors ligne`, `proxy` | Motifs qui analysent le journal / la raison produits par le worker (`_CHOICE_RX`, `_driver_advice`). |
| `ext_registry.py` | `quality` : états `ok` / `inconnu` / `alerte`, `verdict` `verifie` / `refuse` (table `reg_imports`) | Valeurs d'état. |
| `ext_campaigns.py`, `ext_autonomy.py` | statuts `terminee`, `annulee`, `arretee`, `ouverte`, `fermee`, `proposee`, `lancee`, `rejetee` | Valeurs d'état comparées et stockées. Elles s'affichent donc encore sans accent quand elles sont interpolées (ex. « proposition déjà lancee »). |
| `publisher.py` | README et messages de commit poussés sur la branche publique (« Resultats distribues… », « Reconstitution… ») | Pas affichés dans la console ; le contenu est comparé au dépôt distant (« contenu différent… ») : on ne modifie pas ce qui est publié. |
| `publisher.py` | valeur `{"blocked": "visibilite inconnue"}` | Affichage dans la console non établi, laissée par prudence. |
| `privacy.py` | `error_class_hint` « voir stockage prive », `storage` « prive (reference opaque : sha256) » | Champs du résumé public filtré (schéma publié), non affichés dans la console. |
| `planner.py` | `reason` de réponses aux workers uniquement : « bail perdu (tache reattribuee…) », « resultat tardif ignore/ecarte/invalide … » | Renvoyées seulement au worker (journal du worker), jamais à la console. |
| `ext_runtime.py`, `ext_live.py`, `ext_gph.py` | erreurs 404/413 des routes worker (« lot trop volumineux », « demande inconnue pour cette machine », « trop rapproche », …) | Routes réservées aux workers, non affichées. (`ext_diag.py` : « résultat trop volumineux » a été accentué par cohérence ; sans conséquence.) |
| `server.py` | « jeton d'enrolement invalide, expire ou epuise », messages 4xx de `/enroll`, 401, WebSocket | Côté installation / worker, pas la console (la console affiche son propre texte pour le 401). Laissées par prudence. |
| `server.py` | `by="selftest canari"` | Aucun accent à poser ; champ d'événement. |
| `distributed/common/strategy_variants.json` | `limites`, `non_supporte`… de `/api/v1/x/strategy` | Données hors périmètre (pas un `.py` du coordinateur) : textes encore sans accent dans l'API. À traiter à part. |
| `docs/governance/delivery.json` | `lots[*].criteres_acceptation`, `resultats_negatifs`… de `/api/v1/x/governance` | Données hors dépôt `distributed/` : textes encore sans accent dans l'API. |
| `realtime.py` (hors périmètre, modifié par un tiers) | `/api/v1/diagnostics` : « 46 événement(s) », etc. (accents déjà corrects, mais « (s) » encore présent) | Fichier exclu. |

## Lignes de test adaptées (attentes identiques au nouveau texte)

- `tests/fixtures/device_mode_legacy_golden.json` : référence « golden » du comparatif legacy. 28 × `aucune tache prete`, 4 × `coeurs demandes au total`, 4 × `emplacements occupes sur cette machine`, 4 × `autorises (` remplacés par les formes accentuées, écrites en séquences `\uXXXX` (le fichier est lu sans encodage explicite : reste ASCII, lisible sur Windows). JSON revalidé.
- Lignes modifiées (numéros de ligne après modification) : `test_autonomy.py` l.39 ; `test_campaigns.py` l.55, 60, 65, 70, 77, 101, 128 ; `test_compute.py` l.93-94, 99 ; `test_coordinator03.py` l.71, 233 ; `test_device_mode.py` l.140, 149, 173 ; `test_fleet.py` l.71 ; `test_infra.py` l.45, 225, 466, 474 ; `test_live_gph.py` l.252, 368 ; `test_multislot.py` l.46, 51, 67-68, 76-77, 139-140, 156, 160 (dont `json.dumps(..., ensure_ascii=False)` sur les 3 lignes qui cherchent un texte accentué dans un dump JSON) ; `test_notebook.py` l.54 ; `test_publishing.py` l.48, 66 ; `test_registry.py` l.176 ; `test_runtime_remote.py` l.227.

Le détail avant/après de chaque attente figure en fin de tableau.

## Corrections de forme à connaître

- `ext_diag.py` : le plan affiché « lancer la chaîne de diagnostic [‘resources’, ‘python’] » est devenu « … diagnostic resources, python » (jointure au lieu de la représentation de liste Python).
- `ext_registry.py` : `PARTIAL` devient « importé, provenance partielle » (constante réutilisée par le test). Les lignes déjà écrites en base gardent l'ancien texte.
- `planner.py` : `rate_source` reste `mesure` / `estime` (champ JSON) ; seul le libellé de la raison de score (`~0.01 h (mesuré|estimé)`) est accentué.
- Les textes déjà stockés en base (tâches, événements, notes du carnet, `parent_state` du registre) gardent leur ancien libellé ; seuls les nouveaux textes sont accentués.

## Vérification

- `python3 -m py_compile distributed/coordinator/*.py` : OK (tous les fichiers modifiés).
- Suite complète finale (`NODE_PATH=$(npm root -g) python3 -m unittest discover -s distributed/tests -t .`) : **615 tests lancés, 0 échec, 1 erreur, 12 ignorés** (732 s). L'unique erreur est `test_device_mode ... Traceability.test_describe` (`ModuleNotFoundError: torch`), la même que la référence. `test_ui_browser` et `test_rcmd_copy_browser` passent.
- Première passe complète intermédiaire : 3 échecs dus à mes changements (attentes « deuxieme session vivante » ×2 dans `test_live_gph.py`, « different » dans `test_coordinator03.py`) : attentes corrigées, modules relancés seuls (11 tests OK), puis suite complète relancée en entier (résultat ci-dessus). Plusieurs autres échecs trouvés pendant le travail en lançant les modules voisins (test_multislot, test_campaigns, test_compute, test_infra, test_publishing, test_registry, test_runtime_remote, test_notebook, test_autonomy, test_coordinator03, test_fleet, test_device_mode) ont été corrigés de la même façon (liste ci-dessus).
- Serveur de démonstration (port 8796, arrêté à la fin) relancé après les changements : `/api/v1/status` (`idle_reason` « aucune tâche compatible »), `/api/v1/pilot` (« télémétrie périmée (2 min) : capacité libre inconnue », « pas de nouvelles depuis 1 j 2 h », note de fourchette accentuée), `/api/v1/incidents` (note « réparé vérifié »), `/api/v1/x/fleet` (« non rapportée », note), `/api/v1/x/compute`, `/api/v1/x/training` : accents bien présents dans le JSON UTF-8.

## Non vérifié

- Les chemins qui ne se déclenchent qu'en production ou avec du matériel (agent anciens avec tâche de mise à jour, installation du moteur en vrai, publication GitHub réelle, stockage privé Hugging Face, RCMD réel) : relus et couverts seulement par les tests unitaires existants ; non observés dans l'API de démonstration.
- Les textes de `realtime.py`, `distributed/common/strategy_variants.json`, `docs/governance/delivery.json` (hors périmètre) restent partiellement non accentués / avec « (s) ».
- Pas de relecture visuelle dans l'interface web (le dossier `web/` est modifié par un tiers) ; seul le JSON de l'API a été relu.
- Une base de production existante garde ses anciens libellés pour les lignes déjà écrites (tâches, événements, carnet, registre).
- Aucune analyse exhaustive des chaînes qui ne contiennent aucun mot courant (la détection reposait sur des mots-outils français et des listes de mots) : des libellés très courts ou techniques ont pu échapper à la relecture.
