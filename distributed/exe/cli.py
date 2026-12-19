"""Point d'entree commun des EXE : `ofsi-exe <commande>` ou un EXE de produit (OFSI-Connect, -Setup, -Manager, -Worker, -Updater) qui fixe la commande par defaut.
Commandes : connect, setup, status, start, stop, pause, resume, logs, diagnose, export-support, autostart, gui, update, rollback, uninstall, version, supervise, worker-run.
Toutes acceptent --json ; codes de sortie dans core.py ; --dry-run quand une action modifie le systeme."""
import argparse, json, os, pathlib, shutil, sys, time
from distributed.exe import core

PRODUCT_DEFAULT = {"OFSI-Connect": "connect", "OFSI-Setup": "setup", "OFSI-Manager": "gui", "OFSI-Worker": "supervise", "OFSI-Updater": "update"}


def build_parser():
    ap = argparse.ArgumentParser(prog="ofsi", description="OpenFront SI - EXE Windows/Linux (Connect, Setup, Manager, Worker, Updater)")
    ap.add_argument("--home", help="dossier d'installation (defaut : OFSI_HOME, dossier courant s'il contient worker.json, sinon emplacement utilisateur)")
    ap.add_argument("--json", action="store_true", help="sortie JSON stable")
    ap.add_argument("--version", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    def P(name, **kw):
        p = sub.add_parser(name, **kw); p.add_argument("--json", action="store_true", default=argparse.SUPPRESS); p.add_argument("--home", default=argparse.SUPPRESS); return p
    p = P("connect", help="diagnostic reseau/proxy/TLS/auth (lecture seule)")
    p.add_argument("--url"); p.add_argument("--config"); p.add_argument("--proxy", help="proxy explicite autorise, ou 'none' pour l'acces direct"); p.add_argument("--cafile")
    p.add_argument("--token-file", help="fichier contenant un jeton (teste l'authentification, jamais affiche)"); p.add_argument("--timeout", type=float, default=15); p.add_argument("--no-system-proxy", action="store_true")
    p = P("setup", help="verifier/reparer/configurer l'installation")
    p.add_argument("--check", action="store_true"); p.add_argument("--repair", action="store_true"); p.add_argument("--deep", action="store_true", help="sonde aussi PyTorch/CUDA (plus lent)")
    p.add_argument("--url"); p.add_argument("--name"); p.add_argument("--proxy"); p.add_argument("--public-key"); p.add_argument("--runtime-root"); p.add_argument("--token-file")
    p.add_argument("--code", help="code de connexion OFSI1-... (serveur + jeton + cle de signature en une seule chaine) ; remplace --url/--token-file/--public-key")
    p.add_argument("--machine-scope", action="store_true", help="jeton DPAPI portee machine (compte de service)"); p.add_argument("--cpu-only", action="store_true"); p.add_argument("--max-cores", type=int); p.add_argument("--force", action="store_true")
    p.add_argument("--noninteractive", action="store_true"); p.add_argument("--yes", action="store_true", help="consentement explicite (mode non interactif)"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--install-runtime", action="store_true", help="installe le runtime (venv + torch CPU/CUDA + Node + moteur) ; voir aussi la commande `runtime`"); p.add_argument("--bundle", help="bundle hors ligne (Full Setup)"); p.add_argument("--rollback-migration", action="store_true")
    P("status", help="etat du superviseur et du worker")
    p = P("start", help="demarrer le superviseur (arriere-plan visible dans status) ou --foreground"); p.add_argument("--foreground", action="store_true")
    p.add_argument("--autostart", action="store_true", help="lance a l'ouverture de session (cle Run) : jamais de pause, aucune question")
    p = P("stop", help="arret propre (checkpoint)"); p.add_argument("--wait", type=int, default=120); p.add_argument("--force", action="store_true")
    P("pause", help="mettre en pause (checkpoint, la tache repart ailleurs)"); P("resume", help="reprendre")
    p = P("logs", help="journal du worker"); p.add_argument("-n", type=int, default=50); p.add_argument("-f", "--follow", action="store_true")
    P("diagnose", help="diagnostic complet local : setup --check + reseau + etat")
    p = P("export-support", help="ZIP de support expurge"); p.add_argument("--out", default="ofsi-support.zip")
    p = P("autostart", help="mode de demarrage : manual|login|boot|off"); p.add_argument("mode", nargs="?"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--yes", action="store_true")
    p = P("gui", help="interface locale (127.0.0.1)"); p.add_argument("--port", type=int, default=0); p.add_argument("--no-browser", action="store_true"); p.add_argument("--native", action="store_true", help="fenetre native (tkinter) au lieu de la page web")
    p = P("update", help="mise a jour signee, A/B, rollback automatique"); p.add_argument("--manifest"); p.add_argument("--package"); p.add_argument("--public-key")
    p.add_argument("--drain", action="store_true", help="arreter proprement un worker en cours"); p.add_argument("--allow-downgrade", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--url", help="source distante des mises a jour (dossier HTTPS ou file://)"); p.add_argument("--channel", choices=["stable", "beta", "canary"], help="canal (defaut : update_channel de worker.json, sinon stable)")
    p.add_argument("--check", action="store_true", help="verifier seulement : une mise a jour est-elle disponible/autorisee ?")
    P("rollback", help="revenir a la version precedente saine")
    p = P("install", help="installer les EXE (A/B) dans le dossier d'installation"); p.add_argument("--source"); p.add_argument("--dry-run", action="store_true")
    p = P("runtime", help="runtime d'entrainement : install|verify|repair|variant|bundle-build"); p.add_argument("action", choices=["install", "verify", "repair", "variant", "bundle-build", "upgrade", "upgrade-bg"])
    p.add_argument("--variant", help="cpu | cu128 | cu126 | cu121 (defaut : choix automatique selon GPU/pilote)"); p.add_argument("--bundle", help="dossier de bundle hors ligne (Full Setup)"); p.add_argument("--out", help="bundle-build : dossier de sortie")
    p.add_argument("--secret-key-file", help="bundle-build : cle privee Ed25519 (hex) pour signer"); p.add_argument("--python-archive", help="bundle-build : archive Python autonome a inclure (machines sans Python)"); p.add_argument("--allow-unsigned", action="store_true"); p.add_argument("--yes", action="store_true"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--public-key")
    p = P("service", help="service Windows SCM : install|uninstall|start|stop|status|refresh|run"); p.add_argument("action", choices=["install", "uninstall", "start", "stop", "status", "run", "refresh"])
    p.add_argument("--account"); p.add_argument("--password-env"); p.add_argument("--yes", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p = P("profile", help="profil de ressources : eco|balanced|high (Extreme : categorie 04)"); p.add_argument("name", nargs="?", choices=["eco", "balanced", "high"])
    p = P("uninstall", help="retirer demarrage auto et superviseur ; garde les donnees sauf --purge"); p.add_argument("--purge", action="store_true"); p.add_argument("--yes", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p = P("wizard", help="assistant d'installation guide (questions, test de connexion, installation, demarrage)"); p.add_argument("--answers", help="fichier JSON de reponses (sans question)")
    P("version", help="version et protocole")
    p = P("supervise", help="(interne) boucle du superviseur au premier plan"); p.add_argument("--launched-by", default="", help="(interne) mecanisme qui lance (journal des lancements)")
    p = P("journaux", help="journaux sur disque (worker.log, taches, installation, lancements) : desactives par defaut"); p.add_argument("state", nargs="?", choices=["on", "off"])
    p = P("remote-commands", help="autoriser/interdire les commandes a distance du tableau de bord SUR CE PC (local uniquement)"); p.add_argument("state", nargs="?", choices=["on", "off", "never"])
    p = P("diag-launch", help="diagnostic du lancement : compte, session, demarrage auto de ce compte et de la machine, comptes du PC, derniers lancements")
    p = sub.add_parser("worker-run", help="(interne) execute le worker Python embarque"); p.add_argument("rest", nargs=argparse.REMAINDER)
    return ap


def _home(a): return core.Home(a.home) if getattr(a, "home", None) else core.Home(core.default_home())


def main(argv=None, default_cmd=None):
    """Point d'entree des EXE. Apres un double-clic sous Windows, la fenetre ne se ferme JAMAIS sans laisser lire le resultat (meme en cas d'erreur)."""
    rc = core.EXIT_ERROR
    try:
        rc = _main(argv, default_cmd); return rc
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else core.EXIT_ERROR)
        if not isinstance(e.code, int) and e.code: print(e.code)
        return rc
    except BaseException as e:                                                  # dernier filet : afficher l'erreur plutot qu'une fenetre qui disparait
        import traceback; traceback.print_exc(); print(f"Erreur inattendue : {type(e).__name__}: {e}"); return rc
    finally:
        if argv is None and "--autostart" not in sys.argv: core.pause_before_close(rc)          # sans effet sans console propre (service, superviseur detache, terminal deja ouvert)


def _worker_run(rest):
    """Worker embarque. Mise a jour automatique sans toucher l'EXE : si `<dossier>/agent/` contient un agent signe PLUS RECENT (pose par le worker
    depuis une version approuvee, voir worker/agent_update.py), il est charge a la place du code embarque. `--agent-validate <dossier>` : test d'import."""
    from distributed.worker import agent_update as AU
    if rest[:1] == ["--agent-validate"] and len(rest) > 1:
        AU.activate_overlay(rest[1])
        import distributed.worker.worker as w, distributed.worker.runners, distributed.common.protocol      # noqa: F401
        print("AGENT=" + w.AGENT_VERSION); return core.EXIT_OK
    cfg = rest[rest.index("--config") + 1] if "--config" in rest and rest.index("--config") + 1 < len(rest) else "worker.json"
    from distributed.worker import worker as embedded
    ov = AU.overlay_dir(pathlib.Path(cfg).resolve().parent, embedded.AGENT_VERSION)
    if ov is not None: AU.activate_overlay(ov)
    from distributed.worker import worker
    sys.argv = ["worker"] + rest; worker.main(); return core.EXIT_OK


def _not_configured(default_cmd):
    """EXE de service (Worker, Manager) lance sur un PC jamais configure : au lieu d'echouer sur « worker.json manquant », lancer l'assistant."""
    if default_cmd not in ("supervise", "gui") or not (sys.stdin and sys.stdin.isatty()): return False
    try: return not core.Home(core.default_home()).config.exists() and not pathlib.Path("worker.json").exists()
    except Exception: return False


def _configured(home):
    """PC deja installe : configuration avec adresse du serveur ET (identite de machine deja obtenue OU jeton d'enrolement en attente)."""
    cfg = core.read_json(home.config, None) or {}
    if not cfg.get("coordinator"): return False
    st = core.read_json(home.data / "state.json", None) or {}
    return bool(st.get("token") or cfg.get("enroll_token"))


def _runtime_ready(home, cfg):
    """Runtime complet = installation terminee ET tests reels reussis (install.json) dans le dossier configure ou une variante existante."""
    roots = [pathlib.Path(cfg["runtime_root"])] if cfg.get("runtime_root") else []
    roots += sorted((home.root / "runtime").glob("*")) if (home.root / "runtime").is_dir() else []
    for r in roots:
        m = core.read_json(r / "install.json", None) or {}
        if m.get("installed") and (m.get("smoke") or {}).get("ok"): return True
    return False


def _resume_gpu(home, cfg):
    sx = _mod("setupx"); runtime = _mod("runtime")
    rr = str(cfg.get("runtime_root") or "")
    if not rr.replace("\\", "/").rstrip("/").endswith("/cpu"): return                       # deja en GPU (ou runtime unique) : rien a faire
    if sx.gpu_upgrade_running(home): print("  GPU         : installation en cours en arriere-plan (voir logs/installation.log)"); return
    try: v = runtime.choose_variant()["variant"]
    except Exception: return
    if runtime.is_cuda(v):
        r = sx.start_gpu_upgrade(home, v); print(f"  GPU         : reprise de l'installation {v} en arriere-plan" + ("" if r.get("ok") else f" impossible : {r.get('error')}"))


def _already_installed(home):
    """Relance d'OFSI-Setup sur un PC deja configure : aucune question. Demarre le worker s'il ne tourne pas, puis affiche l'etat.
    Reconfigurer reste possible explicitement : `OFSI-Setup wizard`."""
    sup = _mod("supervisor"); cfg = core.read_json(home.config, {}) or {}; st = core.read_json(home.data / "state.json", None) or {}
    print("=" * 64); print(f" OpenFront SI - deja installe sur ce PC (v{core.EXE_VERSION})"); print("=" * 64)
    print(f"  Serveur     : {core.redact_url(cfg.get('coordinator', ''))}")
    print(f"  Nom du PC   : {cfg.get('name') or '?'}")
    print(f"  Machine     : {'enregistree (' + st['worker_id'] + ')' if st.get('worker_id') else 'en cours d enregistrement (premiere connexion)'}")
    ld = None
    try:
        ld = _mod("launchdiag"); idt = ld.identity(); os.environ[ld.HOW_ENV] = "OFSI-Setup (relance par une personne)"
        print(f"  Compte      : {idt['user']} | session {idt['session']} | {'administrateur' if idt['admin'] else 'utilisateur standard'}")
    except Exception: pass
    try:
        if core.installed_copy_outdated(home):                # nouvel EXE : le worker qu'il contient remplace l'ancien (arret propre, copie, redemarrage plus bas)
            was = sup.status(home)["running"]
            if was:
                print("  Mise a jour : arret propre du worker en cours (checkpoint)...", flush=True)
                sup.stop_for_restart(home)    # l'ancien superviseur ne doit pas survivre (il relancerait l'ancien worker)
            core.install_self(home); print("  Mise a jour : worker remplace par cette version" + (" (redemarrage)" if was else ""))
            try:                                                   # le demarrage auto pointe vers l'EXE installe : reinscrit vers le nouvel emplacement
                au0 = _mod("autostart")
                if au0.current(home) in ("login", "boot"): au0.apply(home, au0.current(home), False, True)
            except Exception: pass
    except Exception as e: print(f"  Mise a jour : impossible de remplacer la copie installee ({e})")
    if not _runtime_ready(home, cfg):                       # installation interrompue (runtime incomplet) : on la TERMINE avant de lancer le worker
        print("  Runtime     : incomplet -> reprise de l'installation (Python, PyTorch, Node, moteur ; plusieurs Go, reprenable)...")
        s0 = sup.status(home)
        if s0["running"]: sup.request_stop(home, 120)              # le runtime ne se remplace pas sous un worker qui l utilise (Windows : acces refuse)
        def _ready(r):                                       # CPU pret : le worker demarre tout de suite (le GPU suit)
            if not sup.status(home)["running"]: print("  Worker      : " + ("demarre (CPU)." if sup.start_background(home).get("ok") else "non demarre"))
        def _upgrade(r):                                     # GPU pret et teste : redemarrage du worker sur le nouveau runtime
            sup.stop_for_restart(home); print("  Worker      : " + ("redemarre sur le GPU." if sup.start_background(home).get("ok") else "non redemarre"))
        try:
            r = _mod("setupx").install_runtime(home, on_ready=_ready, on_upgrade=_upgrade, detach_gpu=True)
            print("  Runtime     : " + ("installe (" + str(r.get("variant")) + ")" if r.get("ok") else "ECHEC des tests - " + str(r.get("smoke", {}))[:300]))
        except Exception as e:
            print(f"  Runtime     : ECHEC - {e}\n  Relancez OFSI-Setup pour reprendre ; si l'erreur persiste, envoyez ce message."); return core.EXIT_PREREQ
    else: _resume_gpu(home, cfg)                            # CPU pret mais GPU attendu et absent (fenetre fermee pendant l'etape 2) : reprise en arriere-plan
    s = sup.status(home)
    if s["running"] and s.get("state") == "worker-absent": print(f"  Worker      : NE TOURNE PAS (superviseur actif, worker absent) - {s.get('reason', '')}")
    elif s["running"]: print(f"  Worker      : en marche ({'en pause' if s['paused'] else s['state']})")
    else:
        r = sup.start_background(home)
        print("  Worker      : " + ("demarre a l'instant." if r.get("ok") else "NON demarre - " + str(r.get("error", "?"))))
    au = _mod("autostart")
    try:
        mode = au.current(home)
        if mode == "manual":                                    # garanti : le worker repart tout seul apres un redemarrage du PC
            ap = au.apply(home, "login", False, True); mode = au.current(home) if ap.get("ok") else f"NON active ({ap.get('error')})"
        d = au.describe(home) if hasattr(au, "describe") else {}
        print("  Demarrage auto : " + {"login": "active (a l'ouverture de session)", "boot": "active (au demarrage de Windows, avant session)"}.get(mode, str(mode))
              + (f" - via {d['detail']}" if d.get("via") else ""))
        for pb in d.get("problems", []): print(f"  ATTENTION   : {pb}")
    except Exception as e: print(f"  Demarrage auto : etat inconnu ({e})")
    try:
        if ld is not None:
            sm = ld.summary(home)
            if sm.get("per_user_install") and sm.get("other_accounts"):
                print(f"  ATTENTION   : installation propre a CE compte ; {sm['other_accounts']} autre(s) compte(s) sur ce PC "
                      f"({sm.get('other_accounts_with_ofsi', 0)} avec OFSI lisible) : le worker ne demarre PAS quand ils ouvrent leur session.")
            print("  Diagnostic  : `OFSI-Setup diag-launch` (comptes, sessions, demarrage auto, derniers lancements)")
    except Exception: pass
    print("\nVous pouvez FERMER cette fenetre : le worker tourne en arriere-plan et se pilote depuis le tableau de bord.")
    print("Reconfigurer (autre serveur, autre code) : lancer `OFSI-Setup wizard` dans un terminal.")
    return core.EXIT_OK


def _main(argv=None, default_cmd=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "worker-run":                                  # worker embarque dans l'EXE : ne passe pas par argparse (arguments du worker)
        return _worker_run(argv[1:])
    ap = build_parser()
    commands = set(next(act for act in ap._actions if isinstance(act, argparse._SubParsersAction)).choices)
    if default_cmd == "setup" and not argv and sys.stdin and sys.stdin.isatty():          # double-clic sur OFSI-Setup
        home0 = core.Home(core.default_home())
        if _configured(home0): return _already_installed(home0)                            # deja installe : rien a ressaisir, on verifie que le worker tourne
        default_cmd = "wizard"                                                             # premiere fois : assistant guide
    elif not argv and _not_configured(default_cmd):
        print("Ce PC n'est pas encore configure : lancement de l'assistant d'installation (ou OFSI-Setup).\n"); default_cmd = "wizard"
    if default_cmd and not any(x in commands for x in argv) and not any(x in argv for x in ("-h", "--help", "--version")): argv = [default_cmd] + argv      # EXE de produit : commande par defaut seulement si aucune autre n'est donnee
    a = ap.parse_args(argv)
    if a.version: a.cmd = "version"
    if not a.cmd: ap.print_help(); return core.EXIT_USAGE
    as_json = bool(getattr(a, "json", False))
    try:
        home = _home(a)
        if a.cmd not in ("connect", "version", "worker-run", "service") and core.FROZEN:
            from distributed.exe import updater
            rc = updater.maybe_reexec(home, argv)
            if rc is not None: return rc
        return dispatch(a, home, as_json)
    except KeyboardInterrupt: return 130
    except Exception as e:
        code = getattr(e, "code", None)
        core.emit({"ok": False, "error": str(e), "code": code if isinstance(code, str) else "INTERNAL"}, as_json, f"Erreur : {e}")
        return core.EXIT_VERIFY if isinstance(code, str) and code.startswith("UPD_") else core.EXIT_ERROR


def _mod(name):
    import importlib
    return importlib.import_module("distributed.exe." + name)          # import paresseux : demarrage rapide de chaque EXE (seule la commande demandee charge ses modules)


def _runtime_cfg(home): return core.read_json(home.config, {}) or {}


def dispatch(a, home, as_json):
    c = a.cmd
    if c == "version":
        u = _mod("updater"); core.emit({"tool": "ofsi", "version": core.EXE_VERSION, "protocol": core.PROTOCOL, "platform": u.platform_tag(), "frozen": core.FROZEN}, as_json, f"OpenFront SI exe {core.EXE_VERSION} (protocole {core.PROTOCOL}, {u.platform_tag()})"); return core.EXIT_OK
    if c == "wizard": return _mod("wizard").main((["--home", a.home] if getattr(a, "home", None) else []) + (["--answers", a.answers] if a.answers else []))
    if c == "connect": return _mod("connect").run(a)
    if c == "setup": return _mod("setupx").run(a, home)
    if c == "journaux":
        cfg = core.read_json(home.config, None)
        if cfg is None: core.emit({"ok": False, "error": "worker.json absent"}, as_json, "worker.json absent : installer d'abord."); return core.EXIT_CONFIG
        if a.state:
            cfg["logs"] = a.state == "on"; core.write_json_atomic(home.config, cfg)
            lim = home.data / "limits.json"                     # le reglage du tableau de bord (limits.json) ne doit pas contredire le choix local
            try:
                l = json.loads(lim.read_text(encoding="utf-8")) if lim.exists() else None
                if isinstance(l, dict) and "logs" in l: l["logs"] = cfg["logs"]; lim.write_text(json.dumps(l, indent=1), encoding="utf-8")
            except (OSError, ValueError): pass
            sup = _mod("supervisor")
            if sup.status(home)["running"]: sup.stop_for_restart(home); sup.start_background(home)
        from distributed.common import logpolicy
        on = logpolicy.enabled_home(home.root)
        core.emit({"ok": True, "logs": on}, as_json, ("ACTIVES : " + str(home.data / "worker.log") + ", " + str(home.data / "logs") + ", " + str(home.root / "logs")) if on
                  else "desactives : rien n'est ecrit sur le disque (activer : OFSI-Setup journaux on)"); return core.EXIT_OK
    if c == "remote-commands":
        cfg = core.read_json(home.config, None)
        if cfg is None: core.emit({"ok": False, "error": "worker.json absent"}, as_json, "worker.json absent : installer d'abord."); return core.EXIT_CONFIG
        if a.state:
            cfg["allow_remote_commands"] = {"on": True, "off": False, "never": "never"}[a.state]; core.write_json_atomic(home.config, cfg)
            sup = _mod("supervisor")
            if sup.status(home)["running"]: sup.stop_for_restart(home); sup.start_background(home)          # pris en compte tout de suite (worker relance)
        v = cfg.get("allow_remote_commands"); on = v is True
        core.emit({"ok": True, "allow_remote_commands": v}, as_json, ("ACTIVEES" if on else "INTERDITES (verrou local : jamais activables depuis l'interface)" if v == "never" else "desactivees (activables depuis l'interface avec le code secret du serveur)") + " : commandes a distance sur ce PC"
                  + (" (PowerShell/cmd/Python executes avec les droits de ce compte ; desactiver : OFSI-Setup remote-commands off)" if on else ""))
        return core.EXIT_OK
    if c in ("status", "start", "supervise", "stop", "pause", "resume", "diag-launch"):
        supervisor = _mod("supervisor")
        if c == "status":
            st = supervisor.status(home); core.emit(st, as_json, f"{st['state']}" + (f" (superviseur PID {st['supervisor_pid']}, worker PID {st['worker_pid']})" if st["running"] else "") + (f" - {st['reason']}" if st["reason"] else "")); return core.EXIT_OK
        if c == "start":
            if not home.config.exists(): core.emit({"ok": False, "error": "worker.json absent : lancer `setup --url ... --yes`"}, as_json, "worker.json absent : lancer `setup --url https://... --yes`."); return core.EXIT_CONFIG
            if a.foreground: supervisor.mark_manual_stop(home, False); return supervisor.run_supervisor(home)
            if getattr(a, "autostart", False): os.environ[_mod("launchdiag").HOW_ENV] = "ouverture de session (cle Run du compte)"
            r = supervisor.start_background(home); core.emit(r, as_json, "Superviseur demarre." if r["ok"] else f"Echec : {r['error']}"); return core.EXIT_OK if r["ok"] else (core.EXIT_RUNNING if "deja" in r.get("error", "") else core.EXIT_ERROR)
        if c == "supervise":
            if getattr(a, "launched_by", ""): os.environ[_mod("launchdiag").HOW_ENV] = {"tache": "tache planifiee (ouverture de session / demarrage)", "watchdog": "tache de surveillance (relance automatique)"}.get(a.launched_by, a.launched_by)[:80]
            if getattr(a, "launched_by", "") == "tache": supervisor.mark_manual_stop(home, False)       # demarrage/ouverture de session : nouveau depart
            return supervisor.run_supervisor(home, watchdog=getattr(a, "launched_by", "") == "watchdog")
        if c == "diag-launch":
            ld = _mod("launchdiag"); snap = ld.snapshot(home); core.emit(snap, as_json, ld.render(snap)); return core.EXIT_OK
        if c == "stop":
            r = supervisor.force_stop(home) if a.force else supervisor.request_stop(home, a.wait); core.emit(r, as_json, "Arrete." if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
        r = supervisor.set_pause(home, c == "pause"); core.emit(r, as_json, "En pause (la tache repart d'un checkpoint)." if c == "pause" else "Reprise."); return core.EXIT_OK
    if c == "logs":
        supervisor = _mod("supervisor"); p = home.data / "worker.log"
        for l in supervisor.tail(p, a.n): print(core.redact_url(l))
        if a.follow:
            pos = p.stat().st_size if p.exists() else 0
            try:
                while True:
                    time.sleep(1)
                    if p.exists() and p.stat().st_size > pos:
                        with open(p, "rb") as f: f.seek(pos); data = f.read(); pos += len(data)
                        for l in data.decode("utf-8", "replace").splitlines(): print(core.redact_url(l), flush=True)
                    elif p.exists() and p.stat().st_size < pos: pos = 0
            except KeyboardInterrupt: pass
        return core.EXIT_OK
    if c == "diagnose":
        connect, setupx, supervisor = _mod("connect"), _mod("setupx"), _mod("supervisor"); cfg = _runtime_cfg(home)
        rep = {"setup": setupx.check(home, cfg), "status": supervisor.status(home), "network": connect.diagnose(cfg["coordinator"], cfg.get("proxy", ""), cfg.get("cafile")) if cfg.get("coordinator") else {"ok": False, "diagnostic": connect.explain("NET_URL_INVALID")}}
        rep["ok"] = rep["setup"]["ready"] and rep["network"]["ok"]; core.emit(rep, as_json, setupx.human(rep["setup"]) + ("\n" + connect.human(rep["network"]) if rep["network"].get("routes") is not None else "")); return core.EXIT_OK if rep["ok"] else core.EXIT_PREREQ
    if c == "export-support": r = _mod("manager").export_support(home, a.out); core.emit(r, as_json, f"Support : {r['path']}"); return core.EXIT_OK
    if c == "autostart":
        autostart = _mod("autostart")
        if not a.mode: m = autostart.current(home); core.emit({"mode": m}, as_json, f"Mode : {m}"); return core.EXIT_OK
        r = autostart.apply(home, a.mode, a.dry_run, a.yes); core.emit(r, as_json, "OK" if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
    if c == "gui":
        if a.native: return _mod("nativegui").run(home)
        _mod("manager").serve(home, a.port, not a.no_browser); return core.EXIT_OK
    if c == "update":
        updater = _mod("updater"); cfg = _runtime_cfg(home)
        if a.url:
            remote = _mod("remote"); ch = a.channel or cfg.get("update_channel", "stable"); pk = a.public_key or cfg.get("public_key", "")
            if a.check: d = remote.fetch_index(home, a.url, ch, pk, cfg); d.pop("index", None); core.emit({"ok": True, **d}, as_json, f"{d['action']} : {d.get('reason') or d.get('version')}"); return core.EXIT_OK
            r = remote.apply(home, a.url, ch, pk, cfg, a.drain, a.dry_run); core.emit(r, as_json, (f"Mise a jour -> {r.get('to') or r.get('version')}" if r.get("action") != "none" and "reason" not in r else f"Rien a faire : {r.get('reason')}")); return core.EXIT_OK
        if not (a.manifest and a.package): core.emit({"ok": False, "error": "--url, ou --manifest et --package, requis"}, as_json, "--url, ou --manifest et --package, requis"); return core.EXIT_USAGE
        r = updater.update(home, a.manifest, a.package, a.public_key, a.drain, a.allow_downgrade, a.dry_run); core.emit(r, as_json, f"Mise a jour {r['from']} -> {r['to']}" + (" (simulation)" if r.get("dry_run") else " : active")); return core.EXIT_OK
    if c == "rollback": r = _mod("updater").rollback(home); core.emit(r, as_json, f"Version courante : {r['current']}"); return core.EXIT_OK
    if c == "install":
        if a.dry_run: core.emit({"ok": True, "dry_run": True, "target": str(home.root)}, as_json, f"[dry-run] installerait dans {home.root}"); return core.EXIT_OK
        r = _mod("updater").bootstrap_install(home, a.source); core.emit(r, as_json, f"Installe {r['version']} dans {home.root} (lanceurs : {r['bin']})"); return core.EXIT_OK
    if c == "runtime": return _runtime_cmd(a, home, as_json)
    if c == "service": return _service_cmd(a, home, as_json)
    if c == "profile":
        cfg = _runtime_cfg(home)
        if not a.name: n = cfg.get("profile", "balanced"); core.emit({"profile": n}, as_json, f"Profil : {n}"); return core.EXIT_OK
        if not home.config.exists(): core.emit({"ok": False, "error": "worker.json absent"}, as_json, "worker.json absent."); return core.EXIT_CONFIG
        _mod("setupx").backup_config(home, "pre-profile"); cfg["profile"] = a.name; core.write_json_atomic(home.config, cfg)
        core.emit({"ok": True, "profile": a.name, "restart_needed": _mod("supervisor").status(home)["running"]}, as_json, f"Profil {a.name} (pris en compte au prochain demarrage du worker)."); return core.EXIT_OK
    if c == "uninstall":
        supervisor, autostart = _mod("supervisor"), _mod("autostart")
        if supervisor.status(home)["running"] and not a.dry_run:
            r = supervisor.request_stop(home, 120)
            if not r["ok"]: core.emit(r, as_json, r["error"]); return core.EXIT_ERROR
        steps = [("autostart", autostart.apply(home, "off", a.dry_run))]
        if core.IS_WINDOWS: steps.append(("service", _mod("winservice").uninstall(a.dry_run, home)))
        if a.purge:
            if not (a.yes or a.dry_run): core.emit({"ok": False, "error": "--purge supprime checkpoints et identite : ajouter --yes"}, as_json, "--purge exige --yes."); return core.EXIT_USAGE
            if not a.dry_run: shutil.rmtree(home.root, ignore_errors=True)
            steps.append(("purge", {"ok": True, "removed": str(home.root), "dry_run": a.dry_run}))
        core.emit({"ok": True, "steps": steps, "data_kept": not a.purge}, as_json, "Desinstalle." + ("" if a.purge else f" Donnees conservees : {home.root}")); return core.EXIT_OK
    return core.EXIT_USAGE


def _runtime_cmd(a, home, as_json):
    runtime = _mod("runtime"); cfg = _runtime_cfg(home)
    if a.action == "upgrade":                                   # processus DETACHE lance par l'installation : runtime GPU puis bascule du worker
        if not a.variant: core.emit({"ok": False, "error": "--variant requis"}, as_json, "--variant requis"); return core.EXIT_USAGE
        r = _mod("setupx").gpu_upgrade(home, a.variant); return core.EXIT_OK if r.get("ok") else core.EXIT_PREREQ
    if a.action == "upgrade-bg":                                # lance par la surveillance GPU du worker : installation GPU detachee, puis retour immediat
        if not a.variant: core.emit({"ok": False, "error": "--variant requis"}, as_json, "--variant requis"); return core.EXIT_USAGE
        r = _mod("setupx").start_gpu_upgrade(home, a.variant); core.emit(r, as_json, f"Installation GPU {a.variant} : " + ("lancee en arriere-plan" if r.get("ok") else str(r.get("error"))))
        return core.EXIT_OK if r.get("ok") else core.EXIT_PREREQ
    if a.action == "variant":
        v = runtime.choose_variant(None, a.variant); core.emit(v, as_json, f"Variante : {v['variant']} ({v['reason']})"); return core.EXIT_OK
    if a.action == "bundle-build":
        if not a.out: core.emit({"ok": False, "error": "--out requis"}, as_json, "--out requis"); return core.EXIT_USAGE
        sk = open(a.secret_key_file).read().strip() if a.secret_key_file else None
        m = runtime.build_bundle(a.out, (a.variant or "cpu"), secret_hex=sk, proxy=cfg.get("proxy", ""), python_archive=a.python_archive, log=(lambda *x: print(*x, file=sys.stderr)))
        core.emit({"ok": True, "files": len(m["files"]), "signed": bool(m.get("signature")), "variant": m["variant"]}, as_json, f"Bundle {m['variant']} : {len(m['files'])} fichiers" + (" signe" if m.get("signature") else " NON signe")); return core.EXIT_OK
    variant = (a.variant or runtime.choose_variant(log=lambda m: print(m, flush=True))["variant"]) if a.action in ("install",) else (a.variant or _detect_installed_variant(home))
    if not variant: core.emit({"ok": False, "error": "aucun runtime installe : `runtime install`"}, as_json, "Aucun runtime installe : `runtime install`."); return core.EXIT_PREREQ
    ins = runtime.Installer(home, variant, cfg, a.bundle, log=(lambda *x: print(*x, file=sys.stderr)), allow_unsigned=a.allow_unsigned, public_key=a.public_key or "")
    if a.action == "verify": r = ins.verify(); core.emit(r, as_json, "Runtime sain." if r["ok"] else "Etapes defectueuses : " + ", ".join(r["failed_steps"])); return core.EXIT_OK if r["ok"] else core.EXIT_PREREQ
    if a.dry_run: core.emit({"ok": True, "dry_run": True, "variant": variant, "root": str(ins.p.root), "offline": bool(a.bundle), "steps": runtime.STEPS}, as_json, f"[dry-run] installerait {variant} dans {ins.p.root}"); return core.EXIT_OK
    if a.bundle and a.action != "verify": ins.verify_bundle()
    r = ins.repair() if a.action == "repair" else ins.install()
    if r["ok"]:
        cfg = _runtime_cfg(home)
        if cfg: cfg["runtime_root"] = str(ins.p.root); core.write_json_atomic(home.config, cfg)          # le worker utilise ce runtime
    core.emit(r, as_json, ("Runtime pret : " + str(ins.p.root)) if r["ok"] else "Runtime installe mais des tests ont echoue : " + json.dumps([c for c in r["smoke"]["checks"] if not c["ok"]])); return core.EXIT_OK if r["ok"] else core.EXIT_PREREQ


def _detect_installed_variant(home):
    root = home.root / "runtime"
    if root.is_dir():
        for d in sorted(root.iterdir()):
            if (d / "install.json").exists(): return d.name
    return None


def _service_cmd(a, home, as_json):
    ws = _mod("winservice")
    if a.action == "run": return ws.run_service(home)
    if a.action == "install": r = ws.install(home, a.account, a.password_env, a.dry_run, a.yes); core.emit(r, as_json, "Service installe." if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
    if a.action == "uninstall": r = ws.uninstall(a.dry_run, home); core.emit(r, as_json, "Service desinstalle."); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
    if a.action == "refresh": r = ws.refresh(home); core.emit(r, as_json, "Service renouvele." if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
    if a.action == "status": s = ws.state(); core.emit({"service": ws.SERVICE_NAME, "state": s}, as_json, f"{ws.SERVICE_NAME} : {s or 'non installe'}"); return core.EXIT_OK
    r = ws.start() if a.action == "start" else ws.stop(); core.emit(r, as_json, "OK" if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
