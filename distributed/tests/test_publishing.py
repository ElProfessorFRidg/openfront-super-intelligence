"""CTRL-11/12/13/18/19/20 : ACK distant verifie (depot git nu local comme distant), retention explicite, audit de l'existant, envoi prive reprenable et idempotent.
Aucun compte externe : Hugging Face n'est exerce qu'avec un FAUX client (le vrai Hub n'est PAS valide)."""
import json, os, pathlib, shutil, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed.tests.test_coordinator03 import mk, enroll, syn, put_art, claim_one, finish
from distributed.coordinator.publisher import Publisher, MAX_VERIFY_ATTEMPTS
from distributed.coordinator.privstore import PrivateStore, LocalDirBackend, HFBackend

BR = "ofsi-distributed-results"


def files_of(root): return sorted(str(p.relative_to(root)) for p in pathlib.Path(root).rglob("*") if p.is_file())


class Base(unittest.TestCase):
    def setUp(self):
        self.app, self.tmp = mk(); self.s = self.app.store; self.remote = pathlib.Path(self.tmp) / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(self.remote)], check=True)
        self.pub = Publisher(self.s, str(self.remote), BR, "", pathlib.Path(self.tmp) / "pub"); self.pub.visibility_fn = lambda: "public"
    def tearDown(self): self.s.db.close(); shutil.rmtree(self.tmp, ignore_errors=True)
    def enq(self, path, obj):
        with self.s.tx() as db: self.s.enqueue_publish(db, path, obj)
    def st(self): return {r["path"]: r["status"] for r in self.s.q("SELECT path,status FROM publish")}
    def rgit(self, *a): return subprocess.run(["git", "--git-dir", str(self.remote), *a], capture_output=True, text=True).stdout
    def remote_ls(self): return self.rgit("ls-tree", "-r", "--name-only", BR).split()
    def alive(self, sha): return self.s.q1("SELECT 1 FROM artifacts WHERE sha=?", (sha,)) is not None


class RemoteAck(Base):
    def test_published_only_after_remote_verification(self):
        self.enq("results/e/t/a.json", {"a": 1}); r = self.pub.flush(); self.assertEqual(r["published"], 1)
        row = self.s.q1("SELECT status,commit_sha,verified_t FROM publish"); self.assertEqual(row["status"], "published"); self.assertTrue(row["verified_t"])
        self.assertEqual(self.rgit("rev-parse", BR).strip(), row["commit_sha"])

    def test_lying_remote_is_unverified_then_recovers_then_bounded_failure(self):
        hook = self.remote / "hooks" / "post-receive"; hook.write_text(f"#!/bin/sh\ngit update-ref -d refs/heads/{BR}\n"); hook.chmod(0o755)   # distant qui accepte puis « perd » la branche
        self.enq("results/e/t/a.json", {"a": 1}); r = self.pub.flush(); self.assertEqual(r["published"], 0); self.assertEqual(self.st()["results/e/t/a.json"], "unverified")
        self.assertTrue(any(e["type"] == "publish_unverified" for e in self.s.q("SELECT type FROM events"))); self.assertEqual(self.remote_ls(), [])
        hook.unlink(); r = self.pub.flush(); self.assertEqual(r["published"], 1); self.assertEqual(self.st()["results/e/t/a.json"], "published"); self.assertEqual(self.remote_ls().count("results/e/t/a.json"), 1)
        # essais bornes : un distant qui ment toujours finit en `failed`, sans boucle infinie
        hook.write_text(f"#!/bin/sh\ngit update-ref -d refs/heads/{BR}\n"); hook.chmod(0o755); self.enq("results/e/t/b.json", {"b": 2})
        for _ in range(MAX_VERIFY_ATTEMPTS + 2): self.pub.flush()
        self.assertEqual(self.st()["results/e/t/b.json"], "failed"); self.assertTrue(any(e["type"] == "publish_failed" for e in self.s.q("SELECT type FROM events")))

    def test_content_mismatch_on_remote_is_unverified(self):
        self.enq("results/e/t/a.json", {"a": 1}); orig = self.pub.verify_remote
        self.pub.verify_remote = lambda sha, rows: orig(sha, [{**rows[0], "content": rows[0]["content"] + " "}])      # contenu attendu different de celui du distant
        r = self.pub.flush(); self.assertEqual(r["published"], 0); self.assertIn("contenu different", r["why"]); self.assertEqual(self.st()["results/e/t/a.json"], "unverified")

    def test_crash_between_push_and_verify_leaves_pushed_then_verified(self):
        self.enq("results/e/t/a.json", {"a": 1})
        self.pub.verify_remote = lambda sha, rows: (_ for _ in ()).throw(RuntimeError("coupure"))
        self.pub.flush(); self.assertEqual(self.st()["results/e/t/a.json"], "pushed")
        del self.pub.verify_remote; self.pub.flush(); self.assertEqual(self.st()["results/e/t/a.json"], "published"); self.assertEqual(self.remote_ls().count("results/e/t/a.json"), 1)


