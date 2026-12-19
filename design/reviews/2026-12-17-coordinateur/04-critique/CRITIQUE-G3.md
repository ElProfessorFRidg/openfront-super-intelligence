# Critique G3 : prototype complet « Noir carbone × matière » (direction 5)

Date : 17 déc. 2026 · Rôle : ui-critic indépendant, n'a pas participé à la conception.
Objet : `05-prototype/directions/5/` (`index.html`, `style.css`, `js/*.js`), ouvert en `file://` avec Playwright (Chromium).
Preuves : `04-critique/g3/`. Scripts : `lib.js`, `parcours-iphone.js`, `parcours-pc.js`, `glissiere.js`, `defilement.js`, `balayage.js`, `contraste.js`, `sonde-cibles.js`. Journaux : les `.log` du même nom. Captures : `m-*`, `d-*`, `vue-*` (19 vues × 2 thèmes à 390 et 1280), `etat-*`, `feuille-*`.
Limites : le conteneur n'a pas SF Pro, j'ai forcé « Liberation Sans » comme l'auteur. Aucun test sur un vrai iPhone : le comportement de Safari iOS est déduit du comportement tactile de Chromium. Aucun temps mesuré.

---

## 1. Verdict (pour Aubin)

1. **Pas encore prêt à être porté dans la vraie application, mais il en est proche.** Score 77/100, et il reste 1 bloquant.
2. Le style est réussi et cohérent : noir profond, citron réservé aux actions, bloc « En cours » clair dans le thème clair, flou limité à 3 surfaces. Le contraste est bon partout (aucun texte actif sous 4,85:1 sur 3 630 mesurés).
3. Les 6 tâches principales passent toutes dans leur budget, sur iPhone comme sur PC, et 15 des 18 défauts de la critique précédente sont corrigés (dont l'heure de fin coupée).
4. **Bloquant** : la fiche d'une machine a perdu la plupart de ses actions. On ne peut ni installer ni réparer le moteur, alors que c'est justement la panne qui bloque 4 tâches dans la démo. On ne peut pas non plus renommer une machine, ni ouvrir la console, ni régler le mode et les performances, le démarrage automatique ou les versions en essai.
5. Bug nouveau : sur iPhone, **toucher** le rond de la glissière ouvre la confirmation puis la referme aussitôt. Glisser marche bien.
6. Il manque encore « Envoyer au PC » dans l'ajout d'un ordinateur, les raccourcis clavier `g` + lettre et Ctrl K sur PC, et plusieurs outils de Journaux et de Résultats (exports, filtres, carnet).
7. Hors ligne, les machines affichent encore « Occupée » ou « Libre » comme si c'était l'état actuel, et leurs interrupteurs désactivés restent citron.
8. À faire : dessiner les actions de la machine, corriger le toucher sur la glissière, puis écrire noir sur blanc ce qui sera repris tel quel de l'existant. Après ça, une contre-vérification courte suffit.

---

## 2. Score par dimension

Repères : baseline 33/100, mix partiel précédent 64/100. Seuil du gate : 85 sans bloquant.

| Dimension | Score | Preuve | Défaut principal (points retirés) | Solution |
|---|---|---|---|---|
| Tâches, ergonomie | **20/25** | `parcours-iphone.log`, `parcours-pc.log` : T1 à T6 dans le budget sur les deux formats | −3 : la panne du moteur ne peut pas être réparée, alors que l'interface la désigne comme cause de 4 tâches bloquées (« attendent le moteur réparé »). −1 : T5 sans « Envoyer au PC » ni lien OFSI-Setup. −1 : toucher la glissière ne fait rien (`glissiere.log`). | P0-1, P1-1, P1-2 |
| Composition | **12/15** | `vue-m-*`, `d-t1-accueil-sombre.png` | −1 : dans Plus, les libellés passent sur 2 lignes (« Versions du / code ») parce que la valeur à droite prend 40 % de la largeur (`vue-m-sombre-plus.png`). −1 : sur PC, le détail d'une éval répète la carte voisine sans rien ajouter (`d-resultats-sombre.png`). −1 : « Annuler » (destructif) est collé à « Suspendre » dans le pied de la fiche Entraînement (`m-t3-entrainement.png`). | P2-4, P3-2 |
| Hiérarchie | **12/15** | `m-t1-accueil-sombre.png` | −2 : 3 pilules citron de même poids sur le premier écran (Relancer, Voir la machine, pouce de la glissière). L'échec ne domine pas visuellement le PC hors ligne. −1 : sur iPhone, l'onglet Tâches cache « Terminées », « Favoris » et « Toutes » hors de l'écran (`balayage.log`, segments défilants). | P2-6, P3-3 |
| Actions et composants | **10/15** | `feuilles.js`, `balayage.log`, `parcours-iphone.log` | −3 : actions de la fiche machine absentes (§5 de l'architecture). −1 : « Se déconnecter » dans la feuille Compte est un bouton mort (`feuilles.js:216`, `aria-disabled` sans action). −1 : « Redémarrer le worker », risque moyen, se retrouve dans la zone dangereuse au lieu du menu. | P0-1, P2-1, P2-5 |
| Cohérence esthétique | **9/10** | `vue-*-clair-*`, `vue-*-sombre-*` | −1 : en lecture seule ou hors ligne, les interrupteurs désactivés gardent leur citron (`etat-m-horsligne-machines.png`) : la couleur d'action est utilisée sur un contrôle mort. | P2-2 |
| Personnalisation et états | **7/10** | `balayage.log` (états), `etat-*` | −1 : hors ligne, les tuiles montrent l'état ancien comme actuel (« Occupée », « 3 en ligne sur 4 »), contrairement au §7. −1 : en données anciennes, la fraîcheur n'apparaît que sur l'Accueil (ni Tâches, ni Machines). −1 : ni vues enregistrées, ni mémoire des dernières valeurs du formulaire (§8). Le badge « 3 » s'affiche aussi pendant le chargement. | P2-2, P2-3 |
| Responsive | **4/5** | `balayage.log` : aucun débordement de page à 360, 390, 430 et 1280, dans les 2 thèmes, sur les 19 vues | −1 : « Télécharger » est rogné de 5 px dans la fiche `ckpt_latest.pt` à 360 px. | P3-4 |
| Accessibilité | **3/5** | `contraste.log` (minimum 4,85:1), `parcours-pc.log` (Tab piégé dans les feuilles) | −1 : après Entrée sur « Relancer » dans une carte À traiter, le focus tombe sur `BODY`. −1 : le conteneur du rail reçoit le focus sans contour, les onglets `role=tablist` ignorent les flèches, et les petites feuilles laissent `#app` actif derrière le voile. | P2-7 |
| **Total** | **77/100** | | | |

---

## 3. Tâches réellement exécutées

Chaque appui ou clic est compté par le script, confirmations comprises. iPhone 390 × 844 (isMobile, hasTouch), PC 1280 × 800.

| Tâche | Budget iPhone / PC | Attendu | Observé | iPhone | PC | Résultat | Preuve |
|---|---|---|---|---|---|---|---|
| T1 Voir si tout tourne | 0 / 0 | Verdict et 1er élément au-dessus de 600 px | Verdict « 3 à traiter », bas à 142 px ; « Relancer » en bas à 350 px | 0 | 0 | **Réussi** | `m-t1-accueil-sombre.png`, `d-t1-accueil-sombre.png` |
| T2 Lire la cause | 1 / 1 | Cause en entier | Cause entière dès l'accueil, et en tête de la fiche (y = 270 à 329 px), sans rognage | 0 (1 dans la fiche) | 0 (1) | **Réussi** | `m-t2-feuille-echec.png`, `d-t2-echec.png` |
| T2 Relancer | 2 / 2 (1 dans la ligne) | L'élément disparaît de lui-même | Verdict 3 → 2, badge 2, fiche « En file », message | 1 depuis l'accueil, 2 depuis la fiche | 1 ou 2 | **Réussi** | `m-t2-apres-relance.png` |
| T2 Relancer ailleurs | 4 / 4 | Choix compatible présélectionné, incompatibles grisés avec leur raison | « Première machine disponible » cochée. cloud-ovh-1 (« Moteur à réparer »), Portable Aubin (« En pause ») et PC salon grisés, non choisissables. MSI : « Occupée · démarre après PPO it5 ». Le bouton et le message nomment la cible. | 3 | 3 | **Réussi** | `m-t2-ailleurs.png` |
| T3 Voir l'entraînement | 1 / 1 | Avancement, fin, courbe sans défiler | 71 %, « 18:47 » entier (bord droit 356 px, carte 374 px), courbe en bas à 424 px | 1 | 1 | **Réussi** (P0 précédent corrigé) | `m-t3-entrainement.png`, `d-t3-entrainement.png` |
| T3 Suspendre | conf. exigée | Confirmation, puis MSI libre | Feuille « La tâche s'arrête à son prochain point de reprise (212/300), MSI redevient libre » ; ensuite la tuile MSI affiche « Libre · PPO it5 suspendu » | 2 | – | **Réussi** | `parcours-iphone.log` |
| T3 Résultat d'une éval | 2 / 2 | Résultats › ligne | 70 %, 45/64, intervalle 58 à 80 %, difficultés | 2 | 2 | **Réussi** | `m-t3-resultat-eval.png`, `d-t3-resultats.png` |
| T4 Pause d'une machine libre | 2 / 2 | Pause visible sur la machine | Interrupteur de cloud-ovh-1 : en pause, message avec Annuler | 1 | 1 | **Réussi** | `m-t4-pause-libre.png` |
| T4 Pause d'une machine occupée | 3 / 3 | Confirmation nommant la tâche et l'avancement | « L'entraînement PPO it5 s'arrête à son prochain point de reprise (212/300) » | 2 | 2 | **Réussi** | `m-t4-confirm-msi.png` |
| T5 Ajouter un ordinateur | 3 + 1 geste d'envoi / 3 | Nom proposé en grisé, code, Envoyer au PC, lien OFSI-Setup | Machines › Ajouter › Créer le code : « Ordinateur 5 » en grisé (17 px, focus dans le champ), code affiché. **Pas d'« Envoyer au PC », pas de lien OFSI-Setup.** La copie échoue proprement dans le navigateur sans écran (« Copie impossible ici : sélectionne le code »). | 3 (+ Copier) | 3 | **Partiel** | `m-t5-etape1.png`, `m-t5-etape2.png` |
| T6 Approuver | 3 / 3 | Confirmation complète | Vrai geste tactile glissé jusqu'au bout → empreinte, date, signature, essai, résultat, « Remplace d4865a22 », bouton « Approuver ea67dc90 » | 2 | 2 (clic sur le pouce) | **Réussi** | `m-t6-confirmation.png` |
| T6 bis : toucher le pouce | – | Ouvre la confirmation | **La confirmation s'ouvre puis se ferme aussitôt** : séquence `layer → click:close → none` | – | OK à la souris | **Échec** | `glissiere.log` |
| Défilement depuis la glissière | – | La page défile | 251 → 478 px (témoin : 251 → 482) | – | – | **Réussi** | `defilement.log` |
| Révoquer la version | – | Confirmation avec conséquence | « Plus aucune version approuvée : les machines s'arrêteront de calculer » | 4 (Plus, Versions, Révoquer, confirmer) | 3 | **Réussi** | `m-revoquer-version.png` |
| Créer une tâche | 2 + 0 saisie | Valeurs en grisé, aucun champ vide | Tâches › Créer une tâche › Créer : « Entraînement PPO it6 » créé en tête de liste. Champs en 17 px. | 3 (Créer compris) | – | **Réussi** (formulaire réduit, voir §5) | `m-creer-tache.png` |
| Changer une priorité | – | Valeur actuelle préremplie | Lot 1 › Changer la priorité › Haute › Appliquer | 4 depuis Tâches | – | **Réussi** | `m-tache-en-file.png` |
| Journal d'une machine | 2 | – | Machines › cloud-ovh-1 › Journal | 3 | – | **Réussi** | `m-journal-machine.png` |
| Pilotage automatique | 2 + conf. | Confirmation | « Le pilotage attribuera et relancera les tâches seul, dans la limite de 6 actions par heure » | 4 | – | **Réussi** | `m-pilotage-auto.png` |
| Chercher une action | 1 | Actions trouvées | « relancer » → Relancer Éval it5 ; « pause » → Mettre MSI en pause ; « jeton » → Accès et jetons ; **« thème » → rien** | 2 | `/` marche, **Ctrl K et `g` + lettre ne font rien** | **Partiel** | `parcours-*.log` |
| Déconnexion et lecture seule | – | – | Plus › Se déconnecter › confirmer → Connexion. Sans jeton : « Jeton invalide », focus dans le champ (17 px). Avec « lecture » : mention « Lecture seule », 7 écritures sur 7 grisées, « + » et interrupteurs inactifs. **« Se déconnecter » de la feuille Compte ne fait rien.** | 3 + 2 | 3 au clavier (Tab ×14) | **Réussi**, avec un bouton mort | `m-connexion-erreur.png`, `m-lecture-accueil.png`, `m-compte.png` |
| État erreur | – | Récupérable | 1re relance : « Relance refusée : le serveur ne répond pas », le bouton devient « Réessayer » ; 2e : relancée | – | idem | **Réussi** | `etat-m-erreur-apres-relance.png` |
| Clavier seul (PC) | – | Tab, Entrée, Échap, focus visible | Ordre logique (rail, recherche, cartes, détail) ; Tab ×18 → Relancer ; Tab piégé dans la feuille ; Échap ferme. **Après Entrée sur Relancer, focus sur BODY.** Le conteneur du rail est un arrêt de focus sans contour. | – | – | **Partiel** | `parcours-pc.log`, `d-clavier-*.png` |

Console : **0 erreur et 0 avertissement** sur tous les scripts (`balayage.log`, `parcours-*.log`).
Flou : au plus **3 surfaces visibles** sur iPhone (dock, en-tête condensé, voile), **1** sur PC (rail) (`balayage.log`).
Anciennes routes : les 7 (`#entrainements`, `#experiences`, `#comparateur`, `#arene`, `#modeles`, `#donnees`, `#admin`) redirigent. Mais `#entrainements` atterrit sur la liste Tâches sur iPhone au lieu d'ouvrir l'entraînement en cours (§4.2).

---

## 4. Suivi de la critique précédente (`CRITIQUE-MIX.md`)

| Défaut | Statut | Vérification |
|---|---|---|
| P0-1 Heure de fin rognée | **Corrigé, vérifié** | Bord droit 356 px contre 374 px pour la carte ; rien de rogné à 360 px (`balayage.log`) |
| P1-1 Relancer ailleurs | **Corrigé, vérifié** | Groupe radio, présélection, raisons, bouton nommé (`m-t2-ailleurs.png`) |
| P1-2 Suspendre sans confirmation, MSI incohérente | **Corrigé, vérifié** | Feuille de confirmation, puis MSI « Libre · PPO it5 suspendu » |
| P1-3 Vocabulaire (Annuler, Ignorer, Mises à jour) | **Corrigé** | « Garder » ou « Fermer », « Classer », « Avancement ». Reste : le bouton d'annulation du message s'appelle « Annuler » (P3-1) |
| P1-4 Confirmation d'approbation incomplète | **Corrigé, vérifié** | `m-t6-confirmation.png` |
| P1-5 Focus et feuilles | **Partiel** | Tab piégé et `aria-labelledby` corrigés. Le focus revient sur le titre de la page (et non sur la glissière) après Échap, et tombe sur `BODY` quand l'élément d'origine disparaît |
| P2-1 « Autres actions » trop lourd | **Corrigé** | Rond de 48 px |
| P2-2 Rangée de pastilles | **Corrigé** | Retirée |
| P2-3 Glissière qui bloque le défilement et dort sous le dock | **Corrigé, vérifié** (`defilement.log`), **mais régression** : le toucher simple ne fait plus rien (P1-2) | |
| P2-4 Interrupteurs ambigus | **Corrigé** | Plus d'icône dans le pouce ; Annuler dans le message |
| P2-5 Boutons morts | **Partiel** | Recherche, avatar et Ajouter fonctionnent ; nouveau bouton mort : « Se déconnecter » dans la feuille Compte |
| P2-6 Symbole « en file » et ligne non cliquable | **Corrigé** | Trois barres, chevron, ouvre Tâches › En file |
| P3-1 Thème à 3 positions | **Corrigé** | Segments Système / Clair / Sombre |
| P3-2 Chevrons qui clignotent sans fin | **Corrigé** | `animation: shim 1.6s 2` |
| P3-3 Rail à moitié grisé | **Corrigé** | Toutes les entrées mènent à une vue |
| P3-4 Onglets du dock peu lisibles | **Corrigé** | 5,67:1 mesuré |
| P3-5 Focus du rail sans contour | **Non corrigé** | Arrêt 43 de `parcours-pc.log` |
| Écrans absents (Résultats, T5, états) | **Corrigé** | 19 vues et 7 états présents |

---

## 5. Couverture fonctionnelle

### 5.1 Les 19 pages (matrice §4.2)

| # | Page | Place dans le prototype | Couverture |
|---|---|---|---|
| 1 | Accueil | Accueil | Complète (verdict, À traiter, En cours, file, machines) |
| 2 | Entraînements | Fiche de la tâche (Résumé, Métriques, Journal, Configuration) | Partielle : pas d'historique matériel (`hw-history`) ni de filtre Toutes / En cours / Terminées ; `#entrainements` n'ouvre pas la fiche sur iPhone |
| 3 | Tâches | Tâches | Bonne : 7 regroupements, favoris, création, fiche. Manquent la recherche `#tq`, « Changer la version du code » et « Copier » (configuration) |
| 4 | Expériences | Résultats › Duels › D1 et Carnet (lecture seule) | **Fiche d'expérience absente** : priorité, pause, reprise et annulation de l'expérience ; regroupement « Par expérience » |
| 5 | Comparateur | Résultats : Évaluations, Duels, Classement, Courbes, Carnet | Partielle : pas de Qualité / coût (Pareto), ni de ligue et champions, ni de parties évaluées, ni de sélecteur de métrique, d'exports, d'ajout de note ou de préenregistrement |
| 6 | Parties | Résultats › Parties (lecteur marqué « Aperçu de démonstration ») | Partielle : pas de tournois, de direct, d'inspecteur de décisions ni de filtre par type d'action |
| 7–8 | Modèles et Données | Résultats › Modèles (3 filtres), épingler, télécharger, évaluer | Partielle : pas de copie de l'empreinte, de recherche ni de stockage privé |
| 9 | Machines | Machines, fiche machine | **Insuffisante** (voir 5.2) : filtres, favori machine, mise à jour automatique, jauges sur la liste PC, moteur et menu absents |
| 10 | Journaux | Plus › Journaux (recherche, niveau) | Partielle : pas de filtre par période, type, tâche ou machine, ni de « Plus ancien », de pause du direct, d'export ou de lien de la vue |
| 11 | Versions | Plus › Versions, À traiter | Partielle : pas de « Mettre en essai », de « Déploiement des EXE » ni d'historique |
| 12 | Pilotage | Plus › Pilotage | Bonne (mode, pause, observer, propositions, reste à calculer). « Annuler une décision » n'est pas visible faute de décision dans la démo |
| 13–17 | Campagnes, Calcul, Suivi, Studio, Stratégie | Plus › Atelier | Contenu réduit à des listes, **sans aucune action** (nouvelle campagne, aperçu, lancer, annuler ; simulateur ; suggestions ; 6 onglets et actions du Studio ; valider, planifier, confirmer en Stratégie) |
| 18 | Diagnostics | Plus › Diagnostics | Complète |
| 19 | Administration | Accès et jetons, Machines › Révoquées, Stockage | Partielle : « Afficher » et « Réautoriser » un jeton absents ; double confirmation « jeton puis ses N machines » non dessinée |

### 5.2 Ce qui manque (fonctions ou actions de `INVENTAIRE.md` §2 sans équivalent)

**Perdu, critique (bloquant, rien ne dit que ce sera conservé) :**
- Installer le moteur, le réparer, suivre l'installation, annuler la demande (§2.3). Le prototype affiche « Moteur à réparer », « Moteur absent », « attendent le moteur réparé », mais ne propose aucune action pour réparer.
- Le menu de la machine (§2.2) : Renommer, Mode et performances, Console à distance, Démarrage automatique (activer, désactiver, annuler la demande), Recevoir les versions en essai, Créer une tâche pour ce PC, Copier le lien.

**Perdu, non critique (à dessiner ou à déclarer) :**
- Mise à jour automatique du worker (case `#auauto`) ; filtres et favori de Machines ; jauges sur la liste PC (promises par la SYNTHESE).
- Fiche d'expérience (priorité, pause, reprise, annuler) ; « Tout classer » ; « Reporter 1 h » (seul 24 h existe, et la version n'a pas de durée).
- Tâche : Changer la version du code, Copier la configuration ; création : préréglages du serveur, « Vérifier les PC », « Créer en pause », mémoire des dernières valeurs.
- Ajout d'ordinateur : « Envoyer au PC » (feuille de partage) et lien OFSI-Setup (§5, T5).
- Global PC : `g` + lettre, Ctrl K, `?` (aide), « Actualiser maintenant », « Copier le lien de cette vue », « Enregistrer cette vue » et vues enregistrées (§8), « Installer l'application ».
- Versions : Mettre en essai. Jetons : Afficher, Réautoriser, double confirmation.

**Manque dans la maquette, acceptable si c'est écrit (aujourd'hui, ce n'est écrit nulle part dans `DIRECTION.md`) :**
- Contenu et actions des 5 pages d'Atelier : l'architecture §5 dit « actions inchangées sur place ». Il faut l'écrire dans `DIRECTION.md` (« repris tel quel, seul le style change »).
- Outils de Résultats (exports, carnet, préenregistrement, Pareto, ligue), de Parties (tournois, direct, inspecteur) et de Journaux (filtres, pagination, export) : à déclarer « repris de l'existant dans la nouvelle coque » avec leur place (menu « Exporter », barre d'outils).
- Ids et classes du contrat de tests (§4.3 : `#tabbar`, `#nt`, `#grp`, `.drawer`, `.pc`, `#pmode`, `[data-act=pc-menu]`, `#au`…) : aucun n'est présent dans le prototype, et `DIRECTION.md` ne liste pas les ruptures (contrainte 14 de l'architecture).

