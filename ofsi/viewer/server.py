"""Superviseur du visualiseur (127.0.0.1 uniquement). Sert l'interface, liste cartes/agents, lit l'architecture du checkpoint, fixe OFSI_OBS puis lance/relance le processus de jeu
(`ofsi.viewer.worker`, un processus = un profil d'observation) et lui relaie /api/game/*. N'importe PAS ofsi.rl2.space.
Lancement : python -m ofsi.viewer.server [--port 8780] [--no-browser]   (Windows : python.exe -X utf8 -m ofsi.viewer.server)"""
import sys, os, re, json, time, glob, socket, argparse, pathlib, subprocess, threading, http.client
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from ofsi.viewer import common

MAP_RE = re.compile(r"^[A-Za-z0-9_]{1,40}$")
DIFFS = ("Easy", "Medium", "Hard", "Impossible")
SCRIPT_AGENTS = {"teacher2": "Professeur scripte v2 (sans alliance)", "teacher_threats": "Professeur scripte v2 (alliances contre les menaces)", "teacher3": "Professeur scripte v3", "random": "Aleatoire (actions legales)"}
PREFERRED = ["runs/arm_C_medium/ckpt_latest.pt", "runs/arm_B_anchor/ckpt_latest.pt"]
_PROFILES = {}


def list_maps():
    f = ROOT / "registry" / "maps_official.json"
    try: return [{"id": m["id"], "tiles": m["tiles"], "w": m["width"], "h": m["height"], "land": m["landTiles"], "nations": m.get("defaultNationCount")} for m in json.loads(f.read_text(encoding="utf-8")) if not m.get("hidden")]
    except Exception: return [{"id": x, "tiles": None} for x in ("Onion", "World", "World4000")]


def list_ckpts():
    out = []
    for p in sorted(glob.glob(str(ROOT / "runs" / "*" / "ckpt_latest.pt"))):
        rel = pathlib.Path(p).relative_to(ROOT).as_posix(); out.append({"path": rel, "sha256_present": os.path.exists(p + ".sha256"), "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p)))})
    return out


def profile_for(path):
    p = (ROOT / path).resolve()
    try: p.relative_to(ROOT.resolve())
    except ValueError: raise ValueError("checkpoint hors du depot")
    if p.suffix != ".pt" or not p.is_file(): raise ValueError("checkpoint introuvable")
    key = (str(p), p.stat().st_mtime)
    if key not in _PROFILES: _PROFILES[key] = common.ckpt_profile(p)
    return _PROFILES[key]


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p



_FAST_ALL = ["border", "inter", "land", "grid", "build", "spawn", "view", "boat", "ghost"]


def viewer_fast(raw):
    """STR-065 : la voie « view » du moteur neutralise les mises a jour de rendu et le daemon refuse alors la commande viewer. Le processus de visualisation retire donc `view` de la voie effective
    (non defini / "1" / "all" -> toutes les optimisations SAUF view ; liste -> la liste privee de view ; "0"/vide -> reference). Les autres processus (entrainement) ne sont pas modifies."""
    r = (raw if raw is not None else "1").strip()
    if r in ("", "0"): return r
    sel = _FAST_ALL if r in ("1", "all") else [k.strip() for k in r.split(",") if k.strip()]
    return ",".join(k for k in sel if k != "view") or "0"


class WorkerMgr:
    def __init__(self): self.proc = None; self.port = None; self.env_key = None; self.lock = threading.RLock(); self.ready = False
    def alive(self): return self.ready and self.proc is not None and self.proc.poll() is None
    def ensure(self, envvars):
        key = tuple(sorted(envvars.items()))
        with self.lock:
            if self.alive() and key == self.env_key: return self.port
            self.kill(); self.ready = False
            env = {**os.environ, **envvars, "OFSI_FAST": viewer_fast(os.environ.get("OFSI_FAST"))}; self.port = free_port()
            self.proc = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "ofsi.viewer.worker", "--port", str(self.port)], cwd=str(ROOT), env=env, stdout=None if os.environ.get("OFSI_VIEWER_DEBUG") else subprocess.DEVNULL,
                                         stderr=None if os.environ.get("OFSI_VIEWER_DEBUG") else subprocess.DEVNULL); self.env_key = key
            for _ in range(200):                                       # attente du port (import de torch compris)
                try: socket.create_connection(("127.0.0.1", self.port), 0.2).close(); self.ready = True; return self.port
                except OSError: time.sleep(0.1)
                if self.proc.poll() is not None: raise RuntimeError("le processus de jeu s'est arrete au demarrage (relancer avec OFSI_VIEWER_DEBUG=1)")
            raise RuntimeError("le processus de jeu ne repond pas")
    def kill(self):
        self.ready = False
        if self.proc is not None and self.proc.poll() is None:
            try: self.proc.terminate(); self.proc.wait(5)
            except Exception: self.proc.kill()
        self.proc = None


