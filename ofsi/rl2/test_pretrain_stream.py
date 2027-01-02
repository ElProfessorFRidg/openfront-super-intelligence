"""--stream-rows : (1) un seul groupe = entrainement IDENTIQUE a l'ancien (poids et historique) ; (2) plusieurs groupes : chaque ligne d'entrainement vue une fois par passage, valeurs des lots egales, validation globale egale ;
(3) reprise au milieu d'un passage = execution d'affilee. Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/test_pretrain_stream.py <motif de 3 shards ou plus>"""
import sys, pathlib, types, tempfile; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, torch
from ofsi.rl2 import pretrain as P
torch.set_num_threads(1); pat = sys.argv[1]; tmp = pathlib.Path(tempfile.mkdtemp())
def go(name, epochs=2, **k):
    a = dict(method="bc", data=pat, out=str(tmp / name), epochs=epochs, bs=256, lr=3e-4, loser_weight=1.0, seed=0, ema=.999, steps=0, patience=0, select="total", save_every_epoch=False, dagger_uniform=False, allow_unknown_provenance=True, wm_win_weight=1.0, d_model=32, layers=1, heads=2, ff=64, resume=False); a.update(k)
    P.run(types.SimpleNamespace(**a)); return torch.load(tmp / name / "resume.pt", weights_only=False) if a["resume"] else torch.load(tmp / name / "ckpt_latest.pt", weights_only=False)
def same(x, y): return all(torch.equal(x[k], y[k]) for k in x) and x.keys() == y.keys()
ok = {}
A, B = P.Data(pat), P.StreamData(pat, 1); ok["petits_champs"] = all(np.array_equal(A.D[k], B.D[k]) for k in B.D if k not in P.BIG_FIELDS) and np.array_equal(A.tr, B.tr) and np.array_equal(A.va, B.va) and np.array_equal(A.fut, B.fut)
np.random.seed(1); seen = []; eq = True; n = 0
for idx in B.train_batches(B.tr, 256):
    seen.append(idx); idx = np.sort(idx); n += 1
    if n % 5 == 0:
        for u, v in zip(A.batch(idx, "cpu"), B.batch(idx, "cpu")): eq &= all(torch.equal(u[k], v[k]) for k in u)
ok["lots_egaux"] = eq; ok["chaque_ligne_une_fois"] = np.array_equal(np.sort(np.concatenate(seen)), np.sort(B.tr)); ok["validation_complete"] = np.array_equal(np.sort(np.concatenate(list(B.val_batches(256)))), np.sort(B.va))
r0, r1 = go("ref"), go("un_groupe", stream_rows=10**9); ok["un_groupe_identique"] = same(r0["model"], r1["model"]) and [h["val_total"] for h in r0["pretrain"]["hist"]] == [h["val_total"] for h in r1["pretrain"]["hist"]]
c = go("affilee", 3, stream_rows=1, stream_groups=2, resume=True); go("coupee", 1, stream_rows=1, stream_groups=2, resume=True); d = go("coupee", 3, stream_rows=1, stream_groups=2, resume=True)
ok["reprise_identique"] = same(c["model"], d["model"]) and c["stream_queue"] == d["stream_queue"] and c["hist"] == d["hist"]
print(ok); sys.exit(0 if all(ok.values()) else 1)
