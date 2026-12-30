"""Procedure de RETOUR ARRIERE testee sur une COPIE de donnees (precondition de tout deploiement en production).

Avec le VRAI code de la production (commit e49f9a2b, extrait de l'historique git dans un dossier temporaire) puis avec le code de cette branche :
  1. l'ancien coordinateur cree une base (machines, taches, resultat, file de publication) ;
  2. la base est COPIEE ; le nouveau coordinateur l'ouvre : migration + instantane `pre_migration_*` pris AVANT toute modification, les lignes existantes sont intactes ;
  3. le nouveau coordinateur travaille (pilote auto, contraintes, telemetrie) ;
  4. RETOUR ARRIERE (a) : l'ancien code rouvre la base MIGREE telle quelle (colonne/tables ajoutees ignorees) : claim, resultat, pilote fonctionnent ;
     RETOUR ARRIERE (b) : l'instantane `pre_migration_*` est restaure sur une autre copie et l'ancien code y retrouve exactement l'etat d'avant.
Chaque cote tourne dans son propre processus (aucun melange d'imports). Ignore si l'historique git ou le commit de production n'est pas disponible."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, textwrap, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROD = "e49f9a2b"


def have_prod():
    return subprocess.run(["git", "cat-file", "-e", PROD + "^{commit}"], cwd=ROOT, capture_output=True).returncode == 0


def run_py(src, code, *args):
    env = {**os.environ, "PYTHONPATH": str(src), "OFSI_MIN_FREE_DISK_GB": "0", "PYTHONWARNINGS": "ignore"}
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(code), *map(str, args)], cwd=src, env=env, capture_output=True, text=True, timeout=300)
    if r.returncode != 0: raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


SEED = """
import sys, json, time
from distributed.coordinator.server import App
app = App(sys.argv[1], ""); s, p = app.store, app.planner
s.add_version({"version": "v1", "commit": "c" * 40, "bundle_sha256": "0" * 64, "compat": {}}, status="approved")
tok = s.create_enroll("x"); w1, _ = s.enroll(tok, "A", {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True}); w2, _ = s.enroll(tok, "B", {"cores": 8, "ram_gb": 16, "os": "Linux", "engine": True, "torch": True})
with s.tx() as db: db.execute("UPDATE workers SET agent='3.4' WHERE id IN (?,?)", (w1, w2))
p.submit({"experiment": {"id": "e", "priority": 5}, "tasks": [{"id": f"t{i}", "kind": "synthetic", "params": {"i": i}, "placement": {"workers": [w1]} if i == 5 else None} for i in range(6)]})
c = p.claim(w1); t = c["task"]; p.heartbeat(w1, {"task_id": t["id"], "lease_id": t["lease_id"]})
p.complete(w1, {"task_id": t["id"], "lease_id": t["lease_id"], "result_id": "r1", "outcome": "succeeded", "result": {"summary": "ok"}, "elapsed_s": 3})
count = lambda tb: s.q1(f"SELECT COUNT(*) n FROM {tb}")["n"]
print(json.dumps({"w1": w1, "w2": w2, "tasks": count("tasks"), "results": count("results"), "publish": count("publish"), "events": count("events"), "succeeded": s.q1("SELECT COUNT(*) n FROM tasks WHERE status='succeeded'")["n"]}))
s.close()
"""
NEW = """
import sys, json, time, os
from distributed.coordinator.server import App
from distributed.coordinator import pilot, ext_telemetry as TEL
app = App(sys.argv[1], ""); s, p = app.store, app.planner
snap = s.migration_snapshot
w1, w2 = sys.argv[2], sys.argv[3]
p.submit({"experiment": {"id": "e2", "priority": 5}, "tasks": [{"id": "g1", "kind": "synthetic", "params": {"g": 1}, "placement": {"group": "pk", "classes": ["cpu"]}}, {"id": "g2", "kind": "synthetic", "params": {"g": 2}, "placement": {"group": "pk"}}]})
r = p.claim(w2); r2 = pilot.tick(app); tel = TEL.publish(app)
count = lambda tb: s.q1(f"SELECT COUNT(*) n FROM {tb}")["n"]
print(json.dumps({"snapshot": snap and snap["file"], "pending": snap and snap["pending"], "mode": pilot.get_config(s)["mode"], "claimed": r["task"]["id"] if r.get("task") else None, "tick": r2["mode"],
                  "telemetry": tel, "tasks": count("tasks"), "publish": count("publish")}))
