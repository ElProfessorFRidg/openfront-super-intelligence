"""Coordinateur OpenFront SI (VPS) : API HTTP JSON + interface de supervision. Bibliotheque standard uniquement (image Docker ~50 Mo, ~30-60 Mo de RAM).

Roles et jetons (en-tete Authorization: Bearer ...) :
  admin   OFSI_ADMIN_TOKEN (Claude Cloud, vous, dashboard)    -> tout
  lecture OFSI_READ_TOKEN (optionnel)                         -> GET d'etat uniquement
  worker  jeton propre a chaque machine (obtenu par enrolement, revocable individuellement) -> ses baux, ses artefacts, telechargements
TLS : assure par Caddy (docker-compose) ou directement (--tls-cert/--tls-key). Ne jamais exposer ce port en clair sur Internet.
Usage : python -m distributed.coordinator.server --data ./coord-data --port 8787"""
import argparse, base64, hashlib, hmac, json, os, re, select, ssl, sys, threading, time, traceback, pathlib, math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from .store import Store, J, L, hash_token
from .planner import Planner, _device_str as _dev
from .manual import PRESETS, REQUIREMENTS, task_from_form
from ..common import bundle as B, slots as SL, device_mode as DM
from . import realtime as RT, pilot, extensions as EXT, doorbell as DB, ext_gph as GPH, instances as INST, ext_telemetry as TEL

WEB = pathlib.Path(__file__).with_name("web")                       # interface : index.html + app.css + js/ (aucun secret, servie sans authentification)
STATIC_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json", ".png": "image/png"}


CANARY_MIN_AGENT = "1.9"     # auto-test canari : agents < 1.9 cassent le moteur sous Windows (liens npm), le verdict revoquerait une bonne version (2026-12-02)


class Throttle:
    """Limitation de debit des ECHECS d'authentification/enrolement par client (anti force brute) : fenetre glissante, memoire bornee. Les requetes valides ne sont
    jamais comptees ; un client bloque recoit 429 + Retry-After. Derriere un proxy local (Caddy), l'adresse client vient de X-Forwarded-For (premier saut) SEULEMENT si
    la connexion directe est locale : un client distant ne peut pas usurper cet en-tete."""
    def __init__(self, limit=10, window=60.0, max_keys=4096): self.limit, self.window, self.max_keys = limit, window, max_keys; self.hits = {}; self.lock = threading.Lock()
    def _prune(self, now):
        if len(self.hits) > self.max_keys:
            for k in [k for k, v in self.hits.items() if not v or v[-1] < now - self.window]: self.hits.pop(k, None)
            while len(self.hits) > self.max_keys: self.hits.pop(next(iter(self.hits)))
    def blocked(self, key, now=None):
        now = now or time.time()
        with self.lock:
            v = [t for t in self.hits.get(key, []) if t > now - self.window]; self.hits[key] = v
            return (max(1, int(v[0] + self.window - now)) if len(v) >= self.limit else 0)
    def fail(self, key, now=None):
        now = now or time.time()
        with self.lock: self.hits.setdefault(key, []).append(now); self._prune(now)


def _trusted_proxies():
    """Proxys dont on accepte X-Forwarded-For : boucle locale + reseaux prives (Caddy/Traefik dans un autre conteneur Docker arrivent en 172.x/10.x).
    Reglable : OFSI_TRUSTED_PROXIES="127.0.0.1/32,10.0.0.0/8,..." ; "none" = ne jamais faire confiance a l'en-tete."""
    import ipaddress
    raw = os.environ.get("OFSI_TRUSTED_PROXIES", "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7")
    if raw.strip().lower() == "none": return []
    out = []
    for c in raw.split(","):
        try: out.append(ipaddress.ip_network(c.strip(), strict=False))
        except ValueError: pass
    return out


_TRUSTED = None


def client_key(handler):
    """Adresse du client REEL. Derriere un proxy de confiance, X-Forwarded-For est lu de DROITE a gauche : on saute les proxys de confiance et on garde
    la premiere adresse qui n'en est pas un (le client ne peut pas usurper ce que le proxy ajoute a droite). Une connexion directe n'est jamais remplacee par l'en-tete."""
    import ipaddress
    global _TRUSTED
    if _TRUSTED is None: _TRUSTED = _trusted_proxies()
    def trusted(a):
        try: ip = ipaddress.ip_address(a)
        except ValueError: return False
        return any(ip in n for n in _TRUSTED)
    ip = handler.client_address[0]
    if not trusted(ip): return ip
    hops = [h.strip() for h in (handler.headers.get("X-Forwarded-For") or "").split(",") if h.strip()]
    for h in reversed(hops):
        if not re.fullmatch(r"[0-9a-fA-F:.]{3,45}", h): break
        if not trusted(h): return h
    return hops[0] if hops and re.fullmatch(r"[0-9a-fA-F:.]{3,45}", hops[0]) else ip


def web_files():
    return sorted(f.relative_to(WEB).as_posix() for f in WEB.rglob("*") if f.is_file() and f.suffix in STATIC_TYPES)
MAX_JSON = 4 * 2**20


def mcnemar_exact(b, c):
    """p bilateral exact (binomiale, p=0,5) sur les paires discordantes b (B seul gagne) et c (A seul gagne)."""
    n = b + c
    if n == 0: return 1.0
    k = min(b, c); tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


