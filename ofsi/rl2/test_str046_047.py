"""STR-046 (grille non heritee d'un episode precedent) et STR-047 (manifeste : checkpoints des agents composes + SPAWNFEAT)."""
import sys, os, types, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np


def test_manifest_hashes_nested_agents_and_spawnfeat():
    from ofsi.rl2 import eval_resume as R
    d = tempfile.mkdtemp(); f1 = os.path.join(d, "a.pt"); f2 = os.path.join(d, "b.pt"); open(f1, "wb").write(b"A"); open(f2, "wb").write(b"B")
    a = types.SimpleNamespace(agent=f"switch:1:spawngreedy:{f1}|{f2}", horizon=4, seed0=1, maps="Europe", bots="20", difficulties="Medium", games=1)
    os.environ.__setitem__("OFSI_SPAWNFEAT", "share"); m1 = R.make_manifest(a, [])
    assert set(m1["agent_files_sha256"]) == {f1, f2} and m1["spawnfeat"] == "share"
    os.environ.__setitem__("OFSI_SPAWNFEAT", "legacy"); assert R.make_manifest(a, []) != m1
    os.environ.__setitem__("OFSI_SPAWNFEAT", "share"); open(f2, "wb").write(b"C"); assert R.make_manifest(a, [])["agent_files_sha256"][f2] != m1["agent_files_sha256"][f2]
    assert R.agent_files("teacher5") == []


def test_start_resets_grid():
    import inspect
    from ofsi.rl2 import env2
    src = inspect.getsource(env2.Session.start).split("r = self.e.reset")[0]
    assert "self.grid = np.zeros" in src


if __name__ == "__main__":
    test_manifest_hashes_nested_agents_and_spawnfeat(); test_start_resets_grid(); print("OK 2 tests")
