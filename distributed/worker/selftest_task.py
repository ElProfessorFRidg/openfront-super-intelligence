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
    e = OFEnvProc()
    try:
        start = time.monotonic()
        reset = e.reset(map="Onion", seed="selftest1", agents=1, bots=8, difficulty="Easy")
        candidates = e.spawn_candidates()
        spawn = {"type": "spawn", "tile": candidates[len(candidates) // 2], "clientID": reset["agentIds"][0]}
        response = e.step(1, [spawn])
        if not response["ok"]:
            raise RuntimeError(response.get("error") or "echec du spawn")
        ready = time.monotonic()
        tick0 = response["tick"]
        for _ in range(12):
            response = e.step(20)
            if not response["ok"]:
                raise RuntimeError(response.get("error") or "echec d'un pas moteur")
        ticks = response["tick"] - tick0
        if ticks != 240 or response["spawnPhase"] or e.observe(0)["self"]["tiles"] <= 0:
            raise RuntimeError("la partie de test n'a pas avance apres le spawn")
        elapsed = time.monotonic() - ready
        res["checks"]["engine"] = "ok"
        res["ticks_per_s"] = round(ticks / elapsed, 1)
        res["reset_s"] = round(ready - start, 2)
    finally:
        e.close()
    res["ok"] = isinstance(res["checks"].get("torch"), str) and not res["checks"]["torch"].startswith("ECHEC")
except Exception as ex: res["checks"]["engine"] = f"ECHEC {type(ex).__name__}: {ex}"[:300]
print(json.dumps(res)); sys.exit(0 if res["ok"] else 1)
