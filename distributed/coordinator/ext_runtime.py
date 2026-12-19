"""Installation / reparation DISTANTE du runtime d'une machine (venv Python + PyTorch CPU/CUDA + Node + moteur OpenFront) et VRAI statut systeme rapporte par le worker.

- Admin : POST /api/v1/x/runtime/<worker>/install {variant?, repair?} cree une demande ; elle est livree dans la reponse claim/heartbeat (`runtime_install`, comme
  `diagnose`) ; le worker l'execute dans un THREAD (distributed/exe/runtime.Installer, dossier du worker), envoie sa progression par lots sur
  /api/v1/worker/runtime/progress puis le resultat sur /api/v1/worker/runtime/result, met a jour worker.json (runtime_root) et redemarre.
- Le worker refuse si une tache tourne (mettre la machine en pause d'abord) : la demande passe en `refused` avec la raison.
- Journal borne (LOG_MAX lignes de LINE_MAX caracteres), expurge deux fois (worker puis coordinateur : chemins personnels, secrets, adresses privees).
- Statut systeme (`system`) : envoye dans le hello et toutes les ~5 min (route /api/v1/worker/runtime/system) ; champs en liste blanche. Ancien worker : rien, l'interface
  affiche « inconnu ».
- Fin : evenement `runtime_install_ok` (info) ou `runtime_install_failed` (attention). Machine muette : demande expiree (non livree) ou echec « machine muette ».
- PAS DE FAUX SUCCES : une installation dont le test reel passe mais qui ne donne pas ce qui etait attendu finit `degraded` (« Terminee avec reserve »,
  evenement `runtime_install_degraded` a traiter dans Interventions) : repli CPU alors qu'un GPU NVIDIA est present (raison du choix + conseil), worker
  qui ne se reconnecte pas RETURN_S apres le redemarrage qui suit l'installation, ou worker revenu sur un autre runtime que celui installe."""
import json, re, secrets, threading, time

from . import privacy
from distributed.worker import diagnostics as D

LOCK = threading.RLock()
VARIANTS = ("cpu", "cu132", "cu130", "cu129", "cu128", "cu126", "cu121")      # = runtime.CUDA_MATRIX + cpu (verifie par un test)
STEPS = ("venv", "pip", "node", "engine", "npm")
LOG_MAX = 400; LINE_MAX = 300; BATCH_MAX = 200; BODY_MAX = 64000; JOBS_KEEP = 10
REDELIVER_S = 90; MAX_SENDS = 3; EXPIRE_S = 900; STALE_S = 20 * 60
ACTIVE = ("pending", "sent", "running")
OK_STATES = ("done", "degraded")                  # runtime installe et teste (degraded : avec une reserve a traiter)
RETURN_S = 600                                        # delai pour que le worker se reconnecte apres le redemarrage qui suit l'installation
AS_MODES = ("task", "user", "none", "error", "unsupported")
LAUNCH = ("service", "tache", "console", "inconnu")              # = worker/deploy.MODES (mode de lancement reel, jamais devine)
_STEP_RX = re.compile(r"^\s*\[(venv|pip|node|engine|npm)\]")


def _red(t, n=LINE_MAX): return privacy.redact(D.redact(str(t), None, n))[:n]


def _w(s, wid): return s.q1("SELECT id,name,online,revoked FROM workers WHERE id=?", (wid,))


def _wdoc(s, wid): return s.kv_get("rt.w." + wid, {}) or {}


def _job(s, jid): return s.kv_get("rt.job." + jid) if isinstance(jid, str) and jid.startswith("rt_") else None


def _compact(j):
    if not j: return None
    r = j.get("result") or {}
    return {"job": j["jid"], "status": j["status"], "variant": j.get("variant") or r.get("variant") or "", "repair": j.get("repair", False), "step": j.get("step", ""),
            "last": (j.get("log") or [""])[-1] if j.get("log") else "", "error": j.get("error", "") or r.get("error", ""), "created": j["created"], "updated": j.get("updated", j["created"]),
            "smoke_ok": (r.get("smoke") or {}).get("ok") if r else None, "warning": j.get("warning", "")}


