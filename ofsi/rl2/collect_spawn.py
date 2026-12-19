"""Collecte d'ETATS D'APPARITION etiquetes par le professeur v5 (1 decision par partie, quelques pas moteur) : format identique aux shards de collect_v2 (schema 2) pour reutiliser pretrain/diag.
Graines "spawnNNNNNNNN" (jamais "bg7..."/"bg8..."), cartes d'ENTRAINEMENT uniquement (pas Asia/GiantWorldMap/Australia/MiddleEast).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/collect_spawn.py --n 2400 --workers 4 --out data/spawn_v5 --seed0 5000000"""
import sys, json, argparse, pathlib, multiprocessing as mp
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
MAPS = ["World", "Europe", "NorthAmerica", "Africa", "Britannia", "Oceania", "Iceland", "BlackSea", "Aegean", "Pangaea", "Caucasus", "Canada"]; BOTS = [20, 50, 100, 200]


def spawn_ep_ids(seed0, ks):
    """STR-048 : ids d'episodes GLOBALEMENT uniques pour les etats d'apparition : ep = -(seed0 + k + 1), soit l'oppose (decale de 1) du numero de la graine moteur `spawn{seed0+k}`.
    Negatifs : jamais en collision avec collect_v2 (ep = compteur + seed*100000 >= 0) ; deux collectes spawn ne collisionnent que si elles rejouent la MEME graine (vrai doublon, detecte au chargement).
    (Ancienne formule 9000000 + (seed0 % 100000)*1000 + i : collision des que n > 1000 avec seed0 voisins, ou avec collect_v2 seed 90..) ."""
    ks = np.asarray(ks, np.int64); v = -(int(seed0) + ks + 1)
    if len(v) and (v.min() < np.iinfo(np.int32).min): raise ValueError(f"seed0={seed0} trop grand pour des ids int32")
    return v.astype(np.int32)


def job(args):
    import torch; torch.set_num_threads(1)
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.teacher_v5 import TeacherV5
    from ofsi.rl2 import space as S
    from ofsi.rl2.collect_v2 import pack
    k, seed = args; sess = Session(20, 60)
    try:
        cfg = {"map": MAPS[k % len(MAPS)], "bots": BOTS[(k // len(MAPS)) % len(BOTS)], "difficulty": "Medium", "overtime": True}
        obs = sess.start(cfg, f"spawn{seed + k:08d}"); st, costs, cands = sess.cur
        if not st.get("spawnPhase"): return None
        A = TeacherV5(seed=seed + k).act(obs, st, costs, cands); sp = [x for x in A if x[0] == S.T["SPAWN"]]
        if not sp: return None
        lab = ([sp[0]] + [(0, 0, 0)] * S.M_SUB)[:S.M_SUB]
        r = pack(obs); r["types"] = np.array([x[0] for x in lab]); r["ptrs"] = np.array([x[1] for x in lab]); r["params"] = np.array([0] * S.M_SUB); r["frac"] = np.zeros(S.M_SUB, np.float32)
        r["map"] = cfg["map"]; return r
    except Exception: return None
    finally: sess.close()


def main():
    from ofsi.rl2.space import SPAWNFEAT
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=2400); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--out", required=True); ap.add_argument("--seed0", type=int, default=5000000); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); R = []; K = []
    with mp.get_context("spawn").Pool(a.workers) as p:
        for i, r in enumerate(p.imap(job, [(k, a.seed0) for k in range(a.n)], chunksize=4)):         # imap conserve l'ordre : i == k
            if r is not None: R.append(r); K.append(i)
            if (i + 1) % 200 == 0: print(i + 1, len(R), flush=True)
    maps = [r.pop("map") for r in R]; n = len(R); D = {k: np.stack([r[k] for r in R]) for k in R[0]}
    D.update({"reward": np.zeros(n, np.float32), "ret": np.zeros(n, np.float32), "ep": spawn_ep_ids(a.seed0, K), "outcome_unknown": np.ones(n, np.int8),   # STR-048 : win/ret/reward NE SONT PAS des issues (partie non jouee) ; ids GLOBALEMENT uniques (voir spawn_ep_ids)
        "step": np.zeros(n, np.int32), "win": np.zeros(n, np.int8), "last": np.ones(n, np.int8)})
    np.savez_compressed(out / "spawn_shard_0000.npz", **D); (out / "meta.json").write_text(json.dumps({"n": n, "maps": maps, "seed0": a.seed0, "teacher": "v5", "ep_id_formule": "-(seed0 + k + 1), k = indice de partie (graine spawn{seed0+k}) ; negatif = jamais en collision avec collect_v2", "outcome_unknown": True, "spawnfeat": SPAWNFEAT}))
    print("ok", n)


if __name__ == "__main__": main()
