// Environnement headless OpenFront : reset / step / snapshot / restore / result.
// Construit sur le moteur officiel épinglé (GameRunner). Aucune réécriture du moteur.
import { Difficulty, GameMapSize, GameMapType, GameMode, GameType } from "@openfront/engine-api/game/GameTypes";
import { GameUpdateType, HashUpdate } from "@openfront/engine-api/game/GameUpdates";
import type { GameConfig, GameStartInfo, StampedIntent } from "@openfront/engine-api/Schemas";
import { loadMapFiles } from "@openfront/shared/GameMapLoader";
import { createGameRunner, createGameRunnerFromSnapshot, GameRunner } from "@openfront/engine/GameRunner";
import path from "path";
import { NodeGameMapLoader } from "../tests/perf/fullgame/NodeGameMapLoader";

const MAPS_DIR = path.resolve(process.cwd(), "resources/maps");

const MAP_CACHE = new Map<string, any>(); // fichiers de carte lus une fois par processus (copie PRIVEE remise a chaque partie : voir freshFiles)

/** CORRECTIF (decouvert pendant STR-060 perf, sonde osi/scripts/probe_mapcache.mts) : le moteur « prend possession » des MapFiles (TerrainMapLoader.loadTerrainMap : « the maps keep
 *  the bins as their terrain and compact maps scale the manifest in place. Pass files nothing else reads »). Reutiliser le MEME objet entre parties d'un meme demon (Session reutilisee)
 *  divisait par 2 les coordonnees des nations Compact a CHAQUE reset (Europe Compact : [317,390] -> [158,195] -> [79,97]) et faisait fuir dans la partie suivante le terrain modifie
 *  (bombes : eau, rivages). Chaque partie recoit donc une copie neuve (manifeste + binaires), comme un demon neuf.
 *  OFSI_MAPCACHE_LEGACY=1 restaure l'ancien comportement (reproduction d'anciens resultats uniquement). */
export function freshFiles(mf: any) {
  if (process.env.OFSI_MAPCACHE_LEGACY === "1") return mf;
  return { ...mf, manifest: structuredClone(mf.manifest), mapBin: mf.mapBin?.slice(), map4xBin: mf.map4xBin?.slice(), map16xBin: mf.map16xBin?.slice() };
}

export interface ResetOptions {
  map: string;            // clé GameMapType, ex. "World"
  seed: string;           // 8-10 alphanum (GAME_ID_REGEX)
  agents: number;         // joueurs pilotés de l'extérieur
  bots?: number;          // defaut : 400 (100 si compact) avec profile="public_ffa" (valeurs de MapPlaylist.ts du moteur officiel)
  /** "public_ffa" : reproduit la configuration d'un lobby FFA PUBLIC officiel (MapPlaylist.rollConfig) : 400 bots (100 compact), overtime, immunite d'apparition 5 s. */
  profile?: "public_ffa";
  compact?: boolean;      // GameMapSize.Compact (cartes reduites, 100 bots)
  overtime?: boolean;
  nations?: "default" | "disabled" | number;
  difficulty?: keyof typeof Difficulty;
  /** SCENARIOS DE TEST UNIQUEMENT (ex. infiniteGold, instantBuild). Interdit pour l'entrainement et l'evaluation. */
  overrides?: Record<string, unknown>;
}

export const agentId = (i: number) => `agentAA${String(i).padStart(2, "0")}`; // 8 car.

export class OFEnv {
  runner!: GameRunner;
  gameStart!: GameStartInfo;
  turn = 0;
  lastHash: HashUpdate | undefined;
  error: string | undefined;
  private mapFiles!: Awaited<ReturnType<typeof loadMapFiles>>;

  private cb = (gu: any) => {
    if ("errMsg" in gu) { this.error = `${gu.errMsg}\n${gu.stack ?? ""}`; return; }
    const hs = gu.updates[GameUpdateType.Hash] as HashUpdate[];
    if (hs.length) this.lastHash = hs[hs.length - 1];
  };

  async reset(o: ResetOptions) {
    console.debug = () => {};
    const mapType = GameMapType[o.map as keyof typeof GameMapType];
    if (!mapType) throw new Error(`carte inconnue: ${o.map}`);
    const config: GameConfig = {
      gameMap: mapType, gameMapSize: o.compact ? GameMapSize.Compact : GameMapSize.Normal, gameMode: GameMode.FFA,
      gameType: GameType.Public, difficulty: Difficulty[o.difficulty ?? "Medium"],
      nations: o.nations ?? "default", donateGold: true, donateTroops: true,
      bots: o.bots ?? (o.profile === "public_ffa" ? (o.compact ? 100 : 400) : 0), infiniteGold: false, infiniteTroops: false, instantBuild: false, randomSpawn: false,
    } as GameConfig;
    if (o.profile === "public_ffa") Object.assign(config, { overtime: { enabled: true }, spawnImmunityDuration: 5 * 10, disableClanTags: true });
    if (o.overtime !== undefined) (config as any).overtime = { enabled: !!o.overtime };
    if (o.overrides) Object.assign(config, o.overrides);
    this.gameStart = {
      gameID: o.seed, lobbyCreatedAt: 0, config,
      players: Array.from({ length: o.agents }, (_, i) => ({ clientID: agentId(i), username: `Agent${i}` })),
    } as GameStartInfo;
    const key = `${config.gameMap}|${config.gameMapSize}`;
    let mf = MAP_CACHE.get(key);
    if (!mf) { mf = await loadMapFiles(new NodeGameMapLoader(MAPS_DIR), config.gameMap, config.gameMapSize); MAP_CACHE.set(key, mf); }
    this.mapFiles = mf;
    this.runner = await createGameRunner(this.gameStart, undefined, freshFiles(this.mapFiles), this.cb);
    this.turn = 0; this.error = undefined; this.lastHash = undefined;
  }

  get game() { return this.runner.game; }
  get tick() { return this.game.ticks(); }

  /** Avance d'un tick avec les intents donnés (stampés par clientID). */
  stepTick(intents: Omit<StampedIntent, never>[] = []): boolean {
    this.runner.addTurn({ turnNumber: this.turn++, intents: intents as StampedIntent[] });
    return this.runner.executeNextTick() && this.error === undefined;
  }

  snapshot(): Uint8Array { return this.runner.snapshot("osi"); }

  async restore(snap: Uint8Array) {
    this.error = undefined; this.lastHash = undefined;
    this.runner = await createGameRunnerFromSnapshot(this.gameStart, snap, undefined, freshFiles(this.mapFiles), this.cb);
    this.turn = this.game.ticks(); // « le premier tour ajouté est le tour du tick du snapshot »
  }
}
