#!/usr/bin/env python3
"""Audit aveugle d'équivalence it3 (amendement 2) : compare chaque partie d'audit à la partie du même k fusionnée pour le verdict
(jouée par l'autre machine). N'imprime QUE des compteurs (identiques / différents / en attente) par sens. Jamais fusionné."""
import json, sys, importlib.util, pathlib
D = pathlib.Path("/home/user/ofsi-worker/d1")
spec = importlib.util.spec_from_file_location("m", D / "d1merge.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from ofsi.rl2.d1_verdict import IDENT_KEYS
seeds = json.loads((D / "audit_seeds.json").read_text()); rows = m.load_rows(m.part_path("it3"))
for tag, ks in (("msi", seeds["msi_rejoue"]), ("cloud", seeds["cloud_rejoue"])):
    same = diff = wait = 0
    for k in ks:
        tid = f"d1audit_it3_k{k:04d}_{tag}"; t = m.api(f"/api/v1/tasks/{tid}")
        if t.get("status") != "succeeded" or k not in rows: wait += 1; continue
        arts = (t.get("result") or {}).get("artifacts") or t.get("artifacts") or []
        sha = next((a.get("sha") for a in arts if str(a.get("name", "")).endswith(f"d1audit_it3_k{k:04d}.json")), None)
        if not sha: wait += 1; continue
        import tempfile, subprocess, os
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f: dst = f.name
        subprocess.run(["curl", "-s", "-f", "-m", "120", "-H", f"Authorization: Bearer {m.TOK}", "-o", dst, f"{m.COORD}/api/v1/artifacts/{sha}"], check=True)
        p = json.loads(pathlib.Path(dst).read_text())["parties"][0]; os.unlink(dst)
        if any(p.get(x) != rows[k].get(x) for x in IDENT_KEYS): diff += 1
        else: same += 1
    print(f"audit rejoué par {tag} : identiques {same}, différents {diff}, en attente {wait} (sur {len(ks)})")
