# Concept B : le parc et ses objets

Fil de fer en niveaux de gris. Jeu de données : `03-concepts/CONTENU.md` (jeudi 17 déc. 2026, 18:10).
Fichiers : `build.js` génère les 13 maquettes `m-E*.html` et `d-E*.html` (HTML + CSS intégré, police système, aucune dépendance). `capture.js` prend les captures dans `shots/` et écrit `shots/mesures.json`. Pour regénérer : `node build.js && node capture.js`.

## Mini-croquis de l'écran d'ouverture (iPhone)

```
1 Arbre du parc              2 Boîte d'objets triés       3 Colonnes de Miller
2 à traiter         [loupe]  2 à traiter                  Expériences | Tâches | Détail
○ cloud-ovh-1                ▲ Éval it5… · cloud-ovh-1    it5       > | Éval… ▲ | cause…
 └▲ Éval it5 carte Monde     ⊘ PC salon                   D1          | PPO ●   |
⊘ PC salon                   ● PPO it5 · MSI 71 %         (illisible à 390 px)
● MSI                        ‖ Portable Aubin
 └● PPO it5 71 %             
‖ Portable Aubin [Reprendre]
□ File : 3

4 Graphe des relations       5 Chronologie par machine    6 Sélecteur d'objet
[MSI]──[PPO it5]──[it5]      MSI   ████████░░ PPO 18:47   [Machines|Tâches|Expé.]
   \                         ovh   ▲                       liste de l'objet choisi
[ovh]──▲[Éval Monde]         salon ····· hors ligne        détail empilé
                             port. ‖‖‖‖ pause

7 Verdict + fiche déroulée   8 Fil d'Ariane relationnel
2 à traiter                  Accueil › cloud-ovh-1 › Éval it5 carte Monde
▼ Éval it5 carte Monde       (liste plate, le chemin d'objets est le titre)
  cause, Relancer (accordéon) 
▸ PC salon
```

