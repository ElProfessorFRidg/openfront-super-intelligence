"""Utilitaires de test : lancement d'un processus de jeu (worker) ou du superviseur, appels HTTP."""
import os, sys, json, time, socket, subprocess, pathlib, http.client, zlib, base64
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Proc:
    def __init__(self, module, env=None, args=(), log=None):
        self.port = free_port(); e = {**os.environ, **(env or {})}
        out = open(log, "wb") if log else subprocess.DEVNULL
        self.p = subprocess.Popen([sys.executable, "-X", "utf8", "-m", module, "--port", str(self.port), *args], cwd=str(ROOT), env=e, stdout=out, stderr=out)
        for _ in range(300):
            try: socket.create_connection(("127.0.0.1", self.port), 0.2).close(); break
            except OSError: time.sleep(0.1)
        else: raise RuntimeError("processus non demarre")
    def get(self, path, raw=False, timeout=300):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout); c.request("GET", path); r = c.getresponse(); d = r.read(); h = dict(r.getheaders()); c.close()
        if raw: return r.status, d, h
        return json.loads(d)
    def post(self, path, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300); c.request("POST", path, json.dumps(body), {"Content-Type": "application/json"}); r = c.getresponse(); d = r.read(); c.close(); return json.loads(d)
    def stop(self):
        try: self.post("/api/game/control", {"action": "stop"})
        except Exception: pass
        self.p.terminate()
        try: self.p.wait(10)
        except Exception: self.p.kill()


def worker(obs="v2", n_players="24", agg="0", log=None): return Proc("ofsi.viewer.worker", {"OFSI_OBS": obs, "OFSI_N_PLAYERS": n_players, "OFSI_AGG": agg}, log=log)


def wait_status(w, want, timeout=600, poll=0.5):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = w.get("/api/game/state")
        if s["status"] in want: return s
        if s["status"] == "error": raise RuntimeError(s["error"])
        time.sleep(poll)
    raise TimeoutError(f"statut {want} non atteint ({s['status']})")


def owners_http(w):
    st, d, h = w.get("/api/game/owners", raw=True)
    return np.frombuffer(zlib.decompress(d), np.uint16).copy(), int(h["X-Seq"])


def decode_frame_tiles(f):
    n = f["nTiles"]
    if not n: return np.zeros(0, np.uint32), np.zeros(0, np.uint16)
    raw = zlib.decompress(base64.b64decode(f["tilesZ"])); return np.frombuffer(raw, np.uint32, n), np.frombuffer(raw, np.uint16, n, offset=4 * n)
