"""Tableau de bord des RESULTATS, local et en LECTURE SEULE (bibliotheque standard uniquement).

Lit uniquement (liste blanche, recalculee a chaque requete) :
  benchmarks/*.json, benchmarks/*.json.partial.jsonl (evaluations interrompues/en cours),
  runs/*/metrics.jsonl, runs/*/pretrain_report.json, docs/strategy_notes_state.json, docs/PROOF_MATRIX.md.
N'ecrit rien, n'execute aucune commande, ne lit aucune variable d'environnement (aucun secret),
n'ouvre aucune connexion sortante, n'ecoute que sur 127.0.0.1 et refuse un en-tete Host non local.
Toute valeur affichee vient d'un fichier dont le chemin est renvoye avec elle ; ce qui manque est « non enregistre ».

Usage : python -m ofsi.results_board [--port 8766] [--root CHEMIN_DU_DEPOT]   (voir docs/DASHBOARD.md)
"""
import argparse, json, math, pathlib, re, threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parents[1]
OUTCOMES = ("win", "loss_winner_other", "dead", "horizon", "timeout")
OUTCOME_LABEL = {"win": "victoire", "loss_winner_other": "vivant, un autre gagne", "dead": "mort (elimine)",
                 "horizon": "CENSURE par l'horizon (partie non terminee)", "timeout": "timeout moteur (censure)"}
UNK = "non enregistre"
SECRET_KEY_RE = re.compile(r"(token|secret|passw|api[_-]?key|credential)", re.I)
MAX_FILE_BYTES = 64 * 2**20


# ---------------------------------------------------------------- statistiques (pures)
def wilson(k, n, z=1.959964):
    if not n: return None
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def mcnemar_exact(b, c):
    """p bilateral exact (binomial) sur les paires discordantes b (A seul) et c (B seul)."""
    n = b + c
    if n == 0: return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


# ---------------------------------------------------------------- lecture des fichiers d'evaluation
def game_cfg(p):
    s = p.get("spec") if isinstance(p.get("spec"), dict) else p.get("cfg") if isinstance(p.get("cfg"), dict) else None
    return s


def game_key(p):
    """Identifiant d'appariement : (carte, bots, difficulte, graine). None si incomplet."""
    s = game_cfg(p)
    if not s or s.get("_seed") is None: return None
    return (str(s.get("map")), s.get("bots"), str(s.get("difficulty")), str(s.get("_seed")))


def profile_of(obj):
    return {"obs_profile": obj.get("obs_profile") or UNK, "spawnfeat": obj.get("spawnfeat") or UNK}


def kind_of(name, obj):
    """Type de fichier et niveau de preuve (regle d'integrite : couverture technique / maitrise tactique / gain strategique)."""
    if name.endswith(".partial.meta.json"): return "meta", "manifeste d'une evaluation partielle (pas un resultat)"
    if isinstance(obj, dict) and isinstance(obj.get("parties"), list) and obj["parties"] and isinstance(obj["parties"][0], dict) and ("end" in obj["parties"][0] or "error" in obj["parties"][0]):
        return "eval", ("parties completes : force de jeu MESUREE. Un gain strategique n'est etabli que par une comparaison "
                        "appariee significative contre une reference sur le meme protocole, puis confirmee sur graines inedites")
    n = name.lower()
    if n.startswith(("skills", "audit_", "coverage", "repro_check")): return "technique", "COUVERTURE TECHNIQUE : l'action s'execute ; ne prouve ni usage utile ni maitrise"
    if n.startswith(("diag_", "abl_")) or (isinstance(obj, dict) and ("usage_types" in obj or "par_type" in obj)):
        return "tactique", "USAGE / TACTIQUE : indicateurs d'usage (proxys d'attribution, pas des labels causaux) ; maitrise tactique NON etablie par ce fichier"
    if n.startswith(("gpu", "parallel", "bench", "arena_", "autotune")): return "perf", "PERFORMANCE / DEBIT : pas une capacite de jeu"
    return "autre", "format non agrege par ce tableau de bord (fichier lisible tel quel)"


