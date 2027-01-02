"""STR-010 : la graine derivee des agents de la ligue est stable entre PROCESSUS (PYTHONHASHSEED different)."""
import os, subprocess, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; vals = set()
for h in ("1", "2", "3", "random"):
    p = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'.'); from ofsi.rl2.league import stable_seed; print(stable_seed('bg62000003'), stable_seed(123))"], cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": h}, capture_output=True, text=True); vals.add(p.stdout.strip())
ok = len(vals) == 1 and "" not in vals; print(("PASS" if ok else "FAIL"), "graine stable entre processus :", vals)
# STR-015 : RNG isole par agent (independance vis-a-vis de l'ordre et des autres agents)
sys.path.insert(0, str(ROOT))
import torch
from ofsi.rl2.league import IsolatedRNG
def draws(order):
    a, b = IsolatedRNG(11), IsolatedRNG(22); outa, outb = [], []
    for who in order:
        if who == "a":
            with a: outa.append(float(torch.rand(1)))
        else:
            with b: outb.append(float(torch.rand(1)))
        torch.rand(5)                                      # bruit : consommation du RNG GLOBAL entre les decisions
    return outa, outb
a1, b1 = draws("aabb" * 3); a2, b2 = draws("abab" * 3)
ok2 = a1 == a2 and b1 == b2 and a1 != b1
print(("PASS" if ok2 else "FAIL"), "RNG isole : sequences identiques quel que soit l'entrelacement et la consommation globale")
sys.exit(0 if (ok and ok2) else 1)
