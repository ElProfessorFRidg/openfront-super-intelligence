"""Temps reel du coordinateur (bibliotheque standard) : WebSocket RFC 6455 cote serveur, courtier d'evenements (snapshots + deltas, reprise par curseur, fraicheur),
alertes dedupliquees, recherche/export de journaux expurges, diagnostics, enveloppe PWA. Aucune dependance, aucun port supplementaire : le WebSocket passe par le meme
port HTTP(S) que l'API (Caddy proxifie WSS sans configuration). Le navigateur ne peut pas poser d'en-tete Authorization sur un WebSocket : le jeton est transmis par le
sous-protocole `bearer.<jeton>` (jamais dans l'URL, donc ni dans les journaux d'acces ni dans l'historique)."""
import base64, hashlib, json, os, re, select, socket, struct, threading, time, traceback
from .store import J, L

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
PROTO = "ofsi.v1"
MAX_CONN = int(os.environ.get("OFSI_WS_MAX", "32"))
MAX_FRAME = 1 << 20
STATUS_EVERY, TICK_EVERY, PING_EVERY = 2.0, 10.0, 25.0


# ------------------------------------------------------------------ WebSocket
class WSClosed(Exception): pass


def accept_key(key): return base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()


def encode_frame(opcode, payload=b""):
    n = len(payload); head = bytes([0x80 | opcode])
    if n < 126: head += bytes([n])
    elif n < 65536: head += bytes([126]) + struct.pack(">H", n)
    else: head += bytes([127]) + struct.pack(">Q", n)
    return head + payload


def read_exact(f, n):
    buf = b""
    while len(buf) < n:
        chunk = f.read(n - len(buf))
        if not chunk: raise WSClosed("connexion fermee")
        buf += chunk
    return buf


def read_frame(f):
    """Lit un message complet (fragments rassembles). Retourne (opcode, payload). Les trames du client DOIVENT etre masquees (RFC 6455 5.1)."""
    msg, op0 = b"", None
    while True:
        b0, b1 = read_exact(f, 2); fin, op = b0 & 0x80, b0 & 0x0F; masked, n = b1 & 0x80, b1 & 0x7F
        if not masked: raise WSClosed("trame non masquee")
        if n == 126: n = struct.unpack(">H", read_exact(f, 2))[0]
        elif n == 127: n = struct.unpack(">Q", read_exact(f, 8))[0]
        if n > MAX_FRAME or len(msg) + n > MAX_FRAME: raise WSClosed("trame trop grande")
        mask = read_exact(f, 4); data = bytearray(read_exact(f, n))
        for i in range(n): data[i] ^= mask[i & 3]
        if op >= 8:                                            # controle : jamais fragmente
            if not fin or n > 125: raise WSClosed("trame de controle invalide")
            return op, bytes(data)
        if op0 is None:
            if op == 0: raise WSClosed("continuation sans debut")
            op0 = op
        elif op != 0: raise WSClosed("fragment inattendu")
        msg += bytes(data)
        if fin: return op0, msg


def client_protocols(headers):
    return [p.strip() for p in headers.get("Sec-WebSocket-Protocol", "").split(",") if p.strip()]


def token_from_protocols(protos):
    for p in protos:
        if p.startswith("bearer."): return p[7:]
    return ""


class SockReader:
    """Lecteur tamponne sur la socket brute : `buffered()` permet de ne pas rater une trame deja recue avant le select."""
    def __init__(self, sock): self.sock = sock; self.buf = b""
    def buffered(self): return bool(self.buf)
    def read(self, n):
        if not self.buf:
            try: self.buf = self.sock.recv(65536)
            except (socket.timeout, OSError): return b""
            if not self.buf: return b""
        out, self.buf = self.buf[:n], self.buf[n:]; return out


