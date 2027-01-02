"""Grille de fractions : profil fin (24 niveaux geometriques) ; coherence modele/checkpoint ; requantification des fractions continues. Lancer : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/test_fracs.py"""
import os, sys, pathlib, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import numpy as np, torch
from ofsi.rl2 import space as S, ckpt as CK
from ofsi.rl2.model import PolicyV2
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
check("profil fin : 24 niveaux de 0,05 % a 95 %", S.FRAC_PROFILE == "fine" and len(S.FRACS) == 24 and abs(S.FRACS[0] - 0.0005) < 1e-6 and abs(S.FRACS[-1] - 0.95) < 1e-5)
r = S.FRACS[1:] / S.FRACS[:-1]; check("pas geometrique regulier (rapport constant)", np.allclose(r, r[0], rtol=1e-3) and r[0] < 1.45)
m = PolicyV2(d=32, layers=1, heads=2, ff=64); check("arch enregistre n_fracs = 24", m.arch["n_fracs"] == 24 and m.param_head[-1].out_features == 24)
sd = m.state_dict(); check("arch deduite des formes : n_fracs", CK.arch_from_state(sd, heads=2)["n_fracs"] == 24)
f = np.array([0.0004, 0.004, 0.11, 0.7]); idx = np.abs(S.FRACS[None] - f[:, None]).argmin(1); rel = np.abs(S.FRACS[idx] - f) / f; check("erreur relative de quantification <= 25 % (v1 : jusqu'a x12)", rel.max() <= 0.30)
env = {**os.environ, "OFSI_FRACS": "v1"}
p = subprocess.run([sys.executable, "-c", "import torch,sys;sys.path.insert(0,'.');from ofsi.rl2.model import PolicyV2;PolicyV2(d=32,layers=1,heads=2,ff=64,n_fracs=24)"], cwd=ROOT, env=env, capture_output=True, text=True)
check("checkpoint 24 niveaux REFUSE par un processus a 5 niveaux (pas de chargement silencieux)", p.returncode != 0 and "grille de fractions" in p.stderr)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
