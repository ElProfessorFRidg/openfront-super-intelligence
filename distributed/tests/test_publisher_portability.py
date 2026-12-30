"""Portabilite du publieur et du serveur HTTP (regressions de la CI Windows de la PR #14).

1. Publication d'un fichier ACCENTUE (la telemetrie ecrit « décisions », « tâches ») sous une locale NON UTF-8 : sans encodage explicite des sous-processus git, la relecture distante
   ne correspond jamais (« contenu different sur le distant ») et le fichier reste `unverified`. Le test s'execute dans un processus a part avec la locale C (ASCII).
2. Un POST refuse (jeton en lecture seule) puis une 2e requete sur la MEME connexion HTTP/1.1 : le corps du POST refuse est lu puis jete, sinon il est pris pour une requete
   (et le client Windows recoit « WinError 10053 » au lieu du 403).
3. Depot GitHub sans jeton : une seule alerte par heure, rien n'est tente, la file est conservee."""
import http.client, json, os, pathlib, shutil, subprocess, sys, tempfile, textwrap, threading, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); os.environ.setdefault("OFSI_MIN_FREE_DISK_GB", "0")
from distributed.coordinator.server import App, make_server
from distributed.coordinator.publisher import Publisher

CHILD = """
import json, pathlib, subprocess, sys, tempfile
sys.path.insert(0, sys.argv[1])
from distributed.coordinator.server import App
from distributed.coordinator.publisher import Publisher
import locale; print("locale:", locale.getpreferredencoding(False), file=sys.stderr)
d = pathlib.Path(tempfile.mkdtemp()); app = App(str(d / "data"), ""); remote = d / "remote.git"; subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
pub = Publisher(app.store, str(remote), "ofsi-distributed-results", "", d / "pub"); pub.visibility_fn = lambda: "public"
with app.store.tx() as db: app.store.enqueue_publish(db, "reports/e/telemetrie.json", {"now": "e · 4/10 décisions", "unite": "tâches"}, replace=True)
r = pub.flush(); print(json.dumps({"published": r.get("published"), "why": r.get("why"), "status": app.store.q1("SELECT status FROM publish")["status"]}))
"""


class Portability(unittest.TestCase):
    def test_accented_file_verified_under_non_utf8_locale(self):
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}; env.update(LC_ALL="C", LANG="C", PYTHONCOERCECLOCALE="0", PYTHONUTF8="0")
        script = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_child_")) / "child.py"; script.write_text(CHILD, encoding="utf-8")      # fichier source (UTF-8) : un -c accentue ne passe pas la ligne de commande en locale ASCII
        r = subprocess.run([sys.executable, str(script), str(ROOT)], capture_output=True, text=True, errors="replace", env=env, timeout=120); self.assertEqual(r.returncode, 0, r.stderr[-800:])
        out = json.loads(r.stdout.strip().splitlines()[-1]); self.assertEqual((out["published"], out["status"]), (1, "published"), out)

    def test_refused_post_body_is_drained_on_keepalive_connection(self):
        d = tempfile.mkdtemp(prefix="ofsi_drain_"); app = App(d, "a" * 32, "r" * 32); srv = make_server(app, "127.0.0.1", 0); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10); body = json.dumps({"x": "y" * 5000}); H = {"Authorization": "Bearer " + "r" * 32, "Content-Type": "application/json"}
            c.request("POST", "/api/v1/console/tasks", body=body, headers=H); r1 = c.getresponse(); r1.read(); self.assertEqual(r1.status, 403)
            c.request("POST", "/api/v1/pilot/control", body=body, headers={**H, "Authorization": "Bearer " + "z" * 32}); r2 = c.getresponse(); r2.read(); self.assertEqual(r2.status, 401, "2e requete sur la meme connexion")
            c.request("GET", "/healthz"); r3 = c.getresponse(); self.assertEqual((r3.status, json.loads(r3.read())["ok"]), (200, True), "la connexion reste saine apres deux refus avec corps")
        finally: srv.shutdown(); srv.server_close(); app.store.close(); shutil.rmtree(d, ignore_errors=True)

    def test_github_remote_without_token_warns_once_and_keeps_queue(self):
        d = tempfile.mkdtemp(prefix="ofsi_notoken_"); app = App(d, ""); s = app.store
        try:
            pub = Publisher(s, "https://github.com/o/r.git", "ofsi-distributed-results", "", pathlib.Path(d) / "pub"); calls = []; pub._git = lambda *a, **k: calls.append(a)
            with s.tx() as db: s.enqueue_publish(db, "reports/e/telemetrie.json", {"a": 1}, replace=True)
            self.assertEqual(pub.flush(), {"blocked": "jeton GitHub absent"}); self.assertEqual(pub.flush(), {"blocked": "jeton GitHub absent"}); self.assertEqual(calls, [])
            self.assertEqual(len(s.q("SELECT 1 FROM events WHERE type='publish_unconfigured' AND attention=1")), 1); self.assertEqual(s.q1("SELECT status FROM publish")["status"], "pending")
        finally: s.close(); shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
