"""STR-023 : en BC pur le second encodage (`model.encode(o)` apres `model.act`) est inutile. Verifie (1) pertes et gradients IDENTIQUES avec/sans le second encodage, (2) mesure le gain de temps (CPU, memes lots, plusieurs repetitions)."""
import sys, time, pathlib, glob
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import numpy as np, torch
from ofsi.rl2.pretrain import Data
from ofsi.rl2.model import PolicyV2
torch.set_num_threads(2); data = Data(str(ROOT / "data/demos_v3/shard_1_0000.npz")); torch.manual_seed(0)
m = PolicyV2(d=64, layers=2, heads=4, ff=128); idx = np.sort(data.tr[:128]); o, act, _ = data.batch(idx, "cpu"); w = torch.ones(len(idx))
def step(extra):
    m.zero_grad(); r = m.act(o, actions=act)
    if extra: m.encode(o)                                  # ancien comportement : 2e encodage inutile en BC
    loss = -(r["logp"].float() * w).sum() / w.sum(); loss.backward(); return float(loss), [p.grad.clone() for p in m.parameters() if p.grad is not None]
l1, g1 = step(True); l2, g2 = step(False)
ok1 = abs(l1 - l2) < 1e-7 and all(torch.equal(a, b) for a, b in zip(g1, g2)); print(("PASS" if ok1 else "FAIL"), f"perte et gradients identiques avec/sans 2e encodage (perte {l1:.6f})")
def bench(extra, n=6):
    ts = []
    for _ in range(n): t0 = time.perf_counter(); step(extra); ts.append(time.perf_counter() - t0)
    return float(np.median(ts))
bench(True, 2); bench(False, 2); a, b = bench(True), bench(False); print(f"temps median par lot de 128 : avec 2e encodage {a * 1000:.0f} ms ; sans {b * 1000:.0f} ms ; gain {100 * (1 - b / a):.0f} % (CPU, 2 threads, charge variable : indicatif)")
sys.exit(0 if ok1 else 1)
