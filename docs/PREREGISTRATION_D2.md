# Pré-enregistrement D2 — l'élève it4 contre la référence v5 (GELÉ le 18/12)

Statut : **gelé le 2026-12-18, avant toute partie du bloc 83 M.** L'empreinte du `PLAN` de `ofsi/rl2/d2_verdict.py` (de3a6c3e…) et le SHA-256 de ce document sont publiés dans le journal. Toute modification ultérieure sera un amendement daté.

## 1. Contexte
- D1 (bloc 99 M, verdict du 17/12) : it4 (distillé de `sam_pression`) > it3, avec +10,09 pts de victoires, p = 4,6e-9, NorthAmerica Medium 20 et 100 bots. Cela ne dit rien contre les références (proposition 1 de `docs/CHALLENGES.md` du 17/12).
- Niveaux connus, **différents protocoles, ordre de grandeur seulement** :
  - it4 : 24,4 % de victoires (D1, NorthAmerica) ;
  - v5 : environ 32 % (E4, témoin, NorthAmerica et Europe) ;
  - `sam_pression` : environ 37 % (E5, NorthAmerica).
- D2 compare it4 à **v5** seulement. La comparaison à `sam_pression` passe par `e2_eval` et la surcouche du moteur, que le coordinateur ne sait pas encore exécuter : ce sera D3, une fois l'outillage prêt.

## 2. Hypothèse et bras
- **Primaire (bilatéral)** : la proportion de victoires d'it4 diffère de celle de v5.
- **Bras A** : `spawngreedy:runs/_snap/spawn_it4_last.pt`. SHA-256 du checkpoint : `reports/d1/checkpoints_sha256.txt`.
- **Bras B** : `teacher5` (`TeacherV5`, réglages par défaut, via `eval_big`).
- Les deux bras jouent **les mêmes 1 080 graines**.

## 3. Graines, carte, effectif
- **Bloc NEUF 83 000 001 – 83 001 080**, jamais joué. Il est ajouté à `PREREG_SEED_BLOCKS` sous le nom `d2_it4_vs_v5` (83 000 001 – 83 999 999).
- NorthAmerica, Medium, 540 parties à 20 bots puis 540 parties à 100 bots (ordre d'`eval_big.specs`) : **1 080 paires**.
- **Taille** : calcul sans gain d'appariement, puisque STR-118 mesure un phi des victoires d'environ −0,01 entre bras. Pour α = 0,05 bilatéral et une puissance de 0,80 : environ 856 paires pour 24 % contre 30 %, environ 491 pour 24 % contre 32 %. 1 080 paires couvrent un écart de 6 pts ; un écart plus petit n'est pas exclu par un « non confirmé ».

## 4. Exécution
- Coordinateur, version de code approuvée à la date du gel, avec l'empreinte notée au gel. `eval_big --horizon 2500` **explicite**, aucune partie ne doit être coupée (STR-119/120 ; D1 n'avait aucune fin `horizon`).
- `device_mode=cpu` **au niveau de la tâche** pour toutes les tâches. Chaque partie enregistre `calcul` (device, dtype, générateur). Une partie avec un `calcul` autre que cpu/fp32 est relancée (règle d'exécution ; ce n'est pas une exclusion).
- **Les deux bras d'une même graine sont joués sur la même machine** : paquets appariés, même placement d'une seule machine pour A et B. Le worker trace l'agent, la session et le calcul de chaque tâche (agent 3.4).
- **Paquets** (`ops/d2/d2coord.py`) : 54 paquets de 20 graines contiguës, sans chevaucher les cellules. Chaque paquet donne 2 tâches, A et B, imposées à la **même** machine.
  - La machine est fixée d'avance par l'indice du paquet : p % 3 == 2 → cloud-principal, sinon MSI. Soit 18 paquets sur le cloud et 36 sur MSI.
  - Priorité 60, au-dessus de la collecte DAgger (30).
  - Avant soumission, chaque tâche passe `_safe`, puis les contrôles de version, profil, `device_mode`, graines et machine.
