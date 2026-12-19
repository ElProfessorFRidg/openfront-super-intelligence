"""Autonomie scientifique bornee du coordinateur (roadmap 03 : CTRL-14 rapport periodique, CTRL-02 propositions de campagnes). Point d'extension : voir extensions.py.

CTRL-14 : un rapport COMPACT est genere periodiquement par le coordinateur (aucun modele de langage) : deltas depuis le rapport precedent (taches terminees, incidents,
decisions du superviseur), gains / regressions / resultats non concluants des campagnes avec intervalle de confiance (Wilson, sur la part des paires discordantes gagnees par le
candidat), nouvelles propositions et leurs couts ESTIMES. Le rapport complet est stocke PRIVE (base du coordinateur, jamais publie par le publieur) ; le resume PUBLIC est une
allowlist de nombres, passee par la porte de publication `privacy.Gate` : au moindre constat (chemin, secret, adresse privee), il est retenu et non servi. Un resultat nul ou negatif
est rapporte tel quel, sans « promotion » trompeuse. Ce module ne modifie ni journal, ni PR, ni main : il rapporte.

CTRL-02 : a partir des RESULTATS (agregats des campagnes terminees), propose des campagnes (PROPOSITIONS seulement : jamais creees ni lancees ici ; seule la route admin
`.../accept` les cree, apres revalidation complete par ext_campaigns) :
  - `extension_non_concluante` : mesure appariee ni significative ni en regression -> meme comparaison sur des graines DISJOINTES, plus de shards ;
  - `confirmation_manquante` : criteres de promotion atteints sans confirmation independante prevue -> nouvelle mesure appariee sur des graines disjointes.
Chaque proposition passe par `ext_campaigns.validate` (apercu : cout estime, budget derive, refus eventuels visibles) ; une proposition invalide est conservee AVEC ses erreurs."""
import json, math, time

from . import pilot, privacy, ext_campaigns as C
from .store import J, L
from ..common.protocol import fingerprint

REPORT_EVERY_S = 24 * 3600; SCAN_EVERY_S = 600; REPORTS_MAX = 60; PROPOSALS_MAX = 100; PENDING_MAX = 10; MAX_DEPTH = 2; BUDGET_MARGIN = 1.2
KIND_TITLE = {"extension_non_concluante": "Extension", "confirmation_manquante": "Confirmation indépendante"}


def _cfg(s): return {"every_s": int((s.kv_get("autonomy.config", {}) or {}).get("report_every_s", REPORT_EVERY_S))}


# ---------------------------------------------------------------- resultats des campagnes
def classify_paired(agg, alpha):
    """gain | regression | non_concluant (selon les criteres preenregistres de la campagne), avec IC95 Wilson de la part des paires discordantes gagnees par le candidat."""
    b, c = int(agg.get("b_only", 0)), int(agg.get("a_only", 0)); net = b - c; p = agg.get("p", 1.0)
    kind = "gain" if net > 0 and p < alpha else "regression" if net < 0 and p < alpha else "non_concluant"
    return {"classe": kind, "net_wins": net, "p": round(p, 4), "n": agg.get("n"), "discordantes": b + c, "ic95_part_candidat": C.wilson(b, b + c)}


def campaign_results(s):
    C._ensure(s); out = []
    for c in s.q("SELECT id,title,status,updated,plan,state FROM campaigns ORDER BY created"):
        plan = L(c["plan"], {}) or {}; st = L(c["state"], {}) or {}; ag = st.get("aggregates") or {}; alpha = (plan.get("promotion") or {}).get("alpha", 0.05); rows = []
        for stage in ("paired", "confirm"):
            if stage in ag: rows.append({"stage": stage, **classify_paired(ag[stage], alpha)})
        if "collect" in ag: rows.append({"stage": "collect", "classe": "mesure", "n": ag["collect"]["n"], "winrate": ag["collect"]["winrate"], "ic95": ag["collect"]["ci95"]})
        if rows: out.append({"id": c["id"], "title": c["title"], "status": c["status"], "updated": c["updated"], "verdict": st.get("verdict"), "resultats": rows})
    return out