---

## 6. Défauts

### P0
**P0-1. La fiche machine n'a pas les actions de l'existant ; le moteur ne peut pas être réparé.**
Où : `js/feuilles.js:49-69` (`NC.detail` pour `m:`), `js/vues.js:62-68` (tuiles), `js/feuilles.js:203-206` (menu « Autres actions » sans entrée machine).
Pourquoi : l'interface désigne le moteur comme cause de l'échec et des 3 tâches en file, mais n'offre aucun moyen de le réparer. Six autres actions de l'existant (§2.2) n'ont plus de place. C'est une perte de fonctionnalité au sens du gate.
Correction :
1. Dans le Résumé de la fiche, une ligne « Moteur » avec l'état et un bouton près de l'objet : « Installer le moteur » (PC salon) ou « Réparer le moteur » (cloud-ovh-1). Le bouton ouvre une confirmation, puis un état « Installation en cours · dernière ligne du journal » avec « Annuler la demande ».
2. Un rond « Autres actions » (`NC.more('m:'+id)`) dans l'en-tête de la fiche, avec : Renommer (feuille, nom actuel prérempli), Mode et performances, Console à distance (désactivée avec « Agent trop ancien » si besoin), Démarrage automatique, Recevoir les versions en essai (confirmation), Créer une tâche pour ce PC (formulaire prérempli), Copier le lien, Redémarrer le worker.
3. Dans l'onglet Mises à jour, l'interrupteur « Mise à jour automatique ».
4. Sur la carte « PC salon » de l'accueil, « Installer le moteur » dans « Autres actions ».

