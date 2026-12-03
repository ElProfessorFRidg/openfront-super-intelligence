# Contrefactuel par composante sur les morts précoces d'e08 (2026-12-03)

Statut : **diagnostic exploratoire, protocole fixé AVANT de lancer les rejeux** (cette section a été commitée avant tout résultat). Échantillon minuscule : 5 parties de sélection déjà consommées (bg72000011/12/17/19/20), 3 graines de décodage par bras. Aucune statistique inférentielle, aucune preuve de force.

## Protocole (fixé d'avance)
- Agent : `spawngreedy:runs/_snap/spawn_it1_e08.pt`. Parties : ids 11, 12, 17, 19, 20 de `benchmarks/sel_sg_it1_e08_n30.json` (cartes NorthAmerica, graines 72 000 011–020, déjà consommées ; aucune graine ≥ 82 000 001, aucune carte réservée).
- Rejeu déterministe depuis le début via `eval_big.play` ; e08 décide jusqu'à la décision K1 (≈ 1 000 ticks avant la mort, comme `reports/diag_morts/cf_summary.json` ; id 11 : K1 = 250, ≈ 2 000 ticks avant l'effondrement, car à K1 = 367 e08 n'a déjà plus que 3 tuiles). Ensuite, **une seule composante** de sa décision est remplacée jusqu'à la fin du suivi (mort d'origine + 150 décisions). Le RNG de décodage torch est ré-initialisé (graine 1, 2 ou 3) à K1+1 dans TOUS les bras, témoin compris : les bras sont appariés par graine.
- RNG de `NeuralAgent` : comportement **corrigé** (défaut du dépôt, `OFSI_RNG_LEGACY` non défini ; refusé par le script sinon).
- Bras (voir l'en-tête de `ofsi/rl2/diag_composantes.py`) : `ctrl` (e08 sans changement) ; `capped` (décodage `capped:` littéral : neutre ≤ 0,26, bateau ≤ 0,30, ATTACK_PLAYER non plafonné) ; `cap5` (fraction de toute attaque plafonnée à la borne qu'appliquerait TeacherV5 ; type et cible inchangés) ; `hold` (suppression des ATTACK_PLAYER/BOAT visant une NATION dont les troupes > les troupes d'e08) ; `city` (BUILD_City ajouté quand le moteur le déclare légal) ; `all` (hold + cap5 + city, bras de somme non demandé).
- **Critères fixés d'avance** : (1) survie locale à mort d'origine + 150 décisions (la partie n'a pas fini en `dead`, ni en `loss_winner_other`) ; (2) nombre de décisions sous attaque entrante (au moins une attaque non en retraite) entre K1+1 et la fin du suivi, avec le nombre de décisions observées (une partie morte a moins de décisions). Porte de fidélité : les K1−1 premiers états enregistrés doivent être identiques (tick, tuiles, troupes, or, unités) à ceux du rejeu fidèle `reports/diag_morts/e08_<id>_warm.json`.
- Aucune conclusion de force : comptes bruts uniquement.

(Résultats : voir plus bas, section ajoutée après les rejeux.)
