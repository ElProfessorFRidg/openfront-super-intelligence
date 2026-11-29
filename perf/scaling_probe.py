"""Sonde de passage a l'echelle a charge IDENTIQUE (meme carte, professeur scripte) : decisions/s vs nombre de moteurs, avec utilisation CPU mesuree (/proc/stat) et repartition du temps
cote Python (hors attente des moteurs). Usage : python perf/scaling_probe.py 1,2,4,6 [secondes]"""
import sys, time, pathlib, threading
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ofsi.rl2.vecenv2 import VecEnv2
from ofsi.rl2.teacher_v2 import TeacherV2

def cpu():
    a = [int(x) for x in open("/proc/stat").readline().split()[1:]]; return sum(a), a[3] + a[4]          # total, idle+iowait

def probe(n, secs):
    env = VecEnv2(n, lambda: {"map": "Onion", "bots": 8, "difficulty": "Easy"}, max_steps=1500); te = [TeacherV2(seed=i, ally_mode="threats") for i in range(n)]
    py = [0.0]; wall_step = [0.0]
    def step():
        t = time.perf_counter(); acts = []
        for i in range(n):
            o = env.obs[i]
            if o is None: acts.append([]); continue
            st, costs, cands = env.sess[i].cur; acts.append(te[i].act(o, st, costs, cands))
        py[0] += time.perf_counter() - t; t = time.perf_counter(); env.step(acts); wall_step[0] += time.perf_counter() - t
    for _ in range(5): step()
    py[0] = wall_step[0] = 0.0; t0 = time.perf_counter(); c0 = cpu(); d = 0
    while time.perf_counter() - t0 < secs: step(); d += n
    el = time.perf_counter() - t0; c1 = cpu(); util = 1 - (c1[1] - c0[1]) / max(1, c1[0] - c0[0]); env.close()
    return {"moteurs": n, "dec_par_s": round(d / el, 1), "par_moteur": round(d / el / n, 1), "cpu_util_%": round(100 * util), "teacher_python_s_par_pas": round(py[0] / (d / n), 4), "env_step_s_par_pas": round(wall_step[0] / (d / n), 4)}

if __name__ == "__main__":
    for n in [int(x) for x in sys.argv[1].split(",")]: print(probe(n, int(sys.argv[2]) if len(sys.argv) > 2 else 30), flush=True)