def aggregate_games(games):
    """Agregats a partir d'une liste de parties. Les parties en erreur sont comptees a part et exclues."""
    valid = [g for g in games if isinstance(g, dict) and "error" not in g and "end" in g]
    n_err = sum(1 for g in games if not (isinstance(g, dict) and "error" not in g and "end" in g))
    ends = Counter(g["end"] if g["end"] in OUTCOMES else "autre" for g in valid)
    n = len(valid); wins = sum(1 for g in valid if g.get("win") is True)
    has_surv = n > 0 and all("survit" in g for g in valid)
    surv = sum(1 for g in valid if g.get("survit") is True) if has_surv else None
    censored = ends.get("horizon", 0) + ends.get("timeout", 0)
    ranks = sorted(g["rang"] for g in valid if isinstance(g.get("rang"), (int, float)))
    return {"parties_valides": n, "parties_en_erreur": n_err, "issues": {k: ends.get(k, 0) for k in OUTCOMES + ("autre",)},
            "victoires": wins, "taux_victoire": round(wins / n, 4) if n else None, "ic95_victoire": wilson(wins, n),
            "survie": surv, "taux_survie": round(surv / n, 4) if (n and has_surv) else None, "ic95_survie": wilson(surv, n) if has_surv else None,
            "survie_note": None if has_surv else "champ 'survit' absent : survie " + UNK,
            "censurees": censored, "part_censuree": round(censored / n, 4) if n else None,
            "rang_median": (ranks[len(ranks) // 2] if len(ranks) % 2 else (ranks[len(ranks) // 2 - 1] + ranks[len(ranks) // 2]) / 2) if ranks else None}


def aggregate_eval(obj):
    games = obj.get("parties", [])
    groups = {}
    for g in games:
        s = game_cfg(g) if isinstance(g, dict) else None
        k = (str(s.get("map", UNK)), s.get("bots", UNK), str(s.get("difficulty", UNK))) if s else (UNK, UNK, UNK)
        groups.setdefault(k, []).append(g)
    by = [dict(carte=k[0], bots=k[1], difficulte=k[2], **aggregate_games(v)) for k, v in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0]))]
    keys = [game_key(g) for g in games if isinstance(g, dict) and "error" not in g]
    return {"agent": str(obj.get("agent") or obj.get("arm") or UNK), "horizon": obj.get("horizon"), "profil": profile_of(obj),
            "global": aggregate_games(games), "par_groupe": by,
            "appariable": bool(keys) and all(k is not None for k in keys), "n_cles": len({k for k in keys if k})}


def protocol_signature(obj):
    keys = sorted({game_key(g) for g in obj.get("parties", []) if isinstance(g, dict) and "error" not in g} - {None}, key=str)
    return json.dumps([obj.get("horizon"), keys], default=str) if keys else None


def is_reference(agent):
    """Reference = agent scripte (pas un checkpoint .pt). L'agent aleatoire est une borne basse, pas une reference de gain."""
    return ".pt" not in agent and agent != UNK and not agent.startswith("random")


def paired_compare(ref, cand, ref_name="ref", cand_name="cand"):
    """Comparaison appariee (memes parties) de deux objets d'evaluation : McNemar exact sur victoire et survie."""
    R = {game_key(g): g for g in ref.get("parties", []) if isinstance(g, dict) and "error" not in g and "end" in g}
    C = {game_key(g): g for g in cand.get("parties", []) if isinstance(g, dict) and "error" not in g and "end" in g}
    R.pop(None, None); C.pop(None, None)
    ids = sorted(set(R) & set(C), key=str)
    out = {"ref": ref_name, "cand": cand_name, "paires": len(ids), "avertissements": []}
    pr, pc = profile_of(ref), profile_of(cand)
    if pr != pc: out["avertissements"].append(f"PROFILS DIFFERENTS (ref {pr}, cand {pc}) : comparaison a interpreter avec prudence")
    elif UNK in pr.values(): out["avertissements"].append("profil d'observation non enregistre dans au moins un champ : egalite des profils non verifiable")
    if ref.get("horizon") != cand.get("horizon"): out["avertissements"].append(f"HORIZONS DIFFERENTS ({ref.get('horizon')} vs {cand.get('horizon')}) : protocole different")
    if len(ids) < max(len(R), len(C)): out["avertissements"].append(f"appariement partiel : {len(ids)} paires sur {len(R)} (ref) / {len(C)} (cand) parties")
    for key, lab in (("win", "victoire"), ("survit", "survie")):
        if not ids or not all(key in R[i] and key in C[i] for i in ids): out[lab] = None; continue
        b = sum(1 for i in ids if C[i][key] and not R[i][key]); c = sum(1 for i in ids if R[i][key] and not C[i][key])
        p = mcnemar_exact(b, c); kr = sum(1 for i in ids if R[i][key]); kc = sum(1 for i in ids if C[i][key])
        verdict = ("NEGATIF significatif (candidat inferieur)" if (p < 0.05 and kc < kr) else
                   "gain significatif (a CONFIRMER sur graines/cartes inedites)" if (p < 0.05 and kc > kr) else
                   "non significatif (ni gain ni egalite demontres)")
        out[lab] = {"ref": kr, "cand": kc, "cand_seul": b, "ref_seul": c, "p_mcnemar": float(f"{p:.3g}"), "verdict": verdict}
    return out


