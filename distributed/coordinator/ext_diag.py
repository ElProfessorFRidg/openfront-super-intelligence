"""Diagnostic distant TYPE et chaine de recuperation bornee (CTRL-06 / CTRL-07 / CTRL-09), lies aux incidents du superviseur (pilot.incident_list).

Cote coordinateur : l'admin demande des diagnostics de la LISTE FERMEE du worker (distributed/worker/diagnostics.py) a UNE machine ; la demande est livree dans la
reponse de claim/heartbeat (`diagnose`), le worker l'execute hors de son thread de calcul et poste le resultat expurge sur /api/v1/worker/diag/result (route
d'extension ouverte aux workers : voir extensions.worker_dispatch). Aucun shell, aucun code, aucun chemin fourni.
Chaine : classe d'incident -> diagnostics a lancer -> verdict -> action bornee proposee (une seule : purge d'une version en cache corrompue, sur demande de l'admin)
ou escalade minimale avec instruction. Un incident n'est JAMAIS « repare » par un diagnostic ni par une reparation : seulement quand une tache de meme genre a
reussi ensuite sur la meme machine (etat `repare verifie` de pilot.incident_list). Machine hors ligne : intervention distante impossible, rien n'est force.
Superviseur (CTRL-07) : `observe_chains` (pure) propose, pour un incident de classe MACHINE recent, de lancer la chaine (`diag_chain`), puis sa reparation bornee (`diag_repair`)
ou signale l'escalade ; pilot.tick les journalise en mode dry (PROPOSEES seulement) et les execute en mode auto dans le budget horaire, annulables (`cancel`). Jamais deux chaines
actives sur la meme machine."""
import json, secrets, threading, time, types

from . import pilot, privacy
from .store import L
from distributed.worker import diagnostics as D

LOCK = threading.Lock()
DOC_LOCK = threading.RLock()            # documents de diagnostic (relivraison / resultat)
MAX_OPEN_PER_WORKER = 3; REDELIVER_S = 90; MAX_SENDS = 3; EXPIRE_S = 900; INDEX_MAX = 300; REPAIR_COOLDOWN_S = 3600; MAX_BODY = 40000
INCIDENT_MAX_AGE_S = 6 * 3600; CHAINS_MAX = 200; ACTIVE_STATES = ("diagnostic_en_attente", "reparation_demandee")
STATUSES = ("ok", "warn", "fail", "timeout", "error", "refused")
# classe d'incident -> diagnostics utiles (ordre). Les classes scientifiques ne sont PAS diagnostiquables a distance : on ne cherche pas de panne la ou il n'y en a pas.
CHAINS = {"oom": ["resources"], "gpu": ["resources", "python"], "disk": ["disk"], "network": ["network"], "env": ["python", "engine", "cache"], "engine": ["engine", "python", "cache"],
          "version": ["cache"], "timeout": ["network", "resources"], "crash": ["resources", "disk", "cache"], "data": [], "diverge": []}
INSTRUCTION = {"disk": "Libérer de l'espace (ou vérifier les droits d'écriture) dans le dossier du worker sur cette machine.",
               "python": "Réparer le runtime de la machine (Updater / Setup, action locale ou administrateur).", "engine": "Réparer le runtime du moteur (Updater / Setup) puis relancer un test.",
               "network": "Vérifier réseau/proxy/pare-feu de la machine ; aucun contournement TLS ou proxy n'est tenté.", "resources": "Fermer des applications ou baisser les limites de mémoire du worker.",
               "cache": "Cache de version corrompu : réparation bornée disponible (voir l'action proposée)."}


def _id(): return "dg_" + secrets.token_hex(6)


def _get(s, cid): return s.kv_get("diag." + cid)


def _put(s, doc): s.kv_set("diag." + doc["cid"], doc)


def _worker(s, wid): return s.q1("SELECT id,name,online,revoked,last_seen FROM workers WHERE id=?", (wid,))


