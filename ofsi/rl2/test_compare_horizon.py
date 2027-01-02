"""STR-073 : compare_big refuse deux horizons differents (code 6) sauf --allow-horizon-mismatch. PYTHONPATH=. python ofsi/rl2/test_compare_horizon.py"""
import json, sys, tempfile, pathlib, io, contextlib
from ofsi.rl2 import compare_big as C
def mk(h, wins):
    ps = [{"spec": {"_id": i, "map": "Europe", "bots": 20, "difficulty": "Medium", "seed": f"s{i}"}, "survit": True, "win": bool(w), "end": "win" if w else "horizon", "part_territoire": 0.1, "tick": 100, "rang": 1} for i, w in enumerate(wins)]
    return {"horizon": h, "obs_profile": "v3", "spawnfeat": "share", "parties": ps}
d = pathlib.Path(tempfile.mkdtemp()); a, b, c = d / "a.json", d / "b.json", d / "c.json"
json.dump(mk(1000, [1, 0, 1, 0] * 3), open(a, "w")); json.dump(mk(2500, [1, 0, 1, 0] * 3), open(b, "w")); json.dump(mk(1000, [0, 1, 1, 0] * 3), open(c, "w"))
try: C.main([str(a), str(b)]); ok = False
except SystemExit as e: ok = e.code == 6
assert ok, "horizons differents : refus attendu (code 6)"
with contextlib.redirect_stdout(io.StringIO()) as out:
    try: C.main([str(a), str(b), "--allow-horizon-mismatch"])
    except SystemExit: pass
assert "NON COMPARABLE" in out.getvalue(), "override etiquete"
with contextlib.redirect_stdout(io.StringIO()) as out2:
    try: C.main([str(a), str(c)])
    except SystemExit as e: raise AssertionError("meme horizon : pas de refus") from e
print("PASS compare_big refuse les horizons differents (STR-073)")
