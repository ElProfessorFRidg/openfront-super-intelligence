// VOIE RAPIDE « ticks » (OFSI_TICKS) : surcharges de METHODES du moteur officiel (prototypes, installees au chargement du demon), a resultats IDENTIQUES.
// Le moteur sur disque n'est JAMAIS modifie (vendor/openfront-engine reste l'oracle) ; chaque surcharge est une COPIE de l'algorithme du moteur epingle
// (commit db8bf7c), memes lectures, memes ecritures, meme ordre d'iteration/de departage, aucun appel RNG ajoute/retire, specialisee pour la vitesse
// (acces direct aux tableaux types, voisins calcules en ligne, pile Int32Array reutilisee). Preuve : perf/diff_engine.py --snaphash (snapshot COMPLET du
// moteur a chaque decision) + adapter/scripts/ticks_check.mts (comparaison methode par methode, sur des etats reels, des sorties ET des ecritures de travail).
//
// Selection : OFSI_TICKS non defini = suit OFSI_FAST (defaut ON) ; "0" = AUCUNE surcharge ; "1" = toutes ; ou liste, ex. "clusters,attack".
//   clusters : PlayerExecution.calculateClusters (amas 8-connexes de la frontiere) et PlayerExecution.floodComponent (+ seedSpan en ligne : aire 4-connexe
//              du territoire par remplissage par segments). Ce sont les deux noyaux de removeClusters (16-27 % du CPU des parties mesurees).
//   attack   : EngineConfig.attackLogic (cout de CHAQUE tuile conquise) : largeTerritoryBonus(n, profondeur) = 1 - p*sigmoid(log(n)) en mathematiques
//              deterministes LOGICIELLES (DetMath, ~2 % du CPU) est une fonction pure d'un entier : memorisee par (profondeur, n), valeur calculee au premier
//              appel par les MEMES fonctions du moteur et stockee en Float64 (bit a bit). Le reste est une copie exacte (meme ordre des operations flottantes).
//   border   : GameImpl.conquer/relinquish : mises a jour de frontiere des 4 voisins SANS EFFET (add d'un present / delete d'un absent) omises (voir plus bas).
//   mirv     : NationStructureBehavior.isMirvWorthSavingFor -> copie de isMirvWorthSavingFor/mirvGetsThrough/mirvLeakShare (NationMIRVBehavior) ; les 40
//              tuiles echantillonnees du territoire cible (PRNG LOCAL graine ticks*1024+smallID, boite de la frontiere) ne dependent que de (tick, territoire
//              de la cible) : memorisees par (cible, tick, tileChangeVersion de la cible) et partagees entre les nations qui evaluent la meme cible au meme
//              tick ; boite englobante de la frontiere par boucle directe sur le TileSet. La partie qui depend de l'attaquant et des SAM est recalculee.
// Garde-fous : (1) la source (toString) de chaque methode remplacee doit avoir l'empreinte du moteur epingle ; (2) les FICHIERS du moteur dont du code est
// copie doivent avoir leur empreinte sha256 epinglee : sinon ECHEC franc au chargement (jamais de copie perimee silencieuse).
import { createHash } from "crypto";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { PlayerExecution } from "@openfront/engine/execution/PlayerExecution";
import { EngineConfig } from "@openfront/engine/configuration/EngineConfig";
import { NationStructureBehavior } from "@openfront/engine/execution/nation/NationStructureBehavior";
import { GameImpl } from "@openfront/engine/game/GameImpl";
import { Cell, Difficulty, PlayerType, TerrainType, UnitType } from "@openfront/engine-api/game/GameTypes";
import { log } from "@openfront/engine-lib/DetMath";
import { sigmoid, within } from "@openfront/engine-lib/Util";
import { PseudoRandom } from "@openfront/engine-lib/PseudoRandom";

const FAST_RAW = (process.env.OFSI_FAST ?? "1").trim();
const RAW = (process.env.OFSI_TICKS ?? (FAST_RAW === "" || FAST_RAW === "0" ? "0" : "1")).trim();   // DEFAUT : suit OFSI_FAST (actif par defaut, OFSI_FAST=0 = reference exacte) ; OFSI_TICKS=0 le desactive seul
export const TICKS_ALL = ["clusters", "attack", "mirv", "border"] as const;
const SEL = RAW === "" || RAW === "0" ? [] : RAW === "1" || RAW === "all" ? [...TICKS_ALL] : RAW.split(",").map((s) => s.trim()).filter(Boolean);
for (const k of SEL) if (!(TICKS_ALL as readonly string[]).includes(k)) throw new Error(`OFSI_TICKS : optimisation inconnue « ${k} » (connues : ${TICKS_ALL.join(",")})`);
const ON = new Set<string>(SEL);
export const ticksOn = (k: (typeof TICKS_ALL)[number]) => ON.has(k);
export const ticksList = () => [...ON];