### P1
**P1-1. Ajout d'ordinateur sans « Envoyer au PC » ni lien de téléchargement.**
Où : `js/feuilles.js:221-224`.
Correction : en étape 2, `navigator.share({ text: code })` derrière un bouton « Envoyer au PC », affiché seulement si `navigator.share` existe, sinon « Copier » seul. Ajouter une ligne « Télécharger OFSI-Setup » si `releases_url` est renseigné (§2, T5 ; Q3 par défaut : proposer le partage).

**P1-2. Toucher le pouce de la glissière ouvre puis referme la confirmation.**
Où : `js/app.js:356` (`if (!moved) openLayer(...)` au `pointerup`). Le clic qui suit le toucher tombe sur `.veil[data-a=close]`, qui vient d'être rendu sous le doigt (`glissiere.log` : `layer → click:close → none`). Constaté dans Chromium tactile ; très probable sur Safari iOS, qui envoie le clic après `touchend`.
Correction : au `pointerup` sans mouvement, ne rien faire et laisser le `click` ouvrir (ajouter `data-a="layer" data-k="approve"` sur `.slide-k` et retirer la branche `!moved`). Ou bien ouvrir dans un `setTimeout(…, 0)` après avoir neutralisé le clic suivant (`addEventListener('click', e => e.stopPropagation(), { capture: true, once: true })`).

