"""Reserve de confirmation finale (ofsi/rl2/reserved.py) et HOLDOUT_MAPS inchange. Verifie :
(1) HOLDOUT_MAPS identique a la valeur historique (specs du curriculum et des evaluations en cours inchangees) et = DEV_EVAL_MAPS + FINAL_RESERVED_MAPS ; disjoint de TRAIN_MAPS ;
(2) check_eval : cartes finales et graines 82 000 001+ refusees (code 10), bornes exactes (bg82000000 permise, bg82000001 refusee), autorisees avec allow_final ; blocs pre-enregistres NON refuses ;
(3) eval_big.py refuse AVANT tout moteur (sous-processus, code 10) Australia et --seed0 82000000 ; (4) pipeline_real --dry-run ne cite plus de carte finale par defaut.
Usage : PYTHONPATH=. python ofsi/rl2/test_reserved.py"""
import sys, subprocess, pathlib, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from ofsi.rl2 import reserved as Rv, realistic as RL

assert RL.HOLDOUT_MAPS == ["Asia", "SouthAmerica", "GiantWorldMap", "Australia", "MiddleEast"], "HOLDOUT_MAPS ne doit pas changer"
assert not set(RL.HOLDOUT_MAPS) & set(RL.TRAIN_MAPS) and set(Rv.FINAL_RESERVED_MAPS) <= set(RL.HOLDOUT_MAPS) and not set(Rv.DEV_EVAL_MAPS) & set(Rv.FINAL_RESERVED_MAPS)
def refused(*a, **k):
    try: Rv.check_eval(*a, **k); return False
    except Rv.ReservedRefused as e: return e.code == 10
assert refused(["Europe", "Australia"], 20000000, 4) and refused(["MiddleEast"], 1, 1) and refused(["GiantWorldMap"], 1, 1)
assert not refused(["Europe"], 81999999, 1) and refused(["Europe"], 81999999, 2) and refused(["Europe"], 82000000, 1) and not refused(["Europe"], 82999999, 5)
assert not refused(["Australia"], 82000000, 3, allow_final=True)
assert not refused(["NorthAmerica"], 91000000, 300) and Rv.prereg_overlaps(91000001, 91000300) == ["e1e3"] and Rv.prereg_overlaps(1, 100) == []
print("PASS reserved.check_eval (cartes finales, bornes du bloc 82 M, allow_final, blocs pre-enregistres non refuses)", flush=True)
out = tempfile.mkdtemp()
for args in (["--maps", "Australia"], ["--maps", "Europe", "--seed0", "82000000"]):
    r = subprocess.run([sys.executable, "ofsi/rl2/eval_big.py", "--agent", "teacher5", "--games", "1", "--bots", "20", "--horizon", "5", "--workers", "1", "--out", f"{out}/x.json"] + args, cwd=ROOT, capture_output=True, text=True, timeout=120, env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})
    assert r.returncode == 10 and "REFUS (reserve)" in r.stdout and not pathlib.Path(f"{out}/x.json.partial.jsonl").exists(), (args, r.returncode, r.stdout[-400:], r.stderr[-400:])
print("PASS eval_big refuse la reserve finale avant tout moteur (code 10, aucun fichier partiel)", flush=True)
r = subprocess.run([sys.executable, "ofsi/pipeline_real.py", "--name", "t", "--dry-run"], cwd=ROOT, capture_output=True, text=True, timeout=60, env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})
assert r.returncode == 0 and not any(m in r.stdout for m in Rv.FINAL_RESERVED_MAPS) and "Asia,SouthAmerica" in r.stdout, r.stdout[-600:]
print("PASS pipeline_real --dry-run : cartes d'evaluation par defaut = Asia,SouthAmerica (aucune carte finale)", flush=True)
