"""Test : la semantique des champs de classe du moteur est verifiee au demarrage du demon (cause racine de l'erreur Windows `NationNukeBehavior.<instance_members_initializer>`).
1) configuration normale : le demon demarre et reset fonctionne ; 2) tsconfig SABOTEE (useDefineForClassFields=true) : le demon refuse de demarrer (code 3, message explicite), sans lancer de partie."""
import os, sys, json, pathlib, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from ofsi.client import OFEnvProc, ENGINE, NODE
ok = []
def check(name, cond): ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name)
e = OFEnvProc(); r = e.reset(map="Onion", seed="sem1", agents=1, difficulty="Medium"); check("config normale : reset OK", r.get("ok", True)); e.close()
bad = pathlib.Path(tempfile.mkdtemp()) / "bad.json"; bad.write_text(json.dumps({"extends": str(ENGINE / "tsconfig.json"), "compilerOptions": {"useDefineForClassFields": True, "target": "ES2022"}, "include": ["src/**/*", "packages/**/*", "resources/**/*", "osi/**/*"]}))
p = subprocess.run([str(NODE), "--import", "tsx", "osi/daemon.mts"], cwd=ENGINE, stdin=subprocess.DEVNULL, capture_output=True, text=True, env={**os.environ, "TSX_TSCONFIG_PATH": str(bad)}, timeout=180)
check("tsconfig sabotee : le demon refuse de demarrer (code 3)", p.returncode == 3)
check("tsconfig sabotee : message explicite sur stderr", "tsconfig du moteur non appliquee" in p.stderr)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
