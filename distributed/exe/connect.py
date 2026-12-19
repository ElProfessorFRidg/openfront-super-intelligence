"""OFSI-Connect : diagnostic reseau autonome (lecture seule). Sans Python/Node installes une fois gele en EXE.
Etapes : URL -> routes autorisees (proxy explicite / variables HTTP(S)_PROXY / proxy systeme Windows / direct) -> DNS -> TCP -> TLS+HTTP /healthz -> horloge -> auth (si jeton fourni).
Aucun contournement : seules les routes que le worker utiliserait sont testees (memes regles que Worker._build_routes) ; jamais de TLS desactive, jamais de scan de proxys."""
import json, os, socket, ssl, time, urllib.error, urllib.parse, urllib.request
from distributed.common.protocol import Client, HTTPError, system_proxy
from distributed.exe import core

# code stable -> (categorie, gravite, message, action conseillee)
CODES = {
    "OK": ("ok", "info", "Connexion au coordinateur reussie.", ""),
    "NET_URL_INVALID": ("config", "error", "Adresse du coordinateur invalide.", "Indiquer une adresse https://hote[:port] (http:// seulement pour 127.0.0.1)."),
    "NET_URL_INSECURE": ("config", "warn", "Adresse non chiffree (http://).", "Utiliser https:// : les jetons circuleraient en clair."),
    "NET_DNS_FAIL": ("dns", "error", "Le nom de domaine ne se resout pas.", "Verifier l'adresse, le DNS du reseau ou le proxy ; tester depuis un autre reseau autorise."),
    "NET_TCP_REFUSED": ("tcp", "error", "Connexion refusee par la machine cible.", "Verifier le port et que le coordinateur est demarre."),
    "NET_TCP_TIMEOUT": ("tcp", "error", "Delai depasse : le port est probablement filtre (pare-feu / proxy obligatoire).", "Demander a l'administrateur d'autoriser ce domaine ou d'indiquer le proxy a utiliser (champ proxy)."),
    "NET_TCP_FAIL": ("tcp", "error", "Echec de connexion reseau.", "Verifier la connexion reseau (Wi-Fi / Ethernet / VPN)."),
    "NET_PROXY_FAIL": ("proxy", "error", "Le proxy est injoignable ou a refuse la connexion CONNECT.", "Verifier l'adresse du proxy ; tester sous le compte qui lancera le worker."),
    "NET_PROXY_407": ("proxy", "error", "Le proxy exige une authentification (407).", "Tester sous le compte de service ; demander un proxy sans authentification pour ce domaine. Aucun mot de passe n'est stocke ici."),
    "NET_TLS_UNTRUSTED": ("tls", "error", "Certificat non approuve (autorite inconnue ou interception TLS d'entreprise).", "Faire installer le certificat d'entreprise par l'administrateur ou fournir cafile. Ne jamais desactiver la verification TLS."),
    "NET_TLS_HOSTNAME": ("tls", "error", "Le certificat ne correspond pas au nom d'hote.", "Verifier l'adresse saisie et le certificat du serveur."),
    "NET_TLS_EXPIRED": ("tls", "error", "Certificat expire ou pas encore valide (verifier aussi l'horloge locale).", "Renouveler le certificat cote serveur ou corriger l'horloge locale."),
    "NET_TLS_FAIL": ("tls", "error", "Echec de la negociation TLS.", "Verifier que le port sert bien du HTTPS."),
    "NET_HTTP_401": ("auth", "error", "Non authentifie (401).", "Jeton absent, expire ou revoque : refaire l'enrolement."),
    "NET_HTTP_403": ("auth", "error", "Acces refuse (403).", "Le jeton est connu mais non autorise pour cette operation ; verifier le role."),
    "NET_HTTP_429": ("http", "warn", "Trop de requetes (429).", "Reessayer plus tard (Retry-After)."),
    "NET_HTTP_5XX": ("http", "error", "Erreur du serveur (5xx).", "Le coordinateur est en panne ou surcharge ; reessayer et prevenir l'administrateur."),
    "NET_HTTP_OTHER": ("http", "error", "Reponse HTTP inattendue.", "Verifier que l'adresse est bien celle du coordinateur OpenFront SI."),
    "NET_HEALTH_BAD": ("http", "error", "La reponse /healthz n'est pas celle d'un coordinateur OpenFront SI.", "Verifier l'adresse (un portail captif ou un autre service repond)."),
    "NET_CLOCK_SKEW": ("clock", "warn", "Horloge locale decalee de plus de 5 minutes par rapport au serveur.", "Resynchroniser l'heure Windows/Linux (TLS et signatures en dependent)."),
    "NET_TIMEOUT": ("http", "error", "Delai depasse en attendant la reponse.", "Reseau lent ou filtre ; reessayer ou changer de route."),
    "NET_AUTH_OK": ("auth", "info", "Jeton accepte par le coordinateur.", ""),
}
CLOCK_SKEW_S = 300