def _index(s, cid=None, opened=None):
    """Index borne des demandes (`diag.index`) et des demandes ouvertes {cid: worker} (`diag.open`, lu a chaque heartbeat : doit rester petit)."""
    with LOCK:
        if cid:
            ix = (s.kv_get("diag.index", []) + [cid])[-INDEX_MAX:]; s.kv_set("diag.index", ix)
        if opened is not None:
            op = s.kv_get("diag.open", {}); cid2, wid = opened
            if wid: op[cid2] = wid
            else: op.pop(cid2, None)
            s.kv_set("diag.open", op)


def request(app, worker, ids, repair=None, repair_args=None, chain=None, actor="admin", now=None):
    s = app.store; now = now or time.time(); w = _worker(s, worker)
    if not w or w["revoked"]: raise ValueError("machine inconnue ou révoquée")
    ids = list(dict.fromkeys(ids or []))
    if not ids or any(i not in D.IDS for i in ids): raise ValueError("diagnostics hors liste fermée : " + ", ".join(D.IDS))
    if repair is not None:
        if repair not in D.REPAIRS: raise ValueError("réparation hors liste fermée : " + ", ".join(D.REPAIRS))
        v = (repair_args or {}).get("version")
        if not isinstance(v, str) or not D.VID_RX.fullmatch(v): raise ValueError("repair_args.version invalide")
        recent = [d for d in list_requests(s, worker=worker, limit=60) if d.get("repair") and d["status"] != "cancelled" and d["created"] > now - REPAIR_COOLDOWN_S]
        if recent: raise ValueError("une réparation a déjà été demandée pour cette machine il y a moins d'une heure : vérifier d'abord qu'une tâche réussit")
    opened = [d for d in list_requests(s, worker=worker, limit=30) if d["status"] in ("pending", "sent")]
    if len(opened) >= MAX_OPEN_PER_WORKER: raise ValueError("trop de demandes ouvertes pour cette machine")
    doc = {"cid": _id(), "worker": worker, "ids": ids, "repair": repair, "repair_args": {"version": repair_args["version"]} if repair else None, "chain": chain, "status": "pending",
           "created": now, "sent_t": 0, "sends": 0, "actor": actor, "result": None, "note": "" if w["online"] else "machine hors ligne : la demande attend son retour (expire après 15 min)"}
    _put(s, doc); _index(s, cid=doc["cid"], opened=(doc["cid"], worker))
    with s.tx() as db: s.event(db, "diag_requested", "info", worker=worker, correlation_id=doc["cid"], ids=ids, repair=repair, actor=actor)
    return doc


def list_requests(s, worker=None, limit=50):
    out = []
    for cid in reversed(s.kv_get("diag.index", [])):
        d = _get(s, cid)
        if d and (not worker or d["worker"] == worker): out.append(d)
        if len(out) >= limit: break
    return out


def worker_response(app, worker_id, resp):
    """Hook claim/heartbeat : ajoute `diagnose` = demandes a executer (livraison au plus MAX_SENDS fois, espacees de REDELIVER_S)."""
    s = app.store; op = s.kv_get("diag.open", {}); mine = [c for c, w in op.items() if w == worker_id]
    if not mine: return
    now = time.time(); out = []
    with DOC_LOCK:                    # lecture-modification-ecriture du document sous verrou : un resultat qui arrive en meme temps n'est jamais ecrase (audit)
      for cid in mine[:MAX_OPEN_PER_WORKER]:
          d = _get(s, cid)
          if not d or d["status"] not in ("pending", "sent"): _index(s, opened=(cid, None)); continue
          if d["status"] == "sent" and now - d["sent_t"] < REDELIVER_S: continue
          if d["sends"] >= MAX_SENDS: d["status"] = "expired"; d["note"] = "aucun résultat après 3 livraisons"; _put(s, d); _index(s, opened=(cid, None)); continue
          d["status"] = "sent"; d["sent_t"] = now; d["sends"] += 1; _put(s, d)
          out.append({"correlation_id": cid, "ids": d["ids"], "repair": d["repair"], "repair_args": d["repair_args"]})
    if out: resp["diagnose"] = out


def _red(t, limit=600): return privacy.redact(D.redact(t, None, limit))          # double expurgation : celle du worker puis celle du coordinateur


