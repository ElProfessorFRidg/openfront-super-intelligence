# Compatibilité PR #1 ↔ coordinateur distribué (PR #2) — état au 2026-11-30
Lu : `distributed/README.md`, `examples/{ppo_after_model_b,collect_data}.json`, `allowed_scripts.json` de la branche `claude/keen-euler-5j6ch0` (commit 61c6fdd). **Rien n'a été exécuté contre le coordinateur** ; ce document liste ce qu'il faudra ajouter/valider.

| Besoin du projet (PR #1) | Ce que la PR #2 autorise (lu) | Écart / action |
|---|---|---|
| Évaluation sur vraies cartes (`ofsi/rl2/eval_big.py`, agents `teacher`, `greedy:<ckpt>`, `<ckpt>`) | `kind: eval` (= `eval2.py`, paramètres agent/maps/per/difficulties/seed0/envs/sample) ; `script` limité à une liste blanche **sans** `eval_big.py` | ajouter `ofsi/rl2/eval_big.py` à `allowed_scripts.json` (signé avec le bundle) |
| Profil d'observation v3 (`OFSI_OBS=v3`, `OFSI_REWARD=log`) | variables d'environnement par tâche : **non vu** | à ajouter (liste blanche de variables) ou déduire de l'architecture du checkpoint (déjà possible pour `arch`) ; sinon les tâches v3 échouent ou, pire, mélangent les profils |
| PPO sur curriculum réaliste (`ppo2.py --real --proc-env --bc-data ...`) | `kind: ppo_train` avec paramètres vus : envs, T, max_decisions, seed, ckpt_every, lr, ent, value_warmup, kl_ref, bc_coef | ajouter `real`, `proc_env`, `bc_data` (dataset en entrée), `max_steps`, `stage0` à la liste blanche |
| Jeux de données (`data/demos_real_*`) | artefacts `dataset` adressés par contenu, entrées `inputs` | envoyer les shards `.npz` (≈ 1 Go pour 208 k décisions : dépasse le quota par défaut de 5 Go si répété ; à discuter) |
| Métrique commune `val_common.py`, `coverage.py`, `pretrain.py --patience` | `pretrain.py` autorisé (script) ; les deux autres non | ajouter les scripts à la liste blanche |
| Compatibilité : `obs` (v2/v3), `model` (arch avec n_players/agg), `reward` (linear/log) | cœurs d'empreinte `obs`, `model`, `reward` calculés depuis le contenu des fichiers | vérifier que `space.py` (profil lu depuis l'environnement) et `vecenv2.py` (REWARD_MODE) sont bien couverts par les empreintes ; sinon deux versions « compatibles » pourraient produire des données incompatibles |
| Évaluations appariées réparties | `paired_eval_shards.json` + règle « mêmes parties, même machine, CPU » | conserver ; `eval_big` doit adopter le même découpage par `_id` |

## Ce qui est parallélisable maintenant (indépendant) vs dépendant
Indépendantes : #1 (validation commune), #3 (causes de mort), #6/#7/#8 (BC, poids/avantage/sélection), évaluations A/B/C. Dépendantes : DAgger ← causes de mort ; PPO adaptatif ← meilleure base ; PPO 300 k/1 M ← PPO adaptatif ; auto-jeu ← PPO adaptatif.
Voir `experiments/queue.json` (format de la PR #2 ; champs `status_compat` = `executable_now` ou `needs_pr2_extension`).