MGR = WorkerMgr()


def validate_cfg(b):
    c = {}
    m = str(b.get("map", "Onion"))
    if not MAP_RE.match(m) or m not in {x["id"] for x in list_maps()}: raise ValueError("carte inconnue")
    c["map"] = m; c["bots"] = max(0, min(1000, int(b.get("bots", 20)))); c["difficulty"] = b.get("difficulty", "Easy")
    if c["difficulty"] not in DIFFS: raise ValueError("difficulte inconnue")
    nat = b.get("nations", "default")
    c["nations"] = nat if nat in ("default", "disabled") else int(nat)
    for k in ("compact", "overtime"):
        if b.get(k) is not None: c[k] = bool(b[k])
    if b.get("profile") in ("public_ffa",): c["profile"] = "public_ffa"
    if b.get("seed"):
        if not re.match(r"^[A-Za-z0-9]{8,10}$", str(b["seed"])): raise ValueError("graine : 8 a 10 caracteres alphanumeriques")
        c["seed"] = str(b["seed"])
    c["agent"] = str(b.get("agent", "teacher2")); c["sample"] = bool(b.get("sample", True)); c["speed"] = float(b.get("speed", 8)); c["max_steps"] = max(1, min(20000, int(b.get("max_steps", 1500))))
    c["decide_every"] = 20; c["continue_after_end"] = bool(b.get("continue_after_end", True)); c["start_paused"] = bool(b.get("start_paused", False))
    rec = b.get("record", "off")
    if rec not in ("off", "train", "eval"): raise ValueError("record : off | train | eval")
    c["record"] = rec
    return c


def start_game(body):
    cfg = validate_cfg(body)
    if cfg["agent"].endswith(".pt"):
        prof = profile_for(cfg["agent"]); env = prof["env"]; cfg["_profile"] = prof["env"]
    elif cfg["agent"] in SCRIPT_AGENTS: env = {"OFSI_OBS": "v2", "OFSI_N_PLAYERS": "24", "OFSI_AGG": "0"}
    else: raise ValueError("agent inconnu")
    port = MGR.ensure(env)
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=120); c.request("POST", "/api/game/start", json.dumps(cfg), {"Content-Type": "application/json"}); r = c.getresponse(); data = r.read(); c.close()
    return r.status, data


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _proxy(self, method, body=None):
        if not MGR.alive():
            if self.path.startswith("/api/game/state"): return common.send(self, 200, json.dumps({"status": "idle", "error": None}))
            return common.send(self, 409, '{"error":"aucune partie"}')
        try:
            c = http.client.HTTPConnection("127.0.0.1", MGR.port, timeout=300); c.request(method, self.path, body, {"Content-Type": "application/json"} if body else {}); r = c.getresponse(); data = r.read(); c.close()
        except Exception as e: return common.send(self, 502, json.dumps({"error": "processus de jeu injoignable : " + str(e)}))
        self.send_response(r.status)
        for k in ("Content-Type", "Content-Encoding", "X-Seq", "X-W", "X-H"):
            if r.getheader(k): self.send_header(k, r.getheader(k))
        self.send_header("Content-Length", str(len(data))); self.send_header("Cache-Control", "no-store"); self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path == "/api/viewer/config":
            cks = list_ckpts(); default = next((p for p in PREFERRED if any(c["path"] == p for c in cks)), cks[0]["path"] if cks else "teacher2")
            return common.send(self, 200, json.dumps({"maps": list_maps(), "ckpts": cks, "scripts": SCRIPT_AGENTS, "difficulties": DIFFS, "default_agent": default, "root": str(ROOT)}))
        if u.path == "/api/viewer/profile":
            try: return common.send(self, 200, json.dumps(profile_for(q.get("ckpt", [""])[0])))
            except Exception as e: return common.send(self, 400, json.dumps({"error": str(e)}))
        if u.path.startswith("/api/game/"): return self._proxy("GET")
        common.serve_static(self, u.path)
    def do_POST(self):
        u = urlparse(self.path)
        try: raw = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0))
        except Exception: raw = b""
        if u.path == "/api/game/start":
            try:
                code, data = start_game(json.loads(raw or b"{}"))
                return common.send(self, code, data)
            except Exception as e: return common.send(self, 400, json.dumps({"error": str(e)}))
        if u.path.startswith("/api/game/"): return self._proxy("POST", raw)
        common.send(self, 404, '{"error":"introuvable"}')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8780); ap.add_argument("--no-browser", action="store_true"); a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H); srv.daemon_threads = True      # loopback uniquement
    url = f"http://127.0.0.1:{a.port}/"; print("visualiseur OpenFront SI :", url, flush=True)
    if not a.no_browser:
        try: import webbrowser; webbrowser.open(url)
        except Exception: pass
    try: srv.serve_forever()
    finally: MGR.kill()


if __name__ == "__main__": main()
