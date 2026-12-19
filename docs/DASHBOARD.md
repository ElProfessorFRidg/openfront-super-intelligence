# Tableau de bord des résultats (lecture seule)

`ofsi/results_board.py` : page locale qui **lit** les résultats déjà produits et les présente sans rien calculer d'inventé.
Ce n'est qu'une brique de l'UX demandée par MISSION.txt §37–39 : il ne lance, n'arrête et ne valide rien.

## Lancement en un clic

| Système | Commande | Remarque |
|---|---|---|
| Linux/macOS | `./ofsi_dashboard.sh` (ou `./ofsi.sh results`) | ouvre `http://127.0.0.1:8766/` ; `--port N`, `--root CHEMIN`, `--foreground`, `--no-browser`, `--stop` |
| Windows | `.\ofsi_dashboard.ps1` | **non testé sous Windows** ; `-Port N`, `-Root CHEMIN`, `-NoBrowser`, `-Stop` |

Processus à priorité minimale (`nice -n 19` / `Idle`), un seul processus, bibliothèque standard Python uniquement.
Les autres interfaces restent séparées : `ofsi/dashboard.py` (8765, suivi/contrôle d'un entraînement), `ofsi/viewer` (8780, partie en direct sur le vrai moteur).

## Ce qui est lu (liste blanche, rien d'autre n'est servi)

`benchmarks/*.json`, `benchmarks/*.json.partial.jsonl` (+ `.partial.meta.json`), `runs/*/metrics.jsonl`, `runs/*/pretrain_report.json`,
`docs/strategy_notes_state.json`, `docs/PROOF_MATRIX.md`. Chaque bloc affiche son fichier source (lien `/api/source?f=…`).

## Ce qui est affiché

* **Évaluations** (fichiers avec `parties`) : par carte / nombre de bots / difficulté : issues `win`, `loss_winner_other`, `dead`,
  `horizon` et `timeout` (**censurés**), parties en erreur (exclues des taux), victoires et survie avec IC95 de Wilson, rang médian.
  La survie n'est affichée que si le champ `survit` existe (jamais déduite) ; elle inclut les parties censurées.
* **Comparaisons appariées** : uniquement entre fichiers du **même protocole** (même horizon ET même ensemble de parties
  carte/bots/difficulté/graine), candidat (checkpoint `.pt`) contre référence scriptée (l'agent aléatoire n'est pas une référence),
  McNemar exact sur victoire et survie, verdict `NEGATIF significatif` / `gain significatif (à confirmer)` / `non significatif`.
  Avertissement si `obs_profile`/`spawnfeat` diffèrent ou ne sont pas enregistrés. p non corrigé pour comparaisons multiples.
* **Résultats négatifs** en tête : comparaisons significativement défavorables, lignes NON/NON ATTEINT de la matrice de preuves, bannières, évaluations à 0 victoire, fichiers avec parties en erreur.
* **Niveau de preuve** de chaque fichier : couverture technique / usage-tactique (proxys) / parties complètes (gain stratégique seulement via comparaison appariée confirmée) / performance.
* Courbes d'entraînement (PPO : taux de victoire **d'entraînement**, entropie, débit… ; préentraînement : pertes par époque), statuts des notes de stratégie, résumé de `PROOF_MATRIX.md`.

## Sécurité

Écoute `127.0.0.1` uniquement ; en-tête `Host` non local refusé (403) ; GET seulement (autres méthodes : 405) ; aucune écriture,
aucune commande, aucun accès réseau sortant ; aucune variable d'environnement lue (donc aucun secret, p. ex. `OPEN_SI_ADMIN_TOKEN`) ;
les clés JSON ressemblant à un secret (`token`, `secret`, `password`, `api_key`, `credential`) sont masquées ; liens symboliques ignorés.

## Tests

`python ofsi/test_results_board.py` (sans pytest, dossier temporaire, aucun fichier du dépôt lu ni écrit).