def explain(code, cause_proved=True, evidence=None):
    cat, sev, msg, action = CODES[code]
    return {"code": code, "category": cat, "severity": sev, "message": msg, "action": action, "cause": "prouvee" if cause_proved else "probable", "evidence": core.redact(evidence or {})}


def _redact_exc(e): return core.redact_url(f"{type(e).__name__}: {e}")[:300]


def candidate_routes(url, explicit_proxy="", allow_system=True, env=None):
    """Memes regles que Worker._build_routes : proxy explicite seul ; sinon proxy systeme (Windows), proxy des variables, puis comportement par defaut."""
    env = os.environ if env is None else env
    if explicit_proxy: return [("explicit", explicit_proxy)]
    routes = []
    sysp = system_proxy(url) if allow_system else ""
    if sysp: routes.append(("system", sysp))
    for k in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        if env.get(k) and not any(r[1] == env[k] for r in routes):
            host = urllib.parse.urlsplit(url).hostname or ""
            if not _no_proxy(host, env): routes.append(("env:" + k, env[k]))
            break
    routes.append(("direct", "none"))
    return routes


def _no_proxy(host, env):
    npx = env.get("NO_PROXY") or env.get("no_proxy") or ""
    for p in (x.strip().lstrip(".") for x in npx.split(",") if x.strip()):
        if p == "*" or host == p or host.endswith("." + p): return True
    return False


def _classify_url_error(e, via_proxy):
    r = getattr(e, "reason", e)
    if isinstance(r, ssl.SSLCertVerificationError):
        txt = str(r).lower()
        if "hostname" in txt or "doesn't match" in txt or "ip address mismatch" in txt: return "NET_TLS_HOSTNAME"
        if "expired" in txt or "not yet valid" in txt: return "NET_TLS_EXPIRED"
        return "NET_TLS_UNTRUSTED"
    if isinstance(r, ssl.SSLError): return "NET_TLS_FAIL"
    if isinstance(r, socket.gaierror): return "NET_DNS_FAIL"
    if isinstance(r, (socket.timeout, TimeoutError)): return "NET_TCP_TIMEOUT" if not via_proxy else "NET_TIMEOUT"
    if isinstance(r, ConnectionRefusedError): return "NET_PROXY_FAIL" if via_proxy else "NET_TCP_REFUSED"
    if isinstance(r, OSError):
        if via_proxy: return "NET_PROXY_FAIL"
        return "NET_TCP_FAIL"
    txt = str(r)
    if "407" in txt: return "NET_PROXY_407"
    if via_proxy: return "NET_PROXY_FAIL"
    return "NET_TCP_FAIL"