# ---------------------------------------------------------------- autres sources
def metrics_summary(rows, max_points=200):
    keys = ("recent200_winrate", "recent200_progress", "recent200_mean_return", "entropy", "decisions_per_s", "pg_loss", "v_loss", "invalid_exec_frac")
    rows = [r for r in rows if isinstance(r, dict)]
    step = max(1, math.ceil(len(rows) / max_points)); pts = rows[::step]
    if rows and pts[-1] is not rows[-1]: pts.append(rows[-1])
    x = [r.get("env_steps", r.get("update")) for r in pts]
    series = {k: [r.get(k) for r in pts] for k in keys if any(k in r for r in rows)}
    last = rows[-1] if rows else {}
    return {"n_lignes": len(rows), "x": x, "x_label": "env_steps" if rows and "env_steps" in rows[0] else "update",
            "series": series, "derniere": {k: last.get(k) for k in ("update", "env_steps", "t_total_s", "stage") if k in last}}


def pretrain_summary(obj):
    hist = [h for h in obj.get("hist", []) if isinstance(h, dict)]
    keys = sorted({k for h in hist for k in h if k not in ("epoch", "steps") and isinstance(h[k], (int, float))})
    return {"methode": obj.get("method", UNK), "n_epoques": len(hist), "x": [h.get("epoch") for h in hist],
            "series": {k: [h.get(k) for h in hist] for k in keys}}


def notes_summary(state):
    notes = state.get("notes", {}) if isinstance(state, dict) else {}
    rows = [{"id": k, "statut": (v or {}).get("statut", UNK), "a_reverifier": (v or {}).get("a_reverifier"), "dernier_vu_utc": (v or {}).get("dernier_vu_utc")}
            for k, v in sorted(notes.items()) if isinstance(v, dict) or v is None]
    return {"n": len(rows), "par_statut": dict(Counter(r["statut"] for r in rows)), "a_reverifier": [r["id"] for r in rows if r["a_reverifier"]],
            "consulte_le_utc": state.get("consulte_le_utc") if isinstance(state, dict) else None, "notes": rows}


def proof_matrix_summary(text):
    rows, banners = [], []
    for line in text.splitlines():
        s = line.strip()
        if "Bannière" in s or "Banniere" in s: banners.append(s.strip("*").strip())
        if not s.startswith("|") or set(s) <= set("|-: "): continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("§", "Exigence"): continue
        if len(cells) >= 4: sec, req, st, proof = cells[0], cells[1], cells[2], cells[3]
        else: sec, req, st, proof = "", cells[0], cells[1], cells[2]
        st_clean = st.replace("*", "")
        u = st_clean.upper()
        cat = ("negatif" if any(w in u for w in ("NON ", "NON-", "NON FAIT", "NON DÉMONTRÉ", "NON ATTEINT", "BLOQU")) or u.strip() == "NON"
               else "pass" if u.startswith(("PASS", "FAIT")) else "partiel" if "PARTIEL" in u or "TECHNIQUE" in u or "EN LIGNE" in u else "autre")
        rows.append({"section": sec, "exigence": req, "statut": st_clean, "categorie": cat, "preuve": proof[:400]})
    return {"lignes": rows, "par_categorie": dict(Counter(r["categorie"] for r in rows)), "bannieres": banners}


# ---------------------------------------------------------------- liste blanche et collecte
def whitelist(root):
    """{chemin relatif POSIX : Path} des seuls fichiers servables. Rien hors de root, aucun lien symbolique."""
    root = pathlib.Path(root).resolve(); out = {}
    pats = ("benchmarks/*.json", "benchmarks/*.json.partial.jsonl", "runs/*/metrics.jsonl", "runs/*/pretrain_report.json",
            "docs/strategy_notes_state.json", "docs/PROOF_MATRIX.md")
    for pat in pats:
        for p in sorted(root.glob(pat)):
            try:
                if p.is_symlink() or not p.is_file(): continue
                rp = p.resolve()
                if root not in rp.parents: continue
                out[rp.relative_to(root).as_posix()] = rp
            except OSError: continue
    return out


