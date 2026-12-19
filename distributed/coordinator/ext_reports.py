"""Categorie 06 : classement type ligue (Bradley-Terry / Elo), historique des champions, Pareto qualite/cout, comparaison de checkpoints, stratification
carte x difficulte et rapports exportables (Markdown + HTML autonome). Tout est calcule a partir des resultats REELS stockes : evaluations appariees
(paires discordantes), taches eval (victoires/parties), cpu_seconds/gpu_seconds des taches, fichiers d'evaluation (parties individuelles).
Regles d'integrite : jamais de melange de protocoles, « indisponible » (null) au lieu de zero, n toujours affiche, aucune valeur estimee en silence.

Routes (GET, lecture) :
  /api/v1/x/reports/league[?protocol=<cle>]                 ligue BT/Elo par protocole + historique des champions
  /api/v1/x/reports/pareto[?cost=total|cpu|gpu]             points (taux + IC de Wilson, cout reel) et front de Pareto, par protocole
  /api/v1/x/reports/checkpoints                             checkpoints d'une meme tache d'entrainement evalues au meme protocole
  /api/v1/x/reports/strata/<experience>/<compare_key>       stratification apparie par carte et difficulte (fichiers d'evaluation)
  /api/v1/x/reports/comparison/<experience>/<compare_key>   rapport complet : {markdown, html, donnees}"""
import hashlib, html, json, math, pathlib, random
from .store import L

Z95 = 1.959963984540054
ELO0 = 1500.0
BOOT_B = 300                    # reechantillonnages bootstrap (graine fixe : resultat reproductible)
BOOT_SEED = 20260601
PROTO_KEYS = ("maps", "difficulties", "per", "bots", "seed0", "max_steps", "sample")


def wilson(k, n, z=Z95):
    if not n: return [None, None]
    p = k / n; z2 = z * z; d = 1 + z2 / n; c = p + z2 / (2 * n); m = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return [max(0.0, (c - m) / d), min(1.0, (c + m) / d)]


def mcnemar_exact(b, c):
    n = b + c
    if n == 0: return 1.0
    k = min(b, c); term = 0.5 ** n; tail = term
    for i in range(1, k + 1): term = term * (n - i + 1) / i; tail += term
    return min(1.0, 2 * tail)


def paired_diff(b, c, n):
    if not n: return {"d": None, "lo": None, "hi": None}
    d = (b - c) / n; v = (b + c - (b - c) * (b - c) / n) / (n * n); s = math.sqrt(max(0.0, v))
    return {"d": d, "lo": d - Z95 * s, "hi": d + Z95 * s}


def protocol_key(p):
    return "|".join(f"{k}={(p or {}).get(k, '?')}" for k in PROTO_KEYS)


