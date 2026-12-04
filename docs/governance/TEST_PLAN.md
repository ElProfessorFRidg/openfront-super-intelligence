# Plan de tests transversal

Ce plan relie chaque catégorie de la roadmap (01 à 09) aux tests **réellement présents** dans `distributed/tests/`, et liste les trous connus. Il ne dit pas qu'un test passe : pour l'état d'exécution, lancer `python3 -W ignore -m unittest distributed.tests.<module>`. Les tests marqués « simulé » tournent sur une seule machine et ne prouvent pas le comportement multi-machines.

## Tests existants par catégorie

| Cat. | Fichiers de test | Ce qu'ils couvrent | Limites |
|---|---|---|---|
| 01 Exécutables | `test_exe.py`, `test_exe_install.py`, `test_units.py` | Connect (faux coordinateur, faux proxy 407, DNS/TCP/TLS), Setup, superviseur (relance, backoff, pause), Updater (signature, hash, A/B), installateur (reprise, runtime isolé hors ligne, canaux de mise à jour). | Service Windows : plans seulement. Pas de matériel Windows réel. |
| 02 Tableau de bord | `test_realtime.py`, `test_console.py`, `test_ui_browser.py` | WebSocket RFC 6455, snapshots et deltas, journaux filtrés, alertes, PWA, navigation clavier, mobile. Le dernier utilise un vrai navigateur (Chromium via Playwright). | Playwright requis. Pas d'audit WCAG (contraste, lecteur d'écran). |
| 03 Coordinateur | `test_coordinator03.py`, `test_infra.py`, `test_loadtest.py` | Garde-fous P0, classification et disjoncteur, public/privé, stockage privé (LocalDirBackend et HF avec client injecté), superviseur Pilotage, plusieurs workers simulés, banc de charge réduit. | Simulé sur une machine. Pas de VPS réel, pas de coupures réseau réelles, pas de rollback en production. |
| 04 Performance | Aucun dédié | (le banc `test_loadtest.py` mesure le coordinateur, pas le calcul) | Aucun test d'autotuning ni de calcul simultané. GPU CUDA non vérifié. |
| 05 Entraînements | `test_engine.py` | Distribué sur le VRAI moteur officiel et le VRAI code ppo2.py / eval2.py, 2 workers sur une machine. | Ignoré si le runtime (moteur, torch) est absent. Pas de registre des modèles testé. |
| 06 Comparateur | `test_stats_js.py` | Wilson, McNemar exact, différence appariée, lissage, export CSV, comparés à des références indépendantes. | Vérifie le calcul, pas la validité scientifique d'une comparaison. Node requis. |
| 07 Arène et replays | `test_trace.py` | Format de trace réel du moteur, branchement worker, divergence A/B. | Moteur requis pour la partie réelle. Pas de test d'accessibilité de l'inspecteur. |
| 08 Strategy Studio | Aucun | — | Lot non commencé. |
| 09 Gouvernance | `test_governance.py` | `delivery.json` valide, ADR comptés, routes GET/POST, suggestions jamais exécutées, append-only. | Ne valide aucun lot : les statuts restent déclaratifs. |

## Tests transversaux

| Thème | Existant | Trou connu |
|---|---|---|
| Sécurité | Ed25519 (vecteurs RFC 8032), limitation des échecs d'auth, origine WebSocket, séparation public/privé | Pas de test de pénétration. Pas de test des ACL du service Windows. |
| Compatibilité | Migrations additives (`test_coordinator03.py`) | Pas de test avec une base 1.x réelle. |
| Intégration Windows/Linux | Tests EXE sous Linux | **Matériel Windows réel non testé.** |
| Vrai moteur | `test_engine.py`, `test_trace.py` (conditionnés) | Dépend de l'installation du moteur et de torch. |
| Tests scientifiques | `test_stats_js.py` | Aucun test de représentativité des benchmarks. |
| Charge VPS | `test_loadtest.py` (local) | **VPS réel non testé.** |
| GPU | Aucun | **GPU CUDA non vérifié** (journal 2026-11-25 : PyTorch CPU, GPU refusé sans droits admin). |
| Hugging Face | Client injecté, `LocalDirBackend` | **Hugging Face réel non testé** : aucun compte, dépôt ni jeton créés. |
| Accessibilité | Navigation clavier et mobile | **Pas d'audit WCAG.** |
| Rollback | Snapshot avant migration, updater A/B | Pas de rollback exécuté sur un environnement réel. |

## Règles

1. Un lot passe à « livré » seulement si ses tests liés existent dans `distributed/tests/` et sont reproductibles.
2. Un lot passe à « validé » seulement après validation indépendante (relecteur distinct du responsable), consignée dans `delivery.json`.
3. Un test dont la dépendance manque (moteur, Node, Playwright) doit être explicitement ignoré, jamais compté comme réussi.
4. Les résultats négatifs restent dans `delivery.json` et dans le journal.
