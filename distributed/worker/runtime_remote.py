"""Installation / reparation du runtime demandee DEPUIS LE TABLEAU DE BORD (commande `runtime_install`, voir coordinator/ext_runtime.py) et statut systeme reel.

- Refus si une tache tourne (mettre la machine en pause d'abord : la tache est remise en file avec son checkpoint).
- Pendant l'installation le worker est « en installation » : il ne prend AUCUNE tache (locally_paused) mais continue ses heartbeats (commandes, pause).
- L'installation (distributed/exe/runtime.Installer, dossier = dossier du worker) tourne dans un THREAD ; chaque ligne (etapes, lignes pip
  Collecting/Downloading, « toujours en cours ») est expurgee puis envoyee PAR LOTS (toutes les ~3 s, <= 100 lignes) au coordinateur.
- Fin : resultat (ok, variante, test reel detaille, erreur + fin de sortie) ; succes -> worker.json (runtime_root) mis a jour puis redemarrage propre
  (sans marqueur STOPPED : le lanceur / superviseur relance le worker, qui utilise alors le nouveau runtime)."""
import collections, json, os, pathlib, platform, sys, threading, time, traceback

from distributed.worker import diagnostics as DG, deploy as DEP

FLUSH_S = 3.0; BATCH = 100; KEEP_TAIL = 60; SYSTEM_EVERY_S = 300


def redact(line, pkg=None):
    s = str(line)
    if pkg and len(str(pkg)) > 3: s = s.replace(str(pkg), "<dossier>")
    return DG.redact(s, None, 300)