**P1-3. Raccourcis clavier PC supprimés.**
Où : `js/app.js:309-323` (seul `/` est géré). L'architecture §4.1 demande de conserver Ctrl K et `g` + lettre (a, t, m, r, j, v, i, d, x, p, o, e).
Correction : Ctrl/⌘ K ouvre `search` ; une table `g` → vue avec un délai de 1 s entre les deux touches ; `?` ouvre une feuille « Raccourcis ».

### P2
**P2-1. Bouton mort « Se déconnecter » dans la feuille Compte.**
Où : `js/feuilles.js:216` (`aria-disabled="true"`, sans `data-a`).
Correction : `data-a="layer" data-k="logout"`.

**P2-2. Hors ligne et en lecture seule, l'état ancien est présenté comme actuel, et les contrôles morts restent citron.**
Où : `js/vues.js:62-68`, `style.css` (`.sw.on`).
Correction : hors ligne, le mot d'état des tuiles devient « Inconnu depuis 18:02 » (§7), et le titre de section dit « dernier état connu » au lieu de « 3 en ligne sur 4 ». Ajouter `.sw[disabled]{ filter: saturate(0); opacity: .5 }`.

**P2-3. Les données anciennes ne sont signalées que sur l'Accueil.**
Correction : réutiliser `.banner` sur Tâches et Machines quand `S.mode === 'ancien'` (« Données de 18:02 »), et « mise à jour il y a 8 min » à côté de l'avancement dans la fiche Entraînement.