def _tcp_step(host, port, timeout):
    t0 = time.time()
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        return {"step": "dns", "ok": False, "ms": round((time.time() - t0) * 1000), **explain("NET_DNS_FAIL", True, {"host": host, "error": str(e)[:120]})}
    dns_ms = round((time.time() - t0) * 1000)
    t1 = time.time(); last = None
    for fam, typ, proto, _, addr in infos[:4]:
        try:
            s = socket.socket(fam, typ, proto); s.settimeout(timeout); s.connect(addr); s.close()
            return {"step": "tcp", "ok": True, "dns_ms": dns_ms, "ms": round((time.time() - t1) * 1000), "addresses": len(infos)}
        except Exception as e: last = e
    code = "NET_TCP_REFUSED" if isinstance(last, ConnectionRefusedError) else "NET_TCP_TIMEOUT" if isinstance(last, (socket.timeout, TimeoutError)) else "NET_TCP_FAIL"
    return {"step": "tcp", "ok": False, "dns_ms": dns_ms, "ms": round((time.time() - t1) * 1000), **explain(code, True, {"host": host, "port": port, "error": _redact_exc(last)})}


def check_route(url, label, proxy, cafile=None, token="", timeout=15):
    """Teste UNE route. Retourne {route, proxy, ok, steps[], diagnostic}."""
    sp = urllib.parse.urlsplit(url); host = sp.hostname; port = sp.port or (443 if sp.scheme == "https" else 80)
    steps = []; res = {"route": label, "proxy": core.redact_url(proxy), "ok": False, "steps": steps}
    via_proxy = proxy not in ("none", "", None)
    # 1-2. DNS + TCP vers la premiere machine contactee (proxy ou serveur)
    if via_proxy:
        ps = urllib.parse.urlsplit(proxy if "://" in proxy else "http://" + proxy)
        st = _tcp_step(ps.hostname or "", ps.port or 8080, timeout)
        if not st["ok"]: st.update(explain("NET_PROXY_FAIL", True, {"proxy": core.redact_url(proxy), "step": st["step"]}))
    else:
        st = _tcp_step(host, port, timeout)
    steps.append(st)
    if not st["ok"]: res["diagnostic"] = {k: st[k] for k in ("code", "category", "severity", "message", "action", "cause", "evidence")}; return res
    # 3. TLS + HTTP /healthz
    t0 = time.time()
    try:
        c = Client(url, "", cafile, timeout=timeout, proxy=proxy if via_proxy else "none")
        h = c.get("/healthz")
        ms = round((time.time() - t0) * 1000)
        if not (isinstance(h, dict) and h.get("ok") is True):
            steps.append({"step": "http", "ok": False, "ms": ms, **explain("NET_HEALTH_BAD", True, {"body": str(h)[:120]})}); res["diagnostic"] = _diag(steps[-1]); return res
        steps.append({"step": "http", "ok": True, "ms": ms})
        skew = abs(float(h.get("t", time.time())) - time.time())
        if skew > CLOCK_SKEW_S:
            steps.append({"step": "clock", "ok": True, "skew_s": round(skew), **explain("NET_CLOCK_SKEW", True, {"skew_s": round(skew)})})
        else: steps.append({"step": "clock", "ok": True, "skew_s": round(skew, 1)})
    except HTTPError as e:
        code = "NET_PROXY_407" if e.code == 407 else "NET_HTTP_429" if e.code == 429 else "NET_HTTP_5XX" if 500 <= e.code < 600 else "NET_HTTP_401" if e.code == 401 else "NET_HTTP_403" if e.code == 403 else "NET_HTTP_OTHER"
        steps.append({"step": "http", "ok": False, "ms": round((time.time() - t0) * 1000), **explain(code, True, {"http_status": e.code})}); res["diagnostic"] = _diag(steps[-1]); return res
    except urllib.error.URLError as e:
        code = _classify_url_error(e, via_proxy)
        steps.append({"step": "tls" if code.startswith("NET_TLS") else "http", "ok": False, "ms": round((time.time() - t0) * 1000), **explain(code, True, {"error": _redact_exc(e)})}); res["diagnostic"] = _diag(steps[-1]); return res
    except (socket.timeout, TimeoutError) as e:
        steps.append({"step": "http", "ok": False, **explain("NET_TIMEOUT", True, {"error": _redact_exc(e)})}); res["diagnostic"] = _diag(steps[-1]); return res
    except (ssl.SSLError, OSError, ValueError) as e:
        code = "NET_TLS_UNTRUSTED" if isinstance(e, ssl.SSLCertVerificationError) else "NET_TLS_FAIL" if isinstance(e, ssl.SSLError) else _classify_url_error(e, via_proxy)
        steps.append({"step": "http", "ok": False, **explain(code, True, {"error": _redact_exc(e)})}); res["diagnostic"] = _diag(steps[-1]); return res
    # 4. authentification (optionnelle, lecture seule)
    if token:
        try:
            Client(url, token, cafile, timeout=timeout, proxy=proxy if via_proxy else "none").get("/api/v1/versions")
            steps.append({"step": "auth", "ok": True, **explain("NET_AUTH_OK")})
        except HTTPError as e:
            code = "NET_HTTP_401" if e.code == 401 else "NET_HTTP_403" if e.code == 403 else "NET_HTTP_5XX" if e.code >= 500 else "NET_HTTP_OTHER"
            steps.append({"step": "auth", "ok": False, **explain(code, True, {"http_status": e.code})}); res["diagnostic"] = _diag(steps[-1]); return res
        except Exception as e:
            steps.append({"step": "auth", "ok": False, **explain("NET_HTTP_OTHER", False, {"error": _redact_exc(e)})}); res["diagnostic"] = _diag(steps[-1]); return res
    res["ok"] = True; res["diagnostic"] = explain("OK"); return res