def _redact_obj(o):
    try: x = json.loads(_red(json.dumps(o or {}, ensure_ascii=False), MAX_BODY))
    except ValueError: return {"note": "détail illisible après expurgation"}
    return x if isinstance(x, dict) else {}


def _sanitize(body, worker_id):
    """Le worker n'est pas digne de confiance : forme, tailles, listes fermees, et expurgation SUPPLEMENTAIRE cote coordinateur."""
    if len(json.dumps(body)) > MAX_BODY: raise ValueError("résultat trop volumineux")
    res = []
    for r in (body.get("results") or [])[:len(D.IDS)]:
        if r.get("diag") not in D.IDS or r.get("status") not in STATUSES: continue
        det = _redact_obj(r.get("detail"))
        res.append({"diag": r["diag"], "status": r["status"], "detail": det, "recommendation": _red(str(r.get("recommendation", ""))[:300]),
                    "elapsed_s": float(r.get("elapsed_s") or 0), "timeout_s": D.TIMEOUTS[r["diag"]]})
    rep = body.get("repair"); out = {"results": res}
    if isinstance(rep, dict): out["repair"] = {"action": str(rep.get("action"))[:40], "done": bool(rep.get("done")), "reason": _red(str(rep.get("reason", ""))[:200]), "was": _red(str(rep.get("was", ""))[:120])}
    if isinstance(body.get("after"), dict) and body["after"].get("diag") in D.IDS and body["after"].get("status") in STATUSES:
        out["after"] = {"diag": body["after"]["diag"], "status": body["after"]["status"], "detail": _redact_obj(body["after"].get("detail"))}
    return out


def route_result(app, req):
    s = app.store; body = req["body"]; cid = str(body.get("correlation_id") or ""); d = _get(s, cid) if cid.startswith("dg_") else None
    if not d or d["worker"] != req["worker"]: return 404, {"error": "demande inconnue pour cette machine"}
    res = _sanitize(body, req["worker"])
    with DOC_LOCK:                                                                       # meme verrou que la relivraison : transition atomique vers « done »
        d = _get(s, cid)
        if d["status"] == "done": return 200, {"ok": True, "duplicate": True}          # renvoi : jamais compte deux fois
        d["result"] = res; d["status"] = "done"; d["finished"] = time.time(); _put(s, d); _index(s, opened=(cid, None))
    bad = [r["diag"] for r in d["result"]["results"] if r["status"] in ("fail", "timeout")]
    with s.tx() as db: s.event(db, "diag_result", "warning" if bad else "info", worker=req["worker"], correlation_id=cid, failed=bad, repair=(d["result"].get("repair") or {}).get("done"))
    return 200, {"ok": True}


# ---------------------------------------------------------------- chaine de recuperation
def _incident(s, seq):
    for i in pilot.incident_list(s, limit=300)["incidents"]:
        if i["seq"] == seq: return i
    return None


def verdict(cls, results, repair=None):
    """Verdict deterministe a partir des resultats (aucun modele). Retourne {verdict, cause, action, escalate, instruction}."""
    by = {r["diag"]: r for r in results}; bad = [r for r in results if r["status"] in ("fail", "timeout")]; warn = [r for r in results if r["status"] == "warn"]
    if cls in ("data", "diverge"): return {"verdict": "non_diagnostiquable", "cause": "échec scientifique ou données invalides", "action": None, "escalate": True, "instruction": "Décision requise : ne pas relancer à l'identique (voir politique de la classe)."}
    if not results: return {"verdict": "en_attente", "cause": "", "action": None, "escalate": False, "instruction": ""}
    c = by.get("cache")
    if c and c["status"] == "fail" and (c.get("detail") or {}).get("corrupt"):
        v = sorted(c["detail"]["corrupt"])[0]
        return {"verdict": "cause_locale_confirmee", "cause": f"cache de version corrompu ({v})", "action": {"type": "purge_cache_version", "version": v}, "escalate": False,
                "instruction": "Réparation bornée proposée : purge de cette version puis re-téléchargement vérifié (aucune tâche ne doit tourner)."}
    if bad:
        r = bad[0]; esc = r["diag"] in ("disk", "python", "engine", "network", "resources")
        return {"verdict": "cause_locale_confirmee", "cause": f"{r['diag']} : {r['status']}", "action": None, "escalate": esc, "instruction": r.get("recommendation") or INSTRUCTION.get(r["diag"], "")}
    if warn: return {"verdict": "limite_locale", "cause": f"{warn[0]['diag']} : limite proche", "action": None, "escalate": False, "instruction": warn[0].get("recommendation", "")}
    return {"verdict": "aucune_panne_locale", "cause": "tous les diagnostics sont sains", "action": None, "escalate": False,
            "instruction": "Pas de panne locale détectée : comparer aux autres machines (bug commun possible) ou traiter comme échec de tâche ; ne pas relancer en boucle."}


