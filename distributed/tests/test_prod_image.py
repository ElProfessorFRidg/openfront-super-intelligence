"""L'image Docker du coordinateur ne contient QUE `distributed/` et la bibliotheque standard (pas de numpy, pas de ofsi/).
Ce test reproduit cette contrainte : copie de distributed/ seul dans un dossier vide, interpreteur isole, et chargement de TOUTES les extensions
(ext_*.py) et de leurs pages. Une extension qui importe numpy ou ofsi/ au chargement disparaitrait silencieusement en production."""
import json, pathlib, shutil, subprocess, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]


class ProdImage(unittest.TestCase):
    def test_every_extension_loads_with_only_distributed_and_stdlib(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_img_"))
        try:
            shutil.copytree(ROOT / "distributed", tmp / "distributed", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
            (tmp / "numpy.py").write_text("raise ImportError('numpy absent de l image du coordinateur')\n")          # meme si numpy est installe ici
            code = ("import json, traceback, importlib, pathlib\n"
                    "names = sorted(p.stem for p in pathlib.Path('distributed/coordinator').glob('ext_*.py'))\n"
                    "out = {}\n"
                    "for n in names:\n"
                    "    try: m = importlib.import_module('distributed.coordinator.' + n); out[n] = getattr(m, 'PAGE', {}).get('module', '')\n"
                    "    except Exception as e: out[n] = 'ERREUR ' + type(e).__name__ + ': ' + str(e)\n"
                    "import distributed.coordinator.server\n"
                    "print(json.dumps(out))\n")
            r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); exec(open('_t.py').read())"], cwd=tmp, capture_output=True, text=True, timeout=120,
                               input=None) if (tmp / "_t.py").write_text(code) else None
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            res = json.loads(r.stdout.strip().splitlines()[-1]); self.assertGreaterEqual(len(res), 7, res)
            bad = {k: v for k, v in res.items() if str(v).startswith("ERREUR")}; self.assertEqual(bad, {}, bad)
            for k, mod in res.items():
                if mod: self.assertTrue((tmp / "distributed/coordinator/web/js" / mod).is_file(), f"{k} : page {mod} absente")
        finally: shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