class Conn:
    """Un abonne : ecritures serialisees par un verrou, delai d'ecriture borne (un client lent est deconnecte, il ne bloque jamais le courtier)."""
    def __init__(self, sock, rfile, role):
        self.sock, self.rfile, self.role = sock, rfile, role; self.lock = threading.Lock(); self.cursor = 0; self.sent = {}; self.alive = True; self.last_pong = time.time(); self.last_tick = 0; self.last_status = 0
        self.dropped_why = ""
    def send_frame(self, op, payload=b""):
        with self.lock:
            if not self.alive: raise WSClosed("ferme")
            try: self.sock.sendall(encode_frame(op, payload))
            except OSError as e: self.alive = False; raise WSClosed(str(e))
    def send(self, obj): self.send_frame(1, J(obj, ensure_ascii=False).encode())
    def close(self, code=1000, why=""):
        if self.alive:
            try: self.send_frame(8, struct.pack(">H", code) + why.encode()[:100])
            except WSClosed: pass
        self.alive = False


# ------------------------------------------------------------------ aide a la lecture des evenements
EVENT_HELP = {
    "runtime_install_degraded": ("Le moteur a été installé et testé, mais pas comme attendu (repli CPU malgré un GPU, worker non revenu après le redémarrage, autre runtime utilisé).",
                                 "Ouvrez Machines → Moteur : la réserve indique la cause et quoi faire (ex. mettre à jour le pilote NVIDIA puis réinstaller en variante automatique)."),
    "runtime_install_failed": ("L'installation ou la réparation du moteur a échoué sur la machine.", "Ouvrez Machines → Moteur pour l'erreur et le journal ; corrigez puis relancez « Réparer »."),
    "task_failed": ("La tâche a échoué sur la machine.", "Ouvrez la tâche puis ses journaux ; relancez (même configuration, nouvelle tentative) après correction."),
    "lease_expired": ("La machine n'a plus donné signe de vie pendant la tâche (coupure réseau, veille, arrêt).", "Vérifiez la machine ; la tâche repart d'un checkpoint sur un autre PC."),
    "worker_offline": ("Le coordinateur ne reçoit plus de battement de cœur de cette machine.", "Vérifiez réseau, veille et alimentation du PC ; OFSI-Connect permet de diagnostiquer."),
    "disk_low": ("Peu d'espace disque libre sur une machine ou sur le serveur.", "Libérez de l'espace ; purgez les artefacts non épinglés (Administration)."),
    "storage_full": ("Le quota de stockage du coordinateur est atteint : les envois sont refusés.", "Épinglez l'utile, lancez le ménage (Administration) ou augmentez le quota."),
    "publish_error": ("La publication des preuves vers GitHub a échoué.", "Vérifiez le jeton et la branche GitHub, puis relancez la publication."),
    "publish_conflict": ("Conflit de publication GitHub (branche modifiée ailleurs).", "Réconciliez la branche de résultats puis relancez."),
    "regression": ("Une métrique suivie a nettement baissé.", "Comparez au checkpoint précédent ; ne promouvez pas sans preuve."),
    "stagnation": ("Plus d'amélioration mesurée depuis longtemps.", "Envisagez l'arrêt anticipé prévu ou un autre réglage."),
    "promotion_refused": ("La promotion du champion a été refusée faute de preuve suffisante.", "Complétez l'évaluation appariée requise."),
    "artifact_rejected": ("Un artefact envoyé a été refusé (taille, quota ou empreinte).", "Vérifiez l'empreinte et le quota, puis renvoyez."),
    "late_result_ignored": ("Un résultat tardif d'une ancienne tentative a été ignoré (protection contre les doublons).", "Aucune action : comportement normal après une reprise."),
    "dependency_invalidated": ("Une tâche amont a changé : les tâches dépendantes sont réévaluées.", "Vérifiez le plan d'expérience."),
}
SECRET_RE = re.compile(r"(?i)(authorization:\s*bearer\s+)\S+|((?:token|password|secret|enroll_token)[\"'=: ]+)[^\s\"',}]+|(://)[^/@\s]*@|(wkr_|enr_)[A-Za-z0-9_-]{8,}")


def scrub(s):
    return SECRET_RE.sub(lambda m: (m.group(1) or m.group(2) or m.group(3) or m.group(4)) + "***", s) if isinstance(s, str) else s


