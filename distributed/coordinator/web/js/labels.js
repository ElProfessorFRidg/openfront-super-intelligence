/* Libelles francais, familles de couleurs et icones des etats, types de taches et evenements. */
export const STATUS = {
  running: ['En cours', 'info'], leased: ['Attribuée', 'info'], suspending: ['Suspension…', 'warn'], ready: ['Prête', 'acc'], waiting: ['En attente', 'warn'], blocked: ['Bloquée', 'err'],
  suspended: ['Suspendue', 'warn'], held: ['En pause', 'warn'], succeeded: ['Réussie', 'ok'], failed: ['Échouée', 'err'], cancelled: ['Annulée', ''],
  approved: ['Approuvée', 'ok'], revoked: ['Révoquée', 'err'], pending: ['En attente', 'warn'], canary: ['Canari', 'info'], active: ['Active', 'ok'], paused: ['En pause', 'warn'],
};
export const KINDS = { ppo_train: 'Entraînement PPO', eval: 'Évaluation', paired_eval: 'Comparaison appariée', selftest: 'Auto-test moteur', synthetic: 'Diagnostic worker', script: 'Script du projet' };
export const PC_STATES = { free: 'Libre', busy: 'Occupé', partial: 'Partiellement libre', paused: 'En pause', offline: 'Hors ligne', stopping: 'Arrêt demandé' };
export const DEVICE_MODES = { cpu: 'CPU uniquement', gpu: 'GPU uniquement', cpu_puis_gpu: 'CPU, puis GPU si aucun CPU libre', gpu_puis_cpu: 'GPU, puis CPU si aucun GPU libre', les_deux: 'GPU + cœurs (hybride), CPU si GPU occupé' };
/* Mode de calcul d'une tache : declare (device_mode) ou, pour une tache historique, equivalent derive de req.gpu / params.device (« par défaut »). */
export function deviceModeText(t) { const m = t.device_mode || t.device_mode_effective; if (!m) return '—'; return (DEVICE_MODES[m] || m) + (t.device_mode ? '' : ' (par défaut)') }
export const DEVICES = { cpu: 'CPU uniquement', prefer: 'GPU préféré, CPU possible', cuda: 'GPU CUDA obligatoire' };
export const ACTIVE = new Set(['leased', 'running', 'suspending']);
export const TERMINAL = new Set(['failed', 'succeeded', 'cancelled']);
export const GROUPS = {
  follow: ['À suivre', 'running,leased,suspending,ready,waiting,blocked,suspended,held'], running: ['En cours', 'running,leased,suspending'], ready: ['Prêtes', 'ready,waiting'],
  fav: ['Favoris', ''], done: ['Réussies', 'succeeded'], failed: ['Échouées', 'failed'], all: ['Toutes', ''],
};
// type d'evenement -> [libelle, icone, famille]
export const EVENTS = {
  task_created: ['Tâche créée', 'plus', ''], task_ready: ['Tâche prête', 'check', ''], task_started: ['Tâche démarrée', 'play', 'info'], task_succeeded: ['Tâche réussie', 'check', 'ok'], task_failed: ['Tâche échouée', 'warn', 'err'],
  task_suspended: ['Tâche suspendue', 'pause', 'warn'], task_requeued: ['Tâche remise en file', 'refresh', 'warn'], task_cancelled: ['Tâche annulée', 'x', ''], task_cancel_requested: ['Annulation demandée', 'x', 'warn'], task_control: ['Commande sur une tâche', 'cog', ''],
  agent_update_sent: ['Mise à jour du worker envoyée', 'refresh', 'info'], agent_update_task: ['Tâche de mise à jour du worker créée', 'refresh', 'info'], agent_updated: ['Worker mis à jour', 'check', 'ok'], agent_update_report: ['Rapport de mise à jour du worker', 'refresh', ''], agent_update_failed: ['Mise à jour du worker en échec', 'warn', 'err'], agent_update_settings: ['Réglage des mises à jour du worker', 'cog', ''],
  worker_online: ['Machine en ligne', 'server', 'ok'], worker_offline: ['Machine hors ligne', 'server', 'warn'], worker_enrolled: ['Machine enrôlée', 'server', 'ok'], worker_control: ['Commande sur une machine', 'cog', ''],
  lease_expired: ['Bail expiré', 'warn', 'warn'], disk_low: ['Disque presque plein', 'warn', 'warn'], storage_full: ['Stockage plein', 'warn', 'err'], publish_error: ['Erreur de publication', 'warn', 'warn'], publish_conflict: ['Conflit de publication', 'warn', 'warn'],
  new_checkpoint: ['Nouveau checkpoint', 'box', 'info'], new_best_metric: ['Nouveau meilleur score', 'bolt', 'ok'], new_champion: ['Nouveau champion', 'bolt', 'ok'], regression: ['Régression détectée', 'warn', 'err'], stagnation: ['Stagnation', 'pulse', 'warn'],
  version_uploaded: ['Version déposée', 'box', ''], version_approved: ['Version approuvée', 'check', 'ok'], version_revoked: ['Version révoquée', 'x', 'warn'], decision: ['Décision d’attribution', 'tasks', ''], experiment_created: ['Expérience créée', 'flask', ''],
  runtime_install_requested: ['Installation du moteur demandée', 'refresh', 'info'], runtime_install_ok: ['Moteur installé', 'check', 'ok'], runtime_install_degraded: ['Moteur installé avec réserve', 'warn', 'warn'], runtime_install_failed: ['Installation du moteur en échec', 'warn', 'err'],
  enroll_token_created: ['Jeton d’enrôlement créé', 'user', ''], artifact_gc: ['Nettoyage du stockage', 'trash', ''], promotion_refused: ['Promotion refusée', 'warn', 'warn'],
};
export const eventInfo = e => EVENTS[e.type] || [e.type.replaceAll('_', ' '), 'info', e.severity === 'error' ? 'err' : e.severity === 'warning' ? 'warn' : e.severity === 'success' ? 'ok' : ''];
export const sevFamily = e => e.severity === 'error' || e.type === 'task_failed' ? 'err' : e.severity === 'warning' ? 'warn' : e.severity === 'success' ? 'ok' : '';
export function pcState(w) { return w.stopping ? 'stopping' : !w.online ? 'offline' : w.paused ? 'paused' : w.task ? ((w.free_slots || 0) > 0 ? 'partial' : 'busy') : 'free' }
