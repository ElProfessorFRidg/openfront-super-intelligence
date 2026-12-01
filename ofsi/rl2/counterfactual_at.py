"""CONTREFACTUELS sur SNAPSHOT EXACT a une decision donnee (STR-004). Rejoue la partie jusqu'a la decision K, prend un snapshot du moteur, puis pour chaque ALTERNATIVE (orig = action enregistree dans la trace,
noop, meme action avec une autre fraction...) et chaque graine de RNG de la politique : restaure, applique l'alternative a la decision K, laisse la MEME politique continuer, et mesure survie/tuiles/troupes.
FIDELITE : avant de comparer, `--verify` rejoue les actions ENREGISTREES de la trace apres restauration et verifie que les tuiles/troupes coincident avec la trace (sinon la restauration n'est pas fidele : aucun resultat n'est a croire).
Limites : agents neuronaux sans etat (le RNG de decodage est reinitialise par graine) ; une alternative = un ordre force a la decision K seulement.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/counterfactual_at.py --agent <ckpt> --map Europe --bots 20 --seed bg62000003 --id 3 --step 457 --trace traces/xxx.jsonl --out traces/cf_xxx.json"""
import sys, os, json, time, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.env2 import Session
from ofsi.rl2 import space as S


def snap_state(sess): return (sess.step_i, dict(sess.cache), sess.grid_at, sess.last, sess.cur, sess.invalid_exec, sess.exec_n)
def restore_state(sess, snap, saved):
    sess.e.restore(snap); sess.step_i, sess.cache, sess.grid_at, sess.last, sess.cur, sess.invalid_exec, sess.exec_n = saved; sess.cache = dict(saved[1])


def main():
    import torch
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--map", default="Europe"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--seed", required=True); ap.add_argument("--id", type=int, required=True)
    ap.add_argument("--step", type=int, required=True); ap.add_argument("--trace", required=True); ap.add_argument("--horizon", type=int, default=1000); ap.add_argument("--rng-seeds", default="0,1,2,3,4,5"); ap.add_argument("--max-after", type=int, default=150)
    ap.add_argument("--verify", type=int, default=12); ap.add_argument("--fracs", default="0.002,0.01,0.05,0.15"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); from ofsi.rl2.league import make_agent
    tr = {}
    for l in open(a.trace):
        r = json.loads(l)
        if "step" in r: tr[r["step"]] = r
    ag = make_agent(a.agent); sess = Session(20, a.horizon + 50); obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": "Medium", "overtime": True}, a.seed); steps = 0; torch.manual_seed(0)
    # --- rejeu jusqu'a K (RNG de decodage deja initialise par make_agent : identique au trace_game)
    while steps < a.step:
        st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = ag.act(obs, st, costs, cands); r = sess.apply(acts); steps += 1
        if was: sess.spawn_wait(); obs = sess.observe(); continue
        obs = sess.observe()
    st, costs, cands = sess.cur; s = st["self"]; ref = tr[a.step]["avant"]
    fid_start = {"tuiles_rejeu": s["tiles"], "tuiles_trace": ref["tiles"], "troupes_rejeu": round(s["troops"]), "troupes_trace": ref["troops"], "identique": s["tiles"] == ref["tiles"] and round(s["troops"]) == ref["troops"]}
    print("fidelite au pas K :", fid_start, flush=True)
    snap = sess.e.snapshot(); saved = snap_state(sess); obs_K = obs
    def to_param(t, f): return int(np.abs(S.FRACS - f).argmin())
    rec = tr[a.step]["actions"]; orig = [(S.TYPES.index(x["type"]), x["ptr"], (to_param(S.TYPES.index(x["type"]), x["fraction"]) if x["fraction"] is not None else 0)) for x in rec]
    alts = {"orig": orig, "noop": []}
    for f in [float(x) for x in a.fracs.split(",")]:
        alts[f"meme_action_fraction_{f}"] = [(t, p, (to_param(t, f) if t in S.PARAM_TYPES else par)) for t, p, par in orig]
    # --- verification de fidelite de la restauration : rejouer les actions ENREGISTREES de la trace apres restauration
    try:
        restore_state(sess, snap, saved); ok = True; diffs = []
        for k in range(a.step, a.step + a.verify):
            if k not in tr: break
            acts = [(S.TYPES.index(x["type"]), x["ptr"], (to_param(S.TYPES.index(x["type"]), x["fraction"]) if x["fraction"] is not None else 0)) for x in tr[k]["actions"]]
            r = sess.apply(acts); st2 = r["state"]; t_apres = tr[k].get("apres", {}).get("tiles")
            if "self" in st2 and t_apres is not None:
                diffs.append(int(st2["self"]["tiles"]) - int(t_apres)); ok = ok and diffs[-1] == 0
            sess.observe()
        fid_restore = {"pas_verifies": len(diffs), "ecarts_tuiles": diffs, "fidele": bool(ok and diffs)}
    except Exception as e: fid_restore = {"fidele": False, "erreur": str(e)[:200]}
    print("fidelite de la restauration :", fid_restore, flush=True)
    res = {"meta": {"agent": a.agent, "carte": a.map, "bots": a.bots, "seed": a.seed, "id": a.id, "step": a.step, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, "fidelite_rejeu": fid_start, "fidelite_restauration": fid_restore, "alternatives": {}}
    if fid_restore.get("fidele"):
        for name, forced in alts.items():
            runs = []
            for sd in [int(x) for x in a.rng_seeds.split(",")]:
                restore_state(sess, snap, saved); torch.manual_seed(1000 + sd); st, costs, cands = sess.cur; o = obs_K; n = 0; end = "horizon"; min_troops = 10**12; tiles_at = {}
                r = sess.apply(forced); n += 1; st2 = r["state"]; alive = "self" in st2 and st2["self"]["alive"]
                while alive and n < a.max_after:
                    o = sess.observe()
                    if o is None: alive = False; end = "dead"; break
                    st, costs, cands = sess.cur; acts = ag.act(o, st, costs, cands); r = sess.apply(acts); n += 1; st2 = r["state"]
                    alive = "self" in st2 and st2["self"]["alive"]
                    if alive: min_troops = min(min_troops, st2["self"]["troops"]);
                    if n in (5, 10, 20, 40, 80) and alive: tiles_at[n] = int(st2["self"]["tiles"])
                    if r.get("winner") is not None: end = "win" if r["winner"] == st2["self"]["id"] else "loss_winner_other"; break
                runs.append({"rng": sd, "vivant_apres": bool(alive), "decisions_jouees": n, "fin": end if alive else "dead", "tuiles": tiles_at, "troupes_min": (round(min_troops) if min_troops < 10**12 else None), "tuiles_finales": (int(st2["self"]["tiles"]) if alive else 0)})
            res["alternatives"][name] = {"actions_forcees": [(S.TYPES[t], p, S.FRACS[par] if t in S.PARAM_TYPES else None) for t, p, par in forced], "runs": runs, "survie": sum(r["vivant_apres"] for r in runs), "n": len(runs)}
            print(name, "survie", res["alternatives"][name]["survie"], "/", len(runs), flush=True)
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1, default=lambda o: float(o)), encoding="utf-8"); sess.close(); print("ecrit", a.out)


if __name__ == "__main__":
    main()