- **Relances** :
  - les reprises automatiques du coordinateur (3 au plus) restent sur la machine imposée ;
  - si une machine est perdue, ou si un paquet échoue définitivement, le paquet **entier** (A et B) est resoumis sur l'autre machine (suffixe `_rN`, 3 au plus) ;
  - la fusion prend, pour chaque paquet, la tentative la plus récente où les deux bras ont réussi sur la même machine. Ce choix ne dépend que des statuts, jamais des issues ;
  - au-delà, REFUS.
- Copie canonique, doublons, `_dup` : règles des amendements 4 bis et 4 ter de D1, reprises à l'identique.
- **Aveugle** : rien n'est lu des issues avant le verdict (statuts et durées seulement).
- **Copie canonique et identité du code** (constat du test d'identité du 18/12) :
  - Les sorties des workers ne portent ni le commit du moteur, ni (sous Windows) l'état git, ni la machine.
  - Un script de fusion `d2merge` télécharge les sorties et vérifie leur SHA-256. Il note la machine de chaque graine d'après le dossier de la tâche, puis écrit les deux JSON finaux.
  - Le bloc `code` de ces JSON est l'identité du dépôt local propre au gel : moteur db8bf7c4, adaptateur 17bafa65…
  - Cette attribution repose sur le test d'équivalence ci-dessous. Chaque partie doit porter `integrite.code.adapter_sha256` égal à celui du fichier final, sinon REFUS.
- **Test d'identité (fait le 18/12, graines techniques bg99990001-02, horizon 2500, cpu)** :
  - it4 et teacher5 ont été joués sur cloud-principal et sur MSI (version 0fabd38ff740), puis par le pipeline local (moteur db8bf7c4).
  - Les issues `end, win, survit, steps, tick, tuiles_finales, vivants_fin` sont **identiques** sur les 3 plateformes, pour les 2 bras.

## 5. Analyse (une seule, à 1 080 paires)
- **Primaire** : victoires, McNemar exact bilatéral, α = 0,05.
  - **A_MEILLEUR** si p ≤ 0,05 et « A seul » > « B seul » ;
  - **A_PIRE** si p ≤ 0,05 dans l'autre sens ;
  - sinon **NON CONFIRMÉ**, ce qui n'est pas une égalité.
  - On rapporte la différence en points et l'IC 95 % de Newcombe.
- **Secondaire** (Holm, α = 0,05) : survie.
- **Descriptif**, sans test :
  - `end` en 4 modalités par bras (win / loss_winner_other / dead / horizon) et tableau apparié 3 × 3 ou 4 × 4 (STR-117) ;
  - découpage même case d'apparition / case différente (STR-117) ;
  - phi des victoires entre bras (STR-118) ;
  - cellules 20 et 100 bots ;
  - machine réelle par graine.
- **Règle de décision, fixée d'avance** :
  - **A_MEILLEUR** : la matrice de preuves note « it4 > v5 en NorthAmerica » (critère « battre les références » : partiel, contre v5 seulement, une carte).
  - **A_PIRE** : it4 reste sous v5, la distillation continue (DAgger it5, en cours), et D2 sera rejoué sur un bloc neuf avec l'élève suivant.
  - **NON CONFIRMÉ** : rien n'est établi dans un sens ni dans l'autre.
- **REFUS** : agent, horizon, profil ou drapeaux différents du plan ; identité moteur ou adaptateur différente entre les bras ; graine hors plan, en double, manquante ou en erreur ; `calcul` non cpu/fp32 laissé dans les bruts ; n ≠ 1 080.

## 6. À faire avant le gel
1. ~~Script `ofsi/rl2/d2_verdict.py`, adapté de `d1_verdict.py`, avec selftest.~~ Fait : selftest 23/23.
2. ~~Test d'identité technique.~~ Fait le 18/12 : identique sur les 3 plateformes.
3. ~~Générateur de paquets appariés.~~ Fait : `ops/d2/d2coord.py`, selftest 14/14 (génération, contrôles, choix des tentatives, fusion puis verdict).
4. Gel : empreinte SHA-256 du plan dans le journal, puis soumission. Les tâches D2 passent en priorité devant la collecte DAgger (boucle `keepbusy`).