class Audit(Base):
    def test_audit_reports_without_rewriting_or_deleting(self):
        self.enq("results/e/t/ok.json", {"a": 1}); self.pub.flush()
        # fichier fautif deja present sur le distant (publie avant la porte) : pousse directement, hors Publisher
        w = pathlib.Path(self.tmp) / "w"; subprocess.run(["git", "clone", "-q", "-b", BR, str(self.remote), str(w)], check=True)
        (w / "old").mkdir(); (w / "old" / "leak.json").write_text(json.dumps({"log": "token ghp_" + "Q" * 30, "dir": "C:\\Users\\Alice\\x"})); (w / "old" / "m.zip").write_bytes(b"PK\x03\x04")
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
        for c in (["add", "-A"], ["commit", "-q", "-m", "ancien"], ["push", "-q", "origin", BR]): subprocess.run(["git", "-C", str(w), *c], check=True, env=env)
        before = self.rgit("rev-parse", BR); rep = self.pub.audit_published()
        self.assertEqual([f["path"] for f in rep["findings"]], ["old/leak.json"]); self.assertIn("old/m.zip", rep["unscanned"]); self.assertIn("revoquer", rep["advice"])
        self.assertNotIn("ghp_", json.dumps(rep)); self.assertIn("results/e/t/ok.json", self.remote_ls()); self.assertIn("old/leak.json", self.remote_ls())          # rien supprime
        self.assertEqual(self.rgit("rev-parse", BR), before)                                                                                              # historique intact
        ev = self.s.q1("SELECT severity,attention FROM events WHERE type='publish_audit'"); self.assertEqual((ev["severity"], ev["attention"]), ("error", 1))

    def test_audit_clean_branch(self):
        self.enq("results/e/t/ok.json", {"a": 1}); self.pub.flush(); rep = self.pub.audit_published(); self.assertEqual(rep["findings"], []); self.assertEqual(rep["advice"], "aucun constat")


class Retention(Base):
    def test_protected_never_deleted_even_if_verified_and_over_quota(self):
        w = enroll(self.app); self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, w, "t1")
        ck = put_art(self.app, os.urandom(900), task="t1"); self.app.planner.heartbeat(w, {"task_id": "t1", "lease_id": t["lease_id"], "checkpoint_sha": ck})   # checkpoint de reprise confirme
        champ = put_art(self.app, os.urandom(901)); pin = put_art(self.app, os.urandom(902)); ref = put_art(self.app, os.urandom(903)); free = put_art(self.app, os.urandom(904))
        with self.s.tx() as db:
            db.execute("INSERT INTO champions(t,sha,experiment,compare_key,evidence,why) VALUES(1,?,?,?,?,?)", (champ, "e", "k", "{}", "w")); db.execute("UPDATE artifacts SET pinned=1 WHERE sha=?", (pin,))
        finish(self.app, w, t, result={"summary": "ok", "model_sha": ref}); self.s.quota = 1
        ps = PrivateStore(self.s, LocalDirBackend(pathlib.Path(self.tmp) / "priv")); ps.sync()
        for sha in (ck, champ, pin, ref, free): self.assertTrue(ps.releasable(sha))
        prot = self.s.protected(); self.assertEqual([prot.get(x) for x in (ck, champ, pin, ref)], ["checkpoint_reprise", "champion", "pinned", "resultat_reference"])
        self.s.gc(); self.assertTrue(all(self.alive(x) for x in (ck, champ, pin, ref))); self.assertFalse(self.alive(free))      # seul le non reference (et verifie) part

    def test_gc_keeps_unverified_when_private_configured(self):
        free = put_art(self.app, os.urandom(800))
        ps = PrivateStore(self.s, LocalDirBackend(pathlib.Path(self.tmp) / "priv")); self.assertTrue(self.s.private_required)
        self.s.quota = 1; self.s.gc(); self.assertTrue(self.alive(free))                                                                            # non verifie : JAMAIS supprime (seule copie)
        self.assertTrue(any(e["type"] == "gc_blocked_private" for e in self.s.q("SELECT type FROM events")))
        ps.sync(); self.s.gc(); self.assertFalse(self.alive(free))                                                                # verifie : libere
        # sans stockage prive configure : comportement historique (ménage local)
        self.s.private_required = False; self.s.quota = 10**9; free2 = put_art(self.app, os.urandom(801)); self.s.quota = 1; self.s.gc(); self.assertFalse(self.alive(free2))

    def test_unsaved_report_is_protected(self):
        w = enroll(self.app); self.app.planner.submit({"experiment": {"id": "e"}, "tasks": [syn("t1")]}); t = claim_one(self.app, w, "t1"); finish(self.app, w, t, result={"summary": "ok"})
        rep = self.s.q1("SELECT sha FROM artifacts WHERE kind='report'")["sha"]; self.assertIn(self.s.protected()[rep], ("pinned", "rapport_non_sauvegarde"))
        self.s.quota = 1; self.s.gc(); self.assertTrue(self.s.artifact_path(rep).exists())

    def test_retention_report_and_upload_status(self):
        put_art(self.app, os.urandom(700)); r = self.s.retention_report(); self.assertEqual((r["total"], r["private_required"], r["deletable"]), (1, False, 1))
        ps = PrivateStore(self.s, LocalDirBackend(pathlib.Path(self.tmp) / "priv")); r = self.s.retention_report(); self.assertEqual(r["kept_until_private_verified"], 1)
        up = ps.upload_status(); self.assertEqual((up[0]["state"], up[0]["priority"]), ("local", "haute")); ps.sync(); self.assertEqual(ps.upload_status(), [])


