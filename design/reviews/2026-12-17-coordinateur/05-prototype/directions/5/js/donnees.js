/* Données de démonstration (03-concepts/CONTENU.md) et état en mémoire.
   Scripts classiques (pas de modules ES) pour fonctionner en file://.
   Tout ce qui n'est pas dans CONTENU.md est listé dans DIRECTION.md, « Ajouts synthétiques du prototype ». */
window.NC = window.NC || {};
(function (NC) {
'use strict';
const q = new URLSearchParams(location.search);
NC.q = q;
NC.$ = (s, r = document) => r.querySelector(s);
NC.$$ = (s, r = document) => [...r.querySelectorAll(s)];
NC.I = (n, c = '') => `<svg class="i ${c}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
NC.G = (n, c = '') => `<svg class="g ${c}" aria-hidden="true"><use href="#g-${n}"/></svg>`;
NC.esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
NC.plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
NC.store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* stockage indisponible */ } }
};

/* ---------- Machines ---------- */
NC.MACH = {
  pcsalon: { name: 'PC salon', hw: 'Intel Core i5-10400F · 6 cœurs · 16 Go · RTX 3060 12 Go', cores: '6 cœurs · RTX 3060', agent: '1.8', agentNote: 'Agent trop ancien', qual: 'Moteur absent', log: ['16:10 PC salon hors ligne'] },
  portable: { name: 'Portable Aubin', hw: 'AMD Ryzen 7 5800U · 8 cœurs · 16 Go', cores: '8 cœurs', agent: '3.2', agentNote: 'Mise à jour 3.3 disponible', log: ['14:02 Portable Aubin mis en pause'],
    perf: [['Processeur', .04, '4 %'], ['Mémoire', 8.9 / 16, '8,9/16 Go'], ['Disque', 391.7 / 512, '120,3 Go libres']] },
  msi: { name: 'MSI', hw: 'Intel Core i7-13700H · 16 cœurs · 32 Go · RTX 4070 12 Go', cores: '16 cœurs · RTX 4070', agent: '3.3', agentNote: 'À jour', log: ['18:08 Tâche réussie « Professeur contre aléatoire »', '16:40 Entraînement PPO it5 démarré'],
    perf: [['Processeur', .71, '71 %'], ['Mémoire', 22.6 / 32, '22,6/32 Go'], ['GPU', .88, '88 %'], ['VRAM', 7.9 / 12, '7,9/12 Go'], ['Disque', 318 / 1000, '682 Go libres']] },
  cloud: { name: 'cloud-ovh-1', hw: 'AMD EPYC 7543 · 8 cœurs · 16 Go · sans GPU', cores: '8 cœurs · sans GPU', agent: '3.3', agentNote: 'À jour', log: ['17:40 Tâche échouée « Éval it5 carte Monde »'],
    perf: [['Processeur', .12, '12 %'], ['Disque', 39 / 100, '61 Go libres']] }
};
NC.ORDER = ['pcsalon', 'portable', 'msi', 'cloud'];
NC.WORD = { busy: 'Occupée', free: 'Libre', paused: 'En pause', offline: 'Hors ligne', stopping: 'Arrêt demandé' };
NC.GLYPH = { busy: 'busy', free: 'free', paused: 'paused', offline: 'offline', stopping: 'offline' };

/* ---------- Tâches (9) ---------- */
NC.TASKS = [
  { id: 'ppo', name: 'Entraînement PPO it5', type: 'train', machine: 'MSI' },
  { id: 'lot1', name: 'Éval it5 lot 1', type: 'eval', state: 'ready', machine: '', games: 64, maps: 'Validation' },
  { id: 'lot2', name: 'Éval it5 lot 2', type: 'eval', state: 'ready', machine: '', games: 64, maps: 'Validation' },
  { id: 'lot3', name: 'Éval it5 lot 3', type: 'eval', state: 'ready', machine: '', games: 64, maps: 'Validation' },
  { id: 'eval', name: 'Éval it5 carte Monde', type: 'eval', machine: 'cloud-ovh-1' },
  { id: 'prof', name: 'Éval professeur', type: 'eval', state: 'done', machine: 'MSI', when: 'il y a 2 h', res: 'r:prof' },
  { id: 'eleve', name: 'Éval élève it4', type: 'eval', state: 'done', machine: 'MSI', when: 'il y a 2 h', res: 'r:eleve' },
  { id: 'alea', name: 'Éval aléatoire', type: 'eval', state: 'done', machine: 'cloud-ovh-1', when: 'il y a 2 h', res: 'r:alea' },
  { id: 'pair', name: 'Professeur contre aléatoire', type: 'pair', state: 'done', machine: 'MSI', when: '18:08', res: 'r:duel' },
  { id: 'replay', name: 'Replay A/B it4 contre it3', type: 'replay', state: 'done', machine: 'MSI', when: 'aujourd\'hui' }
];
NC.TASK_WORD = { held: 'En pause', running: 'En cours', ready: 'En file', failed: 'Échouée', done: 'Réussie', suspended: 'Suspendue', cancelled: 'Annulée', archived: 'Classée' };
NC.TASK_GLYPH = { held: 'paused', running: 'running', ready: 'queue', failed: 'failed', done: 'done', suspended: 'paused', cancelled: 'offline', archived: 'done' };
NC.TYPE_WORD = { train: 'Entraînement', eval: 'Évaluation', pair: 'Comparaison appariée', replay: 'Comparaison appariée' };

/* ---------- Résultats ---------- */
/* Intervalle à 95 % : calculé (Wilson) à partir de victoires/parties de CONTENU.md, pas inventé. */
function wilson(k, n) {
  const z = 1.96, p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d;
  return [Math.round((c - h) * 100), Math.round((c + h) * 100)];
}
NC.EVALS = [
  { id: 'r:prof', task: 'prof', name: 'Éval professeur', k: 45, n: 64, machine: 'MSI', when: 'il y a 2 h', diff: [['Facile', 14], ['Moyen', 12], ['Difficile', 8], ['Impossible', 3]] },
  { id: 'r:eleve', task: 'eleve', name: 'Éval élève it4', k: 22, n: 64, machine: 'MSI', when: 'il y a 2 h' },
  { id: 'r:alea', task: 'alea', name: 'Éval aléatoire', k: 12, n: 64, machine: 'cloud-ovh-1', when: 'il y a 2 h' }
].map((e) => Object.assign(e, { pct: Math.round(e.k / e.n * 100), ci: wilson(e.k, e.n) }));
NC.HISTORY = [['D1', 'Succès', 'done'], ['E6', 'Non confirmé', 'free'], ['E5', 'Succès', 'done'], ['E4', 'Succès', 'done'], ['E2', 'Non confirmé', 'free']];
NC.ARTEFACTS = [
  { id: 'r:ckpt', kind: 'ckpt', name: 'ckpt_latest.pt', sub: 'Checkpoint · MSI', pinned: true },
  { id: 'r:demos', kind: 'data', name: 'demos.npz', sub: 'Jeu de données · MSI · 4 Ko', pinned: false },
  { id: 'r:tr1', kind: 'trace', name: 'Trace · Éval professeur', sub: 'Trace · MSI', pinned: false },
  { id: 'r:tr2', kind: 'trace', name: 'Trace · Éval élève it4', sub: 'Trace · MSI', pinned: false },
  { id: 'r:tr3', kind: 'trace', name: 'Trace · Éval aléatoire', sub: 'Trace · cloud-ovh-1', pinned: false },
  { id: 'r:tr4', kind: 'trace', name: 'Trace · Professeur contre aléatoire', sub: 'Trace · MSI', pinned: false }
];

/* ---------- Plus ---------- */
NC.LOGS = [
  ['18:08', 'info', 'Tâche réussie « Professeur contre aléatoire »', 'MSI'],
  ['17:40', 'erreur', 'Tâche échouée « Éval it5 carte Monde »', 'cloud-ovh-1'],
  ['16:40', 'info', 'Entraînement PPO it5 démarré', 'MSI'],
  ['16:10', 'avert', 'PC salon hors ligne', 'PC salon'],
  ['14:02', 'info', 'Portable Aubin mis en pause', 'Portable Aubin']
];
NC.LEVEL = { info: ['Info', 'free', ''], avert: ['Avertissement', 'pending', 'w-warn'], erreur: ['Erreur', 'failed', 'w-fail'] };
NC.DIAG = [
  ['Serveur', [['Base de données', 'ok', 'SQLite accessible · 46 événements'], ['Stockage', 'ok', '275 Ko sur 5 Go'], ['Machines', 'ok', '3 en ligne sur 4'],
    ['Fraîcheur des signaux', 'ok', 'tous récents'], ['Versions du code', 'ok', '1 approuvée'], ['Signature des versions', 'ok', 'ea67dc90 vérifiée'],
    ['Temps réel', 'ok', '1 connexion'], ['Horloge du serveur', 'ok', '17 déc. 2026 18:13 UTC']]],
  ['Cette session', [['Temps réel', 'ok', 'actif · aller-retour 0 ms'], ['Horloge de cet appareil', 'ok', 'écart de 0 s'], ['Réseau', 'ok', 'en ligne'],
    ['Notifications', 'warn', 'permission refusée'], ['Application installée', 'ok', 'service actif'], ['Rôle', 'ok', 'administrateur']]]
];
NC.ATELIER = [['campagnes', 'Campagnes', 'flask'], ['calcul', 'Calcul', 'pulse'], ['suivi', 'Suivi du projet', 'tasks'], ['studio', 'Studio', 'storage'], ['strategie', 'Stratégie', 'pilot']];
NC.LOTS = [
  ['01-A', 'EXE Connect, Setup, superviseur, Updater', 'done'], ['02-A', 'Tableau de bord temps réel, WebSocket et PWA', 'done'],
  ['03-A', 'Socle coordinateur : garde-fous, attributions, migrations', 'running'], ['03-B', 'Superviseur Pilotage déterministe', 'done'],
  ['03-F', 'Stockage Hugging Face privé', 'running'], ['03-G', 'Gates de livraison et tests reproductibles', 'ready'],
  ['04-A', 'Haute performance, autotuning et calcul simultané', 'ready'], ['05-A', 'Research Studio : entraînements PPO, modèles et jeux de données', 'running'],
  ['06-A', 'Comparateur scientifique : Wilson, McNemar, exports', 'done'], ['07-A', 'Arène, replays et inspecteur de décisions', 'done'],
  ['08-A', 'Strategy Studio : scénarios et entraînement cible', 'ready'], ['09-A', 'Registre ADR et plan de tests', 'done'], ['09-B', 'Suivi de livraison et suggestions', 'done']
];
NC.LOT_WORD = { done: 'Livré', running: 'En cours', ready: 'Proposé' };
NC.VARIANTS = [['Professeur de base', 'base_v2@1.0.0', true], ['Finir un petit voisin', 'finir_petit_voisin@1.0.0'], ['Conquête de la plus grande composante terrestre', 'conquete_continent@1.0.0'],
  ['Invasion navale à effectif dynamique', 'invasion_navale_dyn@1.0.0'], ['Ratios dynamiques', 'ratios_dynamiques@1.0.0'], ['Réserves prudentes', 'reserves_prudentes@1.0.0'],
  ['Alliances avec les menaces', 'diplomatie_menaces@1.0.0'], ['Économie : villes plus denses', 'economie_villes@1.0.0'], ['Profil défenseur', 'defenseur_v4@1.0.0'], ['Choix de spawn aléatoire (ablation)', 'spawn_aleatoire@1.0.0']];
NC.CAMPAIGN = [['Mises à jour PPO', '100'], ['Moteurs en parallèle', '4'], ['Décisions par moteur et mise à jour', '64'], ['Cartes', 'Validation (4)'], ['Difficultés', 'Moyen'],
  ['Parties par carte et difficulté', '8'], ['Bots', '12'], ['Seuil p (McNemar exact)', '0,05'], ['Victoires nettes minimales', '5'], ['Budget parties', '2 000'], ['Budget décisions', '200 000'], ['Lots simultanés au plus', '4']];
/* Inspecteur de décisions : lignes de démonstration (maquette, pas une vraie partie) */
NC.DECISIONS = [['4', 'expansion', 'it4 s\'étend vers une terre libre'], ['9', 'attaque', 'it4 attaque son voisin le plus faible'], ['15', 'alliance', 'it3 propose une alliance'], ['22', 'attaque', 'it3 contre-attaque sur la côte']];
NC.STATES = [['normal', 'Normal'], ['chargement', 'Chargement'], ['calme', 'Calme'], ['erreur', 'Relance en erreur'], ['horsligne', 'Hors ligne'], ['lecture', 'Lecture seule'], ['ancien', 'Données anciennes']];

/* ---------- Vues (hash) et anciennes routes ---------- */
NC.VIEWS = ['accueil', 'taches', 'machines', 'resultats', 'plus', 'versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'preferences', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'connexion'];
NC.SECTION = (v) => ['accueil', 'taches', 'machines', 'resultats'].includes(v) ? v : 'plus';
NC.TITLES = { versions: 'Versions du code', pilotage: 'Pilotage automatique', journaux: 'Journaux', stockage: 'Stockage et publication', acces: 'Accès et jetons', diagnostics: 'Diagnostics',
  atelier: 'Atelier', preferences: 'Préférences', campagnes: 'Campagnes', calcul: 'Calcul', suivi: 'Suivi du projet', studio: 'Studio', strategie: 'Stratégie' };
NC.PARENT = { campagnes: 'atelier', calcul: 'atelier', suivi: 'atelier', studio: 'atelier', strategie: 'atelier' };
/* §4.2 : les 19 anciennes routes restent valides */
NC.OLD = { entrainements: 'taches', experiences: 'taches', comparateur: 'resultats', arene: 'resultats', modeles: 'resultats', donnees: 'resultats', admin: 'plus' };

/* ---------- État en mémoire (rechargement = état initial) ---------- */
const etat = q.get('etat') || '';
const calm = etat === 'calme';
NC.S = {
  view: 'accueil', sel: 'ppo', dtab: 'resume', layer: null, opener: null,
  logged: etat !== 'connexion',
  mode: ['chargement', 'erreur', 'horsligne', 'lecture', 'ancien'].includes(etat) ? etat : 'normal',
  loadingUntil: etat === 'chargement' ? Date.now() + 2500 : 0,
  retryFails: etat === 'erreur' ? 1 : 0, retryErr: false,
  evalState: calm ? 'queued' : 'failed', evalOn: null,
  version: calm ? 'approved' : 'pending', revokedVersions: [],
  pcLater: calm, ppo: 'running',
  m: { pcsalon: 'offline', portable: 'paused', msi: 'busy', cloud: 'free' },
  since: { portable: '14:02' }, revoked: [], updating: {},
  where: 'first', addStep: 1, addName: '',
  fav: {}, group: 'follow', prio: { lot1: 'Normale', lot2: 'Normale', lot3: 'Normale' }, extra: [], seq: 0,
  rtab: 'evals', rview: '', mfilter: 'ckpt', pins: {}, lfilter: 'tous', lq: '', lotf: 'tous',
  pilot: 'dry', pilotPaused: false, notif: false, dense: false,
  form: { sc: 'ppo' }, replay: { pair: 1, pos: 0, playing: false },
  /* moteur : ok (Présent) | absent | broken (À réparer) | installing | requested (à la reconnexion) */
  engine: { pcsalon: 'absent', portable: 'ok', msi: 'ok', cloud: 'broken' }, install: { id: null, step: 0 },
  autostart: { pcsalon: true, portable: false, msi: true, cloud: true }, canary: { pcsalon: false, portable: false, msi: true, cloud: false },
  tokens: [{ code: 'DEMO-7K4P-2QX9', used: [], state: 'active' }, { code: 'DEMO-3H8M-7TW1', used: ['Portable Aubin'], state: 'active' }], shown: {},
  lper: 'Aujourd\'hui', ltype: 'Tous', lmach: 'Toutes', lpause: false, ptab: 'replays', ctab: 'ligue', itab: 'toutes',
  stab: 'registre',
  perfReq: {}, consoleOut: '', autoUpdate: false, mfav: {}, mview: 'all', codever: {}
};
NC.ARTEFACTS.forEach((a) => { NC.S.pins[a.id] = a.pinned; });
})(window.NC);