# ---------------------------------------------------------------- Bradley-Terry / Elo
def _components(agents, pairs):
    parent = {a: a for a in agents}
    def f(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for (a, b), (wa, wb) in pairs.items():
        if wa + wb > 0: parent[f(a)] = f(b)
    return {a: f(a) for a in agents}


def _fit(agents, pairs, prior=0.5, iters=400):
    """Algorithme MM (Hunter 2004). `prior` = pseudo-victoires par sens et par couple compare (regularisation : evite les forces infinies quand un agent n'a jamais perdu)."""
    w = {a: 0.0 for a in agents}; nn = {}
    for (a, b), (wa, wb) in pairs.items():
        if wa + wb <= 0: continue
        wa2, wb2 = wa + prior, wb + prior; w[a] += wa2; w[b] += wb2; nn[(a, b)] = wa2 + wb2
    p = {a: 1.0 for a in agents}
    for _ in range(iters):
        new = {}
        for a in agents:
            den = sum(n / (p[x] + p[y]) for (x, y), n in nn.items() if a in (x, y))
            new[a] = w[a] / den if den > 0 and w[a] > 0 else p[a]
        g = math.exp(sum(math.log(v) for v in new.values()) / len(new)); new = {a: v / g for a, v in new.items()}
        if max(abs(math.log(new[a] / p[a])) for a in agents) < 1e-10: p = new; break
        p = new
    return p


def _center(elo, comp):
    """Centre chaque composante connexe sur 1500 : les notes ne sont comparables qu'a l'interieur d'une composante."""
    groups = {}
    for a, c in comp.items(): groups.setdefault(c, []).append(a)
    return {a: elo[a] - sum(elo[x] for x in groups[comp[a]]) / len(groups[comp[a]]) + ELO0 for a in elo}


def _elo(p, comp): return _center({a: 400 * math.log10(v) + ELO0 for a, v in p.items()}, comp)


def bradley_terry(pairs, boot=BOOT_B, seed=BOOT_SEED, prior=0.5):
    """pairs : {(a, b): (victoires_a, victoires_b)} sur paires DISCORDANTES uniquement (une paire ou les deux agents font pareil n'informe pas sur leur ecart).
    Retourne {agents: [{agent, elo, ic95:[lo,hi]|[None,None], n, composante}], composantes, methode, ...} ; None si aucune comparaison."""
    pairs = {k: (int(v[0]), int(v[1])) for k, v in pairs.items() if k[0] != k[1] and int(v[0]) + int(v[1]) > 0}
    if not pairs: return None
    agents = sorted({x for k in pairs for x in k}); comp = _components(agents, pairs); p = _fit(agents, pairs); elo = _elo(p, comp)
    n = {a: 0 for a in agents}
    for (a, b), (wa, wb) in pairs.items(): n[a] += wa + wb; n[b] += wa + wb
    rng = random.Random(seed); samples = {a: [] for a in agents}; keys = sorted(pairs)
    for _ in range(boot):
        rs = {}
        for k in keys:
            wa, wb = pairs[k]; m = wa + wb; pa = wa / m; x = sum(1 for _ in range(m) if rng.random() < pa); rs[k] = (x, m - x)
        e = _elo(_fit(agents, rs, prior, iters=120), comp)
        for a in agents: samples[a].append(e[a])
    def pct(v, q): v = sorted(v); i = q * (len(v) - 1); lo = int(math.floor(i)); hi = min(lo + 1, len(v) - 1); return v[lo] + (v[hi] - v[lo]) * (i - lo)
    out = [{"agent": a, "elo": elo[a], "ic95": [pct(samples[a], .025), pct(samples[a], .975)] if boot else [None, None], "n": n[a], "composante": comp[a]} for a in agents]
    out.sort(key=lambda r: (-r["elo"], r["agent"]))
    ncomp = len(set(comp.values()))
    return {"agents": out, "composantes": ncomp, "bootstrap": boot, "graine": seed, "prior": prior,
            "methode": f"Bradley-Terry (MM) sur paires discordantes ; Elo = 1500 + 400*log10(force), centré par composante connexe ; IC95 = percentiles 2,5/97,5 de {boot} rééchantillonnages bootstrap paramétriques (graine {seed}) ; régularisation {prior} pseudo-victoire par sens et par couple.",
            "comparables": ncomp == 1}


# ---------------------------------------------------------------- Pareto
def pareto_front(points):
    """points : [{cost, p, ...}]. Un point est domine si un autre a cout <= et taux >= avec une inegalite stricte. cost/p None : exclu (jamais traite comme 0)."""
    ok = [q for q in points if q.get("cost") is not None and q.get("p") is not None]
    for q in points: q["pareto"] = False
    for q in ok:
        q["pareto"] = not any((r["cost"] <= q["cost"] and r["p"] >= q["p"]) and (r["cost"] < q["cost"] or r["p"] > q["p"]) for r in ok if r is not q)
    return points


# ---------------------------------------------------------------- stratification
def stratify_pairs(parties_a, parties_b):
    """Apparie les parties des deux agents par cfg._id (meme partie) puis agrege par (carte, difficulte). Retourne {strates: [...], n_apparie, n_non_apparie}."""
    A = {g["cfg"]["_id"]: g for g in parties_a if g.get("cfg", {}).get("_id") is not None}; B = {g["cfg"]["_id"]: g for g in parties_b if g.get("cfg", {}).get("_id") is not None}
    ids = sorted(set(A) & set(B), key=str); cells = {}
    for i in ids:
        cfg = A[i]["cfg"]; wa, wb = bool(A[i].get("win")), bool(B[i].get("win"))
        for key in ((cfg.get("map"), cfg.get("difficulty")), (cfg.get("map"), "ALL"), ("ALL", cfg.get("difficulty")), ("ALL", "ALL")):
            c = cells.setdefault(key, {"n": 0, "a_wins": 0, "b_wins": 0, "b_only": 0, "a_only": 0}); c["n"] += 1; c["a_wins"] += wa; c["b_wins"] += wb
            c["b_only"] += (wb and not wa); c["a_only"] += (wa and not wb)
    return {"strates": cells, "n_apparie": len(ids), "n_non_apparie": len(set(A) ^ set(B))}


def merge_strata(parts):
    cells = {}; n = 0; skipped = 0
    for s in parts:
        n += s["n_apparie"]; skipped += s["n_non_apparie"]
        for k, c in s["strates"].items():
            m = cells.setdefault(k, {x: 0 for x in c})
            for x, v in c.items(): m[x] += v
    rows = []
    for (mp, df), c in sorted(cells.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        d = paired_diff(c["b_only"], c["a_only"], c["n"])
        rows.append({"carte": mp, "difficulte": df, **c, "ecart_b_moins_a": d["d"], "ic95": [d["lo"], d["hi"]], "p_mcnemar_exact": mcnemar_exact(c["b_only"], c["a_only"]),
                     "a_ic95": wilson(c["a_wins"], c["n"]), "b_ic95": wilson(c["b_wins"], c["n"]), "faible_effectif": c["n"] < 30})
    return {"lignes": rows, "n_apparie": n, "n_non_apparie": skipped,
            "note": "Les strates fines ont un faible effectif : lecture descriptive, aucune correction pour comparaisons multiples (ne pas conclure sur une strate isolée)."}


# ---------------------------------------------------------------- acces aux donnees
def _agent_id(app, params, which):
    a = (params or {}).get(which)
    if isinstance(a, dict):
        if a.get("sha"): return a["sha"][:12]
        if a.get("from_task"):
            r = app.store.q1("SELECT checkpoint_sha FROM tasks WHERE id=?", (a["from_task"],)); sha = (r or {}).get("checkpoint_sha")
            return sha[:12] if sha else f"tache:{a['from_task']}"
    return str(a) if a else None


def _paired_tasks(app):
    return [r for r in app.tasks({"limit": ["100000"]}) if r["kind"] == "paired_eval"]


def league_data(app, protocol=None):
    by = {}
    for r in _paired_tasks(app):
        res = r.get("result") or {}
        if r["status"] != "succeeded" or not res: continue
        pk = protocol_key(r["params"]); a, b = _agent_id(app, r["params"], "agent_a"), _agent_id(app, r["params"], "agent_b")
        if not a or not b or a == b: continue
        g = by.setdefault(pk, {"pairs": {}, "shards": 0, "n": 0}); w = g["pairs"].setdefault((a, b), [0, 0])
        w[0] += int(res.get("a_only", 0)); w[1] += int(res.get("b_only", 0)); g["shards"] += 1; g["n"] += int(res.get("n", 0))
    out = []
    for pk, g in sorted(by.items()):
        if protocol and pk != protocol: continue
        out.append({"protocole": pk, "fragments": g["shards"], "paires_totales": g["n"], "paires_discordantes": sum(a + b for a, b in g["pairs"].values()),
                    "classement": bradley_terry({k: tuple(v) for k, v in g["pairs"].items()})})
    champs = app.store.q("SELECT id,t,sha,experiment,compare_key,why,evidence FROM champions ORDER BY id")
    for c in champs: c["evidence"] = L(c["evidence"])
    return {"ligues": out, "champions": champs,
            "limites": ["Seules les évaluations appariées réelles (paires discordantes) entrent dans le classement ; une évaluation seule ne produit aucune note.",
                        "Les notes ne sont comparables qu'à l'intérieur d'une composante connexe du graphe de comparaisons et d'un même protocole.",
                        "Adversaires = bots du moteur, pas des humains.", "Absence de classement = indisponible (aucune comparaison), pas un classement nul."]}


def _eval_points(app, cost="total"):
    pts = []
    arts = {a["sha"]: a for a in app.store.q("SELECT sha,task_id,created,kind FROM artifacts WHERE kind='checkpoint'")}
    tasks = {t["id"]: t for t in app.tasks({"limit": ["100000"]})}
    for r in tasks.values():
        res = r.get("result") or {}
        if r["kind"] != "eval" or r["status"] != "succeeded" or not res.get("n"): continue
        a = r["params"].get("agent"); sha = a.get("sha") if isinstance(a, dict) else None; src = a.get("from_task") if isinstance(a, dict) else None
        if src and not sha: sha = (tasks.get(src) or {}).get("checkpoint_sha") or None
        if sha and not src and sha in arts: src = arts[sha]["task_id"]
        def cs(t):
            if not t: return None
            c, g = t.get("cpu_seconds") or 0, t.get("gpu_seconds") or 0
            v = {"cpu": c, "gpu": g, "total": c + g}[cost]; return v if v > 0 else None
        ce, ct = cs(r), cs(tasks.get(src)) if src else None
        k, n = int(res.get("wins", 0)), int(res["n"])
        pts.append({"task": r["id"], "agent": (sha[:12] if sha else str(a)), "source_task": src, "protocole": protocol_key(r["params"]), "k": k, "n": n, "p": k / n, "ic95": wilson(k, n),
                    "cout_eval": ce, "cout_entrainement": ct, "cost": (ce + ct) if ce is not None and ct is not None else None,
                    "cree": (arts.get(sha) or {}).get("created"), "sha": sha})
    return pts


def pareto_data(app, cost="total"):
    if cost not in ("total", "cpu", "gpu"): raise ValueError("cost doit être total, cpu ou gpu")
    by = {}
    for p in _eval_points(app, cost): by.setdefault(p["protocole"], []).append(p)
    return {"cout": cost, "protocoles": [{"protocole": k, "points": pareto_front(v)} for k, v in sorted(by.items())],
            "limites": ["coût = cpu_seconds + gpu_seconds réels de la tâche d'entraînement source ET de la tâche d'évaluation ; un coût inconnu ou nul rend le point « indisponible » (hors front), jamais 0.",
                        "Le front utilise les taux observés : des IC qui se chevauchent n'établissent pas la dominance."]}


def checkpoints_data(app):
    by = {}
    for p in _eval_points(app):
        if p["source_task"] and p["sha"]: by.setdefault((p["source_task"], p["protocole"]), {})[p["sha"]] = p
    groups = [{"tache": s, "protocole": pr, "checkpoints": sorted(d.values(), key=lambda x: (x["cree"] or 0, x["sha"]))} for (s, pr), d in sorted(by.items()) if len(d) >= 2]
    return {"groupes": groups, "note": "Indisponible tant qu'une même tâche n'a pas au moins deux checkpoints distincts évalués au même protocole. Les taux sont indépendants (non appariés) : comparez les IC de Wilson, ou lancez une évaluation appariée."}


def strata_data(app, experiment, compare_key):
    rows = [r for r in app.tasks({"experiment": [experiment], "limit": ["100000"]}) if r["kind"] == "paired_eval" and (r["params"].get("compare_key") or "") == compare_key and r["status"] == "succeeded"]
    parts = []; missing = []
    for r in rows:
        files = {}
        for a in app.store.q("SELECT sha,name FROM artifacts WHERE task_id=? AND kind='eval'", (r["id"],)):
            nm = (a["name"] or "")
            for w in ("agent_a", "agent_b"):
                if w in nm: files[w] = a["sha"]
        try:
            docs = [json.loads(pathlib.Path(app.store.artifact_path(files[w])).read_text(encoding="utf-8")) for w in ("agent_a", "agent_b")]
            parts.append(stratify_pairs(docs[0].get("parties", []), docs[1].get("parties", [])))
        except (KeyError, OSError, ValueError): missing.append(r["id"])
    if not parts: return {"disponible": False, "raison": "fichiers d'évaluation par partie indisponibles sur le coordinateur", "fragments_sans_fichier": missing}
    return {"disponible": True, **merge_strata(parts), "fragments_sans_fichier": missing}


# ---------------------------------------------------------------- rapport
def _pc(v, d=1): return "indisponible" if v is None else f"{v * 100:.{d}f} %".replace(".", ",")
def _pp(v): return "indisponible" if v is None else f"{v * 100:+.1f} pt".replace(".", ",")
def _pv(p): return "< 0,0001" if p < 1e-4 else f"{p:.4f}".replace(".", ",")


def build_report(d):
    """d : {titre, experiment, compare_key, protocole(dict), a, b, agg{n,a_wins,b_wins,b_only,a_only,done,shards,machines,versions,warning}, promotion{eligible,reasons}|None, strates|None}.
    Retourne (markdown, html). Aucune valeur n'est inventee : champ absent -> « indisponible »."""
    g = d["agg"]; n = g.get("n", 0); A, B, b, c = g.get("a_wins", 0), g.get("b_wins", 0), g.get("b_only", 0), g.get("a_only", 0)
    diff = paired_diff(b, c, n); p = mcnemar_exact(b, c); wa, wb = wilson(A, n), wilson(B, n)
    partial = g.get("done") != g.get("shards")
    limits = ["Adversaires = bots du moteur OpenFront, pas des humains ; le taux de victoire n'est pas une force de jeu absolue.",
              f"Appariement partie par partie : seules les {b + c} paires discordantes portent l'information ({b} B seul, {c} A seul) ; n = {n} paires.",
              "IC de Wilson 95 % par agent ; IC de l'écart B - A = approximation normale sur les paires discordantes (peu fiable si peu de paires discordantes).",
              "p = McNemar exact bilatéral, sans correction pour comparaisons multiples (une seule comparaison préenregistrée est interprétable)."]
    if partial: limits.append(f"Résultat PARTIEL : {g.get('done')}/{g.get('shards')} {'fragment terminé' if g.get('done') == 1 else 'fragments terminés'}.")
    if g.get("warning"): limits.append(str(g["warning"]))
    if n < 192: limits.append(f"n = {n} < 192 : puissance insuffisante pour une promotion de champion.")
    proto = d.get("protocole") or {}
    rows = [("Expérience", d["experiment"]), ("Comparaison", d["compare_key"]), ("Agent A (référence)", d["a"]), ("Agent B (candidat)", d["b"]),
            ("Protocole", protocol_key(proto)), ("Parties appariées (n)", n), ("A : victoires", f"{A}/{n} ({_pc(A / n if n else None)}) IC95 {_pc(wa[0])} à {_pc(wa[1])}"),
            ("B : victoires", f"{B}/{n} ({_pc(B / n if n else None)}) IC95 {_pc(wb[0])} à {_pc(wb[1])}"), ("Écart B - A", f"{_pp(diff['d'])} (IC95 {_pp(diff['lo'])} à {_pp(diff['hi'])})"),
            ("Paires discordantes", f"B seul {b}, A seul {c}"), ("p McNemar exact", _pv(p) if n else "indisponible"),
            ("Verdict", "écart établi (p < 0,05)" if n and p < .05 else "écart NON établi"), ("Fragments", f"{g.get('done')}/{g.get('shards')}"),
            ("Machines", ", ".join(g.get("machines") or []) or "indisponible"), ("Versions de code", ", ".join(g.get("versions") or []) or "indisponible")]
    pr = d.get("promotion")
    if pr is not None: rows.append(("Promotion", "éligible" if pr.get("eligible") else "non éligible : " + " ; ".join(pr.get("reasons") or ["indisponible"])))
    st = d.get("strates"); srows = []
    if st and st.get("disponible"):
        for x in st["lignes"]: srows.append([x["carte"], x["difficulte"], x["n"], f"{x['b_only']}/{x['a_only']}", _pp(x["ecart_b_moins_a"]), _pv(x["p_mcnemar_exact"]), "oui" if x["faible_effectif"] else "non"])
    sh = ["Carte", "Difficulté", "n", "B seul/A seul", "Écart B - A", "p exact", "faible effectif"]
    md = [f"# {d.get('titre') or 'Rapport de comparaison'}", ""] + [f"- **{k}** : {v}" for k, v in rows] + ["", "## Stratification carte x difficulté", ""]
    if srows: md += ["| " + " | ".join(sh) + " |", "|" + "---|" * len(sh)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in srows] + ["", st["note"]]
    else: md.append("Indisponible : " + str((st or {}).get("raison", "non calculée")) + ".")
    md += ["", "## Limites", ""] + [f"- {x}" for x in limits] + [""]
    e = html.escape
    page = ("<!doctype html><html lang=\"fr\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>" + e(d.get("titre") or "Rapport de comparaison") + "</title>"
            "<style>body{font:15px/1.5 system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 16px;color:#1b2430;background:#fff}table{border-collapse:collapse;width:100%;margin:12px 0}"
            "th,td{border:1px solid #c9d1dc;padding:5px 8px;text-align:left}th{background:#eef2f7}td:first-child{font-weight:600;width:30%}.warn{background:#fff4d6;border-left:4px solid #e0a100;padding:6px 10px}</style></head><body>"
            f"<h1>{e(d.get('titre') or 'Rapport de comparaison')}</h1><table>" + "".join(f"<tr><td>{e(str(k))}</td><td>{e(str(v))}</td></tr>" for k, v in rows) + "</table><h2>Stratification carte x difficulté</h2>")
    page += ("<table><tr>" + "".join(f"<th>{e(x)}</th>" for x in sh) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(x))}</td>" for x in r) + "</tr>" for r in srows) + f"</table><p>{e(st['note'])}</p>"
             if srows else f"<p>Indisponible : {e(str((st or {}).get('raison', 'non calculée')))}.</p>")
    page += "<h2>Limites</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in limits) + "</ul></body></html>"
    return "\n".join(md), page