/** Empreintes (sha256, 16 hex) de la SOURCE des methodes d'origine remplacees (Function.prototype.toString apres transpilation tsx) : une mise a jour
 *  du moteur qui change l'une d'elles fait echouer l'installation au lieu de garder silencieusement une copie perimee. Calculees sur le moteur epingle. */
export const ORIG = new Map<string, Function>();
export function srcHash(f: Function) { return createHash("sha256").update(f.toString().replace(/\r\n/g, "\n")).digest("hex").slice(0, 16); }
export const stats = { mirvSampleHit: 0, mirvSampleMiss: 0, ltbHit: 0, ltbMiss: 0, borderSkip: 0, borderDo: 0 };
/** TEST NEGATIF UNIQUEMENT (perf/ticks_replay_diff.sh INJECT=...) : divergence volontaire dans une surcharge ; jamais defini en usage normal. */
const BREAK = process.env.OFSI_TICKS_BREAK ?? ""; let breakCount = 0;
export const ticksInfo = () => ({ on: ticksList(), orig: Object.fromEntries([...ORIG].map(([k, f]) => [k, srcHash(f)])), stats: { ...stats } });

function replace(proto: any, cls: string, name: string, impl: Function) {
  const orig = proto[name];
  if (typeof orig !== "function") throw new Error(`OFSI_TICKS : methode du moteur introuvable ${cls}.${name}`);
  const h = srcHash(orig), want = PINNED[`${cls}.${name}`];
  if (h !== want && !process.env.OFSI_TICKS_ALLOW_SRC_DRIFT) throw new Error(`OFSI_TICKS : source de ${cls}.${name} differente du moteur epingle (${h} != ${want}) : copie a reverifier`);
  ORIG.set(`${cls}.${name}`, orig); proto[name] = impl;
}
/** Empreintes du moteur epingle db8bf7c (osi/scripts/ticks_check.mts --hashes). OFSI_TICKS_ALLOW_SRC_DRIFT=1 contourne le controle (diagnostic seulement). */
const PINNED: Record<string, string> = {
  "PlayerExecution.calculateClusters": "f310ca047aac42cc",
  "PlayerExecution.floodComponent": "4239dcd5a226305a",
  "EngineConfig.attackLogic": "0d58fa1cf0ff953e",
  "NationStructureBehavior.isMirvWorthSavingFor": "2c3fce10b60fb361",
  "GameImpl.conquer": "26d163a08b55da0c",
  "GameImpl.relinquish": "904702fd47275b44",
};
/** Fichiers du moteur dont du code (fonctions de module, non surchargeables) est COPIE ici : sha256 (16 hex) du fichier source epingle. */
export const PINNED_FILES: Record<string, string> = {
  "@openfront/engine/execution/PlayerExecution": "77ff79cff0298ee2",
  "@openfront/engine/configuration/EngineConfig": "576718d385ce38d0",
  "@openfront/engine/execution/nation/NationMIRVBehavior": "8f57ca2ba74c9039",
  "@openfront/engine/execution/nation/NationUtils": "23ede675f30dad90",
  "@openfront/engine-lib/Util": "a7f847217bbdea43",
  "@openfront/engine/game/GameImpl": "6fd657254012cfe6",
};
export function fileHash(spec: string) {
  // Distribution portable Windows (portable-windows/materialize.py) : les paquets du moteur sont remplaces par des « shims » `export * from "<chemin relatif>"` -> on suit le shim jusqu'au vrai fichier source
  // et on normalise les fins de ligne (CRLF/LF) : l'empreinte porte sur le CODE du moteur epingle, pas sur sa forme de distribution.
  let file = fileURLToPath(import.meta.resolve(spec)); let text = fs.readFileSync(file).toString("utf8").replace(/\r\n/g, "\n");
  for (let i = 0; i < 3; i++) { const m = /^export \* from "([^"]+)";\s*$/.exec(text); if (!m) break; file = path.resolve(path.dirname(file), m[1]); text = fs.readFileSync(file).toString("utf8").replace(/\r\n/g, "\n"); }
  return createHash("sha256").update(text).digest("hex").slice(0, 16);
}
function checkFiles(specs: string[]) {
  for (const s of specs) { const h = fileHash(s); if (h !== PINNED_FILES[s] && !process.env.OFSI_TICKS_ALLOW_SRC_DRIFT) throw new Error(`OFSI_TICKS : fichier moteur ${s} different du moteur epingle (${h} != ${PINNED_FILES[s]})`); }
}

