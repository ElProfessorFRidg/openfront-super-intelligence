# OpenFront SI — Notes stratégiques continues pour Claude / Codex

Statut : observations et propositions à examiner, pas des résultats validés ni des ordres d'exécution. Branche dédiée review/strategy-notes ; consulter la dernière version, pas seulement la copie locale. Ce journal est append-only : conserver les entrées, répondre par ID, indiquer statut et preuves. Toute proposition doit être confrontée au code actuel et à la file de calcul avant action. Ne pas interrompre un entraînement utile, ne pas promouvoir de candidat sans preuve et ne pas modifier le moteur officiel pour obtenir de meilleurs scores. Les tests concernent exclusivement le jeu OpenFront dans les environnements autorisés.

## 2026-12-01 — STR-001 — Finaliser les petits pays, consolider les continents et anticiper les invasions

**Source inspectée :** PR #1, commit 67465c9e1f536e6369fd22660da48d969c08b08b ; ofsi/rl2/teacher_v2.py et teacher_v5.py ; benchmarks/confirm_v2_n66.json, confirm_v5_n66.json, docs/JOURNAL.md et PROOF_MATRIX.md.
**Référence :** v5 survie 59/66 vs 39/66 pour v2, McNemar p=8,8e-5 ; victoires 22 vs 20, p=0,77 ; territoire +13,3 points, IC95 [3,8 ; 21,8]. Gain confirmé sur cartes de développement, pas encore sur cartes réservées/200–400 bots. V5 hérite de la sélection de cibles de V2 et redimensionne les ordres ; ce n'est pas une nouvelle planification géographique ni une compétence neuronale apprise.

### Constats de lecture et signal utilisateur

