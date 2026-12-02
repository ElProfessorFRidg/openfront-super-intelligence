"""OFSI-Lite : EXE minuscule d'amorcage. Fait le MINIMUM : trouver ce qui existe deja en local (EXE installes, dossier source / cle USB / partage reseau, bundle hors ligne,
runtime sain) et ne telecharger QUE ce qui manque, depuis une release SIGNEE (reprise, SHA-256, proxy, jamais de TLS desactive).
Composants : exes (Connect/Setup/Manager/Worker/Updater, installes en A/B) et runtime (venv + torch CPU/CUDA + Node + npm + moteur). Rien n'est installe sans --yes en non interactif.
Endpoint et cle publique : arguments, variables OFSI_RELEASE_URL / OFSI_PUBLIC_KEY, worker.json, ou `lite.json` place a cote de l'EXE (pre-configuration, sans secret)."""
import argparse, json, os, pathlib, sys
from distributed.exe import core


def _preconfig():
    me = pathlib.Path(sys.executable if core.FROZEN else __file__).resolve().parent
    return core.read_json(me / "lite.json", {}) or {}


def _siblings():
    return pathlib.Path(sys.executable).resolve().parent if core.FROZEN else pathlib.Path.cwd()


def inspect(home, a, cfg):
    """Plan : pour chaque composant, 'local' (rien a faire), 'local-source' (copie depuis un dossier) ou 'download'. Aucune ecriture."""
    from distributed.exe import updater
    pre = _preconfig(); url = a.url or os.environ.get("OFSI_RELEASE_URL") or cfg.get("update_url") or pre.get("url") or ""
    pk = a.public_key or os.environ.get("OFSI_PUBLIC_KEY") or cfg.get("public_key") or pre.get("public_key") or ""
    plan = {"home": str(home.root), "url": core.redact_url(url), "components": {}}
    cur = updater.read_pointer(home).get("current")
    src = pathlib.Path(a.source).resolve() if a.source else _siblings()
    local_exes = [p for p in src.iterdir() if p.name.startswith("OFSI-") and p.name not in ("OFSI-Lite", "OFSI-Lite.exe") and not p.name.startswith("OFSI-Full") and (p.is_dir() or p.suffix.lower() in ("", ".exe"))] if src.is_dir() else []
    if cur and (home.versions / cur).is_dir(): plan["components"]["exes"] = {"action": "local", "detail": f"deja installe ({cur})"}
    elif len(local_exes) >= 2: plan["components"]["exes"] = {"action": "local-source", "detail": f"{len(local_exes)} elements dans {src}", "source": str(src)}
    elif url: plan["components"]["exes"] = {"action": "download", "detail": f"release signee depuis {core.redact_url(url)}"}
    else: plan["components"]["exes"] = {"action": "missing", "detail": "aucun EXE local et aucune URL de release (--url / OFSI_RELEASE_URL / lite.json)"}
    from distributed.exe import runtime
    bundle = pathlib.Path(a.bundle).resolve() if a.bundle else (src / "bundle")
    variant = a.variant or runtime.choose_variant(log=lambda m: print(m, flush=True))["variant"]; plan["variant"] = variant
    ins = runtime.Installer(home, variant, cfg, str(bundle) if (bundle / "bundle.json").exists() else None, allow_unsigned=a.allow_unsigned, public_key=pk)
    if (ins.p.meta).exists() and ins.verify()["ok"]: plan["components"]["runtime"] = {"action": "local", "detail": f"runtime {variant} sain : {ins.p.root}"}
    elif ins.bundle: plan["components"]["runtime"] = {"action": "local-source", "detail": f"installation hors ligne depuis {ins.bundle}"}
    else: plan["components"]["runtime"] = {"action": "download", "detail": f"installation en ligne ({variant} ; Node, npm, moteur, paquets Python verrouilles)"}
    plan["_url"], plan["_pk"], plan["_src"], plan["_ins"] = url, pk, src, ins
    return plan


