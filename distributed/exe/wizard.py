"""Assistant d'installation guide (double-clic sur OFSI-Setup ou OFSI-Lite, ou `wizard`). Pose les questions, TESTE la connexion avec les memes diagnostics que OFSI-Connect,
cree worker.json (jeton protege), installe les EXE (A/B) et le runtime si l'utilisateur le veut, regle le profil et le demarrage automatique, demarre le worker et verifie
l'enrolement dans le journal. Chaque etape explique ce qui se passe ; rien de systeme n'est modifie sans reponse explicite. Reponses scriptables : --answers fichier.json (deploiement administre)."""
import getpass, json, os, pathlib, platform, sys, time
from distributed.exe import core

KEYS = ("url", "name", "token", "proxy", "update_url", "public_key", "profile", "gpu", "autostart", "install_exes", "install_runtime", "bundle", "start", "home")


class Aborted(Exception): pass


class IO:
    """Entrees/sorties injectables (tests, --answers). `answers` prime sur la saisie ; en mode scripte une question sans reponse prend sa valeur par defaut."""
    def __init__(self, answers=None, say=print, ask=input, secret=getpass.getpass, scripted=False):
        self.answers, self.say, self._ask, self._secret, self.scripted = dict(answers or {}), say, ask, secret, scripted
    def ask(self, key, prompt, default="", secret=False, choices=None, validate=None):
        while True:
            if key in self.answers: v = self.answers[key]
            elif self.scripted: v = default
            else:
                hint = f" [{default}]" if default not in ("", None) and not secret else (" [Entree = passer]" if default == "" else "")
                if choices: hint = f" ({'/'.join(choices)}){' [' + default + ']' if default else ''}"
                try: v = (self._secret if secret else self._ask)(f"{prompt}{hint} : ")
                except (EOFError, KeyboardInterrupt): raise Aborted()
                v = v.strip() or default
            if isinstance(v, bool): v = "o" if v else "n"
            v = str(v if v is not None else "").strip()
            if choices and v not in choices: self._bad(key, f"Reponse attendue parmi : {', '.join(choices)}"); continue
            err = validate(v) if validate else None
            if err: self._bad(key, err); continue
            return v
    def yes(self, key, prompt, default=True):
        return self.ask(key, prompt, "o" if default else "n", choices=("o", "n")) == "o"
    def _bad(self, key, msg):
        self.say("  ! " + msg)
        if key in self.answers or self.scripted: raise Aborted(f"{key} : {msg}")


def _valid_url(v):
    from urllib.parse import urlsplit
    sp = urlsplit(v)
    if sp.scheme not in ("http", "https") or not sp.hostname: return "adresse invalide : attendu https://hote[:port]"
    if sp.scheme == "http" and sp.hostname not in ("127.0.0.1", "localhost", "::1"): return "http:// non chiffre refuse hors machine locale : utiliser https://"
    return None


def _valid_key(v): return None if not v or (len(v) == 64 and all(c in "0123456789abcdefABCDEF" for c in v)) else "cle publique Ed25519 : 64 caracteres hexadecimaux"


EXPRESS = {"profile": "balanced", "gpu": True, "autostart": "login", "install_exes": True, "install_runtime": True, "start": True, "bundle": ""}   # bundle "" = telecharger (aucune question)


def default_autostart():
    """boot (avant toute ouverture de session : PC verrouille, redemarrage de Windows Update, coupure de courant) quand l'assistant a les droits
    administrateur ; sinon login (ouverture de session, sans droits)."""
    try: return "boot" if autostart.is_admin() else "login"
    except Exception: return "login"


def sibling_bundle():
    """Full Setup : dossier `bundle/` (bundle.json) a cote de l'EXE ou du dossier courant -> (chemin, variante, signe?) ; None sinon."""
    for base in (pathlib.Path(sys.argv[0] if sys.argv and sys.argv[0] else ".").resolve().parent, pathlib.Path.cwd()):
        m = core.read_json(base / "bundle" / "bundle.json", None)
        if isinstance(m, dict) and m.get("product") == "ofsi-bundle": return {"path": str(base / "bundle"), "variant": m.get("variant"), "signed": bool(m.get("signature"))}
    return None