# ---------------------------------------------------------------- CTRL-14 : rapport
def build_report(app, now=None, persist=True):
    s = app.store; now = now or time.time(); prev = latest(s); t0 = prev["t"] if prev else now - _cfg(s)["every_s"]
    tasks = {}
    for r in s.q("SELECT kind,status,COUNT(*) n,SUM(gpu_seconds) g,SUM(cpu_seconds) c,SUM(est_cost) e FROM tasks WHERE finished>? AND status IN ('succeeded','failed') GROUP BY kind,status", (t0,)):
        tasks.setdefault(r["kind"], {})[r["status"]] = {"n": r["n"], "gpu_s": round(r["g"] or 0), "cpu_s": round(r["c"] or 0), "cout_estime": round(r["e"] or 0, 1)}
    inc = [i for i in pilot.incident_list(s, 200, now)["incidents"] if i["t"] > t0]; by_class = {}
    for i in inc: by_class[i["class"] or "?"] = by_class.get(i["class"] or "?", 0) + 1
    dec = {}
    for r in s.q("SELECT kind, applied, COUNT(*) n FROM decisions WHERE t>? GROUP BY kind, applied", (t0,)): dec.setdefault(r["kind"], {"proposees": 0, "appliquees": 0})["appliquees" if r["applied"] else "proposees"] += r["n"]
    results = campaign_results(s); sig = {c["id"]: [(r["stage"], r["classe"], r.get("net_wins")) for r in c["resultats"]] for c in results}; before = (prev or {}).get("campaign_sig", {})
    for c in results: c["nouveau_ou_modifie"] = [list(x) for x in sig[c["id"]]] != [list(x) for x in before.get(c["id"], [])]
    props = [p for p in proposals(s) if p["created"] > t0]
    rep = {"id": f"rp_{int(now)}", "t": now, "depuis": t0, "taches": tasks, "incidents": {"n": len(inc), "par_classe": by_class, "repares_verifies": sum(1 for i in inc if i["state"] == "repare verifie"),
                                                                                              "echecs_definitifs": sum(1 for i in inc if i["state"] == "echec definitif")},
           "decisions_superviseur": dec, "campagnes": results, "gains": [c["id"] for c in results if any(r["classe"] == "gain" for r in c["resultats"]) and c["nouveau_ou_modifie"]],
           "regressions": [c["id"] for c in results if any(r["classe"] == "regression" for r in c["resultats"]) and c["nouveau_ou_modifie"]],
           "propositions": [{"id": p["id"], "kind": p["kind"], "source": p["source"], "statut": p["status"], "cout_estime": (p["preview"] or {}).get("cost"), "valide": (p["preview"] or {}).get("ok")} for p in props],
           "campaign_sig": sig, "note": "Rapport PRIVÉ. Un résultat non concluant ou négatif est rapporté tel quel. Aucune promotion, aucun lancement automatique."}
    if persist:
        ix = (s.kv_get("autonomy.reports", []) + [rep["id"]])[-REPORTS_MAX:]; s.kv_set("autonomy.report." + rep["id"], rep); s.kv_set("autonomy.reports", ix)
        with s.tx() as db: s.event(db, "autonomy_report", "info", report=rep["id"], incidents=len(inc), proposals=len(props))
    return rep


def latest(s):
    ix = s.kv_get("autonomy.reports", []); return s.kv_get("autonomy.report." + ix[-1]) if ix else None


def public_summary(rep):
    """Resume PUBLIC : allowlist de nombres et d'identifiants opaques (aucun titre, aucune machine, aucun texte d'erreur), puis porte de publication."""
    t = {k: {st: v["n"] for st, v in d.items()} for k, d in (rep.get("taches") or {}).items()}
    camp = [{"id": c["id"], "resultats": [{k: r[k] for k in ("stage", "classe", "net_wins", "p", "n", "discordantes", "ic95_part_candidat", "winrate", "ic95") if k in r} for r in c["resultats"]]}
            for c in rep.get("campagnes", []) if c.get("nouveau_ou_modifie")]
    doc = {"rapport": rep["id"], "periode_s": round(rep["t"] - rep["depuis"]), "taches": t, "incidents": {k: rep["incidents"][k] for k in ("n", "repares_verifies", "echecs_definitifs")},
           "campagnes": camp, "gains": rep["gains"], "regressions": rep["regressions"],
           "propositions": {"n": len(rep["propositions"]), "cout_estime": rep_cost(rep["propositions"])},
           "note": "Résumé public filtré. Résultats non concluants ou négatifs inclus ; aucune promotion automatique."}
    g = privacy.Gate().check("autonomy-report.json", json.dumps(doc, ensure_ascii=False))
    if g["verdict"] != "ok": return {"rapport": rep["id"], "retenu": True, "raison": f"porte de publication : {len(g['findings'])} {'constat' if len(g['findings']) == 1 else 'constats'} ; résumé non publié"}
    return doc


def rep_cost(props):
    out = {}
    for p in props:
        for u, c in (p.get("cout_estime") or {}).items(): out[u] = round(out.get(u, 0) + c, 1)
    return out


# ---------------------------------------------------------------- CTRL-02 : propositions
def proposals(s): return sorted((s.kv_get("autonomy.proposals", {}) or {}).values(), key=lambda p: p["created"])