**P2-4. « Annuler » (destructif) collé au bouton principal dans le pied de la fiche Entraînement.**
Où : `js/feuilles.js:46`.
Correction : déplacer « Annuler l'entraînement » dans une zone dangereuse en fin de Résumé (comme pour la tâche en file, l. 95), et laisser « Suspendre » seul en pied.

**P2-5. « Redémarrer le worker » est dans la zone dangereuse.**
Où : `js/feuilles.js:68`. L'architecture le place dans « Autres actions » (risque moyen).
Correction : le déplacer dans le menu de P0-1.

**P2-6. Trois pilules citron de même poids sur le premier écran iPhone.**
Où : `js/vues.js:40`. « Voir la machine » sur PC salon est une navigation, pas une action de résolution.
Correction : passer « Voir la machine » en `pill glass`. Une fois P0-1 fait, l'action citron de cette carte peut devenir « Installer le moteur », qui résout vraiment le problème.

**P2-7. Focus après une action qui retire l'élément.**
Où : `js/app.js:123` (`focusKey` échoue en silence quand la carte disparaît).
Correction : si la clé n'existe plus, donner le focus à la carte À traiter suivante, sinon au verdict. Ajouter `.rail:focus-visible{ outline: 2px solid var(--tx); outline-offset: -2px }` ou `tabindex="-1"` sur le conteneur. Gérer les flèches gauche et droite dans `.seg[role=tablist]`. Mettre `#app.inert` aussi sous les petites feuilles (`js/app.js:135`).