def _save(s, j):
    """Ecrit la demande et le resume de la machine (lu par /status : une seule lecture kv par machine)."""
    j["updated"] = time.time(); s.kv_set("rt.job." + j["jid"], j)
    with LOCK:
        d = _wdoc(s, j["worker"]); jobs = d.get("jobs", [])
        if j["jid"] not in jobs: jobs = (jobs + [j["jid"]])[-JOBS_KEEP:]
        d["jobs"] = jobs; d["job"] = _compact(j); s.kv_set("rt.w." + j["worker"], d)
        op = s.kv_get("rt.open", {}) or {}
        if j["status"] in ACTIVE: op[j["jid"]] = j["worker"]
        else: op.pop(j["jid"], None)
        s.kv_set("rt.open", op)


def _finish(s, j, status, error="", attention=None):
    j["status"] = status; j["error"] = _red(error, 1500) if error else j.get("error", ""); j["finished"] = time.time(); _save(s, j)
    ok = status in OK_STATES; att = (status != "done" and status != "cancelled") if attention is None else attention
    with s.tx() as db:
        if ok:
            try:
                import distributed.coordinator.planner as _P
                _P.clear_exclusions_db(db, j["worker"], "runtime installé/réparé depuis le tableau de bord")
            except Exception: pass
        s.event(db, {"done": "runtime_install_ok", "degraded": "runtime_install_degraded"}.get(status, "runtime_install_failed"), "info" if status == "done" else "warning",
                worker=j["worker"], attention=att, correlation_id=j["jid"], status=status, variant=j.get("variant") or (j.get("result") or {}).get("variant", ""),
                error=(j.get("error") or "")[:300], warning=(j.get("warning") or "")[:400])


def _degrade(s, j, warning, event=True):
    """Ajoute une reserve a une installation deja finie (retour du worker manque ou runtime non applique) : statut `degraded` + evenement d'attention."""
    w = _red(warning, 600); prev = j.get("warning") or ""
    j["warning"] = (prev + " | " + w)[:1200] if prev and w not in prev else (prev or w)
    if j["status"] == "degraded" or not event: _save(s, j); return
    if j["status"] == "done": _finish(s, j, "degraded", attention=True)


_CHOICE_RX = re.compile(r"variante choisie : (\w+) \((.*)\)\s*$")


def _driver_advice(reason, gpus):
    r = (reason or "").lower()
    if "pilote" in r and ("ancien" in r or "exige" in r): return "mettez à jour le pilote NVIDIA (version récente) puis relancez « Installer le moteur » en variante automatique"
    if "publiee" in r or "publiees" in r: return "aucune roue PyTorch CUDA pour ce Python/ce pilote : mettez à jour le pilote NVIDIA, sinon signalez-le (verrou torch à revoir)"
    if "hors ligne" in r or "proxy" in r: return "la disponibilité des roues CUDA n'a pas pu être vérifiée (réseau/proxy) : relancez l'installation une fois le réseau OK"
    return "mettez à jour le pilote NVIDIA puis relancez « Installer le moteur » en variante automatique"


def _cpu_fallback_warning(j, res, sysb, log):
    """Test reel OK en CPU alors qu'un GPU NVIDIA est present et que le CPU n'a pas ete demande explicitement : c'est un repli, pas un succes complet."""
    if res.get("variant") != "cpu" or j.get("requested") == "cpu": return ""
    gpus = [g for g in ((sysb or {}).get("gpus") or []) if isinstance(g, dict) and g.get("name")]
    if not gpus: return ""
    reason = res.get("reason") or ""
    if not reason:
        for l in reversed(log or []):
            m = _CHOICE_RX.search(l)
            if m and m.group(1) == "cpu": reason = m.group(2); break
    g = gpus[0]
    return (f"GPU {g['name']}" + (f" (pilote {g['driver']})" if g.get("driver") else "") + " présent mais PyTorch installé en CPU"
            + (f" : {reason}" if reason else "") + f". Le PC calcule SANS GPU -> {_driver_advice(reason, gpus)}.")


def active_job(s, wid):
    for jid in reversed(_wdoc(s, wid).get("jobs", [])):
        j = _job(s, jid)
        if j and j["status"] in ACTIVE: return j
    return None


