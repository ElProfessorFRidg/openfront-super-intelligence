"""Duels directs candidat contre champion (MISSION §28) : meme partie (bots inclus), sieges echanges, cartes variees ; score = victoire de partie puis tuiles finales (league.pair_outcome).
Rapporte victoires / defaites / nuls et un test binomial exact bilateral sur les duels decisifs (les nuls sont exclus). Usage : duel.py CAND.pt CHAMP.pt --per 4 --out benchmarks/duel_x.json"""
import sys, json, math, time, pathlib, argparse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import multiprocessing as mp
from ofsi.rl2.league import play, pair_outcome
from ofsi.rl2.eval2 import TRAIN_MAPS, HELDOUT_MAPS


def binom_p(k, n):                                      # test bilateral exact, H0 : p = 0,5
    if n == 0: return 1.0
    m = min(k, n - k); return min(1.0, 2 * sum(math.comb(n, i) for i in range(m + 1)) / 2 ** n)


def _init():
    import torch; torch.set_num_threads(1)               # 1 thread par travailleur : 3 travailleurs x 4 threads sur 4 coeurs = surcharge x3 (mesure : charge 12 sur 4 coeurs)


def one(job):
    cand, champ, cfg, seed, swap = job; specs = [champ, cand] if swap else [cand, champ]
    try:
        r = play(specs, cfg, seed)
    except Exception as e: return {"cfg": cfg, "seed": seed, "swap": swap, "error": str(e)[:200]}
    if r["spawn_failed"]: return {"cfg": cfg, "seed": seed, "swap": swap, "spawn_failed": True}
    sa, sb = r["status"][0], r["status"][1]; score = pair_outcome(sa, sb)                  # 1 si le siege 0 gagne
    cand_score = (1.0 - score) if swap else score; ci = 1 if swap else 0
    return {"cfg": cfg, "seed": seed, "swap": swap, "cand_score": cand_score, "cand_win": bool(r["status"][ci]["win"]), "champ_win": bool(r["status"][1 - ci]["win"]), "tiles": [r["status"][ci]["tiles"], r["status"][1 - ci]["tiles"]]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cand"); ap.add_argument("champ"); ap.add_argument("--per", type=int, default=4); ap.add_argument("--difficulty", default="Medium"); ap.add_argument("--bots", type=int, default=6)
    ap.add_argument("--seed0", type=int, default=11000000); ap.add_argument("--workers", type=int, default=3); ap.add_argument("--out", required=True); a = ap.parse_args()
    jobs, k = [], 0
    for m in TRAIN_MAPS + HELDOUT_MAPS:
        for g in range(a.per):
            k += 1
            for swap in (False, True): jobs.append((a.cand, a.champ, {"map": m, "bots": a.bots, "difficulty": a.difficulty}, f"du{a.seed0 + k:08d}", swap))
    t0 = time.time(); part = pathlib.Path(a.out + ".partial.jsonl"); res = [json.loads(l) for l in part.read_text().splitlines() if l.strip()] if part.exists() else []
    done = {(r["seed"], r["swap"]) for r in res}; todo = [j for j in jobs if (j[3], j[4]) not in done]; print(f"deja faits {len(done)} ; a jouer {len(todo)}", flush=True)
    with mp.Pool(a.workers, initializer=_init) as pool:
        for r in pool.imap_unordered(one, todo, chunksize=1): res.append(r); part.open("a").write(json.dumps(r) + "\n"); print(f"[{len(res)}/{len(jobs)}]", {k2: r.get(k2) for k2 in ("cand_score", "cand_win", "champ_win", "error")}, flush=True)
    valid = [r for r in res if "cand_score" in r]; w = sum(1 for r in valid if r["cand_score"] > 0.5); l = sum(1 for r in valid if r["cand_score"] < 0.5); d = len(valid) - w - l
    rep = {"cand": a.cand, "champ": a.champ, "duels_valides": len(valid), "invalides": len(res) - len(valid), "victoires_candidat": w, "defaites": l, "nuls": d, "score_moyen": round(sum(r["cand_score"] for r in valid) / max(1, len(valid)), 3), "p_binomial": binom_p(w, w + l),
           "victoires_de_partie": {"candidat": sum(r["cand_win"] for r in valid), "champion": sum(r["champ_win"] for r in valid)}, "secondes": round(time.time() - t0), "duels": res}
    pathlib.Path(a.out).write_text(json.dumps(rep, indent=1)); print({k2: rep[k2] for k2 in rep if k2 != "duels"})
