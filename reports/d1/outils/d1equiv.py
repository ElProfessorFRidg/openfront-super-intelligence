#!/usr/bin/env python3
"""Compare les sorties d'équivalence (tâches d1eq4_<machine>_<bras>) aux bruts d'identité du cloud (reports/d1/ident_<bras>_1.json).
N'affiche QUE « identique » / « différent » / « en attente » par machine et par bras (aucune issue). Met à jour reports/d1/machines.md
n'est PAS fait ici : le résultat est imprimé, la session l'écrit."""
import json, os, pathlib, subprocess, sys, tempfile
sys.path.insert(0, "/home/user/openfront-super-intelligence")
from ofsi.rl2.d1_verdict import IDENT_KEYS

COORD = "https://ofsi.57.128.183.60.sslip.io"; TOK = os.environ.get("OPEN_SI_ADMIN_TOKEN", "")
REF = pathlib.Path("/home/user/openfront-super-intelligence/reports/d1")


def api(path):
    r = subprocess.run(["curl", "-s", "-f", "-m", "60", "-H", f"Authorization: Bearer {TOK}", f"{COORD}{path}"], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout else None


def artifacts_of(tid):
    t = api(f"/api/v1/tasks/{tid}") or {}
    res = t.get("result") or {}
    arts = res.get("artifacts") or t.get("artifacts") or []
    return t.get("status"), arts


def compare(ref_path, got):
    ref = {p["spec"]["_seed"]: p for p in json.loads(ref_path.read_text())["parties"]}
    g = {p["spec"]["_seed"]: p for p in got.get("parties", [])}
    if set(ref) != set(g): return "différent (graines différentes)"
    if any("error" in p for p in g.values()): return "différent (parties en erreur)"
    bad = [s for s in ref if any(ref[s].get(k) != g[s].get(k) for k in IDENT_KEYS)]
    return "identique" if not bad else f"différent ({len(bad)} graine(s))"


def main(machines):
    for m in machines:
        for arm in ("it4", "it3"):
            tid = f"d1eq4_{m}_{arm}"; st, arts = artifacts_of(tid)
            if st != "succeeded": print(f"{m} {arm} : {st or 'inconnue'}"); continue
            sha = next((a.get("sha") for a in arts if str(a.get("name", "")).endswith(f"d1eq_{m}_{arm}.json")), None)
            if not sha: print(f"{m} {arm} : sortie introuvable ({[a.get('name') for a in arts]})"); continue
            with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f: dst = f.name
            subprocess.run(["curl", "-s", "-f", "-m", "120", "-H", f"Authorization: Bearer {TOK}", "-o", dst, f"{COORD}/api/v1/artifacts/{sha}"])
            print(f"{m} {arm} : {compare(REF / f'ident_{arm}_1.json', json.loads(pathlib.Path(dst).read_text()))}")
            os.unlink(dst)


if __name__ == "__main__": main(sys.argv[1].split(","))