def _diag(step): return {k: step[k] for k in ("code", "category", "severity", "message", "action", "cause", "evidence")}


def diagnose(url, proxy="", cafile=None, token="", timeout=15, allow_system=True, env=None):
    """Diagnostic complet. Le rapport ne contient aucun secret (jeton, mot de passe de proxy)."""
    report = {"tool": "OFSI-Connect", "version": core.EXE_VERSION, "protocol": core.PROTOCOL, "time": core.now_iso(), "url": core.redact_url(url),
              "readonly": True, "context": {"os": os.name, "frozen": core.FROZEN, "user_context": "service" if os.environ.get("USERNAME", "").endswith("$") else "user"},
              "routes": [], "ok": False}
    sp = urllib.parse.urlsplit(url or "")
    if sp.scheme not in ("http", "https") or not sp.hostname:
        report["diagnostic"] = explain("NET_URL_INVALID", True, {"url": core.redact_url(url)}); return report
    notes = []
    if sp.scheme == "http" and sp.hostname not in ("127.0.0.1", "localhost", "::1"): notes.append(explain("NET_URL_INSECURE"))
    report["notes"] = notes
    for label, p in candidate_routes(url, proxy, allow_system, env):
        r = check_route(url, label, p, cafile, token, timeout); report["routes"].append(r)
        if r["ok"]: report["ok"] = True; report["effective_route"] = {"route": label, "proxy": core.redact_url(p)}; report["diagnostic"] = r["diagnostic"]; break
    if not report["ok"]:
        report["diagnostic"] = report["routes"][-1]["diagnostic"]
        codes = {r["diagnostic"]["code"] for r in report["routes"]}
        if "NET_PROXY_407" in codes: report["diagnostic"] = next(r["diagnostic"] for r in report["routes"] if r["diagnostic"]["code"] == "NET_PROXY_407")
    return report


DOWNLOAD_HOSTS = [("PyTorch", "https://download.pytorch.org/whl/"), ("PyPI", "https://pypi.org/simple/pip/"), ("PyPI fichiers", "https://files.pythonhosted.org/"),
                  ("Node.js", "https://nodejs.org/dist/"), ("moteur (GitHub)", "https://codeload.github.com/"), ("npm", "https://registry.npmjs.org/")]


