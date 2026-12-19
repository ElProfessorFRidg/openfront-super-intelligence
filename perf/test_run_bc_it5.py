"""perf/run_bc_it5.sh : un pretrain.py qui plante ne doit JAMAIS produire runs/_snap/spawn_it5_last.pt.

Sans `pipefail`, le statut du pipeline `python pretrain.py ... | grep -v ...` est celui de grep (0 des qu'une
ligne passe) : `set -e` ne voit pas le plantage, le script copie le dernier ckpt_eNN.pt intermediaire comme
checkpoint final, ecrit son SHA-256, passe le smoke test et annonce « BC it5 TERMINE ». Le gel D2bis se declenche
sur l'existence de ce fichier.

Test hors moteur et hors donnees reelles : copie du script dans un arbre temporaire, `python` remplace par un faux
qui ecrit ckpt_e00.pt et une ligne de journal puis sort en erreur (plantage apres la 1re epoque, p. ex. OOM).
Lancement : python perf/test_run_bc_it5.py   (ou pytest perf/test_run_bc_it5.py)
"""
import os, pathlib, shutil, stat, subprocess, tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent / "run_bc_it5.sh"

FAKE_PY = """#!/bin/bash
if [ "$1" = "-c" ]; then echo "smoke"; exit 0; fi
mkdir -p runs/bc_e2na_it5
echo "{'epoch': 0, 'val_total': 1.0}"
: > runs/bc_e2na_it5/ckpt_e00.pt
echo "Traceback (most recent call last): MemoryError" >&2
exit 1
"""


def _run_with_crashing_pretrain(fake_py=None):
    root = pathlib.Path(tempfile.mkdtemp(prefix="bc_it5_"))
    try:
        (root / "perf").mkdir()
        shutil.copy(SCRIPT, root / "perf" / "run_bc_it5.sh")
        for d in ("data/agg_e2na_it4", "data/dagger_e2na_it5", "runs/_snap", "bin"):
            (root / d).mkdir(parents=True)
        (root / "data/agg_e2na_it4/shard_000.npz").write_bytes(b"x")
        (root / "data/dagger_e2na_it5/shard_716_a.npz").write_bytes(b"x")
        fake = root / "bin" / "python"
        fake.write_text(fake_py or FAKE_PY); fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        env = dict(os.environ, PATH=f"{root / 'bin'}:{os.environ['PATH']}")
        p = subprocess.run(["bash", str(root / "perf" / "run_bc_it5.sh")], cwd=root, env=env, capture_output=True, text=True, timeout=60)
        snap = (root / "runs/_snap/spawn_it5_last.pt").exists()
        log = (root / "reports/it5/bc_it5.log").read_text() if (root / "reports/it5/bc_it5.log").exists() else ""
        return p.returncode, snap, log
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_crash_de_pretrain_ne_produit_pas_de_checkpoint_final():
    rc, snap, log = _run_with_crashing_pretrain()
    assert rc != 0, "le script doit sortir en erreur quand pretrain.py plante"
    assert not snap, "spawn_it5_last.pt ne doit pas exister apres un plantage (sinon le gel D2bis figerait une epoque intermediaire)"
    assert "TERMINE" not in log, "le journal ne doit pas annoncer « BC it5 TERMINE » apres un plantage"


def test_run_normal_produit_le_checkpoint():
    ok = FAKE_PY.replace('echo "Traceback (most recent call last): MemoryError" >&2\nexit 1', 'exit 0')
    rc, snap, log = _run_with_crashing_pretrain(ok)
    assert rc == 0 and snap and "TERMINE" in log, "le chemin normal doit rester inchange"


if __name__ == "__main__":
    test_crash_de_pretrain_ne_produit_pas_de_checkpoint_final(); test_run_normal_produit_le_checkpoint(); print("OK")