def request(app, wid, variant=None, repair=False, actor="admin"):
    s = app.store; w = _w(s, wid)
    if not w or w["revoked"]: raise ValueError("machine inconnue ou révoquée")
    variant = (variant or "").strip().lower() or None
    if variant in ("auto",): variant = None
    if variant is not None and variant not in VARIANTS: raise ValueError("variante inconnue : " + ", ".join(VARIANTS) + " (ou vide = choix automatique selon le pilote NVIDIA)")
    if active_job(s, wid): raise ValueError("une installation est déjà en cours ou en attente pour cette machine")
    j = {"jid": "rt_" + secrets.token_hex(6), "worker": wid, "variant": variant, "requested": variant or "auto", "repair": bool(repair), "status": "pending", "created": time.time(), "sent_t": 0, "sends": 0,
         "actor": actor, "step": "", "log": [], "lines_total": 0, "result": None, "error": "",
         "note": "" if w["online"] else "machine hors ligne : la demande attend son retour (expire après 15 min)"}
    _save(s, j)
    with s.tx() as db: s.event(db, "runtime_install_requested", "info", worker=wid, correlation_id=j["jid"], variant=variant or "auto", repair=bool(repair), actor=actor)
    return j


def cancel(app, wid):
    s = app.store; j = active_job(s, wid)
    if not j or j["status"] not in ("pending", "sent"): raise ValueError("rien à annuler : aucune demande en attente (une installation commencée se termine sur la machine)")
    _finish(s, j, "cancelled", "annulée par l'administrateur", attention=False); return _compact(j)


# ---------------------------------------------------------------- hooks worker
def worker_response(app, worker_id, resp):
    s = app.store; op = s.kv_get("rt.open", {}) or {}
    mine = [jid for jid, w in op.items() if w == worker_id]
    if not mine: return
    now = time.time()
    with LOCK:
        j = _job(s, mine[-1])
        if not j or j["status"] not in ("pending", "sent"): return
        if j["status"] == "sent" and now - j["sent_t"] < REDELIVER_S: return
        if j["sends"] >= MAX_SENDS: _finish(s, j, "expired", "aucune réponse de la machine après 3 livraisons (agent trop ancien ?)"); return
        j["status"] = "sent"; j["sent_t"] = now; j["sends"] += 1; _save(s, j)
    resp["runtime_install"] = {"job": j["jid"], "variant": j["variant"], "repair": j["repair"]}


