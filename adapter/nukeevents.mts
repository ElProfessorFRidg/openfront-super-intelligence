// INSTRUMENTATION E2 / STR-088 (OPT-IN, LECTURE SEULE) : journal d'EVENEMENTS nucleaires et de course au meneur, par evenement exact (pas un compteur global echantillonne).
// Active UNIQUEMENT si OFSI_NUKE_EVENTS_DIR est defini au demarrage du demon ET que le demon est lance par l'entree osi/daemon_e2.mts (OFSI_DAEMON). Sinon : rien n'est installe.
// Principe : enveloppes autour de methodes du moteur (prototypes) qui APPELLENT l'original sans modifier ses arguments ni son resultat, puis LISENT l'etat (aucun appel a un generateur aleatoire
// partage, aucune ecriture d'etat du moteur). Seules lectures « avec cache » : unitCount (memo par version), borderBoundingBox via mirvLeakShare (cache par version de tuiles) : deterministes.
// Sortie : une ligne JSON par evenement dans <dir>/ev_<pid>.jsonl (ecriture synchrone ; stdout reste reserve au protocole du demon).
// Evenements : partie | mirv_lancement | mirv_separation | mirv_bilan | bombe_lancement | bombe_issue | meneur | rang_agent | echantillon | vainqueur.
// Limites (documentees dans docs/E2_MOTEUR_ET_INSTRUMENTATION.md) : les drapeaux de regle MIRV sont evalues au PREMIER tick de MirvExecution (<= 1 tick apres la decision de la nation) ;
// « troupes avant » = troupes du joueur touche juste avant la PREMIERE tuile retiree par l'explosion (ogives d'un meme MIRV : avant la premiere ogive qui le touche).
import fs from "fs";
import path from "path";
import { UnitType } from "@openfront/engine-api/game/GameTypes";
import { MirvExecution } from "@openfront/engine/execution/MIRVExecution";
import { NukeExecution } from "@openfront/engine/execution/NukeExecution";
import { SAMMissileExecution } from "@openfront/engine/execution/SAMMissileExecution";
import { WinCheckExecution } from "@openfront/engine/execution/WinCheckExecution";
import { PlayerImpl } from "@openfront/engine/game/PlayerImpl";
import { mirvLeakShare } from "@openfront/engine/execution/nation/NationMIRVBehavior";

// Seuils des regles MIRV des nations (copie LITTERALE de NationMIRVBehavior.ts, par difficulte ; verifiee par test_e2_events.py contre le fichier source).
export const DENIAL_PCT: Record<string, number> = { Easy: 75, Medium: 65, Hard: 55, Impossible: 40 };
export const STEAMROLL_MULT: Record<string, number> = { Easy: 2, Medium: 1.5, Hard: 1.25, Impossible: 1.15 };
export const STEAMROLL_MIN: Record<string, number> = { Easy: 20, Medium: 10, Hard: 10, Impossible: 8 };
const AGENT_CLIENT = "agentAA00";
const SAMPLE_EVERY = Number(process.env.OFSI_NUKE_SAMPLE_TICKS ?? 100);

let OUT: string | null = null;
const emit = (o: Record<string, unknown>) => { if (OUT) fs.appendFileSync(OUT, JSON.stringify(o) + "\n"); };
const num = (b: unknown) => Number(b as any);

function pinfo(p: any) {
  if (!p || typeof p.isPlayer !== "function" || !p.isPlayer()) return { id: null, type: "TERRA_NULLIUS" };
  return { id: p.id(), type: String(p.type()), client: p.clientID() ?? null, tiles: p.numTilesOwned(), troops: Math.round(p.troops()), gold: num(p.gold()) };
}
const cityLevels = (p: any) => p.unitCount(UnitType.City);                           // somme des NIVEAUX (PlayerImpl.unitCount) : exactement ce que lit la regle « anti-rouleau-compresseur »
function samInfo(p: any) { const s = p.units(UnitType.SAMLauncher); return { n: s.length, niveaux: s.reduce((a: number, u: any) => a + u.level(), 0) }; }
function difficulty(g: any): string { const d = g.config().gameConfig().difficulty; return String(d); }

