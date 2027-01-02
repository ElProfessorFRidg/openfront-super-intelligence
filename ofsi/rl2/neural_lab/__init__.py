"""OFSI Neural Lab (STR-071 / STR-072) : outils d'interpretabilite mecaniste OPT-IN pour PolicyV2.

Modules :
  hooks     : enregistrement / edition des activations (desactive par defaut, identite des sorties et du RNG verifiee par test_neural_lab.py)
  heads     : decodeur du PREMIER sous-pas recalcule a partir de (ctx, banque) : log-probas de types, valeur, fractions conditionnelles (identite verifiee contre PolicyV2.act)
  forge     : Scenario Forge (DSL JSON versionne, validateur, executeur sur le moteur officiel epingle, adversaire pilote par le harnais HORS politique)
  probes    : sondes lineaires avec baselines (entrees brutes, reseau non entraine, labels permutes), separation par groupes
  patching  : patching d'activations A->B, ablation, steering (controles sham / aleatoire / dose-reponse)
  jacobian  : « Action Jacobian Lens » (jacobiennes moyennes vers les sorties du jeu, differences finies, stabilite split-half)

Regles : lecture seule des checkpoints ; aucune information privilegiee n'est donnee a la politique (l'instrumentation lit, les editions sont des experiences
explicites et etiquetees) ; aucun texte n'est presente comme « pensee » du reseau ; chaque resultat porte une etiquette de preuve
(OBSERVE / CORRELE / CAUSAL LOCAL / GENERALISE / HYPOTHESE).
"""
EVIDENCE = ("OBSERVE", "CORRELE", "CAUSAL LOCAL", "GENERALISE", "HYPOTHESE")