def scrub_obj(o):
    """Masque les secrets valeur par valeur (jamais sur du JSON serialise : une expression gourmande casserait la syntaxe). Cles sensibles masquees entierement."""
    if isinstance(o, dict): return {k: ("***" if re.search(r"(?i)(token|secret|password|authorization|api[_-]?key)", str(k)) and v not in (None, "", False) else scrub_obj(v)) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [scrub_obj(x) for x in o]
    return scrub(o)


def enrich(row):
    """Evenement pret pour l'interface : donnees expurgees + cause probable et conseil (si connus : sinon rien d'invente)."""
    d = L(row.get("data"), {}) if isinstance(row.get("data"), str) else (row.get("data") or {})
    out = {k: row[k] for k in ("seq", "t", "type", "severity", "task_id", "worker_id", "experiment_id", "attention", "acked") if k in row}
    out["data"] = scrub_obj(d)
    h = EVENT_HELP.get(row.get("type"))
    if h: out["cause"], out["advice"] = h
    return out


# ------------------------------------------------------------------ journaux : recherche + export
def query_logs(store, qs):
    """Filtres combinables ; pagination par curseur (before/after sur seq). Texte libre : sous-chaine insensible a la casse sur type + donnees expurgees."""
    where, args = ["1=1"], []
    def one(k): return (qs.get(k) or [""])[0]
    if one("level"):
        lv = one("level")
        if lv == "error": where.append("(severity='error' OR type='task_failed')")
        else: where.append("severity=?"); args.append(lv)
    for col, key in (("type", "type"), ("task_id", "task"), ("worker_id", "worker"), ("experiment_id", "experiment")):
        if one(key): where.append(f"{col}=?"); args.append(one(key))
    if one("since"): where.append("t>=?"); args.append(float(one("since")))
    if one("until"): where.append("t<=?"); args.append(float(one("until")))
    if one("attention"): where.append("attention=1 AND acked=0")
    after, before = one("after"), one("before")
    lim = max(1, min(int(one("limit") or 200), 2000)); text = one("q").lower()
    asc = bool(after); cur = int(after) if after else (int(before) if before else None); cmp = ">" if asc else "<"
    rows, scanned = [], 0
    while len(rows) < lim and scanned < 20000:                  # recherche texte : balayage par lots bornes (pas d'index plein texte)
        w = where + ([f"seq{cmp}?"] if cur is not None else []); a = args + ([cur] if cur is not None else [])
        batch = store.q(f"SELECT * FROM events WHERE {' AND '.join(w)} ORDER BY seq {'ASC' if asc else 'DESC'} LIMIT 500", tuple(a))
        if not batch: break
        for r in batch:
            e = enrich(r); scanned += 1
            if not text or text in (e["type"] + " " + json.dumps(e["data"], ensure_ascii=False) + " " + (e.get("task_id") or "") + " " + (e.get("worker_id") or "")).lower(): rows.append(e)
            if len(rows) >= lim: break
        cur = batch[-1]["seq"]
        if len(batch) < 500: break
    if not asc: rows.reverse()
    return {"events": rows, "first": rows[0]["seq"] if rows else None, "last": rows[-1]["seq"] if rows else None, "scanned": scanned, "limit": lim}


def export_jsonl(store, qs):
    qs = dict(qs); qs["limit"] = [str(min(int((qs.get("limit") or ["5000"])[0]), 20000))]
    return "\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in query_logs(store, qs)["events"]) + "\n"


# ------------------------------------------------------------------ alertes
def alerts(app, now=None):
    """Alertes GROUPEES et DEDUPLIQUEES (cle stable : le client applique cooldown et acquittement). Jamais une alerte par ligne de journal."""
    now = now or time.time(); st = app.status(); out = []
    def add(key, sev, title, detail, cause="", advice="", since=None, count=1): out.append({"key": key, "severity": sev, "title": title, "detail": detail, "cause": cause, "advice": advice, "since": since, "count": count})
    for w in st["workers"]:
        if not w["online"] and w["last_seen"] and now - w["last_seen"] < 86400:
            add(f"worker_offline:{w['id']}", "warning" if now - w["last_seen"] < 3600 else "info", f"{w['name']} hors ligne", f"Dernier signe il y a {int((now - w['last_seen']) // 60)} min.", *EVENT_HELP["worker_offline"], since=w["last_seen"])
        lv = w.get("live") or {}
        hw = w.get("hw") or {}; lim = w.get("limits") or {}
        if w["online"] and hw.get("gpus") and hw.get("torch") and hw.get("cuda") is False and lim.get("use_gpu") is not False:     # GPU present mais calcul en CPU
            g = hw["gpus"][0]
            add(f"gpu_unused:{w['id']}", "warning", f"GPU inutilisé sur {w['name']}", f"{g.get('name', 'GPU NVIDIA')}" + (f" (pilote {g['driver']})" if g.get("driver") else "") + f" présent, mais PyTorch {hw.get('torch_version', '?')} tourne en CPU.",
                "Runtime installé en variante CPU (pilote NVIDIA trop ancien pour les roues CUDA publiées, GPU éteint au démarrage, ou installation CPU forcée).",
                "Mettez à jour le pilote NVIDIA puis Machines → Moteur → Installer (variante automatique). Le CUDA Toolkit seul ne suffit pas : seul le pilote compte.")
        if w["online"] and lv.get("disk_free_gb") is not None and lv["disk_free_gb"] < 5: add(f"disk:{w['id']}", "error" if lv["disk_free_gb"] < 2 else "warning", f"Disque presque plein sur {w['name']}", f"{lv['disk_free_gb']} Go libres.", *EVENT_HELP["disk_low"])
        if w["online"] and lv.get("ram_avail_gb") is not None and lv["ram_avail_gb"] < 1: add(f"ram:{w['id']}", "warning", f"Mémoire faible sur {w['name']}", f"{lv['ram_avail_gb']} Go disponibles.", "Trop de programmes ou de moteurs en parallèle.", "Fermez des applications ou réduisez les limites locales.")
    s = st["storage"]
    if s["quota_bytes"]:
        r = s["used_bytes"] / s["quota_bytes"]
        if r >= .85: add("storage", "error" if r >= .95 else "warning", "Stockage du coordinateur presque plein", f"{r * 100:.0f} % du quota.", *EVENT_HELP["storage_full"])
    failed = app.store.q("SELECT experiment_id, COUNT(*) n, MIN(t) t0 FROM events WHERE type='task_failed' AND t>? GROUP BY experiment_id", (now - 86400,))
    for f in failed: add(f"failed:{f['experiment_id'] or '-'}", "error", f"{f['n']} {'tâche échouée' if f['n'] == 1 else 'tâches échouées'} (24 h)", f"Expérience {f['experiment_id'] or 'sans expérience'}.", *EVENT_HELP["task_failed"], since=f["t0"], count=f["n"])
    if st["blocked"]: add("blocked", "warning", f"{len(st['blocked'])} {'tâche bloquée' if len(st['blocked']) == 1 else 'tâches bloquées'}", "; ".join(b["reason"] or b["id"] for b in st["blocked"][:3]), "Aucune machine compatible ou dépendance non satisfaite.", "Attribuez manuellement ou ajoutez une machine compatible.", count=len(st["blocked"]))
    pub = st.get("publish", {})
    if pub.get("failed") or pub.get("error"): add("publish", "warning", "Publication GitHub en erreur", json.dumps(pub), *EVENT_HELP["publish_error"])
    att = app.store.q("SELECT type, COUNT(*) n, MIN(t) t0 FROM events WHERE attention=1 AND acked=0 AND type NOT IN ('task_failed') GROUP BY type")
    for a in att:
        last = app.store.q("SELECT data FROM events WHERE attention=1 AND acked=0 AND type=? ORDER BY seq DESC LIMIT 1", (a["type"],))
        try: d = json.loads(last[0]["data"]) if last and isinstance(last[0]["data"], str) else ((last[0]["data"] or {}) if last else {})
        except (ValueError, TypeError, KeyError): d = {}
        detail = str((d or {}).get("warning") or (d or {}).get("message") or (d or {}).get("error") or "")[:300] if isinstance(d, dict) else ""
        add(f"attention:{a['type']}", "warning", f"{a['n']} {'événement' if a['n'] == 1 else 'événements'} à traiter : {a['type']}", detail, *EVENT_HELP.get(a["type"], ("", "")), since=a["t0"], count=a["n"])
    rank = {"error": 0, "warning": 1, "info": 2}; out.sort(key=lambda a: (rank.get(a["severity"], 3), -(a["since"] or 0)))
    return {"t": now, "alerts": out, "counts": {k: sum(1 for a in out if a["severity"] == k) for k in ("error", "warning", "info")}}


# ------------------------------------------------------------------ diagnostics
def diagnostics(app, broker=None, now=None):
    now = now or time.time(); items = []
    def add(name, ok, level, detail, advice=""): items.append({"name": name, "ok": bool(ok), "level": "ok" if ok else level, "detail": detail, "advice": advice})
    try: n = app.store.q("SELECT COUNT(*) n FROM events")[0]["n"]; add("base_de_donnees", True, "error", f"SQLite accessible, {n} {'événement' if n == 1 else 'événements'}")
    except Exception as e: add("base_de_donnees", False, "error", f"erreur : {e}", "Vérifiez le volume de données et les droits.")
    st = app.status(); s = st["storage"]; r = s["used_bytes"] / s["quota_bytes"] if s["quota_bytes"] else 0
    add("stockage", r < .85, "warning", f"{s['used_bytes'] / 2**30:.2f} / {s['quota_bytes'] / 2**30:.1f} Go ({r * 100:.0f} %)", "Épinglez l'utile puis lancez le ménage, ou augmentez le quota.")
    on = [w for w in st["workers"] if w["online"]]; add("machines", bool(on), "warning", f"{len(on)} en ligne sur {len(st['workers'])}", "Démarrez un worker (OFSI-Worker start) ou vérifiez le réseau (OFSI-Connect).")
    stale = [w["name"] for w in on if w["last_seen"] and now - w["last_seen"] > 90]; add("fraicheur_battements", not stale, "warning", "tous récents" if not stale else "anciens : " + ", ".join(stale), "Machine surchargée ou réseau instable.")
    add("versions", any(v["status"] == "approved" for v in st["versions"]), "warning", (lambda k: f"{k} {'version approuvée' if k == 1 else 'versions approuvées'}")(sum(1 for v in st['versions'] if v['status'] == 'approved')), "Approuvez une version pour que les workers puissent calculer.")
    add("publication_github", not (st["publish"].get("failed") or st["publish"].get("error")), "warning", json.dumps(st["publish"]) or "{}", "Vérifiez le jeton GitHub.")
    add("signature", bool(app.pubkey), "warning", "clé publique de signature configurée" if app.pubkey else "aucune clé de signature configurée", "Définissez OFSI_SIGNING_PUBKEY : sans elle, les versions non signées sont refusées par les workers.")
    if broker: ws = broker.stats(); add("temps_reel", True, "warning", f"{ws['connections']} {'connexion' if ws['connections'] == 1 else 'connexions'} WebSocket, curseur {ws['cursor']}, dernier changement d'état il y a {ws['status_age']:.0f} s")
    g = time.gmtime(now); add("horloge_serveur", True, "warning", f"{g.tm_mday} {('janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.')[g.tm_mon - 1]} {g.tm_year}, {g.tm_hour:02d}:{g.tm_min:02d}:{g.tm_sec:02d} UTC")
    bad = [i for i in items if not i["ok"]]
    return {"t": now, "ok": not any(i["level"] == "error" for i in bad), "items": items, "problems": len(bad)}


# ------------------------------------------------------------------ courtier
class Broker:
    """Un thread pousse aux abonnes : evenements nouveaux (par curseur), etat (deltas par cle), battement de fraicheur. Reprise : le client donne `after` ; si l'ecart
    depasse la fenetre, `gap` l'invite a recharger l'instantane (jamais de trou silencieux)."""
    def __init__(self, app):
        self.app = app; self.conns = set(); self.lock = threading.Lock(); self.thread = None; self.status_cache = (0, None); self.status_t = 0

    def stats(self):
        with self.lock: n = len(self.conns)
        return {"connections": n, "cursor": (self.app.store.q("SELECT COALESCE(MAX(seq),0) m FROM events")[0]["m"]), "status_age": time.time() - self.status_t if self.status_t else 0}

    def add(self, c):
        with self.lock:
            if len(self.conns) >= MAX_CONN: return False
            self.conns.add(c)
            if not self.thread or not self.thread.is_alive(): self.thread = threading.Thread(target=self.loop, daemon=True); self.thread.start()
        return True

    def remove(self, c):
        with self.lock: self.conns.discard(c)

    def snapshot(self):
        now = time.time()
        if now - self.status_cache[0] > 1.0: self.status_cache = (now, self.app.status()); self.status_t = now
        return self.status_cache[1]

    def hello(self, c, after=None):
        mx = self.app.store.q("SELECT COALESCE(MAX(seq),0) m FROM events")[0]["m"]; st = self.snapshot()
        gap = after is not None and mx - after > 500
        c.cursor = mx if (after is None or gap) else after
        c.send({"type": "hello", "proto": PROTO, "t": time.time(), "cursor": mx, "role": c.role, "gap": gap, "status": st})
        c.sent = {k: hashlib.sha1(J(v).encode()).hexdigest() for k, v in st.items() if k != "t"}; c.last_status = time.time()

    def push_events(self, c):
        rows = self.app.store.q("SELECT * FROM events WHERE seq>? ORDER BY seq ASC LIMIT 200", (c.cursor,))
        if rows:
            c.cursor = rows[-1]["seq"]; c.send({"type": "events", "t": time.time(), "events": [enrich(r) for r in rows], "cursor": c.cursor})
        return bool(rows)

    def loop(self):
        while True:
            time.sleep(0.25)                                 # latence de livraison bornee (~0,25 s) pour un cout faible : une requete indexee par abonne
            with self.lock: conns = list(self.conns)
            if not conns:
                time.sleep(2)
                with self.lock:
                    if not self.conns: self.thread = None; return
                continue
            try: st = self.snapshot()
            except Exception: traceback.print_exc(); continue
            now = time.time()
            for c in conns:
                try:
                    if not c.alive: self.remove(c); continue
                    self.push_events(c)
                    if now - c.last_status >= STATUS_EVERY:
                        changed = {}
                        for k, v in st.items():
                            if k == "t": continue
                            h = hashlib.sha1(J(v).encode()).hexdigest()
                            if c.sent.get(k) != h: changed[k] = v; c.sent[k] = h
                        c.last_status = now
                        if changed: c.send({"type": "status", "t": now, "changed": changed, "keys": sorted(changed)})
                    if now - c.last_tick >= TICK_EVERY: c.send({"type": "tick", "t": now}); c.last_tick = now
                except WSClosed: c.alive = False; self.remove(c)
                except Exception: traceback.print_exc(); c.alive = False; self.remove(c)


# ------------------------------------------------------------------ PWA
MANIFEST = {"name": "OpenFront SI - Console", "short_name": "OFSI", "start_url": "/#/accueil", "scope": "/", "display": "standalone", "background_color": "#0A0A0A", "theme_color": "#0A0A0A",
            "lang": "fr", "description": "Console de supervision OpenFront SI (machines, tâches, journaux).", "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"},
                      {"src": "/web/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"}, {"src": "/web/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}]}
# Icone accordee a l'interface (noir carbone, citron) : meme marque que le logo de la console. Les PNG de web/ (icon-180/192/512.png) en sont le rendu, pour iOS et l'installation.
ICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><rect width="128" height="128" rx="28" fill="#0A0A0A"/><rect x="31" y="31" width="66" height="66" rx="21" fill="#F4F4F0"/>'
            '<rect x="46" y="46" width="36" height="36" rx="9" fill="#C6F432"/></svg>')
SW_TEMPLATE = """// Service worker OFSI : met en cache la COQUILLE de l'application (fichiers statiques) ; JAMAIS l'API ni les jetons. Hors ligne : coquille + dernier etat memorise par la page.
const V='ofsi-shell-@VERSION@';const SHELL=@SHELL@.concat(['/icon.svg','/manifest.webmanifest']);
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.startsWith('/api/')||u.pathname==='/healthz')return;
 e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(V).then(x=>x.put(e.request,c))}return r}).catch(()=>caches.match(e.request).then(r=>r||new Response('Hors ligne',{status:503}))))});
self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil(self.clients.matchAll({type:'window'}).then(cs=>cs.length?cs[0].focus():self.clients.openWindow('/#/accueil')))});
"""


def sw_js(shell):
    """Service worker avec la liste EXACTE des fichiers de la coquille ; la version du cache change quand la liste change (mise a jour propre)."""
    return SW_TEMPLATE.replace("@SHELL@", json.dumps(shell)).replace("@VERSION@", hashlib.sha1(json.dumps(shell).encode()).hexdigest()[:10])