def chain_start(app, seq, actor="admin"):
    s = app.store; inc = _incident(s, int(seq))
    if not inc: raise ValueError("incident inconnu")
    ck = f"diag.chain.{inc['seq']}"; ch = s.kv_get(ck)
    if ch: return chain_view(app, inc["seq"])
    other = active_chain(s, inc["worker"], exclude=inc["seq"], now=time.time()) if inc["worker"] else None
    if other is not None: raise ValueError(f"une chaîne est déjà active sur cette machine (incident {other}) : attendre sa fin ou l'annuler")
    cls = inc.get("class") or "crash"; ids = CHAINS.get(cls, CHAINS["crash"]); ch = {"seq": inc["seq"], "task": inc["task"], "worker": inc["worker"], "class": cls, "ids": ids, "t": time.time(), "requests": [], "actor": actor}
    if ids and inc["worker"]: ch["requests"].append(request(app, inc["worker"], ids, chain=inc["seq"], actor=actor)["cid"])
    s.kv_set(ck, ch); s.kv_set("diag.chains", (s.kv_get("diag.chains", []) + [inc["seq"]])[-CHAINS_MAX:]); return chain_view(app, inc["seq"])


def chain_repair(app, seq, actor="admin"):
    """Execute l'action bornee proposee par le verdict (une seule par chaine). Refus si pas de verdict, machine hors ligne ou action deja demandee."""
    s = app.store; v = chain_view(app, int(seq))
    if v["verdict"].get("action") is None: raise ValueError("aucune réparation proposée par le verdict de cette chaîne")
    if any(r.get("repair") and r["status"] != "cancelled" for r in v["requests"]): raise ValueError("réparation déjà demandée pour cette chaîne : vérifier qu'une tâche réussit")
    w = _worker(s, v["worker"])
    if not w or not w["online"]: raise ValueError("machine hors ligne : intervention distante impossible jusqu'au retour du canal")
    a = v["verdict"]["action"]; d = request(app, v["worker"], ["cache"], repair=a["type"], repair_args={"version": a["version"]}, chain=int(seq), actor=actor)
    ch = s.kv_get(f"diag.chain.{int(seq)}"); ch["requests"].append(d["cid"]); s.kv_set(f"diag.chain.{int(seq)}", ch)
    with s.tx() as db: s.event(db, "diag_repair_requested", "warning", worker=v["worker"], correlation_id=d["cid"], action=a["type"], version=a["version"], actor=actor)
    return chain_view(app, int(seq))


