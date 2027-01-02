// Verifie, sur la CLASSE REELLE du moteur, que la semantique de champs de classe attendue est appliquee (tsconfig.base.json : useDefineForClassFields=false).
// NationNukeBehavior ecrit `private atomBombPerceivedCost = this.cost(...)` avec `private game` en parametre de constructeur : correct SEULEMENT si les proprietes de parametres
// sont assignees AVANT les initialiseurs de champs. Sans la tsconfig du moteur (copie partielle, chemin/heritage introuvable, Windows), tsx applique la semantique ES2022 et le moteur plante
// dans NationNukeBehavior.<instance_members_initializer> pendant les parties. (Un sonde locale hors de `include` de la tsconfig serait trompeuse : on teste la vraie classe.)
import { NationNukeBehavior } from "@openfront/engine/execution/nation/NationNukeBehavior";
let ok = true; let detail = "";
try {
  const game: any = { unitInfo: () => ({ cost: () => 0n }), config: () => ({}) };
  new (NationNukeBehavior as any)({}, game, {}, {}, {});
} catch (e: any) { ok = false; detail = String(e?.message ?? e).slice(0, 200); }
if (!ok) {
  process.stderr.write(`OFSI : semantique des champs de classe INCORRECTE (${detail}). tsconfig du moteur non appliquee : definir TSX_TSCONFIG_PATH=<moteur>/tsconfig.json (useDefineForClassFields=false dans tsconfig.base.json).\n`);
  process.stdout.write(JSON.stringify({ id: 0, ok: false, error: "tsconfig du moteur non appliquee (useDefineForClassFields) : le moteur planterait dans NationNukeBehavior" }) + "\n");
  process.exit(3);
}