// ---------------------------------------------------------------------------------------------------------------------------------------------
// Pile de travail reutilisee (remplace scratch.stack, un tableau JS que toutes les passes remettent a longueur 0 avant usage : contenu jamais relu).
let STK = new Int32Array(1 << 16);
function growStack(sp: number) { if (sp + 8 >= STK.length) { const t = new Int32Array(STK.length * 2); t.set(STK); STK = t; } }

/** Copie de PlayerExecution.calculateClusters + floodFillWithGen(diag=true, includeFn = « tuile de frontiere marquee borderGen », outBox).
 *  Meme ordre : forEach sur la frontiere (ordre d'insertion du TileSet), DFS LIFO, voisins 8 dans l'ordre de GameMapImpl.neighbors8
 *  (O-N, O, O-S, N, S, E-N, E, E-S), memes marques dans visited, memes boites [minX,minY,maxX,maxY]. */
function calculateClustersFast(this: any): { clusters: number[][]; boxes: Int32Array } {
  const borderTiles = this.player.borderTiles();
  if (borderTiles.size === 0) return { clusters: [], boxes: new Int32Array(0) };
  const state = this.traversalState();
  const visited: Uint32Array = state.visited;
  const borderGen = this.bumpGenerations(2);
  const currentGen = borderGen + 1;
  const dense: Uint32Array = borderTiles.dense, n0: number = borderTiles.denseLen;   // TileSet : valeurs en ordre d'insertion, trous = 0xffffffff
  if (!(dense instanceof Uint32Array) || typeof n0 !== "number") return ORIG.get("PlayerExecution.calculateClusters")!.call(this);
  for (let i = 0; i < n0; i++) { const v = dense[i]; if (v !== 0xffffffff) visited[v] = borderGen; }
  const map = this.map, w: number = map.width(), lastRowStart = (map.height() - 1) * w;
  const clusters: number[][] = [];
  let boxes = new Int32Array(64);
  let clusterIdx = 0;
  state.stack.length = 0;                                  // comme floodFillWithGen (le contenu de la pile partagee n'est jamais relu)
  for (let i = 0; i < n0; i++) {
    const startTile = dense[i];
    if (startTile === 0xffffffff || visited[startTile] === currentGen) continue;
    if (clusterIdx * 4 >= boxes.length) { const nb = new Int32Array(boxes.length * 2); nb.set(boxes); boxes = nb; }
    // floodFillWithGen(currentGen, visited, [startTile], true, includeFn, boxes, clusterIdx*4) ; includeFn(startTile) est vrai (marque borderGen)
    const result: number[] = [startTile];
    visited[startTile] = currentGen;
    let sx = startTile % w, sy = (startTile / w) | 0;
    let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
    if (sx < minX) minX = sx; if (sy < minY) minY = sy; if (sx > maxX) maxX = sx; if (sy > maxY) maxY = sy;
    let sp = 0; STK[sp++] = startTile;
    while (sp > 0) {
      const t = STK[--sp];
      growStack(sp);
      const x = t % w, hasN = t >= w, hasS = t < lastRowStart;
      let nb: number;
      if (x !== 0) {
        if (hasN) { nb = t - 1 - w; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; } }
        nb = t - 1; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; }
        if (hasS) { nb = t - 1 + w; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; } }
      }
      if (hasN) { nb = t - w; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; } }
      if (hasS) { nb = t + w; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; } }
      if (x !== w - 1) {
        if (hasN) { nb = t + 1 - w; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; } }
        nb = t + 1; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; }
        if (hasS) { nb = t + 1 + w; if (visited[nb] === borderGen) { visited[nb] = currentGen; result.push(nb); STK[sp++] = nb; const nx = nb % w, ny = (nb / w) | 0; if (nx < minX) minX = nx; if (ny < minY) minY = ny; if (nx > maxX) maxX = nx; if (ny > maxY) maxY = ny; } }
      }
    }
    const o = clusterIdx * 4; boxes[o] = minX; boxes[o + 1] = minY; boxes[o + 2] = maxX; boxes[o + 3] = maxY;
    if (BREAK === "clusters" && ++breakCount >= 200 && clusterIdx === 0) boxes[0] -= 1;   // TEST NEGATIF UNIQUEMENT : boite fausse (persistante)
    clusters.push(result);
    clusterIdx++;
  }
  return { clusters, boxes };
}

