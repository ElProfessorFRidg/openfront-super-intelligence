# Pré-enregistrement E2 — gestion de la domination du professeur v5 (STR-088 §B) — 2026-12-05, AVANT tout lancement

**Statut : écrit AVANT toute partie E2.** Aucune partie des graines 92 000 001+ n'a été jouée à la rédaction. Les faits qui motivent le plan viennent (i) du code du moteur vendored, (ii) d'un test mécanique déterministe (scénario de test, `reports/e2/mecanique.json`) et (iii) de rejeux **rétrospectifs** instrumentés de parties sel78 déjà consommées (graines 78 M : diagnostic seulement, jamais confirmation). Détails, fichier:ligne et limites : `docs/E2_MOTEUR_ET_INSTRUMENTATION.md`. Plan figé dans `ofsi/rl2/e2_verdict.py` (`PLAN`, empreinte **`PLAN_SHA256 = 52ea9fa7ac262f397c9bc1bf82a7265c15441e617c8b4c858bef779de891ad5d`**, affichée par `python ofsi/rl2/e2_verdict.py --plan`).

## 1. Hypothèse « SAM contre MIRV » : REJETÉE au niveau du mécanisme (pas testée en prospectif comme défense anti-MIRV)

Le moteur rend le SAM quasi inefficace contre un MIRV à l'échelle d'un meneur :
- le porteur MIRV n'est **pas** interceptable ; seules ses ogives le sont (`SAMMissileExecution.ts:62-73`, `SAMLauncherExecution.ts:268-273`) ;
- un MIRV libère jusqu'à **350 ogives** (`MIRVExecution.ts:43-45`), en pratique `min(350, ~tuiles de la cible / 2 000)` selon l'estimation des nations (`NationMIRVBehavior.ts:50-52, 61-109`) ; un SAM tire **un missile par niveau** puis recharge **90 ticks** (`UnitImpl.ts:574-575`, `Config.ts:168-170`) alors que les ogives arrivent en ~15 ticks : **≤ 1 ogive interceptée par niveau de SAM couvrant le point d'impact et par MIRV** ;
- test mécanique déterministe (Iceland, scénario de test, deux exécutions identiques) : cible de 79 229 tuiles, 38–40 ogives : 0 SAM → 0 interceptée, 25 399 tuiles retirées ; 1 SAM niv. 1 → 1 / 24 920 ; 5 SAM niv. 1 → 5 / 21 964 ; 5 SAM niv. 5 → 20 / 13 791 ; 10 SAM niv. 5 groupés → 24 / 10 576 ; 10 SAM niv. 5 répartis → 31 / 6 011 ;
- rejeux sel78 instrumentés (rétrospectifs) : MIRV reçus par v5 de 197 à 350 ogives ; 21 à 51 interceptées (SAM **capturés** par l'agent + SAM des voisins), 108 818 à 215 665 tuiles retirées, troupes −76 à −94 % ;
- dissuasion (règle Medium « fuite ≥ 10 % », `NationMIRVBehavior.ts:35-40, 111-122`) : il faudrait ≥ 0,9 × min(350, T/2 000) niveaux de SAM couvrant ≥ 90 % du territoire, soit ≥ 315 niveaux (≈ 945 M d'or à 3 M par niveau, `EngineConfig.ts:384-388, 449-468`) pour T ≥ 700 000 tuiles ; l'agent v5 meneur a gagné ≈ 22 à 46 M d'or par 1 000 ticks dans les rejeux (événements `echantillon.or_gagne_cumule`) : **inatteignable avant la fin de partie**.

Conséquence : le SAM n'est **pas** pré-enregistré comme défense anti-MIRV. Il reste un **bras secondaire à budget égal** (§3, `sam`) car il intercepte réellement bombes A et H isolées (test : 1 SAM niv. 1 à portée → interceptée ; hors portée → détonée) et dissuade localement les nations Medium (`NationNukeBehavior.ts:1060-1071`, pénalité si un SAM de la cible est à ≤ 50 tuiles du point visé). On ne force jamais de SAM pour augmenter leur fréquence.

## 2. Hypothèse retenue (réponse que le moteur rend réellement efficace)

Dans les **7** MIRV identifiés **par événement** sur v5 (rejeux sel78 bg78000096, bg78000125, bg78000163, rétrospectifs), la règle déclenchée est **toujours « anti-rouleau-compresseur »** (`NationMIRVBehavior.ts:378-405`) : niveaux de villes de l'agent > 10 et ≥ 1,5 × ceux du second (79/51, 129/86, 184/119, 214/114, 239/32, 134/51, 251/162), alors que la part de terre totale de l'agent était de 30,9 % à 63,4 % (< 65 % : la règle « déni de victoire » ne s'appliquait pas). v5 construit des villes sans plafond (`teacher_v2.py:89, 99` : 3 + tuiles/3 500) et améliore ses villes dès 400 k d'or (`teacher_v2.py:102`).

**H_E2 (confirmatoire).** Geler la dépense en villes quand l'agent mène (« hold ») augmente le taux de victoire de v5 sur NorthAmerica et Europe, parce que l'agent cesse d'alimenter la règle anti-rouleau-compresseur des nations. Mécanisme concurrent qui peut l'emporter (et rendre H_E2 fausse) : moins de niveaux de villes = moins de troupes maximales (+250 000 par niveau, `Config.ts:162-164, 345-355`), donc moins de conquête et de défense. Le signe de l'effet net est **inconnu** ; c'est ce que l'expérience mesure.

## 3. Bras (TeacherV5E2, `ofsi/rl2/teacher_e2.py`, testé par `test_teacher_e2.py` 13/13)

Déclencheur commun (observation de l'agent seule) : **je mène** (mes tuiles > celles de chaque joueur listé et > `othersSummary.maxTiles`) **et** ma part de la terre hors retombées ≥ **0,25**. Avant le premier déclenchement, tous les bras sont **identiques à v5** (mêmes actions, même consommation d'aléatoire : `e2_mode="none"` == `TeacherV5` sur 400 états testés).

| bras | chaîne d'agent exacte | sous déclenchement |
|---|---|---|
| `ctrl` (témoin) | `e2:{"e2_mode": "none"}` | rien (v5 exact ; déclenchement « fantôme » seulement journalisé) |
| `hold` (primaire) | `e2:{"e2_mode": "hold", "trig_share": 0.25}` | aucun `BUILD_City`, aucun `UPGRADE` d'une ville ; l'or reste disponible (réserve) ; tout le reste de v5 inchangé |
| `sam` (secondaire, budget égal à `hold`) | `e2:{"e2_mode": "sam", "trig_share": 0.25}` | comme `hold`, **et** l'or ainsi libéré va aux SAM (construction près du barycentre de mes villes à ≥ 30 tuiles des autres SAM, puis amélioration du plus faible), plafond 60 niveaux |
| `cap` (secondaire optionnel, `E2_CAP=1`) | `e2:{"e2_mode": "cap", "trig_share": 0.25, "cap_pct": 63}` | pas d'expansion (ATTACK_NEUTRAL/PLAYER, BOAT) au-delà de 63 % de la terre TOTALE (marge sous le seuil « déni » de 65 %), sauf si je dépasse déjà le seuil de victoire courant |

Budget égal : `ctrl` = investissement en croissance (villes), `hold` = réserve/abstention, `sam` = défense ; même déclencheur, même flux d'or. Le choix 0,25 / 63 vient des rejeux rétrospectifs (exploratoire) et est **figé ici**.

## 4. Jeu d'évaluation, sélection et contrôles

- **Graines : bloc NEUF 92 000 001 – 92 000 360** (`specs` d'eval_big : NorthAmerica puis Europe, × bots 20 puis 100, × 90 parties ; Medium, overtime, horizon 2 500, décodage `hash`, profil v3/fine/share, drapeaux d'intégrité par défaut). **Contrôle négatif Asia : 92 001 001 – 92 001 060** (Asia × 20, 100 × 30), où les victoires surviennent vers le tick 7 000–9 000, avant la maturité de l'économie nucléaire des nations : effet attendu ≈ 0 (descriptif). Interdits : 78 M (diagnostic), 82 M+, 76/77 M, 90 M (H6), 91 M (E1/E3), cartes GiantWorldMap/Australia/MiddleEast.
- **Témoin joué sur toutes les graines.** Les bras ne sont joués que sur (a) les graines où la règle s'est déclenchée dans la partie témoin et (b) les **20 premières graines non déclenchées** (ordre des specs) = **contrôle négatif « sans menace » et de déterminisme** : le bras doit y reproduire le témoin à l'identique (fin, victoire, survie, tick, décisions, `tuiles_hist`, tuiles finales, rang, part). **Imputation pré-enregistrée** : une graine non déclenchée a, par construction, l'issue du témoin (même état, règle non déclenchée, moteur déterministe : rejeux natifs identiques au JSON, `docs/DIAGNOSTIC_NORTHAMERICA.md` §6.1 et §5 ci-dessous). Une seule différence sur les 20 contrôles → **refus** du verdict et obligation de jouer toutes les graines.
- **Contrôle négatif « hors portée »** : test mécanique (SAM à 378 tuiles du point visé : bombe A et H détonées ; à portée : interceptées) ; dans les parties, chaque interception est attribuée au SAM qui tire (événement `mirv_bilan.intercepteurs`).
- **Test mécanique déterministe d'abord** : `ofsi/rl2/e2_mechanics.py` (fait, `reports/e2/mecanique.json`, déterminisme vérifié) ; étape 0 du pipeline : `e2` mode none rejoue bg78000163 (sel78 v5) à l'identique (sinon arrêt) — **déjà vérifié une fois** (9 champs identiques, journal d'événements identique octet pour octet) ; cette validation a révélé un défaut de comptage du déclenchement fantôme en mode none, **corrigé avant ce pré-enregistrement** (`test_teacher_e2.py` 14/14).
- Instrumentation : `adapter/nukeevents.mts` via `daemon_e2.mts` (copie hors de vendor : `perf/e2_overlay.sh`), journal brut par partie conservé (`reports/e2/<bras>.json.events/`).

## 5. Analyse (une seule, plan figé dans `e2_verdict.py`)

- **Primaire** : victoires `hold` vs `ctrl`, 360 paires, **McNemar exact bilatéral, α = 0,05** ; différence appariée avec IC de Newcombe (méthode 10). SUCCÈS = rejet ET `hold` seul > `ctrl` seul ; ÉCHEC (négatif consigné) = rejet dans l'autre sens ; sinon **NON CONFIRMÉ (incertain, pas une égalité)**.
- **Secondaires (famille Holm, α = 0,05)** : survie `hold` vs `ctrl` ; victoires `sam` vs `hold` (effet du SAM à budget égal) ; victoires `cap` vs `ctrl` si joué.
- **Descriptifs (aucun test confirmatoire)** : par cellule carte × bots ; sur les graines déclenchées : MIRV reçus (événements), règle déclenchée, ogives/interceptions, tuiles retirées, part au croisement du seuil, identité du vainqueur, épisodes de leadership (début/fin/cause), or non dépensé, niveaux de villes ; coût d'opportunité (`hold` : troupes max perdues, croissance des décisions 0–200 après déclenchement) ; Asia.
- **Refus (exit 7)** : agent/horizon différent, graine manquante ou en erreur, graine hors plan, contrôle de déterminisme échoué.

## 6. Puissance (calculée AVANT lancement, `ofsi/rl2/power.py`, McNemar exact)

Les paires discordantes ne peuvent venir que des graines déclenchées. Hypothèses de planification (non mesurées) : discordance globale d = 0,2–0,4 (chaos après le déclenchement : quasi-réplications indépendantes dans les parties déclenchées). Puissance exacte du test primaire à **n = 360, α = 0,05 bilatéral** (`power.py --n 360`) :

| d | +8 pts | +10 pts | +12 pts |
|---|---|---|---|
| 0,20 | 0,918 | 0,990 | 1,000 |
| 0,30 | 0,770 | 0,928 | 0,986 |
| 0,40 | 0,644 | 0,838 | 0,946 |

Pour les secondaires (Holm, premier seuil 0,025) à d = 0,30 : +10 pts → 0,881, +8 pts → 0,676 ; `sam` vs `hold` ne porte que sur les graines déclenchées des deux bras (discordance probablement plus forte). **Un effet < 8–10 points ne sera probablement pas détecté** : un « non confirmé » ne prouve pas l'absence d'effet.

## 7. Coût estimé (ESTIMÉ, pas mesuré sur ce bloc)

Rejeux instrumentés v5 NorthAmerica : 340–430 s par partie avec 2 travailleurs pendant que H6 tourne. Parties : témoin 360 + 60 ; `hold` ≈ (part déclenchée × 420) + 40 contrôles ; `sam` idem. Avec une part déclenchée de 50–70 % (inconnue) : ≈ 950–1 150 parties ≈ **90–130 heures CPU** (≈ 25–35 h de mur à 4 travailleurs après H6). `cap` ajouterait ≈ 250–330 parties.

## 8. Interdits et suites

Pas de sélection de paramètres sur ces graines, pas de changement de règle après regard, une seule analyse ; en cas d'échec technique, relance à l'identique (reprise `eval_resume`). Le pipeline `perf/run_pipeline_e2.sh` refuse de démarrer tant que H6 tourne ; il n'est **pas** lancé automatiquement. Extension au professeur puis aux labels de l'élève **seulement après** un SUCCÈS confirmé. Les autres mécaniques (cibles, quantités, timing, naval, diplomatie) restent ouvertes.

## Amendement A1 (2026-12-09, 03:50 UTC — AVANT toute lecture d'une issue du bras `sam`)
**Constat technique.** Au redémarrage du conteneur de 03:48 UTC, la reprise `eval_resume` a isolé **110 parties en erreur sur 206** du bras `sam` (`reports/e2/sam.json.errors.jsonl` ; seules les graines et la trace d'exception ont été lues, aucune issue). Cause unique : `IndexError: index 352 is out of bounds for axis 0 with size 352` dans `TeacherV5E2._sam` (`ofsi/rl2/teacher_e2.py`). La boucle sur les candidats d'amélioration parcourait `range(uo, uo + len(uc))` alors que l'observation n'a que **16** pointeurs `upgrade` (`space.py` : `OFF["upgrade"] = (144, 16)`) ; au-delà de 208 candidats, l'index sortait de la ligne de masque. Le défaut est déterministe : une « relance à l'identique » (§8) reproduirait les mêmes erreurs, d'où cet amendement.
1. **Correctif** : les boucles sont bornées à leur bloc de pointeurs (`min(len(uc), OFF["upgrade"][1])`, et de même pour `tiles_SAM Launcher`). Le masque `UPGRADE` n'est vrai que dans son bloc (`space.ptr`) : sur toute la zone où l'ancien code ne plantait pas, l'ensemble des choix possibles est **identique**. Le comportement du bras n'est donc modifié que là où il plantait.
2. **Preuve** : `test_teacher_e2.py` 17/17 réussis, dont 3 nouveaux tests A1 (masque nul hors du bloc ; choix identiques à l'ancien code pour 20, 60, 150 et 208 candidats ; plus d'erreur à 209 et 300 candidats). Le nouveau test **échoue sur l'ancien code** (vérifié).
3. **Données conservées** : les 96 parties `sam` terminées sans erreur sont gardées, puisque leurs décisions sont identiques sous le correctif (point 1). Les 110 graines en erreur sont rejouées par la reprise `eval_resume`, avec le code corrigé et les mêmes graines. `ctrl`, `ctrl_asia`, `hold` et `hold_asia` ne passent pas par ce code (seul le mode `sam` appelle `_sam` ; `_drop_city_spending` était déjà borné) : ils restent inchangés.
4. **Inchangés** : plan, graines, critères, vérificateur `e2_verdict.py` (empreinte du plan identique) et analyse unique.

## Amendement A2 (2026-12-09, 09:25 UTC — AVANT toute lecture d'une issue des bras `hold` et `sam`)
**Constat.** À la fin du bras `sam` (09:16 UTC), le vérificateur a **refusé** le verdict (code 7) : « contrôle de déterminisme ÉCHOUÉ ou incomplet sur 7 graine(s) non déclenchée(s) ». Diagnostic, limité à la présence des graines, aux NOMS des champs qui diffèrent et aux compteurs de déclenchement :
- les 7 graines en écart sur 20 (bg92000001, 09, 11, 14, 15, 55, 59) sont **exactement** celles où le bras s'est lui-même déclenché (7/20 pour `hold` comme pour `sam`) ; les 13 autres sont identiques au témoin ;
- cause : le témoin a été lancé avec `e2:{"e2_mode": "none"}` **sans** `trig_share`, donc avec le seuil fantôme par défaut de `TeacherV5E2` (**0,40**), alors que le § 3 fixe un déclencheur commun à **0,25**. Une graine « non déclenchée » dans le témoin (seuil 0,40) peut donc se déclencher dans un bras (seuil 0,25). L'hypothèse d'imputation (« non déclenchée ⇒ jouée à l'identique ») est fausse pour ces graines, et le vérificateur l'a correctement détectée.
- Le comportement du témoin n'est **pas** affecté : en mode `none`, le seuil ne sert qu'au comptage fantôme, sans effet sur les actions (`e2_mode="none"` == v5, testé). Seule la **sélection** des graines jouées par les bras est fausse.

**Remède (figé ici, sans aucune issue lue).**
1. **Toutes** les graines du plan sont jouées dans chaque bras : les 87 graines restantes (non déclenchées à 0,40 et hors des 20 de contrôle) sont jouées par `hold` et `sam` (`--select rest`, sorties `hold_rest.json` et `sam_rest.json` ; complément exact vérifié : 273 + 87 = 360, intersection vide). **Aucune imputation** : l'estimand (360 paires, McNemar exact, mêmes critères primaire et secondaires) est inchangé, il est seulement mesuré au lieu d'être imputé.
2. **Contrôle de déterminisme renforcé** (`pair_arm_complet` dans `e2_verdict.py`) : **toutes** les graines non déclenchées **par le bras lui-même** (seuil 0,25) doivent être identiques au témoin sur les 9 champs ; toute graine déclenchée dans le témoin (0,40) doit l'être dans le bras ; graine manquante, hors plan, en double ou en erreur → REFUS. Le descriptif « graines déclenchées » utilise le déclenchement du bras.
3. **Inchangés** : `PLAN` et son empreinte `52ea9fa7…`, graines, agents, horizon, profil, critère primaire, famille Holm, Asia (descriptif ; `hold_asia` a déjà joué ses 60 graines). Le bras `cap` optionnel suit la même règle (`cap_rest`).
4. **Preuves** : `e2_verdict.py --selftest` (nouveaux cas synthétiques A2 : déclenchement tardif légitime accepté ; graine manquante, hors plan, écart de déterminisme et incohérence 0,40/0,25 refusés) ; tests 33/33 et 17/17.
5. **Écarts de procédure déclarés** : (a) en lisant la fin de `/tmp/e2_pipeline.log` pour la cause de l'arrêt, j'ai vu l'issue des 4 dernières parties `sam` (Europe, 100 bots) ; (b) le diagnostic a affiché les noms des champs qui diffèrent sur les 7 graines de contrôle, dont `win` pour 1 graine `hold` et 1 graine `sam` (sans le sens de l'écart). Aucune décision de cet amendement n'en dépend : le remède (« tout jouer ») était le seul compatible avec le § 4 (« obligation de jouer toutes les graines ») et ne choisit aucune graine selon une issue.