def _load(path):
    try:
        if path.stat().st_size > MAX_FILE_BYTES: return None, "fichier trop gros pour le tableau de bord"
        txt = path.read_text(encoding="utf-8")
        if path.name.endswith(".jsonl"):
            rows, bad = [], 0
            for line in txt.splitlines():
                if not line.strip(): continue
                try: rows.append(json.loads(line))
                except ValueError: bad += 1
            return rows, (f"{bad} ligne(s) illisible(s)" if bad else None)
        return json.loads(txt), None
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return None, f"illisible : {type(e).__name__}"


def collect(root):
    root = pathlib.Path(root).resolve(); wl = whitelist(root)
    evals, others, runs, partial = [], [], [], []
    for rel, p in wl.items():
        if rel.startswith("benchmarks/") and rel.endswith(".json"):
            obj, err = _load(p); name = p.name
            if err: others.append({"source": rel, "type": "illisible", "niveau": err}); continue
            k, lvl = kind_of(name, obj)
            if k == "eval":
                e = aggregate_eval(obj); e.update(source=rel, niveau=lvl, sig=protocol_signature(obj)); evals.append((e, obj))
            else: others.append({"source": rel, "type": k, "niveau": lvl})
        elif rel.endswith(".partial.jsonl"):
            if (rel[: -len(".partial.jsonl")]) in wl: continue   # resultat final present : le partiel est ignore
            rows, err = _load(p)
            mp = wl.get(rel.replace(".partial.jsonl", ".partial.meta.json")); meta = _load(mp)[0] if mp else None
            meta = meta if isinstance(meta, dict) else {}
            pseudo = {"parties": [r for r in (rows or []) if isinstance(r, dict)], "agent": meta.get("agent"), "horizon": meta.get("horizon"),
                      "obs_profile": meta.get("obs"), "spawnfeat": meta.get("spawnfeat")}
            e = aggregate_eval(pseudo); e.update(source=rel, niveau="PARTIEL : evaluation interrompue ou en cours, n incomplet ; ne pas conclure", erreur_lecture=err)
            partial.append(e)
        elif rel.endswith("metrics.jsonl"):
            rows, err = _load(p); runs.append({"run": p.parent.name, "type": "ppo (metrics.jsonl)", "source": rel, "erreur": err, **metrics_summary(rows or [])})
        elif rel.endswith("pretrain_report.json"):
            obj, err = _load(p); runs.append({"run": p.parent.name, "type": "preentrainement (pretrain_report.json)", "source": rel, "erreur": err, **(pretrain_summary(obj) if isinstance(obj, dict) else {})})
    # comparaisons appariees : meme protocole (meme horizon ET meme ensemble de parties), candidat .pt contre reference scriptee
    groups = {}
    for e, obj in evals:
        if e["sig"] and e["appariable"]: groups.setdefault(e["sig"], []).append((e, obj))
    comps = []
    for gi, members in enumerate(groups.values()):
        refs = [m for m in members if is_reference(m[0]["agent"])]
        for e, obj in members:
            e["protocole"] = f"P{gi + 1}"
        if len(members) < 2: continue
        for re_, robj in refs:
            for ce, cobj in members:
                if ce is re_ or (is_reference(ce["agent"]) and ce["source"] <= re_["source"]): continue
                c = paired_compare(robj, cobj, re_["source"], ce["source"]); c["protocole"] = f"P{gi + 1}"; comps.append(c)
    for e, _ in evals:
        e.pop("sig", None); e.setdefault("protocole", None)
    pm_src = "docs/PROOF_MATRIX.md"; ns_src = "docs/strategy_notes_state.json"
    pm = proof_matrix_summary(wl[pm_src].read_text(encoding="utf-8")) if pm_src in wl else None
    ns_obj, ns_err = _load(wl[ns_src]) if ns_src in wl else (None, "absent")
    return {"racine": str(root), "evaluations": [e for e, _ in evals], "evaluations_partielles": partial, "comparaisons": comps,
            "autres_benchmarks": others, "entrainements": runs,
            "proof_matrix": {"source": pm_src, **pm} if pm else {"source": pm_src, "erreur": "absent"},
            "notes_strategie": {"source": ns_src, **notes_summary(ns_obj)} if isinstance(ns_obj, dict) else {"source": ns_src, "erreur": ns_err}}