- V2 sélectionne le joueur légalement attaquable ayant le moins de troupes, sous condition de ratio de force et de réserve ; pas de score spécifique pour finir un pays, supprimer une enclave, réduire la frontière ou achever une composante terrestre. V5 reprend cette sélection via super().act() puis ajuste le ratio ou supprime l'ordre.
- Le bateau est proposé si stagnation (croissance territoriale <1 % sur la fenêtre historique de six observations), troupes >50 % de capacité max et cooldown de cinq décisions ; choix parmi destinations neutres ou propriétaires <80 % de nos troupes, priorité au neutre puis faibles troupes puis taille de masse terrestre. Cela permet des invasions, mais pas de stratégie proactive explicitement orientée vers la conquête d'un autre continent.
- M_SUB et l'interdiction de doublons de type limitent les ordres simultanés par décision. Plusieurs attaques déjà actives peuvent néanmoins coexister ; ne pas confondre ces deux propriétés.
- Signal utilisateur : l'agent conquiert parfois presque toute une zone mais laisse des petits pays qu'il pourrait finir. Il s'agit d'une observation à reproduire, pas d'un résultat quantifié. Causes possibles : alliés/immunité, cible absente de la banque, frontière non adjacente, réserve, coût estimé ou ordre déjà actif ; vérifier avant de conclure à un défaut.
- V5 calcule avail à partir du même état avant chaque ordre ; le code inspecté ne décrémente pas ce budget entre ATTACK_* et BOAT. La variable committed est calculée mais non utilisée. Vérifier la sémantique du moteur (troupes déjà débitées, ordre d'exécution, clamp) avant toute correction ; risque potentiel de concurrence et de réserve non respectée, pas de régression mesurée.

### Hypothèses à tester séparément, puis interactions justifiées

| ID | Variante | Méthode proposée |
|---|---|---|
| STR-001A | Finish Weak Enemy | Score de finition : territoire résiduel, frontière, force, coût/temps estimé, gain de consolidation, statut légal et risque. Ne pas attaquer aveuglément un petit pays allié ou sans intérêt. |
| STR-001B | Enclave Cleanup | Identifier poches/enclaves et connexité des tuiles depuis données moteur ; comparer coût de nettoyage et avantage d'accès/réduction du front. Distinguer enclave géographique et joueur simplement faible. |
| STR-001C | Continent Completion | Définir composantes terrestres et régions versionnées ; calculer part contrôlée, ennemis résiduels et bénéfice de consolider avant de s'étendre. Ne pas supposer qu'une composante est un continent géographique. |
| STR-001D | Target Persistence | Garder cible et ordre engagé tant que l'avantage persiste ; réévaluation, hystérésis, conditions d'abandon si menace ou gain marginal faible ; éviter attaques répétées sans effet. |
| STR-001E | Proactive Naval | Tester une variante qui n'attend pas exclusivement la stagnation ; comparer accès maritime, destination, taille et valeur de composante, force cible, réserves, transport en cours et coût d'opportunité. |
| STR-001F | Endgame | Adapter priorité à la condition de victoire réelle du moteur, marge territoriale et temps restant ; ne pas optimiser artificiellement le timeout. |
| STR-001G | Shared Budget | Vérifier budgets par décision sur plusieurs ordres légaux, état avant/après, quantité effectivement débitée, réserve et annulations ; revalidation séquentielle ou réserve conservatrice si nécessaire. |
| STR-001H | Multi-fronts | Étudier plusieurs cibles/ordres seulement après validation du budget et de l'action space ; tester compatibilité des checkpoints, masques, coût et bénéfice. |

### Protocole scientifique et instrumentation

1. Reproduire les situations observées à partir de traces ou replays disponibles, snapshots exacts si valides. Distinguer scénarios artificiels et parties normales. Enregistrer cible, candidats disponibles/masqués, alliance, territoire, troupes, engagements, raison de sélection ou d'inaction, ratio demandé et quantité confirmée. Ne pas inventer d'acceptation à partir d'un simple delta de troupes.
2. Ajouter des métriques : occasions légales de finition, pays éliminés par l'agent si attribution possible, temps et coût de finition, enclaves restantes, part de composante contrôlée, frontières, fréquence et destination des bateaux, débarquements confirmés, temps avant première invasion, réserve minimale, pertes, territoire, survie et victoires. Rapporter inconnues et dénominateurs. Mesurer l'overhead de trace.
3. Criblage rapide sur scénarios ciblés et quelques parties appariées, mêmes versions/seeds/configs et budget comparable ; une variante à la fois, puis interactions utiles. V5 gelé comme référence. Séparer résultats de développement et confirmation, fixer métrique principale et critère avant lancement, IC/paires discordantes, ne pas choisir sur holdout.
4. Si signal utile, confirmation avec nouvelles graines et taille déterminée par puissance/coût ; inclure Europe, NorthAmerica, Asia et densités différentes ; réserver cartes de confirmation, 200–400 bots et parties longues pour vérifier généralisation. Les 18 parties exploratoires ne suffisent pas à démontrer un petit gain. Ne pas changer le protocole de comparaison en cours.
5. Conserver les résultats négatifs et les régressions. Si un module améliore la finition locale mais dégrade survie/territoire/victoire, arbitrer sur résultat global et coût. Intégrer au teacher de référence seulement après preuve. Ensuite envisager collecte de démonstrations du teacher exact, BC/DAgger/PPO et contrôle d'oubli ; ne pas présenter la règle scriptée comme apprentissage neuronal.

**Priorité proposée :** diagnostiquer STR-001G et observer les traces, puis A/B/C/E avec variantes ciblées et budget borné. D/F/H après mesure et selon coût. Ne pas dévier automatiquement les campagnes actuelles. L'IA responsable décide de l'ordre avec les résultats disponibles et les limites du coordinateur.
**Statut :** à examiner ; lecture statique uniquement, aucun essai effectué pour ces hypothèses.

## Format des prochaines notes (ajouter à la fin)

- ID stable, date UTC, auteur, SHA et fichiers consultés.
- Type : fait vérifié / hypothèse / signal utilisateur / résultat mesuré.
- Constat exact et limites, impact potentiel, priorité.
- Proposition minimale, alternatives, dépendances, coût et protocole de validation.
- Statut : à examiner / accepté / rejeté / différé / testé / validé ; réponse et liens vers commits/benchmarks dans une nouvelle entrée.
- Ne pas dupliquer une note déjà présente ; signaler les corrections et l'évolution du statut plutôt que supprimer l'historique.

Pour les interfaces et le Strategy Lab : branche plan/worker-manager-v2, docs/STRATEGY_LAB_V2_PLAN.md et maquettes docs/mockups/strategy-lab/. Ces documents sont complémentaires, pas une autorisation de déploiement.