def connection_code(io):
    """Code de connexion (une seule chaine : serveur + jeton + cle) : reponse `code`, variable OFSI_CONNECT_CODE, fichier `ofsi-code.txt` a cote de l'EXE,
    ou nom de l'EXE lui-meme (ex. « OFSI-Setup_OFSI1-....exe » telecharge depuis le tableau de bord). Sinon : question (Entree = configuration manuelle)."""
    from distributed.common import connect_code as CC
    exe = pathlib.Path(sys.argv[0] if sys.argv and sys.argv[0] else "")
    side = exe.parent / "ofsi-code.txt"
    try: side_txt = side.read_text(encoding="utf-8")[:4000] if side.is_file() else ""
    except OSError: side_txt = ""
    if "code" in io.answers:
        try: return CC.decode(str(io.answers["code"]))
        except CC.CodeError as e: raise Aborted(f"code : {e}")
    found = CC.find(os.environ.get("OFSI_CONNECT_CODE", ""), exe.name, side_txt)
    if found or io.scripted: return found
    while True:
        v = io.ask("code_prompt", "Collez le CODE DE CONNEXION donne par le tableau de bord (Entree = configuration manuelle)", "", secret=False)
        if not v: return None
        try: return CC.decode(v)
        except CC.CodeError as e: io.say("  ! " + str(e))


def staged_rt_flag(ns, do_rt):
    return bool(do_rt and not getattr(ns, "bundle", None))


