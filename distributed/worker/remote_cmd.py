"""Commandes a distance (console du tableau de bord) : execution de PowerShell / cmd / sh / Python sur le PC, sortie renvoyee au coordinateur.

Securite (le pouvoir le plus dangereux du systeme : un coordinateur compromis pourrait piloter le PC) :
  - DESACTIVE par defaut ; s'active UNIQUEMENT sur le PC (`OFSI-Setup remote-commands on` -> worker.json "allow_remote_commands": true),
    jamais depuis le tableau de bord (la cle n'est pas modifiable a distance) ;
  - une commande a la fois, duree bornee (<= 15 min), sortie bornee (64 Kio), jamais pendant une installation du runtime ;
  - le PC journalise chaque commande (worker.log) ; le coordinateur cree un evenement avec le texte exact.
Python : l'interpreteur du runtime (venv), pas l'EXE."""
import os, pathlib, subprocess, sys, threading, time
from distributed.common.protocol import hidden_kwargs

MAX_OUT = 64 * 1024
MAX_TIMEOUT = 900
KINDS = ("powershell", "cmd", "sh", "python")


def allowed(w):
    return w.cfg.get("allow_remote_commands") is True                   # "never" = verrou local : jamais, meme depuis l'interface


def set_enabled(w, on, log=print):
    """Activation/desactivation demandee depuis l'interface (verifiee cote serveur : interrupteur de prod + code secret). Le verrou local « never »
    du PC l'emporte toujours ; desactiver est toujours accepte. Persiste dans worker.json."""
    import json
    if w.cfg.get("allow_remote_commands") == "never" and on:
        log("activation a distance de la console REFUSEE : verrou local (OFSI-Setup remote-commands never)"); return False
    if allowed(w) == on: return False
    w.cfg["allow_remote_commands"] = bool(on); f = pathlib.Path(w.pkg) / "worker.json"
    try:
        cfg = json.loads(f.read_text(encoding="utf-8-sig")); cfg["allow_remote_commands"] = bool(on)
        tmp = f.with_suffix(".tmp"); tmp.write_text(json.dumps(cfg, indent=1), encoding="utf-8"); os.replace(tmp, f)
    except (OSError, ValueError) as e: log(f"console a distance : worker.json non mis a jour ({e}) ; reglage valable jusqu'au redemarrage")
    log("console a distance " + ("ACTIVEE depuis le tableau de bord" if on else "desactivee depuis le tableau de bord")); return True


def _cmd(kind, code, w):
    """(argv, texte envoye sur l'entree standard). Le code passe par l'ENTREE STANDARD, pas par la ligne de commande, et PowerShell est lance sans
    contournement de strategie (-ExecutionPolicy Bypass inutile pour -Command) : « powershell cache + Bypass + code en argument » est exactement le motif
    que Windows Defender associe aux portes derobees (quarantaine de l'EXE, 2026-12-07)."""
    if kind == "powershell": return ["powershell.exe" if os.name == "nt" else "pwsh", "-NoProfile", "-NonInteractive", "-Command", "-"], code
    if kind == "cmd": return ["cmd.exe", "/d", "/c", code], None                        # cmd ne lit pas un script sur l'entree standard sans invite
    if kind == "sh": return ["/bin/sh", "-s"], code
    if kind == "python":
        py = str(getattr(w, "python", "") or "")                           # meme interpreteur que les taches (runtime)
        if not py or (getattr(sys, "frozen", False) and os.path.normcase(py) == os.path.normcase(sys.executable)): raise RuntimeError("aucun Python de runtime sur ce PC (installer le moteur)")
        return [py, "-"], code
    raise ValueError(f"type de commande inconnu : {kind}")