def comparison_report(app, experiment, compare_key):
    rows = [r for r in app.tasks({"experiment": [experiment], "limit": ["100000"]}) if r["kind"] == "paired_eval" and (r["params"].get("compare_key") or "") == compare_key]
    if not rows: raise ValueError(f"aucune évaluation appariée '{compare_key}' dans {experiment}")
    agg = app.aggregate(experiment).get(compare_key) or {}
    try:
        from .promotion import evaluate_promotion
        ok, det = evaluate_promotion(app, experiment, compare_key); promo = {"eligible": ok, "reasons": det.get("reasons", [])}
    except Exception: promo = None
    st = strata_data(app, experiment, compare_key); r0 = rows[0]
    d = {"titre": f"Comparaison {compare_key}", "experiment": experiment, "compare_key": compare_key, "protocole": r0["params"], "agg": agg, "promotion": promo, "strates": st,
         "a": _agent_id(app, r0["params"], "agent_a") or "indisponible", "b": _agent_id(app, r0["params"], "agent_b") or "indisponible"}
    md, page = build_report(d)
    return {"markdown": md, "html": page, "agregat": agg, "strates": st, "sha256_markdown": hashlib.sha256(md.encode()).hexdigest()}


# ---------------------------------------------------------------- routes
def _r_league(app, req): return 200, league_data(app, (req["qs"].get("protocol") or [None])[0])
def _r_pareto(app, req): return 200, pareto_data(app, (req["qs"].get("cost") or ["total"])[0])
def _r_ckpt(app, req): return 200, checkpoints_data(app)
def _r_strata(app, req): return 200, strata_data(app, req["match"].group(1), req["match"].group(2))
def _r_report(app, req): return 200, comparison_report(app, req["match"].group(1), req["match"].group(2))


ROUTES = [("GET", r"/api/v1/x/reports/league", _r_league), ("GET", r"/api/v1/x/reports/pareto", _r_pareto), ("GET", r"/api/v1/x/reports/checkpoints", _r_ckpt),
          ("GET", r"/api/v1/x/reports/strata/([\w.-]+)/([\w.:-]+)", _r_strata), ("GET", r"/api/v1/x/reports/comparison/([\w.-]+)/([\w.:-]+)", _r_report)]