/** Copie de PlayerExecution.floodComponent avec seedSpan en ligne (memes poussees, meme ordre ; ownerID = state & 0xfff, fallout = bit 13 de state). */
function floodComponentFast(this: any, start: number, tGen: number, areaGen: number, tId: number, territoryFallout: boolean[]): number {
  const map = this.map, st: Uint16Array = map.state;
  if (!(st instanceof Uint16Array)) return ORIG.get("PlayerExecution.floodComponent")!.call(this, start, tGen, areaGen, tId, territoryFallout);
  const me: number = this.player.smallID();
  const w: number = map.width();
  const lastRow = (map.height() - 1) * w;
  const state = this.traversalState();
  const visited: Uint32Array = state.visited;
  state.stack.length = 0;
  let sp = 0; STK[sp++] = start;
  let metFallout = false;
  let size = 0;
  while (sp > 0) {
    const seed = STK[--sp];
    if (visited[seed] >= areaGen) continue;
    const rowStart = seed - (seed % w);
    const rowEnd = rowStart + w - 1;
    let l = seed;
    while (l > rowStart && visited[l - 1] < areaGen && (st[l - 1] & 0xfff) === me) l--;
    let r = seed;
    while (r < rowEnd && visited[r + 1] < areaGen && (st[r + 1] & 0xfff) === me) r++;
    for (let t = l; t <= r; t++) visited[t] = tGen;
    size += r - l + 1;
    if (!metFallout) metFallout = (l > rowStart && (st[l - 1] & 0x2000) !== 0) || (r < rowEnd && (st[r + 1] & 0x2000) !== 0);
    // seedSpan(l - w, r - w) puis seedSpan(l + w, r + w) : premiere tuile de chaque segment non marque de mes tuiles ; fallout des autres tuiles
    if (rowStart > 0) {
      let inRun = false, mf = false; const to = r - w;
      if (sp + (r - l + 2) >= STK.length) { const t2 = new Int32Array(Math.max(STK.length * 2, sp + r - l + 16)); t2.set(STK); STK = t2; }
      for (let t = l - w; t <= to; t++) {
        if (visited[t] < areaGen && (st[t] & 0xfff) === me) { if (!inRun) { STK[sp++] = t; inRun = true; } }
        else { inRun = false; if (!mf) mf = (st[t] & 0x2000) !== 0; }
      }
      metFallout = mf || metFallout;
    }
    if (rowStart < lastRow) {
      let inRun = false, mf = false; const to = r + w;
      if (sp + (r - l + 2) >= STK.length) { const t2 = new Int32Array(Math.max(STK.length * 2, sp + r - l + 16)); t2.set(STK); STK = t2; }
      for (let t = l + w; t <= to; t++) {
        if (visited[t] < areaGen && (st[t] & 0xfff) === me) { if (!inRun) { STK[sp++] = t; inRun = true; } }
        else { inRun = false; if (!mf) mf = (st[t] & 0x2000) !== 0; }
      }
      metFallout = mf || metFallout;
    }
  }
  territoryFallout[tId] = metFallout;
  return size;
}

// ---------------------------------------------------------------------------------------------------------------------------------------------
// (attack) EngineConfig.attackLogic : copie exacte (memes expressions, meme ordre d'evaluation flottante) ; largeTerritoryBonus memorisee.
const LARGE_TERRITORY_MIDPOINT = 300_000;
const LARGE_TERRITORY_STEEPNESS = 2.5;
const LARGE_ATTACKER_DEPTH = 0.7;
const LARGE_DEFENDER_DEPTH = 0.3;
const BOT_DEFENDER_LOSS_MULT = 0.7;
const TERRA_NULLIUS_COST_SCALE = 2000;
const TERRA_NULLIUS_MIN_COST = 5;
const TERRA_NULLIUS_MAX_COST = 100;
const ATTACKER_LOSS_BASE = 0.463;
const CHEAPEST_TROOP_RATIO = 0.6;
const ATTACKER_LOSS_PER_DENSITY = 0.0039;
const SPEED_COST_DIVISOR = 8.55;
const LARGE_ATTACKER_SPEED_DEPTH = 0.73;
/** Original (copie) : 1 - depth * sigmoid(log(numTiles), STEEPNESS, log(MIDPOINT)), avec les fonctions DetMath/Util du moteur. */
export function largeTerritoryBonusRef(numTiles: number, depth: number): number {
  return 1 - depth * sigmoid(log(numTiles), LARGE_TERRITORY_STEEPNESS, log(LARGE_TERRITORY_MIDPOINT));
}
/** Une table par profondeur (3 constantes), indexee par le nombre de tuiles (entier >= 0) ; NaN = pas encore calcule (une valeur NaN calculee serait
 *  simplement recalculee a chaque appel : meme resultat). Entree non entiere ou hors table : calcul direct. */
