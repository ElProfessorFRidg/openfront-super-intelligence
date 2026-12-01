"""Banc de charge du coordinateur (mesures REELLES sur la machine qui l'execute, pas des estimations) :
un vrai processus coordinateur est lance, puis sollicite par N workers simules (enrolement, hello, battements de coeur avec mesures), M navigateurs WebSocket (livraison des evenements,
verification qu'AUCUN evenement n'est perdu ni duplique), K lecteurs HTTP (latences de /status et /tasks), un generateur de taches/evenements. Echantillonne la memoire (RSS) et le CPU du coordinateur.
Usage : python -m distributed.tests.loadtest --workers 40 --ws 25 --pollers 10 --duration 45 --event-rate 8 [--json out.json]
Ce n'est PAS un test sur un VPS : le resultat vaut pour la machine de test (cf. champ `environment`) ; refaire la mesure sur le VPS cible avant d'en tirer des seuils."""
import argparse, base64, json, os, platform, random, secrets, socket, struct, subprocess, sys, tempfile, threading, time, urllib.request
from distributed.common.protocol import Client, HTTPError

ADMIN = secrets.token_urlsafe(24)


def pct(v, p): return None if not v else sorted(v)[min(len(v) - 1, int(len(v) * p))]


class WS:
    def __init__(self, port, token):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=15); key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /api/v1/stream HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: ofsi.v1, bearer.{token}\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head: head += self.s.recv(1)
        self.status = int(head.split()[1]); self.buf = b""; self.s.settimeout(2)
    def _rd(self, n):
        while len(self.buf) < n:
            c = self.s.recv(65536)
            if not c: raise EOFError
            self.buf += c
        o, self.buf = self.buf[:n], self.buf[n:]; return o
    def frame(self):
        b0, b1 = self._rd(2); n = b1 & 0x7F
        if n == 126: n = struct.unpack(">H", self._rd(2))[0]
        elif n == 127: n = struct.unpack(">Q", self._rd(8))[0]
        return b0 & 15, self._rd(n)
    def send(self, op, payload=b""):
        mk = os.urandom(4); n = len(payload); h = bytes([0x80 | op, 0x80 | n]) if n < 126 else bytes([0x80 | op, 0x80 | 126]) + struct.pack(">H", n)
        self.s.sendall(h + mk + bytes(b ^ mk[i & 3] for i, b in enumerate(payload)))


