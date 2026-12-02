"""Sonde du moteur sur une machine reelle (CI Windows) : installe Node + moteur + npm EXACTEMENT comme l'installateur (runtime.Installer), prepare une
version EXACTEMENT comme le worker (bundle -> worker-data/versions/<v>, link_engine -> jonction vers e/<empreinte>), puis lance une vraie partie
(selftest) : 1) depuis le moteur du runtime, 2) depuis la version liee. Affiche la sortie d'erreur du moteur (OFSI_STDERR=1)."""
import json, os, pathlib, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.exe import core, runtime as R
from distributed.worker.worker import link_engine


def show_links(engine, label):
    """Etat reel des liens npm d'espaces de travail : type, cible, cible existante ?"""
    from distributed.common import engine_links as EL
    print(f"--- liens {label} : {engine}")
    for name, pkg in EL.workspace_packages(engine):
        l = pathlib.Path(engine) / "node_modules" / pathlib.Path(*name.split("/"))
        try: tgt = os.readlink(l)
        except OSError as e: tgt = f"(pas un lien : {type(e).__name__})"
        print(f"    {name:28} lien={EL._is_link(l)} cible={tgt} existe={os.path.isdir(l)} reel={os.path.realpath(l)}")


def run_selftest(vdir, node, label):
    env = dict(os.environ, OFSI_NODE=str(node), OFSI_STDERR="1", PYTHONIOENCODING="utf-8")
    print(f"\n===== selftest {label} : {vdir}", flush=True)
    r = subprocess.run([sys.executable, "-u", "distributed/worker/selftest_task.py"], cwd=vdir, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    print(r.stdout[-4000:]); print("--- stderr ---"); print(r.stderr[-8000:], flush=True)
    last = (r.stdout.strip().splitlines() or ["{}"])[-1]
    try: return json.loads(last).get("checks", {}).get("engine") == "ok"
    except ValueError: return False


def main():
    base = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="ofsi-probe-"))
    home = core.Home(base / "OFSI"); inst = R.Installer(home, "cpu", log=lambda m: print("[install]", m, flush=True))
    for step in (inst.step_node, inst.step_engine, inst.step_npm): step()
    node = inst.p.node_bin; print("node :", node, subprocess.run([str(node), "--version"], capture_output=True, text=True).stdout.strip())
    # 1) moteur du runtime, adaptateur copie dans osi/ (comme un clone du projet)
    direct = base / "direct"; shutil.rmtree(direct, ignore_errors=True)
    for d in ("ofsi", "distributed", "adapter"): shutil.copytree(ROOT / d, direct / d, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    shutil.copytree(ROOT / "adapter", inst.p.engine / "osi", dirs_exist_ok=True)
    (direct / "vendor").mkdir(); 
    try: os.symlink(inst.p.engine, direct / "vendor" / "openfront-engine", target_is_directory=True)
    except OSError:
        import _winapi; _winapi.CreateJunction(str(inst.p.engine), str(direct / "vendor" / "openfront-engine"))
    ok1 = run_selftest(direct, node, "moteur du runtime")
    shutil.rmtree(inst.p.engine / "osi", ignore_errors=True)
    # 2) version preparee comme par le worker (instance de liens physiques + jonction)
    vdir = base / "worker-data" / "versions" / "probe"; vdir.parent.mkdir(parents=True, exist_ok=True)
    for d in ("ofsi", "distributed", "adapter"): shutil.copytree(ROOT / d, vdir / d, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    link_engine(inst.p.root, vdir)
    show_links(inst.p.engine, "runtime"); show_links((vdir / "vendor" / "openfront-engine").resolve(), "instance de la version")
    ok2 = run_selftest(vdir, node, "version liee (worker)")
    # 3) cas reel du PC : moteur d'un 2e runtime COPIE depuis le 1er (reutilisation, shutil.copytree : jonctions aplaties) puis version liee
    rt2 = base / "OFSI" / "runtime" / "cu-copie"; shutil.rmtree(rt2, ignore_errors=True)
    shutil.copytree(inst.p.engine, rt2 / "vendor" / "openfront-engine", symlinks=True, ignore=shutil.ignore_patterns(".git"))
    from distributed.common import engine_links
    print("liens repares sur la copie :", engine_links.repair(rt2 / "vendor" / "openfront-engine"))
    v3 = base / "worker-data" / "versions" / "probe3"
    for d in ("ofsi", "distributed", "adapter"): shutil.copytree(ROOT / d, v3 / d, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    link_engine(rt2, v3)
    show_links(rt2 / "vendor" / "openfront-engine", "runtime copie"); show_links((v3 / "vendor" / "openfront-engine").resolve(), "instance (runtime copie)")
    ok3 = run_selftest(v3, node, "runtime copie (reutilisation) puis version liee")
    print(f"\nRESULTAT runtime={'OK' if ok1 else 'ECHEC'} version_liee={'OK' if ok2 else 'ECHEC'} runtime_copie={'OK' if ok3 else 'ECHEC'}")
    sys.exit(0 if ok1 and ok2 and ok3 else 1)


if __name__ == "__main__": main()
