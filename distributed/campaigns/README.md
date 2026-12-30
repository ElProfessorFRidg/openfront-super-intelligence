# Campagnes continues (versionnées)

Un fichier JSON par campagne (schéma `ofsi-campagne-continue/1`) : le coordinateur soumet lui-même les tâches suivantes pour que la file ne soit jamais vide, jusqu'au plafond.
Voir `docs/COORDINATEUR_AUTONOME.md` §3. Modifier un fichier = redéployer le coordinateur (le dossier est dans l'image).
- `dagger_it7.json` : collecte DAgger it7 (élève it6 seul, bêta 0 ; remplace `ops/keepbusy`, qui dépendait du conteneur cloud).
- `dagger_it6.json` : collecte DAgger it6 (recette identique à la tâche `dagger_it6_s749` exécutée en production le 21/12 ; remplace `ops/keepbusy`).
- Relever `cap` reprend une campagne arrêtée au plafond ; `"enabled": false` (ou `POST /api/v1/x/continuous/<id>/disable`) la suspend.
- Données d'entraînement seulement : une campagne ne lit jamais d'issue de partie.