def rss_cpu(pid):
    try:
        rss = int(open(f"/proc/{pid}/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
        f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split(); cpu = (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
        return rss, cpu
    except (OSError, AttributeError, ValueError, IndexError): return None, None            # /proc absent (Windows) : memoire/CPU non mesurees (indisponible)


def run(workers=40, nws=25, pollers=10, duration=45, event_rate=8.0, hb=5.0, log=print):
    tmp = tempfile.mkdtemp(prefix="ofsi_load_"); s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    env = {**os.environ, "OFSI_ADMIN_TOKEN": ADMIN, "PYTHONPATH": os.getcwd()}
    proc = subprocess.Popen([sys.executable, "-m", "distributed.coordinator.server", "--data", tmp, "--port", str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"; adm = Client(url, ADMIN)
    for _ in range(100):
        try: urllib.request.urlopen(url + "/healthz", timeout=1); break
        except Exception: time.sleep(0.1)
    stop = threading.Event(); wstop = threading.Event(); lock = threading.Lock(); M = {"hb_lat": [], "status_lat": [], "tasks_lat": [], "errors": 0, "hb": 0, "ws_lat": [], "ws_events": 0, "ws_dups": 0, "ws_status": 0, "ws_bytes": 0, "ws_closed": 0, "created": 0}
    enroll = adm.post("/api/v1/enroll-tokens", {"label": "charge"})["enroll_token"]; wtoks = []
    for i in range(workers):
        r = Client(url).post("/api/v1/enroll", {"enroll_token": enroll, "name": f"charge-{i}", "hw": {"cores": 8, "ram_gb": 16, "engine": True}}); wtoks.append(r["token"])
    def worker(tok, i):
        c = Client(url, tok); c.post("/api/v1/worker/hello", {"hw": {"cores": 8, "ram_gb": 16, "engine": True}, "agent": "load", "limits": {}}); time.sleep(random.random() * hb)
        while not stop.is_set():
            t0 = time.time()
            try: c.post("/api/v1/worker/heartbeat", {"live": {"load1": random.random() * 8, "ram_avail_gb": 8 + random.random(), "disk_free_gb": 100, "gpu_util": [random.randint(0, 100)], "vram_free_gb": [6]}}); d = time.time() - t0
            except Exception: d = None
            with lock:
                if d is None: M["errors"] += 1
                else: M["hb_lat"].append(d); M["hb"] += 1
            stop.wait(hb)
    def poller():
        c = Client(url, ADMIN)
        while not stop.is_set():
            for path, key in (("/api/v1/status", "status_lat"), ("/api/v1/tasks?limit=100", "tasks_lat")):
                t0 = time.time()
                try: c.get(path); d = time.time() - t0
                except Exception: d = None
                with lock:
                    if d is None: M["errors"] += 1
                    else: M[key].append(d)
            stop.wait(1.0)
    seen = []
    def wsclient():
        seqs = set()
        try: w = WS(port, ADMIN)
        except Exception: 
            with lock: M["errors"] += 1
            return
        if w.status != 101:
            with lock: M["errors"] += 1
            return
        base = 0
        while not wstop.is_set():
            try: op, data = w.frame()
            except socket.timeout: continue
            except Exception:
                with lock: M["ws_closed"] += 1
                break
            now = time.time()
            if op == 9: w.send(10, data); continue
            if op != 1: continue
            m = json.loads(data)
            with lock: M["ws_bytes"] += len(data)
            if m["type"] == "hello": base = m["cursor"]
            elif m["type"] == "events":
                with lock:
                    for e in m["events"]:
                        if e["seq"] in seqs: M["ws_dups"] += 1
                        else: seqs.add(e["seq"]); M["ws_events"] += 1; M["ws_lat"].append(now - e["t"])
            elif m["type"] == "status":
                with lock: M["ws_status"] += 1
        seen.append((seqs, base))
    def generator():
        i = 0; interval = 1.0 / event_rate
        while not stop.is_set():
            try: adm.post("/api/v1/console/tasks", {"preset": "synthetic", "name": f"charge {i}", "params": {"steps": 5}, "held": True}); 
            except Exception:
                with lock: M["errors"] += 1
            else:
                with lock: M["created"] += 1
            i += 1; stop.wait(interval * (0.5 + random.random()))        # gigue : un rythme fixe se synchroniserait avec le tick du courtier et fausserait la latence
    samples = []
    def sampler():
        while not stop.is_set():
            r, c = rss_cpu(proc.pid); samples.append((time.time(), r, c)); stop.wait(2.0)
    ths = [threading.Thread(target=worker, args=(t, i), daemon=True) for i, t in enumerate(wtoks)] + [threading.Thread(target=poller, daemon=True) for _ in range(pollers)]
    wss = [threading.Thread(target=wsclient, daemon=True) for _ in range(nws)]
    for t in ths + wss: t.start()
    time.sleep(1.5); gen = threading.Thread(target=generator, daemon=True); sm = threading.Thread(target=sampler, daemon=True); gen.start(); sm.start()
    t0 = time.time(); r0, c0 = rss_cpu(proc.pid); log(f"charge : {workers} workers, {nws} navigateurs WS, {pollers} lecteurs HTTP, {event_rate} taches/s pendant {duration} s")
    time.sleep(duration); stop.set(); gen.join(5); time.sleep(3.0)                 # les navigateurs restent connectes : on laisse le courtier finir de livrer
    r1, c1 = rss_cpu(proc.pid); last = adm.get("/api/v1/events?limit=1&latest=1"); total = last[0]["seq"] if last else 0
    time.sleep(1.5); wstop.set()
    for t in wss: t.join(6)
    proc.terminate(); proc.wait(15)
    per = [len(x[0]) for x in seen]; lat = lambda v, p: None if not v else round(pct(v, p) * 1000, 1)
    missing = [(total - b) - len([q for q in x if b < q <= total]) for x, b in seen]       # evenements APRES la connexion du client
    rep = {"environment": {"cpu_count": os.cpu_count(), "python": platform.python_version(), "os": platform.platform(), "note": "mesure locale (coordinateur + clients sur la meme machine) : ne remplace pas une mesure sur le VPS cible"},
           "scenario": {"workers": workers, "ws_clients": nws, "http_pollers": pollers, "duration_s": duration, "event_rate_per_s": event_rate, "heartbeat_s": hb},
           "coordinator": {"rss_mb_start": round(r0, 1) if r0 else None, "rss_mb_end": round(r1, 1) if r1 else None, "rss_mb_max": round(max((x[1] for x in samples if x[1]), default=0), 1), "cpu_seconds": round((c1 - c0), 1) if c0 is not None and c1 is not None else None,
                          "cpu_percent_of_one_core": round(100 * (c1 - c0) / (time.time() - t0), 1) if c0 is not None and c1 is not None else None},
           "http_ms": {"heartbeat": {"n": len(M["hb_lat"]), "p50": lat(M["hb_lat"], .5), "p95": lat(M["hb_lat"], .95), "p99": lat(M["hb_lat"], .99)}, "status": {"n": len(M["status_lat"]), "p50": lat(M["status_lat"], .5), "p95": lat(M["status_lat"], .95), "p99": lat(M["status_lat"], .99)},
                       "tasks": {"n": len(M["tasks_lat"]), "p50": lat(M["tasks_lat"], .5), "p95": lat(M["tasks_lat"], .95), "p99": lat(M["tasks_lat"], .99)}},
           "websocket": {"events_total_in_db": total, "events_received_per_client_min": min(per) if per else 0, "events_received_per_client_max": max(per) if per else 0, "duplicates": M["ws_dups"], "clients_dropped": M["ws_closed"],
                         "delivery_ms": {"n": len(M["ws_lat"]), "p50": lat(M["ws_lat"], .5), "p95": lat(M["ws_lat"], .95), "p99": lat(M["ws_lat"], .99)}, "status_messages": M["ws_status"], "kib_per_client_per_s": round(M["ws_bytes"] / 1024 / max(1, nws) / duration, 1)},
           "errors": M["errors"], "tasks_created": M["created"]}
    rep["integrity"] = {"all_clients_received_every_event": bool(seen) and all(m <= 0 for m in missing), "missing_max": max(missing, default=None)}
    return rep


def markdown(r):
    s, c, h, w = r["scenario"], r["coordinator"], r["http_ms"], r["websocket"]
    return f"""# Charge réelle du coordinateur — mesure locale

> Mesure **locale** (coordinateur et clients sur la même machine : {r['environment']['cpu_count']} cœurs, Python {r['environment']['python']}, {r['environment']['os']}). Elle montre la tenue du code, **pas** la capacité d'un VPS : refaire la mesure sur la machine cible avant d'en tirer des seuils.

**Scénario** : {s['workers']} workers (battement toutes les {s['heartbeat_s']} s), {s['ws_clients']} navigateurs WebSocket, {s['http_pollers']} lecteurs HTTP (status + tâches chaque seconde), {s['event_rate_per_s']} créations de tâches par seconde, pendant {s['duration_s']} s.

| Mesure | Résultat |
|---|---|
| Mémoire du coordinateur (début → fin, max) | {c['rss_mb_start']} → {c['rss_mb_end']} Mo, max {c['rss_mb_max']} Mo |
| CPU du coordinateur | {c['cpu_seconds']} s, soit {c['cpu_percent_of_one_core']} % d'un cœur |
| Battement de cœur worker (ms) p50 / p95 / p99 | {h['heartbeat']['p50']} / {h['heartbeat']['p95']} / {h['heartbeat']['p99']} (n={h['heartbeat']['n']}) |
| `GET /status` (ms) p50 / p95 / p99 | {h['status']['p50']} / {h['status']['p95']} / {h['status']['p99']} (n={h['status']['n']}) |
| `GET /tasks` (ms) p50 / p95 / p99 | {h['tasks']['p50']} / {h['tasks']['p95']} / {h['tasks']['p99']} (n={h['tasks']['n']}) |
| Livraison d'un événement par WebSocket (ms) p50 / p95 / p99 | {w['delivery_ms']['p50']} / {w['delivery_ms']['p95']} / {w['delivery_ms']['p99']} (n={w['delivery_ms']['n']}) |
| Événements en base / reçus par client (min–max) | {w['events_total_in_db']} / {w['events_received_per_client_min']}–{w['events_received_per_client_max']} |
| Doublons reçus / clients WebSocket déconnectés | {w['duplicates']} / {w['clients_dropped']} |
| Débit WebSocket par client | {w['kib_per_client_per_s']} Kio/s ({w['status_messages']} messages d'état au total) |
| Erreurs (HTTP + WebSocket) | {r['errors']} |
| Intégrité : chaque client a reçu tous les événements | {'oui' if r['integrity']['all_clients_received_every_event'] else 'NON (manque max ' + str(r['integrity']['missing_max']) + ')'} |
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=40); ap.add_argument("--ws", type=int, default=25); ap.add_argument("--pollers", type=int, default=10)
    ap.add_argument("--duration", type=int, default=45); ap.add_argument("--event-rate", type=float, default=8.0); ap.add_argument("--json"); ap.add_argument("--md")
    a = ap.parse_args(); rep = run(a.workers, a.ws, a.pollers, a.duration, a.event_rate)
    if a.json: open(a.json, "w").write(json.dumps(rep, indent=1))
    if a.md: open(a.md, "w", encoding="utf-8").write(markdown(rep))
    print(markdown(rep))
