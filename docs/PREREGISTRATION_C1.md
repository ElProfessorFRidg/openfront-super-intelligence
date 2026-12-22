# Pré-enregistrement C1 — confirmation de l'hybride OPEN contre v5

Statut : **gelé le 2026-12-22, par le commit qui ajoute ce fichier, avant toute partie du bloc 86 M.** Toute modification ultérieure sera un amendement daté.

Empreinte du `PLAN` (`ofsi/rl2/c1_verdict.py`) : **32924d62426966411f8ac3eee03594517429505c63d5307204245109f4ab136b**. Choix de l'expérience délégué par Aubin.

## 1. Pourquoi, et ce que ce n'est pas
- S1 a classé OPEN **AMBIGU** : sa règle ne prévoyait **pas** de confirmation. C1 est donc une **décision nouvelle**, prise après lecture de S1, et testée sur des graines jamais jouées. Les 270 parties de S1 ne sont pas réutilisées.
- Signal de S1 : victoires +9,26 pts et survie −7,78 pts contre v5. Un signal choisi après coup est souvent surestimé.
- **Attendu, écrit à l'avance :** si la survie de S1 se répète, le résultat sera « plus de victoires mais survie pire », donc v5 **non battu** selon la règle du projet. C1 vaut quand même le calcul : il dira si le gain de victoires est réel, ce qui n'a jamais été montré solidement.

## 2. Bras et exécution
- **A = OPEN** `open5:300:runs/_snap/spawn_it5_last.pt` (SHA-256 d0533cf1…) : v5 joue les 300 premières décisions, puis it5. **B** = `teacher5`. Configurations identiques à S1, aucun réglage.
- Bloc neuf **bg86000001–1080** (réservé `c1_open_vs_v5`), NorthAmerica Medium, 540 × 20 bots puis 540 × 100 bots, horizon 2500, CPU.
- 72 paquets de 15 graines × 2 bras = 144 tâches sur le MSI, version signée dee251fbeed4 (identité technique déjà vérifiée, S1 §3), 4 emplacements. Machine perdue : les deux bras du paquet sont rejoués ensemble ailleurs, choix sur statuts seulement.
- Après un plantage, `eval_resume` garde les parties déjà finies et joue seulement les manquantes. Les tentatives multiples seront comptées.
- Aucune issue lue avant que les 2 160 parties soient complètes. Une seule analyse, aucune extension de graines.

## 3. Décision
- **Primaire :** victoires, McNemar exact bilatéral, α = 0,05. **Secondaire :** survie, même test, α = 0,05.
- **OPEN_BAT_V5** : plus de victoires (p < 0,05) **et** survie non significativement pire. **VICTOIRES_MAIS_SURVIE_PIRE** : plus de victoires mais survie significativement pire ; v5 n'est pas battu. **OPEN_PIRE** : moins de victoires (p < 0,05). Sinon **NON_CONCLUANT**.
- Une survie « non significativement pire » n'est pas une survie équivalente : l'intervalle sera publié.
- Refus du script si la version, le checkpoint d'une tâche, l'adaptateur ou une graine sort du plan.

## 4. Puissance (test exact, discordances de S1 : 37 % victoires, 21 % survie)
Victoires, 1 080 paires : 56 % pour un gain de 4 pts, 75 % pour 5 pts, 96 % pour 7 pts. Survie : 55 % pour −3 pts, > 99 % pour −7,8 pts.

## 5. Limites connues d'avance
- La graine de v5 est `_id`, de 1 à 15, répétée à chaque paquet. Un intervalle bootstrap par grappes de `_id` est publié en sensibilité ; il ne décide de rien.
- Résultats à 20 et 100 bots : descriptifs seulement.
- OPEN est un hybride (31 % des décisions venaient de v5 dans S1) : même un succès ne serait **pas** un progrès neuronal pur. Rien hors NorthAmerica Medium, ni contre des humains ou des modèles publics.
