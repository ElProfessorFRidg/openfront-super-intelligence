"""Banc ENTRAINEMENT et INFERENCE de PolicyV2 : plusieurs tailles de modele, CPU contre GPU, sur de VRAIES decisions (shard de collecte).
Le pas mesure est celui de pretrain.py --method bc (meme perte, AdamW, clip, autocast bf16 sur GPU), SANS lecture disque ni validation : borne haute du debit d'entrainement reel.
Ce banc ne dit RIEN de la force des modeles, seulement de leur cout. Le dernier champ `perte_*` verifie que le pas calcule bien quelque chose de fini.
  OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python perf/train_bench.py SHARD.npz [--devices cpu,cuda] [--sizes 128x4,256x6] [--bs 256] [--steps 20] [--out f.json]"""
import argparse, json, pathlib, platform, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, torch, torch.nn as nn


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("shard"); ap.add_argument("--devices", default="cpu,cuda"); ap.add_argument("--sizes", default="128x4,192x6,256x6,384x8", help="d x couches ; ff = 4d, tetes = d/32")
    ap.add_argument("--bs", type=int, default=256); ap.add_argument("--steps", type=int, default=20); ap.add_argument("--warmup", type=int, default=3); ap.add_argument("--threads", type=int, default=0); ap.add_argument("--max-s", type=float, default=90, help="temps maximal par mesure"); ap.add_argument("--out", default=None)
    a = ap.parse_args()
    from ofsi.rl2 import model as Mo
    from ofsi.rl2.pretrain import Data
    if a.threads: torch.set_num_threads(a.threads)
    data = Data(a.shard, val_frac=0.01); rng = np.random.default_rng(0); R = []
    env = {"torch": torch.__version__, "cuda": torch.cuda.is_available(), "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None, "threads": torch.get_num_threads(), "os": platform.platform(), "decisions": int(data.n), "bs": a.bs}
    print(json.dumps(env), flush=True)
    for dev in a.devices.split(","):
        if dev == "cuda" and not torch.cuda.is_available(): print("cuda ABSENT : ignore", flush=True); continue
        sync = torch.cuda.synchronize if dev == "cuda" else (lambda: None)
        for size in a.sizes.split(","):
            d, n = map(int, size.split("x")); torch.manual_seed(0); rng = np.random.default_rng(0)
            r = {"device": dev, "taille": size}
            try:
                if dev == "cuda": torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()
                m = Mo.PolicyV2(d=d, layers=n, heads=max(1, d // 32), ff=4 * d).to(dev); opt = torch.optim.AdamW(m.parameters(), lr=3e-4, weight_decay=1e-4); r["params_M"] = round(sum(p.numel() for p in m.parameters()) / 1e6, 2)
                bt = [data.batch(np.sort(rng.integers(0, data.n, a.bs)), dev)[:2] for _ in range(4)]; L = []
                def step(i):
                    o, act = bt[i % 4]
                    with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=dev == "cuda"): loss = -m.act(o, actions=act)["logp"].float().mean()
                    opt.zero_grad(set_to_none=True); loss.backward(); nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); L.append(loss.detach())
                m.train(); [step(i) for i in range(a.warmup)]; sync(); t = time.perf_counter(); k = 0
                while k < a.steps and time.perf_counter() - t < a.max_s: step(k); k += 1
                sync(); dt = (time.perf_counter() - t) / k
                r.update(pas=k, ms_par_pas=round(1000 * dt, 1), decisions_par_s=round(a.bs / dt), perte_debut=round(float(L[0]), 3), perte_fin=round(float(L[-1]), 3))
                m.eval()
                for b in (1, 16):
                    o = {q: v[:b] for q, v in bt[0][0].items()}
                    with Mo.infer_ctx():
                        [m.act(o) for _ in range(3)]; sync(); t = time.perf_counter(); [m.act(o) for _ in range(20)]; sync(); r[f"inference_b{b}_ms"] = round(50 * (time.perf_counter() - t), 2)
                if dev == "cuda": r["vram_max_go"] = round(torch.cuda.max_memory_allocated() / 2**30, 2)
            except RuntimeError as e: r["erreur"] = str(e)[:160]                      # ex. memoire GPU insuffisante : on continue avec la taille suivante
            m = opt = bt = None; R.append(r); print(json.dumps(r), flush=True)
    if a.out: pathlib.Path(a.out).write_text(json.dumps({"env": env, "resultats": R}, indent=1))


if __name__ == "__main__": main()
