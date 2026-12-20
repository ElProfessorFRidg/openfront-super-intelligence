"""Test d'IDENTITE (P0, audit R&D §7) : le suivi des transports (OFSI_NAVAL_TRACK) ne change pas le jeu en profil v3.

Pourquoi un script dedie : env2.NAVAL_TRACK est une constante lue A L'IMPORT d'ofsi/rl2/env2.py ; perf/diff_engine.py ne fait varier os.environ
qu'entre les voies d'un MEME processus Python (diff_engine.py:108-116, 239) -> « --fast-env OFSI_NAVAL_TRACK=1 » n'activerait PAS le suivi (test vide).
Ici, la constante du module est basculee explicitement par voie (E2.NAVAL_TRACK = False / True).

Deroulement (UN processus moteur a la fois, partie courte, professeur v5 deterministe) :
  A : suivi OFF, le professeur joue ; on enregistre actions, empreinte sha256 du snapshot COMPLET du moteur (commande `snaphash`) et hash de l'observation a chaque decision ;
  B : suivi ON, MEMES actions rejouees ; le professeur est aussi interroge (ses actions doivent etre identiques : observation identique -> decision identique) ;
  C : temoin NEGATIF = B + un tick moteur supplementaire a la decision --inject-at (l'empreinte DOIT diverger, sinon la comparaison est aveugle).
Non-vacuite : B doit avoir vu au moins un transport (naval_log.started) ; sinon le verdict est « VIDE ».
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share nice -n 19 python -m ofsi.rl2.ofal.naval_track_identity --map Britannia --bots 20 --horizon 60 --out reports/ofal_lite/naval_track_identity.json
"""
import argparse, hashlib, json, os, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
os.environ.setdefault("OFSI_OBS", "v3"); os.environ.setdefault("OFSI_FRACS", "fine"); os.environ.setdefault("OFSI_SPAWNFEAT", "share")
os.environ.pop("OFSI_NAVAL_TRACK", None)
import numpy as np
from ofsi.rl2 import env2 as E2
from ofsi.rl2.env2 import Session
from ofsi.rl2 import space as S


def ohash(o):
    h = hashlib.sha256()
    for k in sorted(o): h.update(k.encode()); h.update(np.ascontiguousarray(o[k]).tobytes())
    return h.hexdigest()


def norm(acts): return [[int(t), (None if p is None else int(p)), (None if q is None else (round(float(q), 9) if isinstance(q, float) else int(q)))] for t, p, q in acts]