const LTB = new Map<number, Float64Array>();
const LTB_MAX = 1 << 24;
export function largeTerritoryBonusMemo(numTiles: number, depth: number): number {
  if (!(numTiles >= 0 && numTiles < LTB_MAX && (numTiles | 0) === numTiles)) return largeTerritoryBonusRef(numTiles, depth);
  let t = LTB.get(depth);
  if (t === undefined || numTiles >= t.length) {
    let n = t ? t.length : 1024; while (n <= numTiles) n *= 2;
    const nt = new Float64Array(n).fill(NaN); if (t) nt.set(t); t = nt; LTB.set(depth, t);
  }
  const v = t[numTiles];
  if (v === v) { stats.ltbHit++; return v; }
  stats.ltbMiss++;
  const v2 = largeTerritoryBonusRef(numTiles, depth);
  return (t[numTiles] = BREAK === "attack" && numTiles === 2000 ? v2 * (1 + 2 ** -40) : v2);   // TEST NEGATIF UNIQUEMENT : une valeur legerement fausse
}
function terrainAttackBase(terrain: any): { mag: number; tileCost: number } {
  switch (terrain) {
    case TerrainType.Plains: return { mag: 80, tileCost: 16.5 };
    case TerrainType.Highland: return { mag: 100, tileCost: 20 };
    case TerrainType.Mountain: return { mag: 120, tileCost: 25 };
    case TerrainType.Impassable: throw new Error(`impassable terrain cannot be attacked`);
    default: throw new Error(`terrain type ${terrain} not supported`);
  }
}
function attackLogicFast(this: any, input: any): any {
  const { attackTroops, attacker, defender } = input;
  let { mag, tileCost } = terrainAttackBase(input.terrain);
  if (defender !== null && input.defenderHasDefensePost) {
    mag *= this.defensePostDefenseBonus();
    tileCost *= this.defensePostSpeedBonus();
  }
  if (input.falloutRatio !== null) {
    const fallout = this.falloutDefenseModifier(input.falloutRatio);
    mag *= fallout;
    tileCost *= fallout;
  }
  if (defender === null) {
    const tickBudget = input.borderSize * 2;
    return {
      attackerTroopLoss: mag / (attacker.type === PlayerType.Bot ? 10 : 5),
      defenderTroopLoss: 0,
      tickFraction: within((TERRA_NULLIUS_COST_SCALE * tileCost) / attackTroops, TERRA_NULLIUS_MIN_COST, TERRA_NULLIUS_MAX_COST) / tickBudget,
    };
  }
  if (defender.isDisconnectedTeammate) {
    mag = 0;
  }
  if ((attacker.type === PlayerType.Human || attacker.type === PlayerType.Nation) && defender.type === PlayerType.Bot) {
    mag *= BOT_DEFENDER_LOSS_MULT;
  }
  const largeAttackerBonus = largeTerritoryBonusMemo(attacker.numTiles, LARGE_ATTACKER_DEPTH);
  const largeDefenderBonus = largeTerritoryBonusMemo(defender.numTiles, LARGE_DEFENDER_DEPTH);
  const traitorLossMod = defender.isTraitor ? this.traitorDefenseDebuff() : 1;
  const traitorCostMod = defender.isTraitor ? this.traitorSpeedDebuff() : 1;
  const defenderTroopLoss = defender.troops / defender.numTiles;
  const troopRatio = defender.troops / attackTroops;
  const attackerTroopLoss =
    mag * traitorLossMod * within(troopRatio, CHEAPEST_TROOP_RATIO, 2) *
    (ATTACKER_LOSS_BASE * largeAttackerBonus * largeDefenderBonus + ATTACKER_LOSS_PER_DENSITY * defenderTroopLoss);
  const speedCost = (within(troopRatio, 0.82, 7.5) * within(troopRatio / 20, 1, 50)) / SPEED_COST_DIVISOR;
  const largeAttackerSpeedBonus = largeTerritoryBonusMemo(attacker.numTiles, LARGE_ATTACKER_SPEED_DEPTH);
  return {
    attackerTroopLoss,
    defenderTroopLoss,
    tickFraction: (speedCost * tileCost * largeAttackerSpeedBonus * largeDefenderBonus * traitorCostMod) / input.borderSize,
  };
}

