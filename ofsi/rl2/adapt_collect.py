"""Collecte d'evenements de DEMANDES D'ALLIANCE en parties reelles (MISSION §30) : professeur en mode « all » (demande a tous les joueurs possibles ; le suivi est passif), sur Easy/Medium/Hard pour
observer un changement de distribution. Sortie : JSONL, une ligne par partie (config, issue, evenements : type, relation, ratio de troupes, frontiere, issue, delai). Reprenable.
Usage : python ofsi/rl2/adapt_collect.py --per 36 --out benchmarks/adapt_events.jsonl"""
import sys, json, time, pathlib, argparse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import multiprocessing as mp
from ofsi.rl2.env2 import Session
from ofsi.rl2.teacher_v2 import TeacherV2
from ofsi.rl2.eval2 import TRAIN_MAPS, HELDOUT_MAPS


def play(job):
    idx, cfg, seed = job; sess = Session(20, 1500); t0 = time.time()
    try:
        obs = sess.start(cfg, seed); te = TeacherV2(seed=idx, ally_mode="all"); steps = 0; end = "timeout"; win = False
        while steps < 1500:
            if obs is None: end = "dead"; break
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); r = sess.apply(te.act(obs, st, costs, cands)); steps += 1
            if was:
                sess.spawn_wait(); r = sess.last
                if "self" not in r["state"]: end = "spawn_failed"; break
            me = r["state"].get("self"); wid = r.get("winner")
            if wid is not None: win = bool(me and wid == me["id"]); end = "win" if win else "loss_winner_other"; break
            if me is not None and not me["alive"] and not r["state"].get("spawnPhase"): end = "dead"; break
            obs = sess.observe()
        return {"idx": idx, "cfg": cfg, "seed": seed, "end": end, "win": win, "steps": steps, "events": te.events, "pending_unresolved": len(te.pending), "secondes": round(time.time() - t0, 1)}
    except Exception as e:
        return {"idx": idx, "cfg": cfg, "seed": seed, "error": str(e)[:200]}
    finally:
        sess.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=36); ap.add_argument("--seed0", type=int, default=13000000); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--out", required=True); a = ap.parse_args()
    maps = TRAIN_MAPS + HELDOUT_MAPS; jobs = []; k = 0
    for g in range(a.per):                                   # ordre FIXE : parties intercalees Easy/Medium/Hard (l'indice sert au transfert entre parties)
        for d in ("Easy", "Medium", "Hard"):
            k += 1; jobs.append((k, {"map": maps[(k // 3) % len(maps)], "bots": (8, 12)[k % 2], "difficulty": d}, f"ad{a.seed0 + k:08d}"))
    out = pathlib.Path(a.out); done = {json.loads(l)["idx"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set(); todo = [j for j in jobs if j[0] not in done]; print(f"deja {len(done)} ; a jouer {len(todo)}", flush=True)
    with mp.Pool(a.workers) as pool:
        for r in pool.imap_unordered(play, todo, chunksize=1):
            with out.open("a") as f: f.write(json.dumps(r) + "\n")
            print(f"[{r['idx']}] {r['cfg']['difficulty']:6s} {r.get('end', r.get('error'))} evenements={len(r.get('events', []))}", flush=True)