def run(a):
    from distributed.exe import updater, remote, transfer
    home = core.Home(a.home or core.default_home()); cfg = core.read_json(home.config, {}) or {}; plan = inspect(home, a, cfg)
    pub = {k: v for k, v in plan.items() if not k.startswith("_")}
    comps = set((a.components or "exes,runtime").split(","))
    pub["components"] = {k: v for k, v in pub["components"].items() if k in comps}
    need = [k for k, v in pub["components"].items() if v["action"] != "local"]
    if a.check or a.dry_run or not need:
        core.emit({"ok": True, "plan": pub, "nothing_to_do": not need}, a.json, "\n".join([f"OFSI-Lite - {home.root}"] + [f"  {k:8} {v['action']:13} {v['detail']}" for k, v in pub["components"].items()] + ([] if need else ["Tout est deja en place."])))
        return core.EXIT_OK if all(v["action"] != "missing" for v in pub["components"].values()) else core.EXIT_PREREQ
    if not (a.yes or (sys.stdin and sys.stdin.isatty())):
        core.emit({"ok": False, "error": "consentement requis : ajouter --yes (mode non interactif)", "plan": pub}, a.json, "Consentement requis : ajouter --yes."); return core.EXIT_USAGE
    done = []; pk = plan["_pk"]; url = plan["_url"]
    try:
        ex = pub["components"].get("exes")
        if ex and ex["action"] == "local-source": done.append(("exes", updater.bootstrap_install(home, ex["source"])))
        elif ex and ex["action"] == "download":
            base = url.rstrip("/") + "/" + updater.platform_tag(); ch = a.channel or cfg.get("update_channel", "stable")
            r = remote.apply(home, base, ch, pk, {**cfg, "public_key": pk}, drain=True, first_install=True)
            if r.get("action") == "none" or r.get("ok") is False: raise RuntimeError(r.get("reason") or "release non installable")
            updater.link_bin(home, r["to"]); done.append(("exes", r))
        elif ex and ex["action"] == "missing": raise RuntimeError(ex["detail"])
        rt = pub["components"].get("runtime")
        if rt and rt["action"] != "local":
            ins = plan["_ins"]; ins.log = lambda *x: print(*x, file=sys.stderr)
            r = ins.install(); done.append(("runtime", r))
            if not r["ok"]: raise RuntimeError("runtime installe mais des tests ont echoue : " + json.dumps([c for c in r["smoke"]["checks"] if not c["ok"]]))
            cfg2 = core.read_json(home.config, None)
            if cfg2 is not None: cfg2["runtime_root"] = str(ins.p.root); core.write_json_atomic(home.config, cfg2)
    except Exception as e:
        core.emit({"ok": False, "error": str(e), "code": getattr(e, "code", "INTERNAL"), "done": [d[0] for d in done]}, a.json, f"Erreur : {e}"); return core.EXIT_ERROR
    core.emit({"ok": True, "done": [d[0] for d in done], "home": str(home.root)}, a.json, "Installe : " + (", ".join(d[0] for d in done) or "rien") + f" ({home.root}). Suite : OFSI-Setup setup --url ... puis OFSI-Worker start.")
    return core.EXIT_OK


def main(argv=None):
    """Point d'entree d'OFSI-Lite : apres un double-clic, la fenetre attend Entree avant de se fermer (meme en cas d'erreur)."""
    rc = core.EXIT_ERROR
    try:
        rc = _main(argv); return rc
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else core.EXIT_ERROR); return rc
    except BaseException as e:
        import traceback; traceback.print_exc(); print(f"Erreur inattendue : {type(e).__name__}: {e}"); return rc
    finally:
        if argv is None: core.pause_before_close(rc)


def _main(argv=None):
    ap = argparse.ArgumentParser(prog="OFSI-Lite", description="Amorceur minimal : utilise le local, telecharge le reste (release signee).")
    ap.add_argument("--home"); ap.add_argument("--url", help="dossier de release (https:// ou file://) ; <url>/<plateforme>/stable.json"); ap.add_argument("--channel", choices=["stable", "beta", "canary"])
    ap.add_argument("--public-key"); ap.add_argument("--source", help="dossier local contenant les EXE (cle USB, partage reseau, cache)"); ap.add_argument("--bundle", help="bundle hors ligne (Full Setup) pour le runtime")
    ap.add_argument("--variant"); ap.add_argument("--components", help="exes,runtime (defaut : les deux)"); ap.add_argument("--allow-unsigned", action="store_true")
    ap.add_argument("--check", action="store_true"); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--yes", action="store_true"); ap.add_argument("--json", action="store_true")
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv and sys.stdin and sys.stdin.isatty():                      # double-clic : deja installe -> etat + demarrage ; sinon assistant guide
        from distributed.exe import cli
        home0 = core.Home(core.default_home())
        if cli._configured(home0): return cli._already_installed(home0)
        from distributed.exe import wizard
        return wizard.main([])
    if argv[:1] == ["wizard"]:
        from distributed.exe import wizard
        return wizard.main(argv[1:])
    if argv[:1] == ["version"] or "--version" in argv:
        print(json.dumps({"tool": "OFSI-Lite", "version": core.EXE_VERSION, "protocol": core.PROTOCOL, "frozen": core.FROZEN}, indent=1)); return core.EXIT_OK
    a = ap.parse_args(argv)
    try: return run(a)
    except KeyboardInterrupt: return 130
