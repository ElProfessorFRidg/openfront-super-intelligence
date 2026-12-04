"""OFSI-Manager : etat, journaux, diagnostic local, export de support expurge, petite interface locale (127.0.0.1, jeton a usage unique). Fermer l'interface n'arrete rien."""
import hashlib, html, http.server, io, json, os, pathlib, platform, secrets, socketserver, sys, threading, time, webbrowser, zipfile
from distributed.exe import core, supervisor, setupx, autostart

MAX_LOG_BYTES = 2 * 2**20


def snapshot(home):
    cfg = core.read_json(home.config, {}) or {}
    st = supervisor.status(home)
    return {"tool": "OFSI-Manager", "version": core.EXE_VERSION, "protocol": core.PROTOCOL, "time": core.now_iso(), "status": st, "autostart": autostart.current(home), "profile": supervisor.profile_of(home)[0], "runtime": _runtime_info(home), "service": _service_state(),
            "update": {"current": (core.read_json(home.versions / "current.json", {}) or {}).get("current") or core.EXE_VERSION, **{k: v for k, v in (core.read_json(home.supervisor_dir / "update-state.json", {}) or {}).items() if k in ("checked", "sequence")}},
            "config": {"coordinator": cfg.get("coordinator", ""), "name": cfg.get("name", ""), "proxy": cfg.get("proxy", ""), "limits": cfg.get("limits", {}), "configured": bool(cfg.get("coordinator"))},
            "log_tail": [_scrub(l, cfg) for l in supervisor.tail(home.data / "worker.log", 20)]}


def _runtime_info(home):
    root = home.root / "runtime"; out = []
    if root.is_dir():
        for d in sorted(root.iterdir()):
            m = core.read_json(d / "install.json", None)
            if m: out.append({"variant": d.name, "installed": m.get("installed"), "node": m.get("node"), "engine": (m.get("engine") or "")[:12], "smoke_ok": (m.get("smoke") or {}).get("ok")})
    return out


def _service_state():
    if not core.IS_WINDOWS: return None
    from distributed.exe import winservice
    return winservice.state()


def export_support(home, out):
    """ZIP de support : versions, etat, config EXPURGEE, fin des journaux (jetons/mots de passe masques). Aucun checkpoint, aucune donnee d'entrainement."""
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    cfg = core.read_json(home.config, {}) or {}
    chk = setupx.check(home, cfg)
    files = {"snapshot.json": json.dumps(core.redact(snapshot(home)), indent=1, ensure_ascii=False),
             "config.redacted.json": json.dumps(core.redact(cfg), indent=1, ensure_ascii=False),
             "setup-check.json": json.dumps(core.redact(chk), indent=1, ensure_ascii=False),
             "platform.txt": f"{platform.platform()}\nPython {platform.python_version()} frozen={core.FROZEN}\nOFSI exe {core.EXE_VERSION} protocole {core.PROTOCOL}\n"}
    for name, p in (("worker.log", home.data / "worker.log"), ("worker.log.1", home.data / "worker.log.1")):
        if p.exists():
            raw = p.read_bytes()[-MAX_LOG_BYTES:].decode("utf-8", "replace")
            files["logs/" + name] = _scrub(raw, cfg)
    sums = {n: hashlib.sha256(c.encode("utf-8")).hexdigest() for n, c in files.items()}
    files["SHA256SUMS.json"] = json.dumps(sums, indent=1)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in files.items(): z.writestr(n, c)
    return {"ok": True, "path": str(out), "files": sorted(files), "size": out.stat().st_size}


def _scrub(text, cfg):
    import re
    for secret in {str(v) for k, v in (cfg or {}).items() if v and core.SECRET_KEYS.search(k) and isinstance(v, str)}: text = text.replace(secret, "***")
    text = re.sub(r"(?i)(authorization:\s*bearer\s+)\S+", r"\1***", text)
    text = re.sub(r"(?i)((?:token|password|secret)[\"'=: ]+)[^\s\"',}]+", r"\1***", text)
    return core.redact_url(text)