def _save(s, docs):
    d = {p["id"]: p for p in docs}
    if len(d) > PROPOSALS_MAX:
        for p in sorted(d.values(), key=lambda p: p["created"]):
            if len(d) <= PROPOSALS_MAX: break
            if p["status"] != "proposee": d.pop(p["id"])
    s.kv_set("autonomy.proposals", d)


def _candidate_spec(s, c, spec, kind, shards, base):
    cid = c["id"]; new = {k: v for k, v in spec.items() if k not in ("id", "title", "stages", "train", "seeds", "budget", "candidate", "priority")}
    cand = spec.get("candidate")
    if not isinstance(cand, dict):
        t = s.q1("SELECT checkpoint_sha FROM tasks WHERE id=? AND status='succeeded'", (f"{cid}.train",))
        if not t or not t["checkpoint_sha"]: return None, "checkpoint du candidat introuvable (étape train non réussie ou sans checkpoint confirmé)"
        cand = {"sha": t["checkpoint_sha"]}
    new.update({"title": f"{KIND_TITLE[kind]} : {spec.get('title', cid)}"[:120], "candidate": cand, "stages": ["smoke", "paired"], "seeds": {"base": base, "paired": shards}, "priority": 0,
                "hypothesis": (f"Même comparaison que {cid} sur des graines disjointes : l'écart observé est-il réel ? " if kind == "extension_non_concluante" else
                               f"Confirmation indépendante de {cid} (critères atteints) sur des graines disjointes. ")[:400]})
    return new, ""


def _with_budget(s, spec):
    """Apercu : plan et cout avec un budget maximal, puis budget = cout estime x marge (plafonne). Retourne (spec, apercu)."""
    spec = {**spec, "budget": dict(C.CAPS)}; v = C.validate(s, spec)
    if not v["plan"]:
        return spec, {"ok": False, "errors": v["errors"], "needs_implementation": v["needs_implementation"], "warnings": v["warnings"], "cost": None, "seed_ranges": []}
    cost = v["plan"]["cost"]; spec["budget"] = {u: min(C.CAPS[u], math.ceil(c * BUDGET_MARGIN)) for u, c in cost.items()}
    v = C.validate(s, spec); pl = v["plan"] or {}
    return spec, {"ok": v["ok"], "errors": v["errors"], "needs_implementation": v["needs_implementation"], "warnings": v["warnings"], "cost": cost, "seed_ranges": [{k: r[k] for k in ("stage", "lo", "hi")} for r in pl.get("seed_ranges", [])]}


def scan(app, now=None):
    """Genere de NOUVELLES propositions a partir des resultats ; rien n'est cree ni lance. Retourne les propositions ajoutees."""
    s = app.store; now = now or time.time(); C._ensure(s); docs = proposals(s); have = {p["id"] for p in docs}; added = []
    pending = [p for p in docs if p["status"] == "proposee"]
    for c in s.q("SELECT id,title,status,spec,plan,state FROM campaigns WHERE status='terminee' ORDER BY created"):
        if len(pending) + len(added) >= PENDING_MAX: break
        st = L(c["state"], {}) or {}; ag = st.get("aggregates") or {}; spec = L(c["spec"], {}) or {}; plan = L(c["plan"], {}) or {}
        if "paired" not in ag: continue
        res = classify_paired(ag["paired"], plan["promotion"]["alpha"]); n_paired = sum(1 for r in plan["seed_ranges"] if r["stage"] == "paired"); why = evidence = None
        if res["classe"] == "non_concluant": kind = "extension_non_concluante"; shards = min(C.MAX_SHARDS, max(2, 2 * n_paired)); why = f"mesure appariée non concluante (net {res['net_wins']}, p={res['p']}, IC95 {res['ic95_part_candidat']}) : étendre sur des graines disjointes"
        elif res["classe"] == "gain" and "confirm" not in (spec.get("stages") or []): kind = "confirmation_manquante"; shards = max(1, n_paired); why = "critères de promotion atteints sans confirmation indépendante : mesurer sur des graines disjointes"
        else: continue
        pid = "prop_" + fingerprint({"kind": kind, "source": c["id"]})[:10]
        if pid in have: continue
        depth = 1 + max([p["depth"] for p in docs if p.get("campaign_id") == c["id"]] or [0])
        if depth > MAX_DEPTH: continue
        taken = max([r["hi"] for p in docs + added if p["status"] == "proposee" for r in (p["preview"] or {}).get("seed_ranges", [])] or [0])
        new, err = _candidate_spec(s, c, spec, kind, shards, max(C.next_free_seed(s), taken + 1))
        if new is None: prev = {"ok": False, "errors": [err], "needs_implementation": [], "warnings": [], "cost": None, "seed_ranges": []}; new = {}
        else: new, prev = _with_budget(s, new)
        p = {"id": pid, "kind": kind, "source": c["id"], "created": now, "status": "proposee", "why": why, "evidence": res, "depth": depth, "spec": new, "preview": prev,
             "note": "PROPOSITION : aucune tâche créée. Seule la validation humaine (accept) la crée, après revalidation complète." + ("" if prev["ok"] else " Non lançable en l'état (voir erreurs).")}
        added.append(p)
        with s.tx() as db: s.event(db, "autonomy_proposal", "info", proposal=pid, kind=kind, source=c["id"], valid=prev["ok"])
    if added: _save(s, docs + added)
    return added


