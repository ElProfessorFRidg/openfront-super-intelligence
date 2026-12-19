// Sonde (lecture seule) : loadTerrainMap « prend possession » des MapFiles (cf. commentaire du moteur) ; reutiliser le meme objet entre parties
// (ancien MAP_CACHE de env.mts) divise les coordonnees des nations Compact par 2 a CHAQUE reset. Usage : node --import tsx osi/scripts/probe_mapcache.mts
import { loadMapFiles } from "@openfront/shared/GameMapLoader";
import { loadTerrainMap } from "@openfront/engine-lib/game/TerrainMapLoader";
import { GameMapSize, GameMapType } from "@openfront/engine-api/game/GameTypes";
import path from "path";
import { NodeGameMapLoader } from "../../tests/perf/fullgame/NodeGameMapLoader";
const mf: any = await loadMapFiles(new NodeGameMapLoader(path.resolve("resources/maps")), GameMapType[(process.argv[2] ?? "Europe") as keyof typeof GameMapType], GameMapSize.Compact);
for (let i = 0; i < 3; i++) { const t = await loadTerrainMap(mf); console.log("reset", i, "nation0", JSON.stringify(t.nations[0]?.coordinates), "terrain partage avec le cache :", (t.gameMap as any).terrain === mf.map4xBin); }
