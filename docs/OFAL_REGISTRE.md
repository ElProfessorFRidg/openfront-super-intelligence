# Registre des hypothèses (OFAL, P0)

Date : 2026-12-03. Format par entrée : **Observation** (avec source), **Explications alternatives**, **Prédictions falsifiables**, **Test**, **Statut**.
Légende : [M] mesuré (fichier cité) ; [F] fait lu (code ou document) ; [H] hypothèse ; [E] estimation. Les chiffres OFAL viennent de `reports/ofal_lite/` (voir `docs/OFAL_LITE.md`).
Statuts possibles : *ouverte* (non testée), *en cours*, *soutenue* (prédiction vérifiée une fois, à répliquer), *réfutée*, *confirmée (définition/code)* (vrai par lecture du code, sans enjeu statistique), *non confirmée* (les données disponibles ne la montrent pas).

---

## R-01 — H-A : sélecteur de politique à basse fréquence (v5 / e08 corrigé)

- **Observation** : sur sel74, l'oracle a posteriori « meilleur des deux par partie » gagnerait 73/108 contre 51 [M, audit §8] ; e08 rejoué sur sa propre apparition avec une autre graine de décodage survit 12/22 [F] `JOURNAL.md:1264`.
- **Alternatives** : (1) la discordance v5/e08 est surtout du bruit de décodage (deux tirages d'e08 seraient aussi discordants) ; (2) complémentarité réelle mais non prévisible depuis l'observation légale au moment de choisir ; (3) complémentarité liée à l'apparition (positions) plutôt qu'au style de jeu.
- **Prédictions** : si (1), D(e08, e08′) ≥ 36 (0,8 × 45) ; si H-A, D(e08, e08′) nettement < 45 ET les options de niveau politique montrent une marge en P3b.
- **Test** : P1-M1 (sham de complémentarité, pré-enregistré dans l'audit), puis P3b ; sélecteur évalué à 324 paires.
- **Statut** : *ouverte*. OFAL n'apporte rien de direct. Note OFAL : la discordance de victoires ne doit pas être comparée à des benchmarks pré-MASKSTOP (R-14).

## R-02 — H-B : préfixe aveugle et absence de budget résiduel → sur-engagement

- **Observation** : réserve moyenne e08 0,49 contre 0,68 pour v5 ; 0,43 contre 0,25 des troupes engagées par attaque contre joueur [F] `JOURNAL.md:1263, 1266`. Le décodage tire la fraction sur les troupes ACTUELLES (`space.py:247-248`), et les sous-ordres 2-3 ne voient pas le premier [F, audit §2].
- **Alternatives** : (1) e08 choisit des fractions plus élevées par ordre unique (pas un effet de cumul) ; (2) e08 attaque plus souvent (252 contre 148) et la réserve baisse par la fréquence, pas par le cumul ; (3) R-08 : max de troupes plus bas faute de villes (la réserve est un ratio, pas une quantité).
- **Prédictions** : si H-B, la somme des fractions par décision (AN + AP + BOAT + DONATE_TROOPS) est plus élevée chez e08 dans les décisions multi-ordres, à fraction par ordre comparable ; si (1), l'écart existe déjà dans les décisions à un seul ordre.
- **Test** : 18 parties Europe 20 avec `--trace-decisions` (≈ 15 min [E]) ; bootstrap par partie. Indice défavorable existant : bras `cap5` = +2 survies venant d'une seule partie [F] `JOURNAL.md:1276`.
- **Statut** : *ouverte*.

## R-03 — H-C : identité de l'attaquant absente de l'observation

- **Observation** : `state2` fournit `from` pour chaque attaque entrante [F] `adapter/state2.mts:27` ; `build_obs` ne le transmet pas [F] `space.py:115`. Cause immédiate des 11 morts d'e08 : attaque d'une nation 2 à 10× plus forte, e08 avait attaqué son futur tueur dans 4 parties [F] `JOURNAL.md:1262`.
- **Alternatives** : (1) l'identité est reconstructible indirectement (voisin frontalier dont les troupes baissent) ; (2) le problème est la réserve (R-02) et non l'identification ; (3) le professeur v5 ne répond pas non plus à l'identité (pas de signal à imiter en BC).
- **Prédictions** : avec un pointeur attaquant→jeton, la contribution des jetons d'attaque au contraste de menace dépasse 0,03 et la survie Europe/NorthAmerica s'améliore contre le témoin d'information à capacité égale.
- **Test** : profil versionné + deux BC (champ ouvert / champ permuté), même collecte P2, 324 paires (audit §8).
- **Statut** : *ouverte*.

## R-04 — Retenue / réserve de troupes (e08 contre v5)

- **Observation** : voir R-02 ; contrefactuels par composante : aucun remplacement isolé (fraction plafonnée, retenue, villes) ne reproduit v5 ; `hold` ne s'applique presque jamais (22 attaques supprimées) [F] `JOURNAL.md:1272-1280`.
- **Alternatives** : (1) H-B ; (2) cause économique en amont (R-05 à R-08) ; (3) instabilité au bruit (id 12 bascule sur une suppression) ; (4) la règle « ne pas attaquer plus fort » ne se déclenche pas parce que la menace vient d'une attaque reçue, pas émise.
- **Prédictions** : si (2), à or égal (même apparition, revenus corrigés : e08 corrigé contre e08 ancien), l'écart de réserve se réduit ; si (1), il persiste.
- **Test** : comparer la réserve moyenne e08 corrigé / e08 ancien / v5 sur les mêmes 108 parties sel74 — **les `fin_trace` ne couvrent que les morts** ; il faut les traces complètes (`--trace-decisions`).
- **Statut** : *ouverte*. Fait [M] (`end` des parties sel74) : morts e08 corrigé 25/108, e08 ancien 63/108, v5 15/108 ; victoires 50, 40, 51. Le correctif de l'apparition s'accompagne de beaucoup moins de morts sur ces mêmes 108 graines (graines de sélection, déjà consommées) ; la réserve n'a pas été remesurée.

## R-05 — Revenus H1 : EMBARGO_ALL_ON parasite à l'apparition

- **Observation** : DIAGNOSTIC_REVENUS §3-4 ; séquence `SPAWN, EMBARGO_ALL_ON, ALLY_EXTEND` dans 18/54 rejeux revenus, 90/90 sondes, 8/16 traces150 [M].
- **Alternatives** : (1) les parasites viennent d'une tête de types entièrement masquée tirée uniformément (MASKSTOP=0, `model.py:157`) ; (2) le réseau a appris à émettre l'embargo (logits) ; (3) l'embargo vient d'ailleurs (en cours de partie).
- **Prédictions** : si (1), avec MASKSTOP=1, 0 extra à l'apparition et chute de « port sans commerce » (E3) ; si (2), l'embargo persiste après MASKSTOP en cours de partie.
- **Test** : scanners A et E sur sel74 avant/après [M] : extras 108/108 → 0/108 ; E3 21/63 → 1/25 séries de mort ; EMBARGO_ALL_ON hors apparition chez e08 corrigé : 2 ordres sur 108 parties (bg74000015, bg74000058).
- **Statut** : *soutenue* (mécanisme (1) cohérent avec toutes les mesures OFAL ; la part exacte du revenu reste celle de DIAGNOSTIC_REVENUS, non remesurée ici).

## R-06 — Revenus H2 : fréquence des paiements et trains (29–34 % non expliqués)

- **Observation** : ports moins améliorés (niveaux 0,89 contre 1,04), 5,4 contre 7,0 navires, usines 0,19 chacune mais 2,0 M contre 3,3 M [F] `DIAGNOSTIC_REVENUS.md:135` ; n = 11.
- **Alternatives** : (1) bruit (n = 11) ; (2) moins d'UPGRADE (v5 1 116, e08 corrigé 220 sur sel74 [M]) ; (3) moins de partenaires (embargos, alliances).
- **Prédictions** : si (2), le revenu commercial par port est corrélé au niveau des ports, à nombre de partenaires égal.
- **Test** : rejeux revenus avec e08 corrigé (MASKSTOP=1) contre v5 ; décomposition par source.
- **Statut** : *ouverte*. Fait OFAL [M] : UPGRADE est émis 5× moins par e08 corrigé que par v5 (220 contre 1 116).

## R-07 — Revenus H3 : embargos provoqués par les attaques d'e08

- **Observation** : ≈ 1 nation sur 54 en embargo contre e08 en moyenne [F] `DIAGNOSTIC_REVENUS.md:136`.
- **Alternatives** : effet réel mais faible ; ou mesure prise sur une fenêtre où e08 attaque peu.
- **Prédictions** : si H3 compte, le nombre de nations en embargo contre l'agent croît avec ses ATTACK_PLAYER acceptées.
- **Test** : corrélation par partie (traces complètes).
- **Statut** : *ouverte, effet faible mesuré*.

## R-08 — Revenus H4 : réserve basse due au manque de villes

- **Observation** : plafond de troupes = 2·(tuiles^0,6·1000 + 50 000) + 250 000 par niveau de ville [F] `engine-lib/src/configuration/Config.ts:344-358` ; e08 construit 9 villes contre 51 (200 premières décisions) [F] `JOURNAL.md:1263` ; l'or manque pour les villes (or médian 52–289 k) [F] `JOURNAL.md:1278`.
- **Alternatives** : la réserve est un ratio troupes/max : moins de villes baisse le max, ce qui tend à AUGMENTER le ratio à troupes égales ; un manque de villes n'explique donc un ratio bas que si les troupes baissent plus vite (attaques).
- **Prédictions** : à nombre de villes égal, l'écart de réserve persiste si la cause est l'engagement (R-02).
- **Test** : stratifier la réserve par nombre de villes dans les traces complètes.
- **Statut** : *ouverte* ; l'argument du ratio (ci-dessus, déduit du code) affaiblit H4 sous sa forme simple.

## R-09 — Prémisse « `dagger_spawn_it1` collecté sous embargo »

- **Observation** : prémisse écrite [F] `JOURNAL.md:1299`, `AUDIT_R&D_STR075_076.md:166, 196, 239` ; elle motive l'exclusion de ces shards du bras principal.
- **Mesure OFAL [M]** (`reports/ofal_lite/shards.json`, colonne 17 de `player_feat` = embargoedByMe) : auto-embargo précoce (moyenne ≥ 0,9 aux décisions 1–10) **0/44 épisodes** ; aucun EMBARGO_ALL_ON exécuté à l'apparition ; 2 en cours de partie (épisode 71200021 étape 892, épisode 71200042 étape 775). Les 19 apparitions jouées par l'élève portent bien 2 ordres parasites chacune (37 violations de masque), mais de séquences variées, pas l'embargo. Par comparaison `dagger_v5_it2` : 1/47 (épisode 61200029, 0,991).
- **Alternatives** : (1) la prémisse généralisait le cas des rejeux revenus (séquence fixe `EMBARGO_ALL_ON`) à la collecte, où la graine de décodage diffère ; (2) la colonne 17 ne serait pas embargoedByMe (contrôle : elle passe à 0,991 dans l'épisode 61200029 qui exécute EMBARGO_ALL_ON à l'apparition, cohérent) ; (3) « sous embargo » visait l'état des autres joueurs envers l'agent (non mesuré ici).
- **Prédictions** : si la prémisse était vraie, une majorité d'épisodes à apparition élève auraient embargoedByMe ≈ 1 dès la décision 1.
- **Test** : fait (ci-dessus).
- **Statut** : *non confirmée par les données*. Les shards it1 restent atteints par des ordres parasites à l'apparition (hors masque) : une exclusion du bras principal reste défendable pour ce motif, pas pour « embargo ».

## R-10 — Apparition dense

- **Observation** : l'apparition aggrave (zones denses : Amérique centrale, Balkans/Ukraine) mais n'est pas la cause principale : v5 sur l'apparition d'e08 survit 10/11 ; e08 sur celle de v5 8/11 [F] `JOURNAL.md:1264`.
- **Alternatives** : (1) densité de voisins → plus d'attaques reçues ; (2) l'apparition dense est corrélée à des positions continentales sans accès maritime (moins de commerce) ; (3) bruit (n = 11).
- **Prédictions** : à politique fixe, la survie baisse avec le nombre de nations à distance d'apparition ≤ r ; l'effet doit apparaître pour v5 aussi.
- **Test** : régression de la survie sur la densité locale à l'apparition, sur parties non utilisées pour la sélection.
- **Statut** : *ouverte*.

## R-11 — Récupération impossible à 1 tuile avec réserve pleine

- **Observation [M]** : E1 (1 tuile, troupes ≥ 90 % du max) chez e08 corrigé bg74000001 (connu : 594 359/602 000), bg74000008 (101 911/102 000, or > 1 M, 3 transports), bg74000015, bg74000058 ; e08 ancien bg74000005 ; **v5 bg74000043** (ratio 1,0 sur 14 décisions) ; rejeux : `rng_e08_17_s2` 65 décisions en E1, composante 11 à k250 : 10 décisions dans toutes les séries.
- **Alternatives** :
  1. **Équilibre normal du moteur** : à 1 tuile, le max vaut ≈ 102 000 + 250 000 par niveau de ville [F] `Config.ts:344-358` et la croissance remplit la réserve dès qu'aucun ordre ne consomme de troupes [F] `Config.ts:385` ; une réserve pleine signifie seulement « aucun ordre efficace », et 102 000 troupes peuvent être trop peu face à des voisins plus forts.
  2. **BOAT masqué par le plafond de transports** : 3 transports actifs = `boatMaxNumber` (bg74000001, bg74000008, bg74000015) [M] → BOAT masqué [F] `space.py:157`.
  3. **ATTACK_PLAYER masqué par les alliances** : seuls les voisins frontaliers non alliés sont légaux (`notal`, `space.py:156`) ; ALLY_REQUEST en boucle chez bg74000001 [M].
  4. **ATTACK_NEUTRAL sans effet** : le masque l'autorise dès 2 000 troupes sans vérifier qu'une terre neutre est adjacente [F] `space.py:155`.
  5. **Lien avec EMBARGO_ALL_ON** : bg74000015 et bg74000058 sont exactement les 2 parties où e08 corrigé émet EMBARGO_ALL_ON [M] ; coïncidence possible (2 cas).
  6. **Dépense ailleurs** : UPGRADE coûteux à 1 tuile (bg74000008 ≈ 498 k ; bg74000058) [M] — l'or est dépensé, mais pas pour survivre.
- **Prédictions** : (1) l'état se reproduit avec n'importe quelle politique, v5 compris (bg74000043 le montre une fois) ; (2) si on retire un transport (retour), BOAT redevient légal et est émis ; (3) le masque ATTACK_PLAYER est vide à 1 tuile dans ces parties ; (4) les ATTACK_NEUTRAL émis à 1 tuile n'ont aucun effet (tuiles constantes).
- **Test** : rejeu fidèle bg74000001 avec traces masques/candidats/transports (STR-074, confié à un autre sous-agent : non refait ici) ; à étendre aux 4 nouveaux cas ; une seule exécution moteur à la fois.
- **Statut** : *ouverte* ; l'alternative (1) est un fait de code qui retire au constat « 1 tuile + 99 % » son caractère paradoxal : l'anomalie à expliquer est l'absence d'ordres efficaces, pas la réserve.

## R-12 — Définition de l'« efficacité » des attaques dans le ledger

- **Observation [M]** : efficaces > acceptées pour ATTACK_* (v5 AP 14 735 contre 4 825, AN 11 528 contre 4 286 ; e08 corrigé AP 14 705 contre 4 668, AN 8 865 contre 2 579) dans 215/216, 213/216, 209/216 couples (partie, type).
- **Alternatives** : (1) défaut de définition : `_effective` teste « tuiles(t+12) > tuiles(t) » sans exiger l'acceptation ni consommer de crédit [F] `action_ledger.py:38-40, 92` ; (2) acceptation sous-estimée (crédit `attack` = hausse du nombre d'attaques sortantes, qui manque les renforts d'une attaque existante).
- **Prédictions** : (1) est vrai par lecture du code ; (2) prédit que des ordres non acceptés suivis d'une hausse des troupes engagées dans une attaque existante existent (à vérifier dans le moteur : une 2e attaque vers la même cible fusionne-t-elle ?).
- **Test** : lecture de `AttackExecution.ts` (fusion d'attaques) et test unitaire du ledger avec fusion.
- **Statut** : *confirmée (définition)* pour (1) ; (2) *ouverte*. Conséquence : les taux « efficaces » d'attaque ne sont pas des mesures par ordre.

## R-13 — OFSI_NAVAL_TRACK ne change pas le jeu en profil v3

- **Observation** : le suivi appelle `boat_track` (lecture, WeakMap, `adapter/views4.mts:141-182`) après `step_state` (`env2.py:138`) ; `naval_log` n'entre pas dans l'observation v3 [F].
- **Alternatives** : un appel de lecture pourrait consommer du RNG ou modifier un cache moteur ; la constante lue à l'import pourrait ne pas être basculée (test vide).
- **Prédictions** : snapshot complet, observation et tick identiques à chaque décision ON/OFF ; un tick injecté est détecté.
- **Test [M]** : `ofsi/rl2/ofal/naval_track_identity.py`, Britannia 20 Medium, 150 décisions : IDENTIQUE, témoin positif OFF/OFF identique, témoin négatif détecté à la décision 30, 3 transports suivis (0 arrivée).
- **Statut** : *soutenue* (1 partie ; branche « arrivée » non couverte). Défaut du script trouvé en route : rejeu arrondi à 1e-9 (corrigé).

## R-14 — Ordres parasites dans tous les benchmarks neuronaux pré-MASKSTOP

- **Observation [M]** : 2 extras à l'apparition dans 26–28/30 parties de chaque benchmark neuronal pré-MASKSTOP (63/66 pour `confirm_bcv5_*`, 18/18 `deaths_bc_v3b`, 2/6 `world*`), jamais 1 ; 3 SPAWN en double dans `dagger_v5_it2`. Les parties propres sont les premières de chaque processus ; sel74 e08 ancien (RNG corrigé) : 108/108, aucune partie propre.
- **Alternatives** : (1) les parties propres viennent du défaut de RNG corrigé depuis (1re partie de chaque worker décodée avec un autre flux [F] `JOURNAL.md:1267`) ; (2) un état de la 1re partie (cache, `_LAND_CACHE`) change le décodage.
- **Prédictions** : (1) prédit 0 partie propre avec `OFSI_RNG_LEGACY` vide (observé : 108/108 sur sel74 e08 ancien) et des parties propres seulement en mode legacy.
- **Test** : vérifier le drapeau RNG des manifestes des benchmarks concernés (lecture seule).
- **Statut** : *soutenue* pour (1) par une observation ; les comparaisons de victoires entre benchmarks pré- et post-MASKSTOP restent invalides (déjà exclu par l'audit §9.3).

## R-15 — CANCEL_BOAT et DELETE_UNIT : 0 acceptation

- **Observation [M]** : e08 corrigé CANCEL_BOAT 3/0, DELETE_UNIT 13/0 ; audit 0/3 chacun (overrides).
- **Alternatives** : CANCEL_BOAT — (1) le critère du ledger (baisse du nombre de transports, `action_ledger.py:75`) ne voit pas la retraite, le transport restant actif pendant le retour [F] `BoatRetreatExecution.ts:21-36` ; (2) mauvais id. DELETE_UNIT — (1) délai `deleteUnitCooldown` 300 ticks non masqué ; (2) unité hors de mon territoire ou sur l'eau (le moteur refuse) [F] `DeleteUnitExecution.ts:30-73` ; (3) le critère (unité disparue) est juste mais l'ordre est refusé.
- **Prédictions** : CANCEL_BOAT (1) : le transport visé passe `isRetreating` puis disparaît plus tard que la fenêtre ; DELETE_UNIT (1) : les ordres refusés tombent dans les 300 ticks d'un ordre précédent ou d'une capture.
- **Test** : scénario Forge court (un transport, une structure) avec lecture de l'état de l'unité après l'ordre ; une seule exécution moteur.
- **Statut** : *ouverte*.