// ---------------------------------------------------------------------------------------------------------------------------------------------
// (mirv) copie de NationMIRVBehavior.isMirvWorthSavingFor / validMirvTargets / mirvGetsThrough / mirvLeakShare et NationUtils.randTerritoryTileArray /
// randTerritoryTile / borderBoundingBox, avec echantillons partages entre nations (cle exacte) et boite englobante en boucle directe.
const MIN_MIRV_LEAK_SHARE: Record<string, number> = { [Difficulty.Easy]: 0, [Difficulty.Medium]: 0.1, [Difficulty.Hard]: 0.2, [Difficulty.Impossible]: 0.25 };
const MIRV_MAX_WARHEADS = 350;
const LAND_TILES_PER_MIRV_WARHEAD = 2000;
const MIRV_COVERAGE_SAMPLES = 40;
type Box = { min: any; max: any };
/** calculateBoundingBox(gm, TileSet) : memes min/max entiers (x = ref % w, y = (ref / w) | 0, comme GameMapImpl.x/y), memes Cell en sortie. */
export function borderBoxDirect(mg: any, player: any): Box {
  const bt = player.borderTiles(), dense: Uint32Array = bt.dense, n: number = bt.denseLen;
  if (!(dense instanceof Uint32Array) || typeof n !== "number") throw new Error("OFSI_TICKS mirv : TileSet inattendu");
  const w: number = mg.width();
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (let i = 0; i < n; i++) {
    const t = dense[i]; if (t === 0xffffffff) continue;
    const x = t % w, y = (t / w) | 0;
    if (x < minX) minX = x; if (y < minY) minY = y; if (x > maxX) maxX = x; if (y > maxY) maxY = y;
  }
  return { min: new Cell(minX, minY), max: new Cell(maxX, maxY) };
}
const BOX = new WeakMap<object, { tileVersion: number; box: Box }>();
function borderBoundingBoxFast(mg: any, player: any): Box {
  const tileVersion = player.tileChangeVersion();
  const c = BOX.get(player);
  if (c?.tileVersion === tileVersion) return c.box;
  const box = borderBoxDirect(mg, player);
  BOX.set(player, { tileVersion, box });
  return box;
}
function randTerritoryTileCopy(random: any, mg: any, p: any, boundingBox: Box): number | null {
  for (let i = 0; i < 100; i++) {
    const randX = random.nextInt(boundingBox.min.x, boundingBox.max.x);
    const randY = random.nextInt(boundingBox.min.y, boundingBox.max.y);
    if (!mg.isOnMap(new Cell(randX, randY))) continue;
    const randTile = mg.ref(randX, randY);
    if (mg.owner(randTile) === p) return randTile;
  }
  if (p.numTilesOwned() > 0 && p.numTilesOwned() <= 100) return random.randElement(Array.from(p.tiles()));
  return null;
}
/** Echantillons de mirvLeakShare : PseudoRandom(ticks*1024 + smallID) puis randTerritoryTileArray(random, game, target, 40). Ne lisent que le tick, la
 *  boite de la frontiere de la cible, la propriete des tuiles (owner(t) === cible) et numTilesOwned : tout est fonction du territoire de la cible, couvert
 *  par tileChangeVersion (incremente a CHAQUE changement de proprietaire d'une de ses tuiles : GameImpl.conquer/relinquish, seuls chemins hors restauration
 *  de snapshot, qui cree de nouveaux objets joueur). Le PRNG local ne sert qu'a ces echantillons. La liste memorisee n'est jamais modifiee (lecture seule). */
