"""Benchmark materiel reproductible (categorie 04). Charges de travail FIXES et versionnees (BENCH_VERSION), plusieurs repetitions, mediane + etendue.
Mesures : CPU par coeur (1..N processus -> mise a l'echelle), memoire (bande passante de copie), disque (ecriture fsync + lecture), GPU (matmul CUDA, si torch.cuda),
moteur OpenFront (partie courte via selftest_task, si installe). Rien n'est applique : ce module MESURE et rapporte.
Usage : python -m distributed.worker.bench [--quick] [--out f.json] ; ou tache `script` (liste blanche) avec args ["--out", "runs/bench_result.json"].
Derniere ligne de sortie = JSON du resultat. Un echantillon n'est une preuve de rien : les ecarts entre repetitions sont fournis (spread)."""
import argparse, json, multiprocessing as mp, os, pathlib, platform, statistics, subprocess, sys, tempfile, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))      # lancee comme script (tache `script`) : la racine du projet doit etre importable
BENCH_VERSION = 1
WORKLOADS = {"cpu": "boucle entiere deterministe 2e6 iterations/pas", "mem": "copie bytearray 64 Mo", "disk": "ecriture fsync + relecture 64 Mo", "gpu": "matmul float32 4096x4096 (batch 1)", "engine": "selftest_task (partie reelle courte)"}


def _spin(n):
    t = time.perf_counter(); x = 0
    for i in range(n): x = (x * 31 + i) & 0xFFFFFFFF
    return n / (time.perf_counter() - t)


def _cpu_worker(args): return _spin(args)


def _med(v): return {"median": round(statistics.median(v), 3), "min": round(min(v), 3), "max": round(max(v), 3), "n": len(v)} if v else None


def bench_cpu(max_procs, quick=False, repeats=3):
    """Debit (millions d'iterations/s) par processus pour 1, 2, 4... max_procs processus simultanes : la baisse du debit par processus = saturation reelle."""
    n = 400_000 if quick else 2_000_000; counts = sorted({c for c in (1, 2, 4, 8, 16, 32, 64) if c < max_procs} | {max(1, max_procs)}); out = []
    for c in counts:
        agg = []; per = []
        for _ in range(repeats):
            with mp.Pool(c) as pool: r = pool.map(_cpu_worker, [n] * c)
            per.append(statistics.mean(r) / 1e6); agg.append(sum(r) / 1e6)
        out.append({"procs": c, "per_proc_mips": _med(per), "total_mips": _med(agg)})
    base = out[0]["per_proc_mips"]["median"]
    for o in out: o["efficiency"] = round(o["per_proc_mips"]["median"] / base, 3) if base else None
    return {"workload": WORKLOADS["cpu"] if not quick else WORKLOADS["cpu"].replace("2e6", "4e5"), "scaling": out}


def bench_mem(quick=False, repeats=3):
    sz = (8 if quick else 64) * 2**20; src = bytearray(sz); r = []
    for _ in range(repeats):
        t = time.perf_counter(); dst = bytearray(src); r.append(sz / (time.perf_counter() - t) / 2**30); del dst
    return {"workload": WORKLOADS["mem"], "copy_gib_s": _med(r)}


def bench_disk(quick=False, repeats=3, where=None):
    sz = (8 if quick else 64) * 2**20; buf = os.urandom(1 << 20); w = []; rd = []
    for _ in range(repeats):
        with tempfile.NamedTemporaryFile(dir=where, delete=False) as f:
            p = f.name; t = time.perf_counter()
            for _ in range(sz >> 20): f.write(buf)
            f.flush(); os.fsync(f.fileno()); w.append(sz / (time.perf_counter() - t) / 2**20)
        t = time.perf_counter()
        with open(p, "rb") as f:
            while f.read(1 << 20): pass
        rd.append(sz / (time.perf_counter() - t) / 2**20); os.unlink(p)      # relecture possiblement servie par le cache OS : signale dans la note
    return {"workload": WORKLOADS["disk"], "write_mib_s": _med(w), "read_mib_s": _med(rd), "note": "la lecture peut venir du cache de l'OS"}


def bench_gpu(quick=False, repeats=3):
    try:
        import torch
        if not torch.cuda.is_available(): return {"available": False, "reason": "torch.cuda indisponible"}
        n = 2048 if quick else 4096; a = torch.randn(n, n, device="cuda"); b = torch.randn(n, n, device="cuda"); torch.matmul(a, b); torch.cuda.synchronize(); r = []
        for _ in range(repeats):
            t = time.perf_counter()
            for _ in range(10): torch.matmul(a, b)
            torch.cuda.synchronize(); r.append(10 * 2 * n ** 3 / (time.perf_counter() - t) / 1e9)
        cpu = torch.randn(n, n); t = time.perf_counter(); torch.matmul(cpu, cpu); c = 2 * n ** 3 / (time.perf_counter() - t) / 1e9
        return {"available": True, "device": torch.cuda.get_device_name(0), "workload": WORKLOADS["gpu"], "gflops": _med(r), "cpu_gflops_same_op": round(c, 1)}
    except ImportError: return {"available": False, "reason": "torch absent"}
    except Exception as e: return {"available": False, "reason": f"{type(e).__name__}: {e}"[:200]}


def bench_engine(root):
    from distributed.common.protocol import hidden_kwargs
    st = pathlib.Path(root) / "distributed/worker/selftest_task.py"
    if not st.exists(): return {"available": False, "reason": "selftest_task.py absent"}
    try:
        r = subprocess.run([sys.executable, str(st)], capture_output=True, text=True, timeout=300, cwd=root, **hidden_kwargs())
        d = json.loads(r.stdout.strip().splitlines()[-1])
        return {"available": d.get("checks", {}).get("engine") == "ok", "ticks_per_s": d.get("ticks_per_s"), "reset_s": d.get("reset_s"), "checks": d.get("checks"), "workload": WORKLOADS["engine"], "note": "1 seule partie : pas d'etendue"}
    except Exception as e: return {"available": False, "reason": f"{type(e).__name__}: {e}"[:200]}


def run(quick=False, with_engine=True, where=None, root=None):
    from distributed.worker import hw as HW
    root = root or str(pathlib.Path(__file__).resolve().parents[2]); logical = os.cpu_count() or 1; phys = HW.physical_cores() or logical; t0 = time.time()
    res = {"bench_version": BENCH_VERSION, "t": t0, "quick": quick, "host": {"os": f"{platform.system()} {platform.release()}", "cpu_model": HW.cpu_model(), "cores": logical, "physical_cores": phys,
                                                                       "ram_gb": HW.ram_gb()[0], "python": platform.python_version()}, "repeats": 3}
    res["cpu"] = bench_cpu(logical, quick); res["mem"] = bench_mem(quick); res["disk"] = bench_disk(quick, where=where); res["gpu"] = bench_gpu(quick)
    res["engine"] = bench_engine(root) if with_engine and HW.engine_ok(root)[0] else {"available": False, "reason": "moteur non installe ici"}
    res["duration_s"] = round(time.time() - t0, 1)
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--quick", action="store_true"); ap.add_argument("--out"); ap.add_argument("--no-engine", action="store_true"); a = ap.parse_args()
    r = run(a.quick, not a.no_engine)
    if a.out: pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(a.out).write_text(json.dumps(r, indent=1))
    print(json.dumps(r))


if __name__ == "__main__": main()
