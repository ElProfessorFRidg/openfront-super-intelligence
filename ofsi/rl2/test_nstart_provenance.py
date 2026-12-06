"""STR-085 : OFSI_NSTART_FIX (et les autres drapeaux d'integrite) entrent dans la provenance : valeur demandee ET effective ; flag oppose -> empreinte differente."""
import os, sys, pathlib, subprocess, json
ROOT = pathlib.Path(__file__).resolve().parents[2]
CODE = "import json; from ofsi.rl2 import eval_resume as E; print(json.dumps(E.perf_provenance(), sort_keys=True))"
def prov(**env):
    e = {**os.environ, "PYTHONPATH": str(ROOT), **env}
    r = subprocess.run([sys.executable, "-c", CODE], capture_output=True, text=True, env=e, cwd=ROOT, timeout=300); assert r.returncode == 0, r.stderr[-400:]
    return json.loads(r.stdout.strip().splitlines()[-1])
def test_flag_in_profile_requested_and_effective():
    a = prov(OFSI_NSTART_FIX="1"); b = prov(OFSI_NSTART_FIX="0")
    assert a["flags"]["OFSI_NSTART_FIX"] == "1" and b["flags"]["OFSI_NSTART_FIX"] == "0"
    assert a["effective"]["OFSI_NSTART_FIX"] is True and b["effective"]["OFSI_NSTART_FIX"] is False, (a["effective"], b["effective"])
    assert a != b                                                                       # manifeste different -> reprise incompatible refusee (garde STR-044/063)
def test_default_effective_integrity_flags_on():
    a = prov(); assert a["effective"] == {"OFSI_MASKSTOP": True, "OFSI_PARAMMASK": True, "OFSI_NSTART_FIX": True}, a["effective"]
    b = prov(OFSI_MASKSTOP="0", OFSI_PARAMMASK="0"); assert b["effective"]["OFSI_MASKSTOP"] is False and b["effective"]["OFSI_PARAMMASK"] is False
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
