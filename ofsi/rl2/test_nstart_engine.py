"""STR-085 (test demande, « couvert indirectement seulement ») : entree self[19] = nOthersAlive / n_start sur le VRAI moteur, deux PROCESSUS (le drapeau est lu a l'import).
Pour chaque processus (OFSI_NSTART_FIX=1 puis =0) : Session (1 agent) et MultiSession (2 agents) sur la MEME carte/graine, apparition au 1er candidat legal, puis 3 decisions STOP ;
on releve self[19] a la 1re observation de jeu. Attendu : Session <= 1 dans les deux processus (non concernee) ; MultiSession <= 1 avec le correctif, >> 1 sans (n_start reste 1) ;
et le manifeste perf (eval_resume.perf_provenance) differe entre les deux processus (demande ET effectif).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=. nice -n 19 python ofsi/rl2/test_nstart_engine.py"""
import os, sys, json, subprocess, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
CFG = {"map": "Europe", "bots": 20, "difficulty": "Medium", "overtime": True}; SEED = "nstart-eng-1"


def child():
    sys.path.insert(0, str(ROOT))
    import numpy as np
    from ofsi.rl2 import space as S
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.env2_multi import MultiSession
    from ofsi.rl2.eval_resume import perf_provenance
    sp = lambda o, i=0: [(S.T["SPAWN"], int(np.flatnonzero(o["ptr_mask"][S.T["SPAWN"]])[i * 20]), 0)]      # candidats DISTINCTS par agent (deux apparitions sur la meme tuile : la 2e echoue)
    s = Session(20, 10)
    try:
        o = s.start(CFG, SEED); s.apply(sp(o)); o = s.spawn_wait(); v_s = [float(o["self"][19])]
        for _ in range(2): s.apply([]); v_s.append(float(s.observe()["self"][19]))
    finally: s.close()
    m = MultiSession(2, 20, 10)
    try:
        obs = m.start(CFG, SEED); obs, info = m.step([sp(x, i) for i, x in enumerate(obs)]); v_m = [float(obs[0]["self"][19]), float(obs[1]["self"][19])]
        for _ in range(2): obs, info = m.step([[], []]); v_m.append(float(obs[0]["self"][19]) if obs[0] is not None else None)
        n_start = [v.n_start for v in m.views]
    finally: m.close()
    p = perf_provenance(); print(json.dumps({"session": v_s, "multi": v_m, "n_start_multi": n_start, "flag": p["flags"]["OFSI_NSTART_FIX"], "eff": p["effective"].get("OFSI_NSTART_FIX")}))


def main():
    out = {}
    for f in ("1", "0"):
        r = subprocess.run([sys.executable, __file__, "--child"], cwd=ROOT, capture_output=True, text=True, timeout=900, env={**os.environ, "OFSI_NSTART_FIX": f, "PYTHONPATH": str(ROOT)})
        assert r.returncode == 0, r.stderr[-1500:]
        out[f] = json.loads(r.stdout.strip().splitlines()[-1]); print(f"   OFSI_NSTART_FIX={f} :", out[f], flush=True)
    a, b = out["1"], out["0"]
    assert all(0 < x <= 1.0 for x in a["session"]) and all(0 < x <= 1.0 for x in b["session"]), "Session non concernee : self[19] dans ]0, 1] dans les deux processus"
    assert all(x is not None and 0 < x <= 1.0 for x in a["multi"]), "MultiSession corrigee : self[19] dans ]0, 1]"
    assert b["multi"][0] > 5.0 and b["n_start_multi"] == [1, 1], "MultiSession legacy : n_start = 1 -> self[19] = nOthersAlive (hors distribution)"
    assert abs(a["multi"][0] - a["session"][0]) < 0.25, "corrige : meme ordre de grandeur que Session (memes carte/graine, 1 agent de plus)"
    assert (a["flag"], a["eff"]) == ("1", True) and (b["flag"], b["eff"]) == ("0", False), "provenance : demande ET effectif differents entre les deux processus"
    print(f"PASS self[19] moteur : Session {a['session'][0]:.3f}/{b['session'][0]:.3f} ; MultiSession corrige {a['multi'][0]:.3f}, legacy {b['multi'][0]:.1f} ; provenance distincte", flush=True)


if __name__ == "__main__":
    child() if "--child" in sys.argv else main()
