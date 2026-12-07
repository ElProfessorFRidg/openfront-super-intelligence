"""STR-085 (reste ouvert) : manifeste explicite de league.py. Deux PROCESSUS (le drapeau est lu a l'import), OFSI_NSTART_FIX=1 puis 0 : le manifeste porte la valeur demandee ET effective,
le profil d'observation et le SHA-256 des fichiers d'agents ; les deux manifestes different. Aucune partie jouee (pas de moteur). Usage : PYTHONPATH=. python ofsi/rl2/test_league_manifest.py"""
import os, sys, json, subprocess, pathlib, tempfile, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
if "--child" in sys.argv:
    sys.path.insert(0, str(ROOT)); from ofsi.rl2.league import league_manifest
    print(json.dumps(league_manifest(["teacher5", sys.argv[-1]]))); sys.exit(0)
with tempfile.NamedTemporaryFile(suffix=".pt", delete=False) as f: f.write(b"faux checkpoint"); ck = f.name
try:
    M = {}
    for flag in ("1", "0"):
        r = subprocess.run([sys.executable, __file__, "--child", ck], cwd=ROOT, capture_output=True, text=True, timeout=120, env={**os.environ, "OFSI_NSTART_FIX": flag, "PYTHONPATH": str(ROOT)})
        assert r.returncode == 0, r.stderr[-800:]; M[flag] = json.loads(r.stdout.strip().splitlines()[-1])
finally: os.unlink(ck)
a, b = M["1"], M["0"]
assert a["perf"]["flags"]["OFSI_NSTART_FIX"] == "1" and a["perf"]["effective"]["OFSI_NSTART_FIX"] is True
assert b["perf"]["flags"]["OFSI_NSTART_FIX"] == "0" and b["perf"]["effective"]["OFSI_NSTART_FIX"] is False and a != b
assert a["agents_sha256"] == {ck: hashlib.sha256(b"faux checkpoint").hexdigest()} and a["obs"] == os.environ.get("OFSI_OBS", "v2") and a["schema"] == 1
print("PASS league_manifest : drapeau NSTART demande/effectif distinct entre processus, SHA des agents, profil d'observation")