class App:
    def __init__(self, data, admin_token, read_token="", pubkey="", quota_gb=5.0, max_artifact_mb=512, publisher=None):
        self.store = Store(data, quota_gb, max_artifact_mb); self.planner = Planner(self.store)
        if self.store.migration_snapshot:
            with self.store.tx() as db: self.store.event(db, "schema_migrated", "warning", attention=True, **self.store.migration_snapshot, rollback="restaurer ce fichier avec l'ancienne version du coordinateur")
        self.admin_h = hash_token(admin_token) if admin_token else None; self.read_h = hash_token(read_token) if read_token else None
        self.pubkey = pubkey; self.publisher = publisher; self.private = None; self._pilot_t = 0.0; self.throttle = Throttle(int(os.environ.get('OFSI_AUTH_FAIL_LIMIT', '10')), 60.0); self.stop = threading.Event(); self.broker = RT.Broker(self)
        self.bell = DB.Doorbell(); DB.install_triggers(self.store, self.bell)        # canal de controle instantane (POST /api/v1/worker/wait)
        self.public_live = GPH.PublicLive(); self.public_widget = TEL.PublicWidget(); self.instances = INST.Sessions()      # debit public (cache + limites) ; sessions simultanees d'une meme identite

    def role(self, headers):
        a = headers.get("Authorization", "")
        if not a.startswith("Bearer "): return None, None
        tok = a[7:].strip(); h = hash_token(tok)
        if self.admin_h and hmac.compare_digest(h, self.admin_h): return "admin", None
        if self.read_h and hmac.compare_digest(h, self.read_h): return "read", None
        if tok.startswith("wkr_"):
            w = self.store.worker_by_token(tok)
            if w: return "worker", w
        return None, None

    def sweeper(self, every=10, maintenance_every=600):
        last = 0
        while not self.stop.wait(every):
            try: self.planner.sweep()
            except Exception: traceback.print_exc()
            if time.time() - self._pilot_t > 30:
                self._pilot_t = time.time()
                try: pilot.tick(self)
                except Exception: traceback.print_exc()
                EXT.tick(self)
                try: INST.tick(self)
                except Exception: traceback.print_exc()
                if self.private: 
                    try: self.private.sync()
                    except Exception: traceback.print_exc()
            if time.time() - last > maintenance_every:
                last = time.time()
                try: self.store.maintenance()
                except Exception: traceback.print_exc()

    # ------------------------------------------------------------------ vues
    def status(self):
        s = self.store; q = s.q
        workers = q("SELECT w.id,w.name,w.online,w.paused,w.revoked,w.last_seen,w.hw,w.limits,w.perf,w.live,w.canary,w.idle_reason,w.agent,w.command,w.autostart,w.autostart_want,"
                    "(SELECT label FROM enroll e WHERE e.token_hash=w.enroll_hash) enroll_label FROM workers w ORDER BY w.online DESC, w.last_seen DESC")
        revoked = [{"id": w["id"], "name": w["name"], "last_seen": w["last_seen"], "hw": L(w["hw"], {}), "enroll_label": w["enroll_label"]} for w in workers if w["revoked"]]
        running = {}                                       # multi-slots : plusieurs taches actives possibles par machine
        for t in q("SELECT id,name,kind,lease_worker,progress,status,experiment_id FROM tasks WHERE status IN ('leased','running','suspending') ORDER BY started"):
            running.setdefault(t["lease_worker"], []).append(t)
        ws = []
        for w in workers:
            if w["revoked"]: continue
            rs = running.get(w["id"]) or []; r = rs[0] if rs else None
            ws.append({"id": w["id"], "name": w["name"], "online": bool(w["online"]), "paused": bool(w["paused"]), "canary": bool(w["canary"]), "last_seen": w["last_seen"],
                       "hw": L(w["hw"], {}), "limits": L(w["limits"], {}), "perf": L(w["perf"], {}), "live": L(w["live"], {}), "agent": w["agent"], "enroll_label": w["enroll_label"],
                       "stopping": w["command"] in ("stop", "restart") or (w["online"] and w["idle_reason"] in ("arret demande", "redemarrage demande")),
                       "autostart": L(w["autostart"], {}), "autostart_want": w["autostart_want"],
                       "task": ({"id": r["id"], "name": r["name"], "kind": r["kind"], "status": r["status"], "progress": L(r["progress"], {})} if r else None),
                       **({"tasks": [{"id": x["id"], "name": x["name"], "kind": x["kind"], "status": x["status"], "progress": L(x["progress"], {})} for x in rs]} if len(rs) > 1 else {}),
                       "slots": SL.worker_slots(L(w["hw"], {}), L(w["limits"], {}), w["agent"]), "free_slots": SL.free_slots(SL.worker_slots(L(w["hw"], {}), L(w["limits"], {}), w["agent"]), len(rs)),
                       "idle_reason": w["idle_reason"] if w["online"] and (not r or len(rs) < SL.worker_slots(L(w["hw"], {}), L(w["limits"], {}), w["agent"])) else ""})
        EXT.decorate_workers(self, ws)                     # extensions : statut systeme rapporte, installation du runtime (ext_runtime)
        counts = {r["status"]: r["n"] for r in q("SELECT status, COUNT(*) n FROM tasks GROUP BY status")}
        att = q("SELECT COUNT(*) n FROM events WHERE attention=1 AND acked=0")[0]["n"]
        idle = [w for w in ws if w["online"] and not w["task"] and not w["paused"]]
        exps = q("SELECT e.id,e.title,e.status,e.priority,e.hypothesis, SUM(t.status='succeeded') ok, SUM(t.status='failed') ko, SUM(t.status IN ('running','leased')) run, COUNT(t.id) n, "
                 "SUM(t.cpu_seconds) cpu_s, SUM(t.gpu_seconds) gpu_s FROM experiments e LEFT JOIN tasks t ON t.experiment_id=e.id GROUP BY e.id ORDER BY e.created DESC")
        pub = {r["status"]: r["n"] for r in q("SELECT status, COUNT(*) n FROM publish GROUP BY status")}
        return {"t": time.time(), "workers": ws, "revoked_workers": revoked, "tasks": counts, "attention": att, "idle_workers": [{"id": w["id"], "name": w["name"], "why": w["idle_reason"]} for w in idle],
                "games": {**GPH.total(self), "online": sum(1 for w in ws if w["online"]), "busy": sum(1 for w in ws if w["task"])},
                "experiments": exps, "storage": {"used_bytes": s.used_bytes(), "quota_bytes": s.quota},
                "versions": q("SELECT id,commit_sha,status,created,notes FROM versions ORDER BY created DESC LIMIT 20"), "publish": pub,
                "blocked": q("SELECT id,name,reason FROM tasks WHERE status='blocked'"), "champion": (q("SELECT sha,experiment,compare_key,t FROM champions ORDER BY id DESC LIMIT 1") or [None])[0], "waiting": q("SELECT id,name,reason FROM tasks WHERE status='waiting' LIMIT 50")}

    def tasks(self, qs):
        where, args = [], []
        if qs.get("id"): where.append("id=?"); args.append(qs["id"][0])
        if qs.get("status"): where.append("status IN (%s)" % ",".join("?" * len(qs["status"][0].split(",")))); args += qs["status"][0].split(",")
        if qs.get("experiment"): where.append("experiment_id=?"); args.append(qs["experiment"][0])
        rows = self.store.q("SELECT * FROM tasks" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY created DESC LIMIT ?", (*args, int(qs.get("limit", ["500"])[0])))
        for r in rows:
            for k in ("params", "req", "deps", "init_from", "inputs", "watch", "obsolete_if", "progress", "best", "resolved", "result", "excluded", "placement", "env"): r[k] = L(r[k])
            r.pop("fingerprint", None)
            # device_mode : '' = historique ; device_mode_effective = mode declare, ou EQUIVALENT derive de req.gpu / params.device (affichage seulement)
            r["device_mode_effective"] = r.get("device_mode") or DM.legacy_mode(r["kind"], r["req"], r["params"])
        return rows

    def events(self, qs):
        after = int(qs.get("after", ["0"])[0]); lim = min(int(qs.get("limit", ["200"])[0]), 2000); where = "seq>?"; args = [after]
        if qs.get("attention"): where += " AND attention=1 AND acked=0"
        if qs.get("task"): where += " AND task_id=?"; args.append(qs["task"][0])
        if qs.get("type"): where += " AND type=?"; args.append(qs["type"][0])
        order = "DESC" if qs.get("latest") else "ASC"
        rows = self.store.q(f"SELECT * FROM events WHERE {where} ORDER BY seq {order} LIMIT ?", (*args, lim))
        for r in rows: r["data"] = L(r["data"], {})
        return rows

    def aggregate(self, eid):
        """Agregation des evaluations appariees fragmentees (paired_eval) : somme des paires discordantes puis McNemar exact global.
        Chaque fragment a joue LES DEUX agents sur les MEMES parties, sur la MEME machine : l'appariement est valide partie par partie."""
        rows = [r for r in self.tasks({"experiment": [eid], "limit": ["100000"]}) if r["kind"] == "paired_eval"]
        groups = {}
        for r in rows:
            key = r["params"].get("compare_key") or f"{r['params'].get('agent_a_sha', '')[:8]}_vs_{r['params'].get('agent_b_sha', '')[:8]}"
            g = groups.setdefault(key, {"shards": 0, "done": 0, "n": 0, "a_wins": 0, "b_wins": 0, "b_only": 0, "a_only": 0, "machines": set(), "versions": set(), "missing": []})
            g["shards"] += 1
            res = r["result"] if isinstance(r["result"], dict) else {}
            usable = r["status"] == "succeeded" and not res.get("truncated") and not res.get("invalid_result") and type(res.get("n")) is int and res["n"] > 0
            if usable:                      # STR-077C (B2b) : un fragment tronque/invalide/sans parties n'est jamais compte comme fait (complete=False)
                g["done"] += 1
                for k in ("n", "a_wins", "b_wins", "b_only", "a_only"): g[k] += int(res.get(k, 0))
                g["machines"].add(r["lease_worker"] or res.get("worker", "")); g["versions"].add(r["resolved"].get("version", ""))
            else: g["missing"].append(f"{r['id']}:{r['status']}")
        for g in groups.values():
            g["p_mcnemar_exact"] = mcnemar_exact(g["b_only"], g["a_only"]); g["machines"] = sorted(x for x in g["machines"] if x); g["versions"] = sorted(x for x in g["versions"] if x)
            g["complete"] = g["done"] == g["shards"]
            g["warning"] = "versions de code différentes entre fragments : comparer avec prudence" if len(g["versions"]) > 1 else ""
        return groups


class Handler(BaseHTTPRequestHandler):
    app: App = None
    protocol_version = "HTTP/1.1"

    def handle(self):
        try: super().handle()
        except (ConnectionResetError, BrokenPipeError, TimeoutError): pass          # client parti en cours d'echange : sans trace d'erreur dans les journaux

    def log_message(self, fmt, *a):
        if os.environ.get("OFSI_COORD_VERBOSE"): sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    def _send(self, code, obj=None, raw=None, ctype="application/json"):
        body = raw if raw is not None else J(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

    def _drain(self):
        """Refus d'une requete AVANT lecture de son corps : le corps declare est lu (borne) puis jete. Sans cela, repondre 401/403 puis fermer la connexion avec des octets non lus
        provoque un RST : le client Windows recoit « WinError 10053 » au lieu de la reponse, et en HTTP/1.1 persistant le corps restant serait lu comme une requete."""
        try: n = int(self.headers.get("Content-Length", 0) or 0)
        except ValueError: n = 0
        if n <= 0: return
        if n > MAX_JSON: self.close_connection = True; return
        try: self.rfile.read(n)
        except OSError: self.close_connection = True

    def _deny(self, code, obj):
        self._drain(); return self._send(code, obj)

    def _json(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        if n > MAX_JSON: raise ValueError("corps trop gros")
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _file(self, path, ctype="application/octet-stream"):
        size = os.path.getsize(path); self.send_response(200); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(size)); self.end_headers()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""): self.wfile.write(chunk)

    def do_GET(self): self._route("GET")
    def do_POST(self): self._route("POST")
    def do_PUT(self): self._route("PUT")

    def _route(self, method):
        app = self.app; u = urlparse(self.path); p = u.path; qs = parse_qs(u.query)
        try:
            if p == "/healthz": return self._send(200, {"ok": True, "t": time.time()})
            if method == "GET" and (p == "/" or p.startswith("/web/")):
                rel = "index.html" if p == "/" else p[5:]
                f = (WEB / rel).resolve()
                if not re.fullmatch(r"[\w.-]+(/[\w.-]+)*", rel) or WEB.resolve() not in f.parents or not f.is_file() or f.suffix not in STATIC_TYPES: return self._send(404, {"error": "introuvable"})
                body = f.read_bytes(); etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'
                if self.headers.get("If-None-Match") == etag: self.send_response(304); self.send_header("ETag", etag); self.send_header("Cache-Control", "no-cache"); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Type", STATIC_TYPES[f.suffix]); self.send_header("Content-Length", str(len(body))); self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-cache"); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer"); self.send_header("X-Frame-Options", "DENY"); self.end_headers(); return self.wfile.write(body)
            if method == "GET" and p in ("/manifest.webmanifest", "/sw.js", "/icon.svg"):          # coquille PWA publique (aucune donnee)
                if p == "/manifest.webmanifest": return self._send(200, raw=J(RT.MANIFEST).encode(), ctype="application/manifest+json")
                if p == "/icon.svg": return self._send(200, raw=RT.ICON_SVG.encode(), ctype="image/svg+xml")
                self.send_response(200); b = RT.sw_js(["/"] + ["/web/" + x for x in web_files()]).encode(); self.send_header("Content-Type", "text/javascript; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
                self.send_header("Service-Worker-Allowed", "/"); self.send_header("Cache-Control", "no-cache"); self.end_headers(); return self.wfile.write(b)
            if p == "/api/v1/stream" and method == "GET": return self._stream()
            ck = client_key(self)
            if p == "/api/v1/public/live" and method == "GET": return self._public_live(ck)
            if p == "/api/v1/public/widget" and method == "GET": return self._public_widget(ck)
            if p == "/api/v1/enroll" and method == "POST":
                wait = app.throttle.blocked("enroll:" + ck)
                if wait: self.send_response(429); self.send_header("Retry-After", str(wait)); self.send_header("Content-Type", "application/json"); b = b'{"error":"trop d essais"}'; self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
                b = self._json(); r = app.store.enroll(b.get("enroll_token", ""), b.get("name", ""), b.get("hw", {}))
                if not r: app.throttle.fail("enroll:" + ck)
                return self._send(200, {"worker_id": r[0], "token": r[1]}) if r else self._send(403, {"error": "jeton d'enrolement invalide, expire ou epuise"})
            role, w = app.role(self.headers)                       # un jeton VALIDE n'est jamais bloque (sinon des echecs d'autrui couperaient admin et workers)
            if role is None:
                wait = app.throttle.blocked("auth:" + ck)
                if wait:
                    self.send_response(429); self.send_header("Retry-After", str(wait)); self.send_header("Content-Type", "application/json"); b = b'{"error":"trop d echecs d authentification : reessayez plus tard"}'; self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
                app.throttle.fail("auth:" + ck); time.sleep(0.3)         # ralentit aussi chaque essai (force brute)
                return self._deny(401, {"error": "non authentifié"})
            m = re.fullmatch(r"/api/v1/artifacts/([0-9a-f]{64})", p)
            if m and method == "PUT":
                if role not in ("worker", "admin"): return self._deny(403, {"error": "interdit"})
                n = int(self.headers.get("Content-Length", 0) or 0)
                code, msg = app.store.put_artifact(m.group(1), self.rfile, n, qs.get("kind", ["file"])[0][:32], qs.get("name", [""])[0][:200],
                                                   w["id"] if w else "admin", qs.get("task", [None])[0], meta={"role": role, **({"device": _dev(qs["device"][0])} if qs.get("device") else {})})
                return self._send(code, {"status": code, "message": msg})
            if m and method == "GET":
                a = app.store.q1("SELECT * FROM artifacts WHERE sha=?", (m.group(1),)); path = app.store.artifact_path(m.group(1))
                if not a or not path.exists(): return self._send(404, {"error": "artefact inconnu"})
                with app.store.tx() as db: db.execute("UPDATE artifacts SET last_access=? WHERE sha=?", (time.time(), a["sha"]))
                return self._file(path)
            m = re.fullmatch(r"/api/v1/versions/([0-9a-f]{7,40})/bundle", p)
            if m and method == "GET":
                v = app.store.q1("SELECT * FROM versions WHERE id=?", (m.group(1),)); path = app.store.dir / "bundles" / f"{m.group(1)}.tar.gz"
                if not v or not path.exists(): return self._send(404, {"error": "bundle inconnu"})
                return self._file(path, "application/gzip")
            if role == "worker": return self._worker(method, p, w)
            if method != "GET" and role != "admin": return self._deny(403, {"error": "lecture seule"})
            return self._admin(method, p, qs, role)
        except (ValueError, KeyError) as e: return self._send(400, {"error": str(e)})
        except Exception as e:
            traceback.print_exc(); return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _stream(self):
        """WebSocket (RFC 6455) : instantanes + deltas. Auth par sous-protocole `bearer.<jeton>` ; origine verifiee (anti CSWSH) ; roles admin/lecture seulement."""
        app = self.app; h = self.headers
        if "websocket" not in h.get("Upgrade", "").lower() or not h.get("Sec-WebSocket-Key"): return self._send(426, {"error": "WebSocket requis"})
        origin = h.get("Origin", "")
        if origin and urlparse(origin).netloc != h.get("Host", ""): return self._deny(403, {"error": "origine refusee"})
        tok = RT.token_from_protocols(RT.client_protocols(h)); role, _ = app.role({"Authorization": "Bearer " + tok}) if tok else (None, None)
        if role is None: return self._deny(401, {"error": "non authentifié"})
        if role not in ("admin", "read"): return self._deny(403, {"error": "interdit"})
        with app.broker.lock:
            if len(app.broker.conns) >= RT.MAX_CONN: return self._send(503, {"error": "trop de connexions temps reel"})
        self.send_response(101, "Switching Protocols"); self.send_header("Upgrade", "websocket"); self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", RT.accept_key(h["Sec-WebSocket-Key"]))
        if RT.PROTO in RT.client_protocols(h): self.send_header("Sec-WebSocket-Protocol", RT.PROTO)
        self.end_headers(); self.wfile.flush(); self.close_connection = True
        sock = self.connection; sock.settimeout(15); reader = RT.SockReader(sock); conn = RT.Conn(sock, reader, role)
        try:
            app.broker.hello(conn); app.broker.add(conn)
            while conn.alive and not app.stop.is_set():
                if not reader.buffered():
                    r, _, _ = select.select([sock], [], [], RT.PING_EVERY)
                    if not r:
                        if time.time() - conn.last_pong > RT.PING_EVERY * 3: break
                        conn.send_frame(9, b""); continue
                op, data = RT.read_frame(reader)
                if op == 8: conn.close(); break
                if op == 9: conn.send_frame(10, data); continue
                if op == 10: conn.last_pong = time.time(); continue
                if op != 1: continue
                try: m = json.loads(data.decode("utf-8"))
                except ValueError: continue
                conn.last_pong = time.time()
                if m.get("op") == "resume": app.broker.hello(conn, int(m.get("after", 0)))
                elif m.get("op") == "refresh": conn.sent = {}; conn.last_status = 0
                elif m.get("op") == "ping": conn.send({"type": "pong", "t": time.time(), "n": m.get("n")})
        except (RT.WSClosed, OSError, ValueError): pass
        finally: conn.alive = False; app.broker.remove(conn)

    def _worker(self, method, p, w):
        app = self.app
        if p == "/api/v1/worker/wait" and method == "POST": return self._wait(w)
        if p == "/api/v1/worker/hello" and method == "POST":
            b = self._json(); INST.seen(app, w["id"], b)
            with app.store.tx() as db:
                if (b.get("agent") or "")[:40] != (w["agent"] or ""):         # nouvel agent : les echecs passes sur cette machine ne disent plus rien
                    app.planner.clear_exclusions(db, w["id"], f"agent {w['agent'] or '?'} -> {(b.get('agent') or '?')[:12]}")
                db.execute("UPDATE workers SET hw=?, agent=?, last_seen=?,idle_reason='' WHERE id=?", (J(b.get("hw", {})), b.get("agent", "")[:40], time.time(), w["id"]))
                if b.get("limits") is not None: db.execute("UPDATE workers SET limits=? WHERE id=?", (J(b["limits"]), w["id"]))
            if b.get("restarted"):
                rescued = [r for r in (b.get("rescued") or [])[:16] if isinstance(r, dict) and app.store.artifact_confirmed(str(r.get("checkpoint_sha", ""))[:64])]
                app.planner.worker_restarted(w["id"], rescued)
            EXT.worker_hello(app, w["id"], b)
            w2 = app.store.q1("SELECT paused, limits FROM workers WHERE id=?", (w["id"],))
            return self._send(200, {"worker_id": w["id"], "paused": bool(w2["paused"]), "limits": L(w2["limits"], {}), "poll_s": 10,
                                    "autostart_want": app.planner.autostart_sync(w["id"], b.get("autostart"))})
        if p == "/api/v1/worker/claim" and method == "POST":
            b = self._json(); want = app.planner.autostart_sync(w["id"], b.get("autostart"))
            if isinstance(b.get("limits"), dict):                      # limites locales modifiees sans redemarrage (ex. `slots`) : appliquees avant l'attribution
                with app.store.tx() as db: db.execute("UPDATE workers SET limits=? WHERE id=?", (J(b["limits"]), w["id"]))
            dup = INST.seen(app, w["id"], b, claim=True)
            if dup: return self._send(200, {"task": None, "reason": dup, "duplicate_session": True})      # deuxieme session vivante de cette identite (STR-121)
            r = app.planner.claim(w["id"], b.get("live"))
            INST.record_claim(app, w["id"], b, r)                          # bail <- agent, session (ou « session inconnue »), PID, installation
            if want: r["autostart_want"] = want
            EXT.worker_response(app, w["id"], r); return self._send(200, r)
        if p == "/api/v1/worker/heartbeat" and method == "POST":
            b = self._json(); want = app.planner.autostart_sync(w["id"], b.get("autostart"))
            if isinstance(b.get("limits"), dict):                      # mode modifie pendant une tache (tableau de bord) : limites a jour sans attendre un claim
                with app.store.tx() as db: db.execute("UPDATE workers SET limits=? WHERE id=?", (J(b["limits"]), w["id"]))
            INST.seen(app, w["id"], b)
            GPH.ingest_body(app, w["id"], b)                           # agent >= 3.4 : parties terminees (compte cumulatif par bail, jamais d'issue)
            r = app.planner.heartbeat(w["id"], b)
            if want: r["autostart_want"] = want
            EXT.worker_response(app, w["id"], r); return self._send(200, r)
        if p == "/api/v1/worker/complete" and method == "POST":
            b = self._json(); GPH.ingest_body(app, w["id"], b); r = app.planner.complete(w["id"], b); self._post_complete(b)
            if r.get("accepted") and not r.get("idempotent_replay"): EXT.on_complete(app, b.get("task_id"), b)     # un resultat tardif REJETE ne declenche rien (audit)
            if r.get("accepted") and not r.get("idempotent_replay"):
                GPH.legacy_complete(app, w["id"], b)                       # agent ancien : parties d'une eval comptees a la fin
                INST.record_result(app, w["id"], b)                        # resultat <- agent, session, PID, installation, calcul (device, dtype)
            return self._send(200, r)
        r = EXT.worker_dispatch(app, method, p, self._json() if method == "POST" else {}, w["id"])      # routes d'extension ouvertes aux workers (ex. resultat de diagnostic)
        if r is not None: return self._send(r[0], r[1])
        return self._send(404, {"error": "introuvable"})

    def _public_live(self, ck):
        """GET /api/v1/public/live : debit de parties public, SANS jeton. 404 sans OFSI_PUBLIC_LIVE=1 ; cache 10 s ; 429 au-dela des limites (IP, global).
        Liste blanche stricte verifiee avant envoi (ext_gph.whitelist_violations)."""
        app = self.app; pl = app.public_live
        if not pl.enabled(): return self._send(404, {"error": "introuvable"})
        if not pl.allow(ck):
            self.send_response(429); b = b'{"error":"trop de requetes"}'; self.send_header("Retry-After", "60"); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        body = pl.body(app)
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=10"); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers(); self.wfile.write(body)

    def _public_widget(self, ck):
        """GET /api/v1/public/widget : etat vivant pour le widget (format de widget/status.json), SANS jeton, lecture seule. 404 sans OFSI_PUBLIC_WIDGET=1 ou OFSI_PUBLIC_LIVE=1 ; cache 10 s ;
        429 au-dela des limites ; liste blanche de nombres verifiee avant envoi (ext_telemetry.widget_violations) + detecteur d'issues de partie."""
        app = self.app; pw = app.public_widget
        if not pw.enabled(): return self._send(404, {"error": "introuvable"})
        if not pw.allow(ck):
            self.send_response(429); b = b'{"error":"trop de requetes"}'; self.send_header("Retry-After", "60"); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        body = pw.body(app)
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=10, stale-while-revalidate=20"); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers(); self.wfile.write(body)

    def _wait(self, w):
        """Long-polling du canal de controle (doorbell.py). Rend la main des qu'un ordre concerne ce PC (au plus `timeout` <= 25 s).
        Porte directement la commande de console / l'activation (ext_rcmd.wait_payload, meme verrou et meme marquage « sent » que le heartbeat :
        jamais livree deux fois) ; `wake: true` = faire un heartbeat/claim tout de suite pour le reste."""
        app = self.app; b = self._json(); wid = w["id"]
        if not DB.enabled(): return self._send(404, {"error": "canal instantané désactivé (OFSI_INSTANT_CONTROL=0)"})
        try: to = max(1.0, min(DB.WAIT_S, float(b.get("timeout") or DB.WAIT_S)))
        except (TypeError, ValueError): to = DB.WAIT_S
        from . import ext_rcmd
        r = {"wait_s": DB.WAIT_S}; ext_rcmd.wait_payload(app, wid, r)
        if "remote_cmd" in r or "rcmd_enable" in r:
            r.update(wake=True, gen=app.bell.mark(wid)); return self._send(200, r)
        if not b.get("since"): return self._send(200, {**r, "gen": app.bell.mark(wid), "wake": False})     # poignee de main : marque courante, sans attendre
        st, gen = app.bell.wait(wid, b.get("since"), to, app.stop)
        if st == "busy": return self._send(503, {"error": "trop de PC en attente sur le canal instantané : heartbeat seul", "retry_s": 60})
        r["gen"] = gen; r["wake"] = st == "wake"
        if st == "superseded": r["superseded"] = True
        if st == "wake": ext_rcmd.wait_payload(app, wid, r)
        try: return self._send(200, r)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):           # PC parti (arret, proxy qui coupe) pendant l'attente : rien a journaliser
            self.close_connection = True                                       # une commande deja marquee « sent » est renvoyee par le heartbeat apres 60 s

    def _ring_targets(self, p, b):
        ids = [x for x in p.split("/") if x]
        if isinstance(b, dict):
            for k in ("worker", "worker_id", "workers", "machine"):
                v = b.get(k); ids += v if isinstance(v, list) else [v]
        self.app.bell.ring_known([x for x in ids if isinstance(x, str)][:64])

    def _post_complete(self, b):
        """Selftest d'une version canari : succes -> version approuvee (deploiement progressif) ; echec definitif -> revoquee (rollback automatique)."""
        app = self.app; t = app.store.q1("SELECT id,kind,status,resolved,result,error_class FROM tasks WHERE id=?", (b.get("task_id"),))
        if not t or t["kind"] != "selftest": return
        vid = L(t["resolved"], {}).get("version")
        if t["id"] != f"selftest_{vid}": return          # SEUL l'auto-test canari de CETTE version decide (pas « Verifier le moteur d'un PC », ni une campagne)
        v = app.store.q1("SELECT status, notes FROM versions WHERE id=?", (vid,))
        if not v or v["status"] != "canary": return
        res = L(t["result"], {}) or {}
        with app.store.tx() as db:
            if t["status"] == "succeeded" and res.get("ok") and "auto_approve" in (v["notes"] or ""):
                db.execute("UPDATE versions SET status='approved' WHERE id=?", (vid,)); app.store.event(db, "version_approved", "success", version=vid, by="selftest canari")
            elif t["status"] == "failed" and (t["error_class"] or "") in ("oom", "gpu", "disk", "network", "env", "timeout"):
                # probleme de LA machine (reseau, disque, runtime...) : il ne dit rien du code ; la version reste en canari, le proprietaire est alerte
                app.store.event(db, "version_selftest_inconclusive", "warning", version=vid, attention=True, error_class=t["error_class"],
                                why="auto-test en échec pour une raison propre à la machine : version laissée en canari (ni approuvée ni révoquée)")
            elif t["status"] == "failed" or (t["status"] == "succeeded" and not res.get("ok")):
                db.execute("UPDATE versions SET status='revoked' WHERE id=?", (vid,))
                app.store.event(db, "version_revoked", "error", version=vid, attention=True, by="selftest canari en échec", detail=res)

    def _admin(self, method, p, qs, role="admin"):
        app = self.app; s = app.store
        if p == "/api/v1/extensions" and method == "GET": return self._send(200, {"pages": EXT.pages()})
        if p.startswith("/api/v1/x/"):                              # routes des extensions (ext_*.py)
            b = self._json() if method == "POST" else {}
            r = EXT.dispatch(app, method, p, qs, b, role)
            if r is not None:
                if method == "POST" and r[0] < 400: self._ring_targets(p, b)       # console, performances, installation, diagnostic... : le PC vise est prevenu tout de suite
                return self._send(r[0], r[1])
        if method == "GET":
            if p == "/api/v1/console":
                checkpoints = s.q("SELECT sha,name,task_id FROM artifacts WHERE kind='checkpoint' ORDER BY created DESC LIMIT 50")
                models = s.q("""SELECT id,name,status FROM tasks WHERE kind='ppo_train' AND
                                (status NOT IN ('succeeded','failed','cancelled') OR (status='succeeded' AND checkpoint_sha<>''))
                                ORDER BY updated DESC LIMIT 60""")
                experiments = s.q("SELECT id,title,status FROM experiments ORDER BY created DESC LIMIT 100")
                return self._send(200, {"write": role == "admin", "presets": PRESETS, "requirements": REQUIREMENTS,
                                        "signing_pubkey": app.pubkey or "", "releases_url": os.environ.get("OFSI_RELEASES_URL", ""), "public_url": os.environ.get("OFSI_PUBLIC_URL", ""),
                                        "checkpoints": checkpoints, "models": models, "experiments": experiments})
            m = re.fullmatch(r"/api/v1/tasks/([\w.-]+)/placement", p)
            if m:
                return self._send(200, app.planner.placement_options(m.group(1), retry=qs.get("retry") == ["1"], copy=qs.get("copy") == ["1"]))
            if p == "/api/v1/status": return self._send(200, app.status())
            if p == "/api/v1/x/sessions": return self._send(200, INST.list_sessions(app, qs))
            if p == "/api/v1/pilot": return self._send(200, pilot.snapshot(app))
            if p == "/api/v1/incidents": return self._send(200, pilot.incident_list(s, int(qs.get("limit", ["50"])[0])))
            if p == "/api/v1/private-store":
                if not app.private: return self._send(200, {"configured": False, "note": "stockage privé non configuré (OFSI_PRIVATE_BACKEND) : les artefacts restent sur le VPS uniquement", "retention": s.retention_report()})
                return self._send(200, {"configured": True, **app.private.quota_state(int(qs.get("planned", ["0"])[0])),
                                        "refs": {r["state"]: r["n"] for r in s.q("SELECT state, COUNT(*) n FROM private_refs GROUP BY state")},
                                        "uploads": app.private.upload_status(), "retention": s.retention_report()})
            if p == "/api/v1/workers": return self._send(200, app.status()["workers"])
            if p == "/api/v1/tasks": return self._send(200, app.tasks(qs))
            m = re.fullmatch(r"/api/v1/tasks/([\w.-]+)/metrics", p)
            if m:
                rows = s.q("SELECT row FROM metrics WHERE task_id=? ORDER BY id DESC LIMIT ?", (m.group(1), int(qs.get("n", ["400"])[0])))
                return self._send(200, [L(r["row"]) for r in reversed(rows)])
            m = re.fullmatch(r"/api/v1/tasks/([\w.-]+)", p)
            if m:
                t = app.tasks({"id": [m.group(1)], "limit": ["1"]})
                return self._send(200, {**t[0], "events": app.events({"task": [m.group(1)], "limit": ["300"], "latest": ["1"]})}) if t else self._send(404, {"error": "inconnue"})
            if p == "/api/v1/events": return self._send(200, app.events(qs))
            if p == "/api/v1/logs": return self._send(200, RT.query_logs(s, qs))
            if p == "/api/v1/logs/export":
                body = RT.export_jsonl(s, qs).encode(); self.send_response(200); self.send_header("Content-Type", "application/x-ndjson; charset=utf-8"); self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Disposition", 'attachment; filename="ofsi-journal-expurge.jsonl"'); self.send_header("Cache-Control", "no-store"); self.end_headers(); return self.wfile.write(body)
            if p == "/api/v1/alerts": return self._send(200, RT.alerts(app))
            if p == "/api/v1/diagnostics": return self._send(200, RT.diagnostics(app, app.broker))
            if p == "/api/v1/experiments": return self._send(200, app.status()["experiments"])
            if p == "/api/v1/versions":
                rows = s.q("SELECT * FROM versions ORDER BY created DESC")
                for r in rows: r["manifest"] = L(r["manifest"]); r["equiv"] = L(r["equiv"])
                return self._send(200, rows)
            if p == "/api/v1/artifacts": return self._send(200, s.q("SELECT sha,size,kind,name,created,worker,task_id,pinned FROM artifacts ORDER BY created DESC LIMIT 500"))
            if p == "/api/v1/enroll-tokens": return self._send(200, s.enroll_tokens(with_secret=(role == "admin")))
            if p == "/api/v1/champions":
                rows = s.q("SELECT id,t,sha,experiment,compare_key,why,evidence FROM champions ORDER BY id DESC")
                for r in rows: r["evidence"] = L(r["evidence"])
                return self._send(200, rows)
            m = re.fullmatch(r"/api/v1/promotion-check/([\w.-]+)/([\w.:-]+)", p)
            if m:
                from .promotion import evaluate_promotion
                ok, d = evaluate_promotion(app, m.group(1), m.group(2), float(qs.get("alpha", ["0.05"])[0])); return self._send(200, {"eligible": ok, **d})
            if p == "/api/v1/publish": return self._send(200, s.q("SELECT id,path,status,commit_sha,error,created FROM publish ORDER BY id DESC LIMIT 200"))
            m = re.fullmatch(r"/api/v1/aggregate/([\w.-]+)", p)
            if m: return self._send(200, app.aggregate(m.group(1)))
            return self._send(404, {"error": "introuvable"})
        b = self._json() if method == "POST" else {}
        if method == "POST" and p in ("/api/v1/console/preview", "/api/v1/console/tasks"):
            spec = task_from_form(b, s)
            if p.endswith("/preview"):
                task = spec["tasks"][0]
                return self._send(200, {**app.planner.placement_options(draft=task),
                                        "task": {k: task[k] for k in ("params", "env", "req", "unit", "est_cost")}})
            return self._send(201, app.planner.submit(spec, check_placement=True))
        m = re.fullmatch(r"/api/v1/tasks/([\w.-]+)/copy", p)
        if m and method == "POST":
            return self._send(201, app.planner.copy_task(m.group(1), b.get("placement")))
        if p == "/api/v1/experiments" and method == "POST": return self._send(200, app.planner.submit(b))
        m = re.fullmatch(r"/api/v1/tasks/([\w.-]+)/control", p)
        if m: app.planner.control_task(m.group(1), b["action"], b.get("value"), b.get("why", "")); return self._send(200, {"ok": True})
        m = re.fullmatch(r"/api/v1/experiments/([\w.-]+)/control", p)
        if m:
            eid, act = m.group(1), b["action"]
            with s.tx() as db:
                if act in ("pause", "resume"): db.execute("UPDATE experiments SET status=? WHERE id=?", ("paused" if act == "pause" else "active", eid))
                elif act == "priority": db.execute("UPDATE experiments SET priority=? WHERE id=?", (float(b["value"]), eid))
                elif act == "cancel":
                    for t in db.execute("SELECT id FROM tasks WHERE experiment_id=?", (eid,)).fetchall(): app.planner._cancel(db, t["id"], b.get("why", "expérience annulée"))
                    db.execute("UPDATE experiments SET status='cancelled' WHERE id=?", (eid,))
                else: raise ValueError("action inconnue")
                s.event(db, "experiment_control", experiment=eid, action=act, value=b.get("value"), why=b.get("why", ""))
            return self._send(200, {"ok": True})
        m = re.fullmatch(r"/api/v1/workers/([\w.-]+)/control", p)
        if m:
            wid, act = m.group(1), b["action"]
            with s.tx() as db:
                if act == "pause": db.execute("UPDATE workers SET paused=1 WHERE id=?", (wid,))
                elif act == "resume":
                    db.execute("UPDATE workers SET paused=0,command=CASE WHEN command IN ('stop','restart') THEN '' ELSE command END WHERE id=?", (wid,))
                elif act == "revoke": db.execute("UPDATE workers SET revoked=1, online=0 WHERE id=?", (wid,))
                elif act == "allow": db.execute("UPDATE workers SET revoked=0 WHERE id=?", (wid,))          # reautorisation : le worker reprend tout seul
                elif act == "limits": db.execute("UPDATE workers SET limits=? WHERE id=?", (J(b["value"]), wid))
                elif act == "canary": db.execute("UPDATE workers SET canary=? WHERE id=?", (1 if b.get("value", True) else 0, wid))
                elif act == "rename":                                  # nom affiche seulement (l'identifiant et le jeton ne changent pas)
                    name = re.sub(r"[\x00-\x1f<>]", "", str(b.get("value") or "")).strip()[:60]
                    if not name: raise ValueError("nom vide")
                    db.execute("UPDATE workers SET name=? WHERE id=?", (name, wid))
                elif act in ("stop", "update", "restart"): db.execute("UPDATE workers SET command=? WHERE id=?", (act, wid))
                elif act in ("autostart_on", "autostart_off"):     # etat voulu, durable : applique par le worker des qu'il est joignable, puis rapporte
                    db.execute("UPDATE workers SET autostart_want=? WHERE id=?", ("on" if act == "autostart_on" else "off", wid))
                elif act == "autostart_cancel": db.execute("UPDATE workers SET autostart_want='' WHERE id=?", (wid,))
                else: raise ValueError("action inconnue")
                s.event(db, "worker_control", worker=wid, action=act, value=b.get("value"))
            if act == "revoke": app.planner.worker_restarted(wid)
            app.bell.ring_known([wid])                                 # limites, demarrage auto... : appliques au prochain heartbeat, provoque tout de suite
            return self._send(200, {"ok": True})
        if p == "/api/v1/enroll-tokens" and method == "POST":
            return self._send(200, {"enroll_token": s.create_enroll(b.get("label", ""), float(b.get("ttl_h", 0)), int(b.get("uses", 0)), bool(b.get("canary")))})
        m = re.fullmatch(r"/api/v1/enroll-tokens/([0-9a-f]{12})/control", p)
        if m:
            for wid in s.enroll_control(m.group(1), b["action"], bool(b.get("machines"))): app.planner.worker_restarted(wid)
            return self._send(200, {"ok": True})
        if p == "/api/v1/versions" and method == "POST":
            man = b["manifest"]
            if app.pubkey and not B.verify_manifest(man, app.pubkey): return self._send(400, {"error": "signature du manifeste invalide"})
            if not re.fullmatch(r"[0-9a-f]{7,40}", man.get("version", "")): raise ValueError("identifiant de version invalide")
            created = s.add_version(man, status="pending"); return self._send(200, {"created": created, "upload": f"/api/v1/versions/{man['version']}/bundle"})
        m = re.fullmatch(r"/api/v1/versions/([0-9a-f]{7,40})/bundle", p)
        if m and method == "PUT":
            v = s.q1("SELECT * FROM versions WHERE id=?", (m.group(1),))
            if not v: return self._send(404, {"error": "enregistrer le manifeste d'abord"})
            n = int(self.headers.get("Content-Length", 0)); data = self.rfile.read(n); import hashlib
            if hashlib.sha256(data).hexdigest() != v["bundle_sha"]: return self._send(400, {"error": "SHA-256 du bundle différent du manifeste"})
            path = s.dir / "bundles" / f"{m.group(1)}.tar.gz"; tmp = path.with_suffix(".part"); tmp.write_bytes(data); os.replace(tmp, path)
            auto = qs.get("auto_approve", ["1"])[0] == "1"; direct = qs.get("status", [""])[0]
            with s.tx() as db:
                st = direct if direct in ("approved", "canary") else "canary"
                db.execute("UPDATE versions SET status=?, notes=? WHERE id=?", (st, (v["notes"] or "") + (" auto_approve" if auto else ""), m.group(1)))
                s.event(db, "version_uploaded", version=m.group(1), status=st, size=n)
            if st == "canary":   # deploiement progressif : un auto-test sur une machine avant toute generalisation
                app.planner.submit({"experiment": {"id": "versions", "title": "Validation des versions (canari)", "priority": 50},
                                    "tasks": [{"id": f"selftest_{m.group(1)}", "name": f"auto-test {m.group(1)}", "kind": "selftest", "version": m.group(1), "est_cost": 120, "max_attempts": 2,
                                               "req": {"cores": 1, "ram_gb": 1, "min_agent": CANARY_MIN_AGENT}}]})
            return self._send(200, {"ok": True, "status": st})
        m = re.fullmatch(r"/api/v1/versions/([0-9a-f]{7,40})/control", p)
        if m:
            vid, act = m.group(1), b["action"]
            with s.tx() as db:
                if act in ("approve", "revoke", "canary"): db.execute("UPDATE versions SET status=? WHERE id=?", ({"approve": "approved", "revoke": "revoked", "canary": "canary"}[act], vid))
                elif act == "equiv":   # migration VALIDEE : {"model": ["<ancienne empreinte>"]} -> ces anciennes empreintes sont declarees compatibles
                    v = db.execute("SELECT equiv FROM versions WHERE id=?", (vid,)).fetchone(); eq = L(v["equiv"], {})
                    for k, vals in b["value"].items(): eq[k] = sorted(set(eq.get(k, [])) | set(vals))
                    db.execute("UPDATE versions SET equiv=? WHERE id=?", (J(eq), vid))
                else: raise ValueError("action inconnue")
                s.event(db, "version_control", "warning" if act == "revoke" else "info", version=vid, action=act, value=b.get("value"), why=b.get("why", ""))
                if act == "revoke":        # l'auto-test canari d'une version revoquee ne pourra jamais s'executer : annule
                    app.planner._cancel(db, f"selftest_{vid}", "version révoquée")
            app.planner.refresh(); return self._send(200, {"ok": True})
        if p == "/api/v1/events/ack" and method == "POST":
            with s.tx() as db:
                if b.get("all"): db.execute("UPDATE events SET acked=1 WHERE attention=1")
                else: db.executemany("UPDATE events SET acked=1 WHERE seq=?", [(int(x),) for x in b.get("seqs", [])])
            return self._send(200, {"ok": True})
        m = re.fullmatch(r"/api/v1/artifacts/([0-9a-f]{64})/pin", p)
        if m:
            with s.tx() as db: db.execute("UPDATE artifacts SET pinned=? WHERE sha=?", (1 if b.get("pinned", True) else 0, m.group(1)))
            return self._send(200, {"ok": True})
        if p == "/api/v1/promote" and method == "POST":
            from .promotion import promote
            return self._send(200, promote(app, b["experiment"], b["compare_key"], float(b.get("alpha", 0.05)), b.get("why", "")))
        if p == "/api/v1/pilot/control" and method == "POST":
            return self._send(200, pilot.set_config(s, b.get("mode"), b.get("paused"), b.get("budget_per_h"), pin_timeout_s=b.get("pin_timeout_s")))
        if p == "/api/v1/pilot/tick" and method == "POST": return self._send(200, pilot.tick(app))
        m = re.fullmatch(r"/api/v1/pilot/decisions/(\d+)/undo", p)
        if m and method == "POST": return self._send(200, pilot.undo(app, int(m.group(1))))
        if p == "/api/v1/private-store/sync" and method == "POST":
            return self._send(200, app.private.sync() if app.private else {"error": "stockage privé non configuré"})
        if p == "/api/v1/gc" and method == "POST": return self._send(200, {"freed": s.gc()})
        if p == "/api/v1/publish/audit" and method == "POST":
            return self._send(200, app.publisher.audit_published() if app.publisher else {"error": "publication GitHub non configurée"})
        if p == "/api/v1/publish/flush" and method == "POST":
            return self._send(200, app.publisher.flush() if app.publisher else {"error": "publication GitHub non configurée"})
        return self._send(404, {"error": "introuvable"})


