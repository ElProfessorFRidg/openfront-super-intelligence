"""STR-024/025 : garde SSL (anciens shards refuses), `wh` sauvegarde partout, perte de validation globale avec poids inegaux / denominateur nul. Utilise de petits shards synthetiques v2 (profil 24 joueurs)."""
import sys, os, subprocess, pathlib, tempfile, json
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import numpy as np, torch
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
src = ROOT / "data/demos_v3/shard_1_0000.npz"; T = pathlib.Path(tempfile.mkdtemp()); z = dict(np.load(src)); n = len(z["ep"]); keep = min(n, 400)
old = {k: v[:keep] for k, v in z.items()}; np.savez(T / "old.npz", **old)                                            # shard SANS src/x_* (ancien schema)
new = dict(old); new["src"] = np.zeros((keep, 3), np.int8); new["x_types"] = old["types"].copy(); np.savez(T / "new.npz", **new)
def run(data, *extra, out="o"):
    return subprocess.run([sys.executable, "ofsi/rl2/pretrain.py", "--data", str(data), "--out", str(T / out), "--epochs", "1", "--d-model", "32", "--layers", "1", "--heads", "2", "--ff", "64", "--bs", "64", *extra], cwd=ROOT, capture_output=True, text=True, timeout=600)
r = run(T / "old.npz", "--method", "ssl"); check("SSL sur ancien shard (sans src/x_*) : REFUSE", r.returncode != 0 and "SSL/both REFUSE" in (r.stdout + r.stderr))
r = run(T / "old.npz", "--method", "bc"); check("BC pur sur ancien shard : accepte", r.returncode == 0)
r = run(T / "new.npz", "--method", "both", "--loser-weight", "0.5", out="w"); check("both sur shard schema 2 : accepte", r.returncode == 0)
from ofsi.rl2 import ckpt
c = ckpt.load(str(T / "w" / "ckpt_latest.pt")); check("checkpoint final : tete du modele du monde `wh` sauvegardee", "wh" in c and len(c["wh"]) > 0)
rep = json.load(open(T / "w" / "pretrain_report.json")); h = rep["hist"][0]; check("perte globale et NLL uniforme journalisees", h.get("val_bc_global") is not None and h.get("val_nll_uniforme") is not None)
r = run(T / "old.npz", "--method", "bc", "--loser-weight", "0", out="z"); check("poids de validation tous nuls : metrique ponderee INDISPONIBLE signalee (pas de 0 trompeur)", r.returncode == 0 and "perte ponderee indisponible" in r.stdout)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
