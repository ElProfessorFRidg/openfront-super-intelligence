"""Auto-test d'une version (deploiement canari) : imports, PyTorch, puis une VRAIE partie courte sur le moteur officiel (reset + pas), debit mesure.
Execute depuis le dossier de la version (code du bundle + moteur lie). Derniere ligne de sortie = JSON du resultat."""
import json, os, sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
res = {"ok": False, "checks": {}}
try:
    import numpy, torch; res["checks"]["torch"] = torch.__version__; res["checks"]["cuda"] = bool(torch.cuda.is_available())
except Exception as e: res["checks"]["torch"] = f"ECHEC {e}"
try:
    from ofsi.client import OFEnvProc
    e = OFEnvProc(); t = time.time(); r = e.reset(map="Onion", seed="selftest1", agents=1, bots=8, difficulty="Easy"); c = e.spawn_candidates()
    r = e.step(1, [{"type": "spawn", "tile": c[len(c) // 2]}]); t1 = time.time(); tick0 = r["tick"]
    for _ in range(10): r = e.step(20)
    dt = time.time() - t1; e.close(); res["checks"]["engine"] = "ok"; res["ticks_per_s"] = round((r["tick"] - tick0) / dt, 1); res["reset_s"] = round(t1 - t, 2)
    res["ok"] = isinstance(res["checks"].get("torch"), str) and not res["checks"]["torch"].startswith("ECHEC")
except Exception as ex: res["checks"]["engine"] = f"ECHEC {type(ex).__name__}: {ex}"[:300]
print(json.dumps(res)); sys.exit(0 if res["ok"] else 1)