def run(home_arg=None, io=None, components=True):
    from distributed.exe import connect, setupx, supervisor, autostart, runtime
    io = io or IO(); say = io.say
    say("=" * 64); say(f" OpenFront SI - assistant d'installation (v{core.EXE_VERSION})"); say("=" * 64)
    say("Cet assistant configure ce PC comme noeud de calcul. Rien n'est installe sans votre accord ;\nvous pourrez tout changer ensuite (OFSI-Manager).\n")
    code = connection_code(io)
    if code:          # installation EXPRESS : le code suffit ; une seule confirmation, reglages recommandes (modifiables ensuite dans OFSI-Manager)
        say(f"Code de connexion reconnu : serveur {core.redact_url(code['url'])}, jeton fourni" + (", cle de signature fournie" if code["public_key"] else "") + ".")
        io.answers = {**{"url": code["url"], "token": code["token"], "public_key": code["public_key"], "update_url": code["releases"]}, **io.answers}
        if io.answers.get("express", None) is not False and io.yes("express", "Installer avec les reglages recommandes (profil equilibre, GPU si compatible, demarrage automatique (avant ouverture de session si administrateur), runtime complet) ?", True):
            sb = sibling_bundle()
            if sb: say(f"Paquet complet detecte a cote de l'installateur : {sb['variant']} (installation HORS LIGNE, rien a telecharger pour le runtime).")
            io.answers = {**EXPRESS, "autostart": default_autostart(), "home": home_arg or str(core.default_home()), "name": (platform.node() or "pc")[:32], **({"bundle": sb["path"]} if sb else {}),
                          "install_exes": bool(code["releases"]), **io.answers}       # sans adresse de releases : cet EXE suffit (il est copie dans le dossier ci-dessous)
    home = core.Home(io.ask("home", "1/8  Dossier d'installation", home_arg or str(core.default_home()))); home.ensure(); cfg = core.read_json(home.config, {}) or {}
    legacy = setupx.detect_v14(home)
    if legacy["present"]: say(f"  Installation existante detectee (identite et {legacy['checkpoints']} checkpoint(s) conserves, configuration sauvegardee avant modification).")
    # ---- 2. coordinateur + test
    url = ""; proxy = cfg.get("proxy", ""); rep = None
    while True:
        url = io.ask("url", "2/8  Adresse du serveur (coordinateur), ex. https://ofsi.exemple.fr", cfg.get("coordinator", ""), validate=lambda v: _valid_url(v) if v else "adresse obligatoire").rstrip("/")
        say("     Test de connexion (DNS, proxy, TLS, serveur)...")
        rep = connect.diagnose(url, proxy, cfg.get("cafile"), "", 15)
        d = rep.get("diagnostic", {})
        if rep["ok"]: say(f"     OK : serveur joignable (route : {rep['effective_route']['route']})."); break
        say(f"     ECHEC : {d.get('code')} - {d.get('message')}\n     Conseil : {d.get('action')}")
        if io.scripted or "url" in io.answers: say("     (mode script : poursuite malgre l'echec, le worker reessaiera)"); break
        if io.yes("retry_proxy", "     Indiquer un proxy autorise (http://hote:port, ou 'none' pour acces direct) ?", False):
            proxy = io.ask("proxy", "     Proxy", ""); continue
        if io.yes("go_on", "     Continuer quand meme (configurer sans connexion) ?", False): break
        if not io.yes("retry", "     Reessayer ?", True): raise Aborted("connexion impossible")
    if "proxy" in io.answers: proxy = io.ask("proxy", "3/8  Proxy explicite", proxy)
    # ---- identite
    name = io.ask("name", "4/8  Nom de ce PC (affiche dans le tableau de bord)", cfg.get("name") or platform.node()[:32] or "pc")
    token = ""
    if legacy["present"] and legacy["has_token"]: say("     Ce PC est deja enrole : aucun jeton necessaire.")
    else: token = io.ask("token", "     Jeton d'enrolement fourni par l'administrateur (saisie masquee)", "", secret=True)
    pub = io.ask("public_key", "     Cle publique de signature (Entree = deja configuree / aucune)", cfg.get("public_key", ""), validate=_valid_key)
    upd = io.ask("update_url", "     Adresse des releases/mises a jour (Entree = aucune)", cfg.get("update_url", ""), validate=lambda v: None if not v or v.startswith(("https://", "file://")) else "https:// ou file://")
    profile = io.ask("profile", "5/8  Profil de ressources", cfg.get("profile", "balanced"), choices=tuple(supervisor.PROFILES))
    gpu = io.yes("gpu", "     Utiliser le GPU s'il est compatible ?", (cfg.get("limits") or {}).get("use_gpu", True))
    mode = io.ask("autostart", "6/8  Demarrage automatique : manual (a la main) / login (ouverture de session) / boot (avant login, droits admin)", default_autostart(), choices=("manual", "login", "boot"))
    do_exes = components and io.yes("install_exes", "7/8  Installer les EXE dans le dossier (mises a jour A/B) ?", True)
    do_rt = components and io.yes("install_runtime", "     Installer le runtime d'entrainement (Python, PyTorch, Node, moteur ; quelques Go) ?", True)
    # ---- ecriture
    say("\n8/8  Creation des fichiers...")
    r = setupx.configure(home, url, name, proxy or "", pub, token, "", gpu, None, False, machine_scope=(mode == "boot"))
    cfg = core.read_json(home.config, {}) or {}; cfg["profile"] = profile
    if upd: cfg["update_url"] = upd
    core.write_json_atomic(home.config, cfg)
    say(f"     Configuration : {r['config']}" + (f" (ancienne sauvegardee : {r['backup']})" if r["backup"] else "") + "\n     Jeton enregistre protege (jamais en clair).")
    ns = None
    if do_exes or do_rt:
        from distributed.exe import lite
        import argparse
        bundle = io.ask("bundle", "     Dossier de bundle hors ligne (Entree = telecharger / aucun)", "") if do_rt else ""
        bvar, bunsigned = None, False
        if bundle:                                   # le bundle impose SA variante (cpu / cu132...) ; un Full Setup non signe n'est accepte que s'il est a cote de l'EXE
            bm = core.read_json(pathlib.Path(bundle) / "bundle.json", None) or {}; bvar = bm.get("variant"); sb = sibling_bundle()
            if not bm.get("signature") and sb and pathlib.Path(sb["path"]).resolve() == pathlib.Path(bundle).resolve():
                bunsigned = True; say("     Paquet non signe : integrite verifiee fichier par fichier (SHA-256) ; authenticite = telechargement depuis GitHub (artefact de la CI).")
        staged_rt = do_rt and not bundle             # sans paquet complet : runtime installe plus bas, CPU d'abord puis GPU (PC operationnel en quelques minutes)
        ns = argparse.Namespace(home=str(home.root), url=upd, public_key=pub, source=None, bundle=bundle or None, variant=bvar, components=",".join(c for c, on in (("exes", do_exes), ("runtime", do_rt and not staged_rt)) if on),
                                allow_unsigned=bunsigned, check=False, dry_run=False, yes=True, json=False, channel=None)
        say("     Installation (peut durer plusieurs minutes ; telechargements reprenables)...")
        rc = lite.run(ns) if ns.components else core.EXIT_OK
        if rc != core.EXIT_OK: say("     ! Installation incomplete : voir le message ci-dessus ; relancer l'assistant reprend ou elle s'est arretee.")
    if not (ns and do_exes):
        try:
            me = core.install_self(home)
            if me: say(f"     Programme installe : {me} (vous pouvez supprimer le fichier telecharge).")
        except OSError as e: say(f"     ! Copie du programme impossible ({e}) : gardez le fichier telecharge a sa place.")
    if mode != "manual":
        a = autostart.apply(home, mode, False, True); say("     Demarrage automatique : " + ("OK (" + mode + ")" if a["ok"] else "NON applique - " + a["error"]))
    # ---- demarrage + verification
    want_start = io.yes("start", "Demarrer le worker maintenant ?", True); started = {"ok": False}
    def _start(_r=None):
        if want_start and not supervisor.status(home)["running"]:
            st = supervisor.start_background(home); started["ok"] = st["ok"]; say("     " + ("Worker demarre." if st["ok"] else "Echec du demarrage : " + st.get("error", "?")))
            if st["ok"]: _watch_enroll(home, say, timeout=(5 if io.scripted else 60))
    if ns is not None and getattr(ns, "components", None) is not None and staged_rt_flag(ns, do_rt):
        def _upgrade(_r):
            if want_start: supervisor.stop_for_restart(home); st = supervisor.start_background(home); say("     " + ("Worker redemarre sur le GPU." if st["ok"] else "Redemarrage impossible : " + st.get("error", "?")))
        try: setupx.install_runtime(home, on_ready=_start, on_upgrade=_upgrade, detach_gpu=True)
        except Exception as e: say(f"     ! Runtime : {e} (relancez OFSI-Setup pour reprendre)")
    _start()
    say("\nTermine. Suivi : OFSI-Manager (gui) / `status` / `logs -f`. Changer un reglage : relancer cet assistant.")
    return core.EXIT_OK


