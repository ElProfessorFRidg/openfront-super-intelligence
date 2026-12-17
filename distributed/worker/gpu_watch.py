"""Surveillance GPU du worker : un PC installe en CPU parce que son GPU NVIDIA etait eteint / en veille / sans pilote au moment de l'installation
(portable hybride, demarrage avant l'ouverture de session, pilote installe plus tard, GPU externe branche ensuite) passe TOUT SEUL sur le GPU.

Toutes les CHECK_S secondes (premiere verification FIRST_S apres le demarrage), dans un thread a part (jamais de blocage de la boucle de taches) :
- runtime CPU + GPU NVIDIA maintenant joignable + variante CUDA publiee pour le pilote -> installation de la variante CUDA en ARRIERE-PLAN
  (`OFSI-Setup runtime upgrade-bg`, processus detache : le worker continue de calculer en CPU pendant le telechargement de plusieurs Go) ; si le
  test GPU reel reussit, le worker est redemarre proprement (checkpoint) sur le GPU, sinon il reste en CPU.
- runtime CUDA deja installe mais PyTorch ne voyait pas le GPU au demarrage (GPU eteint a ce moment-la) et le GPU repond maintenant -> redemarrage
  propre du worker ENTRE deux taches pour qu'il l'utilise.
Garde-fous : limits.use_gpu=false respecte ; une installation a la fois ; apres un essai, pas de nouvel essai avant RETRY_S ; au plus MAX_TRIES
essais pour un meme pilote (un nouveau pilote remet le compteur a zero) ; OFSI_GPU_WATCH=0 desactive. Etat : <dossier du worker>/gpu_watch.json."""
import json, os, pathlib, subprocess, sys, threading, time

from distributed.worker import hw as HW

FIRST_S = 90; CHECK_S = 600; RETRY_S = 6 * 3600; MAX_TRIES = 3; RESTART_MIN_S = 3600


def _variant_of(root):
    r = str(root or "").replace("\\", "/").rstrip("/")
    return r.rsplit("/", 1)[-1] if "/runtime/" in r else ""


