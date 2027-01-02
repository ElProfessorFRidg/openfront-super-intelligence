"""STR-019 : la reference KL de PPO est l'initialisation ORIGINALE (hash enregistre) ; en reprise elle est restauree depuis ce fichier ; si le fichier manque/est altere : REFUS (sauf --re-anchor explicite, trace dans le checkpoint)."""
import os, sys, shutil, pathlib, subprocess, tempfile, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import torch
from ofsi.rl2 import ckpt
from ofsi.rl2.model import PolicyV2
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
T = pathlib.Path(tempfile.mkdtemp()); init = T / "init.pt"; m = PolicyV2(d=32, layers=1, heads=2, ff=64); ckpt.save(str(init), {"model": m.state_dict(), "arch": m.arch, "update": 0, "env_steps": 0, "t_total": 0, "stage": 0, "cur_log": []}, keep=0)
sha_init = hashlib.sha256(init.read_bytes()).hexdigest(); name = "test_ref_" + T.name; run = ROOT / "runs" / name
base = [sys.executable, "ofsi/rl2/ppo2.py", "--name", name, "--envs", "1", "--T", "8", "--max-steps", "12", "--ckpt-every", "1", "--kl-ref", "1.0", "--stage0", "0", "--seed", "3", "--value-warmup", "0"]
def go(extra, budget): return subprocess.run(base + extra + ["--max-decisions", str(budget)], cwd=ROOT, capture_output=True, text=True, timeout=900)
try:
    r = go(["--init", str(init)], 16); check("run initial OK", r.returncode == 0)
    c = ckpt.load(str(run / "ckpt_latest.pt")); sha_arch = c["ref"]["sha256"]; check("checkpoint : reference ARCHIVEE dans le run, rattachee a l'initialisation (source_sha256 = hash de init.pt)", c["ref"]["source_sha256"] == sha_init and pathlib.Path(c["ref"]["path"]).exists())
    r = go(["--resume", "--init", str(init)], 32); check("reprise : reference restauree depuis l'initialisation ORIGINALE", r.returncode == 0 and "reference KL restauree" in r.stdout)
    c = ckpt.load(str(run / "ckpt_latest.pt")); check("apres reprise : meme hash de reference conserve", c["ref"]["sha256"] == sha_arch and not c["ref"]["re_anchor"])
    init.rename(T / "init_deplace.pt")          # le fichier d'initialisation DISPARAIT (migration PC) : la reference ARCHIVEE dans le run suffit
    r = go(["--resume"], 48); c = ckpt.load(str(run / "ckpt_latest.pt")); check("init supprimee : reprise OK depuis la reference ARCHIVEE (meme hash)", r.returncode == 0 and c["ref"]["sha256"] == sha_arch and not c["ref"]["re_anchor"])
    r = go(["--resume"], 64); c = ckpt.load(str(run / "ckpt_latest.pt")); check("DEUX reprises successives : meme reference", r.returncode == 0 and c["ref"]["sha256"] == sha_arch)
    (run / "ref_init.pt").write_bytes(b"corrompu"); r = go(["--resume"], 80); check("reference archivee ALTEREE : reprise REFUSEE", r.returncode != 0 and "introuvable ou alteree" in (r.stdout + r.stderr))
    r = go(["--resume", "--re-anchor"], 80); c = ckpt.load(str(run / "ckpt_latest.pt")); check("--re-anchor : accepte, nouvelle reference ARCHIVEE et tracee", r.returncode == 0 and c["ref"]["re_anchor"] is True and c["ref"]["sha256"] != sha_arch and pathlib.Path(c["ref"]["path"]).exists())
    sha_anchor = c["ref"]["sha256"]; r = go(["--resume"], 96); c = ckpt.load(str(run / "ckpt_latest.pt")); check("apres re-anchor : la reprise suivante n'exige PAS un nouveau re-anchor", r.returncode == 0 and c["ref"]["sha256"] == sha_anchor)
finally: shutil.rmtree(run, ignore_errors=True)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