def _installed_meta(runtime_root, pkg):
    """install.json du runtime configure, sinon du runtime installe le plus recent dans <dossier>/runtime/*."""
    cands = []
    if runtime_root: cands.append(pathlib.Path(runtime_root) / "install.json")
    rt = pathlib.Path(pkg) / "runtime"
    if rt.is_dir(): cands += sorted(rt.glob("*/install.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for c in cands:
        try:
            m = json.loads(c.read_text(encoding="utf-8"))
            if isinstance(m, dict): return m, c.parent
        except (OSError, ValueError): continue
    return None, None


def system_report(w):
    """Bloc `system` : ce que la machine constate REELLEMENT (rien n'est devine ; inconnu = champ vide)."""
    hw = w.hw or {}; meta, root = _installed_meta(w.runtime, w.pkg)
    sm = (meta or {}).get("smoke") or {}
    rt = {"present": bool(meta) or bool(hw.get("torch")), "variant": (meta or {}).get("variant", ""), "torch": hw.get("torch_version", ""), "cuda": bool(hw.get("cuda")),
          "smoke_ok": sm.get("ok") if isinstance(sm.get("ok"), bool) else None, "installed": (meta or {}).get("installed", ""), "node": (meta or {}).get("node", ""),
          "smoke": [{"name": c.get("name"), "ok": bool(c.get("ok"))} for c in sm.get("checks", [])[:8] if isinstance(c, dict)],
          "configured": bool(w.runtime) and root is not None and str(root.resolve()) == str(pathlib.Path(w.runtime).resolve())}
    try: dep = DEP.collect(w.base)
    except Exception: dep = {}
    exe = dep.get("exe_version", "")
    if not exe:
        try:
            from distributed.exe import core; exe = core.EXE_VERSION if getattr(core, "FROZEN", False) else ""
        except Exception: exe = ""
    return {"runtime": rt, "engine": {"ok": bool(hw.get("engine")), "error": redact(hw.get("engine_error", ""), w.pkg)},
            "gpus": [{"name": g.get("name", ""), "driver": g.get("driver", ""), "vram_gb": g.get("vram_gb")} for g in hw.get("gpus", [])[:4]],
            "gpu_watch": dict(getattr(getattr(w, "gw", None), "status", None) or {}),
            "autostart": w.check_autostart(), "launch": dep.get("mode", "inconnu"), "agent": getattr(w, "AGENT", ""), "exe": exe,
            "os": f"{platform.system()} {platform.release()}", "python": hw.get("python", ""), "launch_info": _launch_info(w), "profile": _profile(w),
            "remote_commands": (getattr(w, "cfg", {}) or {}).get("allow_remote_commands") is True,
            "remote_commands_locked": (getattr(w, "cfg", {}) or {}).get("allow_remote_commands") == "never"}


def _profile(w):
    """Profil EFFECTIF (apres garde-fous) : ce que le PC fait reellement, pour le tableau de bord."""
    try:
        e = w.effective(); lim = w.limits()
        return {"requested": e.get("requested"), "profile": e.get("profile"), "cores": e.get("cores"), "max_ram_gb": e.get("max_ram_gb"), "use_gpu": e.get("use_gpu"),
                "reduced": bool(e.get("reduced")), "reasons": [str(x)[:120] for x in (e.get("reasons") or [])[:4]], "slots": int(lim.get("slots") or 1)}
    except Exception: return {}


def _launch_info(w):
    """Installation EXE : compte, session, dernier lancement et mecanismes de demarrage (distributed.exe.launchdiag.summary) ; {} sinon."""
    try:
        from distributed.worker import agent_update as AU
        if not AU.exe_install(w.pkg): return {}
        from distributed.exe import core, launchdiag
        return launchdiag.summary(core.Home(w.pkg))
    except Exception as e: return {"error": f"{type(e).__name__}"}


class RemoteInstall:
    """Etat de l'installation distante d'UN worker. `factory(home, variant, cfg, log)` -> objet Installer (injectable en test)."""
    def __init__(self, worker, factory=None, chooser=None, logf=print):
        self.w = worker; self.out = logf; self.factory = factory; self.chooser = chooser; self.thread = None; self.seen = []; self.job = None
        self.buf = []; self.tail = collections.deque(maxlen=KEEP_TAIL); self.lock = threading.Lock(); self.last_system = 0.0

    @property
    def running(self): return bool(self.thread and self.thread.is_alive())

    def _post(self, path, body, retries=2):
        try: return self.w.call(self.w.client.post, path, body, retries=retries)
        except Exception as e: self.out(f"installation du runtime : envoi {path.rsplit('/', 1)[-1]} en echec ({type(e).__name__})"); return None

    def start(self, req):
        """Commande `runtime_install` {job, variant, repair}. Retourne True si l'installation demarre."""
        if not isinstance(req, dict): return False
        jid = str(req.get("job") or "")
        if not jid.startswith("rt_") or jid in self.seen or self.running: return False
        self.seen = (self.seen + [jid])[-50:]
        if self.w.busy() or self.w.active:
            self._post("/api/v1/worker/runtime/progress", {"job": jid, "state": "refused", "reason": "une tache tourne sur cette machine : la mettre en pause (la tache est remise en file avec son checkpoint) puis relancer"})
            self.out("installation du runtime refusee : une tache tourne"); return False
        v = req.get("variant")
        self.job = {"job": jid, "variant": v if isinstance(v, str) and v else None, "repair": bool(req.get("repair"))}
        self.buf = []; self.tail.clear()
        self.thread = threading.Thread(target=self._main, daemon=True, name="runtime-install"); self.thread.start(); return True

    # ------------------------------------------------------------------ journal par lots
    def log(self, *a):
        line = redact(" ".join(str(x) for x in a), self.w.pkg).rstrip()
        if not line: return
        with self.lock: self.buf.append(line); self.tail.append(line)
        self.out("[runtime] " + line)

    def _flush(self, step=None, variant=None):
        with self.lock: lines, self.buf = self.buf[:BATCH], self.buf[BATCH:]
        if not lines and step is None: return
        body = {"job": self.job["job"], "lines": lines}
        if step: body["step"] = step
        if variant: body["variant"] = variant
        if self._post("/api/v1/worker/runtime/progress", body) is None:
            with self.lock: self.buf = (lines + self.buf)[-1000:]          # renvoye au lot suivant (borne)

    def _pump(self, done):
        while not done.wait(FLUSH_S): self._flush()

    # ------------------------------------------------------------------ installation
    def _home(self):
        from distributed.exe import core
        return core.Home(self.w.pkg)

    def _main(self):
        j = self.job; done = threading.Event(); res = {"job": j["job"], "ok": False}; ins = None
        pump = threading.Thread(target=self._pump, args=(done,), daemon=True); pump.start()
        try:
            self.log(("reparation" if j["repair"] else "installation") + " du runtime demandee depuis le tableau de bord")
            if self.factory is None:
                try: from distributed.exe import runtime as R
                except ImportError as e: raise RuntimeError(f"module d'installation absent de ce paquet worker ({e}) : utiliser OFSI-Setup sur la machine")
                factory = lambda home, variant, cfg, log: R.Installer(home, variant, cfg, proxy=cfg.get("proxy", "") if cfg.get("proxy") != "none" else "", log=log)
                chooser = self.chooser or (lambda proxy="": R.choose_variant(log=self.log, proxy=proxy))
            else: factory, chooser = self.factory, self.chooser or (lambda proxy="": {"variant": "cpu", "reason": "test"})
            home = self._home(); cfgp = pathlib.Path(self.w.pkg) / "worker.json"
            try: cfg = json.loads(cfgp.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError): cfg = {}
            run_cfg = dict(cfg)                                          # proxy de l'installation : jamais ecrit dans worker.json (choix du proprietaire)
            if self.factory is None:
                try:
                    from distributed.exe import setupx
                    cur = getattr(getattr(self.w, "client", None), "proxy", "") or ""      # proxy qui fonctionne deja pour joindre le coordinateur
                    run_cfg = setupx.download_proxy(run_cfg, self.log, extra=(cur, (getattr(self.w, "state", {}) or {}).get("proxy", "")))
                except Exception as e: self.log(f"test du reseau impossible ({type(e).__name__}: {e}) : installation sans proxy force")
            variant = j["variant"]
            if not variant:
                try: ch = chooser(run_cfg.get("proxy", "") if run_cfg.get("proxy") != "none" else "")
                except TypeError: ch = chooser()                         # selecteur de test sans argument
                variant = ch["variant"]; self.log(f"variante choisie : {variant} ({ch.get('reason', '')})")
                res["reason"] = str(ch.get("reason", ""))[:300]
            res["variant"] = variant; self._flush(variant=variant)
            ins = factory(home, variant, run_cfg, self.log)
            if j["repair"] and getattr(ins, "meta", None): r = ins.repair()
            else: r = ins.install(force=j["repair"])
            res.update(ok=bool(r.get("ok")), smoke=r.get("smoke") or (r.get("verify") or {}), steps=r.get("steps", []))
            if res["ok"] and variant == "cpu" and j["variant"] != "cpu" and (self.w.hw or {}).get("gpus"):      # repli CPU sur un PC avec GPU NVIDIA : pas un succes complet
                g = self.w.hw["gpus"][0]
                res["warning"] = (f"GPU {g.get('name', 'NVIDIA')} (pilote {g.get('driver', '?')}) present mais PyTorch installe en CPU : {res.get('reason') or 'raison inconnue'}")[:600]
                self.log("ATTENTION : " + res["warning"])
            if r.get("repaired") is not None: self.log("etapes refaites : " + (", ".join(r["repaired"]) or "aucune (runtime sain)"))
            if not res["ok"]:
                bad = [c for c in (res["smoke"] or {}).get("checks", []) if not c.get("ok")]
                res["error"] = "test reel en echec : " + "; ".join(f"{c.get('name')} : {redact(c.get('detail', ''), self.w.pkg)}" for c in bad)[:1200] if bad else "installation incomplete"
            else:
                root = str(getattr(ins, "p").root) if hasattr(ins, "p") else r.get("root", "")
                if root and cfgp.exists():
                    cfg["runtime_root"] = root; tmp = cfgp.with_suffix(".tmp"); tmp.write_text(json.dumps(cfg, indent=1), encoding="utf-8"); os.replace(tmp, cfgp)
                    self.log("worker.json mis a jour (runtime_root) : redemarrage du worker pour utiliser le nouveau runtime")
                res["restart"] = True
        except Exception as e:
            self.log(f"ECHEC : {type(e).__name__}: {e}"); res["error"] = redact(f"{type(e).__name__}: {e}", self.w.pkg)[:1500]
            if os.environ.get("OFSI_DEBUG"): self.out(traceback.format_exc())
        finally:
            done.set(); pump.join(5)
            while self.buf: n = len(self.buf); self._flush(); (len(self.buf) >= n) and self.buf.clear()
            res["tail"] = list(self.tail)[-40:]
            try: res["system"] = system_report(self.w)
            except Exception: pass
            self._post("/api/v1/worker/runtime/result", res, retries=3)
            self.out(f"installation du runtime terminee : {'OK' if res['ok'] else 'ECHEC'} ({res.get('variant', '?')})")
            if res.get("restart"): self.w.restarting = True; self.w.stop_evt.set()

    # ------------------------------------------------------------------ statut systeme periodique
    def maybe_report(self, force=False):
        """Statut systeme toutes les ~5 min (thread court a part : jamais de blocage de la boucle). Coordinateur ancien : 404 ignore."""
        if not force and time.time() - self.last_system < SYSTEM_EVERY_S: return
        self.last_system = time.time()
        def go():
            try: self.w.call(self.w.client.post, "/api/v1/worker/runtime/system", {"system": system_report(self.w)}, retries=0)
            except Exception: pass
        threading.Thread(target=go, daemon=True, name="system-report").start()