def _clean_system(b):
    if not isinstance(b, dict): return None
    rt = b.get("runtime") if isinstance(b.get("runtime"), dict) else {}
    v = str(rt.get("variant") or "")
    out = {"runtime": {"present": bool(rt.get("present")), "variant": v if v in VARIANTS else "", "torch": _red(rt.get("torch") or "", 40), "cuda": bool(rt.get("cuda")),
                       "smoke_ok": rt.get("smoke_ok") if isinstance(rt.get("smoke_ok"), bool) else None, "installed": _red(rt.get("installed") or "", 32),
                       "node": _red(rt.get("node") or "", 16), "smoke": [{"name": _red(c.get("name", ""), 30), "ok": bool(c.get("ok"))} for c in (rt.get("smoke") or [])[:8] if isinstance(c, dict)]}}
    e = b.get("engine") if isinstance(b.get("engine"), dict) else {}
    out["engine"] = {"ok": bool(e.get("ok")), "error": _red(e.get("error") or "", 160)}
    out["gpus"] = [{"name": _red(g.get("name", ""), 60), "driver": _red(g.get("driver", ""), 20), "vram_gb": g.get("vram_gb") if isinstance(g.get("vram_gb"), (int, float)) else None}
                   for g in (b.get("gpus") or [])[:4] if isinstance(g, dict)]
    a = b.get("autostart") if isinstance(b.get("autostart"), dict) else {}
    out["autostart"] = {"mode": a.get("mode") if a.get("mode") in AS_MODES else "", "admin": bool(a.get("admin")), "detail": _red(a.get("detail") or "", 160)}
    out["launch"] = b.get("launch") if b.get("launch") in LAUNCH else "inconnu"
    for k, n in (("agent", 12), ("exe", 12), ("os", 60), ("python", 20)): out[k] = _red(b.get(k) or "", n)
    li = b.get("launch_info") if isinstance(b.get("launch_info"), dict) else {}
    ll = li.get("last_launch") if isinstance(li.get("last_launch"), dict) else {}
    num = lambda v: v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 10**6 else None
    out["launch_info"] = {"user": _red(li.get("user") or "", 32), "session": num(li.get("session")), "admin": bool(li.get("admin")),
                          "last": {"t": _red(ll.get("t") or "", 32), "how": _red(ll.get("how") or "", 60), "user": _red(ll.get("user") or "", 32), "session": num(ll.get("session"))},
                          "per_user_install": bool(li.get("per_user_install")), "other_accounts": num(li.get("other_accounts")),
                          "other_accounts_with_ofsi": num(li.get("other_accounts_with_ofsi")),
                          "machine_wide": [_red(str(x), 80) for x in (li.get("machine_wide") or [])[:5]], "error": _red(li.get("error") or "", 80)} if li else {}
    pr = b.get("profile") if isinstance(b.get("profile"), dict) else {}
    nn = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    out["profile"] = {"requested": _red(pr.get("requested") or "", 16), "profile": _red(pr.get("profile") or "", 16), "cores": nn(pr.get("cores")), "max_ram_gb": nn(pr.get("max_ram_gb")),
                      "use_gpu": bool(pr.get("use_gpu")), "reduced": bool(pr.get("reduced")), "reasons": [_red(x, 120) for x in (pr.get("reasons") or [])[:4]],
                      "slots": nn(pr.get("slots"))} if pr else {}
    out["remote_commands"] = b.get("remote_commands") is True; out["remote_commands_locked"] = b.get("remote_commands_locked") is True
    out["t"] = time.time(); return out


def _store_system(s, wid, sysb):
    c = _clean_system(sysb)
    if c is None: return False
    with LOCK:
        d = _wdoc(s, wid); d["system"] = c; s.kv_set("rt.w." + wid, d)
    return True


def worker_hello(app, worker_id, body):
    s = app.store
    if isinstance(body.get("system"), dict): _store_system(s, worker_id, body["system"])
    j = active_job(s, worker_id)
    if j and j["status"] == "running" and time.time() - j.get("updated", 0) > 5:      # le worker a redemarre sans transmettre de resultat : installation interrompue
        _finish(s, j, "failed", "le worker a redémarré pendant l'installation (arrêt, plantage ou coupure) : relancer « Réparer »")
    _check_return(s, worker_id, body.get("system") if isinstance(body.get("system"), dict) else None)


def _check_return(s, wid, sysb, now=None):
    """Retour du worker apres le redemarrage qui suit une installation reussie : on verifie qu'il tourne VRAIMENT sur le runtime installe."""
    now = now or time.time(); aw = s.kv_get("rt.await", {}) or {}; sysb = _clean_system(sysb) if sysb else None
    for jid in [k for k, w in aw.items() if w == wid]:
        with LOCK:
            j = _job(s, jid); aw = s.kv_get("rt.await", {}) or {}; aw.pop(jid, None); s.kv_set("rt.await", aw)
            if not j or j["status"] not in OK_STATES: continue
            late = j.get("return_lost"); j["returned"] = now
            rt = ((sysb or {}).get("runtime") or {}) if sysb else {}
            want = (j.get("result") or {}).get("variant") or j.get("variant") or ""
            got = str(rt.get("variant") or "")
            if late: j["note"] = f"worker revenu {int((now - j.get('finished', now)) // 60)} min après le redémarrage"
            if sysb and want and got and got != want:
                _degrade(s, j, f"après redémarrage le worker utilise le runtime « {got} » et non « {want} » installé (worker.json non relu ? runtime_root modifié à la main ?) : relancer « Réparer »")
            elif sysb and want and want != "cpu" and rt.get("cuda") is False:
                _degrade(s, j, f"runtime {want} installé mais PyTorch ne voit pas le GPU après le redémarrage (GPU désactivé, en veille ou mode graphique intégré ?)")
            else: _save(s, j)


