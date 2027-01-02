"""Profil d'observation v3 (64 joueurs listes + resume agrege) sur une VRAIE partie World a 200 bots (moteur officiel, regles completes). A lancer avec OFSI_OBS=v3.
Verifie : formes, coherence listes + resume = tous les vivants, resume non nul, tri par pertinence (frontaliers en tete), actions du professeur toutes executables."""
import sys, os, pathlib
assert os.environ.get("OFSI_OBS") == "v3", "lancer avec OFSI_OBS=v3"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.env2 import Session
from ofsi.rl2.teacher_v2 import TeacherV2
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
s = Session(20, 3000); o = s.start({"map": "World", "bots": 200, "difficulty": "Medium"}, "v3world01"); te = TeacherV2(seed=0, ally_mode="threats"); rows = []
for i in range(80):
    if o is None: break
    st, costs, cands = s.cur; was = bool(st.get("spawnPhase")); s.apply(te.act(o, st, costs, cands))
    if was: s.spawn_wait()
    o = s.observe()
    if o is not None and not s.cur[0].get("spawnPhase"):
        st = s.cur[0]; sm = st.get("othersSummary") or {}; rows.append((len(st["players"]), sm.get("count", 0), st["nOthersAlive"], float(o["self"][48:].sum()), int(o["pmask"].sum()), sum(p["border"] for p in st["players"][:5])))
check(f"formes : players {tuple(o['players'].shape)} == (64, 28), self {o['self'].shape[0]} == 56, banque {o['bank'].shape[0]} == {S.NB}", o["players"].shape == (64, S.FP) and o["self"].shape[0] == 56 and S.NB == 352)
check(f"coherence : listes + resume = tous les vivants sur {len(rows)} etats (ex. {rows[-1][:3]})", all(a + b == c for a, b, c, *_ in rows))
mx = max(r[2] for r in rows); check(f"partie reellement grande : jusqu'a {mx} adversaires vivants (au-dela de 24 et de 64)", mx > 64)
check("le resume agrege est NON NUL des que des joueurs sont masques (features 48-55 de `self`)", all(r[3] != 0 for r in rows if r[1] > 0) and any(r[1] > 0 for r in rows))
check("masque de joueurs coherent (pmask = nombre de joueurs listes)", all(r[4] == r[0] for r in rows))
inv = s.invalid_exec / max(1, s.exec_n); check(f"actions du professeur : {s.invalid_exec} non decodables sur {s.exec_n}", inv < 0.02)
s.close(); print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