**P2-8. Contrat de tests non repris.**
Correction : soit garder dans le prototype `id="tabbar"` sur `.dock`, `id="fresh"` sur `.fresh`, `id="nt"` sur « Créer une tâche », `id="grp"` sur les segments, `class="pc"` sur les tuiles et `id="pmode"` sur le groupe de modes ; soit lister les ruptures dans `DIRECTION.md`.

### P3
- **P3-1.** Le bouton d'annulation des messages s'appelle « Annuler » (`index.html:79`) ; prendre « Défaire » pour ne pas le confondre avec l'action sur les tâches.
- **P3-2.** Dans Plus, les libellés passent sur 2 lignes : `.cr-row .row-v { max-width: 34% }` et `white-space: nowrap` sur le libellé, ou mettre la valeur sous le libellé.
- **P3-3.** Segments de Tâches à 390 px : « Favoris » et « Toutes » hors écran. Faire défiler le segment actif dans la vue et montrer le compte « 10 » dans le titre (déjà présent) ; ou passer « Favoris » et « Toutes » dans un menu.
- **P3-4.** Fiche `ckpt_latest.pt` à 360 px : « Télécharger » rogné de 5 px ; `.foot-2 { flex-wrap: wrap }`.
- **P3-5.** Recherche : « thème », « notifications » et « déconnexion » ne trouvent rien ; ajouter Préférences et Se déconnecter aux actions cherchables.
- **P3-6.** Pendant le chargement, le badge « 3 » s'affiche déjà sur le dock ; le masquer tant que `loadingUntil` n'est pas passé.
- **P3-7.** `#entrainements` sur iPhone : ouvrir la feuille de PPO it5 après la redirection.
- **P3-8.** Fiche machine sur PC : « Matériel » sur 2 lignes avec « Go » isolé (`vue-d-clair-machines.png`) ; mettre la valeur sous l'intitulé quand elle dépasse 40 caractères.