def r_progress(app, req):
    s = app.store; b = req["body"] or {}
    if len(json.dumps(b)) > BODY_MAX: return 413, {"error": "lot trop volumineux"}
    with LOCK:
        j = _job(s, str(b.get("job") or ""))
        if not j or j["worker"] != req["worker"]: return 404, {"error": "demande inconnue pour cette machine"}
        if j["status"] not in ACTIVE: return 200, {"ok": True, "ignored": j["status"]}
        st = b.get("state")
        if st == "refused":
            j["result"] = None; _finish(s, j, "refused", str(b.get("reason") or "refusée par la machine"), attention=False); return 200, {"ok": True}
        lines = [_red(l) for l in (b.get("lines") or [])[:BATCH_MAX] if isinstance(l, str)]
        for l in lines:
            m = _STEP_RX.match(l)
            if m: j["step"] = m.group(1)
        if b.get("step") in STEPS: j["step"] = b["step"]
        if isinstance(b.get("variant"), str) and b["variant"] in VARIANTS: j["variant"] = b["variant"]
        j["log"] = (j.get("log", []) + lines)[-LOG_MAX:]; j["lines_total"] = j.get("lines_total", 0) + len(lines); j["status"] = "running"; _save(s, j)
    return 200, {"ok": True}


def r_result(app, req):
    s = app.store; b = req["body"] or {}
    if len(json.dumps(b)) > BODY_MAX: return 413, {"error": "résultat trop volumineux"}
    with LOCK:
        j = _job(s, str(b.get("job") or ""))
        if not j or j["worker"] != req["worker"]: return 404, {"error": "demande inconnue pour cette machine"}
        if j["status"] not in ACTIVE: return 200, {"ok": True, "duplicate": True}
        sm = b.get("smoke") if isinstance(b.get("smoke"), dict) else {}
        res = {"ok": bool(b.get("ok")), "variant": b.get("variant") if b.get("variant") in VARIANTS else (j.get("variant") or ""), "reason": _red(b.get("reason") or "", 300),
               "steps": [{"step": x.get("step"), "seconds": float(x.get("seconds") or 0)} for x in (b.get("steps") or [])[:5] if isinstance(x, dict) and x.get("step") in STEPS],
               "smoke": {"ok": bool(sm.get("ok")), "checks": [{"name": _red(c.get("name", ""), 30), "ok": bool(c.get("ok")), "detail": _red(c.get("detail", ""), 200)}
                                                              for c in (sm.get("checks") or [])[:8] if isinstance(c, dict)]} if sm else None,
               "error": _red(b.get("error") or "", 1500), "tail": [_red(l) for l in (b.get("tail") or [])[-40:] if isinstance(l, str)], "restart": bool(b.get("restart")),
               "warning": _red(b.get("warning") or "", 600)}
        j["result"] = res
        if res["variant"]: j["variant"] = res["variant"]
        sysb = _clean_system(b.get("system")) if isinstance(b.get("system"), dict) else None
        if sysb is None: sysb = _wdoc(s, j["worker"]).get("system")
        warn = res["warning"] or (_cpu_fallback_warning(j, res, sysb, (j.get("log") or []) + res["tail"]) if res["ok"] else "")
        if res["ok"] and res["restart"]:                     # le worker va redemarrer : son retour (hello) est attendu et verifie (_check_return / tick)
            aw = s.kv_get("rt.await", {}) or {}; aw[j["jid"]] = j["worker"]; s.kv_set("rt.await", aw)
        if res["ok"] and warn: j["warning"] = warn; _finish(s, j, "degraded")
        elif res["ok"]: _finish(s, j, "done")
        else: _finish(s, j, "failed", res["error"] or "échec du test réel (voir le détail)")
    if isinstance(b.get("system"), dict): _store_system(s, req["worker"], b["system"])
    return 200, {"ok": True}


def r_system(app, req):
    b = req["body"] or {}
    if len(json.dumps(b)) > BODY_MAX: return 413, {"error": "trop volumineux"}
    return (200, {"ok": True}) if _store_system(app.store, req["worker"], b.get("system")) else (400, {"error": "system attendu"})