const SAMPLES = new WeakMap<object, { tick: number; ver: number; samples: number[] }>();
function mirvSamples(game: any, target: any): number[] {
  const tick = game.ticks(), ver = target.tileChangeVersion();
  const c = SAMPLES.get(target);
  if (c !== undefined && c.tick === tick && c.ver === ver) { stats.mirvSampleHit++; return c.samples; }
  stats.mirvSampleMiss++;
  const random = new PseudoRandom(tick * 1024 + target.smallID());
  const boundingBox = borderBoundingBoxFast(game, target);
  const samples: number[] = [];
  for (let i = 0; i < MIRV_COVERAGE_SAMPLES; i++) { const t = randTerritoryTileCopy(random, game, target, boundingBox); if (t !== null) samples.push(t); }
  SAMPLES.set(target, { tick, ver, samples });
  return samples;
}
export function mirvLeakShareFast(game: any, attacker: any, target: any): number {
  const warheads = Math.min(MIRV_MAX_WARHEADS, Math.max(1, target.numTilesOwned() / LAND_TILES_PER_MIRV_WARHEAD));
  const samples = mirvSamples(game, target);
  if (samples.length === 0) return 1;
  const config = game.config();
  const warheadsPerSample = warheads / samples.length;
  const warheadsInRange = new Map<any, number>();
  let coveredSamples = 0;
  for (const tile of samples) {
    let covered = false;
    for (const { unit: sam, distSquared } of game.nearbyUnits(tile, config.maxSamRange(), UnitType.SAMLauncher)) {
      const owner = sam.owner();
      if (owner === attacker || owner.isFriendly(attacker)) continue;
      if (distSquared > config.samRange(sam.level()) ** 2) continue;
      warheadsInRange.set(sam, (warheadsInRange.get(sam) ?? 0) + warheadsPerSample);
      covered = true;
    }
    if (covered) coveredSamples++;
  }
  let shots = 0;
  warheadsInRange.forEach((inRange, sam) => { shots += Math.min(sam.level(), inRange); });
  const intercepted = Math.min(coveredSamples * warheadsPerSample, shots);
  return 1 - intercepted / warheads;
}
function mirvGetsThroughFast(game: any, attacker: any, target: any): boolean {
  const minLeakShare = MIN_MIRV_LEAK_SHARE[game.config().gameConfig().difficulty];
  return minLeakShare === 0 || mirvLeakShareFast(game, attacker, target) >= minLeakShare;
}
export function isMirvWorthSavingForFast(game: any, player: any): boolean {
  let landLeader: any = null;
  let cityLeader: any = null;
  const targets = game.players().filter((p: any) => p !== player && p.isPlayer() && p.type() !== PlayerType.Bot && !player.isOnSameTeam(p));
  for (const p of targets) {
    if (landLeader === null || p.numTilesOwned() > landLeader.numTilesOwned()) landLeader = p;
    if (cityLeader === null || p.unitCount(UnitType.City) > cityLeader.unitCount(UnitType.City)) cityLeader = p;
  }
  if (landLeader !== null && mirvGetsThroughFast(game, player, landLeader)) return true;
  return cityLeader !== null && cityLeader !== landLeader && mirvGetsThroughFast(game, player, cityLeader);
}
/** NationStructureBehavior.isMirvWorthSavingFor (methode, memoire par tick) : copie, appelant la version ci-dessus. */
function isMirvWorthSavingForMethodFast(this: any): boolean {
  const tick = this.game.ticks();
  if (this.mirvWorthSavingMemo?.tick !== tick) {
    let worth = isMirvWorthSavingForFast(this.game, this.player);
    if (BREAK === "mirv" && ++breakCount >= 50) worth = !worth;   // TEST NEGATIF UNIQUEMENT (persistant)
    this.mirvWorthSavingMemo = { tick, worth };
  }
  return this.mirvWorthSavingMemo.worth;
}