/** Contexte global (meneur, second, seuil, terres) : lecture seule. */
function globalCtx(g: any) {
  const pl = g.players(); let top: any = null, sec: any = null;
  for (const p of pl) { const t = p.numTilesOwned(); if (!top || t > top.numTilesOwned()) { sec = top; top = p; } else if (!sec || t > sec.numTilesOwned()) sec = p; }
  const cities = pl.filter((p: any) => p.isPlayer()).map((p: any) => ({ p, c: cityLevels(p) })).sort((a: any, b: any) => b.c - a.c);
  const land = g.numLandTiles(), fallout = g.numTilesWithFallout();
  return { tick: g.ticks(), terre: land, retombees: fallout, seuil_dixiemes: g.config().percentageTilesOwnedToWinTenths(g.elapsedGameSeconds()),
           meneur: pinfo(top), second: pinfo(sec), villes_top: cities[0] ? { id: cities[0].p.id(), niveaux: cities[0].c } : null, villes_second: cities[1] ? { id: cities[1].p.id(), niveaux: cities[1].c } : null,
           mirvs_lances: g.mirvsLaunched(), vivants: pl.length };
}

/** Drapeaux des regles de ciblage MIRV des nations (NationMIRVBehavior.considerMIRV, meme ordre) pour (lanceur, cible), evalues sur l'etat COURANT. */
export function mirvRuleFlags(g: any, launcher: any, target: any) {
  if (!target || !target.isPlayer || !target.isPlayer()) return null;
  const d = difficulty(g); const land = g.numLandTiles();
  // (1) riposte : la cible a un MIRV en vol vers une tuile du lanceur
  let counter = false; for (const m of target.units(UnitType.MIRV)) { const dst = m.targetTile(); if (dst !== undefined && g.hasOwner(dst) && g.owner(dst) === launcher) { counter = true; break; } }
  // (2) deni de victoire : tuiles*100 >= terre TOTALE (retombees comprises) * seuil (FFA, joueur sans equipe)
  const denial = target.numTilesOwned() * 100 >= land * (DENIAL_PCT[d] ?? 65);
  // (3) anti-rouleau-compresseur : plus grand nombre de niveaux de villes > min et >= mult x le second (tous joueurs isPlayer, bots compris)
  const cs = g.players().filter((p: any) => p.isPlayer()).map((p: any) => ({ p, c: cityLevels(p) })).sort((a: any, b: any) => b.c - a.c);
  const top = cs[0], second = cs[1];
  const steam = !!(top && second && top.p === target && top.c > (STEAMROLL_MIN[d] ?? 10) && top.c >= second.c * (STEAMROLL_MULT[d] ?? 1.5));
  return { riposte: counter, deni_victoire: denial, part_terre_totale_pm: land ? Math.round(1000 * target.numTilesOwned() / land) : null, seuil_deni_pct: DENIAL_PCT[d] ?? null,
           rouleau: steam, villes_cible: cityLevels(target), villes_top: top ? top.c : null, villes_second: second ? second.c : null, cible_est_top_villes: !!(top && top.p === target),
           regle_probable: counter ? "riposte" : denial ? "deni_victoire" : steam ? "rouleau_compresseur" : "autre(rival Hard/Impossible ou etat change)" };
}

type Rec = { id: number; kind: string; owner: string; target: string | null; ogives: number; det: number; inter: number; annul: number; intercepteurs: Record<string, number>;
             tuiles: Map<any, number>; troupesAvant: Map<any, number>; t0: number | null; t1: number | null; villesAvant: number | null; tgtPlayer: any; done: boolean; g: any };
const parentOf = new WeakMap<object, Rec>();      // NukeExecution d'ogive -> bilan du MIRV parent
const recOfUnit = new WeakMap<object, Rec>();     // unite (bombe / ogive) -> bilan
const recOfExec = new WeakMap<object, Rec>();     // NukeExecution (bombe A/H) -> bilan
const pending = new Set<Rec>();
let CUR: { rec: Rec | null; per: Map<any, { tiles: number; troopsBefore: number }> } | null = null;
const seenGames = new WeakSet<object>();
let lastLeader: string | null = null, lastRank: number | null = null, lastSample = -1e9, winnerDone = false;