s.close()
"""
OLD = """
import sys, json
from distributed.coordinator.server import App
from distributed.coordinator import pilot
app = App(sys.argv[1], ""); s, p = app.store, app.planner
w1, w2 = sys.argv[2], sys.argv[3]
c = p.claim(w1); t = c.get("task"); ok = None
if t:
    p.heartbeat(w1, {"task_id": t["id"], "lease_id": t["lease_id"]})
    ok = p.complete(w1, {"task_id": t["id"], "lease_id": t["lease_id"], "result_id": "r_old_" + t["id"], "outcome": "succeeded", "result": {"summary": "ok"}, "elapsed_s": 1})["accepted"]
tick = pilot.tick(app)
count = lambda tb: s.q1(f"SELECT COUNT(*) n FROM {tb}")["n"]
print(json.dumps({"claimed": t["id"] if t else None, "completed": ok, "tick_mode": tick["mode"], "tasks": count("tasks"), "results": count("results"), "publish": count("publish"),
                  "succeeded": s.q1("SELECT COUNT(*) n FROM tasks WHERE status='succeeded'")["n"]}))
s.close()
"""


@unittest.skipUnless(have_prod(), f"commit de production {PROD} absent de l'historique git")
class RollbackOnCopy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_rollback_")); cls.old = cls.tmp / "old_code"; cls.old.mkdir()
        tar = subprocess.run(["git", "archive", PROD, "distributed"], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(cls.old)], input=tar, check=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_forward_migration_then_both_rollbacks(self):
        d0 = self.tmp / "data_prod_like"; seeded = run_py(self.old, SEED, d0)
        self.assertEqual((seeded["tasks"], seeded["succeeded"]), (6, 1))
        copy = self.tmp / "data_copy"; shutil.copytree(d0, copy)                                  # COPIE : la « production » n'est jamais touchee
        new = run_py(ROOT, NEW, copy, seeded["w1"], seeded["w2"])
        self.assertTrue(new["snapshot"] and pathlib.Path(new["snapshot"]).exists(), "instantane pre_migration pris avant toute modification")
        self.assertIn("publish.mode", new["pending"]); self.assertEqual(new["mode"], "auto"); self.assertEqual(new["tick"], "auto"); self.assertTrue(new["claimed"])
        self.assertGreaterEqual(new["telemetry"]["queued"], 2); self.assertEqual(new["tasks"], 8)
        snap = pathlib.Path(new["snapshot"])
        # (b) restaurer l'instantane sur une AUTRE copie : l'ancien code y retrouve exactement l'etat d'avant la migration
        restored = self.tmp / "data_restored"; (restored).mkdir(); shutil.copy(snap, restored / "coordinator.sqlite3")
        before = run_py(self.old, OLD, restored, seeded["w1"], seeded["w2"])
        self.assertEqual((before["tasks"], before["publish"]), (6, seeded["publish"] + 1), "meme nombre de taches qu'avant (6) ; +1 = le resultat publie par ce test lui-meme")
        self.assertTrue(before["claimed"] and before["completed"]); self.assertEqual(before["results"], seeded["results"] + 1)
        # (a) l'ancien code rouvre la base MIGREE telle quelle : colonne `publish.mode`, tables et cles ajoutees ignorees
        back = run_py(self.old, OLD, copy, seeded["w1"], seeded["w2"])
        self.assertEqual(back["tasks"], 8, "les taches creees par le nouveau code sont intactes"); self.assertTrue(back["claimed"] and back["completed"])
        self.assertIn(back["tick_mode"], ("auto", "dry"), "le pilote de l'ancien code repart (le mode `auto` stocke est conserve)")


class RemoteOpsBackup(unittest.TestCase):
    """`remote_ops.py backup` / `snapshots` (lancables par une tache planifiee Coolify) : sauvegarde coherente relue (integrity_check + comptes), lecture seule pour `snapshots`."""
    def test_backup_then_snapshots_are_read_back(self):
        d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_ops_")); env = {**os.environ, "OFSI_COORD_DATA": str(d), "OFSI_MIN_FREE_DISK_GB": "0", "PYTHONPATH": str(ROOT)}
        try:
            prep = "from distributed.coordinator.server import App; a = App(r'%s', ''); a.store.maintenance(); a.store.close()" % d
            subprocess.run([sys.executable, "-c", prep], cwd=ROOT, env=env, check=True, capture_output=True)
            for cmd in ("backup", "snapshots"):
                r = subprocess.run([sys.executable, "distributed/deploy/remote_ops.py", cmd], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr[-500:]); self.assertIn("integrite ok", r.stdout)
            self.assertEqual(len(list((d / "snapshots").glob("manual_*.sqlite3"))), 1)
            (d / "snapshots" / "coordinator_19700101.sqlite3").write_bytes(b"pas une base")
            r = subprocess.run([sys.executable, "distributed/deploy/remote_ops.py", "snapshots"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
            self.assertNotEqual(r.returncode, 0, "un instantane illisible est signale (code de sortie non nul)")
        finally: shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