---

## 7. Gates bloquants (`critique-qa.md`)

| Gate | État | Justification |
|---|---|---|
| Perte de fonctionnalité critique | **Bloquant** | Installer ou réparer le moteur, et le menu machine (§2.2), sans équivalent ni déclaration de conservation (P0-1) |
| Données ou permissions altérées | OK | Lecture seule : 7 écritures sur 7 grisées sur iPhone, 8 sur 8 sur PC ; hors ligne idem ; toutes les actions sensibles sont confirmées |
| Tâche impossible | OK pour T1 à T6. « Réparer la cause d'un échec de moteur » est impossible, ce qui est couvert par le premier gate |
| Action inaccessible | Partiel | Couvert par P0-1 ; toucher la glissière (P1-2) a une alternative (glisser, menu « Autres actions › Approuver », recherche) |
| Débordement critique | OK | 0 débordement de page à 360, 390, 430 et 1280 ; 1 rognage mineur de 5 px |
| Erreur non récupérable | OK | La relance refusée garde la carte et propose « Réessayer », qui réussit |
| Absence de preuve visuelle | OK | Captures et journaux dans `04-critique/g3/` |

---

## 8. Risques pour l'intégration dans le vrai code

1. **Rendu complet par `innerHTML` à chaque action** (`app.js:118`). Avec le WebSocket qui pousse un état toutes les quelques secondes, une glissière en cours, la position de défilement d'une feuille, le texte saisi dans un champ de création ou le focus clavier seront perdus. Il faut des mises à jour ciblées par zone (verdict, À traiter, tuiles) et ne jamais réécrire une feuille ouverte.
2. **Ouverture d'une couche sous le doigt** (P1-2). Le même schéma (rendre un voile au `pointerup`) provoquera ailleurs des clics fantômes sur iOS. Il faut une règle commune : ouvrir au `click`, jamais au `pointerup`.
3. **Contrat de tests** (§4.3) : aucun id du contrat n'existe dans le prototype ; `test_ui_browser.py` cassera en masse si le portage reprend le HTML tel quel.
4. **Données en dur** : `NC.todos()`, `taskLine`, `comp()` et les feuilles de confirmation connaissent par leur nom « eval », « pcsalon », « ea67dc90 », « PPO it5 ». La généralisation (N alertes, N versions, N tâches) est à écrire, y compris les pluriels et le plafond « 3 + N autres » qui n'est pas dessiné.
5. **Coût du flou sur iPhone** : dock plus en-tête condensé plus voile (3 surfaces) pendant le défilement, et la lueur en `radial-gradient` sur `body`. Non mesuré sur appareil ; à tester sur un iPhone de 3 ou 4 ans en PWA.
6. **Compatibilité Safari** : `color-mix()` (Safari 16.2+), `inert` (15.5+), `100dvh` (15.4+), `mask-image` préfixé. Il faut une version minimale d'iOS déclarée, ou des replis.
7. **400 Ko de JS existants et 19 pages** : la nouvelle coque à 3 volets doit héberger des pages d'extension inconnues (« Atelier » par défaut, §4.1). Le prototype code les 5 pages en dur ; prévoir la table clé → section.
8. **Jeton et reconnexion PWA** : l'écran de connexion a `autocomplete="current-password"` (option 1 du §8), mais la question Q1 n'est pas tranchée ; la mémorisation de l'écran courant après expiration du jeton n'est pas dessinée.

