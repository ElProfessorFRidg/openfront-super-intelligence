"""Processus de jeu du visualiseur : serveur HTTP (127.0.0.1) + partie en direct. Un processus = un profil d'observation (OFSI_OBS fixe par le superviseur AVANT l'import de ofsi.rl2.space).
Lancement direct possible : OFSI_OBS=v2 python -m ofsi.viewer.worker --port 8771 [--autostart '{"map":"Onion",...}']"""
import sys, os, json, argparse, pathlib, threading
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from ofsi.viewer import common
from ofsi.viewer.live import Live, SPEEDS

LIVE = Live()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); send = lambda c, b, t="application/json", e=None: common.send(self, c, b, t, e)
        if not u.path.startswith("/api/game/"): return common.serve_static(self, u.path)
        ep = u.path[len("/api/game/"):]
        if ep == "state": return send(200, json.dumps(LIVE.state(), default=str))
        if ep == "snapshot":
            s = LIVE.snapshot(); return send(200, json.dumps(s, default=str, separators=(",", ":"))) if s else send(409, '{"error":"aucune partie"}')
        if ep == "terrain":
            if LIVE.terrain_z is None: return send(409, '{"error":"aucune partie"}')
            return send(200, LIVE.terrain_z, "application/octet-stream", {"Content-Encoding": "deflate", "X-W": LIVE.W, "X-H": LIVE.H})
        if ep == "owners":
            b, seq = LIVE.owners_bytes()
            if b is None: return send(409, '{"error":"aucune partie"}')
            return send(200, b, "application/octet-stream", {"Content-Encoding": "deflate", "X-Seq": seq, "X-W": LIVE.W, "X-H": LIVE.H})
        if ep == "frames":
            r = LIVE.frames_since(int(q.get("since", ["0"])[0]))
            if r is None: return send(409, '{"error":"aucune partie"}')
            return send(200, r["raw"] if "raw" in r else json.dumps(r))
        if ep == "audit": return send(200, json.dumps(LIVE.run_job(self.server.audit_fn), default=str))
        send(404, '{"error":"introuvable"}')
    def do_POST(self):
        u = urlparse(self.path); send = lambda c, b: common.send(self, c, b)
        try: body = common.read_json(self)
        except Exception as e: return send(400, json.dumps({"error": str(e)}))
        if u.path == "/api/game/start":
            try: LIVE.start(body)
            except Exception as e: return send(500, json.dumps({"error": str(e)}))
            return send(200, '{"ok":true}')
        if u.path == "/api/game/control": return send(200, json.dumps(LIVE.control(str(body.get("action")), body.get("value"))))
        if u.path == "/api/game/shutdown": threading.Thread(target=lambda: (LIVE.control("stop"), os._exit(0)), daemon=True).start(); return send(200, '{"ok":true}')
        send(404, '{"error":"introuvable"}')


def make_audit(live):
    """Compare, DANS le thread de jeu et a l'instant exact, l'etat servi a l'interface (api) et l'etat relu directement dans le moteur (engine)."""
    import numpy as np
    def audit():
        e = live.sess.e; res = e.result(); aud = e.call("viewer", op="audit")
        with live.cond:
            rows = {r[0]: r for r in live.last["players"]}; cnt = {}
            lv = {}
            for u in live.units.values(): t = live.meta["unitTypes"][u[1]]; cnt[t] = cnt.get(t, 0) + 1; lv[t] = lv.get(t, 0) + u[4]
            per = np.bincount((live.owners & 0x7fff).astype(np.int64), minlength=max(rows) + 2)
            api = {"tick": live.tick, "alive": sorted(s for s, r in rows.items() if r[1]), "players": {str(s): {"tiles": r[2], "troops": r[3], "gold": r[4], "alive": r[1], "ownerTilesFromMap": int(per[s]) if s < len(per) else 0} for s, r in rows.items()},
                   "unitCounts": cnt, "unitLevelSums": lv, "nUnits": len(live.units), "alliances": sorted([a[0], a[1]] for a in live.last["alliances"]), "winner": live.last["win"]["winner"], "ownersFallout": int((live.owners & 0x8000 > 0).sum())}
        by_id = {p["id"]: p["sid"] for p in live.roster.values()}
        eng_players = {str(by_id[p["id"]]): {"tiles": p["tiles"], "troops": p["troops"], "gold": p["gold"], "alive": 1 if p["alive"] else 0} for p in res["players"] if p["id"] in by_id}
        return {"api": api, "engine": {"result": res, "resultPlayers": eng_players, "audit": aud, "winner": res["winner"]}, "tick_result": res["tick"]}
    return audit


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, required=True); ap.add_argument("--autostart", default=""); a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H); srv.daemon_threads = True; srv.audit_fn = make_audit(LIVE)
    print(f"worker pret : http://127.0.0.1:{a.port} (OFSI_OBS={os.environ.get('OFSI_OBS')})", flush=True)
    if a.autostart: LIVE.start(json.loads(a.autostart))
    srv.serve_forever()
