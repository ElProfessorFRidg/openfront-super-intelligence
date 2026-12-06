"""Teacher Academy (STR-080) : SQUELETTE testable seulement (docs/ACADEMIE_PROFESSEURS.md).

Contenu : contrat SkillSpec + validation de schema (skillspec.py), interface de proposition structuree avec abstention (proposal.py),
provenance et lignee (provenance.py ; tout label Academy est de lignee `teacher`, jamais utilisable en OpenFront Zero strict),
registre (registry.py), couverture des 32 types d'action (coverage.py), fiches pilotes (specs/*.json, statut `spec`).

Ce paquet ne contient AUCUN professeur actif et ne produit AUCUN label : aucune fiche ne peut avoir le statut `active`
tant que `registry.ACTIVE_ALLOWED` vaut False (verrou volontaire, a lever seulement apres les falsifications du §5 du document)."""
