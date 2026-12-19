"""Garde-fous checkpoints : poids non finis refuses sans toucher au dernier bon checkpoint."""
import sys, os, tempfile, pathlib, torch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import ckpt
d = tempfile.mkdtemp(); p = os.path.join(d, "ckpt_latest.pt")
good = {"model": {"w": torch.ones(3)}, "update": 5, "arch": {}}; ckpt.save(p, good); h = open(p + ".sha256").read()
try: ckpt.save(p, {"model": {"w": torch.tensor([1.0, float("nan"), 2.0])}, "update": 6, "arch": {}}); ok = False
except RuntimeError: ok = True
assert ok, "un modele NaN a ete accepte"
assert open(p + ".sha256").read() == h and torch.equal(ckpt.load(p)["model"]["w"], torch.ones(3)), "le bon checkpoint a ete modifie"
assert not os.path.exists(os.path.join(d, "ckpt_u000006.pt")); print("PASS : NaN refuse, checkpoint precedent intact (2/2)")
