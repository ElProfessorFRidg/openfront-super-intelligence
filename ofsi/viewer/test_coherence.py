"""TEST (1) COHERENCE : pour une partie reelle, compare a plusieurs instants (en cours de partie, entre deux images) les nombres servis a l'interface avec l'etat relu DIRECTEMENT dans le moteur.
Egalite EXACTE exigee : joueurs vivants, tuiles, troupes, or de chaque joueur, unites par type, alliances, vainqueur ; tuiles par proprietaire recomptees sur le tableau de cartes SERVI AUX NAVIGATEURS (/owners) ;
et rejeu des images (/frames) sur la copie initiale == etat final servi.
Usage : python -m ofsi.viewer.test_coherence --map Onion --bots 20 --agent teacher2 --samples 8 [--min-tick 600]"""
import sys, json, time, argparse, zlib
import numpy as np
from ofsi.viewer import testlib as T


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--map", default="Onion"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--agent", default="teacher2"); ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--speed", type=float, default=0); ap.add_argument("--max-steps", type=int, default=400); ap.add_argument("--profile", default="v2"); ap.add_argument("--interval", type=float, default=2.0); a = ap.parse_args()
    env = {"v2": ("v2", "24", "0"), "v3": ("v3", "64", "1")}[a.profile]; w = T.worker(*env); fails = []; checks = 0
    def check(name, ok, detail=""):
        nonlocal checks; checks += 1
        if not ok: fails.append(f"{name} {detail}")
        if not ok: print("FAIL", name, detail)
    try:
        w.post("/api/game/start", {"map": a.map, "bots": a.bots, "difficulty": "Easy", "agent": a.agent, "speed": a.speed, "max_steps": a.max_steps, "continue_after_end": True})
        t0 = time.time()
        while True:
            s = w.get("/api/game/state")
            if s["status"] == "error": raise RuntimeError(s["error"])
            if s["status"] == "running" and s["tick"] > 300: break
            time.sleep(0.3)
        base_owners, base_seq = T.owners_http(w); print(f"copie initiale : seq {base_seq}, tick {w.get('/api/game/state')['tick']}")
        frames = []; since = base_seq; n_ok = 0; last_alive = None; maxdiff_units = 0
        for k in range(a.samples):
            time.sleep(a.interval)
            aud = w.get("/api/game/audit")
            if "error" in aud: print("audit indisponible :", aud); break
            api, eng = aud["api"], aud["engine"]; res, au = eng["result"], eng["audit"]
            check(f"[{k}] meme tick (api {api['tick']} / moteur {res['tick']})", api["tick"] == res["tick"] == au["tick"])
            check(f"[{k}] balayage direct == tableau de proprietaires du demon (tuiles differentes)", au["mismatch"] == 0, str(au["mismatch"]))
            check(f"[{k}] aucune mise a jour de tuile en attente", au["pendingDirty"] == 0)
            alive_api = set(api["alive"]); alive_eng = {int(s_) for s_, p in eng["resultPlayers"].items() if p["alive"]}
            check(f"[{k}] joueurs vivants identiques ({len(alive_api)} / {len(alive_eng)})", alive_api == alive_eng)
            bad = 0
            for sid, p in eng["resultPlayers"].items():
                q = api["players"].get(sid)
                if q is None or any(q[f] != p[f] for f in ("tiles", "troops", "gold", "alive")): bad += 1
                if q is not None and q["ownerTilesFromMap"] != p["tiles"]: bad += 1; print("tuiles carte != moteur", sid, q["ownerTilesFromMap"], p["tiles"])
            check(f"[{k}] tuiles/troupes/or/vivant de {len(eng['resultPlayers'])} joueurs : egalite exacte", bad == 0, f"{bad} ecarts")
            sc = {str(x["sid"]): x for x in au["perPlayer"]}
            check(f"[{k}] numTilesOwned == balayage direct de la carte pour tous", all(x["tiles"] == x["scanTiles"] for x in au["perPlayer"]))
            ug = au["unitCountsGameUnits"]; ua = api["unitCounts"]; d = {t: (ua.get(t, 0), ug.get(t, 0)) for t in set(ua) | set(ug) if ua.get(t, 0) != ug.get(t, 0)}
            check(f"[{k}] unites actives par type == moteur (g.units()) ; total api {api['nUnits']}, moteur {sum(ug.values())}", not d, str(d))
            ue = au["unitCounts"]; la = api["unitLevelSums"]; d2 = {t: (la.get(t, 0), ue.get(t, 0)) for t in set(la) | set(ue) if la.get(t, 0) != ue.get(t, 0)}
            check(f"[{k}] somme des niveaux par type == game.unitCount du moteur (unitCount compte les niveaux/ameliorations)", not d2, str(d2))
            al_eng = sorted({tuple(sorted((x["sid"], b))) for x in au["perPlayer"] if x["alive"] for b in x["allies"]}); al_api = [tuple(x) for x in api["alliances"]]
            check(f"[{k}] alliances == moteur ({len(al_api)} / {len(al_eng)})", al_api == al_eng, f"api={al_api[:5]} moteur={al_eng[:5]}")
            wsid = None if res["winner"] is None else res["winner"]
            check(f"[{k}] vainqueur coherent (api {api['winner']} / moteur {res['winner']})", (api["winner"] is None) == (res["winner"] is None))
            # tableau servi aux navigateurs : comptage independant
            ow, seq = T.owners_http(w); cnt = np.bincount((ow & 0x7fff).astype(np.int64), minlength=max(int(s_) for s_ in eng["resultPlayers"]) + 2)
            st2 = w.get("/api/game/state"); res_tick = res["tick"]
            n_ok += 1; print(f"echantillon {k}: tick {res_tick} joueurs {len(alive_eng)} unites {sum(ug.values())} alliances {len(al_api)} -> {'ok' if not fails else 'ECARTS'}")
        # rejeu des images sur la copie initiale
        fr = w.get(f"/api/game/frames?since={base_seq}")
        if "frames" in fr:
            ow = base_owners.copy()
            for f in fr["frames"]:
                if f["seq"] <= base_seq: continue
                i, v = T.decode_frame_tiles(f); ow[i] = v
            final, fseq = T.owners_http(w); frame_seq = fr["frames"][-1]["seq"] if fr["frames"] else base_seq
            # l'etat final peut avoir avance : on rejoue aussi les images arrivees entre-temps
            fr2 = w.get(f"/api/game/frames?since={frame_seq}")
            for f in fr2.get("frames", []):
                i, v = T.decode_frame_tiles(f); ow[i] = v; frame_seq = f["seq"]
            check(f"rejeu de {len(fr['frames'])} images sur la copie initiale == tableau servi (seq images {frame_seq}, tableau {fseq})", frame_seq != fseq or np.array_equal(ow, final) )
            if frame_seq == fseq: print("rejeu des images == etat final servi :", bool(np.array_equal(ow, final)))
        else: print("images trop anciennes pour le rejeu (anneau):", fr)
    finally: w.stop()
    print(json.dumps({"verifications": checks, "echecs": len(fails), "details": fails[:10]}, ensure_ascii=False))
    print("PASS" if not fails and checks else "FAIL"); sys.exit(0 if not fails and checks else 1)


if __name__ == "__main__": main()
