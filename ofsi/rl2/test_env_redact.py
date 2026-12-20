"""Fuite du jeton coordinateur dans les bruts publics (f7e1997c, reports/d2bis/identite/*_local.json).
PYTHONPATH=. python ofsi/rl2/test_env_redact.py"""
import pathlib, re
from ofsi.rl2.env_redact import ofsi_env, MASQUE
e = ofsi_env({"OFSI_COORD_TOKEN": "abc", "OFSI_API_KEY": "k", "OFSI_ADMIN_PIN": "1234", "OFSI_OBS": "v3", "OFSI_COORD_URL": "https://x", "HOME": "/r"})
assert e == {"OFSI_ADMIN_PIN": MASQUE, "OFSI_API_KEY": MASQUE, "OFSI_COORD_TOKEN": MASQUE, "OFSI_COORD_URL": "https://x", "OFSI_OBS": "v3"}, e
# aucun site de capture ne doit recopier os.environ brut
root = pathlib.Path(__file__).resolve().parent
raw = re.compile(r"for k, v in (sorted\()?(os\.environ|env)\.items\(\)\)? if k\.startswith\(\"OFSI_\"\)")   # 20/12 : aussi sans sorted() (ofal/naval_track_identity.py, champ profil, manque par la premiere version)
bad = [str(p.relative_to(root)) for p in root.rglob("*.py") if p.name != "env_redact.py" and raw.search(p.read_text(encoding="utf-8", errors="ignore"))]
assert not bad, f"capture brute de OFSI_* (jeton publie) : {bad}"
print("env_redact OK")
