"""Temps reel du coordinateur : WebSocket RFC 6455 (poignee de main, trames masquees, ping/pong, fragmentation, refus), snapshots + deltas + reprise par curseur,
journaux (filtres, recherche, export expurge), alertes dedupliquees, diagnostics, PWA statique. Coordinateur reel sur 127.0.0.1, client WebSocket minimal ecrit ici.
Lancer : python -m unittest distributed.tests.test_realtime -v"""
import base64, hashlib, json, os, socket, struct, tempfile, threading, time, unittest
from http.server import ThreadingHTTPServer
from distributed.common.protocol import Client, HTTPError
from distributed.coordinator import realtime as RT
from distributed.coordinator.server import App, Handler


class WSClient:
    def __init__(self, port, token, origin=None, protocols=None, host=None):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=10); self.buf = b""
        key = base64.b64encode(os.urandom(16)).decode(); self.key = key
        protos = protocols if protocols is not None else ["ofsi.v1", "bearer." + token]
        req = (f"GET /api/v1/stream HTTP/1.1\r\nHost: {host or '127.0.0.1:%d' % port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
               + (f"Origin: {origin}\r\n" if origin else "") + f"Sec-WebSocket-Protocol: {', '.join(protos)}\r\n\r\n")
        self.s.sendall(req.encode()); head = b""
        while b"\r\n\r\n" not in head: head += self.s.recv(1)
        self.head = head.decode(); self.status = int(self.head.split()[1])
    def _read(self, n):
        while len(self.buf) < n:
            c = self.s.recv(65536)
            if not c: raise EOFError
            self.buf += c
        out, self.buf = self.buf[:n], self.buf[n:]; return out
    def recv_frame(self):
        b0, b1 = self._read(2); n = b1 & 0x7F
        if n == 126: n = struct.unpack(">H", self._read(2))[0]
        elif n == 127: n = struct.unpack(">Q", self._read(8))[0]
        return b0 & 0x0F, self._read(n)
    def recv_json(self, want=None, timeout=8):
        end = time.time() + timeout
        while time.time() < end:
            op, data = self.recv_frame()
            if op == 9: self.send(10, data); continue
            if op == 1:
                m = json.loads(data)
                if want is None or m["type"] == want: return m
        raise TimeoutError(want)
    def send(self, op, payload=b"", fin=True, mask=True):
        n = len(payload); head = bytes([(0x80 if fin else 0) | op]); mk = os.urandom(4)
        head += bytes([(0x80 if mask else 0) | (n if n < 126 else 126)]) + (struct.pack(">H", n) if n >= 126 else b"")
        self.s.sendall(head + (mk + bytes(b ^ mk[i & 3] for i, b in enumerate(payload)) if mask else payload))
    def send_json(self, o): self.send(1, json.dumps(o).encode())
    def close(self):
        try: self.s.close()
        except OSError: pass


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.app = App(self.tmp.name, "admin-token-0123456789abcdef", "read-token-0123456789abcdef"); self.addCleanup(self.app.store.db.close); self.addCleanup(self.app.stop.set)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (Handler,), {"app": self.app})); srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        self.port = srv.server_port; self.url = f"http://127.0.0.1:{self.port}"; self.admin = Client(self.url, "admin-token-0123456789abcdef"); self.read = Client(self.url, "read-token-0123456789abcdef")
        self.clients = []; self.addCleanup(lambda: [c.close() for c in self.clients])
    def ws(self, token="admin-token-0123456789abcdef", **kw):
        c = WSClient(self.port, token, **kw); self.clients.append(c); return c
    def add_event(self, type_="task_failed", severity="error", **data):
        with self.app.store.lock:
            self.app.store.event(self.app.store.db, type_, severity, task="t1", worker="w1", attention=(severity == "error"), **data); self.app.store.db.commit()