def _find(s, pid):
    p = next((x for x in proposals(s) if x["id"] == pid), None)
    if not p: raise ValueError("proposition inconnue")
    return p


def accept(app, pid, actor="admin"):
    """Validation HUMAINE : revalide puis cree la campagne par le chemin normal (ext_campaigns.create). Refus si la proposition n'est plus valide."""
    s = app.store; p = _find(s, pid)
    if p["status"] != "proposee": raise ValueError(f"proposition déjà {p['status']}")
    if not p["spec"]: raise ValueError("proposition non lançable : " + "; ".join(p["preview"]["errors"]))
    v = C.create(app, p["spec"])
    if not v["ok"]: raise ValueError("refus à la revalidation : " + "; ".join(v["errors"] + [n["why"] for n in v["needs_implementation"]]))
    docs = [x for x in proposals(s) if x["id"] != pid]; p.update(status="lancee", campaign_id=v["id"], decided=time.time(), actor=actor); _save(s, docs + [p])
    with s.tx() as db: s.event(db, "autonomy_proposal_accepted", "warning", proposal=pid, campaign=v["id"], actor=actor)
    return {"ok": True, "campaign": v["id"]}


def reject(app, pid, actor="admin"):
    s = app.store; p = _find(s, pid)
    if p["status"] != "proposee": raise ValueError(f"proposition déjà {p['status']}")
    docs = [x for x in proposals(s) if x["id"] != pid]; p.update(status="rejetee", decided=time.time(), actor=actor); _save(s, docs + [p]); return {"ok": True}


# ---------------------------------------------------------------- tick et routes
def tick(app, now=None):
    s = app.store; now = now or time.time()
    if pilot.get_config(s)["mode"] == "off": return
    if now - (s.kv_get("autonomy.scan_t", 0) or 0) >= SCAN_EVERY_S: s.kv_set("autonomy.scan_t", now); scan(app, now)
    prev = latest(s)
    if not prev or now - prev["t"] >= _cfg(s)["every_s"]:
        if prev or s.q1("SELECT 1 FROM tasks LIMIT 1"): build_report(app, now)        # pas de rapport vide sur un coordinateur neuf


def _r_report(app, req):
    s = app.store; rid = req["qs"].get("id", [None])[0]; rep = s.kv_get("autonomy.report." + rid) if rid else latest(s)
    return (200, rep) if rep else (404, {"error": "aucun rapport"})


def _r_public(app, req):
    rep = latest(app.store); return (200, public_summary(rep)) if rep else (404, {"error": "aucun rapport"})


def _r_list(app, req):
    s = app.store; return 200, {"reports": [{k: r[k] for k in ("id", "t", "depuis")} for r in (s.kv_get("autonomy.report." + i) for i in s.kv_get("autonomy.reports", [])) if r], "config": _cfg(s)}


def _r_generate(app, req): return 200, build_report(app)


def _r_props(app, req): return 200, {"proposals": proposals(app.store)}


def _r_scan(app, req): return 200, {"added": [p["id"] for p in scan(app)]}


ROUTES = [("GET", r"/api/v1/x/autonomy/report", _r_report), ("GET", r"/api/v1/x/autonomy/report/public", _r_public), ("GET", r"/api/v1/x/autonomy/reports", _r_list),
          ("POST", r"/api/v1/x/autonomy/report", _r_generate), ("GET", r"/api/v1/x/autonomy/proposals", _r_props), ("POST", r"/api/v1/x/autonomy/proposals/scan", _r_scan),
          ("POST", r"/api/v1/x/autonomy/proposals/(prop_[0-9a-f]+)/accept", lambda app, req: (200, accept(app, req["match"].group(1)))),
          ("POST", r"/api/v1/x/autonomy/proposals/(prop_[0-9a-f]+)/reject", lambda app, req: (200, reject(app, req["match"].group(1))))]
