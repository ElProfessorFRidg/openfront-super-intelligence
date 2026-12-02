# Registre de recherche externe (STR-052/059) — version 1, 2026-12-02

**Statut : NON VERIFIE.** Redige par un sous-agent de recherche (lecture web seule) a partir de resumes WebFetch (un petit modele resume la page : pas le texte brut). Tout chiffre doit etre reverifie a la source avant d'etre cite comme fait. Aucun poids, code ou donnee externe n'a ete telecharge ni utilise ; les modeles externes ne servent qu'a la comparaison (STR-052). [F] = rapporte par la source, [I] = interpretation, [S] = suggestion pour OFSI.

| Source | Ce qu'ils rapportent [F] | Echecs rapportes [F] | Licence visible | Transfert OFSI [S] |
|---|---|---|---|---|
| djmango, devlog + depot (skg.gg/pages/openfront-devlog ; github djmango/openfront-ai) | PPO LSTM 38,6 M, curriculum 100 etapes, bots puis nations ; projet clos 28/09/2026 | recompense terminale seule : win ~0 des 2 nations (v9) ; blocage etape 23 (v11) ; « safe second » (v4) ; bateaux fantomes (intents rejetes rentables) ; boucle de re-spawn ; detection de victoire cassee (username vs clientID) ; argmax gele pres du spawn → evaluation stochastique ; warm starts perdants ; 91 % du retour sur 0,19 % des decisions | aucune visible → tous droits reserves ; poids HF interdits | bande « 1 nation » avant plusieurs ; separer conversion/placement/victoire ; masks fideles ; test unitaire de detection de victoire |
| josh-freeman/openfront-rl (AlphaFront) | PPO parallele, bot Puppeteer | aucune analyse publiee | AGPL-3.0 (contaminante) | valeur comparative faible ; ne rien copier |
| Alexis-CAPON/RL-Agent-OpenFront.io | MaskablePPO, obs multi-echelle globale/locale/tactique, actions 45→225 par clusters de frontiere | win rate « vs random » sans protocole | aucune (renvoie a OpenFront) | idee : cibles par composante de frontiere ; chiffres non comparables |
| Fahim Ahmed, blog 05/08/2026 | harnais LLM : menu d'actions legales a IDs stables, revalidation | `winPercent` mal lu → passivite ; « hold while rebuilding » 58/61 holds | pas de code visible | exposer capacite de troupes et taux de croissance a l'observation ; scenario fixe (Japan), non comparable a World |
| Straka, Lisy, Schmid, arXiv:2606.23348 (+ AverageJoe) | self-play Generals 1v1, Transformer 15 M, EMA 0,999 (+65 Elo), filtre top-k |avantage| 25 % (~2x iterations/24h, +150-250 Elo budget egal), HL-Gauss | shaping : gain qui s'efface a 48 h ; plusieurs ablations a 1 run, filtre seul p=0,08 | non visible | tests peu couteux : EMA vs dernier iteree en evaluation ; 1v1 uniquement, transfert FFA non demontre |

## Idees retenues (a tester, aucune validee)
1. Bande de curriculum a 1 nation puis montee graduelle (cf. STR-055) ; mesurer conversion et victoire separement.
2. Observation exacte de la capacite de troupes / croissance (cf. STR-054) ; deja partiellement dans `self` — a auditer.
3. EMA des poids a l'evaluation et filtre d'avantage (STR-056), comme ablations isolees.
4. **Idees originales proposees par le sous-agent (non testees)** : (a) reprises de fin de partie a partir d'etats issus de NOS propres parties (1–3 nations survivantes) pour entrainer la conclusion ; (b) diagnostic contrefactuel des morts precoces par rejeu depuis K ticks plus tot avec actions alternatives masquees (recoupe STR-045/051/058) ; (c) population de nations scriptees perturbees (agressivite, alliances) en self-play, evaluation toujours sur nations non perturbees.

## A ne PAS faire
Importer poids/initialisation/distillation externes ; copier du code AGPL ou sans licence ; reprendre des hyperparametres comme universels ; presenter des debits non verifies en parite comme resultats ; empiler des recompenses de shaping en cours d'entrainement.

*Limites de la collecte : pas d'acces API GitHub (403), fichiers LICENSE raw en 404, debut du devlog (278 k caracteres) non restitue en detail.*