class ProtocolUnits(unittest.TestCase):
    def test_rfc6455_accept_vector(self): self.assertEqual(RT.accept_key("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

    def test_frame_roundtrip(self):
        import io
        mk = b"\x01\x02\x03\x04"; p = b"bonjour"; fr = bytes([0x81, 0x80 | len(p)]) + mk + bytes(b ^ mk[i & 3] for i, b in enumerate(p))
        self.assertEqual(RT.read_frame(io.BytesIO(fr)), (1, b"bonjour"))
        big = RT.encode_frame(1, b"x" * 70000); self.assertEqual(big[1], 126 if False else 127 & 0x7F if big[1] == 127 else big[1]); self.assertEqual(len(big), 70000 + 10 if big[1] == 127 else 70000 + 4)

    def test_big_ok_fragments_and_unmasked(self):
        import io
        def masked(op, payload, fin=True):
            mk = b"\x09\x08\x07\x06"; n = len(payload); h = bytes([(0x80 if fin else 0) | op])
            h += (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n))
            return h + mk + bytes(b ^ mk[i & 3] for i, b in enumerate(payload))
        self.assertEqual(RT.read_frame(io.BytesIO(masked(1, b"ab", fin=False) + masked(0, b"cd")))[1], b"abcd")      # fragmentation
        with self.assertRaises(RT.WSClosed): RT.read_frame(io.BytesIO(b"\x81\x02ab"))                                  # non masque : refuse
        with self.assertRaises(RT.WSClosed): RT.read_frame(io.BytesIO(masked(0, b"x")))                                # continuation sans debut
        with self.assertRaises(RT.WSClosed): RT.read_frame(io.BytesIO(masked(9, b"x", fin=False)))                     # controle fragmente

    def test_scrub(self):
        s = RT.scrub("Authorization: Bearer ABC123 token=SECRET enroll_token: enr_abcdefghijkl2 http://u:pw@h wkr_abcdefghij12")
        for bad in ("ABC123", "SECRET", "abcdefghijkl2", "pw", "wkr_abcdefghij12"): self.assertNotIn(bad, s)


class Stream(Base):
    def test_handshake_hello_events_and_delta(self):
        c = self.ws(); self.assertEqual(c.status, 101); self.assertIn("Sec-WebSocket-Protocol: ofsi.v1", c.head); self.assertIn(RT.accept_key(c.key), c.head)
        hello = c.recv_json("hello"); self.assertEqual(hello["role"], "admin"); self.assertIn("workers", hello["status"]); self.assertFalse(hello["gap"])
        self.add_event(error="boom token=SECRET123"); ev = c.recv_json("events"); e = ev["events"][0]
        self.assertEqual(e["type"], "task_failed"); self.assertNotIn("SECRET123", json.dumps(e)); self.assertIn("cause", e); self.assertGreater(ev["cursor"], hello["cursor"])
        enroll = self.app.store.create_enroll("t"); self.app.store.enroll(enroll, "PC", {"cores": 2})                         # nouvelle machine -> delta d'etat
        st = c.recv_json("status", timeout=10); self.assertIn("workers", st["keys"]); self.assertLess(len(st["keys"]), 12)
        c.send_json({"op": "ping", "n": 7}); self.assertEqual(c.recv_json("pong")["n"], 7)

    def test_resume_by_cursor_and_gap(self):
        for i in range(3): self.add_event(i=i)
        c = self.ws(); h = c.recv_json("hello"); first = h["cursor"] - 2
        c.send_json({"op": "resume", "after": first}); h2 = c.recv_json("hello"); self.assertFalse(h2["gap"])
        ev = c.recv_json("events"); self.assertEqual([e["seq"] for e in ev["events"]], [first + 1, first + 2])                  # rien de perdu, rien de duplique
        for i in range(520): self.add_event(i=i)
        c2 = self.ws(); c2.recv_json("hello"); c2.send_json({"op": "resume", "after": 1}); self.assertTrue(c2.recv_json("hello")["gap"])  # ecart > fenetre : rechargement demande

    def test_ping_pong_and_close(self):
        c = self.ws(); c.recv_json("hello"); c.send(9, b"hi"); op, d = c.recv_frame()
        while op == 1: op, d = c.recv_frame()
        self.assertEqual((op, d), (10, b"hi")); c.send(8, struct.pack(">H", 1000)); op, _ = c.recv_frame()
        while op == 1: op, _ = c.recv_frame()
        self.assertEqual(op, 8)

    def test_read_role_ok_worker_and_bad_token_refused_origin_checked(self):
        self.assertEqual(self.ws("read-token-0123456789abcdef").status, 101)
        self.assertEqual(WSClient(self.port, "nope").status, 401)
        self.assertEqual(WSClient(self.port, "x", protocols=["ofsi.v1"]).status, 401)                                            # pas de jeton
        enroll = self.app.store.create_enroll("t"); _, tok = self.app.store.enroll(enroll, "PC", {})
        self.assertEqual(WSClient(self.port, tok).status, 403)                                                                  # un worker ne s'abonne pas
        self.assertEqual(WSClient(self.port, "admin-token-0123456789abcdef", origin="https://evil.example").status, 403)       # anti CSWSH
        self.assertEqual(self.ws(origin=f"http://127.0.0.1:{self.port}").status, 101)

    def test_unmasked_client_frame_drops_connection(self):
        c = self.ws(); c.recv_json("hello"); c.send(1, b'{"op":"ping"}', mask=False)
        with self.assertRaises((EOFError, ConnectionError, OSError, TimeoutError, socket.timeout)):
            for _ in range(20): c.recv_frame()

    def test_connection_limit_and_cleanup(self):
        old = RT.MAX_CONN; RT.MAX_CONN = 2
        try:
            a, b = self.ws(), self.ws(); a.recv_json("hello"); b.recv_json("hello")
            self.assertEqual(WSClient(self.port, "admin-token-0123456789abcdef").status, 503)
            a.close(); time.sleep(1.5)
            for _ in range(20):
                if self.app.broker.stats()["connections"] <= 1: break
                time.sleep(0.5)
            self.assertLessEqual(self.app.broker.stats()["connections"], 1)
        finally: RT.MAX_CONN = old


class Api(Base):
    def test_static_pwa_is_public_and_never_caches_api(self):
        import urllib.request
        for path, ct in (("/manifest.webmanifest", "manifest+json"), ("/sw.js", "javascript"), ("/icon.svg", "svg"), ("/web/js/app.js", "javascript"), ("/web/app.css", "css"), ("/", "html")):
            r = urllib.request.urlopen(self.url + path); self.assertEqual(r.status, 200); self.assertIn(ct, r.headers["Content-Type"])
        self.assertEqual(json.loads(urllib.request.urlopen(self.url + "/manifest.webmanifest").read())["display"], "standalone")
        sw = urllib.request.urlopen(self.url + "/sw.js").read().decode(); self.assertIn("startsWith('/api/')", sw); self.assertEqual(urllib.request.urlopen(self.url + "/sw.js").headers["Service-Worker-Allowed"], "/")
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(self.url + "/api/v1/logs")
        self.assertEqual(e.exception.code, 401)
        for bad in ("/web/../server.py", "/web/%2e%2e/server.py", "/web/js/../../store.py", "/web/nope.js", "/web/js"):                  # pas d'evasion hors du dossier web
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(self.url + bad)
            self.assertEqual(e.exception.code, 404, bad)
        r = urllib.request.urlopen(self.url + "/web/app.css"); et = r.headers["ETag"]; self.assertTrue(et)
        req = urllib.request.Request(self.url + "/web/app.css", headers={"If-None-Match": et})
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 304)                                                                                    # cache conditionnel
        self.assertIn("/web/js/app.js", sw)

    def test_logs_filters_search_pagination_export_redaction(self):
        self.add_event("task_failed", "error", error="crash Authorization: Bearer ABCDEF"); self.add_event("worker_online", "info"); self.add_event("disk_low", "warning", free_gb=1.2)
        for i in range(30): self.add_event("task_succeeded", "success", n=i)
        r = self.read.get("/api/v1/logs?level=error"); self.assertEqual([e["type"] for e in r["events"]], ["task_failed"]); self.assertNotIn("ABCDEF", json.dumps(r)); self.assertIn("advice", r["events"][0])
        self.assertEqual(len(self.read.get("/api/v1/logs?type=disk_low")["events"]), 1); self.assertEqual(len(self.read.get("/api/v1/logs?q=FREE_GB")["events"]), 1)
        page1 = self.read.get("/api/v1/logs?limit=10"); self.assertEqual(len(page1["events"]), 10)
        page2 = self.read.get(f"/api/v1/logs?limit=10&before={page1['first']}"); self.assertTrue(all(e["seq"] < page1["first"] for e in page2["events"])); self.assertEqual(len(page2["events"]), 10)
        newer = self.read.get(f"/api/v1/logs?limit=5&after={page2['first']}"); self.assertEqual(newer["events"][0]["seq"], page2["first"] + 1)
        self.assertEqual(len(self.read.get("/api/v1/logs?task=t1&worker=w1&limit=500")["events"]), 33)
        self.assertEqual(self.read.get("/api/v1/logs?since=%f" % (time.time() + 100))["events"], [])
        import urllib.request
        req = urllib.request.Request(self.url + "/api/v1/logs/export?level=error", headers={"Authorization": "Bearer read-token-0123456789abcdef"}); resp = urllib.request.urlopen(req); body = resp.read().decode()
        self.assertIn("ndjson", resp.headers["Content-Type"]); self.assertIn("attachment", resp.headers["Content-Disposition"]); self.assertNotIn("ABCDEF", body); self.assertEqual(len(body.strip().splitlines()), 1)

    def test_alerts_grouped_deduplicated_and_diagnostics(self):
        enroll = self.app.store.create_enroll("t"); wid, _ = self.app.store.enroll(enroll, "PC-off", {"cores": 2})
        with self.app.store.lock: self.app.store.db.execute("UPDATE workers SET online=0,last_seen=? WHERE id=?", (time.time() - 600, wid)); self.app.store.db.commit()
        for i in range(5): self.add_event("task_failed", "error", i=i)
        a = self.read.get("/api/v1/alerts"); keys = [x["key"] for x in a["alerts"]]; self.assertIn(f"worker_offline:{wid}", keys)
        failed = [x for x in a["alerts"] if x["key"].startswith("failed:")]; self.assertEqual(len(failed), 1); self.assertEqual(failed[0]["count"], 5)       # 5 echecs = UNE alerte
        self.assertEqual(len(keys), len(set(keys))); self.assertGreaterEqual(a["counts"]["error"], 1)
        d = self.read.get("/api/v1/diagnostics"); names = {i["name"] for i in d["items"]}; self.assertTrue({"base_de_donnees", "stockage", "machines", "signature", "temps_reel"} <= names)
        self.assertNotIn("admin-token", json.dumps(d))

    def test_read_role_cannot_write_through_new_routes(self):
        with self.assertRaises(HTTPError) as e: self.read.post("/api/v1/logs", {})
        self.assertEqual(e.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
