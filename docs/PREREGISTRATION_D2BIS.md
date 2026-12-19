# Pré-enregistrement D2bis — l'élève it5 contre la référence v5 (BROUILLON, non gelé)

Statut : **brouillon du 19/12, écrit pendant l'entraînement d'it5, avant toute partie du bloc 84 M.** Le plan sera gelé (empreinte du `PLAN` de `ofsi/rl2/d2bis_verdict.py` et SHA-256 de ce document au journal) **dès que `runs/_snap/spawn_it5_last.pt` existe et avant toute évaluation**. Le SHA-256 du checkpoint sera alors écrit dans le `PLAN`.

## 1. Contexte
- D2 (bloc 83 M, verdict du 19/12) : it4 ne bat pas v5. Victoires −3,80 pts, IC95 [−7,49 ; −0,09], p = 0,0500 (NON_CONCLUANT) ; **survie −23,15 pts, p_holm = 1,4e-33** (`reports/d2/verdict.json`, `docs/CHALLENGES.md` 19/12).
- Diagnostic descriptif (`reports/d2/diagnostic_survie.md`) : it4 meurt petit, sous attaque, avec de l'or non dépensé ; 68 villes par partie contre 184 pour v5.
- it5 = recette d'it4 inchangée (BC 12 époques, loser-weight 1,0, EMA 0,999, patience 4, profil v3/fine/share, dernière époque retenue) sur l'agrégat d'it4 **plus** 81 633 décisions DAgger (élève it4, β = 0,5, étiquettes `sam_pression` complet, NorthAmerica 20/100 bots, graines de collecte 716–723). Script : `perf/run_bc_it5.sh`.
- Limite connue avant le test : la collecte complète (312 k décisions) ne tient pas en mémoire ici ; it5 n'en utilise que 26 % (8 graines sur 30, choix par numéro de graine ; 12 graines ont dépassé la mémoire en cours d'époque).

## 2. Hypothèse et bras
- **Primaire (bilatéral)** : la proportion de victoires d'it5 diffère de celle de v5.
- **Bras A** : `spawngreedy:runs/_snap/spawn_it5_last.pt` (SHA-256 écrit au gel).
- **Bras B** : `teacher5` (`TeacherV5`, réglages par défaut, via `eval_big`).
- Les deux bras jouent **les mêmes 1 080 graines**.

## 3. Graines, carte, effectif
- **Bloc NEUF 84 000 001 – 84 001 080**, jamais joué, réservé dans `PREREG_SEED_BLOCKS` sous le nom `d2bis_it5_vs_v5` (84 000 001 – 84 999 999).
- NorthAmerica, Medium, 540 parties à 20 bots puis 540 à 100 bots : **1 080 paires** (même effectif que D2 ; écart détectable ≈ 6 pts à puissance 0,80).

## 4. Exécution
- Identique à D2 (`docs/PREREGISTRATION_D2.md` §4) : coordinateur, `eval_big --horizon 2500` explicite, `device_mode=cpu`, paquets de 20 graines, **A et B d'un paquet sur la même machine**, priorité 60, contrôles `_safe`/version/profil avant soumission, aveugle strict (statuts et durées seulement), fusion par `ops/d2/d2coord.py` (outillage D2 paramétré pour le bloc 84 M).
- **Placement** (changé par rapport à D2, avant toute partie) : la machine de chaque paquet est fixée à la soumission et écrite dans la spec ; par défaut cloud-principal (le MSI est hors ligne depuis le 18/12). Si le MSI est en ligne au gel, alternance p % 3 == 2 → cloud, sinon MSI, comme D2.
- **Relances** : règle de D2 (« machine perdue » → paquet ENTIER resoumis sur l'autre machine, suffixe `_rN`, 3 au plus ; la fusion prend la tentative la plus récente avec les deux bras réussis sur la même machine ; choix sur statuts seulement). Une erreur réseau persistante interrompt la fusion, jamais « tâche absente ».
- **Identité technique** : graines `bg99990001-04` (20 et 100 bots), it5 et teacher5, sur chaque machine utilisée, avant le bloc 84 M.

## 5. Analyse (une seule, à 1 080 paires)
- **Primaire** : victoires, McNemar exact bilatéral, α = 0,05 ; IC 95 % de Newcombe en points.
- **Équivalence** (si le primaire n'est pas significatif) : marge ±5 pts, IC 90 % de Newcombe apparié (TOST).
- **Secondaire** (Holm, α = 0,05) : survie. **Survie A_PIRE (Holm) ⇒ it5 ne bat pas v5**, quel que soit le résultat des victoires (règle de l'amendement 1 de D2, intégrée d'emblée).
- **`spawn_failed`** (objection du contradicteur de D2) : compté défaite et mort comme dans D2 ; nombre publié par bras, et sensibilité du primaire sans ces paires publiée à côté (descriptif, ne change pas la décision).
- **Descriptif**, sans test : `end` par bras et tableau apparié ; cellules 20/100 bots ; machine par graine ; villes, améliorations et or non dépensé par partie (suivi du diagnostic D2).

## 6. Décision
- **A_MEILLEUR** (victoires p ≤ 0,05 en faveur d'it5 et survie non pire) : la matrice de preuves note « it5 > v5 en NorthAmerica Medium » (critère « battre les références » : partiel, contre v5 seulement, une carte).
- **A_MEILLEUR_VICTOIRES_MAIS_SURVIE_PIRE**, **EQUIVALENT_5PTS**, **NON_CONCLUANT**, **A_PIRE** : v5 non battu ; résultat inscrit au registre des résultats négatifs, la distillation continue (graines 724–745 restantes, garde-fou de survie).
