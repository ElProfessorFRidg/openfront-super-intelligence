"""STR-063 : la voie d'execution effective entre dans le manifeste ; une reprise avec une autre voie est refusee. Usage : PYTHONPATH=. python ofsi/rl2/test_perf_provenance.py"""
import os, sys, json, tempfile, pathlib, types
from ofsi.rl2 import eval_resume as R

def args(): return types.SimpleNamespace(agent="teacher5", horizon=10, seed0=1, maps="Onion", bots="8", difficulties="Easy", games=1)
def manifest(env):
    old = {k: os.environ.get(k) for k in env}
    try:
        for k, v in env.items(): (os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v))
        return R.make_manifest(args(), [{"_id": 1}])
    finally:
        for k, v in old.items(): (os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v))

def refused(m_old, m_new):
    d = pathlib.Path(tempfile.mkdtemp()); part, meta = d / "x.partial.jsonl", d / "x.meta.json"
    R.load_partial(part, meta, m_old); part.write_text(json.dumps({"spec": {"_id": 1}, "ok": 1}) + "\n")
    try: R.load_partial(part, meta, m_new); return False
    except R.ResumeRefused: return True

def test():
    base = manifest({"OFSI_FAST": None}); assert base["perf"]["flags"]["OFSI_FAST"] == "1", "defaut effectif enregistre"
    assert manifest({"OFSI_FAST": None}) == base, "manifeste stable"
    off = manifest({"OFSI_FAST": "0"}); assert off["perf"]["flags"]["OFSI_FAST"] == "0"
    assert refused(base, off), "reprise refusee si OFSI_FAST change"
    assert refused(base, manifest({"OFSI_MAPCACHE_LEGACY": "1"})), "refus si MAPCACHE_LEGACY change"
    assert refused(base, manifest({"OFSI_NATIVE": "1"})), "refus si OFSI_NATIVE change"
    assert not refused(base, manifest({})), "meme voie : reprise acceptee"
    assert len(base["perf"]["adapter_sha256"]) == 64
    print("PASS perf provenance (6 verifications)")
test()

def test2():
    m = manifest({})["perf"]
    assert m["executed_daemon_sha256"] and len(m["executed_daemon_sha256"]) == 64, "hash du daemon reellement execute"
    assert "OFSI_INFER_THREADS" in m["flags"] and manifest({"OFSI_INFER_THREADS": "1"})["perf"]["flags"]["OFSI_INFER_THREADS"] == "1"
    assert isinstance(m["engine_dirty"], bool)
    print("PASS provenance executed_daemon/engine_dirty/INFER_THREADS (STR-065)")
test2()