Doublons éliminés : 2 et 7 sont la même boîte de réception (c'est l'angle A, tâche immédiate) ; 8 n'est qu'un en-tête, repris dans 1 ; 6 ajoute un choix avant de voir quoi que ce soit. 3 et 4 ne tiennent pas à 390 px. 5 est joli mais montre mal la cause d'un échec.
**Choix : 1, l'arbre du parc, avec le fil d'Ariane de 8 dans chaque détail.** Les machines sont le seul point d'ancrage physique que tout partage : chaque tâche tourne sur une machine ou attend dans la file, chaque échec a eu lieu quelque part, chaque résultat a été produit quelque part. En les montrant imbriquées, l'écran explique tout seul pourquoi cloud-ovh-1 est libre (son moteur est cassé, c'est la cause de l'échec, et les 3 tâches en file l'attendent), sans texte d'aide.

## Intention

On voit toujours où l'on est et à quoi chaque chose est rattachée. Pas de page « Alertes », pas de page « Journaux » pour le quotidien : un problème est une marque sur son objet (barre noire à gauche + forme + mot), et le journal, les résultats et les performances sont des sections de la fiche de l'objet. On ouvre un objet, on lit sa cause, on agit, on rebondit sur les objets liés.

## Structure

- **Accueil = le parc.** Titre = verdict (« 2 à traiter » ou « Tout tourne ») + fraîcheur. Dessous, un arbre : une ligne par machine, ses tâches en enfants (trait de rattachement), problèmes d'abord, puis le reste ; la file d'attente est traitée comme une machine virtuelle. Sous l'arbre : le code (versions approuvée et en essai), le dernier résultat, « Ajouter un ordinateur », « Machines révoquées ». L'Accueil remplace la section Machines : la liste des machines, c'est lui.
- **Fiches d'objet** (tâche, machine, expérience, résultat, version) toutes sur le même gabarit : contexte (expérience, type, machine) au-dessus du titre, état en forme + mot, puis cause ou progression, puis actions, puis « Liée à » (objets voisins tappables), puis journal filtré de l'objet, puis configuration et identifiant repliés.
- **Résultats** : liste où chaque ligne porte déjà son verdict et son origine (type · machine · heure). Le détail d'un duel montre les deux évaluations liées.
- **Plus** : Versions du code, Pilotage automatique, Journaux (vue globale), Stockage et publication, Accès et jetons, Diagnostics, les 5 pages d'Atelier en direct, Préférences, Se déconnecter à part.

## Navigation

- **iPhone : pile liste → détail**, retour en haut à gauche nommé par l'écran parent (« ‹ Accueil »). Dans un détail, les liens de contexte et les lignes « Liée à » poussent l'objet voisin dans la même pile : on passe de la tâche à sa machine puis à un résultat produit par cette machine, et le retour défait le chemin. Barre d'onglets de **4 entrées** : Accueil (badge = compteur à traiter), Tâches, Résultats, Plus. Recherche (loupe 44 px) en haut à droite de chaque section.
- **PC : trois colonnes** : rail (220 px, sections et le second niveau de Plus exposé directement, recherche Ctrl K, fraîcheur), liste maîtresse (400 px, même arbre que l'iPhone, ligne sélectionnée en gris), détail (le reste). Cliquer une ligne remplace seulement le détail : défilement et filtres de la liste restent. Le détail a un fil d'Ariane relationnel (« Accueil › cloud-ovh-1 › Éval it5 carte Monde ») et une bande de 3 relations (machine, expérience, objets bloqués ou suivants). À l'ouverture, le détail montre le premier élément à traiter.
- Actions directes dans les lignes de l'arbre : sur iPhone seulement « Reprendre » (machine en pause) ; sur PC aussi « Relancer » et « Reporter 24 h » sur les éléments à traiter.

## Composants

| Composant | Où | Remarque |
|---|---|---|
| Ligne d'arbre (nœud parent, nœud enfant avec trait de rattachement) | Accueil, Résultats, listes maîtresses | 56 px mini sur iPhone, nom 16 px gras, 2 lignes de complément au plus |
| Marque « à traiter » | ligne de l'objet | barre noire de 5 px à gauche + forme ▲ ou ⊘ + mot en gras ; jamais une couleur |
| Formes d'état | partout | ● Occupée / En cours, ○ Libre, ‖ En pause, ⊘ Hors ligne, ▲ Échouée, □ En file, ✓ dans un cercle Réussie / Approuvée, demi-cercle En essai, horloge pointillée Reporté |
| Fil de contexte | au-dessus de chaque titre de détail | liens soulignés, 44 px de haut sur iPhone |
| Bande de relations (PC) / bloc « Liée à » (iPhone) | détails | lignes tappables vers les objets voisins |
| Bloc cause | détail d'une tâche échouée | trait noir à gauche, texte entier à la ligne, 16 px |
| Choix « Relancer sur » | déplié sous les boutons, dans la fiche | MSI proposée et présélectionnée ; incompatibles grisés en pointillé avec leur raison |
| Confirmation en place | fiche (pause d'une machine occupée, approbation de version) | nomme l'objet et la conséquence ; boutons « Mettre en pause » / « Garder » |
| Zone dangereuse | bas de fiche | boutons à bord pointillé, séparés des autres actions |
| Contrôle segmenté | Résultats (Tout, Évals, Duels, Parties, Modèles), suivi de tâche (Résumé, Journal, Configuration) | 44 px |
| Courbe SVG | suivi d'entraînement | étiquettes directes (0,59, meilleur 0,62, reste 88), graduations 0,2 · 0,4 · 0,6 |

Typo : 30 px (verdict), 26 / 24 px (titre d'écran), 16 px (nom d'objet, corps des fiches), 14 / 15 px (compléments), 13 px (étiquettes de section). Gris de texte secondaire #5f5f5f : 6,4:1 sur blanc, 5,0:1 sur la ligne sélectionnée #e3e3e3. Contours de champ #858585 : 3,7:1.

## Tâches (comptes faits sur mes écrans, depuis l'app ouverte)

| Tâche | Budget iPhone / PC | iPhone (concept B) | PC (concept B) | Écran |
|---|---|---|---|---|
| T1 Voir si tout tourne | 0 / 0 | **0 tap, 0 défilement** : verdict et premier élément à traiter finissent à y = 312 px (mesuré) | **0 clic** | m-E1, d-E1 |
| T2 Lire la cause d'un échec | 1 / 1 | **1 tap** (la ligne de l'arbre en montre déjà 2 lignes) | **0 clic** : le détail s'ouvre sur le premier élément à traiter ; 1 clic sinon | m-E2, d-E1 |
| T2 Relancer | 2 / 2 (1) | **2 taps** (ligne, Relancer) | **1 clic** (Relancer dans la ligne) | m-E2, d-E1 |
| T2 Relancer sur une autre machine | 4 / 4 | **3 taps** (ligne, Relancer ailleurs, Relancer sur MSI) | **2 clics** (Relancer ailleurs, Relancer sur MSI) ; 3 si un autre objet est sélectionné | m-E2, d-E2 |
| T3 Voir l'entraînement en cours | 1 / 1 | **1 tap** (ligne Entraînement PPO it5 sous MSI) ; progression, fin estimée et haut de la courbe visibles sans défiler | **1 clic** | m-E3, d-E3 |
| T3 Résultat d'une éval terminée | 2 / 2 | **1 tap** (onglet Résultats : le verdict est dans la ligne) ; 2 pour le détail | **1 clic** (rail Résultats, détail du premier ouvert) ; 2 pour un autre | m-E5, d-E5 |
| T4 Pause / reprise, machine libre ou en pause | 2 / 2 | **1 tap** (« Reprendre » sur la ligne de Portable Aubin) | **1 clic** | m-E1, d-E1 |
| T4 Pause d'une machine occupée | 3 / 3 | **3 taps** (MSI, Mettre en pause, confirmer) | **3 clics** | m-E4, d-E4 |
| T5 Ajouter un ordinateur | 3 + 0 saisie / 3 | **3 taps + 1 défilement** (la ligne est sous l'arbre, y ≈ 1 015 px) : Ajouter un ordinateur, Créer le code, Envoyer au PC ; 0 saisie. Ou loupe : 4 taps sans défilement. Feuille non dessinée | **3 clics + 1 défilement** (ligne à y ≈ 870 px) | m-E1 |
| T6 Approuver une version | 3 / 3 | **3 taps + 1 défilement** depuis la ligne ea67dc90 de l'Accueil (Approuver ea67dc90, confirmer) ; **5 taps** par Plus › Versions du code | **3 clics** (rail Versions du code, Approuver ea67dc90, confirmer), ou ligne ea67dc90 dans la liste de l'Accueil, visible sans défiler | m-E6, d-E6 |

E6 : toutes les pages reléguées sont à 2 taps sur iPhone (Plus › page), les pages d'Atelier comprises (listées en direct dans Plus) ; sur PC à 1 clic dans le rail. Expériences : par le lien de contexte de chaque tâche. Parties et Modèles : filtres de Résultats. Journaux : section « Journal » de chaque tâche et machine, vue globale dans Plus.

## Captures

`shots/m-E1.png` … `m-E7.png` (390 × 844, pleine page, ×2) et `shots/d-E1.png` … `d-E6.png` (1280 × 800, pleine page). En plus, `shots/m-E*-ecran.png` montre ce que l'iPhone affiche sans défiler (barre d'onglets fixe en place) ; dans les captures pleine page, la barre d'onglets est replacée en fin de page pour ne rien recouvrir.
Mesures (`shots/mesures.json`) : `scrollWidth` = 390 sur les 7 écrans iPhone ; aucune cible (lien, bouton, option) sous 44 × 44 px sur iPhone ; aucune erreur de console.

| Écran | iPhone | PC |
|---|---|---|
| E1 ouverture, 2 à traiter | m-E1 | d-E1 (détail ouvert sur Éval it5 carte Monde) |
| E2 échec : cause, relancer, relancer ailleurs | m-E2 (choix « Relancer sur » déplié, état après le 2e tap) | d-E2 |
| E3 suivi de l'entraînement | m-E3 | d-E3 |
| E4 machines : liste + fiche MSI | m-E4 (fiche, confirmation de pause dépliée ; la liste est m-E1) | d-E4 |
| E5 résultats et duel | m-E5 (liste avec verdicts) | d-E5 (liste + duel « Professeur contre aléatoire ») |
| E6 le reste | m-E6 (Plus) | d-E6 (Versions du code, approbation de ea67dc90) |
| E7 tout va bien | m-E7 | |

## Compromis

- **L'Accueil s'allonge avec le parc.** Avec 4 machines, tout tient en 1,4 écran ; avec 12 machines, « Ajouter un ordinateur » et la version à approuver descendent loin (T5 et T6 demandent déjà un défilement sur iPhone). Il faudrait replier les machines sans histoire au-delà d'un seuil.
- **Une tâche sans machine** (en file, ou échouée sur une machine depuis libérée) est rangée sous la file ou sous la machine de la dernière tentative : c'est un choix, pas une vérité. Un échec qui ne dépend pas de la machine est quand même affiché « sous » elle.
- **Pas d'inventaire d'alertes au même endroit.** Avec beaucoup de problèmes dispersés sur beaucoup de machines, on ne les lit pas d'un bloc ; le tri « problèmes d'abord » remonte les machines concernées, mais pas les tâches orphelines.
- **La section Machines disparaît comme onglet** : celui qui cherche « Machines » doit comprendre que c'est l'Accueil.
- **Sur PC, liste et détail défilent séparément** dans la vraie app ; les captures pleine page les montrent déroulées ensemble.
- **Le détail par défaut sur PC** (premier élément à traiter) fait gagner un clic mais change quand la liste change ; il faut garder la sélection de l'utilisateur tant qu'il en a fait une.
- **Confirmations en place** plutôt qu'en feuille : plus de contexte visible, mais elles poussent le contenu vers le bas.
- La courbe est illustrative : seuls 0,59, 0,62, 212 et 300 viennent du jeu de données.

## Écarts par rapport à l'architecture (§3, §4, §9) et au jeu de données

1. **4 onglets au lieu de 5** : Machines fusionnée dans l'Accueil (§4.1). `#tabbar` perd l'entrée Machines, `g m` mène à l'Accueil ; `#/machines` redirige vers l'Accueil (ou la fiche si un identifiant suit).
2. **Version à approuver hors du compteur** : pour respecter « 2 à traiter » de CONTENU.md, ea67dc90 n'est pas comptée dans « À traiter » alors que §3.2 l'y met. Elle est rattachée au parc (section « Code » de l'Accueil). Si elle compte, le verdict devient « 3 à traiter » et T6 se fait sans défilement.
3. **Relancer ailleurs** est un bouton visible du détail, pas une entrée du menu « Autres actions » (§5) ; **Classer** aussi.
4. **Résultats** s'ouvre sur « Tout » au lieu de « Évaluations » (§4.1), pour que l'éval et le duel se lisent sur la même liste.
5. **§9.11** : les états chargement, vide, erreur, hors ligne, lecture seule et données anciennes ne sont pas dessinés ; seuls l'état nominal et « Tout tourne » (E7) le sont.
6. **§9.12** : thème sombre non dessiné (fil de fer gris clair seulement).
7. **§4.3** : les lignes de l'Accueil doivent garder la classe `.pc` pour ne pas casser le test « Accueil `.pc` compté à 1 » (à vérifier : l'Accueil affiche maintenant les 4 machines) ; `tr.rw` disparaît aussi sur PC (liste, pas tableau) : rupture n°5 imposée.
8. **Fiche de version** : date, signature et résultat de l'essai ne figurent pas dans CONTENU.md, donc ne sont pas dessinés ; la machine en essai n'est pas nommée pour la même raison.
9. **Valeurs déduites** (pas écrites telles quelles dans CONTENU.md) : « libre vers 18:47 » pour MSI (fin estimée de sa tâche), « moteur à réparer » pour cloud-ovh-1 (déduit de « les 3 tâches en file demandent le moteur réparé »), « Portable Aubin : sera reprise » si on le choisit pour relancer, « Reporté jusqu'à demain 18:10 » dans E7 (état supposé après « Reporter 24 h » sur PC salon et « Relancer » sur l'éval).
