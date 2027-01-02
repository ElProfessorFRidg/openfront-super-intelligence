"""TRACE COMPLETE d'une partie (STR-002/STR-003) : rejoue une specification exacte d'`eval_big` (meme graine moteur, meme agent, meme RNG de decodage) et enregistre, PAR DECISION :
etat propre (tuiles, troupes, max, or, unites), attaques entrantes/sortantes, types d'action DISPONIBLES (masque), actions proposees (type, pointeur, fraction), distribution de probabilite des types (agents neuronaux :
top-5, entropie, valeur), intents executes, etat apres. Ne mesure PAS l'acceptation par le moteur (non observable directement) : l'etat apres permet de l'INFERER, la colonne `inferee` le dit.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/trace_game.py --agent <ckpt|teacher|teacher5> --map Europe --bots 20 --seed bg62000003 --id 3 --horizon 1000 --out traces/xxx.jsonl"""
import sys, os, json, time, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.env2 import Session
from ofsi.rl2 import space as S


def make(agent, spec_id):
    if agent.startswith("teacher5"):
        from ofsi.rl2.league import TeacherAgent
        from ofsi.rl2.teacher_v5 import TeacherV5
        return TeacherAgent(TeacherV5, spec_id, **(json.loads(agent.split(":", 1)[1]) if ":" in agent else {}))
    from ofsi.rl2.league import make_agent
    return make_agent("teacher_threats", seed=spec_id) if agent == "teacher" else make_agent(agent)


def _intent(t, p, par, st, cands):
    try: return S.decode(t, p, par, st, cands, st["units"])        # intent moteur PROPOSE (avant sess.apply) : ce n'est pas un evenement confirme
    except Exception as e: return {"erreur_decodage": str(e)[:80]}


def _cand(t, p, cands):
    """Candidat decode (identifiant/coordonnees/proprietaire) pour les types a banque ; None sinon."""
    n = S.TYPES[t]
    try:
        if n == "BOAT": c = cands["boat"][p - S.OFF["boat"][0]]; return {k: c.get(k) for k in ("tile", "x", "y", "owner", "ownerType", "ownerTroops", "landmass", "landmassSize")}
        if n.startswith("BUILD_") and n != "BUILD_Warship": c = cands["tiles_" + n[6:]][p - S.OFF["tiles_" + n[6:]][0]]; return {k: c.get(k) for k in ("tile", "x", "y", "shore", "border", "cost")}
        if n.startswith("NUKE_"): c = cands["nuke"][p - S.OFF["nuke"][0]]; return {k: c.get(k) for k in ("tile", "x", "y", "owner", "ownerTiles", "cost")}
    except Exception: return None
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--map", default="Europe"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--difficulty", default="Medium")
    ap.add_argument("--seed", required=True, help="graine moteur, ex. bg62000003"); ap.add_argument("--id", type=int, required=True, help="_id de la partie dans eval_big (graine du professeur)"); ap.add_argument("--horizon", type=int, default=1000); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True); ag = make(a.agent, a.id); sess = Session(20, a.horizon + 50)
    obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": a.difficulty, "overtime": True}, a.seed); steps = 0; f = open(out, "w", encoding="utf-8"); head = {"meta": {"agent": a.agent, "map": a.map, "bots": a.bots, "seed": a.seed, "id": a.id, "horizon": a.horizon, "obs": S.OBS_PROFILE, "fracs": S.FRAC_PROFILE, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}
    f.write(json.dumps(head) + "\n"); end = "horizon"; prev = None
    while steps < a.horizon:
        if obs is None: end = "dead"; break
        st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = ag.act(obs, st, costs, cands)
        rec = None
        if was and st.get("spawnPhase"):                                   # STR-011 : journaliser le SPAWN (candidats offerts, choix)
            sp = [(c[0], c[1], c[2]) for c in cands.get("spawn", [])[:64]]; f.write(json.dumps({"spawn": {"n_candidats": len(cands.get("spawn", [])), "choix": [{"ptr": int(p), "cand": (list(map(float, sp[p - S.OFF["spawn"][0]])) if 0 <= p - S.OFF["spawn"][0] < len(sp) else None)} for t, p, par in acts]}}) + "\n")
        if "self" in st and not was:
            s = st["self"]; tm = obs["type_mask"]; diag = getattr(ag, "last_diag", None)
            rec = {"step": steps, "tick": sess.last.get("tick"), "avant": {"tiles": s["tiles"], "troops": round(s["troops"]), "max": s["maxTroops"], "gold": s["gold"], "units": s["units"], "allies": len(s.get("allies", []))},
                   "entrant": [{"de": x["from"], "troops": x["troops"], "retraite": x["retreating"]} for x in st["incomingAttacks"]], "sortant": [{"id": x["id"], "cible": x["target"], "troops": x["troops"], "retraite": x["retreating"]} for x in st["outgoingAttacks"]],     # TOUTES les attaques (plus de troncature a 6)
                   "disponible": [S.TYPES[i] for i in np.flatnonzero(tm) if S.TYPES[i] != "STOP"],
                   "actions": [{"type": S.TYPES[t], "ptr": int(p), "param": (float(par) if isinstance(par, float) else int(par)), "fraction": (float(par) if isinstance(par, float) else (float(S.FRACS[par]) if t in S.PARAM_TYPES else None)), "intent": _intent(t, p, par, st, cands), "candidat": _cand(t, p, cands)} for t, p, par in acts]}
            if diag is not None:
                tp = diag["type_probs0"]; top = np.argsort(-tp)[:5]; rec["modele"] = {"top5_types": [[S.TYPES[int(i)], round(float(tp[i]), 4)] for i in top], "entropie": round(diag["entropy"], 3), "valeur": round(diag["value"], 3)}
        r = sess.apply(acts); steps += 1
        if was: sess.spawn_wait(); obs = sess.observe(); continue
        if rec is not None and "self" in r["state"]:
            s2 = r["state"]["self"]; rec["apres"] = {"tiles": s2["tiles"], "troops": round(s2["troops"]), "gold": s2["gold"], "units": s2["units"], "alive": s2["alive"]}; rec["inferee"] = "acceptation NON observable : comparer avant/apres seulement"
        if rec is not None: f.write(json.dumps(rec) + "\n")
        wid = r.get("winner"); me = r["state"]["self"]["id"] if "self" in r["state"] else None
        if wid is not None: end = "win" if wid == me else "loss_winner_other"; break
        if "self" not in r["state"] or not r["state"]["self"]["alive"]: end = "dead"; break
        obs = sess.observe()
    res = sess.e.result(); f.write(json.dumps({"fin": {"end": end, "steps": steps, "tick": res["tick"]}}) + "\n"); f.close(); sess.close(); print(f"{out} : {steps} decisions, fin = {end}")


if __name__ == "__main__":
    main()