def lane(track, cfg, seed, horizon, actions=None, inject_at=None):
    from ofsi.rl2.teacher_v5 import TeacherV5
    E2.NAVAL_TRACK = bool(track); E2._LAND_CACHE.clear(); sess = Session(20, horizon + 50); teacher = TeacherV5(seed=1)      # chaque voie recalcule land_total (comme diff_engine.py:121)
    recs = []; obs = sess.start(cfg, seed); d = 0
    try:
        while d < horizon and obs is not None:
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase"))
            own = teacher.act(obs, st, costs, cands); acts = own if actions is None else [tuple(a) for a in actions[d]]
            r = sess.apply(acts)
            if was: sess.spawn_wait(); r = sess.last
            if inject_at is not None and d == inject_at: sess.e.step(1)          # temoin negatif : un tick de plus
            sha = sess.e.call("snaphash")["sha"]
            recs.append({"d": d, "spawn": was, "acts": norm(acts), "raw": [tuple(x) for x in acts], "own": norm(own), "obs": ohash(obs), "snap": sha, "tick": r["state"].get("tick")})
            d += 1
            if r.get("winner") is not None or ("self" in r["state"] and not r["state"]["self"]["alive"] and not r["state"].get("spawnPhase")): break
            obs = sess.observe()
        nl = {k: (len(v) if isinstance(v, list) else v) for k, v in sess.naval_log.items() if k != "last_step"}
        return recs, nl
    finally:
        sess.close()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--map", default="Britannia"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--difficulty", default="Medium")
    ap.add_argument("--seed", default="ofalnav1"); ap.add_argument("--horizon", type=int, default=60); ap.add_argument("--inject-at", type=int, default=30); ap.add_argument("--out", default=None); a = ap.parse_args()
    assert S.OBS_PROFILE == "v3", "ce test porte sur le profil v3"
    cfg = {"map": a.map, "bots": a.bots, "difficulty": a.difficulty, "overtime": True}; t0 = time.time()
    A, nlA = lane(False, cfg, a.seed, a.horizon)
    acts = [r["raw"] for r in A]                                                     # actions EXACTES (flottants non arrondis : un rejeu arrondi a 1e-9 divergeait des la decision 3, premiere version de ce test)
    A2, _ = lane(False, cfg, a.seed, len(acts), actions=acts)                      # temoin POSITIF : suivi OFF deux fois -> doit etre identique (sinon le test mesure un non-determinisme, pas le suivi)
    B, nlB = lane(True, cfg, a.seed, len(acts), actions=acts)
    C, _ = lane(True, cfg, a.seed, min(len(acts), a.inject_at + 3), actions=acts, inject_at=a.inject_at)
    def firstdiff(X, Y):
        m = min(len(X), len(Y)); i = next((i for i in range(m) if (X[i]["snap"], X[i]["obs"], X[i]["tick"]) != (Y[i]["snap"], Y[i]["obs"], Y[i]["tick"])), None)
        return None if i is None else {"decision": i, "snap": X[i]["snap"] != Y[i]["snap"], "obs": X[i]["obs"] != Y[i]["obs"], "tick": [X[i]["tick"], Y[i]["tick"]], "spawn": X[i]["spawn"]}
    pos = firstdiff(A, A2)
    n = min(len(A), len(B)); first = next((i for i in range(n) if (A[i]["snap"], A[i]["obs"], A[i]["tick"]) != (B[i]["snap"], B[i]["obs"], B[i]["tick"])), None)
    own_diff = next((i for i in range(n) if A[i]["own"] != B[i]["own"]), None)
    neg = next((i for i in range(min(len(A), len(C))) if A[i]["snap"] != C[i]["snap"]), None)
    identical = len(A) == len(B) and first is None and own_diff is None
    nonvacuous = (nlB.get("started") or 0) > 0 and (nlB.get("calls") or 0) > 0
    verdict = "NON-DETERMINISME (temoin positif OFF/OFF divergent)" if pos is not None else "IDENTIQUE" if (identical and nonvacuous and neg is not None) else ("VIDE (aucun transport vu)" if identical and not nonvacuous else ("TEMOIN NEGATIF NON DETECTE" if neg is None else "DIVERGENCE"))
    for X in (A, A2, B, C):
        for r in X: r.pop("raw", None)
    rep = {"verdict": verdict, "temoin_positif_A2_vs_B": firstdiff(A2, B), "cas": cfg, "graine": a.seed, "decisions": [len(A), len(B)], "temoin_positif_OFF_OFF": pos, "premiere_divergence": first, "detail_divergence_A_B": firstdiff(A, B), "premiere_divergence_decision_professeur": own_diff,
           "temoin_negatif": {"injection_decision": a.inject_at, "detecte_a": neg}, "suivi_A": nlA, "suivi_B": nlB, "profil": __import__("ofsi.rl2.env_redact", fromlist=["x"]).ofsi_env(),   # 20/12 : jamais de secret OFSI_* dans un brut publie
           "secondes": round(time.time() - t0, 1), "snap_final": [A[-1]["snap"], B[-1]["snap"]] if A and B else None}
    print(json.dumps(rep, indent=1))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
    sys.exit(0 if verdict == "IDENTIQUE" else 1)


if __name__ == "__main__":
    main()