def probe_download(url, proxy="", cafile=None, timeout=12, allow_system=True, env=None):
    """MEME methode que la connexion au coordinateur (routes candidates : proxy explicite, proxy SYSTEME PAC/WPAD, variables, direct ; meme classification
    des erreurs) mais pour un serveur de telechargement (toute reponse HTTP, meme 403/404, prouve que le reseau passe). Aucun secret dans le resultat."""
    out = {"url": url, "routes": [], "ok": False}
    for label, p in candidate_routes(url, proxy, allow_system, env):
        h = [urllib.request.ProxyHandler({"https": p, "http": p} if p and p != "none" else {})]
        if cafile: h.append(urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=cafile)))
        t = time.time(); step = {"route": label, "proxy": core.redact_url(p if p != "none" else "")}
        try:
            with urllib.request.build_opener(*h).open(urllib.request.Request(url, headers={"User-Agent": "ofsi-setup"}), timeout=timeout) as r: step["http"] = r.status
            step["ok"] = True
        except urllib.error.HTTPError as e:
            step["http"] = e.code; step["ok"] = e.code != 407
            if e.code == 407: step["code"] = "NET_PROXY_407"
        except Exception as e: step["ok"] = False; step["code"] = _classify_url_error(e, p not in ("", "none")); step["error"] = core.redact_url(f"{type(e).__name__}: {e}")[:200]
        step["ms"] = int((time.time() - t) * 1000); out["routes"].append(step)
        if step["ok"]: out["ok"] = True; out["route"] = label; out["proxy"] = p if p != "none" else ""; break
    if not out["ok"]:
        last = out["routes"][-1] if out["routes"] else {}; code = next((r.get("code") for r in out["routes"] if r.get("code") == "NET_PROXY_407"), last.get("code", "NET_TCP_FAIL"))
        out["diagnostic"] = explain(code)
    return out


def human(report):
    lines = [f"OFSI-Connect {report['version']} - {report['url']}"]
    for r in report.get("routes", []):
        lines.append(f"  route {r['route']} ({r['proxy']}) : " + ("OK" if r["ok"] else "ECHEC"))
        for s in r["steps"]: lines.append(f"    - {s['step']:5} {'ok' if s['ok'] else 'ECHEC'}" + (f" ({s['ms']} ms)" if "ms" in s else "") + (f" [{s['code']}]" if s.get("code") and not s["ok"] else ""))
    d = report.get("diagnostic", {})
    lines.append(f"Resultat : {d.get('code')} - {d.get('message')}")
    if d.get("action"): lines.append(f"Action conseillee : {d['action']}")
    for n in report.get("notes", []): lines.append(f"Note : {n['code']} - {n['message']} {n['action']}")
    return "\n".join(lines)


def run(args):
    cfg = core.read_json(args.config, {}) if getattr(args, "config", None) else {}
    url = args.url or os.environ.get("OFSI_COORDINATOR") or cfg.get("coordinator", "")
    if not url:
        core.emit({"ok": False, "diagnostic": explain("NET_URL_INVALID")}, args.json, "Aucune adresse : --url https://... ou --config worker.json"); return core.EXIT_CONFIG
    token = ""
    if getattr(args, "token_file", None):
        try: token = open(args.token_file, encoding="utf-8").read().strip()
        except OSError: pass
    token = token or os.environ.get("OFSI_TOKEN", "")
    proxy = args.proxy if args.proxy else cfg.get("proxy", "")
    rep = diagnose(url, proxy, args.cafile or cfg.get("cafile"), token, args.timeout, not args.no_system_proxy)
    core.emit(rep, args.json, human(rep))
    return core.EXIT_OK if rep["ok"] else core.EXIT_NETWORK
