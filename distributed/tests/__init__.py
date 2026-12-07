"""Les tests lisent les journaux (worker.log, journaux de taches, installation.log) : ils sont donc ACTIVES pour toute la suite de tests
(variable heritee par les workers lances). Le comportement par defaut (aucun journal) est verifie explicitement dans test_logpolicy."""
import os
os.environ.setdefault("OFSI_LOGS", "1")
