// VOIE RAPIDE « view » (OFSI_FAST contient "view") : neutralise, DEPUIS L'ADAPTATEUR, les calculs de PRESENTATION que le moteur officiel fait a chaque tick
// pour un client graphique et que l'adaptateur headless ne lit jamais. Le moteur n'est PAS modifie sur disque : on remplace, au chargement du demon,
// quelques methodes sur les prototypes de ses classes (GameRunner, GameImpl, PlayerImpl). Defaut : DESACTIVE (OFSI_FAST vide ou sans "view").
//
// Ce qui est neutralise (verifie au code du moteur epingle ; aucune de ces valeurs n'est relue par la simulation, le PRNG ou le hash) :
//   1. PlayerImpl.toUpdate : construit le PlayerUpdate complet de CHAQUE joueur a CHAQUE tick (GameImpl.executeNextTick), le compare au precedent
//      (lastSentUpdate) et remplit les quads de stats/attaques pour le client. lastSentUpdate n'est lu QUE par toUpdate lui-meme (grep du moteur) ;
//      les methodes appelees (targets(), outgoingEmojis(), incomingAttacks(), alliances(), stats().getPlayerStats...) sont des lectures sans effet.
//   2. GameRunner.sendUpdates : placeName/placeSpawnName (NameBoxCalculator, boite de nom de chaque joueur tous les 30 ticks : lecture seule + tampons
//      de travail du module), empaquetage des tuiles/joueurs/attaques/unites/trajectoires pour le fil principal. On transmet au callback de
//      l'adaptateur les MEMES `updates` (dont GameUpdateType.Hash, seul champ lu par env.mts) et le meme tick ; les tampons a vider le sont toujours
//      (ou ne sont plus remplis : voir 3-4), donc rien ne grossit.
//   3. GameImpl.recordTileUpdate : journal (tuile, etat) pour le rendu, vide a chaque tick par executeNextTick (tileUpdatePairs.length = 0) ; lecture seule de la carte.
//   4. GameImpl.recordMotionPlan + GameImpl.maybeAddUnitUpdate : trajectoires et UnitUpdate de deplacement pour le rendu. motionPlanRecords n'est lu que par
//      drainPackedMotionPlans (rendu) ; planDrivenUnitIds est SERIALISE dans le snapshot, il reste donc tenu a jour a l'identique. onUnitMoved garde
//      updateUnitTile (simulation : grille d'unites).
// Les autres mises a jour (evenements : Hash, Win, alliances, unites creees/detruites via touch()...) sont CONSERVEES telles quelles.
// Incompatible avec la commande "viewer" (elle lit packedTileUpdates) : le demon la refuse quand "view" est actif.
// Preuve d'identite : perf/diff_engine.py (hash moteur, state2, candidats, observation, recompense, fin, et empreinte du SNAPSHOT complet du moteur a chaque decision).
import { GameRunner } from "@openfront/engine/GameRunner";
import { GameImpl } from "@openfront/engine/game/GameImpl";
import { PlayerImpl } from "@openfront/engine/game/PlayerImpl";

let installed = false;
const EMPTY_TILES = new Uint32Array(0);

export function installViewless(): void {
  if (installed) return;
  installed = true;
  const PP = PlayerImpl.prototype as any, GP = GameImpl.prototype as any, RP = GameRunner.prototype as any;
  for (const [proto, name] of [[PP, "toUpdate"], [GP, "recordTileUpdate"], [GP, "recordMotionPlan"], [GP, "maybeAddUnitUpdate"], [GP, "drainNukeImpacts"], [RP, "sendUpdates"]] as const)
    if (typeof proto[name] !== "function") throw new Error(`OFSI_FAST=view : methode du moteur introuvable ${name} (moteur different ? desactiver "view")`);

  PP.toUpdate = function (): null { return null; };
  GP.recordTileUpdate = function (): void {};
  // planDrivenUnitIds fait partie du SNAPSHOT du moteur (GameImpl.snapshotState) : on le tient a jour exactement comme l'original (copie de son switch) ;
  // seul l'enregistrement de la trajectoire pour le rendu (motionPlanRecords) est supprime.
  const BREAK = process.env.OFSI_VIEWLESS_BREAK === "plandriven";   // TEST NEGATIF UNIQUEMENT : omet planDrivenUnitIds -> le harnais (--snaphash) doit diverger
  GP.recordMotionPlan = function (this: any, record: any): void {
    if (BREAK) return;
    switch (record.kind) {
      case "grid": this.planDrivenUnitIds.add(record.unitId); break;
      case "train": this.planDrivenUnitIds.add(record.engineUnitId); for (const unitId of record.carUnitIds) this.planDrivenUnitIds.add(unitId); break;
    }
  };
  GP.maybeAddUnitUpdate = function (): void {};
  RP.sendUpdates = function (this: any, updates: any, _wasInSpawnPhase: boolean, tickExecutionDuration: number, pendingTurns: number): void {
    this.game.drainNukeImpacts();                          // file des impacts (rendu) : videe comme dans l'original, sinon elle grossit
    this.callBack({ tick: this.game.ticks(), packedTileUpdates: EMPTY_TILES, updates, tickExecutionDuration, pendingTurns });
  };
}
