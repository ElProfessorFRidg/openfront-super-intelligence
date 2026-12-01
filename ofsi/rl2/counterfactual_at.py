"""CONTREFACTUELS sur SNAPSHOT EXACT a une decision donnee (STR-004). Rejoue la partie jusqu'a la decision K, prend un snapshot du moteur, puis pour chaque ALTERNATIVE (orig = action enregistree dans la trace,
noop, meme action avec une autre fraction...) et chaque graine de RNG de la politique : restaure, applique l'alternative a la decision K, laisse la MEME politique continuer, et mesure survie/tuiles/troupes.
FIDELITE : avant de comparer, `--verify` rejoue les actions ENREGISTREES de la trace apres restauration et verifie que les tuiles/troupes coincident avec la trace (sinon la restauration n'est pas fidele : aucun resultat n'est a croire).
Portes de fidelite (STR-014) : etat initial identique (tuiles, troupes, or, unites) ET restauration verifiee sur TOUTE la fenetre `--verify` (etat complet) ; sinon AUCUN resultat. `--max-after 0` = jusqu'a l'horizon. Limites : agents neuronaux sans etat (le RNG de decodage est reinitialise par graine) ; une alternative = un ordre force a la decision K seulement.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/counterfactual_at.py --agent <ckpt> --map Europe --bots 20 --seed bg62000003 --id 3 --step 457 --trace traces/xxx.jsonl --out traces/cf_xxx.json"""
import sys, os, json, time, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.env2 import Session
from ofsi.rl2 import space as S


def same_state(got, ref):
    """Compare l'etat rejoue a l'etat de la trace : tuiles, troupes, or, unites (dict), et SI la reference le fournit : vivant, nombre d'attaques entrantes/sortantes. Retourne la liste des CHAMPS qui different ; champ ABSENT cote rejeu = difference (jamais un « ok » par defaut)."""
    bad = []
    for k in ("tiles", "troops", "gold"):
        if k not in got or k not in ref or int(round(got[k])) != int(round(ref[k])): bad.append(k)
    if "units" not in got or "units" not in ref or dict(got["units"]) != dict(ref["units"]): bad.append("units")
    if "alive" in ref and ("alive" not in got or bool(got["alive"]) != bool(ref["alive"])): bad.append("alive")          # ne verifie `alive` que si la reference le fournit
    for k in ("n_entrant", "n_sortant"):
        if k in ref and (k not in got or got[k] != ref[k]): bad.append(k)
    return bad


def fidelity_gate(start_bad, restore_diffs, expected_steps):
    """DEUX portes : etat initial identique ET restauration verifiee sur TOUTE la fenetre attendue (pas de fenetre partielle, pas d'observation manquante)."""
    ok_start = not start_bad
    ok_restore = bool(restore_diffs) and len(restore_diffs) == expected_steps and all(not d for d in restore_diffs)
    return {"etat_initial_identique": ok_start, "restauration_fidele": ok_restore, "champs_differents_initial": start_bad, "fenetre_verifiee": len(restore_diffs), "fenetre_attendue": expected_steps, "passe": ok_start and ok_restore}


def snap_state(sess): return (sess.step_i, dict(sess.cache), sess.grid_at, sess.last, sess.cur, sess.invalid_exec, sess.exec_n, sess.grid)       # STR-015 : la grille (sess.grid) est restauree avec grid_at
def restore_state(sess, snap, saved):
    sess.e.restore(snap); sess.step_i, sess.cache, sess.grid_at, sess.last, sess.cur, sess.invalid_exec, sess.exec_n, sess.grid = saved; sess.cache = dict(saved[1])


def obs_hash(obs):
    """Empreinte de l'observation COMPLETE (tous les tenseurs et masques) : detecte une restauration qui laisse un etat d'observation different (grille, candidats, caches) meme si les ressources sont egales."""
    import hashlib
    h = hashlib.sha1()
    for k in sorted(obs): h.update(k.encode()); h.update(np.ascontiguousarray(np.asarray(obs[k])).tobytes())
    return h.hexdigest()[:16]