class ResumableUpload(Base):
    def test_interrupted_upload_resumes_without_duplicates(self):
        root = pathlib.Path(self.tmp) / "priv"
        class Cut(LocalDirBackend):
            cut = True
            def put(s, key, path):
                if s.cut and not key.startswith("manifests/"):
                    (s.root / key).parent.mkdir(parents=True, exist_ok=True); (s.root / (key + ".part9")).write_bytes(open(path, "rb").read()[:10]); raise ConnectionError("coupure reseau")
                return super().put(key, path)
        be = Cut(root); ps = PrivateStore(self.s, be); a = put_art(self.app, os.urandom(4000))
        self.assertEqual(ps.sync()["error"], 1); self.assertFalse(ps.releasable(a)); self.assertEqual(self.s.q1("SELECT state FROM private_refs WHERE sha=?", (a,))["state"], "error")
        be.cut = False; self.assertEqual(ps.sync()["verified"], 1); self.assertTrue(ps.releasable(a))
        fs = files_of(root); self.assertEqual(len(fs), 2, fs); self.assertFalse([f for f in fs if ".part" in f])
        self.assertEqual(ps.sync(), {"verified": 0, "error": 0, "refused": 0}); self.assertEqual(files_of(root), fs)

    def test_lost_ack_resend_skips_reupload_and_reverifies(self):
        root = pathlib.Path(self.tmp) / "priv"; calls = []
        class Flaky(LocalDirBackend):
            fail_get = True
            def put(s, key, path): calls.append(key); return super().put(key, path)
            def get(s, locator, dest):
                if s.fail_get: raise TimeoutError("ACK perdu")
                super().get(locator, dest)
        be = Flaky(root); ps = PrivateStore(self.s, be); a = put_art(self.app, os.urandom(3000)); ps.sync(); self.assertFalse(ps.releasable(a))
        with self.s.tx() as db: db.execute("UPDATE private_refs SET state='uploaded', error=NULL WHERE sha=?", (a,))                # coupure franche : etat persiste « envoye, non verifie »
        be.fail_get = False; calls.clear(); ps.sync(); self.assertTrue(ps.releasable(a))
        self.assertEqual([c for c in calls if not c.startswith("manifests/")], []); self.assertEqual(len(files_of(root)), 2)             # artefact NON renvoye, rien en double

    def test_hf_fake_client_idempotent_resend(self):
        class Info: private = True
        class Fake:
            def __init__(s): s.files = {}; s.up = 0; s.fail_next = False
            def repo_info(s, **k): return Info()
            def file_exists(s, repo_id, filename, repo_type): return filename in s.files
            def upload_file(s, path_or_fileobj, path_in_repo, **k):
                if s.fail_next: s.fail_next = False; raise ConnectionError("coupure")
                s.files[path_in_repo] = pathlib.Path(path_or_fileobj).read_bytes(); s.up += 1
            def list_repo_tree(s, **k): return []
        fake = Fake()
        class Dl(HFBackend):
            def get(s, locator, dest): pathlib.Path(dest).write_bytes(fake.files[locator])
        ps = PrivateStore(self.s, Dl("moi/prive", token="t", client=fake)); a = put_art(self.app, os.urandom(2200)); fake.fail_next = True
        self.assertEqual(ps.sync()["error"], 1); self.assertFalse(ps.releasable(a)); self.assertEqual(len(fake.files), 0)
        self.assertEqual(ps.sync()["verified"], 1); self.assertTrue(ps.releasable(a)); self.assertEqual(len(fake.files), 2); up = fake.up
        with self.s.tx() as db: db.execute("UPDATE private_refs SET state='uploaded', error=NULL WHERE sha=?", (a,))                # ACK perdu apres envoi
        ps.sync(); self.assertTrue(ps.releasable(a)); self.assertEqual(fake.up - up, 1); self.assertEqual(len(fake.files), 2)      # seul le petit manifeste est reecrit (meme cle) : aucun doublon


if __name__ == "__main__": unittest.main()
