"""Micro-banc de l'INFERENCE seule (hors moteur) sur des observations REELLES enregistrees par perf/py_phase_probe.py --record.
Mesure ms/appel de collate + model.act (echantillonne, comme NeuralAgent/ppo2) selon threads torch, taille de batch et variantes (OFSI_FASTINF / OFSI_PACKENC lus a l'import de model).
Usage : python perf/infer_bench.py CKPT obs.pkl[,obs2.pkl] [--threads 1,2,4] [--batch 1,4] [--reps 1] [--split]"""
import sys, time, pickle, pathlib, argparse, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np
import torch


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ckpt"); ap.add_argument("obs"); ap.add_argument("--threads", default="1"); ap.add_argument("--batch", default="1"); ap.add_argument("--reps", type=int, default=1); ap.add_argument("--split", action="store_true")
    a = ap.parse_args()
    from ofsi.rl2 import ckpt as C, model as Mo
    m = C.build_model(C.load(a.ckpt, "cpu"), "cpu").eval()
    obs = [o for f in a.obs.split(",") for o in pickle.load(open(f, "rb")) if o is not None]
    for th in [int(x) for x in a.threads.split(",")]:
        torch.set_num_threads(th)
        for bs in [int(x) for x in a.batch.split(",")]:
            batches = [obs[i:i + bs] for i in range(0, len(obs) - bs + 1, bs)]
            with Mo.infer_ctx():
                for b in batches[:3]: m.act(Mo.collate(b, "cpu"))                # echauffement
            torch.manual_seed(0); tc = ta = te = 0.0; n = 0
            for _ in range(a.reps):
                for b in batches:
                    t0 = time.perf_counter(); bt = Mo.collate(b, "cpu"); t1 = time.perf_counter()
                    with Mo.infer_ctx():
                        if a.split: m.encode(bt); t2 = time.perf_counter()
                        m.act(bt)
                    t3 = time.perf_counter(); tc += t1 - t0; ta += t3 - (t2 if a.split else t1); te += (t2 - t1) if a.split else 0.0; n += 1
            r = {"threads": th, "batch": bs, "appels": n, "collate_ms": round(1000 * tc / n, 3), "act_ms": round(1000 * ta / n, 3), "act_ms_par_obs": round(1000 * ta / n / bs, 3), "fastinf": Mo.FASTINF, "packenc": Mo.PACKENC}
            if a.split: r["encode_ms"] = round(1000 * te / n, 3)
            print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