class GpuWatch:
    def __init__(self, worker, logf=print, now=time.time, launcher=None, chooser=None, state_fn=None):
        self.w = worker; self.log = logf; self.now = now; self.launcher = launcher; self.chooser = chooser; self.state_fn = state_fn
        self.f = pathlib.Path(worker.base) / "gpu_watch.json"; self.t0 = now(); self.last = None; self.thread = None; self.status = {}

    # ------------------------------------------------------------------ etat persistant
    def load(self):
        try: d = json.loads(self.f.read_text(encoding="utf-8")); return d if isinstance(d, dict) else {}
        except (OSError, ValueError): return {}

    def save(self, d):
        try: tmp = self.f.with_suffix(".tmp"); tmp.write_text(json.dumps(d), encoding="utf-8"); os.replace(tmp, self.f)
        except OSError: pass

    def enabled(self):
        if os.environ.get("OFSI_GPU_WATCH", "") == "0": return False
        try: lim = self.w.limits()
        except Exception: lim = {}
        if lim.get("use_gpu") is False or (self.w.cfg.get("limits") or {}).get("use_gpu") is False: return False
        if os.environ.get("OFSI_GPU_WATCH") == "1": return True
        try:
            from distributed.worker import agent_update as AU
            return bool(AU.exe_install(self.w.pkg))                   # installation OFSI-Setup (le paquet portable historique n'a pas l'installeur)
        except Exception: return False

    # ------------------------------------------------------------------ boucle
    def start(self):
        if self.thread: return
        def loop():
            while not self.w.stop_evt.wait(30):
                try: self.tick()
                except Exception as e: self.log(f"surveillance GPU : {type(e).__name__}: {e}")
        self.thread = threading.Thread(target=loop, daemon=True, name="gpu-watch"); self.thread.start()

    def due(self):
        t = self.now()
        if self.last is None: return t - self.t0 >= FIRST_S
        return t - self.last >= CHECK_S

    def tick(self, force=False):
        if not force and not self.due(): return None
        self.last = self.now()
        if not self.enabled(): return None
        return self.check()

    def check(self):
        st = (self.state_fn or (lambda: HW.gpu_state(retries=1)))()
        prev = self.status.get("state"); self.status = {"state": st.get("state"), "message": st.get("message", ""), "t": int(self.now())}
        if st.get("state") != prev and st.get("state") != "absent": self.log(f"surveillance GPU : {st.get('message')}")
        if st.get("state") != "ok": return {"action": "none", "state": st.get("state")}
        variant = _variant_of(self.w.runtime)
        if self.w.hw.get("cuda"): return {"action": "none", "state": "ok", "why": "GPU deja utilise"}
        if variant and variant != "cpu":                                 # runtime CUDA, GPU invisible au demarrage, joignable maintenant
            d = self.load()
            if d.get("restart_t") is not None and self.now() - d["restart_t"] < RESTART_MIN_S: return {"action": "none", "why": "redemarrage recent"}
            if self.w.busy() or getattr(self.w, "active", None) or self.w.rt.running: return {"action": "wait", "why": "tache en cours"}
            d["restart_t"] = self.now(); self.save(d)
            self.log("surveillance GPU : le GPU repond maintenant (il etait eteint / en veille au demarrage) : redemarrage du worker pour l'utiliser")
            self.w.restarting = True; self.w.stop_evt.set(); return {"action": "restart"}
        return self.upgrade(st)

    def upgrade(self, st):
        from distributed.exe import core, runtime as R, setupx
        home = core.Home(self.w.pkg)
        if setupx.gpu_upgrade_running(home): return {"action": "none", "why": "installation GPU deja en cours"}
        if self.w.rt.running: return {"action": "none", "why": "installation du runtime en cours"}
        drv = ",".join(sorted({str(g.get("driver", "")) for g in st.get("gpus", [])}))
        d = self.load()
        if d.get("driver") != drv: d = {**d, "driver": drv, "tries": 0}
        if d.get("tries", 0) >= MAX_TRIES: return {"action": "none", "why": f"{MAX_TRIES} essais en echec avec le pilote {drv} (nouveau pilote = nouvel essai)"}
        if d.get("try_t") is not None and self.now() - d["try_t"] < RETRY_S: return {"action": "none", "why": "essai recent"}
        proxy = ""
        try:
            cfg = core.read_json(home.config, {}) or {}; proxy = cfg.get("proxy", "") if cfg.get("proxy") != "none" else ""
            proxy = proxy or getattr(getattr(self.w, "client", None), "proxy", "") or ""
        except Exception: pass
        ch = (self.chooser or (lambda: R.choose_variant(gpus=R.nvidia_gpus(retries=1), proxy=proxy)))()
        if not R.is_cuda(ch["variant"]):
            self.log(f"surveillance GPU : GPU detecte mais pas de version CUDA utilisable ({ch.get('reason')}) : le PC reste en CPU"); d["try_t"] = self.now(); self.save(d)
            return {"action": "none", "why": ch.get("reason")}
        d.update(try_t=self.now(), tries=d.get("tries", 0) + 1, variant=ch["variant"]); self.save(d)
        self.log(f"surveillance GPU : GPU NVIDIA detecte ({st.get('message')}) alors que ce PC tourne en CPU : installation automatique de PyTorch {ch['variant']} "
                 f"en arriere-plan (essai {d['tries']}/{MAX_TRIES}) ; le calcul continue en CPU, bascule automatique sur le GPU a la fin")
        r = (self.launcher or self._launch)(home, ch["variant"])
        if not r.get("ok"): self.log(f"surveillance GPU : lancement de l'installation GPU impossible : {r.get('error')}")
        return {"action": "upgrade", "variant": ch["variant"], **r}

    def _launch(self, home, variant):
        """Passe par un processus INTERMEDIAIRE (`runtime upgrade-bg`, qui lance l'installation detachee puis se termine) : l'installation n'est pas
        une descendante du worker, donc l'arret force de l'arbre du worker (taskkill /T) lors de la bascule ne la tue pas."""
        from distributed.exe import core
        base = [core.self_exe(home)] if core.FROZEN else [sys.executable, "-X", "utf8", "-m", "distributed.exe"]
        from distributed.common.protocol import hidden_kwargs
        env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1", "PYTHONUNBUFFERED": "1"}
        try:
            r = subprocess.run(base + ["--home", str(home.root), "runtime", "upgrade-bg", "--variant", variant], capture_output=True, text=True, errors="replace",
                               timeout=120, stdin=subprocess.DEVNULL, env=env, cwd=str(home.root), **hidden_kwargs())
        except (OSError, subprocess.SubprocessError) as e: return {"ok": False, "error": f"{type(e).__name__}: {e}"}
        if r.returncode == 0: return {"ok": True}
        if "invalid choice" in (r.stderr or ""):                          # EXE plus ancien que l'agent : lancement direct (detache)
            from distributed.exe import setupx
            return setupx.start_gpu_upgrade(home, variant)
        return {"ok": False, "error": ((r.stderr or r.stdout or "").strip().splitlines() or [f"code {r.returncode}"])[-1][:300]}