// ---------------------------------------------------------------------------------------------------------------------------------------------
// (border) GameImpl.conquer / GameImpl.relinquish : copies exactes, sauf updateBorders(tile) dont les appels SANS EFFET sur les voisins sont omis.
// Invariant I (moteur) : pour toute tuile possedee t, t ∈ owner(t)._borderTiles <=> isBorder(t). Il est etabli par updateBorders apres CHAQUE
// changement de proprietaire (conquer/relinquish sont les seuls chemins de jeu qui modifient ownerID ; la restauration de snapshot restaure ensemble la carte
// et les ensembles), et isBorder(n) ne depend que des proprietaires de n et de ses 4 voisins. Pour un voisin n de la tuile changee (proprietaire de n
// inchange), l'appartenance AVANT = isBorder(n) AVANT le changement ; si isBorder(n) APRES est identique, l'appel d'origine est add(present) ou
// delete(absent) : sondage sans effet (ni ordre, ni tombe, ni compactage). Seuls ces appels sont omis ; la tuile elle-meme passe toujours par
// updateBorderStatus (cas conquer d'une tuile deja a soi : delete puis add, ordre deplace, conserve). L'invariant est verifie par ticks_check.mts.
const NB4 = [0, 0, 0, 0];
const PREV = new Uint8Array(4);
function updateNeighborsAfter(game: any, map: any, k: number): void {
  for (let i = 0; i < k; i++) {
    const n = NB4[i];
    if (!map.hasOwner(n)) continue;                                  // updateBorderStatus : sans proprietaire -> rien
    const b = map.isBorder(n);
    if ((b ? 1 : 0) === PREV[i]) { stats.borderSkip++; continue; }   // add(present) / delete(absent) : sans effet
    stats.borderDo++;
    if (BREAK === "border" && stats.borderDo === 5000) continue;   // TEST NEGATIF UNIQUEMENT : une mise a jour reelle omise
    const owner = game.owner(n);
    if (b) owner._borderTiles.add(n); else owner._borderTiles.delete(n);
  }
}
function conquerFast(this: any, owner: any, tile: number): void {
  if (!this.isLand(tile)) throw Error(`cannot conquer water`);
  if (this.isImpassable(tile)) throw Error(`cannot conquer impassable terrain`);
  const map = this._map;
  const k = map.neighbors4(tile, NB4);
  for (let i = 0; i < k; i++) PREV[i] = map.isBorder(NB4[i]) ? 1 : 0;   // lecture seule, avant tout changement
  const previousOwner = this.owner(tile);
  if (previousOwner.isPlayer()) {
    previousOwner._lastTileChange = this._ticks;
    previousOwner._tileChangeVersion++;
    previousOwner._tiles.delete(tile);
    previousOwner._borderTiles.delete(tile);
  }
  this._territoryVersion++;
  map.setOwnerID(tile, owner.smallID());
  owner._tiles.add(tile);
  owner._lastTileChange = this._ticks;
  owner._tileChangeVersion++;
  this.updateBorderStatus(tile);                                    // updateBorders(tile) : la tuile, puis ses voisins dans l'ordre de neighbors4
  updateNeighborsAfter(this, map, k);
  map.setFallout(tile, false);
  this.recordTileUpdate(tile);
}
function relinquishFast(this: any, tile: number): void {
  if (!this.hasOwner(tile)) throw new Error(`Cannot relinquish tile because it is unowned`);
  if (this.isWater(tile)) throw new Error("Cannot relinquish water");
  const map = this._map;
  const k = map.neighbors4(tile, NB4);
  for (let i = 0; i < k; i++) PREV[i] = map.isBorder(NB4[i]) ? 1 : 0;
  const previousOwner = this.owner(tile);
  previousOwner._lastTileChange = this._ticks;
  previousOwner._tileChangeVersion++;
  previousOwner._tiles.delete(tile);
  previousOwner._borderTiles.delete(tile);
  this._territoryVersion++;
  map.setOwnerID(tile, 0);
  this.updateBorderStatus(tile);
  updateNeighborsAfter(this, map, k);
  this.recordTileUpdate(tile);
}

let installed = false;
export function installTicks(): void {
  if (installed || ON.size === 0) return;
  installed = true;
  if (ON.has("clusters")) {
    checkFiles(["@openfront/engine/execution/PlayerExecution"]);
    replace(PlayerExecution.prototype, "PlayerExecution", "calculateClusters", calculateClustersFast);
    replace(PlayerExecution.prototype, "PlayerExecution", "floodComponent", floodComponentFast);
  }
  if (ON.has("attack")) {
    checkFiles(["@openfront/engine/configuration/EngineConfig"]);
    replace(EngineConfig.prototype, "EngineConfig", "attackLogic", attackLogicFast);
  }
  if (ON.has("mirv")) {
    checkFiles(["@openfront/engine/execution/nation/NationMIRVBehavior", "@openfront/engine/execution/nation/NationUtils", "@openfront/engine-lib/Util"]);
    replace(NationStructureBehavior.prototype, "NationStructureBehavior", "isMirvWorthSavingFor", isMirvWorthSavingForMethodFast);
  }
  if (ON.has("border")) {
    checkFiles(["@openfront/engine/game/GameImpl"]);
    replace(GameImpl.prototype, "GameImpl", "conquer", conquerFast);
    replace(GameImpl.prototype, "GameImpl", "relinquish", relinquishFast);
  }
}
