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
    p.add_argument("--cpu-only", action="store_true"); p.add_argument("--max-cores", type=int); p.add_argument("--force", action="store_true")
    p.add_argument("--noninteractive", action="store_true"); p.add_argument("--yes", action="store_true", help="consentement explicite (mode non interactif)"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--install-runtime", action="store_true", help="lance le setup officiel du projet (telecharge Node/moteur/torch)"); p.add_argument("--rollback-migration", action="store_true")
    P("status", help="etat du superviseur et du worker")
    p = P("start", help="demarrer le superviseur (arriere-plan visible dans status) ou --foreground"); p.add_argument("--foreground", action="store_true")
    p = P("stop", help="arret propre (checkpoint)"); p.add_argument("--wait", type=int, default=120); p.add_argument("--force", action="store_true")
    P("pause", help="mettre en pause (checkpoint, la tache repart ailleurs)"); P("resume", help="reprendre")
    p = P("logs", help="journal du worker"); p.add_argument("-n", type=int, default=50); p.add_argument("-f", "--follow", action="store_true")
    P("diagnose", help="diagnostic complet local : setup --check + reseau + etat")
    p = P("export-support", help="ZIP de support expurge"); p.add_argument("--out", default="ofsi-support.zip")
    p = P("autostart", help="mode de demarrage : manual|login|boot|off"); p.add_argument("mode", nargs="?"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--yes", action="store_true")
    p = P("gui", help="interface locale (127.0.0.1)"); p.add_argument("--port", type=int, default=0); p.add_argument("--no-browser", action="store_true")
    p = P("update", help="mise a jour signee, A/B, rollback automatique"); p.add_argument("--manifest"); p.add_argument("--package"); p.add_argument("--public-key")
    p.add_argument("--drain", action="store_true", help="arreter proprement un worker en cours"); p.add_argument("--allow-downgrade", action="store_true"); p.add_argument("--dry-run", action="store_true")
    P("rollback", help="revenir a la version precedente saine")
    p = P("uninstall", help="retirer demarrage auto et superviseur ; garde les donnees sauf --purge"); p.add_argument("--purge", action="store_true"); p.add_argument("--yes", action="store_true"); p.add_argument("--dry-run", action="store_true")
    P("version", help="version et protocole")
    P("supervise", help="(interne) boucle du superviseur au premier plan")
    p = sub.add_parser("worker-run", help="(interne) execute le worker Python embarque"); p.add_argument("rest", nargs=argparse.REMAINDER)
    return ap


def _home(a): return core.Home(a.home) if getattr(a, "home", None) else core.Home(core.default_home())


def main(argv=None, default_cmd=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "worker-run":                                  # worker embarque dans l'EXE : ne passe pas par argparse (arguments du worker)
        from distributed.worker import worker
        sys.argv = ["worker"] + argv[1:]; worker.main(); return core.EXIT_OK
    ap = build_parser()
    commands = set(next(act for act in ap._actions if isinstance(act, argparse._SubParsersAction)).choices)
    if default_cmd and not any(x in commands for x in argv) and not any(x in argv for x in ("-h", "--help", "--version")): argv = [default_cmd] + argv      # EXE de produit : commande par defaut seulement si aucune autre n'est donnee
    a = ap.parse_args(argv)
    if a.version: a.cmd = "version"
    if not a.cmd: ap.print_help(); return core.EXIT_USAGE
    as_json = bool(getattr(a, "json", False))
    try:
        home = _home(a)
        if a.cmd not in ("connect", "version", "worker-run") and core.FROZEN:
            from distributed.exe import updater
            rc = updater.maybe_reexec(home, argv)
            if rc is not None: return rc
        return dispatch(a, home, as_json)
    except KeyboardInterrupt: return 130
    except Exception as e:
        code = getattr(e, "code", None)
        core.emit({"ok": False, "error": str(e), "code": code if isinstance(code, str) else "INTERNAL"}, as_json, f"Erreur : {e}")
        return core.EXIT_VERIFY if isinstance(code, str) and code.startswith("UPD_") else core.EXIT_ERROR


def dispatch(a, home, as_json):
    from distributed.exe import connect, setupx, supervisor, manager, autostart, updater
    c = a.cmd
    if c == "version": core.emit({"tool": "ofsi", "version": core.EXE_VERSION, "protocol": core.PROTOCOL, "platform": updater.platform_tag(), "frozen": core.FROZEN}, as_json, f"OpenFront SI exe {core.EXE_VERSION} (protocole {core.PROTOCOL}, {updater.platform_tag()})"); return core.EXIT_OK
    if c == "connect": return connect.run(a)
    if c == "setup": return setupx.run(a, home)
    if c == "status":
        st = supervisor.status(home); core.emit(st, as_json, f"{st['state']}" + (f" (superviseur PID {st['supervisor_pid']}, worker PID {st['worker_pid']})" if st["running"] else "") + (f" - {st['reason']}" if st["reason"] else "")); return core.EXIT_OK
    if c == "start":
        if not home.config.exists(): core.emit({"ok": False, "error": "worker.json absent : lancer `setup --url ... --yes`"}, as_json, "worker.json absent : lancer `setup --url https://... --yes`."); return core.EXIT_CONFIG
        if a.foreground: return supervisor.run_supervisor(home)
        r = supervisor.start_background(home); core.emit(r, as_json, "Superviseur demarre." if r["ok"] else f"Echec : {r['error']}"); return core.EXIT_OK if r["ok"] else (core.EXIT_RUNNING if "deja" in r.get("error", "") else core.EXIT_ERROR)
    if c == "supervise": return supervisor.run_supervisor(home)
    if c == "stop":
        r = supervisor.force_stop(home) if a.force else supervisor.request_stop(home, a.wait); core.emit(r, as_json, "Arrete." if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
    if c in ("pause", "resume"):
        r = supervisor.set_pause(home, c == "pause"); core.emit(r, as_json, "En pause (la tache repart d'un checkpoint)." if c == "pause" else "Reprise."); return core.EXIT_OK
    if c == "logs":
        p = home.data / "worker.log"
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
        cfg = core.read_json(home.config, {}) or {}
        rep = {"setup": setupx.check(home, cfg), "status": supervisor.status(home), "network": connect.diagnose(cfg["coordinator"], cfg.get("proxy", ""), cfg.get("cafile")) if cfg.get("coordinator") else {"ok": False, "diagnostic": connect.explain("NET_URL_INVALID")}}
        rep["ok"] = rep["setup"]["ready"] and rep["network"]["ok"]; core.emit(rep, as_json, setupx.human(rep["setup"]) + "\n" + connect.human(rep["network"]) if rep["network"].get("routes") is not None else setupx.human(rep["setup"])); return core.EXIT_OK if rep["ok"] else core.EXIT_PREREQ
    if c == "export-support": r = manager.export_support(home, a.out); core.emit(r, as_json, f"Support : {r['path']}"); return core.EXIT_OK
    if c == "autostart":
        if not a.mode: m = autostart.current(home); core.emit({"mode": m}, as_json, f"Mode : {m}"); return core.EXIT_OK
        r = autostart.apply(home, a.mode, a.dry_run, a.yes); core.emit(r, as_json, "OK" if r["ok"] else r["error"]); return core.EXIT_OK if r["ok"] else core.EXIT_ERROR
    if c == "gui": manager.serve(home, a.port, not a.no_browser); return core.EXIT_OK
    if c == "update":
        if not (a.manifest and a.package): core.emit({"ok": False, "error": "--manifest et --package requis"}, as_json, "--manifest et --package requis"); return core.EXIT_USAGE
        r = updater.update(home, a.manifest, a.package, a.public_key, a.drain, a.allow_downgrade, a.dry_run); core.emit(r, as_json, f"Mise a jour {r['from']} -> {r['to']}" + (" (simulation)" if r.get("dry_run") else " : active")); return core.EXIT_OK
    if c == "rollback": r = updater.rollback(home); core.emit(r, as_json, f"Version courante : {r['current']}"); return core.EXIT_OK
    if c == "uninstall":
        if supervisor.status(home)["running"] and not a.dry_run:
            r = supervisor.request_stop(home, 120)
            if not r["ok"]: core.emit(r, as_json, r["error"]); return core.EXIT_ERROR
        steps = [("autostart", autostart.apply(home, "off", a.dry_run))]
        if a.purge:
            if not (a.yes or a.dry_run): core.emit({"ok": False, "error": "--purge supprime checkpoints et identite : ajouter --yes"}, as_json, "--purge exige --yes."); return core.EXIT_USAGE
            if not a.dry_run: shutil.rmtree(home.root, ignore_errors=True)
            steps.append(("purge", {"ok": True, "removed": str(home.root), "dry_run": a.dry_run}))
        core.emit({"ok": True, "steps": steps, "data_kept": not a.purge}, as_json, "Desinstalle." + ("" if a.purge else f" Donnees conservees : {home.root}")); return core.EXIT_OK
    return core.EXIT_USAGE