function newGame(g: any) {
  if (seenGames.has(g)) return; seenGames.add(g);
  lastLeader = null; lastRank = null; lastSample = -1e9; winnerDone = false;      // un demon peut enchainer des parties (Session reutilisee)
  emit({ ev: "partie", tick: g.ticks(), terre: g.numLandTiles(), largeur: g.width(), hauteur: g.height(), difficulte: difficulty(g), agent_client: AGENT_CLIENT });
}

function finishIfDone(r: Rec, force = false) {
  if (r.done) return;
  const resolved = r.det + r.inter + r.annul;
  if (!force && (r.ogives === 0 || resolved < r.ogives)) return;
  r.done = true; pending.delete(r);
  const tp = r.tgtPlayer; const tiles: Record<string, number> = {}; let tot = 0;
  for (const [p, n] of r.tuiles) { tiles[p.id()] = n; tot += n; }
  emit({ ev: r.kind === "MIRV" ? "mirv_bilan" : "bombe_issue", id: r.id, type: r.kind, lanceur: r.owner, cible: r.target, ogives: r.ogives, detonees: r.det, interceptees: r.inter, annulees: r.annul,
         intercepteurs: r.intercepteurs, tuiles_retirees_total: tot, tuiles_retirees_cible: tp ? (r.tuiles.get(tp) ?? 0) : null, tuiles_retirees_par_joueur_top: Object.entries(tiles).sort((a, b) => b[1] - a[1]).slice(0, 8),
         troupes_cible_avant: tp && r.troupesAvant.has(tp) ? r.troupesAvant.get(tp) : null, troupes_cible_apres: tp ? Math.round(tp.troops()) : null, tuiles_cible_apres: tp ? tp.numTilesOwned() : null,
         villes_cible_avant: r.villesAvant, villes_cible_apres: tp ? cityLevels(tp) : null, tick_premier_impact: r.t0, tick_dernier_impact: r.t1, incomplet: force && (r.det + r.inter + r.annul) < r.ogives, tick: r.g ? r.g.ticks() : null });
}

export function nukeEventsEnabled() { return !!process.env.OFSI_NUKE_EVENTS_DIR; }