def make_server(app, host, port, cert=None, key=None):
    H = type("H", (Handler,), {"app": app})
    # Sous Windows, SO_REUSEADDR autorise DEUX serveurs sur le meme port (requetes reparties au hasard) : interdit.
    Srv = type("Srv", (ThreadingHTTPServer,), {"allow_reuse_address": os.name != "nt"}); srv = Srv((host, port), H); srv.daemon_threads = True
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version = ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(cert, key)
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    return srv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.environ.get("OFSI_COORD_DATA", "./coord-data")); ap.add_argument("--host", default=os.environ.get("OFSI_COORD_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("OFSI_COORD_PORT", "8787"))); ap.add_argument("--tls-cert"); ap.add_argument("--tls-key")
    ap.add_argument("--quota-gb", type=float, default=float(os.environ.get("OFSI_ARTIFACT_QUOTA_GB", "5"))); ap.add_argument("--max-artifact-mb", type=float, default=float(os.environ.get("OFSI_MAX_ARTIFACT_MB", "512")))
    a = ap.parse_args()
    admin = os.environ.get("OFSI_ADMIN_TOKEN", "")
    if len(admin) < 24: sys.exit("OFSI_ADMIN_TOKEN absent ou trop court (>= 24 caracteres) : voir distributed/README.md")
    pub = None
    app = App(a.data, admin, os.environ.get("OFSI_READ_TOKEN", ""), os.environ.get("OFSI_SIGNING_PUBKEY", ""), a.quota_gb, a.max_artifact_mb)
    if os.environ.get("OFSI_GITHUB_REMOTE"):
        from .publisher import Publisher
        pub = Publisher(app.store, os.environ["OFSI_GITHUB_REMOTE"], os.environ.get("OFSI_GITHUB_BRANCH", "ofsi-distributed-results"), os.environ.get("OFSI_GITHUB_TOKEN", ""),
                        pathlib.Path(a.data) / "publish-repo", interval=float(os.environ.get("OFSI_PUBLISH_INTERVAL_S", "300")))
        from . import privacy
        pub.gate = privacy.Gate(released=lambda e: TEL.is_released(app.store, e))        # aveugle par defaut : issues de parties jamais publiees tant que l'administrateur n'a pas libere l'experience
        app.publisher = pub; threading.Thread(target=pub.loop, args=(app.stop,), daemon=True).start()
    spec = os.environ.get("OFSI_PRIVATE_BACKEND", "")          # « hf:<owner>/<depot-prive> » ou « dir:<dossier-prive> » ; jeton HF : OFSI_HF_TOKEN (cote serveur uniquement)
    if spec:
        from .privstore import PrivateStore, HFBackend, LocalDirBackend
        quota = float(os.environ.get("OFSI_PRIVATE_QUOTA_GB", "100")) * 2**30
        backend = HFBackend(spec[3:], quota_bytes=quota) if spec.startswith("hf:") else LocalDirBackend(spec[4:], quota_bytes=quota)
        app.private = PrivateStore(app.store, backend)
    threading.Thread(target=app.sweeper, daemon=True).start()
    srv = make_server(app, a.host, a.port, a.tls_cert, a.tls_key)
    print(f"coordinateur OpenFront SI sur {'https' if a.tls_cert else 'http'}://{a.host}:{a.port} (donnees : {a.data})", flush=True)
    try: srv.serve_forever()
    finally: app.stop.set()


if __name__ == "__main__":
    main()
