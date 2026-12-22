"""Tests de widget/build_status.py : etat vivant lu depuis la telemetrie du COORDINATEUR, regle des 2 h, `at` = heure de l'instantane.

Chaque test construit un vrai depot git (origine nue + clone), y copie build_status.py, publie `reports/coordinateur/widget.json` sur la branche orpheline de telemetrie
comme le fait le coordinateur, puis EXECUTE le script et lit widget/status.json. Reseau : un faux endpoint local (127.0.0.1) ou rien ; api.github.com est coupe (proxy mort).
Lancer : python3 -m unittest widget.test_build_status   (ou python3 widget/test_build_status.py)"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, threading, time, unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

SCRIPT = pathlib.Path(__file__).resolve().parent / "build_status.py"
ENV = {**os.environ, "HTTPS_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost",
       "GIT_TERMINAL_PROMPT": "0", "OFSI_COORD_URL": "http://127.0.0.1:9"}
ENV.pop("GITHUB_TOKEN", None); ENV.pop("OFSI_READ_TOKEN", None); ENV.pop("WIDGET_BRANCH", None)
OLD_D1 = "| date | étape | lignes eval it4 | lignes eval it3 |\n|---|---|---|---|\n| 2026-12-17 13:00 | éval (D1) | 1080 | 1058 |\n"


def iso(dt): return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")


def widget_doc(at, state="run", done=40000, total=300000):
    return {"at": iso(at), "t": int(at.timestamp()), "state": state, "now": f"dagger_it6 · {done}/{total} décisions",
            "run": {"name": "dagger_it6", "done": done, "total": total, "rate": 14000, "unit": "décisions", "per": "/h", "eta": int((at.timestamp() + 3600) * 1000), "end": int((at.timestamp() + 3600) * 1000)},
            "tasks": {"ready": 7, "running": 2, "succeeded": 4, "failed": 0, "cancelled": 0}, "machines": {"online": 2, "busy": 2, "idle": 0}, "experiments": [], "interruptions_24h": 0,
            "autonomy": {"mode": "auto", "paused": 0}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_widget_")); self.origin = self.tmp / "origin.git"; self.work = self.tmp / "work"
        self.git("init", "--bare", "-q", str(self.origin), cwd=self.tmp); self.git("clone", "-q", str(self.origin), str(self.work), cwd=self.tmp)
        self.git("checkout", "-q", "-b", "main"); (self.work / "widget").mkdir(); shutil.copy(SCRIPT, self.work / "widget" / "build_status.py")
        (self.work / "docs").mkdir(); (self.work / "docs" / "JOURNAL.md").write_text("# Journal\n\n## 21/12 — Test\nProchaine étape : continuer.\n")
        self.server = None

    def tearDown(self):
        if self.server: self.server.shutdown(); self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *a, cwd=None, date=None):
        env = {**ENV, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        if date: env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date.strftime("%Y-%m-%dT%H:%M:%S +0000")
        r = subprocess.run(["git", *a], cwd=cwd or self.work, capture_output=True, text=True, env=env); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout

    def commit_main(self, date=None):
        self.git("add", "-A"); self.git("commit", "-q", "-m", "x", date=date); self.git("push", "-q", "origin", "main")

    def publish_telemetry(self, doc, date=None):
        self.git("checkout", "-q", "--orphan", "ofsi-distributed-results"); self.git("rm", "-rf", "-q", ".")
        d = self.work / "reports" / "coordinateur"; d.mkdir(parents=True); (d / "widget.json").write_text(json.dumps(doc))
        self.git("add", "-A"); self.git("commit", "-q", "-m", "telemetrie", date=date); self.git("push", "-q", "origin", "ofsi-distributed-results"); self.git("checkout", "-q", "main")

    def endpoint(self, doc, raw=None, code=200):
        body = raw if raw is not None else json.dumps(doc).encode()
        class H(BaseHTTPRequestHandler):
            def do_GET(h):
                h.send_response(code if h.path == "/api/v1/public/widget" else 404); h.send_header("Content-Type", "application/json"); h.send_header("Content-Length", str(len(body))); h.end_headers(); h.wfile.write(body)
            def log_message(h, *a): pass
        self.server = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=self.server.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{self.server.server_address[1]}"

    def run_build(self, url=None):
        self.git("fetch", "-q", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*")
        r = subprocess.run([sys.executable, "widget/build_status.py"], cwd=self.work, capture_output=True, text=True, env={**ENV, **({"OFSI_COORD_URL": url} if url else {})}, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:]); return json.loads((self.work / "widget" / "status.json").read_text(encoding="utf-8"))


class CoordinatorTelemetry(Base):
    def test_fresh_published_snapshot_drives_the_widget(self):
        self.commit_main(); at = datetime.now(timezone.utc) - timedelta(minutes=5); self.publish_telemetry(widget_doc(at))
        st = self.run_build()
        self.assertEqual(st["state"], "run"); self.assertEqual(st["at"], iso(at), "at = heure de l'instantane, pas celle d'un vieux fichier")
        self.assertEqual((st["run"]["name"], st["run"]["done"], st["run"]["total"], st["run"]["unit"], st["run"]["per"]), ("dagger_it6", 40000, 300000, "décisions", "/h"))
        self.assertEqual(st["now"], "dagger_it6 · 40000/300000 décisions"); self.assertEqual(st["live_src"]["src"], "published"); self.assertFalse(st["live_src"]["stale"])
        self.assertEqual(st["co_machines"], {"online": 2, "busy": 2, "idle": 0})

    def test_snapshot_older_than_2h_is_never_a_run_in_progress(self):
        self.commit_main(); at = datetime.now(timezone.utc) - timedelta(hours=3); self.publish_telemetry(widget_doc(at, state="run"))
        st = self.run_build(); self.assertEqual(st["state"], "idle"); self.assertIsNone(st["run"]); self.assertEqual(st["at"], iso(at)); self.assertTrue(st["live_src"]["stale"])

    def test_boundary_just_under_2h_is_still_live(self):
        self.commit_main(); self.publish_telemetry(widget_doc(datetime.now(timezone.utc) - timedelta(minutes=118))); self.assertEqual(self.run_build()["state"], "run")

    def test_endpoint_wins_when_fresher_than_published(self):
        self.commit_main(); self.publish_telemetry(widget_doc(datetime.now(timezone.utc) - timedelta(minutes=30), done=1000))
        live = datetime.now(timezone.utc) - timedelta(seconds=20); st = self.run_build(self.endpoint(widget_doc(live, done=2000)))
        self.assertEqual((st["live_src"]["src"], st["run"]["done"], st["at"]), ("endpoint", 2000, iso(live)))

    def test_endpoint_down_falls_back_to_published_and_garbage_is_ignored(self):
        self.commit_main(); at = datetime.now(timezone.utc) - timedelta(minutes=10); self.publish_telemetry(widget_doc(at, done=3000))
        st = self.run_build(self.endpoint(None, raw=b"<html>oops</html>")); self.assertEqual((st["live_src"]["src"], st["run"]["done"]), ("published", 3000))
        st = self.run_build("http://127.0.0.1:9"); self.assertEqual(st["live_src"]["src"], "published")

    def test_malformed_snapshot_is_ignored_not_half_applied(self):
        self.commit_main(); bad = widget_doc(datetime.now(timezone.utc)); bad["run"]["done"] = "beaucoup"; self.publish_telemetry(bad)
        st = self.run_build(); self.assertNotIn("live_src", st)


class StaleHandWrittenFile(Base):
    def test_old_d1_file_is_not_displayed_as_running_after_4_days(self):
        """Regression : le widget affichait « D1 éval it3 1058/1080 » depuis 4 jours parce que le dernier fichier reports/*telemetrie* etait celui de D1."""
        (self.work / "reports" / "d1").mkdir(parents=True); (self.work / "reports" / "d1" / "telemetrie.md").write_text(OLD_D1)
        self.commit_main(date=datetime.now(timezone.utc) - timedelta(days=4)); st = self.run_build()
        self.assertEqual(st["state"], "idle"); self.assertIsNone(st["run"], "un vieux fichier est un run passe, jamais le run en cours")

    def test_coordinator_snapshot_replaces_the_stale_file(self):
        (self.work / "reports" / "d1").mkdir(parents=True); (self.work / "reports" / "d1" / "telemetrie.md").write_text(OLD_D1)
        self.commit_main(date=datetime.now(timezone.utc) - timedelta(days=4)); at = datetime.now(timezone.utc) - timedelta(minutes=3); self.publish_telemetry(widget_doc(at))
        st = self.run_build(); self.assertEqual((st["state"], st["run"]["name"], st["at"]), ("run", "dagger_it6", iso(at)))


class Verdicts(Base):
    def test_more_wins_but_worse_survival_keeps_the_control(self):
        """D2bis : it5 gagne plus mais meurt plus. v5 reste la reference, et l'experience s'affiche (nom « d2bis », bras A/B)."""
        d = self.work / "reports" / "d2bis"; d.mkdir(parents=True)
        (d / "verdict.json").write_text(json.dumps({"verdict": "A_MEILLEUR_VICTOIRES_MAIS_SURVIE_PIRE : x", "survie_pire": True, "bras": {"A": "spawngreedy:runs/_snap/spawn_it5_last.pt", "B": "teacher5"},
            "primaire_victoires_A_vs_B": {"diff_pts": 3.98}, "secondaires": {"survie_A_vs_B": {"diff_pts": -19.26, "rejet_holm": True}},
            "descriptif": {"cellules": {"NorthAmerica-20": {"n": 540, "victoires_A": 180, "victoires_B": 162}}}}))
        self.commit_main(); st = self.run_build()
        self.assertEqual((st["src"], st["keep"], st["other"], st["wins"][0]["w"]), ("D2bis", "v5", "it5", 162))
        self.assertEqual((st["past"][0]["x"], st["past"][0]["ok"], st["curve"][0]["x"]), ("D2bis", False, "D2bis")); self.assertIn("it5 ne bat pas v5", st["past"][0]["t"])


if __name__ == "__main__":
    unittest.main()