---

## 9. Listes finales

### À corriger avant intégration (ordre)
1. P0-1 : actions de la fiche machine, dont Installer ou Réparer le moteur et son suivi.
2. P1-2 : toucher la glissière (ouvrir au `click`).
3. P1-1 : « Envoyer au PC » et lien OFSI-Setup dans l'ajout d'ordinateur.
4. Écrire dans `DIRECTION.md` une table « Repris tel quel de l'existant » (Atelier, outils de Résultats, Parties, Journaux, Jetons) et la liste des ruptures du contrat de tests (P2-8).
5. P2-1 : bouton « Se déconnecter » de la feuille Compte.
6. P2-2 : état hors ligne des machines et interrupteurs désactivés désaturés.
7. P2-4 et P2-5 : « Annuler l'entraînement » et « Redémarrer le worker » à la bonne place.

### Peut être corrigé pendant l'intégration
- P1-3 raccourcis `g`, Ctrl K et `?` (le code de l'existant les a déjà).
- P2-3 fraîcheur sur Tâches et Machines ; P2-6 poids des pilules ; P2-7 focus, flèches dans les onglets, `inert` ; P2-8 si l'option « garder les ids » est choisie.
- Fiche d'expérience, « Tout classer », « Reporter 1 h », version du code d'une tâche, préréglages et « Vérifier les PC » du formulaire, vues enregistrées, mémoire des dernières valeurs, mise à jour automatique, filtres et favoris des machines, jauges sur la liste PC.
- P3-1 à P3-8.
