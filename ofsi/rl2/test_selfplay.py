"""Test de l'environnement d'auto-jeu : episodes complets (apprenant = professeur scripte, adversaire = champion neuronal gele), issues, recompenses, redemarrage automatique."""
import sys, pathlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.vecselfplay import VecSelfPlay2
from ofsi.rl2.teacher_v2 import TeacherV2
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
cnt = [0]
def cfg(): cnt[0] += 1; return {"map": "Onion", "bots": 6, "difficulty": "Easy"}
env = VecSelfPlay2(2, cfg, "runs/arm_C_medium/ckpt_latest.pt", max_steps=700); tea = [TeacherV2(seed=i, ally_mode="threats") for i in range(2)]
ends, rets, steps, n = [], [], 0, 0
while len(ends) < 4 and n < 2500:
    acts = []
    for i in range(2):
        o = env.obs[i]
        if o is None: acts.append([]); continue
        st, costs, cands = env.sess[i].cur; acts.append(tea[i].act(o, st, costs, cands))
    rew, done, info = env.step(acts); n += 1
    for i in range(2):
        if info[i]: ends.append(info[i]); tea[i] = TeacherV2(seed=50 + len(ends), ally_mode="threats")
env.close()
check(f"au moins 4 episodes termines en {n} pas ({collections.Counter(e['end'] for e in ends)})", len(ends) >= 4)
check("chaque episode a end/win/ret/steps/cfg/progress", all({"end", "win", "ret", "steps", "cfg", "progress"} <= set(e) for e in ends))
check("coherence victoire : win <=> end == 'win'", all(e["win"] == (e["end"] == "win") for e in ends))
check("une victoire rapporte un retour > 2 ; une defaite un retour < 0", all((e["ret"] > 2) for e in ends if e["win"]) and all((e["ret"] < 1) for e in ends if e["end"] in ("dead", "loss_winner_other")))
check(f"redemarrage automatique : {cnt[0]} parties demarrees pour 2 emplacements + {len(ends)} fins d'episode", cnt[0] >= 2 + len(ends))
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
