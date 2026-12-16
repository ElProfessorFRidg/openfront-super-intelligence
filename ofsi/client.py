"""Client Python du démon OpenFront headless (un processus Node par environnement)."""
import json, os, subprocess, pathlib, threading, collections

ROOT = pathlib.Path(__file__).resolve().parents[1]
def _find_node():
    """Node 24 : OFSI_NODE, sinon copie portable de tools/ (Windows ou npm 'node@24' sous Linux), sinon `node` du PATH."""
    if os.environ.get("OFSI_NODE"): return pathlib.Path(os.environ["OFSI_NODE"])
    for c in (ROOT / "tools/node24/node-v24.22.3-win-x64/node.exe", ROOT / "node/node.exe", ROOT / "tools/node24/node_modules/node/bin/node"):          # node/node.exe = distribution portable Windows
        if c.exists(): return c
    import shutil
    return pathlib.Path(shutil.which("node") or "node")
NODE = _find_node()
ENGINE = ROOT / "vendor/openfront-engine"
_N_PLAYERS = int(os.environ.get("OFSI_N_PLAYERS", 64 if os.environ.get("OFSI_OBS") in ("v3", "v4") else 24))      # DOIT rester coherent avec ofsi/rl2/space.py


_LINKS_OK = set(); _LINKS_LOCK = threading.Lock()


def _repair_links(engine):
    """Liens npm d'espaces de travail du moteur (node_modules/@openfront/* -> packages/*) verifies/repares UNE fois par processus, AVANT de lancer Node :
    sous Windows, un agent worker ancien pouvait les laisser casses (« Cannot find package '@openfront/engine' / 'resources' »). Le correctif vit dans le
    code de la VERSION, donc il s'applique quel que soit l'agent installe sur le PC (auto-test canari compris)."""
    key = str(engine)
    if key in _LINKS_OK: return
    with _LINKS_LOCK:
        if key in _LINKS_OK: return
        try:
            import sys
            if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
            from distributed.common import engine_links
            fixed = engine_links.repair(engine)
            if fixed: print(f"[ofsi] liens du moteur repares : {', '.join(fixed)}", flush=True, file=sys.stderr)
            _LINKS_OK.add(key)
        except Exception as e:                                  # jamais bloquant : Node signalera l'erreur exacte ; on reverifiera au prochain demarrage
            import sys; print(f"[ofsi] verification des liens du moteur impossible : {type(e).__name__}: {e}", flush=True, file=sys.stderr)


