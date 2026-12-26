// Entree de demon E2 / STR-088 (OPT-IN) : installe l'instrumentation nucleaire en LECTURE SEULE (adapter/nukeevents.mts) PUIS charge le demon standard INCHANGE (daemon.mts).
// Utilisation : OFSI_DAEMON=osi/daemon_e2.mts (ou chemin absolu vers une copie, voir perf/e2_overlay.sh) + OFSI_NUKE_EVENTS_DIR=<dossier>.
// Sans OFSI_NUKE_EVENTS_DIR, rien n'est installe : comportement identique a osi/daemon.mts (meme protocole, memes commandes).
import { installNukeEvents } from "./nukeevents.mts";
installNukeEvents();
await import("./daemon.mts");
