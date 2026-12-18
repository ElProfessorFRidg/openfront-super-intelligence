/* Libelles francais, familles de couleurs et icones des etats, types de taches et evenements. */
export const STATUS = {
  running: ['En cours', 'info'], leased: ['Démarrage', 'info'], suspending: ['Suspension…', 'warn'], ready: ['En file', ''], waiting: ['En attente', 'warn'], blocked: ['Bloquée', 'err'],
  suspended: ['Suspendue', 'warn'], held: ['En pause', 'warn'], succeeded: ['Réussie', 'ok'], failed: ['Échouée', 'err'], cancelled: ['Annulée', ''],
  approved: ['Approuvée', 'ok'], revoked: ['Révoquée', 'err'], pending: ['À approuver', 'warn'], canary: ['En essai', 'info'], active: ['En cours', 'info'], paused: ['En pause', 'warn'], completed: ['Terminée', 'ok'], done: ['Terminée', 'ok'],
};
/* forme de l'etat (glyphe) : un etat se lit par sa forme et son mot, jamais par la seule couleur */
export const STATUS_GLYPH = { running: 'running', leased: 'running', suspending: 'paused', ready: 'queue', waiting: 'queue', blocked: 'failed', suspended: 'paused', held: 'paused', succeeded: 'done', failed: 'failed', cancelled: 'offline', approved: 'done', revoked: 'offline', pending: 'pending', canary: 'running', active: 'running', paused: 'paused', completed: 'done', done: 'done' };
export const KINDS = { ppo_train: 'Entraînement PPO', eval: 'Évaluation', paired_eval: 'Comparaison appariée', selftest: 'Auto-test moteur', synthetic: 'Diagnostic worker', script: 'Script du projet' };
export const PC_STATES = { free: 'Libre', busy: 'Occupée', partial: 'Occupée, place libre', paused: 'En pause', offline: 'Hors ligne', stopping: 'Arrêt demandé' };
export const PC_GLYPH = { free: 'free', busy: 'busy', partial: 'busy', paused: 'paused', offline: 'offline', stopping: 'offline' };
/* libelle exact d'une machine : « Occupée, 1 place libre » quand il reste des places */
export function pcWord(w) { const s = pcState(w); if (s === 'partial') { const n = w.free_slots || 0; return `Occupée, ${n} place${n > 1 ? 's' : ''} libre${n > 1 ? 's' : ''}` } return PC_STATES[s] }
export const DEVICE_MODES = { cpu: 'CPU uniquement', gpu: 'GPU uniquement', cpu_puis_gpu: 'CPU, puis GPU si aucun CPU libre', gpu_puis_cpu: 'GPU, puis CPU si aucun GPU libre', les_deux: 'GPU + cœurs (hybride), CPU si GPU occupé' };
/* Mode de calcul d'une tache : declare (device_mode) ou, pour une tache historique, equivalent derive de req.gpu / params.device (« par défaut »). */
export function deviceModeText(t) { const m = t.device_mode || t.device_mode_effective; if (!m) return '—'; return (DEVICE_MODES[m] || m) + (t.device_mode ? '' : ' (par défaut)') }
export const DEVICES = { cpu: 'CPU uniquement', prefer: 'GPU préféré, CPU possible', cuda: 'GPU CUDA obligatoire' };
export const ACTIVE = new Set(['leased', 'running', 'suspending']);
export const TERMINAL = new Set(['failed', 'succeeded', 'cancelled']);
export const GROUPS = {
  follow: ['À suivre', 'running,leased,suspending,ready,waiting,blocked,suspended,held'], running: ['En cours', 'running,leased,suspending'], ready: ['En file', 'ready,waiting'],
  fav: ['Favoris', ''], done: ['Terminées', 'succeeded,cancelled'], failed: ['Échecs', 'failed'], all: ['Toutes', ''],
};
// type d'evenement -> [libelle, icone, famille] ; libelles francais, jamais de cle technique affichee
export const EVENTS = {
  task_created: ['Tâche créée', 'plus', ''], task_ready: ['Tâche mise en file', 'check', ''], task_started: ['Tâche démarrée', 'play', 'info'], task_succeeded: ['Tâche réussie', 'check', 'ok'], task_failed: ['Tâche échouée', 'warn', 'err'],
  task_suspended: ['Tâche suspendue', 'pause', 'warn'], task_requeued: ['Tâche remise en file', 'refresh', 'warn'], task_cancelled: ['Tâche annulée', 'x', ''], task_cancel_requested: ['Annulation demandée', 'x', 'warn'], task_control: ['Commande sur une tâche', 'cog', ''], task_command: ['Commande sur une tâche', 'cog', ''],
  agent_update_sent: ['Mise à jour de l’agent envoyée', 'refresh', 'info'], agent_update_task: ['Mise à jour de l’agent programmée', 'refresh', 'info'], agent_updated: ['Agent mis à jour', 'check', 'ok'], agent_update_report: ['Rapport de mise à jour de l’agent', 'refresh', ''], agent_update_failed: ['Mise à jour de l’agent en échec', 'warn', 'err'], agent_update_settings: ['Réglage des mises à jour de l’agent', 'cog', ''],
  worker_online: ['Machine en ligne', 'server', 'ok'], worker_offline: ['Machine hors ligne', 'server', 'warn'], worker_enrolled: ['Machine ajoutée', 'server', 'ok'], worker_control: ['Commande sur une machine', 'cog', ''], worker_hello: ['Machine connectée', 'server', ''], worker_quarantined: ['Machine mise à l’écart', 'warn', 'warn'],
  lease_expired: ['Attribution expirée', 'warn', 'warn'], disk_low: ['Disque presque plein', 'warn', 'warn'], storage_full: ['Stockage plein', 'warn', 'err'], publish_error: ['Erreur de publication', 'warn', 'warn'], publish_failed: ['Publication échouée', 'warn', 'err'], publish_conflict: ['Conflit de publication', 'warn', 'warn'], publish_blocked: ['Publication bloquée', 'warn', 'warn'], publish_quarantined: ['Publication mise à l’écart', 'warn', 'warn'], published: ['Résultats publiés', 'check', 'ok'],
  new_checkpoint: ['Nouveau point de reprise', 'box', 'info'], new_best_metric: ['Nouveau meilleur score', 'bolt', 'ok'], new_champion: ['Nouveau champion', 'bolt', 'ok'], regression: ['Régression détectée', 'warn', 'err'], stagnation: ['Stagnation', 'pulse', 'warn'], new_version: ['Nouvelle version du code', 'box', 'info'], new_commit: ['Nouvelle version du code', 'box', 'info'], new_dataset: ['Nouveau jeu de données', 'box', 'info'],
  version_uploaded: ['Version déposée', 'box', ''], version_approved: ['Version approuvée', 'check', 'ok'], version_revoked: ['Version révoquée', 'x', 'warn'], version_control: ['Commande sur une version', 'cog', ''], version_selftest_inconclusive: ['Auto-test non concluant', 'warn', 'warn'],
  decision: ['Décision d’attribution', 'tasks', ''], experiment_created: ['Expérience créée', 'flask', ''], experiment_control: ['Commande sur une expérience', 'cog', ''],
  runtime_install_requested: ['Installation du moteur demandée', 'refresh', 'info'], runtime_install_ok: ['Moteur installé', 'check', 'ok'], runtime_install_degraded: ['Moteur installé avec réserve', 'warn', 'warn'], runtime_install_failed: ['Installation du moteur en échec', 'warn', 'err'],
  autostart_on: ['Démarrage automatique activé', 'check', ''], autostart_off: ['Démarrage automatique désactivé', 'x', ''], autostart_cancel: ['Demande de démarrage automatique annulée', 'x', ''], autostart_changed: ['Démarrage automatique modifié', 'cog', ''], autostart_failed: ['Démarrage automatique en échec', 'warn', 'warn'],
  enroll_token_created: ['Jeton d’ajout créé', 'user', ''], enroll_token_control: ['Commande sur un jeton', 'user', ''], artifact_gc: ['Ménage du stockage', 'trash', ''], artifact_created: ['Fichier enregistré', 'box', ''], artifact_rejected: ['Fichier refusé', 'warn', 'warn'], promotion_refused: ['Promotion refusée', 'warn', 'warn'],
  pilot_config: ['Réglage du pilotage', 'cog', ''], pilot_undo: ['Décision du pilotage annulée', 'refresh', ''], campaign_created: ['Campagne créée', 'flask', ''], campaign_finished: ['Campagne terminée', 'check', 'ok'], campaign_cancelled: ['Campagne annulée', 'x', ''], campaign_stopped: ['Campagne arrêtée', 'x', 'warn'],
  diag_requested: ['Diagnostic demandé', 'pulse', 'info'], diag_result: ['Résultat de diagnostic', 'pulse', ''], diag_expired: ['Diagnostic expiré', 'warn', 'warn'], diag_cancelled: ['Diagnostic annulé', 'x', ''],
};
export const eventInfo = e => EVENTS[e.type] || ['Événement système', 'info', e.severity === 'error' ? 'err' : e.severity === 'warning' ? 'warn' : e.severity === 'success' ? 'ok' : ''];
export const sevFamily = e => e.severity === 'error' || e.type === 'task_failed' ? 'err' : e.severity === 'warning' ? 'warn' : e.severity === 'success' ? 'ok' : '';
export function pcState(w) { return w.stopping ? 'stopping' : !w.online ? 'offline' : w.paused ? 'paused' : w.task ? ((w.free_slots || 0) > 0 ? 'partial' : 'busy') : 'free' }