class RemoteCmd:
    PROGRESS_EVERY_S = 1.0

    def __init__(self, worker, log=print):
        self.w = worker; self.log = log; self.thread = None; self.seen = set(); self.lock = threading.Lock(); self.progress_ok = True

    @property
    def running(self): return bool(self.thread and self.thread.is_alive())

    def start(self, req):
        """req = {id, kind, code, timeout}. Refuse (avec rapport) si non autorise, deja en cours ou deja vu. Appelable depuis deux threads (heartbeat et
        canal instantane) : la verification « deja vu » et le lancement sont atomiques."""
        if not isinstance(req, dict) or not req.get("id"): return False
        with self.lock:
            if req["id"] in self.seen: return False
            self.seen.add(req["id"])
            if not allowed(self.w): refuse = "commandes a distance DESACTIVEES sur ce PC (activer sur le PC : OFSI-Setup remote-commands on)"
            elif self.running: refuse = "une autre commande est en cours"
            elif getattr(self.w, "rt", None) is not None and self.w.rt.running: refuse = "installation du moteur en cours"
            else:
                refuse = None; self.thread = threading.Thread(target=self._run, args=(req,), daemon=True); self.thread.start()
        if refuse: return self._report(req, {"status": "refused", "output": refuse})
        return True

    def _run(self, req):
        kind = req.get("kind", ""); code = str(req.get("code", ""))[:20000]; to = max(1, min(MAX_TIMEOUT, int(req.get("timeout") or 120)))
        self.log(f"commande a distance {req['id']} ({kind}, {len(code)} car., {to} s max) : {code[:200]!r}")
        t0 = time.time(); res = {"status": "error", "output": "", "exit_code": None}
        try:
            argv, inp = _cmd(kind, code, self.w)
            res = self._exec(req, argv, inp, to, t0)
        except Exception as e: res = {"status": "error", "output": f"{type(e).__name__}: {e}"}
        res["seconds"] = round(time.time() - t0, 2); self.log(f"commande a distance {req['id']} : {res['status']} (code {res.get('exit_code')}, {res['seconds']} s)")
        self._report(req, res)

    def _exec(self, req, argv, inp, to, t0):
        """Comme subprocess.run(capture_output, timeout) mais lit la sortie AU FIL DE L'EAU : une sortie partielle est envoyee toutes les ~1 s
        (POST /api/v1/worker/rcmd/progress ; abandonne sans bruit si le coordinateur ne la connait pas). Sortie bornee (64 Kio, fin conservee)."""
        p = subprocess.Popen(argv, cwd=str(self.w.pkg), stdin=subprocess.PIPE if inp is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **hidden_kwargs())
        bufs = {"out": bytearray(), "err": bytearray()}; blk = threading.Lock(); total = {"n": 0}
        def pump(stream, key):
            try:
                for chunk in iter(lambda: stream.read1(8192) if hasattr(stream, "read1") else stream.read(8192), b""):
                    with blk:
                        b = bufs[key]; b += chunk; total["n"] += len(chunk)
                        if len(b) > MAX_OUT: del b[:len(b) - MAX_OUT]
            except (OSError, ValueError): pass
        rd = [threading.Thread(target=pump, args=(p.stdout, "out"), daemon=True), threading.Thread(target=pump, args=(p.stderr, "err"), daemon=True)]
        for t in rd: t.start()
        if inp is not None:
            def feed():
                try: p.stdin.write((inp + "\n").encode("utf-8")); p.stdin.close()
                except (OSError, ValueError): pass
            threading.Thread(target=feed, daemon=True).start()
        def text():
            with blk: out = bytes(bufs["out"]) + (b"\n--- stderr ---\n" + bytes(bufs["err"]) if bufs["err"] else b""); n = total["n"]
            return out[-MAX_OUT:].decode("utf-8", "replace"), n > MAX_OUT
        last_sent = None; last_t = time.time(); timed_out = False
        while True:
            try: p.wait(timeout=0.2); break
            except subprocess.TimeoutExpired: pass
            if time.time() - t0 > to: timed_out = True; p.kill(); p.wait(); break
            if self.progress_ok and time.time() - last_t >= self.PROGRESS_EVERY_S:
                last_t = time.time(); cur = text()[0]
                if cur != last_sent: last_sent = cur; self._progress(req, cur, time.time() - t0)
        end = time.time() + (2 if timed_out else 5)                       # un petit-enfant qui garde la sortie ouverte ne bloque pas le rapport
        for t in rd: t.join(max(0.0, end - time.time()))
        out, trunc = text()
        if timed_out: return {"status": "timeout", "output": out + f"\n[arret : plus de {to} s]"}
        return {"status": "done", "exit_code": p.returncode, "output": out, "truncated": trunc}

    def _progress(self, req, output, seconds):
        try: self.w.client.post("/api/v1/worker/rcmd/progress", {"id": req["id"], "output": output, "seconds": round(seconds, 1)})
        except Exception as e:
            if getattr(e, "code", None) == 404 and "commande inconnue" not in str(e): self.progress_ok = False      # coordinateur sans sortie partielle

    def _report(self, req, res):
        for _ in range(3):
            try: self.w.call(self.w.client.post, "/api/v1/worker/rcmd/result", {"id": req["id"], **res}, retries=1); return False
            except Exception: time.sleep(2)
        return False
