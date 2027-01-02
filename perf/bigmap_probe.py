"""Sonde de PERFORMANCE sur grandes parties reelles (moteur officiel, headless, regles completes) : carte, nombre de bots, nations par defaut. Mesure : nombre REEL de joueurs dans le moteur, temps de reset, RAM du moteur (RSS),
ticks/s, ms par decision (20 ticks), decisions/s avec le professeur, temps de generation des candidats, taille des reponses JSON. Usage : python perf/bigmap_probe.py World 0,50,100,200,400 [decisions]"""
import sys, time, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ofsi.rl2.env2 import Session
from ofsi.rl2.teacher_v2 import TeacherV2

def rss_mb(pid):
    try: return int([l for l in open(f"/proc/{pid}/status") if l.startswith("VmRSS")][0].split()[1]) / 1024
    except Exception: return -1

def probe(mp, bots, n_dec, diff="Medium"):
    s = Session(20, 3000); t0 = time.time(); o = s.start({"map": mp, "bots": bots, "difficulty": diff}, f"bg{abs(hash((mp, bots))) % 10**7:07d}"); t_reset = time.time() - t0
    res = s.e.result(); players = res["players"]; n_total = len(players); n_alive = sum(p["alive"] for p in players); types = {}
    for p in players: types[p["type"]] = types.get(p["type"], 0) + 1
    te = TeacherV2(seed=0, ally_mode="threats"); tm = {"step_state": 0.0, "cands": 0.0, "grid2": 0.0}; nb = {"step_state": 0, "cands": 0, "grid2": 0}
    orig = s.e.call
    def timed(cmd, **kw):
        t = time.perf_counter(); r = orig(cmd, **kw); d = time.perf_counter() - t
        if cmd in tm: tm[cmd] += d; nb[cmd] += 1
        return r
    s.e.call = timed; t1 = time.time(); d = 0
    while d < n_dec:
        if o is None: break
        st, costs, cands = s.cur; was = bool(st.get("spawnPhase")); r = s.apply(te.act(o, st, costs, cands)); d += 1
        if was: s.spawn_wait()
        o = s.observe()
        if r.get("winner") is not None: break
    el = time.time() - t1; tick = s.last["tick"]; res2 = s.e.result(); alive2 = sum(p["alive"] for p in res2["players"]); rss = rss_mb(s.e.p.pid)
    out = {"carte": mp, "bots_demandes": bots, "joueurs_reels": n_total, "types": types, "vivants_debut": n_alive, "vivants_fin": alive2, "tuiles_carte": s.W * s.H, "reset_s": round(t_reset, 2), "decisions": d, "tick_final": tick,
           "dec_par_s": round(d / el, 2), "ms_par_decision": round(1000 * el / max(1, d), 1), "ticks_par_s": round(20 * d / el), "ms_step_state": round(1000 * tm["step_state"] / max(1, nb["step_state"]), 1), "ms_cands": round(1000 * tm["cands"] / max(1, nb["cands"]), 1), "ms_grid2": round(1000 * tm["grid2"] / max(1, nb["grid2"]), 1), "rss_moteur_mo": round(rss)}
    s.close(); return out

if __name__ == "__main__":
    mp = sys.argv[1]; nd = int(sys.argv[3]) if len(sys.argv) > 3 else 60
    for b in [int(x) for x in sys.argv[2].split(",")]: print(json.dumps(probe(mp, b, nd), ensure_ascii=False), flush=True)