def redact(o):
    if isinstance(o, dict): return {k: ("[masque]" if SECRET_KEY_RE.search(str(k)) else redact(v)) for k, v in o.items()}
    if isinstance(o, list): return [redact(v) for v in o]
    return o


# ---------------------------------------------------------------- serveur HTTP (lecture seule)
class Board:
    def __init__(self, root):
        self.root = pathlib.Path(root).resolve(); self._lock = threading.Lock(); self._key = None; self._data = None

    def overview(self):
        wl = whitelist(self.root)
        key = tuple((r, p.stat().st_mtime_ns, p.stat().st_size) for r, p in wl.items())
        with self._lock:
            if key != self._key: self._data = json.dumps(redact(collect(self.root)), ensure_ascii=False, default=str); self._key = key
            return self._data

    def source(self, rel):
        """Contenu brut d'un fichier de la liste blanche (correspondance EXACTE de la cle), sinon None."""
        p = whitelist(self.root).get(rel)
        if p is None: return None
        if p.name.endswith(".json"):
            obj, err = _load(p)
            return json.dumps(redact(obj), ensure_ascii=False, indent=1) if err is None else err
        return p.read_text(encoding="utf-8", errors="replace")


def make_handler(board):
    class H(BaseHTTPRequestHandler):
        server_version = "ofsi-results"; sys_version = ""
        def log_message(self, *a): pass
        def _send(self, code, body, ctype="application/json"):
            b = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            for k, v in (("Content-Type", ctype + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"),
                         ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:")):
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            port = self.server.server_address[1]
            if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"): return self._send(403, '{"erreur":"hote refuse (loopback uniquement)"}')
            u = urlparse(self.path); q = parse_qs(u.query)
            if u.path == "/": return self._send(200, PAGE, "text/html")
            if u.path == "/api/overview": return self._send(200, board.overview())
            if u.path == "/api/source":
                body = board.source(q.get("f", [""])[0])
                return self._send(404, '{"erreur":"fichier hors liste blanche"}') if body is None else self._send(200, body, "text/plain")
            return self._send(404, '{"erreur":"introuvable"}')
        def _deny(self): self._send(405, '{"erreur":"lecture seule"}')
        do_POST = do_PUT = do_DELETE = do_PATCH = _deny
    return H


def serve(root, port=8766):
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Board(root)))   # loopback uniquement, jamais toutes les interfaces
    return srv