export function installNukeEvents() {
  const dir = process.env.OFSI_NUKE_EVENTS_DIR; if (!dir) return false;
  if (!path.isAbsolute(dir)) { process.stderr.write(`OFSI_NUKE_EVENTS_DIR doit etre ABSOLU (le demon tourne dans vendor/openfront-engine) : ${dir} ; instrumentation NON installee\n`); return false; }
  fs.mkdirSync(dir, { recursive: true }); OUT = path.join(dir, `ev_${process.pid}.jsonl`);
  process.on("exit", () => { for (const r of [...pending]) finishIfDone(r, true); });

  // ---- MIRV : lancement (premier tick ou l'unite existe), separation (ogives), bilan agrege
  const mirvTick = (MirvExecution.prototype as any).tick;
  (MirvExecution.prototype as any).tick = function (this: any, ticks: number) {
    const before = this.nuke; const res = mirvTick.call(this, ticks);
    if (before === null && this.nuke !== null && this.nuke !== undefined) {
      const g = this.mg; newGame(g); const tgt = this.targetPlayer; let leak: number | null = null;
      try { leak = (tgt && tgt.isPlayer && tgt.isPlayer()) ? mirvLeakShare(g, this.player, tgt) : null; } catch { leak = null; }
      const rec: Rec = { id: this.nuke.id(), kind: "MIRV", owner: this.player.id(), target: tgt && tgt.isPlayer && tgt.isPlayer() ? tgt.id() : null, ogives: 0, det: 0, inter: 0, annul: 0, intercepteurs: {},
                         tuiles: new Map(), troupesAvant: new Map(), t0: null, t1: null, villesAvant: tgt && tgt.isPlayer && tgt.isPlayer() ? cityLevels(tgt) : null, tgtPlayer: tgt && tgt.isPlayer && tgt.isPlayer() ? tgt : null, done: false, g };
      recOfExec.set(this, rec); pending.add(rec);
      emit({ ev: "mirv_lancement", tick: g.ticks(), id: rec.id, lanceur: pinfo(this.player), cible: { ...pinfo(tgt), villes: (tgt && tgt.isPlayer && tgt.isPlayer()) ? cityLevels(tgt) : null, sam: (tgt && tgt.isPlayer && tgt.isPlayer()) ? samInfo(tgt) : null },
             dst: { x: g.x(this.dst), y: g.y(this.dst) }, silo: { x: g.x(this.spawnTile), y: g.y(this.spawnTile) }, regles: mirvRuleFlags(g, this.player, tgt), fuite_estimee_moteur: leak, global: globalCtx(g) });
    }
    if (this.active === false) { const rec = recOfExec.get(this); if (rec && rec.ogives === 0) finishIfDone(rec, true); }   // MIRV detruit/annule avant separation, ou 0 ogive
    return res;
  };
  const spawnW = (MirvExecution.prototype as any).spawnWarheadsWithWait;
  (MirvExecution.prototype as any).spawnWarheadsWithWait = function (this: any, remaining: number) {
    const res = spawnW.call(this, remaining); const rec = recOfExec.get(this);
    if (rec) { rec.ogives = this.warheadExecutions.length; for (const e of this.warheadExecutions) parentOf.set(e, rec);
               emit({ ev: "mirv_separation", tick: this.mg.ticks(), id: rec.id, ogives: rec.ogives, cible: rec.target }); }
    return res;
  };

  // ---- Bombes A/H et ogives : creation de l'unite, detonation (tuiles retirees par joueur, troupes avant/apres), annulation
  const nukeTick = (NukeExecution.prototype as any).tick;
  (NukeExecution.prototype as any).tick = function (this: any, ticks: number) {
    const before = this.nuke; const res = nukeTick.call(this, ticks);
    if (before === null && this.nuke) {
      const parent = parentOf.get(this);
      if (parent) recOfUnit.set(this.nuke, parent);
      else if (this.nukeType === UnitType.AtomBomb || this.nukeType === UnitType.HydrogenBomb) {
        const g = this.mg; newGame(g); const tgt = g.hasOwner(this.dst) ? g.owner(this.dst) : null;
        const rec: Rec = { id: this.nuke.id(), kind: String(this.nukeType), owner: this.player.id(), target: tgt && tgt.isPlayer() ? tgt.id() : null, ogives: 1, det: 0, inter: 0, annul: 0, intercepteurs: {},
                           tuiles: new Map(), troupesAvant: new Map(), t0: null, t1: null, villesAvant: tgt && tgt.isPlayer() ? cityLevels(tgt) : null, tgtPlayer: tgt && tgt.isPlayer() ? tgt : null, done: false, g };
        recOfExec.set(this, rec); recOfUnit.set(this.nuke, rec); pending.add(rec);
        const sam = tgt && tgt.isPlayer() ? samInfo(tgt) : null; const tl = (this.nuke.trajectory?.() ?? []).length;
        emit({ ev: "bombe_lancement", tick: g.ticks(), id: rec.id, type: String(this.nukeType), lanceur: pinfo(this.player), cible: { ...pinfo(tgt), sam }, dst: { x: g.x(this.dst), y: g.y(this.dst) },
               src: this.src != null ? { x: g.x(this.src), y: g.y(this.src) } : null, attente: this.waitTicks, longueur_trajectoire: tl });
      }
    }
    return res;
  };
  const detonate = (NukeExecution.prototype as any).detonate;
  (NukeExecution.prototype as any).detonate = function (this: any) {
    const rec = parentOf.get(this) ?? recOfExec.get(this) ?? null; CUR = { rec, per: new Map() };
    try { return detonate.call(this); }
    finally {
      const cur = CUR; CUR = null;
      if (rec) { const t = this.mg.ticks(); rec.det++; rec.t0 ??= t; rec.t1 = t;
                 for (const [p, v] of cur.per) { rec.tuiles.set(p, (rec.tuiles.get(p) ?? 0) + v.tiles); if (!rec.troupesAvant.has(p)) rec.troupesAvant.set(p, v.troopsBefore); }
                 finishIfDone(rec); }
    }
  };
  const cancel = (NukeExecution.prototype as any).cancel;
  (NukeExecution.prototype as any).cancel = function (this: any) {
    const wasActive = this.active; const res = cancel.call(this); const rec = parentOf.get(this) ?? recOfExec.get(this);
    if (rec && wasActive) { rec.annul++; finishIfDone(rec); }
    return res;
  };
  const relinquish = (PlayerImpl.prototype as any).relinquish;
  (PlayerImpl.prototype as any).relinquish = function (this: any, tile: number) {
    if (CUR) { const e = CUR.per.get(this); if (e) e.tiles++; else CUR.per.set(this, { tiles: 1, troopsBefore: Math.round(this.troops()) }); }
    return relinquish.call(this, tile);
  };

  // ---- Interceptions par SAM : le missile atteint sa cible (COMPLETE) -> la cible active devient inactive et le missile s'eteint
  const samTick = (SAMMissileExecution.prototype as any).tick;
  (SAMMissileExecution.prototype as any).tick = function (this: any, ticks: number) {
    const tgt = this.target; const wasActive = tgt && tgt.isActive(); const res = samTick.call(this, ticks);
    if (wasActive && !tgt.isActive() && this.active === false) {
      const rec = recOfUnit.get(tgt);
      if (rec) { rec.inter++; const k = this._owner.id(); rec.intercepteurs[k] = (rec.intercepteurs[k] ?? 0) + 1; finishIfDone(rec); }
      else emit({ ev: "interception_hors_suivi", tick: this.mg.ticks(), type: String(tgt.type()), par: this._owner.id() });
    }
    return res;
  };

  // ---- Course au meneur, rang de l'agent, echantillons, vainqueur (apres WinCheckExecution, tous les 10 ticks)
  const wcTick = (WinCheckExecution.prototype as any).tick;
  (WinCheckExecution.prototype as any).tick = function (this: any, ticks: number) {
    const res = wcTick.call(this, ticks); const g = this.mg;
    if (!g || ticks % 10 !== 0) return res;
    newGame(g);
    const pl = g.players(); let top: any = null; for (const p of pl) if (!top || p.numTilesOwned() > top.numTilesOwned()) top = p;
    const me = g.allPlayers().find((p: any) => p.clientID() === AGENT_CLIENT) ?? null;
    if (top && top.id() !== lastLeader) { emit({ ev: "meneur", ...globalCtx(g), agent: me ? pinfo(me) : null }); lastLeader = top.id(); }
    const due = g.ticks() - lastSample >= SAMPLE_EVERY;
    if (me) {
      const myT = me.numTilesOwned(); let rank = 1; for (const p of pl) if (p !== me && p.numTilesOwned() > myT) rank++;
      if (!me.isAlive()) rank = -1;
      if (rank !== lastRank) {                                       // changements de rang journalises seulement dans le top 5 (et la mort) : volume borne
        if (rank <= 5 || rank === -1 || (lastRank !== null && lastRank <= 5)) emit({ ev: "rang_agent", tick: g.ticks(), rang: rank, avant: lastRank, tuiles: myT, meneur: pinfo(top) });
        lastRank = rank; }
      if (due) {
        lastSample = g.ticks();
        const inc = me.incomingAttacks().filter((a: any) => !a.retreating()); const by = new Map<any, number>();
        for (const a of inc) by.set(a.attacker(), (by.get(a.attacker()) ?? 0) + a.troops());
        const topInc = [...by.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([p, t]) => ({ ...pinfo(p), envoyees: Math.round(t), voisin: me.sharesBorderWith(p) }));
        emit({ ev: "echantillon", ...globalCtx(g), agent: { ...pinfo(me), or_gagne_cumule: num(me.goldEarned?.() ?? null), max_troupes: Math.round(g.config().maxTroops(me)), rang: rank, villes: cityLevels(me), sam: samInfo(me), silos: me.units(UnitType.MissileSilo).length,
               entrantes_n: inc.length, entrantes_troupes: Math.round(inc.reduce((a: number, x: any) => a + x.troops(), 0)), entrantes_top: topInc, alive: me.isAlive() } });
      }
    }
    if (!winnerDone && g.getWinner() !== null) {
      winnerDone = true; const w = g.getWinner(); const land = g.numLandTiles() - g.numTilesWithFallout();
      emit({ ev: "vainqueur", ...globalCtx(g), vainqueur: (w && typeof w.isPlayer === "function") ? pinfo(w) : String(w), part_hors_retombees_pm: (w && w.numTilesOwned && land) ? Math.round(1000 * w.numTilesOwned() / land) : null,
             agent: me ? { ...pinfo(me), rang: lastRank } : null });
    }
    return res;
  };
  return true;
}
