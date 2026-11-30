"""Construit les EXE (PyInstaller, un fichier par produit) pour la plateforme COURANTE : Windows -> OFSI-*.exe, Linux -> OFSI-* (ELF). Pas de compilation croisee :
l'EXE Windows se construit sur Windows (CI : .github/workflows/exe.yml). Produit aussi SHA256SUMS.txt, build-info.json et un test de fumee de chaque binaire.
Usage : python -m distributed.exe.build [--out dist-exe] [--only Connect Setup ...] [--no-smoke]"""
import argparse, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
PRODUCTS = ["Connect", "Setup", "Manager", "Worker", "Updater"]
HIDDEN = ["distributed.exe.connect", "distributed.exe.setupx", "distributed.exe.supervisor", "distributed.exe.manager", "distributed.exe.autostart", "distributed.exe.updater",
          "distributed.worker.worker", "distributed.worker.runners", "distributed.worker.hw", "distributed.worker.synthetic_task", "distributed.worker.selftest_task",
          "distributed.common.protocol", "distributed.common.bundle", "distributed.common.ed25519"]


def build_one(name, out, work):
    exe_name = f"OFSI-{name}"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--name", exe_name, "--distpath", str(out), "--workpath", str(work / name), "--specpath", str(work / name),
           "--paths", str(ROOT), "--console", "--exclude-module", "tkinter", "--exclude-module", "unittest"]
    for h in HIDDEN: cmd += ["--hidden-import", h]
    cmd += ["--add-data", f"{ROOT / 'distributed' / 'allowed_scripts.json'}{os.pathsep}distributed"]
    cmd.append(str(ROOT / "distributed" / "exe" / "entries" / f"ofsi_{name.lower()}.py"))
    subprocess.run(cmd, check=True, cwd=str(ROOT))
    return out / (exe_name + (".exe" if os.name == "nt" else ""))


def smoke(path):
    """Chaque binaire doit annoncer sa version sans Python/Node installes (l'environnement du test n'expose pas PYTHONPATH du projet)."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}; env["OFSI_NO_REEXEC"] = "1"
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    r = subprocess.run([str(path), "version", "--json"], capture_output=True, text=True, timeout=120, env=env, cwd=tempfile.gettempdir())
    info = json.loads(r.stdout); assert r.returncode == 0 and info["frozen"] is True, (path, r.stdout, r.stderr)
    return info


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="dist-exe"); ap.add_argument("--only", nargs="*", choices=PRODUCTS); ap.add_argument("--no-smoke", action="store_true")
    a = ap.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); work = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_build_"))
    built = []
    try:
        for n in (a.only or PRODUCTS):
            t = time.time(); p = build_one(n, out, work); info = None if a.no_smoke else smoke(p)
            built.append({"name": p.name, "size": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "seconds": round(time.time() - t), "smoke": info})
            print(f"{p.name}: {built[-1]['size'] // 1024} Kio", flush=True)
    finally: shutil.rmtree(work, ignore_errors=True)
    (out / "SHA256SUMS.txt").write_text("".join(f"{b['sha256']}  {b['name']}\n" for b in built), encoding="utf-8")
    (out / "build-info.json").write_text(json.dumps({"platform": platform.platform(), "python": platform.python_version(), "machine": platform.machine(), "signed": False, "files": built}, indent=1), encoding="utf-8")
    print("EXE non signes (Authenticode absent) : SmartScreen/antivirus peuvent avertir ; verifier SHA256SUMS.txt.")


if __name__ == "__main__": main()