def chain_view(app, seq):
    s = app.store; ch = s.kv_get(f"diag.chain.{int(seq)}")
    if not ch: raise ValueError("pas de chaîne pour cet incident (POST /api/v1/x/diag/chain)")
    reqs = [_get(s, c) for c in ch["requests"]]; reqs = [r for r in reqs if r]
    diag_results = []
    for r in reqs:
        if r["status"] == "done" and not r.get("repair"): diag_results = r["result"]["results"]
    v = verdict(ch["class"], diag_results) if (diag_results or ch["class"] in ("data", "diverge")) else verdict(ch["class"], [])
    rep = next((r for r in reqs if r.get("repair") and r["status"] == "done"), None); inc = _incident(s, ch["seq"]); w = _worker(s, ch["worker"]) if ch["worker"] else None
    if not ch["ids"] and ch["class"] not in ("data", "diverge"): state = "sans_diagnostic"
    elif inc and inc["state"] == "repare verifie": state = "repare verifie"
    elif rep: state = "reparation_faite_a_verifier" if (rep["result"].get("repair") or {}).get("done") else "reparation_sans_effet"
    elif any(r.get("repair") and r["status"] in ("pending", "sent") for r in reqs): state = "reparation_demandee"
    elif diag_results or v["verdict"] == "non_diagnostiquable": state = "diagnostique"
    elif reqs and all(r["status"] == "expired" for r in reqs): state = "injoignable"
    elif reqs and all(r["status"] == "cancelled" for r in reqs): state = "annulee"
    else: state = "diagnostic_en_attente"
    note = {"repare verifie": "une tâche de même genre a réussi ensuite sur cette machine",
            "reparation_faite_a_verifier": "réparation exécutée, PAS ENCORE vérifiée : attendre qu'une tâche de même genre réussisse sur cette machine",
            "annulee": "chaîne annulée (décision du superviseur annulée) : aucune nouvelle demande automatique pour cet incident",
            "injoignable": "machine hors ligne ou muette : intervention distante impossible tant que le canal n'est pas revenu"}.get(state, "")
    return {"seq": ch["seq"], "task": ch["task"], "worker": ch["worker"], "worker_online": bool(w and w["online"]), "class": ch["class"], "planned": ch["ids"], "state": state, "note": note,
            "verdict": v, "requests": [{k: r[k] for k in ("cid", "ids", "repair", "status", "created", "sends", "note", "result") if k in r} for r in reqs],
            "incident_state": inc["state"] if inc else None}


# ---------------------------------------------------------------- supervision (CTRL-07)
def _app(s): return types.SimpleNamespace(store=s)


def _busy(s, wid): return bool(s.q1("SELECT 1 FROM tasks WHERE lease_worker=? AND status IN ('leased','running','suspending')", (wid,)))


def active_chain(s, worker, exclude=None, now=None):
    """Seq d'une chaine encore ACTIVE sur cette machine (diagnostic ou reparation en vol, ou reparation proposee < 1 h non encore demandee), sinon None."""
    now = now or time.time(); app = _app(s)
    for seq in reversed(s.kv_get("diag.chains", [])[-30:]):
        if seq == exclude: continue
        ch = s.kv_get(f"diag.chain.{seq}")
        if not ch or ch["worker"] != worker: continue
        v = chain_view(app, seq)
        if v["state"] in ACTIVE_STATES or (v["state"] == "diagnostique" and v["verdict"].get("action") and now - ch["t"] < REPAIR_COOLDOWN_S): return seq
    return None


def observe_chains(s, now=None):
    """Propositions PURES du superviseur : une par machine au plus, incidents de classe machine recents non verifies, machine en ligne et libre."""
    now = now or time.time(); app = _app(s); out = []; seen = set()
    for inc in pilot.incident_list(s, 50, now)["incidents"]:
        w = inc["worker"]; cls = inc.get("class") or "crash"; seq = inc["seq"]
        if not w or inc.get("scope") != "machine" or not CHAINS.get(cls) or inc["state"] == "repare verifie" or now - inc["t"] > INCIDENT_MAX_AGE_S: continue
        wk = _worker(s, w)
        if not wk or wk["revoked"] or not wk["online"]: continue                        # machine hors ligne : intervention distante impossible, rien n'est force
        ch = s.kv_get(f"diag.chain.{seq}")
        if not ch:
            if w not in seen and active_chain(s, w, now=now) is None:
                seen.add(w)
                out.append({"kind": "diag_chain", "subject": f"incident:{seq}", "reason": f"incident {seq} (classe {cls}) sur {wk['name']} : lancer la chaîne de diagnostic {', '.join(CHAINS[cls])}",
                            "detail": {"seq": seq, "worker": w, "class": cls, "plan": CHAINS[cls]}, "action": {"type": "diag_chain", "seq": seq}})
            continue
        v = chain_view(app, seq); a = v["verdict"].get("action")
        if v["state"] == "diagnostique" and a and not _busy(s, w):
            out.append({"kind": "diag_repair", "subject": f"chain:{seq}", "reason": f"chaîne {seq} : {v['verdict']['cause']} -> réparation bornée {a['type']} ({a['version']})",
                        "detail": {"seq": seq, "worker": w, "action": a}, "action": {"type": "diag_repair", "seq": seq}})
        elif v["state"] in ("diagnostique", "reparation_sans_effet", "injoignable") and (v["verdict"].get("escalate") or v["state"] != "diagnostique"):
            out.append({"kind": "diag_escalation", "subject": f"chain:{seq}", "reason": f"chaîne {seq} ({v['state']}) : {v['verdict'].get('cause') or v['note']} : {v['verdict'].get('instruction') or v['note']}",
                        "detail": {"seq": seq, "worker": w, "state": v["state"]}, "action": None})
    return out