def main():
    import torch
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--map", default="Europe"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--seed", required=True); ap.add_argument("--id", type=int, required=True)
    ap.add_argument("--step", type=int, required=True); ap.add_argument("--trace", required=True); ap.add_argument("--horizon", type=int, default=1000); ap.add_argument("--rng-seeds", default="0,1,2,3,4,5"); ap.add_argument("--max-after", type=int, default=150, help="decisions de suivi apres l'ordre force (0 = jusqu'a l'horizon) : une survie a 150 est LOCALE")
    ap.add_argument("--verify", type=int, default=12); ap.add_argument("--fracs", default="0.002,0.01,0.05,0.15"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); from ofsi.rl2.league import make_agent
    tr = {}
    for l in open(a.trace):
        r = json.loads(l)
        if "step" in r: tr[r["step"]] = r
    ag = make_agent(a.agent); sess = Session(20, a.horizon + 50); obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": "Medium", "overtime": True}, a.seed); steps = 0      # PAS de torch.manual_seed ici : l'etat du RNG de decodage doit etre CELUI de trace_game (graine posee dans NeuralAgent.__init__ PUIS consommation par l'initialisation du modele) ; un reseeding (ancienne version) cassait le rejeu : les portes de fidelite l'ont detecte
    # --- rejeu jusqu'a K (RNG de decodage deja initialise par make_agent : identique au trace_game)
    while steps < a.step:
        st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = ag.act(obs, st, costs, cands); r = sess.apply(acts); steps += 1
        if was: sess.spawn_wait(); obs = sess.observe(); continue
        obs = sess.observe()
    st, costs, cands = sess.cur; s = st["self"]; ref = tr[a.step]["avant"]
    got0 = {"tiles": s["tiles"], "troops": s["troops"], "gold": s["gold"], "units": s["units"]}; start_bad = same_state(got0, ref)
    fid_start = {"rejeu": {k: (round(v) if isinstance(v, float) else v) for k, v in got0.items()}, "trace": ref, "champs_differents": start_bad, "identique": not start_bad}
    print("fidelite au pas K :", fid_start, flush=True)
    snap = sess.e.snapshot(); saved = snap_state(sess); obs_K = obs
    def to_param(t, f): return int(np.abs(S.FRACS - f).argmin())
    rec = tr[a.step]["actions"]; orig = [(S.TYPES.index(x["type"]), x["ptr"], (to_param(S.TYPES.index(x["type"]), x["fraction"]) if x["fraction"] is not None else 0)) for x in rec]
    alts = {"orig": orig, "noop": []}
    for f in [float(x) for x in a.fracs.split(",")]:
        alts[f"meme_action_fraction_{f}"] = [(t, p, (to_param(t, f) if t in S.PARAM_TYPES else par)) for t, p, par in orig]
    # --- verification de fidelite de la restauration : rejouer les actions ENREGISTREES de la trace apres restauration, comparer etat COMPLET (tuiles, troupes, or, unites) sur TOUTE la fenetre
    expected = min(a.verify, max(0, max(tr) - a.step + 1)); diffs = []; fid_restore = {}
    try:
        restore_state(sess, snap, saved)
        for k in range(a.step, a.step + expected):
            acts = [(S.TYPES.index(x["type"]), x["ptr"], (to_param(S.TYPES.index(x["type"]), x["fraction"]) if x["fraction"] is not None else 0)) for x in tr[k]["actions"]]
            r = sess.apply(acts); st2 = r["state"]; ref2 = tr[k].get("apres")
            if "self" not in st2 or ref2 is None: diffs.append(["observation_manquante"]); sess.observe(); continue
            s2 = st2["self"]; nxt = tr.get(k + 1); got2 = {"tiles": s2["tiles"], "troops": s2["troops"], "gold": s2["gold"], "units": s2["units"], "alive": s2["alive"]}; ref2 = dict(ref2)
            if nxt is not None: got2["n_entrant"] = sum(1 for x in st2["incomingAttacks"] if not x["retreating"]); got2["n_sortant"] = len(st2["outgoingAttacks"]); ref2["n_entrant"] = len(nxt["entrant"]); ref2["n_sortant"] = len(nxt["sortant"])        # (n_entrant : hors attaques en retraite, comme la trace)
            diffs.append(same_state(got2, ref2)); sess.observe()
    except Exception as e: fid_restore = {"erreur": str(e)[:200]}
    gate = fidelity_gate(start_bad, diffs, expected); gate["details_par_pas"] = diffs; gate.update(fid_restore)
    if "erreur" in fid_restore: gate["restauration_fidele"] = False; gate["passe"] = False                      # une exception de restauration fait TOUJOURS echouer la porte
    try:
        restore_state(sess, snap, saved); o_re = sess.observe(); gate["observation_identique"] = bool(obs_hash(o_re) == obs_hash(obs_K)); gate["passe"] = bool(gate["passe"] and gate["observation_identique"])
    except Exception as e: gate["observation_identique"] = False; gate["passe"] = False; gate["erreur_obs"] = str(e)[:150]
    print("PORTES DE FIDELITE :", {k: v for k, v in gate.items() if k != "details_par_pas"}, flush=True)
    res = {"meta": {"agent": a.agent, "carte": a.map, "bots": a.bots, "seed": a.seed, "id": a.id, "step": a.step, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, "fidelite_rejeu": fid_start, "portes_fidelite": gate, "alternatives": {}}
    if not gate["passe"]: res["statut"] = "NON FIDELE : aucun resultat contrefactuel produit (le rejeu ou la restauration ne reproduit pas l'etat de la trace)"; print(res["statut"], flush=True)
    if gate["passe"]:
        for name, forced in alts.items():
            runs = []
            for sd in [int(x) for x in a.rng_seeds.split(",")]:
                restore_state(sess, snap, saved); torch.manual_seed(1000 + sd); st, costs, cands = sess.cur; o = obs_K; n = 0; end = "horizon"; min_troops = 10**12; tiles_at = {}
                r = sess.apply(forced); n += 1; st2 = r["state"]; alive = "self" in st2 and st2["self"]["alive"]; apres_ordre = ({"tiles": st2["self"]["tiles"], "troops": round(st2["self"]["troops"]), "gold": st2["self"]["gold"], "transports": st2["self"]["units"].get("Transport", 0)} if alive else None)
                if alive: min_troops = st2["self"]["troops"]               # reserve minimale mesuree DES le pas de l'ordre force (STR-014)
                while alive and (a.step + n) < a.horizon and (a.max_after == 0 or n < a.max_after):          # JAMAIS au-dela de l'horizon du protocole
                    o = sess.observe()
                    if o is None: alive = False; end = "observation_absente (NON prouve comme mort)"; break
                    st, costs, cands = sess.cur; acts = ag.act(o, st, costs, cands); r = sess.apply(acts); n += 1; st2 = r["state"]
                    alive = "self" in st2 and st2["self"]["alive"]
                    if alive: min_troops = min(min_troops, st2["self"]["troops"]);
                    if n in (5, 10, 20, 40, 80) and alive: tiles_at[n] = int(st2["self"]["tiles"])
                    if r.get("winner") is not None: end = "win" if r["winner"] == st2["self"]["id"] else "loss_winner_other"; break
                runs.append({"rng": sd, "apres_ordre_force": apres_ordre, "horizon_suivi_decisions": n, "note_survie": "survie LOCALE a l'horizon de suivi, pas victoire officielle", "vivant_apres": bool(alive), "decisions_jouees": n, "fin": end if alive else (end if end.startswith("observation_absente") else "dead"), "tuiles": tiles_at, "troupes_min": (round(min_troops) if min_troops < 10**12 else None), "tuiles_finales": (int(st2["self"]["tiles"]) if alive else 0)})
            res["alternatives"][name] = {"actions_forcees": [(S.TYPES[t], p, S.FRACS[par] if t in S.PARAM_TYPES else None) for t, p, par in forced], "runs": runs, "survie": sum(r["vivant_apres"] for r in runs), "n": len(runs)}
            print(name, "survie", res["alternatives"][name]["survie"], "/", len(runs), flush=True)
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1, default=lambda o: float(o)), encoding="utf-8"); sess.close(); print("ecrit", a.out)


if __name__ == "__main__":
    main()