PAGE = """<!doctype html><meta charset=utf-8><title>OFSI Manager</title><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{font:15px system-ui;margin:1.2rem;max-width:60rem}code,pre{background:#8881;padding:.1rem .3rem;border-radius:4px}pre{padding:.6rem;overflow:auto}
button{padding:.5rem .9rem;margin:.2rem;font:inherit}.s{font-size:1.3rem;font-weight:600}@media(prefers-color-scheme:dark){body{background:#111;color:#eee}}</style>
<h1>OpenFront SI - Manager</h1><div class=s id=s>...</div><div id=c></div>
<p><button onclick="a('pause')">Pause</button><button onclick="a('resume')">Reprendre</button><button onclick="a('start')">Demarrer</button><button onclick="a('stop')">Arreter (propre)</button></p>
<h3>Journal</h3><pre id=l></pre><p><small>Fermer cette page n'arrete pas le worker.</small></p>
<script>const T=location.hash.slice(1);async function g(){const r=await fetch('/api/snapshot',{headers:{'X-OFSI-Token':T}});if(!r.ok){s.textContent='Acces refuse (jeton)';return}
const d=await r.json();s.textContent='Etat : '+d.status.state+(d.status.reason?' - '+d.status.reason:'');c.innerHTML='Coordinateur : <code></code> - demarrage auto : <code></code> - profil : <code></code> - runtime : <code></code> - version : <code></code>';
c.querySelectorAll('code')[0].textContent=d.config.coordinator||'(non configure)';const k=c.querySelectorAll('code');k[1].textContent=d.autostart;k[2].textContent=d.profile;k[3].textContent=d.runtime.map(r=>r.variant+(r.smoke_ok?' ok':' ?')).join(', ')||'(non installe)';k[4].textContent=d.update.current;l.textContent=d.log_tail.join('\\n')}
async function a(x){await fetch('/api/'+x,{method:'POST',headers:{'X-OFSI-Token':T}});setTimeout(g,800)}g();setInterval(g,5000)</script>"""


def serve(home, port=0, open_browser=True, ready=None):
    """Interface locale. Ecoute 127.0.0.1 uniquement ; chaque requete d'API exige le jeton aleatoire place dans l'URL (#fragment, jamais envoye au serveur par le navigateur)."""
    token = secrets.token_urlsafe(24)
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, code, body, ctype="application/json"):
            b = body if isinstance(body, bytes) else body.encode("utf-8"); self.send_response(code); self.send_header("Content-Type", ctype + "; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'"); self.end_headers(); self.wfile.write(b)
        def _ok(self): return secrets.compare_digest(self.headers.get("X-OFSI-Token", ""), token) and self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")
        def do_GET(self):
            if self.path == "/": return self._send(200, PAGE, "text/html")
            if self.path == "/api/snapshot" and self._ok(): return self._send(200, json.dumps(core.redact(snapshot(home)), ensure_ascii=False))
            self._send(403 if self.path.startswith("/api") else 404, json.dumps({"error": "interdit"}))
        def do_POST(self):
            if not self._ok(): return self._send(403, json.dumps({"error": "jeton invalide"}))
            a = self.path.rsplit("/", 1)[-1]
            if a == "pause": r = supervisor.set_pause(home, True)
            elif a == "resume": r = supervisor.set_pause(home, False)
            elif a == "start": r = supervisor.start_background(home)
            elif a == "stop": r = supervisor.request_stop(home, 5)
            else: return self._send(404, json.dumps({"error": "inconnu"}))
            self._send(200, json.dumps(r))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H); srv.daemon_threads = True
    url = f"http://127.0.0.1:{srv.server_address[1]}/#{token}"
    if ready: ready(url, token, srv)
    else: print("Manager : " + url, flush=True)
    if open_browser:
        try: webbrowser.open(url)
        except Exception: pass
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close()
