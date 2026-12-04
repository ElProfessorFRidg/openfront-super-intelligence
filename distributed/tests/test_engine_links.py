"""Liens npm d'espaces de travail du moteur : une copie qui les aplatit (jonctions Windows recopiees comme dossiers) est reparee ; link_engine produit
une instance dont les liens pointent DANS l'instance (bug reel 2026-12-02 : « Cannot find package 'resources' »)."""
import json, os, pathlib, shutil, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common import engine_links as EL


def fake_engine(root, flattened=False):
    e = pathlib.Path(root) / "vendor" / "openfront-engine"
    (e / "packages" / "engine-api" / "src").mkdir(parents=True); (e / "packages" / "shared").mkdir(parents=True)
    (e / "package.json").write_text(json.dumps({"name": "root", "workspaces": ["packages/*"]}))
    (e / "packages" / "engine-api" / "package.json").write_text(json.dumps({"name": "@openfront/engine-api"}))
    (e / "packages" / "engine-api" / "src" / "Schemas.ts").write_text("export {}")
    (e / "packages" / "shared" / "package.json").write_text(json.dumps({"name": "@openfront/shared"}))
    nm = e / "node_modules" / "@openfront"; nm.mkdir(parents=True); (e / "node_modules" / "tsx").mkdir(); (e / "node_modules" / "tsx" / "x.js").write_text("1")
    for n in ("engine-api", "shared"):
        if flattened: shutil.copytree(e / "packages" / n, nm / n)
        else: os.symlink(os.path.relpath(e / "packages" / n, nm), nm / n, target_is_directory=True)
    (e / "tsconfig.json").write_text("{}")
    return e


class EngineLinksTests(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp()
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def test_repair_flattened_copy(self):
        e = fake_engine(self.d, flattened=True)
        self.assertEqual(sorted(EL.repair(e)), ["@openfront/engine-api", "@openfront/shared"])
        link = e / "node_modules" / "@openfront" / "engine-api"
        self.assertTrue(EL._is_link(link)); self.assertEqual(link.resolve(), (e / "packages" / "engine-api").resolve())
        self.assertEqual(EL.repair(e), [])                                            # idempotent

    def test_link_engine_instance_points_inside_instance(self):
        from distributed.worker.worker import link_engine
        rt = pathlib.Path(self.d) / "runtime"; e = fake_engine(rt, flattened=True)
        vdir = pathlib.Path(self.d) / "wd" / "versions" / "v1"; (vdir / "adapter").mkdir(parents=True); (vdir / "adapter" / "daemon.mts").write_text("//")
        link_engine(rt, vdir)
        inst = (vdir / "vendor" / "openfront-engine").resolve()
        self.assertTrue((inst / ".inst-v3").exists()); self.assertTrue((inst / "osi" / "daemon.mts").exists())
        api = inst / "node_modules" / "@openfront" / "engine-api"
        self.assertTrue(EL._is_link(api)); self.assertEqual(api.resolve(), (inst / "packages" / "engine-api").resolve())   # dans l'instance, pas le runtime


if __name__ == "__main__": unittest.main()