def _watch_enroll(home, say, timeout=60):
    """Suit worker.log : enrolement reussi, jeton refuse ou coordinateur injoignable (explique)."""
    log = home.data / "worker.log"; t0 = time.time(); seen = 0
    while time.time() - t0 < timeout:
        lines = supervisor_tail(log); txt = "\n".join(lines)
        if "machine enregistree" in txt: say("     Enrolement reussi : ce PC apparait dans le tableau de bord."); return True
        if "jeton d'enrolement refuse" in txt: say("     ! Jeton refuse (revoque, epuise ou invalide) : demandez-en un nouveau a l'administrateur puis relancez l'assistant."); return False
        if "ARRET" in txt: say("     ! Le worker s'est arrete : " + next((l for l in reversed(lines) if "ARRET" in l), "")); return False
        if "worker.state" in txt or "tache" in txt: return True
        time.sleep(1)
    say("     (Enrolement non confirme pour l'instant : le worker continue d'essayer ; voir `logs -f`.)"); return None


def supervisor_tail(p):
    from distributed.exe import supervisor
    return supervisor.tail(p, 40)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="wizard", description="Assistant d'installation guide")
    ap.add_argument("--home"); ap.add_argument("--answers", help="fichier JSON de reponses (installation scriptee, sans question)")
    a = ap.parse_args(argv)
    answers = {}
    if a.answers:
        answers = core.read_json(a.answers, None)
        if answers is None: print("fichier de reponses illisible", file=sys.stderr); return core.EXIT_USAGE
    elif not (sys.stdin and sys.stdin.isatty()):
        print("Pas de terminal interactif : fournir --answers reponses.json ou utiliser `setup --url ... --yes`.", file=sys.stderr); return core.EXIT_USAGE
    try: rc = run(a.home, IO(answers, scripted=bool(a.answers)))
    except Aborted as e: print(f"Annule{': ' + str(e) if str(e) else ''}."); rc = core.EXIT_USAGE
    return rc                     # la pause de fin (double-clic) est faite UNE fois, par le point d'entree (cli.main / lite.main)
