"""STR-010 : la graine derivee des agents de la ligue est stable entre PROCESSUS (PYTHONHASHSEED different)."""
import os, subprocess, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; vals = set()
for h in ("1", "2", "3", "random"):
    p = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'.'); from ofsi.rl2.league import stable_seed; print(stable_seed('bg62000003'), stable_seed(123))"], cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": h}, capture_output=True, text=True); vals.add(p.stdout.strip())
ok = len(vals) == 1 and "" not in vals; print(("PASS" if ok else "FAIL"), "graine stable entre processus :", vals); sys.exit(0 if ok else 1)
