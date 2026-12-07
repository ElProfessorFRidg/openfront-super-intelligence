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
    def __init__(self, worker, log=print):
        self.w = worker; self.log = log; self.thread = None; self.seen = set()

    @property
    def running(self): return bool(self.thread and self.thread.is_alive())

    def start(self, req):
        """req = {id, kind, code, timeout}. Refuse (avec rapport) si non autorise, deja en cours ou deja vu."""
        if not isinstance(req, dict) or not req.get("id") or req["id"] in self.seen: return False
        self.seen.add(req["id"])
        if not allowed(self.w): return self._report(req, {"status": "refused", "output": "commandes a distance DESACTIVEES sur ce PC (activer sur le PC : OFSI-Setup remote-commands on)"})
        if self.running: return self._report(req, {"status": "refused", "output": "une autre commande est en cours"})
        if getattr(self.w, "rt", None) is not None and self.w.rt.running: return self._report(req, {"status": "refused", "output": "installation du moteur en cours"})
        self.thread = threading.Thread(target=self._run, args=(req,), daemon=True); self.thread.start(); return True

    def _run(self, req):
        kind = req.get("kind", ""); code = str(req.get("code", ""))[:20000]; to = max(1, min(MAX_TIMEOUT, int(req.get("timeout") or 120)))
        self.log(f"commande a distance {req['id']} ({kind}, {len(code)} car., {to} s max) : {code[:200]!r}")
        t0 = time.time(); res = {"status": "error", "output": "", "exit_code": None}
        try:
            argv, inp = _cmd(kind, code, self.w)
            p = subprocess.run(argv, capture_output=True, timeout=to, cwd=str(self.w.pkg), **({"input": (inp + "\n").encode("utf-8")} if inp is not None else {"stdin": subprocess.DEVNULL}), **hidden_kwargs())
            out = (p.stdout or b"") + (b"\n--- stderr ---\n" + p.stderr if p.stderr else b"")
            res = {"status": "done", "exit_code": p.returncode, "output": out[-MAX_OUT:].decode("utf-8", "replace") if len(out) > MAX_OUT else out.decode("utf-8", "replace"), "truncated": len(out) > MAX_OUT}
        except subprocess.TimeoutExpired as e:
            res = {"status": "timeout", "output": ((e.stdout or b"")[-MAX_OUT:]).decode("utf-8", "replace") + f"\n[arret : plus de {to} s]"}
        except Exception as e: res = {"status": "error", "output": f"{type(e).__name__}: {e}"}
        res["seconds"] = round(time.time() - t0, 2); self.log(f"commande a distance {req['id']} : {res['status']} (code {res.get('exit_code')}, {res['seconds']} s)")
        self._report(req, res)

    def _report(self, req, res):
        for _ in range(3):
            try: self.w.call(self.w.client.post, "/api/v1/worker/rcmd/result", {"id": req["id"], **res}, retries=1); return False
            except Exception: time.sleep(2)
        return False
