// Inventaire des cartes OFFICIELLES du moteur epingle : metadonnees (Maps.gen.ts) + dimensions reelles (manifest.json). Sortie JSON sur stdout.
import { maps, GameMapType } from "./packages/engine-api/src/game/Maps.gen.ts";
import fs from "node:fs";
const out: any[] = [];
for (const m of maps as any[]) {
  const dir = `resources/maps/${String(m.id).toLowerCase()}`; let w = 0, h = 0, land = 0;
  try { const mf = JSON.parse(fs.readFileSync(`${dir}/manifest.json`, "utf8")); w = mf.map?.width ?? 0; h = mf.map?.height ?? 0; land = mf.map?.num_land_tiles ?? 0; } catch {}
  out.push({ id: m.id, type: m.type, categories: m.categories, featuredRank: m.featuredRank ?? null, hidden: !!m.hidden, forcedModifiers: m.forcedModifiers ?? [], defaultNationCount: m.defaultNationCount, width: w, height: h, landTiles: land, tiles: w * h });
}
console.log(JSON.stringify(out));
