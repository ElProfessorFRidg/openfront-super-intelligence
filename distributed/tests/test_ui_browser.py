"""Verification dans un VRAI navigateur (Chromium via Playwright, Node) : connexion, WebSocket en direct, navigation par pages et clavier, journaux filtres en direct, palette,
diagnostics, alertes, PWA (manifeste + service worker), hors ligne, mobile sans defilement horizontal, aucune erreur JavaScript. Ignore si Node/Playwright sont absents (CI par defaut).
Lancer : NODE_PATH=$(npm root -g) python -m unittest distributed.tests.test_ui_browser -v"""
import os, pathlib, shutil, subprocess, tempfile, threading, time, unittest
from http.server import ThreadingHTTPServer
from distributed.coordinator.server import App, Handler


def have_playwright():
    if not shutil.which("node"): return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, env={**os.environ}).returncode == 0


@unittest.skipUnless(have_playwright(), "Node + Playwright indisponibles")
class Browser(unittest.TestCase):
    def test_console_in_real_browser(self):
        tmp = tempfile.mkdtemp(); app = App(tmp, "admin-token-0123456789abcdef", "read-token-0123456789abcdef"); self.addCleanup(app.stop.set); self.addCleanup(app.store.db.close)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (Handler,), {"app": app})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        enroll = app.store.create_enroll("t"); wid, _ = app.store.enroll(enroll, "PC-demo", {"cores": 8, "ram_gb": 16, "engine": True})
        import json as _j, math
        from distributed.common.protocol import Client
        Client(f"http://127.0.0.1:{srv.server_port}", "admin-token-0123456789abcdef").post("/api/v1/console/tasks", {"preset": "synthetic", "name": "Tâche de démonstration", "params": {"steps": 40}})
        adm = Client(f"http://127.0.0.1:{srv.server_port}", "admin-token-0123456789abcdef")
        def evres(rate):
            out = {"heldout": {}}
            for d, f in (("Easy", 1.0), ("Medium", .8), ("Hard", .55), ("Impossible", .2)):
                k = round(min(16, 16 * rate * f)); out["heldout"][d] = {"parties": 16, "victoires": k, "taux": round(k / 16, 3), "ic95": [0, 1]}
            k = sum(v["victoires"] for v in out["heldout"].values()); out["heldout"]["ALL"] = {"parties": 64, "victoires": k, "taux": round(k / 64, 3), "ic95": [0, 1]}; return out
        common = {"maps": "heldout", "difficulties": "Easy,Medium,Hard,Impossible", "per": 8, "bots": "12", "envs": 4, "seed0": 2000000, "max_steps": 1500}
        for nm, ag, rate in (("Éval professeur", "teacher", .9), ("Éval aléatoire", "random", .25)):
            e = adm.post("/api/v1/console/tasks", {"preset": "eval", "name": nm, "params": {"agent": ag, **common}})["created"][0]
            with app.store.lock: app.store.db.execute("UPDATE tasks SET status='succeeded', result=? WHERE id=?", (_j.dumps({"summary": "ok", "n": 64, "by_difficulty": evres(rate)}), e)); app.store.db.commit()
            import hashlib, random as _r
            rg = _r.Random(7); parties = [{"cfg": {"map": m, "difficulty": d, "bots": 12, "_id": f"{m}{d}{i}"}, "end": "win" if rg.random() < rate else "timeout", "win": rg.random() < rate, "progress": round(rg.random(), 3), "steps": 100 + i, "tick": 900} for m in ("Europe", "Asie", "Monde") for d in ("Easy", "Medium", "Hard", "Impossible") for i in range(5)]
            body = _j.dumps({"agent": ag, "specs": len(parties), "secondes": 42, "resume": evres(rate), "usage_types": {"ATTACK": 120 if ag == "teacher" else 10, "BUILD": 60, "SPAWN": 5}, "parties": parties}).encode(); sha = hashlib.sha256(body).hexdigest()
            adm._req("PUT", f"/api/v1/artifacts/{sha}?kind=eval&task={e}&name=eval_agent.json", raw=body)
        rpe = adm.post("/api/v1/console/tasks", {"preset": "paired", "name": "Replay A/B", "params": {"agent_a": "teacher", "agent_b": "random", **common, "seed0": 3000000}})["created"][0]    # categorie 07 : traces format 2 REELLES (images + inspecteur)
        with app.store.lock: app.store.db.execute("UPDATE tasks SET status='succeeded', result=?, created=created-100 WHERE id=?", (_j.dumps({"n": 4, "a_wins": 0, "b_wins": 0, "b_only": 0, "a_only": 0, "p": 1}), rpe)); app.store.db.commit()
        for nm, src in (("trace_agent_a.json", "trace_replay_teacher.json"), ("trace_agent_b.json", "trace_replay_random.json")):
            body = (pathlib.Path(__file__).with_name("fixtures") / src).read_bytes(); import hashlib as _hh; adm._req("PUT", f"/api/v1/artifacts/{_hh.sha256(body).hexdigest()}?kind=trace&task={rpe}&name={nm}", raw=body)
        pe = adm.post("/api/v1/console/tasks", {"preset": "paired", "name": "A contre B", "params": {"agent_a": "teacher", "agent_b": "random", **common}})["created"][0]
        with app.store.lock: app.store.db.execute("UPDATE tasks SET status='succeeded', result=? WHERE id=?", (_j.dumps({"n": 60, "a_wins": 52, "b_wins": 17, "b_only": 3, "a_only": 38, "p": 1e-8}), pe)); app.store.db.commit()
        fx = pathlib.Path(__file__).with_name("fixtures") / "trace_real_sample.json"; trace_a = fx.read_bytes(); tb = _j.loads(trace_a)
        first = next(iter(tb["games"].values())); first["steps"][3][2] = [[2, 5, 1]]                     # B decide autre chose a la decision 3 : divergence connue
        trace_b = _j.dumps(tb, separators=(",", ":")).encode()
        for nm, body, tk in (("trace_agent_a.json", trace_a, pe), ("trace_agent_b.json", trace_b, pe)):
            import hashlib as _hh; adm._req("PUT", f"/api/v1/artifacts/{_hh.sha256(body).hexdigest()}?kind=trace&task={tk}&name={nm}", raw=body)
        tid = app.store.q("SELECT id FROM tasks WHERE kind='synthetic'")[0]["id"]
        bad = adm.post("/api/v1/console/tasks", {"preset": "synthetic", "name": "Calcul interrompu", "params": {"steps": 40}})["created"][0]    # vraie tâche échouée (carte « À traiter » avec Relancer)
        with app.store.lock: app.store.db.execute("UPDATE tasks SET status='failed', reason=?, finished=?, lease_worker=?, attempts=3 WHERE id=?", ("Mémoire insuffisante sur la machine", time.time() - 600, wid, bad)); app.store.db.commit()
        import hashlib as _h
        for kind, nm, data in (("checkpoint", "ckpt_latest.pt", b"poids-fictifs-de-test"), ("dataset", "demos.npz", b"x" * 2048)):
            sha = _h.sha256(data).hexdigest(); adm._req("PUT", f"/api/v1/artifacts/{sha}?kind={kind}&task={tid}&name={nm}", raw=data)
        app.store.add_version({"version": "abcdef12", "commit": "a" * 40, "bundle_sha256": "b" * 64, "compat": {"model": "m1"}}, "approved")
        app.store.add_version({"version": "cafe0001", "commit": "c" * 40, "bundle_sha256": "d" * 64, "compat": {"model": "m1"}}, "canary")      # version à approuver (glissière et fiche de confirmation)
        with app.store.lock:
            app.store.db.execute("UPDATE tasks SET status='running', lease_worker=?, progress=? WHERE id=?", (wid, _j.dumps({"step": 10, "total": 40}), tid))
            for i in range(40): app.store.db.execute("INSERT INTO metrics(task_id,step,t,row) VALUES(?,?,?,?)", (tid, i, time.time() + i, _j.dumps({"update": i, "winrate": 0.2 + 0.4 * (1 - math.exp(-i / 12))})))
            app.store.db.commit()
        from distributed.coordinator import ext_runtime as XR                                          # installation du moteur en cours + statut systeme rapporte
        jr = XR.request(app, wid, "cu132"); XR.r_progress(app, {"worker": wid, "body": {"job": jr["jid"], "lines": ["[venv] ...", "[pip] ...", "     Collecting torch==2.15.0+cu132"]}})
        XR._store_system(app.store, wid, {"runtime": {"present": False}, "engine": {"ok": False}, "gpus": [{"name": "RTX 3060", "driver": "581.15"}], "autostart": {"mode": "unsupported"}, "launch": "console", "agent": "1.8"})
        trigger = pathlib.Path(tmp) / "trigger"; stop = threading.Event()
        def feeder():
            while not stop.wait(0.3):
                if trigger.exists():
                    trigger.unlink()
                    with app.store.lock: app.store.event(app.store.db, "task_failed", "error", task="demo-1", worker=wid, attention=True, error="boom token=SECRET"); app.store.db.commit()
        threading.Thread(target=feeder, daemon=True).start(); self.addCleanup(stop.set)
        env = {**os.environ, "OFSI_URL": f"http://127.0.0.1:{srv.server_port}", "OFSI_TOKEN": "admin-token-0123456789abcdef", "OFSI_TRIGGER": str(trigger), "OFSI_SHOTS": tmp, "OFSI_READ": "read-token-0123456789abcdef"}
        r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("ui_browser_check.js"))], capture_output=True, text=True, env=env, cwd=tmp, timeout=180)
        print(r.stdout, r.stderr); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for needle in ("fresh: \u25cf En direct", "machines on home: 1", "hash: #/taches", "live row ok", "filtered: 1", "secret leaked: false", "diag items:", "tooltip:", "drawer closed: 0", "theme: light", "sw: true", "offline: true", "hscroll: false", "tabbar visible: true", "read-only create button visible: false", "compare curves: 1", "compare eval rows: 2", "compare paired cards: 2", "compare sequential block: 2", "compare notebook form: 1", "studio pipelines presets: 2", "compare heatmap rows: 4", "compare usage bars: 3", "models rows: 1", "data rows: 7", "versions rows: 2", "pilot workers rows: 1", "pilot mode: auto", "pilot mode saved: off", "favorites machine: true", "favorites tasks filter: 1", "arena timeline: ok", "arena rows: ok", "arena divergence: ok", "replay canvases: 2", "replay colors: ok", "replay seek: ok", "replay play: ok", "replay hover: ok", "inspector statuses: ok", "inspector seek: ok", "tournaments section: ok", "home verdict equals bar badge: ok", "home retry one click: ok", "focus after retry: ok", "approve needs confirmation: ok", "approve closed without effect: ok", "revoke needs confirmation: ok", "revoke kept without effect: ok", "attention ack1: ok", "experiment priority: ok", "no page overflows at 390: ok", "phone search reachable: ok", "old routes redirect: ok", "read-only no write control: ok", "machine renamed: ok", "agent card: ok", "machine canary: ok", "runtime card: ok", "runtime drawer log: ok", "task version button on succeeded task: 0", "js errors: []"): self.assertIn(needle, r.stdout)


if __name__ == "__main__":
    unittest.main()
