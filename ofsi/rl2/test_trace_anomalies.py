"""Fixtures synthetiques : vrais positifs (chute, effondrement de reserve, or dormant, stagnation, transport massif) et FAUX positifs (partie saine = aucun evenement) pour le detecteur de traces."""
import sys, json, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.trace_anomalies import detect
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
def rec(step, tiles, troops, gold, actions=()): return {"step": step, "tick": step * 20, "avant": {"tiles": tiles, "troops": troops, "max": 1_000_000, "gold": gold, "units": {}}, "actions": [{"type": t, "fraction": f} for t, f in actions]}
def write(rows):
    p = pathlib.Path(tempfile.mkdtemp()) / "t.jsonl"; p.write_text("\n".join(json.dumps(r) for r in [{"meta": {"agent": "x", "seed": "s", "map": "M", "bots": 20}}] + rows) + "\n"); return str(p)
sain = [rec(i, 5000 + 20 * i, 300_000 + 100 * i, 1000 + 50 * i, [("ATTACK_NEUTRAL", 0.01)] if i % 3 == 0 else []) for i in range(120)]
check("partie saine : aucun evenement", detect(write(sain)) == [])
chute = [rec(i, 20000, 500000, 1000) for i in range(10)] + [rec(10 + i, 20000 - 3000 * i, 500000, 1000) for i in range(1, 6)]
check("chute de territoire detectee", any(e["type"] == "chute_territoire" for e in detect(write(chute))))
eff = [rec(i, 8000 + i, 600_000, 1000) for i in range(5)] + [rec(5, 8005, 200_000, 1000)]
eff[4]["actions"] = [{"type": "BOAT", "fraction": 0.68}]; ev = detect(write(eff))
check("effondrement de reserve + transport massif detectes", {"effondrement_reserve", "transport_massif"} <= {e["type"] for e in ev})
dorm = [rec(i, 5000 + 30 * i, 300_000, 500_000) for i in range(40)]
check("or dormant detecte", any(e["type"] == "or_dormant" for e in detect(write(dorm))))
stag = [rec(i, 5000, 300_000, 1000) for i in range(70)]
check("stagnation detectee", any(e["type"] == "stagnation" for e in detect(write(stag))))
trace = "traces/str003_bcv5_final_Europe20_bg62000003.jsonl"
if pathlib.Path(trace).exists():
    types = {e["type"] for e in detect(trace)}; check("cas bg62000003 : chute de territoire ET effondrement de reserve ET transport massif", {"chute_territoire", "effondrement_reserve", "transport_massif"} <= types)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
