"""Construit le paquet worker (ZIP) a extraire DANS le dossier de la distribution portable Windows OpenFront SI (qui contient deja python/, tools/,
vendor/openfront-engine) ou dans un checkout Linux ou `./ofsi.sh setup` a ete execute.
Usage : python -m distributed.worker.make_package --coordinator https://ofsi.exemple.fr --public-key <hex> --out ofsi-worker.zip"""
import argparse, json, pathlib, zipfile
ROOT = pathlib.Path(__file__).resolve().parents[2]

ap = argparse.ArgumentParser(); ap.add_argument("--coordinator", default=""); ap.add_argument("--public-key", default=""); ap.add_argument("--out", default="ofsi-worker.zip")
a = ap.parse_args()
example = {"coordinator": a.coordinator, "enroll_token": "", "name": "", "work_dir": "worker-data", "runtime_root": ".", "public_key": a.public_key,
           "heartbeat_s": 15, "poll_s": 20, "ckpt_upload_every_s": 300, "cache_gb": 10, "keep_versions": 3,
           "limits": {"max_cores": None, "max_ram_gb": None, "use_gpu": True, "allowed_kinds": None, "max_task_hours": None, "active_hours": "", "min_free_ram_gb": 1.5}}
with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
    for sub in ("__init__.py", "allowed_scripts.json", "common", "worker", "exe"):      # exe : installation du runtime depuis le tableau de bord (runtime.Installer)
        p = ROOT / "distributed" / sub
        for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
            if f.is_file() and "__pycache__" not in f.parts and "package" not in f.relative_to(ROOT / "distributed").parts[1:2]:
                z.write(f, f.relative_to(ROOT).as_posix())
    if (ROOT / "requirements-lock.txt").is_file(): z.write(ROOT / "requirements-lock.txt", "requirements-lock.txt")      # verrou des versions (runtime.lock_path)
    for f in sorted((ROOT / "distributed/worker/package").iterdir()): z.write(f, f.name)
    z.writestr("worker.example.json", json.dumps(example, indent=1))
    z.writestr("LISEZ-MOI-WORKER.txt", (ROOT / "distributed/worker/LISEZMOI.txt").read_text(encoding="utf-8"))
print(f"paquet ecrit : {a.out} ({pathlib.Path(a.out).stat().st_size // 1024} Kio)")