PAGE = r"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OFSI resultats</title>
<style>
:root{--bg:#0f1419;--card:#1a222c;--fg:#e6e6e6;--mut:#9fb3c8;--line:#2b3a4a;--bad:#f87171;--ok:#4ade80;--warn:#f0b429;--cens:#c084fc}
body{font:14px system-ui,sans-serif;margin:0;background:var(--bg);color:var(--fg)}header{padding:12px 16px;background:var(--card)}
h1{font-size:18px;margin:0 0 4px}h2{font-size:15px;margin:0 0 8px;color:var(--mut)}main{padding:12px 16px;display:grid;gap:14px}
section{background:var(--card);border-radius:8px;padding:12px;overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}
td,th{padding:3px 6px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}td:first-child,th:first-child,.l{text-align:left}
.src{color:var(--mut);font-size:11px;font-family:monospace}.bad{color:var(--bad);font-weight:600}.ok{color:var(--ok)}.warn{color:var(--warn)}.cens{color:var(--cens)}
.na{color:#7b8794}details{margin:6px 0}summary{cursor:pointer}.rule{border-left:3px solid var(--warn);padding:4px 8px;margin:6px 0;font-size:13px}
input,select{background:#2b3a4a;color:var(--fg);border:1px solid #3d5167;border-radius:4px;padding:3px 6px}svg{background:#10161c;border-radius:4px}
</style></head><body>
<header><h1>OpenFront SI : résultats mesurés (lecture seule)</h1>
<div class="na">Chaque valeur vient du fichier indiqué en gris. « non enregistré » = absent du fichier. Aucune commande, aucune écriture. Ce tableau de bord n'est qu'une brique : il ne valide aucune exigence.</div>
<div class="rule">Niveaux de preuve (règle d'intégrité) : <b>couverture technique</b> (l'action s'exécute) ≠ <b>maîtrise tactique</b> (usage utile mesuré) ≠ <b>gain stratégique</b> (comparaison appariée significative contre une référence, confirmée sur graines/cartes inédites). <span class="cens">Censuré par l'horizon</span> = partie arrêtée avant sa fin : la survie inclut ces parties, ce n'est pas une victoire.</div>
</header><main>
<section id="neg"><h2>Résultats négatifs et avertissements</h2><div id="negc" class="na">chargement…</div></section>
<section><h2>Comparaisons appariées (même protocole : même horizon et mêmes parties ; candidat checkpoint contre référence scriptée ; l'agent aléatoire n'est pas une référence)</h2><div id="cmp"></div></section>
<section><h2>Évaluations (par carte / difficulté / nombre de bots)</h2>
<label>filtre <input id="flt" placeholder="nom de fichier, carte, agent…"></label> <label>difficulté <select id="fd"><option value="">toutes</option></select></label> <label>carte <select id="fm"><option value="">toutes</option></select></label>
<div id="ev"></div></section>
<section><h2>Évaluations partielles (interrompues ou en cours : n incomplet, ne pas conclure)</h2><div id="evp"></div></section>
<section><h2>Entraînement (courbes : une baisse de perte n'est pas une hausse de force ; le taux de victoire PPO est mesuré en entraînement, pas en évaluation)</h2><div id="runs"></div></section>
<section><h2>Matrice de preuves (résumé)</h2><div id="pm"></div></section>
<section><h2>Notes de stratégie (statuts)</h2><div id="ns"></div></section>
<section><h2>Autres fichiers de benchmarks (non agrégés)</h2><div id="oth"></div></section>
</main><script>
const $=i=>document.getElementById(i);
const esc=s=>String(s===null||s===undefined?'non enregistré':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=x=>x===null||x===undefined?'<span class="na">non enregistré</span>':(100*x).toFixed(1)+' %';
const ci=a=>a?'['+(100*a[0]).toFixed(0)+' ; '+(100*a[1]).toFixed(0)+']':'';
const src=s=>`<div class="src">source : <a class="src" href="/api/source?f=${encodeURIComponent(s)}" target="_blank" rel="noopener">${esc(s)}</a></div>`;
const OUT=['win','loss_winner_other','dead','horizon','timeout','autre'];
const OUTL={win:'victoires',loss_winner_other:'vivant, autre gagne',dead:'morts',horizon:'censuré horizon',timeout:'timeout (censuré)',autre:'autre'};
function aggRow(lbl,a){const i=a.issues;return `<tr><td class="l">${lbl}</td><td>${a.parties_valides}</td><td class="${a.parties_en_erreur?'bad':''}">${a.parties_en_erreur}</td>`+
 OUT.map(k=>`<td class="${k==='horizon'||k==='timeout'?'cens':''}">${i[k]}</td>`).join('')+
 `<td class="${a.victoires===0&&a.parties_valides?'bad':''}">${pct(a.taux_victoire)} <span class="na">${ci(a.ic95_victoire)}</span></td><td>${pct(a.taux_survie)} <span class="na">${ci(a.ic95_survie)}</span></td><td>${esc(a.rang_median)}</td></tr>`}
const HEAD=`<tr><th>groupe</th><th>n valides</th><th>erreurs</th>${OUT.map(k=>`<th>${OUTL[k]}</th>`).join('')}<th>victoire [IC95 Wilson]</th><th>survie [IC95]</th><th>rang médian</th></tr>`;
function evalBlock(e,fd,fm){const g=e.par_groupe.filter(r=>(!fd||r.difficulte===fd)&&(!fm||r.carte===fm));if(!g.length)return '';
 return `<details><summary><b>${esc(e.source.split('/').pop())}</b> · agent ${esc(e.agent)} · horizon ${esc(e.horizon)} · profil ${esc(e.profil.obs_profile)}/${esc(e.profil.spawnfeat)} · protocole ${esc(e.protocole||'non apparié')} · ${e.global.parties_valides} parties, victoires ${pct(e.global.taux_victoire)}, <span class="cens">censurées ${e.global.censurees}</span>${e.global.parties_en_erreur?` · <span class="bad">${e.global.parties_en_erreur} en erreur</span>`:''}</summary>
 <table>${HEAD}${aggRow('TOUT',e.global)}${g.map(r=>aggRow(`${esc(r.carte)} · ${esc(r.bots)} bots · ${esc(r.difficulte)}`,r)).join('')}</table>
 ${e.global.survie_note?`<div class="warn">${esc(e.global.survie_note)}</div>`:''}<div class="na">${esc(e.niveau)}</div>${e.erreur_lecture?`<div class="bad">${esc(e.erreur_lecture)}</div>`:''}${src(e.source)}</details>`}
function cmpRow(c){const cell=x=>x?`${x.ref} → ${x.cand} <span class="na">(cand seul ${x.cand_seul}, réf seule ${x.ref_seul}, p=${x.p_mcnemar})</span><br><span class="${x.verdict.startsWith('NEG')?'bad':x.verdict.startsWith('gain')?'ok':'na'}">${esc(x.verdict)}</span>`:'<span class="na">non enregistré</span>';
 return `<tr><td class="l">${esc(c.protocole)}</td><td class="l src">${esc(c.ref)}</td><td class="l src">${esc(c.cand)}</td><td>${c.paires}</td><td class="l">${cell(c.victoire)}</td><td class="l">${cell(c.survie)}</td><td class="l warn">${c.avertissements.map(esc).join('<br>')}</td></tr>`}
function spark(xs,ys,w=260,h=60){const v=ys.map((y,i)=>[xs[i],y]).filter(p=>typeof p[1]==='number'&&typeof p[0]==='number');if(v.length<2)return '<span class="na">pas assez de points</span>';
 const x0=v[0][0],x1=v[v.length-1][0],lo=Math.min(...v.map(p=>p[1])),hi=Math.max(...v.map(p=>p[1])),sp=(hi-lo)||1;
 const d=v.map((p,i)=>(i?'L':'M')+((p[0]-x0)/((x1-x0)||1)*(w-4)+2).toFixed(1)+','+(h-4-(p[1]-lo)/sp*(h-8)).toFixed(1)).join('');
 return `<svg width="${w}" height="${h}" role="img"><path d="${d}" fill="none" stroke="#60a5fa" stroke-width="1.5"/></svg><span class="na"> min ${lo.toPrecision(3)} · max ${hi.toPrecision(3)} · dernier ${v[v.length-1][1].toPrecision(3)}</span>`}
let D=null;
function render(){const f=$('flt').value.toLowerCase(),fd=$('fd').value,fm=$('fm').value;
 $('ev').innerHTML=D.evaluations.filter(e=>!f||JSON.stringify([e.source,e.agent,e.par_groupe.map(r=>r.carte)]).toLowerCase().includes(f)).map(e=>evalBlock(e,fd,fm)).join('')||'<span class="na">aucune</span>';}
async function load(){D=await (await fetch('/api/overview')).json();
 const ds=new Set(),ms=new Set();D.evaluations.forEach(e=>e.par_groupe.forEach(r=>{ds.add(r.difficulte);ms.add(r.carte)}));
 [...ds].sort().forEach(d=>$('fd').insertAdjacentHTML('beforeend',`<option>${esc(d)}</option>`));[...ms].sort().forEach(m=>$('fm').insertAdjacentHTML('beforeend',`<option>${esc(m)}</option>`));
 const neg=[];D.comparaisons.filter(c=>[c.victoire,c.survie].some(x=>x&&x.verdict.startsWith('NEG'))).forEach(c=>neg.push(`<div class="bad">Comparaison ${esc(c.protocole)} : ${esc(c.cand)} INFÉRIEUR à ${esc(c.ref)} (${c.victoire&&c.victoire.verdict.startsWith('NEG')?'victoires '+c.victoire.ref+' → '+c.victoire.cand+', p='+c.victoire.p_mcnemar:''} ${c.survie&&c.survie.verdict.startsWith('NEG')?'survie '+c.survie.ref+' → '+c.survie.cand+', p='+c.survie.p_mcnemar:''})</div>`));
 const pmn=(D.proof_matrix.lignes||[]).filter(r=>r.categorie==='negatif');pmn.forEach(r=>neg.push(`<div class="bad">Matrice de preuves ${esc(r.section)} ${esc(r.exigence)} : ${esc(r.statut)}</div>`));
 (D.proof_matrix.bannieres||[]).forEach(b=>neg.push(`<div class="warn">${esc(b)}</div>`));
 const zero=D.evaluations.filter(e=>e.global.parties_valides&&e.global.victoires===0).length;neg.push(`<div class="warn">${zero} évaluation(s) sur ${D.evaluations.length} avec 0 victoire.</div>`);
 const err=D.evaluations.filter(e=>e.global.parties_en_erreur).map(e=>e.source);if(err.length)neg.push(`<div class="bad">Parties en erreur (exclues des taux) dans : ${err.map(esc).join(', ')}</div>`);
 $('negc').innerHTML=neg.join('')+src(D.proof_matrix.source);
 $('cmp').innerHTML=D.comparaisons.length?`<table><tr><th>protocole</th><th>référence</th><th>candidat</th><th>paires</th><th>victoires réf → cand (McNemar exact)</th><th>survie réf → cand</th><th>avertissements</th></tr>${D.comparaisons.map(cmpRow).join('')}</table><div class="na">p non corrigé pour comparaisons multiples (${D.comparaisons.length} tests affichés). Non significatif ≠ égalité.</div>`:'<span class="na">aucune paire de fichiers de même protocole</span>';
 render();
 $('evp').innerHTML=D.evaluations_partielles.map(e=>evalBlock(e,'','')).join('')||'<span class="na">aucune</span>';
 $('runs').innerHTML=D.entrainements.map(r=>`<details><summary><b>${esc(r.run)}</b> · ${esc(r.type)} · ${r.n_lignes!==undefined?r.n_lignes+' lignes':esc(r.n_epoques)+' époques'}${r.erreur?' · <span class="bad">'+esc(r.erreur)+'</span>':''}</summary><table>${Object.entries(r.series||{}).map(([k,ys])=>`<tr><td class="l">${esc(k)}</td><td class="l">${spark(r.x||[],ys)}</td></tr>`).join('')}</table>${src(r.source)}</details>`).join('')||'<span class="na">aucun</span>';
 const pm=D.proof_matrix;$('pm').innerHTML=pm.erreur?`<span class="bad">${esc(pm.erreur)}</span>`:`<div>${Object.entries(pm.par_categorie).map(([k,v])=>`<span class="${k==='negatif'?'bad':k==='pass'?'ok':'warn'}">${esc(k)} ${v}</span>`).join(' · ')}</div><table><tr><th>§</th><th class="l">exigence</th><th class="l">statut</th></tr>${pm.lignes.map(r=>`<tr><td class="l">${esc(r.section)}</td><td class="l">${esc(r.exigence)}</td><td class="l ${r.categorie==='negatif'?'bad':r.categorie==='pass'?'ok':'warn'}">${esc(r.statut)}</td></tr>`).join('')}</table>${src(pm.source)}`;
 const ns=D.notes_strategie;$('ns').innerHTML=ns.erreur?`<span class="na">${esc(ns.erreur)}</span>`:`<div>${ns.n} notes · ${Object.entries(ns.par_statut).map(([k,v])=>esc(k)+' '+v).join(' · ')} · à revérifier : ${ns.a_reverifier.length?ns.a_reverifier.map(esc).join(', '):'aucune'} · consulté le ${esc(ns.consulte_le_utc)}</div>${src(ns.source)}`;
 $('oth').innerHTML='<table><tr><th>fichier</th><th class="l">type</th><th class="l">niveau de preuve</th></tr>'+D.autres_benchmarks.map(o=>`<tr><td class="l"><a class="src" href="/api/source?f=${encodeURIComponent(o.source)}" target="_blank" rel="noopener">${esc(o.source)}</a></td><td class="l">${esc(o.type)}</td><td class="l na">${esc(o.niveau)}</td></tr>`).join('')+'</table>';}
$('flt').oninput=render;$('fd').onchange=render;$('fm').onchange=render;load().catch(e=>$('negc').textContent='erreur de chargement : '+e);
</script></body></html>"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Tableau de bord des resultats OFSI (lecture seule, 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8766); ap.add_argument("--root", default=str(DEFAULT_ROOT)); a = ap.parse_args()
    s = serve(a.root, a.port); print(f"resultats OFSI (lecture seule) : http://127.0.0.1:{s.server_port}/  racine {pathlib.Path(a.root).resolve()}", flush=True)
    try: s.serve_forever()
    except KeyboardInterrupt: pass