class OFEnvProc:
    def __init__(self):
        engine = ENGINE.resolve(strict=True)
        _repair_links(engine)
        env = dict(os.environ)
        # TOUJOURS la tsconfig du moteur (useDefineForClassFields=false ; sans elle le moteur plante sous Windows), chemin absolu resolu (jonction Windows) : une valeur relative heritee du lanceur ne suffit pas.
        env["TSX_TSCONFIG_PATH"] = str(engine / "tsconfig.json")
        daemon = os.environ.get("OFSI_DAEMON", "osi/daemon.mts")      # perf/diff_engine.py : copie gelee de l'adaptateur de reference (osi_ref/) ; defaut inchange
        self.p = subprocess.Popen([str(NODE), "--import", "tsx", daemon], cwd=engine, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=(None if os.environ.get('OFSI_STDERR') else subprocess.PIPE), text=True, encoding="utf-8", errors="replace", bufsize=1, env=env)
        self._id = 0; self.err_tail = collections.deque(maxlen=40)
        if self.p.stderr is not None:                         # stderr du moteur : dernieres lignes gardees en memoire (cause exacte si le demon meurt), jamais un fichier qui grossit
            threading.Thread(target=self._pump_err, daemon=True).start()

    def _pump_err(self):
        try:
            for line in self.p.stderr: self.err_tail.append(line.rstrip()[:500])
        except (OSError, ValueError): pass

    def call(self, cmd, **kw):
        self._id += 1
        self.p.stdin.write(json.dumps({"id": self._id, "cmd": cmd, **kw}) + "\n"); self.p.stdin.flush()
        r = self._read_json()
        if not r.get("ok", False) and r.get("error") and cmd != "step":
            raise RuntimeError(r["error"])
        return r

    # --- mode asynchrone (vectorisation) : envoyer à tous, puis lire tous ---
    def send(self, cmd, **kw):
        self._id += 1; self.p.stdin.write(json.dumps({"id": self._id, "cmd": cmd, **kw}) + chr(10)); self.p.stdin.flush()
    def recv(self): return self._read_json()

    def _read_json(self):
        """Lit la prochaine reponse JSON ; toute ligne parasite (bruit du moteur sur stdout) est ignoree et comptee, jamais fatale."""
        while True:
            line = self.p.stdout.readline()
            if not line:
                try: self.p.wait(timeout=3)
                except Exception: pass
                tail = "\n".join(list(getattr(self, "err_tail", ()))[-25:])
                raise RuntimeError(f"démon terminé (code {self.p.poll()})" + (f" ; sortie d'erreur du moteur :\n{tail}" if tail else " (relancer avec OFSI_STDERR=1 ; cause connue : tsconfig du moteur non appliquee, voir adapter/fieldcheck.mts)"))
            s = line.lstrip()
            if s.startswith("{"):
                try: return json.loads(s)
                except json.JSONDecodeError: pass
            self.noise_lines = getattr(self, "noise_lines", 0) + 1
    def step_obs(self, ticks=1, intents=None, agents=(0,), costs=False): return self.call("step_obs", ticks=ticks, intents=intents or [], agents=list(agents), costs=costs)
    def build_tiles(self, unit, agent=0, max_tiles=6): return self.call("build_tiles", agent=agent, unit=unit, max=max_tiles)["tiles"]

    def reset(self, **opts): return self.call("reset", opts=opts)
    def step(self, ticks=1, intents=None): return self.call("step", ticks=ticks, intents=intents or [])
    def observe(self, agent=0, grid=False): return self.call("observe", agent=agent, grid=grid)["obs"]
    def legal(self, agent=0): return self.call("legal", agent=agent)["legal"]
    def legal_at(self, tile, agent=0, units=None): return self.call("legal_at", agent=agent, tile=tile, units=units)["legal"]
    def spawn_candidates(self, stride=12, min_tiles=40): return self.call("spawn_candidates", stride=stride, minTiles=min_tiles)["tiles"]
    def landmasses(self, tiles=None): r = self.call("landmasses", tiles=tiles or []); return r["sizes"], r["of"]
    def cands(self, kind, agent=0, **kw): return self.call("cands", kind=kind, agent=agent, **kw)["cands"]
    def state2(self, agent=0, max_players=None): max_players = max_players or _N_PLAYERS; return self.call("state2", agent=agent, maxPlayers=max_players)
    def step_state(self, ticks=1, intents=None, agent=0, max_players=None): max_players = max_players or _N_PLAYERS; return self.call("step_state", ticks=ticks, intents=intents or [], agent=agent, maxPlayers=max_players)
    def grid2(self, agent=0, size=32): return self.call("grid2", agent=agent, size=size)
    def views4(self, agent=0, loc=None, loc_side=None): return self.call("views4", agent=agent, loc=loc, **({"locSide": loc_side} if loc_side else {}))["v"]      # profil v4 (OPT-IN), lecture seule
    def boat_track(self, agent=0): return self.call("boat_track", agent=agent)["t"]                                                                         # suivi des transports (OPT-IN), lecture seule
    def warship_dst(self, agent=0, boats=None, **kw): return self.call("warship_dst", agent=agent, boats=boats or [], **kw)["cands"]      # escorte (OPT-IN, OFSI_ESCORT=1), lecture seule
    def warships_info(self, agent=0): return self.call("warships_info", agent=agent)["ws"]                                                       # TEST/AUDIT : etat de mes navires de guerre
    def snapshot(self): return self.call("snapshot")["snap"]
    def restore(self, snap): return self.call("restore", snap=snap)
    def result(self): return self.call("result")["result"]

    def close(self):
        try: self.call("close")
        except Exception: pass
        self.p.kill()
        self.p.wait()
