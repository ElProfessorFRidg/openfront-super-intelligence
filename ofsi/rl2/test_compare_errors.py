"""PROOF_MATRIX R9 : compare_big levait KeyError: 'survit' si un JSON contenait une ligne `error` (partie en echec technique). Verifie, sur fixtures synthetiques :
(1) sans erreur : sortie IDENTIQUE a celle de la version precedente (comptes, McNemar) ; (2) erreur d'un cote : REFUS code 8 (plus de KeyError) avec la graine citee ;
(3) --allow-errors : la PAIRE est exclue des deux cotes (comptes sur n-1 paires) ; (4) toutes les paires en erreur + --allow-errors : code 9, pas de division par zero.
Usage : PYTHONPATH=. python ofsi/rl2/test_compare_errors.py"""
import sys, json, io, pathlib, tempfile, contextlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import compare_big as CB


def part(i, win, surv, err=False):
    spec = {"map": "Europe", "bots": 20, "difficulty": "Medium", "_seed": f"bg{70000000 + i:08d}", "_id": i}
    if err: return {"spec": spec, "error": "RuntimeError: demon termine"}
    return {"spec": spec, "win": win, "survit": surv, "end": "win" if win else ("horizon" if surv else "dead"), "tick": 1000 + i, "part_territoire": 0.1 * win + 0.01 * i}


def write(rows, d, name):
    p = pathlib.Path(d) / name; p.write_text(json.dumps({"horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "parties": rows})); return str(p)


def run(argv):
    out = io.StringIO(); code = 0
    with contextlib.redirect_stdout(out):
        try: CB.main(argv)
        except SystemExit as e: code = e.code or 0
    return code, out.getvalue()


d = tempfile.mkdtemp()
ref = [part(i, i % 2 == 0, i % 3 != 0) for i in range(1, 11)]; cand = [part(i, i % 3 == 0, True) for i in range(1, 11)]
a, b = write(ref, d, "ref.json"), write(cand, d, "cand.json")
c0, o0 = run([a, b]); assert c0 == 0 and "10 parties appariees" in o0, o0
assert "victoire: ref 5/10  cand 3/10" in o0 and "survie: ref 7/10  cand 10/10" in o0, o0
cand_e = list(cand); cand_e[3] = part(4, 0, 0, err=True); be = write(cand_e, d, "cand_err.json")
c1, o1 = run([a, be]); assert c1 == 8 and "bg70000004 (cand)" in o1 and "KeyError" not in o1, (c1, o1)
c2, o2 = run([a, be, "--allow-errors"]); assert c2 == 0 and "9 parties appariees" in o2 and "EXCLUES des deux cotes" in o2, o2
r9 = [r for r in ref if r["spec"]["_id"] != 4]; c9 = [r for r in cand if r["spec"]["_id"] != 4]
_, o9 = run([write(r9, d, "r9.json"), write(c9, d, "c9.json")])
strip = lambda s: [l for l in s.splitlines() if l.startswith(("survie", "victoire", "issues", "part de"))]
assert strip(o2) == strip(o9), (strip(o2), strip(o9))
allerr = [part(i, 0, 0, err=True) for i in range(1, 11)]; c3, o3 = run([a, write(allerr, d, "all.json"), "--allow-errors"]); assert c3 == 9, (c3, o3)
print("PASS compare_big lignes en erreur : sortie inchangee sans erreur, refus code 8, exclusion de la PAIRE avec --allow-errors (= comparaison sans la paire), code 9 si rien a comparer")