def cancel(app, seq, what="all", actor="admin"):
    """Annule les demandes de la chaine pas encore executees (pending/sent) : `all` ou seulement `repair`. Refus si rien d'annulable (deja terminee)."""
    s = app.store; ch = s.kv_get(f"diag.chain.{int(seq)}")
    if not ch: raise ValueError("pas de chaîne pour cet incident")
    n = 0
    for cid in ch["requests"]:
        d = _get(s, cid)
        if d and d["status"] in ("pending", "sent") and (what == "all" or d.get("repair")):
            d["status"] = "cancelled"; d["note"] = f"annulée par {actor}"; _put(s, d); _index(s, opened=(cid, None)); n += 1
            with s.tx() as db: s.event(db, "diag_cancelled", "warning", worker=d["worker"], correlation_id=cid, actor=actor)
    if not n: raise ValueError("aucune demande annulable : déjà exécutée ou expirée")
    return n


# ---------------------------------------------------------------- routes admin
def r_request(app, req):
    b = req["body"]; d = request(app, b.get("worker", ""), b.get("ids"), b.get("repair"), b.get("repair_args"), actor="admin"); return 200, {"request": d}


def r_chain_start(app, req): return 200, chain_start(app, req["body"].get("seq"))


def r_chain_repair(app, req): return 200, chain_repair(app, req["body"].get("seq"))


def r_chain_get(app, req):
    q = req["qs"].get("seq", [None])[0]
    if q is None: raise ValueError("seq requis")
    return 200, chain_view(app, int(q))


def r_list(app, req):
    wid = req["qs"].get("worker", [None])[0]; return 200, {"allowlist": {"diagnostics": D.IDS, "repairs": D.REPAIRS, "timeouts_s": D.TIMEOUTS, "chains": CHAINS}, "requests": list_requests(app.store, wid, 50)}


ROUTES = [("POST", r"/api/v1/x/diag/request", r_request), ("POST", r"/api/v1/x/diag/chain", r_chain_start), ("POST", r"/api/v1/x/diag/repair", r_chain_repair),
          ("GET", r"/api/v1/x/diag/chain", r_chain_get), ("GET", r"/api/v1/x/diag/list", r_list)]
WORKER_ROUTES = [("POST", r"/api/v1/worker/diag/result", route_result)]


def tick(app):
    """Expire les demandes jamais livrees/repondues (machine eteinte) : leur chaine passe en `injoignable` ; rien n'est force."""
    s = app.store; now = time.time()
    for cid in list(s.kv_get("diag.open", {})):
        d = _get(s, cid)
        if not d or d["status"] not in ("pending", "sent"): _index(s, opened=(cid, None)); continue
        if now - d["created"] > EXPIRE_S:
            d["status"] = "expired"; d["note"] = "aucune réponse de la machine dans le délai : intervention distante impossible"; _put(s, d); _index(s, opened=(cid, None))
            with s.tx() as db: s.event(db, "diag_expired", "warning", worker=d["worker"], correlation_id=cid)