# ---------------------------------------------------------------- vues / routes admin
def view(app, wid, lines=200):
    s = app.store; w = _w(s, wid)
    if not w: raise ValueError("machine inconnue")
    d = _wdoc(s, wid); jobs = [_job(s, x) for x in reversed(d.get("jobs", []))]; jobs = [x for x in jobs if x]
    cur = jobs[0] if jobs else None; n = max(1, min(int(lines or 200), LOG_MAX))
    job = None
    if cur:
        job = {k: cur.get(k) for k in ("jid", "status", "variant", "requested", "repair", "step", "created", "updated", "finished", "sends", "note", "error", "warning", "result",
                                       "lines_total", "actor", "returned")}
        job["log"] = (cur.get("log") or [])[-n:]
    return {"worker": wid, "name": w["name"], "online": bool(w["online"]), "system": d.get("system"), "job": job, "history": [_compact(x) for x in jobs[1:6]],
            "variants": list(VARIANTS), "rules": {"log_max": LOG_MAX, "expire_s": EXPIRE_S, "stale_s": STALE_S}}


def decorate_workers(app, ws):
    """Hook de /status : ajoute `system` (statut rapporte) et `runtime_job` (resume de la derniere installation) a chaque machine."""
    for w in ws:
        d = _wdoc(app.store, w["id"])
        if d.get("system"): w["system"] = d["system"]
        if d.get("job"): w["runtime_job"] = d["job"]


def r_install(app, req):
    b = req["body"] or {}; j = request(app, req["match"].group(1), b.get("variant"), bool(b.get("repair")))
    return 200, {"job": _compact(j), "message": "Demande envoyée : elle part avec le prochain contact de la machine (≤ ~20 s si elle est en ligne)."}


def r_cancel(app, req): return 200, {"job": cancel(app, req["match"].group(1))}


def r_get(app, req): return 200, view(app, req["match"].group(1), (req["qs"].get("lines") or [200])[0])


ROUTES = [("POST", r"/api/v1/x/runtime/([\w-]+)/install", r_install), ("POST", r"/api/v1/x/runtime/([\w-]+)/cancel", r_cancel), ("GET", r"/api/v1/x/runtime/([\w-]+)", r_get)]
WORKER_ROUTES = [("POST", r"/api/v1/worker/runtime/progress", r_progress), ("POST", r"/api/v1/worker/runtime/result", r_result), ("POST", r"/api/v1/worker/runtime/system", r_system)]


def tick(app):
    """Machine muette : demande jamais livree -> `expired` ; installation sans nouvelle ligne depuis STALE_S -> `failed` (le worker ecrit au moins toutes les 30 s)."""
    s = app.store; now = time.time()
    for jid in list((s.kv_get("rt.open", {}) or {}).keys()):
        with LOCK:
            j = _job(s, jid)
            if not j or j["status"] not in ACTIVE:
                op = s.kv_get("rt.open", {}) or {}; op.pop(jid, None); s.kv_set("rt.open", op); continue
            if j["status"] in ("pending", "sent") and now - j["created"] > EXPIRE_S: _finish(s, j, "expired", "aucune réponse de la machine dans le délai (hors ligne ?) : intervention distante impossible")
            elif j["status"] == "running" and now - j.get("updated", j["created"]) > STALE_S: _finish(s, j, "failed", f"machine muette depuis {STALE_S // 60} min pendant l'installation")
    for jid, wid in list((s.kv_get("rt.await", {}) or {}).items()):         # installation reussie puis redemarrage : le worker doit revenir
        with LOCK:
            j = _job(s, jid)
            if not j or j["status"] not in OK_STATES or j.get("returned"):
                aw = s.kv_get("rt.await", {}) or {}; aw.pop(jid, None); s.kv_set("rt.await", aw); continue
            if j.get("return_lost") or now - j.get("finished", now) < RETURN_S: continue
            j["return_lost"] = now
            _degrade(s, j, f"le worker ne s'est pas reconnecté {RETURN_S // 60} min après le redémarrage qui suit l'installation : sur le PC, `OFSI-Setup status` "
                           "(« worker PID None » = worker bloqué ou planté) puis `OFSI-Setup stop --force` et `OFSI-Setup start` ; journaux : `OFSI-Setup journaux on`")
